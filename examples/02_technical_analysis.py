"""Example 2 - Technical analysis of a single stock.

Run:  python examples/02_technical_analysis.py
"""

import portfoliokit as pk
from portfoliokit import visualization as viz
from _common import banner, out

prices = pk.get_prices("AAPL", start="2022-01-01", end="2025-12-01", fallback_to_sample=True)
aapl = prices["AAPL"]

banner("Latest indicator readings")
print(f"SMA(50)  = {pk.sma(aapl, 50).iloc[-1]:.2f}")
print(f"EMA(20)  = {pk.ema(aapl, 20).iloc[-1]:.2f}")
print(f"RSI(14)  = {pk.rsi(aapl).iloc[-1]:.1f}")
print(pk.macd(aapl).tail(3))
print(pk.bollinger_bands(aapl).tail(3))

banner("Trend summary")
for key, value in pk.trend_summary(aapl).items():
    print(f"  {key:>10}: {value}")

banner("Golden / death crosses (SMA 50 vs SMA 200)")
signals = pk.crossover_signals(pk.sma(aapl, 50), pk.sma(aapl, 200))
crosses = signals[signals != 0]
print(crosses.replace({1: "golden cross (bullish)", -1: "death cross (bearish)"}).to_string())

viz.plot_technical_dashboard(aapl, title="AAPL - Technical Dashboard", save_path=out("02_dashboard.png"))
print("\nDashboard saved to examples/output/02_dashboard.png")
