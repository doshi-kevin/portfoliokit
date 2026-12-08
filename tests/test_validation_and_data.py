"""Tests for portfoliokit.validation and portfoliokit.data (Module 1)."""

import datetime as dt
import os
import tempfile
import unittest
import warnings
from unittest import mock

import numpy as np
import pandas as pd

import portfoliokit as pk
from portfoliokit import data, validation
from portfoliokit.exceptions import DataFetchError, InsufficientDataError, InvalidInputError, PortfolioKitError


class TestValidation(unittest.TestCase):
    def test_tickers_normalised(self):
        self.assertEqual(validation.validate_tickers("aapl, msft  spy"), ["AAPL", "MSFT", "SPY"])
        self.assertEqual(validation.validate_tickers(["AAPL", "aapl", "BRK-B", "^GSPC"]), ["AAPL", "BRK-B", "^GSPC"])

    def test_bad_tickers(self):
        for bad in [None, "", [], 123, ["AAPL", 5], ["AA PL!"]]:
            with self.subTest(bad=bad), self.assertRaises(InvalidInputError):
                validation.validate_tickers(bad)

    def test_dates(self):
        self.assertEqual(validation.validate_date("2024-01-31"), pd.Timestamp("2024-01-31"))
        self.assertEqual(validation.validate_date(dt.date(2024, 1, 31)), pd.Timestamp("2024-01-31"))
        for bad in ["not a date", "2024-13-45", 20240101, None, True]:
            with self.subTest(bad=bad), self.assertRaises(InvalidInputError):
                validation.validate_date(bad)

    def test_date_range(self):
        start, end = validation.validate_date_range("2023-01-01", "2023-06-01")
        self.assertLess(start, end)
        with self.assertRaises(InvalidInputError):
            validation.validate_date_range("2023-06-01", "2023-01-01")
        future = (dt.date.today() + dt.timedelta(days=30)).isoformat()
        with self.assertRaises(InvalidInputError):
            validation.validate_date_range(future, (dt.date.today() + dt.timedelta(days=60)).isoformat())

    def test_numbers(self):
        self.assertEqual(validation.validate_positive_int("5", "n"), 5)
        self.assertEqual(validation.validate_positive_int(5.0, "n"), 5)
        for bad in [0, -1, 2.5, "abc", None, True, float("nan")]:
            with self.subTest(bad=bad), self.assertRaises(InvalidInputError):
                validation.validate_positive_int(bad, "n")
        self.assertEqual(validation.validate_number("0.5", "x", 0, 1), 0.5)
        for bad in [-0.1, 1.1, "x", float("inf")]:
            with self.subTest(bad=bad), self.assertRaises(InvalidInputError):
                validation.validate_number(bad, "x", 0, 1)
        with self.assertRaises(InvalidInputError):
            validation.validate_confidence(1.0)

    def test_weights(self):
        np.testing.assert_allclose(validation.validate_weights([0.5, 0.5], 2), [0.5, 0.5])
        for bad in [[0.5, 0.4], [1.0], [1.5, -0.5], ["a", "b"], "0.5,0.5"]:
            with self.subTest(bad=bad), self.assertRaises(InvalidInputError):
                validation.validate_weights(bad, 2)
        validation.validate_weights([1.5, -0.5], 2, allow_short=True)

    def test_to_series(self):
        self.assertEqual(validation.to_series([1, 2, 3]).dtype, float)
        with self.assertRaises(InvalidInputError):
            validation.to_series(["a", "b"])
        with self.assertRaises(InvalidInputError):
            validation.to_series([])
        with self.assertRaises(InvalidInputError):
            validation.to_series(pd.DataFrame({"a": [1], "b": [2]}))
        with self.assertRaises(InvalidInputError):
            validation.to_series("123")

    def test_error_hierarchy(self):
        self.assertTrue(issubclass(InvalidInputError, PortfolioKitError))
        self.assertTrue(issubclass(InvalidInputError, ValueError))
        self.assertTrue(issubclass(DataFetchError, PortfolioKitError))
        self.assertTrue(issubclass(InsufficientDataError, PortfolioKitError))


