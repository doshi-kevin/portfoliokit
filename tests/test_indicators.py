"""Tests for portfoliokit.indicators (Module 2)."""

import unittest

import numpy as np
import pandas as pd

import portfoliokit as pk
from portfoliokit.exceptions import InsufficientDataError, InvalidInputError


class TestMovingAverages(unittest.TestCase):
    def test_sma_known_values(self):
        out = pk.sma([1, 2, 3, 4, 5], window=2)
        self.assertTrue(np.isnan(out.iloc[0]))
        self.assertEqual(out.iloc[1:].tolist(), [1.5, 2.5, 3.5, 4.5])

    def test_sma_preserves_index(self):
        s = pd.Series([1.0, 2, 3], index=pd.bdate_range("2024-01-01", periods=3))
        self.assertTrue(pk.sma(s, 2).index.equals(s.index))

    def test_ema_constant_series(self):
        out = pk.ema([5.0] * 30, span=10)
        self.assertTrue(np.allclose(out.dropna(), 5.0))
        self.assertEqual(out.isna().sum(), 9)

    def test_ema_reacts_faster_than_sma(self):
        prices = [10.0] * 20 + [20.0] * 5
        self.assertGreater(pk.ema(prices, 10).iloc[-1], pk.sma(prices, 10).iloc[-1])

    def test_errors(self):
        with self.assertRaises(InvalidInputError):
            pk.sma([1, 2, 3], window=0)
        with self.assertRaises(InvalidInputError):
            pk.sma(["a", "b"], window=1)
        with self.assertRaises(InsufficientDataError):
            pk.sma([1, 2, 3], window=10)
        with self.assertRaises(InvalidInputError):
            pk.ema("prices", span=3)


class TestMomentum(unittest.TestCase):
    def test_rsi_bounds_and_extremes(self):
        up = pk.rsi(np.arange(1, 40, dtype=float))
        self.assertAlmostEqual(up.iloc[-1], 100.0)
        down = pk.rsi(np.arange(40, 1, -1, dtype=float))
        self.assertAlmostEqual(down.iloc[-1], 0.0)
        flat = pk.rsi([5.0] * 30)
        self.assertAlmostEqual(flat.iloc[-1], 50.0)
        rand = pk.rsi(pk.generate_sample_prices(["A"], periods=300)["A"]).dropna()
        self.assertTrue(((rand >= 0) & (rand <= 100)).all())

    def test_rsi_matches_published_wilder_example(self):
        # StockCharts.com "RSI" ChartSchool worked example (values rounded there).
        closes = [44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84, 46.08, 45.89,
                  46.03, 45.61, 46.28, 46.28, 46.00, 46.03, 46.41, 46.22, 45.64]
        expected = [70.53, 66.32, 66.55, 69.41, 66.36, 57.97]
        np.testing.assert_allclose(pk.rsi(closes).iloc[14:], expected, atol=0.15)

    def test_rsi_warmup(self):
        out = pk.rsi(np.arange(1, 40, dtype=float), window=14)
        self.assertEqual(out.isna().sum(), 14)

    def test_macd(self):
        prices = pk.generate_sample_prices(["A"], periods=100)["A"]
        out = pk.macd(prices)
        self.assertEqual(list(out.columns), ["MACD", "Signal", "Histogram"])
        valid = out.dropna()
        np.testing.assert_allclose(valid["Histogram"], valid["MACD"] - valid["Signal"])
        with self.assertRaises(InvalidInputError):
            pk.macd(prices, fast=26, slow=12)

    def test_rate_of_change(self):
        out = pk.rate_of_change([100, 110, 121], window=1)
        np.testing.assert_allclose(out.iloc[1:], [10.0, 10.0])


class TestBandsAndSignals(unittest.TestCase):
    def test_bollinger(self):
        prices = pk.generate_sample_prices(["A"], periods=80)["A"]
        bands = pk.bollinger_bands(prices, window=20, num_std=2)
        valid = bands.dropna()
        self.assertTrue((valid["Upper"] >= valid["Middle"]).all())
        self.assertTrue((valid["Lower"] <= valid["Middle"]).all())
        pd.testing.assert_series_equal(bands["Middle"], pk.sma(prices, 20), check_names=False)
        with self.assertRaises(InvalidInputError):
            pk.bollinger_bands(prices, num_std=-1)

    def test_crossover(self):
        fast = pd.Series([1, 2, 3, 2, 1, 2, 3], dtype=float)
        slow = pd.Series([2, 2, 2, 2, 2, 2, 2], dtype=float)
        sig = pk.crossover_signals(fast, slow)
        self.assertEqual(sig.tolist(), [0, 0, 1, -1, 0, 0, 1])

    def test_crossover_ignores_nan_warmup(self):
        fast = pd.Series([np.nan, 3, 3], dtype=float)
        slow = pd.Series([np.nan, 2, 2], dtype=float)
        self.assertEqual(pk.crossover_signals(fast, slow).tolist(), [0, 0, 0])

    def test_crossover_errors(self):
        with self.assertRaises(InvalidInputError):
            pk.crossover_signals([1, 2, 3], [1, 2])
        a = pd.Series([1.0, 2.0], index=[0, 1])
        b = pd.Series([1.0, 2.0], index=[5, 6])
        with self.assertRaises(InvalidInputError):
            pk.crossover_signals(a, b)

    def test_trend_summary(self):
        prices = pd.Series(np.linspace(50, 150, 260))
        summary = pk.trend_summary(prices)
        self.assertEqual(summary["trend"], "uptrend")
        self.assertEqual(summary["rsi_state"], "overbought")
        with self.assertRaises(InvalidInputError):
            pk.trend_summary(prices, short_window=200, long_window=50)


if __name__ == "__main__":
    unittest.main()
