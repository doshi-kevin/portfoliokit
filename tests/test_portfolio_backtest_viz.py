"""Tests for portfoliokit.portfolio, backtest and visualization (Modules 4-6)."""

import os
import tempfile
import unittest

import matplotlib

matplotlib.use("Agg")  # headless backend for tests
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import portfoliokit as pk  # noqa: E402
from portfoliokit import visualization as viz  # noqa: E402
from portfoliokit.exceptions import InvalidInputError, PortfolioKitError  # noqa: E402


class TestPortfolio(unittest.TestCase):
    def setUp(self):
        self.prices = pk.generate_sample_prices(
            ["A", "B", "C"], periods=500, annual_return=[0.12, 0.06, 0.03],
            annual_volatility=[0.30, 0.15, 0.05], correlation=0.2, seed=7,
        )
        self.pf = pk.Portfolio(self.prices, weights=[0.5, 0.3, 0.2])

    def test_construction_and_weights(self):
        self.assertEqual(self.pf.tickers, ["A", "B", "C"])
        np.testing.assert_allclose(pk.Portfolio(self.prices).weights, [1 / 3] * 3)
        self.pf.set_weights({"a": 0.6, "B": 0.4})
        np.testing.assert_allclose(self.pf.weights, [0.6, 0.4, 0.0])
        self.assertIn("A=60.0%", repr(self.pf))

    def test_construction_errors(self):
        with self.assertRaises(InvalidInputError):
            pk.Portfolio(self.prices["A"])  # Series, not DataFrame
        with self.assertRaises(InvalidInputError):
            pk.Portfolio(self.prices[["A"]])
        with self.assertRaises(InvalidInputError):
            pk.Portfolio(self.prices, weights=[0.5, 0.5])
        with self.assertRaises(InvalidInputError):
            pk.Portfolio(self.prices, weights=[1.2, -0.1, -0.1])
        with self.assertRaises(InvalidInputError):
            pk.Portfolio(self.prices, weights={"ZZZ": 1.0})

    def test_statistics_match_matrix_algebra(self):
        w = np.array([0.5, 0.3, 0.2])
        mu = self.pf.returns.mean().to_numpy() * 252
        cov = self.pf.returns.cov().to_numpy() * 252
        self.assertAlmostEqual(self.pf.expected_return(), w @ mu)
        self.assertAlmostEqual(self.pf.volatility(), np.sqrt(w @ cov @ w))
        self.assertAlmostEqual(self.pf.sharpe(), (w @ mu) / np.sqrt(w @ cov @ w))
        port = self.pf.portfolio_returns()
        self.assertAlmostEqual(port.std() * np.sqrt(252), self.pf.volatility())

    def test_risk_contribution_sums_to_one(self):
        rc = self.pf.risk_contribution()
        self.assertAlmostEqual(rc.sum(), 1.0)
        self.assertGreater(rc["A"], 0.5)  # high-volatility asset dominates risk

    def test_simulation_and_optimizers(self):
        sims = self.pf.simulate_random_portfolios(2000, seed=0)
        self.assertEqual(len(sims), 2000)
        np.testing.assert_allclose(sims[["A", "B", "C"]].sum(axis=1), 1.0)
        best = self.pf.max_sharpe_portfolio(5000)
        self.assertGreaterEqual(best["Sharpe"], sims["Sharpe"].max() - 1e-9)
        low = self.pf.min_variance_portfolio(5000)
        self.assertLessEqual(low["Volatility"], sims["Volatility"].min() + 1e-3)
        self.assertGreater(low["C"], 0.5)  # lowest-vol asset gets most weight
        weights = pk.Portfolio.weights_from(best, self.pf.tickers)
        self.assertAlmostEqual(weights.sum(), 1.0)
        with self.assertRaises(InvalidInputError):
            self.pf.simulate_random_portfolios(0)

    def test_analytic_min_variance_beats_simulation(self):
        short_pf = pk.Portfolio(self.prices, allow_short=True)
        exact = short_pf.min_variance_portfolio()
        self.assertAlmostEqual(exact[["A", "B", "C"]].sum(), 1.0)
        self.assertLessEqual(exact["Volatility"], self.pf.min_variance_portfolio(5000)["Volatility"] + 1e-12)

    def test_growth_and_rebalancing(self):
        hold = self.pf.simulate_growth(10_000)
        monthly = self.pf.simulate_growth(10_000, rebalance="monthly")
        self.assertEqual(hold.iloc[0], 10_000)
        self.assertEqual(len(hold), len(self.prices))
        manual = 10_000 * (self.prices.iloc[-1] / self.prices.iloc[0] * self.pf.weights).sum()
        self.assertAlmostEqual(hold.iloc[-1], manual, places=6)  # buy-and-hold = drift
        self.assertNotAlmostEqual(hold.iloc[-1], monthly.iloc[-1], places=2)
        with self.assertRaises(InvalidInputError):
            self.pf.simulate_growth(rebalance="weekly")
        with self.assertRaises(InvalidInputError):
            self.pf.simulate_growth(-5)

    def test_summary(self):
        summary = self.pf.summary(benchmark_returns=self.pf.returns["A"])
        self.assertIn("Beta", summary.index)


