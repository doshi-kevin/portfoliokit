"""Example 1 - Quick start: download prices, compute key metrics, plot.

Run:  python examples/01_quickstart.py
"""

import pandas as pd

import portfoliokit as pk
from portfoliokit import visualization as viz
from _common import banner, out

pd.set_option("display.float_format", "{:.4f}".format)

TICKERS = ["AAPL", "MSFT", "JPM", "XOM", "SPY"]

banner("1. Download & clean prices (falls back to sample data when offline)")
prices = pk.get_prices(TICKERS, start="2021-01-01", end="2025-12-01", fallback_to_sample=True)
print(prices.tail())

banner("2. Daily returns and a full performance table (benchmark = SPY)")
returns = pk.simple_returns(prices)
print(pk.performance_summary(returns, benchmark_returns=returns["SPY"], risk_free_rate=0.04))

banner("3. Charts")
viz.plot_prices(prices, normalize=True, title="Growth of $100", save_path=out("01_prices.png"))
viz.plot_drawdown(returns[["AAPL", "SPY"]], save_path=out("01_drawdown.png"))
print("Charts saved to examples/output/")