def _fake_download(symbols, **kwargs):
    """Mimic the MultiIndex frame returned by yfinance.download."""
    idx = pd.bdate_range("2024-01-01", periods=5)
    cols = pd.MultiIndex.from_product([["Close", "Open"], symbols])
    values = np.arange(1, 5 * len(cols) + 1, dtype=float).reshape(5, len(cols))
    frame = pd.DataFrame(values, index=idx, columns=cols)
    if "BAD" in symbols:
        frame[("Close", "BAD")] = np.nan
    return frame


class TestFetchPrices(unittest.TestCase):
    @mock.patch("portfoliokit.data.yf")
    def test_fetch_success(self, yf_mock):
        yf_mock.download.side_effect = _fake_download
        prices = data.fetch_prices(["aapl", "msft"], "2024-01-01", "2024-02-01")
        self.assertEqual(list(prices.columns), ["AAPL", "MSFT"])
        self.assertEqual(len(prices), 5)
        self.assertEqual(prices.index.name, "Date")

    @mock.patch("portfoliokit.data.yf")
    def test_bad_ticker_dropped_with_warning(self, yf_mock):
        yf_mock.download.side_effect = _fake_download
        with self.assertWarns(UserWarning):
            prices = data.fetch_prices(["AAPL", "BAD"], "2024-01-01", "2024-02-01")
        self.assertEqual(list(prices.columns), ["AAPL"])

    @mock.patch("portfoliokit.data.yf")
    def test_network_error_becomes_datafetcherror(self, yf_mock):
        yf_mock.download.side_effect = ConnectionError("offline")
        with self.assertRaises(DataFetchError):
            data.fetch_prices("AAPL", "2024-01-01", "2024-02-01", retry_delay=0)
        self.assertEqual(yf_mock.download.call_count, 3)  # 1 try + 2 retries

    @mock.patch("portfoliokit.data.yf")
    def test_retry_recovers_from_rate_limit(self, yf_mock):
        yf_mock.download.side_effect = [pd.DataFrame(), _fake_download(["AAPL"])]
        prices = data.fetch_prices("AAPL", "2024-01-01", "2024-02-01", retry_delay=0)
        self.assertEqual(list(prices.columns), ["AAPL"])
        self.assertEqual(yf_mock.download.call_count, 2)

    @mock.patch("portfoliokit.data.yf")
    def test_empty_download(self, yf_mock):
        yf_mock.download.return_value = pd.DataFrame()
        with self.assertRaises(DataFetchError):
            data.fetch_prices("AAPL", "2024-01-01", "2024-02-01", retries=0)

    def test_invalid_arguments(self):
        with self.assertRaises(InvalidInputError):
            data.fetch_prices("AAPL", "2024-01-01", interval="2h")
        with self.assertRaises(InvalidInputError):
            data.fetch_prices("AAPL", "2024-01-01", field="Price")
        with self.assertRaises(InvalidInputError):
            data.fetch_prices("AAPL", "2024-05-01", "2024-01-01")
        with self.assertRaises(InvalidInputError):
            data.fetch_prices("AAPL", "2024-01-01", retries=-1)

    @mock.patch("portfoliokit.data.time.sleep")
    @mock.patch("portfoliokit.data.yf")
    def test_get_prices_fallback(self, yf_mock, _sleep):
        yf_mock.download.side_effect = ConnectionError("offline")
        with self.assertWarns(UserWarning):
            prices = data.get_prices(["AAPL", "MSFT"], "2023-01-01", "2023-12-31", fallback_to_sample=True)
        self.assertEqual(list(prices.columns), ["AAPL", "MSFT"])
        with self.assertRaises(DataFetchError):
            data.get_prices("AAPL", "2023-01-01", "2023-12-31")