class TestBacktest(unittest.TestCase):
    def setUp(self):
        self.prices = pk.generate_sample_prices(["X"], periods=400, seed=3)["X"]

    def test_always_invested_matches_buy_and_hold(self):
        res = pk.run_backtest(self.prices, pd.Series(1.0, index=self.prices.index), transaction_cost=0)
        # target decided at the first close is held from the next period: equals buy-and-hold
        expected = 10_000 * self.prices.iloc[-1] / self.prices.iloc[0]
        self.assertAlmostEqual(res.equity.iloc[-1], expected, places=6)
        self.assertEqual(res.trades, 1)

    def test_cash_only_stays_flat(self):
        res = pk.run_backtest(self.prices, pd.Series(0.0, index=self.prices.index))
        self.assertTrue((res.equity == 10_000).all())
        self.assertEqual(res.trades, 0)

    def test_no_lookahead(self):
        # Position decided on day t must not earn day t's return.
        prices = pd.Series([100.0, 200.0, 200.0])
        res = pk.run_backtest(prices, [0.0, 1.0, 1.0], transaction_cost=0)
        self.assertAlmostEqual(res.equity.iloc[-1], 10_000)

    def test_transaction_costs_reduce_returns(self):
        pos = pk.rsi_positions(self.prices)
        free = pk.run_backtest(self.prices, pos, transaction_cost=0)
        costly = pk.run_backtest(self.prices, pos, transaction_cost=0.01)
        self.assertLess(costly.equity.iloc[-1], free.equity.iloc[-1])

    def test_strategies_produce_valid_positions(self):
        for pos in (pk.sma_crossover_positions(self.prices, 20, 50), pk.rsi_positions(self.prices),
                    pk.bollinger_positions(self.prices)):
            self.assertTrue(pos.isin([0.0, 1.0]).all())
            self.assertEqual(len(pos), len(self.prices))

    def test_summary_and_compare(self):
        res = pk.run_backtest(self.prices, pk.sma_crossover_positions(self.prices, 20, 50), name="SMA")
        table = res.summary()
        self.assertEqual(list(table.columns), ["SMA", "Buy & Hold"])
        self.assertIn("Total Return", table.index)
        self.assertIn("SMA", repr(res))
        combined = pk.compare_strategies(self.prices, {"RSI": pk.rsi_positions(self.prices),
                                                       "BB": pk.bollinger_positions(self.prices)})
        self.assertEqual(list(combined.columns), ["RSI", "BB", "Buy & Hold"])

    def test_errors(self):
        with self.assertRaises(InvalidInputError):
            pk.run_backtest(self.prices, [1.0, 0.0])
        with self.assertRaises(InvalidInputError):
            pk.run_backtest(self.prices, pd.Series(2.0, index=self.prices.index))
        with self.assertRaises(InvalidInputError):
            pk.run_backtest(self.prices, pd.Series(1.0, index=self.prices.index), initial_capital=0)
        with self.assertRaises(InvalidInputError):
            pk.sma_crossover_positions(self.prices, 50, 20)
        with self.assertRaises(InvalidInputError):
            pk.rsi_positions(self.prices, lower=80, upper=20)
        with self.assertRaises(InvalidInputError):
            pk.compare_strategies(self.prices, {})


class TestVisualization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prices = pk.generate_sample_prices(["A", "B", "C"], periods=300)
        cls.returns = pk.simple_returns(cls.prices)
        cls.pf = pk.Portfolio(cls.prices)

    def tearDown(self):
        plt.close("all")

    def test_all_plots_return_figures(self):
        sims = self.pf.simulate_random_portfolios(200, seed=1)
        res = pk.run_backtest(self.prices["A"], pk.rsi_positions(self.prices["A"]))
        figures = [
            viz.plot_prices(self.prices, normalize=True),
            viz.plot_technical_dashboard(self.prices["A"]),
            viz.plot_returns_distribution(self.returns["A"]),
            viz.plot_drawdown(self.returns),
            viz.plot_correlation_heatmap(self.returns),
            viz.plot_efficient_frontier(sims, self.pf.max_sharpe_portfolio(500), self.pf.min_variance_portfolio(500),
                                        current=(self.pf.volatility(), self.pf.expected_return())),
            viz.plot_weights(self.pf.weights),
            viz.plot_backtest(res),
            viz.plot_growth([self.pf.simulate_growth(), self.pf.simulate_growth(rebalance="quarterly")]),
        ]
        for fig in figures:
            self.assertIsInstance(fig, matplotlib.figure.Figure)

    def test_existing_axes_and_saving(self):
        fig, ax = plt.subplots()
        out = viz.plot_prices(self.prices, ax=ax)
        self.assertIs(out, fig)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "chart.png")
            viz.plot_drawdown(self.returns, save_path=path)
            self.assertTrue(os.path.getsize(path) > 0)
            with self.assertRaises(PortfolioKitError):
                viz.plot_drawdown(self.returns, save_path=os.path.join(tmp, "missing_dir", "x.png"))

    def test_plot_errors(self):
        with self.assertRaises(InvalidInputError):
            viz.plot_correlation_heatmap(self.returns[["A"]])
        with self.assertRaises(InvalidInputError):
            viz.plot_efficient_frontier(pd.DataFrame({"x": [1]}))
        with self.assertRaises(InvalidInputError):
            viz.plot_backtest("not a result")
        with self.assertRaises(InvalidInputError):
            viz.plot_prices(self.prices, ax="not an axes")


if __name__ == "__main__":
    unittest.main()
