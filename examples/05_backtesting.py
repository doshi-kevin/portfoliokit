"""Example 5 - Backtest trading strategies against buy-and-hold.

Run:  python examples/05_backtesting.py
"""

import pandas as pd

import portfoliokit as pk
from portfoliokit import visualization as viz
from _common import banner, out

pd.set_option("display.float_format", "{:.4f}".format)

spy = pk.get_prices("SPY", start="2015-01-01", end="2025-12-01", fallback_to_sample=True)["SPY"]

strategies = {
    "SMA 50/200": pk.sma_crossover_positions(spy, 50, 200),
    "RSI 30/70": pk.rsi_positions(spy, 14, 30, 70),
    "Bollinger": pk.bollinger_positions(spy, 20, 2),
}

banner("Strategy comparison (10 bps transaction cost)")
print(pk.compare_strategies(spy, strategies, transaction_cost=0.001))

result = pk.run_backtest(spy, strategies["SMA 50/200"], name="SMA 50/200")
print("\n", result)
viz.plot_backtest(result, save_path=out("05_backtest.png"))

banner("Sensitivity to trading costs (RSI strategy)")
for cost in (0.0, 0.001, 0.005, 0.01):
    res = pk.run_backtest(spy, strategies["RSI 30/70"], transaction_cost=cost)
    print(f"cost {cost:.2%}: final value ${res.equity.iloc[-1]:,.0f}")
