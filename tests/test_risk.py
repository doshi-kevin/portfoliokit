"""Tests for portfoliokit.risk (Module 3)."""

import unittest

import numpy as np
import pandas as pd

import portfoliokit as pk
from portfoliokit import risk
from portfoliokit.exceptions import InsufficientDataError, InvalidInputError


class TestReturns(unittest.TestCase):
    def test_simple_and_log(self):
        prices = pd.Series([100.0, 110.0, 99.0])
        np.testing.assert_allclose(pk.simple_returns(prices), [0.10, -0.10])
        np.testing.assert_allclose(pk.log_returns(prices), np.log([1.1, 0.9]))

    def test_dataframe_input(self):
        prices = pd.DataFrame({"A": [1.0, 2.0, 4.0], "B": [10.0, 5.0, 5.0]})
        out = pk.simple_returns(prices)
        self.assertEqual(out.shape, (2, 2))
        np.testing.assert_allclose(out["A"], [1.0, 1.0])

    def test_cumulative(self):
        np.testing.assert_allclose(pk.cumulative_returns([0.1, 0.1]), [0.1, 0.21])

    def test_errors(self):
        with self.assertRaises(InvalidInputError):
            pk.simple_returns([100, 0, 50])
        with self.assertRaises(InsufficientDataError):
            pk.simple_returns([100.0])
        with self.assertRaises(InvalidInputError):
            pk.log_returns([1, -1, 2])


class TestMetrics(unittest.TestCase):
    def setUp(self):
        self.r = pd.Series([0.01, -0.02, 0.015, 0.005, -0.01, 0.02, -0.005, 0.01])

    def test_annualized_return(self):
        constant = pd.Series([0.001] * 252)
        self.assertAlmostEqual(pk.annualized_return(constant), 1.001 ** 252 - 1)

    def test_volatility(self):
        self.assertAlmostEqual(pk.annualized_volatility(self.r), self.r.std() * np.sqrt(252))
        self.assertAlmostEqual(pk.annualized_volatility([0.01] * 10), 0.0)

    def test_sharpe(self):
        expected = self.r.mean() / self.r.std() * np.sqrt(252)
        self.assertAlmostEqual(pk.sharpe_ratio(self.r), expected)
        with_rf = pk.sharpe_ratio(self.r, risk_free_rate=0.05)
        self.assertLess(with_rf, expected)
        self.assertTrue(np.isnan(pk.sharpe_ratio([0.01] * 10)))
        with self.assertRaises(InvalidInputError):
            pk.sharpe_ratio(self.r, risk_free_rate="five percent")

    def test_sortino(self):
        downside = np.sqrt((self.r.clip(upper=0) ** 2).mean())
        self.assertAlmostEqual(pk.sortino_ratio(self.r), self.r.mean() / downside * np.sqrt(252))
        self.assertTrue(np.isnan(pk.sortino_ratio([0.01, 0.02, 0.03])))

    def test_drawdown(self):
        r = pd.Series([0.10, -0.50, 0.20])  # wealth 1.1 -> 0.55 -> 0.66
        self.assertAlmostEqual(pk.max_drawdown(r), -0.5)
        dd = pk.drawdown_series(r)
        self.assertAlmostEqual(dd.iloc[-1], 0.66 / 1.1 - 1)
        self.assertAlmostEqual(pk.max_drawdown([-0.1, 0.05]), -0.1)  # loss from initial capital counts
        self.assertEqual(pk.max_drawdown([0.01, 0.02]), 0.0)
        self.assertTrue(np.isnan(pk.calmar_ratio([0.01, 0.02])))

    def test_var_cvar(self):
        r = pd.Series(np.linspace(-0.05, 0.05, 101))
        self.assertAlmostEqual(pk.value_at_risk(r, 0.95), 0.045, places=6)
        self.assertGreaterEqual(pk.conditional_var(r, 0.95), pk.value_at_risk(r, 0.95))
        normal = pd.Series(np.random.default_rng(0).normal(0, 0.01, 200_000))
        self.assertAlmostEqual(pk.value_at_risk(normal, 0.99, "parametric"), 0.02326, places=3)
        with self.assertRaises(InvalidInputError):
            pk.value_at_risk(r, confidence=95)
        with self.assertRaises(InvalidInputError):
            pk.value_at_risk(r, method="monte-carlo")

    def test_norm_ppf(self):
        for p, z in [(0.5, 0.0), (0.95, 1.644854), (0.01, -2.326348), (0.001, -3.090232)]:
            self.assertAlmostEqual(risk._norm_ppf(p), z, places=5)

    def test_beta_alpha(self):
        rng = np.random.default_rng(1)
        market = pd.Series(rng.normal(0.0005, 0.01, 500))
        asset = 2 * market + 0.0001
        self.assertAlmostEqual(pk.beta(asset, market), 2.0)
        self.assertAlmostEqual(pk.alpha(asset, market), 0.0001 * 252)
        self.assertAlmostEqual(pk.beta(market, market), 1.0)
        with self.assertRaises(InvalidInputError):
            pk.beta(asset, [0.0] * 500)
        with self.assertRaises(InvalidInputError):
            pk.beta(asset, [0.1, 0.2])

    def test_dataframe_metrics_return_series(self):
        prices = pk.generate_sample_prices(["A", "B"], periods=300)
        returns = pk.simple_returns(prices)
        for fn in (pk.annualized_return, pk.annualized_volatility, pk.sharpe_ratio, pk.max_drawdown,
                   pk.value_at_risk, pk.conditional_var):
            with self.subTest(fn=fn.__name__):
                out = fn(returns)
                self.assertIsInstance(out, pd.Series)
                self.assertEqual(list(out.index), ["A", "B"])
                self.assertAlmostEqual(out["A"], fn(returns["A"]))

    def test_performance_summary(self):
        returns = pk.simple_returns(pk.generate_sample_prices(["A", "B"], periods=300))
        table = pk.performance_summary(returns, benchmark_returns=returns["A"], risk_free_rate=0.02)
        self.assertIn("Sharpe Ratio", table.index)
        self.assertIn("Beta", table.index)
        self.assertAlmostEqual(table.loc["Beta", "A"], 1.0)
        self.assertEqual(list(table.columns), ["A", "B"])


if __name__ == "__main__":
    unittest.main()
