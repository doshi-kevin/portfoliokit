# portfoliokit API Reference

Version 1.0.0. Generated automatically from the docstrings by `tools/generate_api_docs.py`.

Everything listed here can be imported from the top-level package, for example `pk.sharpe_ratio` or `pk.Portfolio`, unless it is marked as module-only.

## Contents

- [Module 1 - Data](#module-1--data) (`portfoliokit.data`)
- [Module 2 - Technical indicators](#module-2--technical-indicators) (`portfoliokit.indicators`)
- [Module 3 - Risk metrics](#module-3--risk-metrics) (`portfoliokit.risk`)
- [Module 4 - Portfolio](#module-4--portfolio) (`portfoliokit.portfolio`)
- [Module 5 - Backtesting](#module-5--backtesting) (`portfoliokit.backtest`)
- [Module 6 - Visualization](#module-6--visualization) (`portfoliokit.visualization`)
- [Exceptions](#exceptions) (`portfoliokit.exceptions`)

## Module 1 - Data

`portfoliokit.data`

Module 1 - Data acquisition and cleaning.

Functions to download historical prices from Yahoo! Finance (via
``yfinance``), load/save prices from CSV files, clean real-world data problems
(missing values, bad prices, unusable tickers), and generate synthetic prices
for offline work and testing.

Every function returns a :class:`pandas.DataFrame` indexed by date with one
column per ticker - the common format consumed by all other modules.

### `fetch_prices(tickers: Union[str, Iterable[str]], start: Union[str, datetime.date, datetime.datetime, pandas.Timestamp], end: Union[str, datetime.date, datetime.datetime, pandas.Timestamp, NoneType] = None, interval: str = '1d', field: str = 'Close', auto_adjust: bool = True, retries: int = 2, retry_delay: float = 1.0) -> pandas.DataFrame`

```text
Download historical prices from Yahoo! Finance.

Parameters
----------
tickers : str or list of str
    One or more ticker symbols, e.g. ``"AAPL"`` or ``["AAPL", "MSFT"]``.
start, end : str, datetime.date or pandas.Timestamp
    Date range. ``end`` defaults to today.
interval : {"1d", "5d", "1wk", "1mo", "3mo"}
    Sampling frequency.
field : {"Close", "Open", "High", "Low", "Volume"}
    Which price field to return. With ``auto_adjust=True`` the close is
    adjusted for splits and dividends.
auto_adjust : bool
    Pass-through to ``yfinance.download``.
retries : int
    Extra download attempts after a failed or empty response. Yahoo!
    Finance occasionally rate-limits requests and returns nothing, so a
    short wait and retry usually succeeds.
retry_delay : float
    Seconds to wait before the first retry (doubles on each retry).

Returns
-------
pandas.DataFrame
    Dates as index, one column per ticker that returned data.

Raises
------
InvalidInputError
    Bad tickers, dates, interval or field.
DataFetchError
    Network failure, or no data returned for any ticker.

Notes
-----
Tickers that return no data are dropped with a ``UserWarning`` instead of
failing the whole download.
```

### `load_csv(path: str, date_column: str = 'Date', columns: Optional[Iterable[str]] = None) -> pandas.DataFrame`

```text
Load prices from a CSV file with a date column and one column per ticker.

Raises
------
DataFetchError
    If the file does not exist, cannot be parsed, or lacks ``date_column``.
InvalidInputError
    If requested ``columns`` are missing or the data is not numeric.
```

### `save_csv(prices: pandas.DataFrame, path: str) -> str`

```text
Save a price DataFrame to CSV (with a ``Date`` column) and return the path.
```

### `clean_prices(prices: pandas.DataFrame, fill_method: str = 'ffill', max_missing_frac: float = 0.2) -> pandas.DataFrame`

```text
Clean a price DataFrame so it is safe to analyse.

Steps:

1. Remove duplicated dates and sort the index.
2. Replace non-positive prices (data errors) with NaN.
3. Drop tickers whose fraction of missing values exceeds
   ``max_missing_frac`` (with a warning).
4. Fill remaining gaps (``"ffill"`` = carry last price forward,
   ``"interpolate"`` = linear interpolation, ``"drop"`` = drop rows).
5. Drop any leading rows that are still incomplete.

Raises
------
InvalidInputError
    Bad arguments.
InsufficientDataError
    If nothing usable remains after cleaning.
```

### `generate_sample_prices(tickers: Union[str, Iterable[str]] = ('AAA', 'BBB', 'CCC'), start: Union[str, datetime.date, datetime.datetime, pandas.Timestamp] = '2022-01-03', periods: int = 504, annual_return: Union[float, Iterable[float]] = 0.08, annual_volatility: Union[float, Iterable[float]] = 0.2, start_price: float = 100.0, correlation: float = 0.3, seed: Optional[int] = 42) -> pandas.DataFrame`

```text
Generate synthetic correlated prices with geometric Brownian motion.

Useful for learning, offline demos and reproducible unit tests.

Parameters
----------
tickers : str or list of str
    Column names of the generated prices.
start : date-like
    First business day.
periods : int
    Number of business days to simulate (252 ~ one year).
annual_return, annual_volatility : float or list of float
    Drift and volatility, either shared or one per ticker.
start_price : float
    Initial price of every asset.
correlation : float
    Pairwise correlation of daily shocks, in ``(-1/(n-1), 1)``.
seed : int or None
    Random seed for reproducibility.
```

### `get_prices(tickers: Union[str, Iterable[str]], start: Union[str, datetime.date, datetime.datetime, pandas.Timestamp], end: Union[str, datetime.date, datetime.datetime, pandas.Timestamp, NoneType] = None, clean: bool = True, fallback_to_sample: bool = False) -> pandas.DataFrame`

```text
Convenience wrapper: download, then clean, with optional offline fallback.

If the download fails and ``fallback_to_sample`` is ``True``, synthetic
data with the same tickers is returned and a ``UserWarning`` explains
why - so classroom demos keep working without internet access.
```

## Module 2 - Technical indicators

`portfoliokit.indicators`

Module 2 - Technical indicators and trend analysis.

Classic indicators used by traders to describe trend and momentum of a
single price series: moving averages, RSI, MACD, Bollinger Bands, rate of
change, and moving-average crossover signals.

All functions accept a pandas Series (or list / numpy array) of prices and
return pandas objects aligned with the input index.

### `sma(prices, window: int = 20) -> pandas.Series`

```text
Simple moving average over ``window`` periods.

The first ``window - 1`` values are NaN because a full window is not yet
available.

>>> sma([1, 2, 3, 4, 5], window=2).tolist()[1:]
[1.5, 2.5, 3.5, 4.5]
```

### `ema(prices, span: int = 20) -> pandas.Series`

```text
Exponential moving average with smoothing factor ``2 / (span + 1)``.
```

### `rsi(prices, window: int = 14) -> pandas.Series`

```text
Relative Strength Index (Wilder's smoothing), bounded in [0, 100].

Readings above 70 are conventionally "overbought", below 30 "oversold".
```

### `macd(prices, fast: int = 12, slow: int = 26, signal: int = 9) -> pandas.DataFrame`

```text
Moving Average Convergence Divergence.

Returns
-------
DataFrame with columns ``MACD`` (fast EMA - slow EMA), ``Signal`` (EMA of
MACD) and ``Histogram`` (MACD - Signal).
```

### `bollinger_bands(prices, window: int = 20, num_std: float = 2.0) -> pandas.DataFrame`

```text
Bollinger Bands: SMA +/- ``num_std`` rolling standard deviations.

Returns
-------
DataFrame with columns ``Middle``, ``Upper``, ``Lower`` and ``PercentB``
(where the price sits inside the band: 0 = lower, 1 = upper).
```

### `rate_of_change(prices, window: int = 10) -> pandas.Series`

```text
Percentage change over ``window`` periods (momentum).
```

### `crossover_signals(fast_line, slow_line) -> pandas.Series`

```text
Detect crossovers between two lines (e.g. 50-day and 200-day SMA).

Returns
-------
Series of ``+1`` where ``fast_line`` crosses *above* ``slow_line``
("golden cross" / buy), ``-1`` where it crosses *below* ("death cross" /
sell) and ``0`` elsewhere.
```

### `trend_summary(prices, short_window: int = 50, long_window: int = 200) -> dict`

```text
Plain-language snapshot of the latest trend and momentum readings.

Returns a dict with the last price, the short/long SMAs, the trend
("uptrend" if short SMA > long SMA, else "downtrend"), the RSI and its
interpretation.
```

## Module 3 - Risk metrics

`portfoliokit.risk`

Module 3 - Returns and risk metrics.

Functions to turn prices into returns and measure risk-adjusted
performance: annualized return/volatility, Sharpe and Sortino ratios,
maximum drawdown, Value-at-Risk (VaR), Conditional VaR (Expected Shortfall),
beta and Jensen's alpha.

Functions accept a Series (one asset) or a DataFrame (one column per asset).
Series in -> scalar out; DataFrame in -> Series (one value per asset) out.

### `simple_returns(prices: Union[pandas.Series, pandas.DataFrame]) -> Union[pandas.Series, pandas.DataFrame]`

```text
Period-over-period percentage returns, ``P_t / P_{t-1} - 1``.
```

### `log_returns(prices: Union[pandas.Series, pandas.DataFrame]) -> Union[pandas.Series, pandas.DataFrame]`

```text
Continuously-compounded returns, ``ln(P_t / P_{t-1})``.
```

### `cumulative_returns(returns: Union[pandas.Series, pandas.DataFrame]) -> Union[pandas.Series, pandas.DataFrame]`

```text
Growth of 1 unit of currency minus 1, i.e. ``prod(1 + r) - 1``.
```

### `annualized_return(returns: Union[pandas.Series, pandas.DataFrame], periods_per_year: int = 252)`

```text
Compound annual growth rate implied by periodic ``returns``.
```

### `annualized_volatility(returns: Union[pandas.Series, pandas.DataFrame], periods_per_year: int = 252)`

```text
Standard deviation of returns scaled by ``sqrt(periods_per_year)``.
```

### `sharpe_ratio(returns: Union[pandas.Series, pandas.DataFrame], risk_free_rate: float = 0.0, periods_per_year: int = 252)`

```text
Annualized excess return per unit of total volatility.

``risk_free_rate`` is an *annual* rate, e.g. ``0.04`` for 4 %.
Returns NaN when volatility is zero.
```

### `sortino_ratio(returns: Union[pandas.Series, pandas.DataFrame], risk_free_rate: float = 0.0, periods_per_year: int = 252)`

```text
Like Sharpe, but only penalises *downside* volatility.
```

### `drawdown_series(returns: Union[pandas.Series, pandas.DataFrame]) -> Union[pandas.Series, pandas.DataFrame]`

```text
Percentage decline from the running peak at each date (values <= 0).
```

### `max_drawdown(returns: Union[pandas.Series, pandas.DataFrame])`

```text
Largest peak-to-trough loss, as a negative number (e.g. -0.35).
```

### `calmar_ratio(returns: Union[pandas.Series, pandas.DataFrame], periods_per_year: int = 252)`

```text
Annualized return divided by the absolute maximum drawdown.
```

### `value_at_risk(returns: Union[pandas.Series, pandas.DataFrame], confidence: float = 0.95, method: str = 'historical')`

```text
One-period Value-at-Risk, reported as a *positive* loss fraction.

A 95 % VaR of 0.02 means: on 95 % of days the loss should not exceed 2 %.

Parameters
----------
method : {"historical", "parametric"}
    ``historical`` uses the empirical quantile of past returns;
    ``parametric`` assumes normally distributed returns.
```

### `conditional_var(returns: Union[pandas.Series, pandas.DataFrame], confidence: float = 0.95)`

```text
Expected Shortfall: average loss on the days that breach the VaR.
```

### `beta(returns: Union[pandas.Series, pandas.DataFrame], benchmark_returns)`

```text
Sensitivity of the asset to the benchmark: ``cov(r, m) / var(m)``.
```

### `alpha(returns: Union[pandas.Series, pandas.DataFrame], benchmark_returns, risk_free_rate: float = 0.0, periods_per_year: int = 252)`

```text
Jensen's alpha (annualized): return in excess of what CAPM predicts.
```

### `performance_summary(returns: Union[pandas.Series, pandas.DataFrame], benchmark_returns=None, risk_free_rate: float = 0.0, confidence: float = 0.95, periods_per_year: int = 252) -> pandas.DataFrame`

```text
One table with every key metric; rows = metrics, columns = assets.

If ``benchmark_returns`` is provided, beta and alpha rows are added.
```

## Module 4 - Portfolio

`portfoliokit.portfolio`

Module 4 - Portfolio construction and optimization.

The :class:`Portfolio` class combines several assets with weights and
answers the questions an investor asks:

* What return and risk should I expect from these weights?
* Which assets contribute most to portfolio risk?
* What do the efficient frontier, maximum-Sharpe and minimum-variance
  portfolios look like (Modern Portfolio Theory, Monte Carlo simulation)?
* How would $10,000 have grown, with or without periodic rebalancing?

### `Portfolio(prices: pandas.DataFrame, weights: Union[Sequence[float], numpy.ndarray, Dict[str, float], pandas.Series, NoneType] = None, risk_free_rate: float = 0.0, periods_per_year: int = 252, allow_short: bool = False)`

```text
A collection of assets with target weights.

Parameters
----------
prices : pandas.DataFrame
    Historical prices, one column per asset (at least two assets).
weights : list, numpy array, dict or Series, optional
    Target weights; defaults to equal weights. A dict/Series is matched
    to columns by ticker name.
risk_free_rate : float
    Annual risk-free rate used in Sharpe ratios (e.g. 0.04).
periods_per_year : int
    252 for daily data, 52 weekly, 12 monthly.
allow_short : bool
    Allow negative weights.

Examples
--------
>>> from portfoliokit import Portfolio, generate_sample_prices
>>> pf = Portfolio(generate_sample_prices(["A", "B", "C"]), weights=[0.5, 0.3, 0.2])
>>> round(sum(pf.weights), 6)
1.0
```

#### `Portfolio.weights` *(property)*

```text
Current target weights as a Series indexed by ticker.
```

#### `Portfolio.set_weights(self, weights: Union[Sequence[float], numpy.ndarray, Dict[str, float], pandas.Series]) -> 'Portfolio'`

```text
Validate and store new target weights; returns ``self`` for chaining.
```

#### `Portfolio.mean_returns` *(property)*

```text
Annualized arithmetic mean return of each asset.
```

#### `Portfolio.cov_matrix` *(property)*

```text
Annualized covariance matrix of asset returns.
```

#### `Portfolio.correlation_matrix` *(property)*

```text
Correlation matrix of asset returns.
```

#### `Portfolio.portfolio_returns(self, weights: Union[Sequence[float], numpy.ndarray, Dict[str, float], pandas.Series, NoneType] = None) -> pandas.Series`

```text
Daily returns of a portfolio rebalanced to ``weights`` every period.
```

#### `Portfolio.expected_return(self, weights: Union[Sequence[float], numpy.ndarray, Dict[str, float], pandas.Series, NoneType] = None) -> float`

```text
Annualized expected return ``w' mu``.
```

#### `Portfolio.volatility(self, weights: Union[Sequence[float], numpy.ndarray, Dict[str, float], pandas.Series, NoneType] = None) -> float`

```text
Annualized volatility ``sqrt(w' Sigma w)``.
```

#### `Portfolio.sharpe(self, weights: Union[Sequence[float], numpy.ndarray, Dict[str, float], pandas.Series, NoneType] = None) -> float`

```text
Annualized Sharpe ratio of the portfolio.
```

#### `Portfolio.risk_contribution(self, weights: Union[Sequence[float], numpy.ndarray, Dict[str, float], pandas.Series, NoneType] = None) -> pandas.Series`

```text
Share of total portfolio variance contributed by each asset (sums to 1).
```

#### `Portfolio.summary(self, weights: Union[Sequence[float], numpy.ndarray, Dict[str, float], pandas.Series, NoneType] = None, benchmark_returns=None) -> pandas.Series`

```text
Key statistics for the portfolio as a labelled Series.
```

#### `Portfolio.simulate_random_portfolios(self, n_portfolios: int = 5000, seed: Optional[int] = None) -> pandas.DataFrame`

```text
Monte Carlo simulation of random long-only portfolios.

Returns
-------
DataFrame with columns ``Return``, ``Volatility``, ``Sharpe`` and one
weight column per ticker - ideal for plotting the efficient frontier.
```

#### `Portfolio.max_sharpe_portfolio(self, n_portfolios: int = 20000, seed: Optional[int] = 42) -> pandas.Series`

```text
Best Sharpe ratio among simulated long-only portfolios.
```

#### `Portfolio.min_variance_portfolio(self, n_portfolios: int = 20000, seed: Optional[int] = 42) -> pandas.Series`

```text
Lowest-volatility portfolio.

With ``allow_short=True`` the exact closed-form solution
``w = inv(S) 1 / (1' inv(S) 1)`` is used; otherwise the best of
``n_portfolios`` simulated long-only portfolios is returned.
```

#### `Portfolio.weights_from(result: pandas.Series, tickers: Sequence[str]) -> pandas.Series`

```text
Extract the weight entries from an optimizer result row.
```

#### `Portfolio.simulate_growth(self, initial_value: float = 10000.0, weights: Union[Sequence[float], numpy.ndarray, Dict[str, float], pandas.Series, NoneType] = None, rebalance: str = 'none') -> pandas.Series`

```text
Historical value of an investment in the portfolio.

Parameters
----------
initial_value : float
    Starting capital.
rebalance : {"none", "monthly", "quarterly", "yearly"}
    ``"none"`` = buy-and-hold (weights drift with prices); otherwise
    weights are reset to target at the first trading day of each
    period.
```

## Module 5 - Backtesting

`portfoliokit.backtest`

Module 5 - Strategy backtesting.

Turn technical indicators into trading rules and measure how they would
have performed historically, net of transaction costs, against a simple
buy-and-hold benchmark.

Design notes
------------
* **No look-ahead bias:** a signal computed from the close of day *t* is
  only acted on from day *t + 1* (positions are shifted by one period).
* **Transaction costs:** every change in position pays
  ``transaction_cost`` x |change in position|.
* Positions are fractions of capital in ``[-1, 1]``: 1 = fully invested,
  0 = cash, -1 = fully short.

### `sma_crossover_positions(prices, fast: int = 50, slow: int = 200) -> pandas.Series`

```text
Long (1) while the fast SMA is above the slow SMA, otherwise in cash (0).
```

### `rsi_positions(prices, window: int = 14, lower: float = 30, upper: float = 70) -> pandas.Series`

```text
Mean-reversion rule: buy when RSI < ``lower``, sell when RSI > ``upper``.

The position is held until the opposite condition triggers.
```

### `bollinger_positions(prices, window: int = 20, num_std: float = 2.0) -> pandas.Series`

```text
Mean-reversion rule: buy below the lower band, exit above the middle band.
```

### `BacktestResult(equity: pandas.Series, benchmark: pandas.Series, returns: pandas.Series, positions: pandas.Series, trades: int, initial_capital: float, name: str = 'Strategy', _benchmark_returns: Optional[pandas.Series] = None) -> None`

```text
Outcome of :func:`run_backtest`.

Attributes
----------
equity : Series
    Strategy portfolio value over time.
benchmark : Series
    Buy-and-hold portfolio value over time.
returns : Series
    Strategy daily returns after costs.
positions : Series
    Position actually held each day (after the one-day execution lag).
trades : int
    Number of position changes.
```

#### `BacktestResult.summary(self, risk_free_rate: float = 0.0) -> pandas.DataFrame`

```text
Side-by-side performance metrics of strategy vs buy-and-hold.
```

### `run_backtest(prices, positions, initial_capital: float = 10000.0, transaction_cost: float = 0.001, name: str = 'Strategy') -> portfoliokit.backtest.BacktestResult`

```text
Simulate trading a single asset according to ``positions``.

Parameters
----------
prices : Series
    Asset prices.
positions : Series
    Desired position for each date in ``[-1, 1]`` (output of one of the
    ``*_positions`` functions, or your own rule). Must share the price
    index.
initial_capital : float
    Starting cash.
transaction_cost : float
    Proportional cost per unit of position change (0.001 = 10 bps).
```

### `compare_strategies(prices, strategies: dict, initial_capital: float = 10000.0, transaction_cost: float = 0.001) -> pandas.DataFrame`

```text
Backtest several strategies and return a combined summary table.

``strategies`` maps a name to a positions Series, e.g.
``{"SMA 50/200": sma_crossover_positions(p), "RSI": rsi_positions(p)}``.
```

## Module 6 - Visualization

`portfoliokit.visualization`

Module 6 - Visualization with matplotlib.

Every plotting function:

* accepts an optional ``ax`` (matplotlib Axes) so plots can be combined in
  custom layouts,
* accepts an optional ``save_path`` to write the figure to disk,
* returns the matplotlib ``Figure`` so callers can customise it further.

### `plot_prices(prices, normalize: bool = False, title: str = 'Price History', ax=None, save_path: Optional[str] = None)`

```text
Line chart of one or more price series.

``normalize=True`` rebases every series to 100 at the first date so
assets with very different prices can be compared.
```

### `plot_technical_dashboard(prices, sma_windows: Sequence[int] = (50, 200), bollinger_window: int = 20, title: Optional[str] = None, save_path: Optional[str] = None)`

```text
Three-panel chart: price + SMAs + Bollinger Bands, RSI, and MACD.
```

### `plot_returns_distribution(returns, confidence: float = 0.95, bins: int = 60, ax=None, save_path: Optional[str] = None)`

```text
Histogram of returns with the historical VaR and CVaR marked.
```

### `plot_drawdown(returns, ax=None, save_path: Optional[str] = None)`

```text
Underwater chart: percentage below the running peak over time.
```

### `plot_correlation_heatmap(returns, ax=None, save_path: Optional[str] = None)`

```text
Heatmap of the correlation matrix of asset returns.
```

### `plot_efficient_frontier(simulations: pandas.DataFrame, max_sharpe: Optional[pandas.Series] = None, min_variance: Optional[pandas.Series] = None, current: Optional[tuple] = None, ax=None, save_path: Optional[str] = None)`

```text
Scatter of simulated portfolios coloured by Sharpe ratio.

Parameters
----------
simulations : DataFrame
    Output of :meth:`Portfolio.simulate_random_portfolios`.
max_sharpe, min_variance : Series, optional
    Optimizer results to highlight.
current : (volatility, return) tuple, optional
    Mark the user's current portfolio.
```

### `plot_weights(weights, title: str = 'Portfolio Weights', ax=None, save_path: Optional[str] = None)`

```text
Horizontal bar chart of portfolio weights (or risk contributions).
```

### `plot_backtest(result, ax=None, save_path: Optional[str] = None)`

```text
Equity curve of a :class:`~portfoliokit.backtest.BacktestResult` vs buy-and-hold.
```

### `plot_growth(series_list, title: str = 'Growth of Investment', ax=None, save_path: Optional[str] = None)`

```text
Compare one or more value-over-time Series (e.g. rebalancing choices).
```

## Exceptions

`portfoliokit.exceptions`

Custom exception hierarchy for portfoliokit.

Every error raised deliberately by the package derives from
:class:`PortfolioKitError`, so callers can catch *all* package errors with a
single ``except PortfolioKitError`` clause, or catch a specific subclass when
they want finer control.

``InvalidInputError`` also subclasses :class:`ValueError` so that code written
against standard Python conventions (``except ValueError``) keeps working.

### `PortfolioKitError`

```text
Base class for every error raised by portfoliokit.
```

### `InvalidInputError`

```text
Raised when a user-supplied argument has the wrong type or value.

Examples: a negative window length, a confidence level of 1.5, weights
that do not sum to one, a date string that cannot be parsed.
```

### `DataFetchError`

```text
Raised when market data cannot be downloaded or loaded.

Examples: no internet connection, an unknown ticker symbol, a missing CSV
file, or a CSV file without a date column.
```

### `InsufficientDataError`

```text
Raised when there are too few observations for a calculation.

Example: asking for a 200-day moving average on 50 days of prices.
```
