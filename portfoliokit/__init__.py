"""portfoliokit - Stock portfolio risk & strategy analytics.

A teaching-friendly toolkit built only on pandas, numpy, matplotlib,
datetime and yfinance.

Modules
-------
data          Download (yfinance), load/save CSV, clean and simulate prices.
indicators    Technical indicators: SMA, EMA, RSI, MACD, Bollinger Bands ...
risk          Returns and risk metrics: Sharpe, Sortino, drawdown, VaR, beta ...
portfolio     Portfolio class: statistics, efficient frontier, rebalancing.
backtest      Trading-rule backtester with costs and no look-ahead bias.
visualization Ready-made matplotlib charts for all of the above.

Quick start
-----------
>>> import portfoliokit as pk
>>> prices = pk.get_prices(["AAPL", "MSFT", "SPY"], start="2022-01-01")  # doctest: +SKIP
>>> pk.performance_summary(pk.simple_returns(prices))                    # doctest: +SKIP
"""

from . import backtest, data, indicators, portfolio, risk, visualization
from .backtest import (
    BacktestResult,
    bollinger_positions,
    compare_strategies,
    rsi_positions,
    run_backtest,
    sma_crossover_positions,
)
from .data import clean_prices, fetch_prices, generate_sample_prices, get_prices, load_csv, save_csv
from .exceptions import DataFetchError, InsufficientDataError, InvalidInputError, PortfolioKitError
from .indicators import bollinger_bands, crossover_signals, ema, macd, rate_of_change, rsi, sma, trend_summary
from .portfolio import Portfolio
from .risk import (
    alpha,
    annualized_return,
    annualized_volatility,
    beta,
    calmar_ratio,
    conditional_var,
    cumulative_returns,
    drawdown_series,
    log_returns,
    max_drawdown,
    performance_summary,
    sharpe_ratio,
    simple_returns,
    sortino_ratio,
    value_at_risk,
)

__version__ = "1.0.0"

__all__ = [
    # modules
    "data", "indicators", "risk", "portfolio", "backtest", "visualization",
    # data
    "fetch_prices", "get_prices", "load_csv", "save_csv", "clean_prices", "generate_sample_prices",
    # indicators
    "sma", "ema", "rsi", "macd", "bollinger_bands", "rate_of_change", "crossover_signals", "trend_summary",
    # risk
    "simple_returns", "log_returns", "cumulative_returns", "annualized_return", "annualized_volatility",
    "sharpe_ratio", "sortino_ratio", "max_drawdown", "drawdown_series", "calmar_ratio", "value_at_risk",
    "conditional_var", "beta", "alpha", "performance_summary",
    # portfolio & backtest
    "Portfolio", "run_backtest", "BacktestResult", "compare_strategies",
    "sma_crossover_positions", "rsi_positions", "bollinger_positions",
    # exceptions
    "PortfolioKitError", "InvalidInputError", "DataFetchError", "InsufficientDataError",
]
