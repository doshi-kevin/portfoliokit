"""Example 3 - Risk analysis: VaR, CVaR, drawdowns, beta.

Run:  python examples/03_risk_analysis.py
"""

import portfoliokit as pk
from portfoliokit import visualization as viz
from _common import banner, out

prices = pk.get_prices(["TSLA", "KO", "SPY"], start="2021-01-01", end="2025-12-01", fallback_to_sample=True)
returns = pk.simple_returns(prices)

banner("Value-at-Risk: historical vs parametric (normal)")
for ticker in returns:
    hist = pk.value_at_risk(returns[ticker], 0.99, "historical")
    para = pk.value_at_risk(returns[ticker], 0.99, "parametric")
    cvar = pk.conditional_var(returns[ticker], 0.99)
    print(f"{ticker:>5}: 99% VaR hist={hist:.2%}  normal={para:.2%}  CVaR={cvar:.2%}")
print("Historical VaR > normal VaR means fat tails: the normal model underestimates crash risk.")

banner("What does a 95% VaR mean in dollars for a $50,000 TSLA position?")
var95 = pk.value_at_risk(returns["TSLA"], 0.95)
print(f"On 19 out of 20 days, the loss should not exceed ${50_000 * var95:,.0f}.")

banner("Market sensitivity")
print("Beta  :", pk.beta(returns[["TSLA", "KO"]], returns["SPY"]).round(2).to_dict())
print("Alpha :", pk.alpha(returns[["TSLA", "KO"]], returns["SPY"], 0.04).round(4).to_dict())

viz.plot_returns_distribution(returns["TSLA"], confidence=0.95, save_path=out("03_tsla_var.png"))
viz.plot_drawdown(returns, save_path=out("03_drawdown.png"))
viz.plot_correlation_heatmap(returns, save_path=out("03_correlation.png"))
print("\nCharts saved to examples/output/")