class TestCsvAndCleaning(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "prices.csv")

    def tearDown(self):
        self.tmp.cleanup()

    def test_round_trip(self):
        prices = pk.generate_sample_prices(["X", "Y"], periods=30)
        data.save_csv(prices, self.path)
        loaded = data.load_csv(self.path)
        pd.testing.assert_frame_equal(loaded, prices, check_freq=False)
        self.assertEqual(list(data.load_csv(self.path, columns=["Y"]).columns), ["Y"])

    def test_csv_errors(self):
        with self.assertRaises(DataFetchError):
            data.load_csv(os.path.join(self.tmp.name, "missing.csv"))
        with open(self.path, "w") as fh:
            fh.write("Day,AAPL\n2024-01-01,1\n")
        with self.assertRaises(DataFetchError):
            data.load_csv(self.path)  # no Date column
        with open(self.path, "w") as fh:
            fh.write("")
        with self.assertRaises(DataFetchError):
            data.load_csv(self.path)
        with open(self.path, "w") as fh:
            fh.write("Date,AAPL\n2024-01-01,1\n")
        with self.assertRaises(InvalidInputError):
            data.load_csv(self.path, columns=["MSFT"])
        with self.assertRaises(InvalidInputError):
            data.load_csv(42)

    def test_text_values_become_nan(self):
        with open(self.path, "w") as fh:
            fh.write("Date,AAPL\n2024-01-01,10\n2024-01-02,n/a\n2024-01-03,12\n")
        loaded = data.load_csv(self.path)
        self.assertTrue(np.isnan(loaded.iloc[1, 0]))
        self.assertEqual(data.clean_prices(loaded, max_missing_frac=0.5).iloc[1, 0], 10.0)

    def test_clean_prices(self):
        idx = pd.bdate_range("2024-01-01", periods=6)
        raw = pd.DataFrame(
            {"A": [10, np.nan, 12, -1, 14, 15], "B": [np.nan] * 5 + [1.0], "C": [1, 2, 3, 4, 5, 6]},
            index=idx,
        )
        with self.assertWarns(UserWarning):
            cleaned = data.clean_prices(raw, max_missing_frac=0.5)
        self.assertEqual(list(cleaned.columns), ["A", "C"])
        self.assertEqual(cleaned["A"].tolist(), [10, 10, 12, 12, 14, 15])
        interp = data.clean_prices(raw[["A", "C"]], fill_method="interpolate", max_missing_frac=0.5)
        self.assertAlmostEqual(interp["A"].iloc[1], 11.0)
        dropped = data.clean_prices(raw[["A", "C"]], fill_method="drop", max_missing_frac=0.5)
        self.assertEqual(len(dropped), 4)
        with self.assertRaises(InvalidInputError):
            data.clean_prices(raw, fill_method="magic")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with self.assertRaises(InsufficientDataError):
                data.clean_prices(raw[["B"]], max_missing_frac=0.1)

    def test_sample_prices(self):
        a = pk.generate_sample_prices(["A", "B"], periods=100, seed=1)
        b = pk.generate_sample_prices(["A", "B"], periods=100, seed=1)
        pd.testing.assert_frame_equal(a, b)
        self.assertEqual(a.shape, (100, 2))
        self.assertTrue((a > 0).all().all())
        self.assertTrue((a.iloc[0] == 100).all())
        with self.assertRaises(InvalidInputError):
            pk.generate_sample_prices(["A", "B"], annual_return=[0.1, 0.2, 0.3])
        with self.assertRaises(InvalidInputError):
            pk.generate_sample_prices(["A", "B", "C"], correlation=-0.9)
        with self.assertRaises(InvalidInputError):
            pk.generate_sample_prices(["A"], annual_volatility=-0.1)


if __name__ == "__main__":
    unittest.main()
