"""Module 5 - Strategy backtesting.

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
"""

from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd

from . import indicators, risk
from .exceptions import InvalidInputError
from .validation import to_series, validate_number, validate_positive_int


# --------------------------------------------------------------------------- strategies
def sma_crossover_positions(prices, fast: int = 50, slow: int = 200) -> pd.Series:
    """Long (1) while the fast SMA is above the slow SMA, otherwise in cash (0)."""
    series = to_series(prices, "prices")
    fast = validate_positive_int(fast, "fast")
    slow = validate_positive_int(slow, "slow")
    if fast >= slow:
        raise InvalidInputError(f"fast ({fast}) must be smaller than slow ({slow}).")
    fast_ma = indicators.sma(series, fast)
    slow_ma = indicators.sma(series, slow)
    return (fast_ma > slow_ma).astype(float).where(slow_ma.notna(), 0.0).rename("Position")


def rsi_positions(prices, window: int = 14, lower: float = 30, upper: float = 70) -> pd.Series:
    """Mean-reversion rule: buy when RSI < ``lower``, sell when RSI > ``upper``.

    The position is held until the opposite condition triggers.
    """
    lower = validate_number(lower, "lower", 0, 100)
    upper = validate_number(upper, "upper", 0, 100)
    if lower >= upper:
        raise InvalidInputError(f"lower ({lower}) must be below upper ({upper}).")
    values = indicators.rsi(prices, window)
    raw = pd.Series(np.nan, index=values.index)
    raw[values < lower] = 1.0
    raw[values > upper] = 0.0
    return raw.ffill().fillna(0.0).rename("Position")


def bollinger_positions(prices, window: int = 20, num_std: float = 2.0) -> pd.Series:
    """Mean-reversion rule: buy below the lower band, exit above the middle band."""
    series = to_series(prices, "prices")
    bands = indicators.bollinger_bands(series, window, num_std)
    raw = pd.Series(np.nan, index=series.index)
    raw[series < bands["Lower"]] = 1.0
    raw[series > bands["Middle"]] = 0.0
    return raw.ffill().fillna(0.0).rename("Position")


# --------------------------------------------------------------------------- engine
@dataclass
class BacktestResult:
    """Outcome of :func:`run_backtest`.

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
    """

    equity: pd.Series
    benchmark: pd.Series
    returns: pd.Series
    positions: pd.Series
    trades: int
    initial_capital: float
    name: str = "Strategy"
    _benchmark_returns: Optional[pd.Series] = field(default=None, repr=False)

    def summary(self, risk_free_rate: float = 0.0) -> pd.DataFrame:
        """Side-by-side performance metrics of strategy vs buy-and-hold."""
        frame = pd.DataFrame({self.name: self.returns, "Buy & Hold": self._benchmark_returns})
        table = risk.performance_summary(frame, risk_free_rate=risk_free_rate)
        extra = pd.DataFrame(
            {
                self.name: [self.equity.iloc[-1] / self.initial_capital - 1, self.trades,
                            float((self.positions != 0).mean())],
                "Buy & Hold": [self.benchmark.iloc[-1] / self.initial_capital - 1, 1, 1.0],
            },
            index=["Total Return", "Number of Trades", "Time in Market"],
        )
        return pd.concat([extra, table])

    def __repr__(self) -> str:
        strat = self.equity.iloc[-1] / self.initial_capital - 1
        bench = self.benchmark.iloc[-1] / self.initial_capital - 1
        return (f"BacktestResult({self.name}: total return {strat:.2%} vs buy & hold {bench:.2%}, "
                f"{self.trades} trades)")


def run_backtest(
    prices,
    positions,
    initial_capital: float = 10_000.0,
    transaction_cost: float = 0.001,
    name: str = "Strategy",
) -> BacktestResult:
    """Simulate trading a single asset according to ``positions``.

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
    """
    series = to_series(prices, "prices")
    pos = to_series(positions, "positions")
    initial_capital = validate_number(initial_capital, "initial_capital", 0.0, inclusive=False)
    transaction_cost = validate_number(transaction_cost, "transaction_cost", 0.0, 0.1)
    if len(series) != len(pos):
        raise InvalidInputError(
            f"prices and positions must have the same length ({len(series)} != {len(pos)})."
        )
    if isinstance(positions, pd.Series) and not series.index.equals(pos.index):
        raise InvalidInputError("prices and positions must share the same index.")
    pos.index = series.index
    if pos.isna().any():
        raise InvalidInputError("positions contain missing values.")
    if (pos.abs() > 1).any():
        raise InvalidInputError("positions must lie between -1 and 1.")

    asset_returns = risk.simple_returns(series)
    held = pos.shift(1).fillna(0.0).loc[asset_returns.index]  # act on next bar
    changes = held.diff().fillna(held.iloc[0]).abs()
    costs = changes * transaction_cost
    strat_returns = (held * asset_returns - costs).rename(name)

    def _equity(r: pd.Series) -> pd.Series:
        curve = initial_capital * (1 + r).cumprod()
        return pd.concat([pd.Series([initial_capital], index=series.index[:1]), curve])

    return BacktestResult(
        equity=_equity(strat_returns).rename(name),
        benchmark=_equity(asset_returns).rename("Buy & Hold"),
        returns=strat_returns,
        positions=held.rename("Position"),
        trades=int((changes > 0).sum()),
        initial_capital=initial_capital,
        name=name,
        _benchmark_returns=asset_returns.rename("Buy & Hold"),
    )


def compare_strategies(prices, strategies: dict, initial_capital: float = 10_000.0,
                       transaction_cost: float = 0.001) -> pd.DataFrame:
    """Backtest several strategies and return a combined summary table.

    ``strategies`` maps a name to a positions Series, e.g.
    ``{"SMA 50/200": sma_crossover_positions(p), "RSI": rsi_positions(p)}``.
    """
    if not isinstance(strategies, dict) or not strategies:
        raise InvalidInputError("strategies must be a non-empty dict of {name: positions}.")
    tables = []
    for label, pos in strategies.items():
        result = run_backtest(prices, pos, initial_capital, transaction_cost, name=str(label))
        tables.append(result.summary()[[str(label)]])
    tables.append(result.summary()[["Buy & Hold"]])
    return pd.concat(tables, axis=1)
