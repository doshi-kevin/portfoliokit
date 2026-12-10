# portfoliokit

**Stock portfolio risk and strategy analysis in Python, built only on pandas, numpy, matplotlib, datetime and yfinance.**

`portfoliokit` takes you from raw market data to investment decisions in a few lines of code:

```
 Yahoo! Finance / CSV ──► data ──► indicators ──► backtest
                            │                       │
                            └──► risk ──► portfolio ┘──► visualization
```

| Module | What it does |
|---|---|
| `portfoliokit.data` | Download prices from Yahoo! Finance (with retries), load and save CSV files, clean messy data, generate synthetic prices for offline use |
| `portfoliokit.indicators` | SMA, EMA, RSI (Wilder), MACD, Bollinger Bands, rate of change, golden/death-cross signals, plain-language trend summary |
| `portfoliokit.risk` | Simple/log/cumulative returns, annualized return and volatility, Sharpe, Sortino, Calmar, max drawdown, historical and parametric VaR, CVaR, beta, Jensen's alpha, one-call performance table |
| `portfoliokit.portfolio` | `Portfolio` class: expected return/risk, risk contribution, Monte Carlo efficient frontier, max-Sharpe and min-variance portfolios, growth of $10k with or without rebalancing |
| `portfoliokit.backtest` | Backtest trading rules (SMA crossover, RSI, Bollinger, or your own) against buy-and-hold, with transaction costs and **no look-ahead bias** |
| `portfoliokit.visualization` | 9 ready-made charts: price history, technical dashboard, return distribution with VaR, drawdown, correlation heatmap, efficient frontier, weights, backtest equity curve, growth comparison |

**Who it's for:** finance students, individual investors and analysts who want clear, well-documented risk and portfolio tools without pulling in a heavy framework.

---

## 1. Installation

Requires **Python 3.9+**.

```bash
# 1. get the code (unzip the submission or clone the repository), then:
cd portfoliokit-project

# 2. (recommended) create a virtual environment
python -m venv .venv
# Windows:   .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate

# 3. install the package and its four dependencies
pip install -e .
# or just the dependencies:  pip install -r requirements.txt
```

Check that it works:

```bash
python -c "import portfoliokit as pk; print(pk.__version__)"     # 1.0.0
python -m unittest discover -s tests -t .                        # 67 tests, OK
```

