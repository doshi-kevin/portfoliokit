"""Example 4 - Build, analyse and optimize a portfolio.

Run:  python examples/04_portfolio_optimization.py
"""

import portfoliokit as pk
from portfoliokit import visualization as viz
from _common import banner, out

TICKERS = ["AAPL", "MSFT", "JNJ", "XOM", "GLD", "TLT"]
prices = pk.get_prices(TICKERS, start="2020-01-01", end="2025-12-01", fallback_to_sample=True)
spy = pk.simple_returns(pk.get_prices("SPY", "2020-01-01", "2025-12-01", fallback_to_sample=True)["SPY"])

pf = pk.Portfolio(prices, weights={"AAPL": 0.3, "MSFT": 0.3, "JNJ": 0.1, "XOM": 0.1, "GLD": 0.1, "TLT": 0.1},
                  risk_free_rate=0.04)
print(pf)

banner("Current portfolio")
print(f"Expected return {pf.expected_return():.2%}, volatility {pf.volatility():.2%}, Sharpe {pf.sharpe():.2f}")
print("\nRisk contribution (who drives the risk?):")
print(pf.risk_contribution().map("{:.1%}".format).to_string())
print("\nFull summary vs SPY:")
print(pf.summary(benchmark_returns=spy).round(4).to_string())

banner("Optimization (Monte Carlo, long-only)")
sims = pf.simulate_random_portfolios(20_000, seed=42)
best = pf.max_sharpe_portfolio(20_000)
safe = pf.min_variance_portfolio(20_000)
print("Max-Sharpe weights:\n", pk.Portfolio.weights_from(best, pf.tickers).map("{:.1%}".format).to_string())
print(f"-> return {best['Return']:.2%}, vol {best['Volatility']:.2%}, Sharpe {best['Sharpe']:.2f}")
print("Min-volatility weights:\n", pk.Portfolio.weights_from(safe, pf.tickers).map("{:.1%}".format).to_string())

banner("Does rebalancing matter? Growth of $10,000")
growth = [pf.simulate_growth(10_000, rebalance=r) for r in ("none", "monthly", "quarterly")]
for g in growth:
    print(f"{g.name:>25}: ${g.iloc[-1]:,.0f}")

viz.plot_efficient_frontier(sims, best, safe, current=(pf.volatility(), pf.expected_return()),
                            save_path=out("04_frontier.png"))
viz.plot_weights(pk.Portfolio.weights_from(best, pf.tickers), "Max-Sharpe Weights", save_path=out("04_weights.png"))
viz.plot_weights(pf.risk_contribution(), "Risk Contribution (current)", save_path=out("04_risk_contrib.png"))
viz.plot_growth(growth, save_path=out("04_growth.png"))
print("\nCharts saved to examples/output/")