Dependencies: `pandas`, `numpy`, `matplotlib`, `yfinance` (plus Python's built-in `datetime`). Nothing else.

---

## 2. Quick start

```python
import portfoliokit as pk
from portfoliokit import visualization as viz

# 1) Data: download and clean adjusted close prices
prices = pk.get_prices(["AAPL", "MSFT", "JPM", "XOM", "SPY"], start="2021-01-01")

# 2) Risk: one table with every key metric, SPY as the benchmark
returns = pk.simple_returns(prices)
print(pk.performance_summary(returns, benchmark_returns=returns["SPY"], risk_free_rate=0.04))

# 3) Indicators: trend snapshot for one stock
print(pk.trend_summary(prices["AAPL"]))
# {'last_price': 277.88, 'sma_50': 261.55, 'sma_200': 225.97, 'trend': 'uptrend', 'rsi': 68.4, 'rsi_state': 'neutral'}

# 4) Portfolio: optimize the weights
pf = pk.Portfolio(prices.drop(columns="SPY"), risk_free_rate=0.04)
best = pf.max_sharpe_portfolio()
print(pk.Portfolio.weights_from(best, pf.tickers))

# 5) Backtest: does a 50/200-day moving-average rule beat buy-and-hold?
result = pk.run_backtest(prices["SPY"], pk.sma_crossover_positions(prices["SPY"], 50, 200))
print(result.summary())

# 6) Charts
viz.plot_technical_dashboard(prices["AAPL"], save_path="aapl.png")
viz.plot_efficient_frontier(pf.simulate_random_portfolios(10_000), best)
```

Sample output of step 2 (real data, Jan 2021 – Nov 2025):

```
                     AAPL    MSFT     JPM     XOM     SPY
Annual Return      0.1765  0.1915  0.2373  0.2858  0.1499
Annual Volatility  0.2806  0.2584  0.2426  0.2715  0.1723
Sharpe Ratio       0.5763  0.6524  0.8341  0.9148  0.6646
Sortino Ratio      0.8487  0.9598  1.2165  1.3335  0.9565
Max Drawdown      -0.3336 -0.3715 -0.3877 -0.2051 -0.2450
Calmar Ratio       0.5290  0.5156  0.6121  1.3935  0.6118
VaR 95% (daily)    0.0286  0.0264  0.0231  0.0270  0.0167
CVaR 95% (daily)   0.0391  0.0357  0.0349  0.0374  0.0249
Beta               1.2389  1.1437  0.8828  0.5430  1.0000
Alpha (annual)     0.0199  0.0377  0.1013  0.1862  0.0000
```

> **No internet?** Use `pk.get_prices(..., fallback_to_sample=True)` to automatically switch to realistic synthetic prices (with a warning), or call `pk.generate_sample_prices(["AAA", "BBB"])` directly.

---

## 3. Usage guide by module

### 3.1 Data (`portfoliokit.data`)

```python
prices = pk.fetch_prices("AAPL MSFT", start="2023-01-01", end="2024-01-01")   # raw download
prices = pk.fetch_prices(["AAPL"], "2023-01-01", interval="1wk", field="Close")
clean  = pk.clean_prices(prices, fill_method="ffill", max_missing_frac=0.2)    # fix gaps
pk.save_csv(clean, "prices.csv")
again  = pk.load_csv("prices.csv")                                            # offline reuse
fake   = pk.generate_sample_prices(["A", "B"], periods=252, annual_return=[0.1, 0.05],
                                   annual_volatility=[0.3, 0.1], correlation=0.4, seed=1)
```

`clean_prices` removes duplicate dates, treats non-positive prices as errors, drops tickers that are mostly empty (with a warning), and fills the remaining gaps.

### 3.2 Technical indicators (`portfoliokit.indicators`)

```python
close = prices["AAPL"]
pk.sma(close, 50); pk.ema(close, 20); pk.rsi(close, 14)
pk.macd(close)                 # DataFrame: MACD, Signal, Histogram
pk.bollinger_bands(close)      # DataFrame: Middle, Upper, Lower, PercentB
pk.rate_of_change(close, 10)
signals = pk.crossover_signals(pk.sma(close, 50), pk.sma(close, 200))   # +1 golden, -1 death
pk.trend_summary(close)
```

### 3.3 Risk metrics (`portfoliokit.risk`)

Pass a **Series** (one asset) to get a number, or a **DataFrame** to get one value per column.

```python
r = pk.simple_returns(prices)
pk.annualized_return(r); pk.annualized_volatility(r)
pk.sharpe_ratio(r, risk_free_rate=0.04); pk.sortino_ratio(r)
pk.max_drawdown(r); pk.drawdown_series(r); pk.calmar_ratio(r)
pk.value_at_risk(r, 0.99, method="historical")     # or "parametric"
pk.conditional_var(r, 0.99)
pk.beta(r["AAPL"], r["SPY"]); pk.alpha(r["AAPL"], r["SPY"], risk_free_rate=0.04)
pk.performance_summary(r, benchmark_returns=r["SPY"])
```

### 3.4 Portfolio (`portfoliokit.Portfolio`)

```python
pf = pk.Portfolio(prices, weights={"AAPL": 0.4, "MSFT": 0.4, "JPM": 0.2}, risk_free_rate=0.04)
pf.expected_return(); pf.volatility(); pf.sharpe()
pf.risk_contribution()                     # who drives portfolio risk?
pf.correlation_matrix
pf.summary(benchmark_returns=spy_returns)

sims = pf.simulate_random_portfolios(20_000, seed=42)   # efficient-frontier cloud
best = pf.max_sharpe_portfolio()                        # Series: Return, Volatility, Sharpe, weights
safe = pf.min_variance_portfolio()                      # exact formula when allow_short=True

pf.simulate_growth(10_000, rebalance="quarterly")      # "none", "monthly", "quarterly", "yearly"
```

### 3.5 Backtesting (`portfoliokit.backtest`)

```python
spy = prices["SPY"]
result = pk.run_backtest(spy, pk.sma_crossover_positions(spy, 50, 200),
                         initial_capital=10_000, transaction_cost=0.001, name="SMA 50/200")
result.summary(); result.equity; result.trades

pk.compare_strategies(spy, {
    "SMA 50/200": pk.sma_crossover_positions(spy),
    "RSI 30/70":  pk.rsi_positions(spy),
    "Bollinger":  pk.bollinger_positions(spy),
})

# your own rule: any Series of positions in [-1, 1] aligned with the prices
my_rule = (pk.rsi(spy) < 40).astype(float)
pk.run_backtest(spy, my_rule)
```

A signal computed from day *t*'s close is only traded from day *t + 1*, so the backtest never uses information it would not have had at the time.

### 3.6 Visualization (`portfoliokit.visualization`)

Every function returns a matplotlib `Figure` and accepts `ax=` (to draw into your own layout) and `save_path=` (to save a PNG).

```python
from portfoliokit import visualization as viz
viz.plot_prices(prices, normalize=True)
viz.plot_technical_dashboard(prices["AAPL"])
viz.plot_returns_distribution(r["AAPL"], confidence=0.95)
viz.plot_drawdown(r)
viz.plot_correlation_heatmap(r)
viz.plot_efficient_frontier(sims, best, safe, current=(pf.volatility(), pf.expected_return()))
viz.plot_weights(pf.risk_contribution(), "Risk Contribution")
viz.plot_backtest(result)
viz.plot_growth([pf.simulate_growth(rebalance=x) for x in ("none", "quarterly")])
```

---

## 4. Examples and use cases

Runnable scripts are in [`examples/`](examples/). Charts are saved to `examples/output/`.

| Script | Use case |
|---|---|
| `01_quickstart.py` | *"How have my 5 stocks done compared with the market?"* Full metric table and charts |
| `02_technical_analysis.py` | *"Is AAPL trending up, and is it overbought?"* Indicators, crossovers, dashboard |
| `03_risk_analysis.py` | *"How much could I lose in a bad day on TSLA vs KO?"* VaR vs CVaR, fat tails, beta |
| `04_portfolio_optimization.py` | *"What weights give the best risk/return, and should I rebalance?"* |
| `05_backtesting.py` | *"Would the 50/200-day moving-average rule have beaten buy-and-hold?"* Effect of trading costs |
| `06_error_handling.py` | 13 common mistakes, each caught with a clear message |

```bash
cd examples
python 01_quickstart.py
```

---

## 5. Error handling

All errors raised by the package share one base class, so you can catch any of them with a single `except`:

```
PortfolioKitError
├── InvalidInputError      (also a ValueError) wrong type or value, e.g. window=-5, weights sum to 0.9
├── DataFetchError         no internet, unknown ticker, missing or unreadable CSV
└── InsufficientDataError  e.g. a 200-day average requested on 50 days of data
```

```python
from portfoliokit import PortfolioKitError
try:
    pk.Portfolio(prices, weights=[0.5, 0.3, 0.1])
except PortfolioKitError as err:
    print(err)        # weights must sum to 1, but they sum to 0.900000.
```

How the package protects you:

* **Validate early.** Every public function checks its arguments first (types, ranges, lengths, dates), using shared helpers in `portfoliokit/validation.py`.
* **Translate low-level errors.** `try`/`except` blocks catch `TypeError`, `ValueError`, `FileNotFoundError`, `pd.errors.ParserError`, `np.linalg.LinAlgError`, network exceptions and so on, and re-raise them as clear package errors that keep the original cause (`raise ... from exc`).
* **Degrade instead of failing.** Unknown tickers are dropped with a warning while valid ones are kept. Yahoo! rate limits trigger automatic retries with exponential back-off. Optionally, the package can fall back to synthetic data when offline.
* **Handle numeric edge cases.** Zero volatility gives a `NaN` Sharpe ratio instead of a division error. RSI is defined for flat or one-way prices. A singular covariance matrix gives a clear message.

---

## 6. Testing

```bash
python -m unittest discover -s tests -t . -v
```

The 67 unit tests (stdlib `unittest`) cover every module. They include known-value checks (for example, RSI against the published StockCharts example, beta = 2 for a 2x-leveraged series, and VaR on a uniform grid), tests for every error path, and **mocked yfinance downloads**, so the suite runs offline in under a second.

---

## 7. Project layout

```
portfoliokit/            the package
  __init__.py            public API
  exceptions.py          error hierarchy
  validation.py          shared input checks
  data.py                Module 1: data acquisition & cleaning
  indicators.py          Module 2: technical indicators
  risk.py                Module 3: returns & risk metrics
  portfolio.py           Module 4: portfolio analysis & optimization
  backtest.py            Module 5: strategy backtesting
  visualization.py       Module 6: charts
tests/                   unit tests (unittest)
examples/                runnable use-case scripts
docs/API_REFERENCE.md    every public function and parameter
deliverables/            proposal, final report, presentation, presentation video
pyproject.toml           packaging metadata
```

---

## 8. Team and contributions

| Member | Responsibility |
|---|---|
| Kevin Doshi | `data.py`, `validation.py`, `exceptions.py`, `risk.py`: data pipeline, error-handling framework, risk metrics |
| Sanjavan Ghodasara | `indicators.py`, `backtest.py`, `visualization.py`: technical analysis, strategy engine, charts |
| Smit Vaishnav | `portfolio.py`, test suite, examples, documentation: portfolio optimization and quality assurance |

## 9. Disclaimer

This package is for education only. It is not investment advice. Past performance, and especially backtested performance, does not guarantee future results.

License: [MIT](LICENSE).
