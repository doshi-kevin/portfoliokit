"""Module 2 - Technical indicators and trend analysis.

Classic indicators used by traders to describe trend and momentum of a
single price series: moving averages, RSI, MACD, Bollinger Bands, rate of
change, and moving-average crossover signals.

All functions accept a pandas Series (or list / numpy array) of prices and
return pandas objects aligned with the input index.
"""

import numpy as np
import pandas as pd

from .exceptions import InvalidInputError
from .validation import ensure_min_length, to_series, validate_number, validate_positive_int


def sma(prices, window: int = 20) -> pd.Series:
    """Simple moving average over ``window`` periods.

    The first ``window - 1`` values are NaN because a full window is not yet
    available.

    >>> sma([1, 2, 3, 4, 5], window=2).tolist()[1:]
    [1.5, 2.5, 3.5, 4.5]
    """
    series = to_series(prices, "prices")
    window = validate_positive_int(window, "window")
    ensure_min_length(series, window, f"SMA({window})")
    return series.rolling(window=window).mean().rename(f"SMA_{window}")


def ema(prices, span: int = 20) -> pd.Series:
    """Exponential moving average with smoothing factor ``2 / (span + 1)``."""
    series = to_series(prices, "prices")
    span = validate_positive_int(span, "span")
    ensure_min_length(series, span, f"EMA({span})")
    return series.ewm(span=span, adjust=False, min_periods=span).mean().rename(f"EMA_{span}")


def rsi(prices, window: int = 14) -> pd.Series:
    """Relative Strength Index (Wilder's smoothing), bounded in [0, 100].

    Readings above 70 are conventionally "overbought", below 30 "oversold".
    """
    series = to_series(prices, "prices")
    window = validate_positive_int(window, "window", minimum=2)
    ensure_min_length(series, window + 1, f"RSI({window})")

    delta = series.diff().to_numpy()
    gains = np.clip(np.nan_to_num(delta), 0, None)
    losses = np.clip(-np.nan_to_num(delta), 0, None)

    # Wilder's method: seed with the simple average of the first `window`
    # changes, then smooth recursively: avg_t = (avg_{t-1} * (n - 1) + x_t) / n
    avg_gain = np.full(len(series), np.nan)
    avg_loss = np.full(len(series), np.nan)
    avg_gain[window] = gains[1:window + 1].mean()
    avg_loss[window] = losses[1:window + 1].mean()
    for t in range(window + 1, len(series)):
        avg_gain[t] = (avg_gain[t - 1] * (window - 1) + gains[t]) / window
        avg_loss[t] = (avg_loss[t - 1] * (window - 1) + losses[t]) / window

    with np.errstate(divide="ignore", invalid="ignore"):
        out = 100 - 100 / (1 + avg_gain / avg_loss)
    out = np.where(avg_loss == 0, 100.0, out)  # only gains -> RSI is 100 by definition
    out = np.where((avg_gain == 0) & (avg_loss == 0), 50.0, out)  # flat prices -> neutral
    out = np.where(np.isnan(avg_gain), np.nan, out)
    out = pd.Series(out, index=series.index)
    return out.rename(f"RSI_{window}")


def macd(prices, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    """Moving Average Convergence Divergence.

    Returns
    -------
    DataFrame with columns ``MACD`` (fast EMA - slow EMA), ``Signal`` (EMA of
    MACD) and ``Histogram`` (MACD - Signal).
    """
    series = to_series(prices, "prices")
    fast = validate_positive_int(fast, "fast")
    slow = validate_positive_int(slow, "slow")
    signal = validate_positive_int(signal, "signal")
    if fast >= slow:
        raise InvalidInputError(f"fast period ({fast}) must be shorter than slow period ({slow}).")
    ensure_min_length(series, slow, f"MACD({fast},{slow},{signal})")

    fast_ema = series.ewm(span=fast, adjust=False).mean()
    slow_ema = series.ewm(span=slow, adjust=False).mean()
    macd_line = fast_ema - slow_ema
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    out = pd.DataFrame(
        {"MACD": macd_line, "Signal": signal_line, "Histogram": macd_line - signal_line}
    )
    out.iloc[: slow - 1] = float("nan")  # warm-up period is not meaningful
    return out


def bollinger_bands(prices, window: int = 20, num_std: float = 2.0) -> pd.DataFrame:
    """Bollinger Bands: SMA +/- ``num_std`` rolling standard deviations.

    Returns
    -------
    DataFrame with columns ``Middle``, ``Upper``, ``Lower`` and ``PercentB``
    (where the price sits inside the band: 0 = lower, 1 = upper).
    """
    series = to_series(prices, "prices")
    window = validate_positive_int(window, "window", minimum=2)
    num_std = validate_number(num_std, "num_std", 0.0, inclusive=False)
    ensure_min_length(series, window, f"Bollinger Bands({window})")

    middle = series.rolling(window).mean()
    std = series.rolling(window).std(ddof=0)
    upper = middle + num_std * std
    lower = middle - num_std * std
    width = (upper - lower).replace(0, float("nan"))
    return pd.DataFrame(
        {"Middle": middle, "Upper": upper, "Lower": lower, "PercentB": (series - lower) / width}
    )


def rate_of_change(prices, window: int = 10) -> pd.Series:
    """Percentage change over ``window`` periods (momentum)."""
    series = to_series(prices, "prices")
    window = validate_positive_int(window, "window")
    ensure_min_length(series, window + 1, f"ROC({window})")
    return (series.pct_change(periods=window, fill_method=None) * 100).rename(f"ROC_{window}")


def crossover_signals(fast_line, slow_line) -> pd.Series:
    """Detect crossovers between two lines (e.g. 50-day and 200-day SMA).

    Returns
    -------
    Series of ``+1`` where ``fast_line`` crosses *above* ``slow_line``
    ("golden cross" / buy), ``-1`` where it crosses *below* ("death cross" /
    sell) and ``0`` elsewhere.
    """
    fast = to_series(fast_line, "fast_line")
    slow = to_series(slow_line, "slow_line")
    if len(fast) != len(slow):
        raise InvalidInputError(
            f"fast_line and slow_line must have the same length ({len(fast)} != {len(slow)})."
        )
    if isinstance(fast_line, pd.Series) and isinstance(slow_line, pd.Series):
        if not fast.index.equals(slow.index):
            raise InvalidInputError("fast_line and slow_line must share the same index.")
    else:
        slow.index = fast.index

    above = (fast > slow).astype(int)
    valid = fast.notna() & slow.notna()
    change = above.diff().where(valid & valid.shift(1, fill_value=False), 0)
    return change.fillna(0).astype(int).rename("Signal")


def trend_summary(prices, short_window: int = 50, long_window: int = 200) -> dict:
    """Plain-language snapshot of the latest trend and momentum readings.

    Returns a dict with the last price, the short/long SMAs, the trend
    ("uptrend" if short SMA > long SMA, else "downtrend"), the RSI and its
    interpretation.
    """
    series = to_series(prices, "prices").dropna()
    short_window = validate_positive_int(short_window, "short_window")
    long_window = validate_positive_int(long_window, "long_window")
    if short_window >= long_window:
        raise InvalidInputError("short_window must be shorter than long_window.")
    short_ma = sma(series, short_window).iloc[-1]
    long_ma = sma(series, long_window).iloc[-1]
    latest_rsi = rsi(series).iloc[-1]
    if latest_rsi >= 70:
        rsi_state = "overbought"
    elif latest_rsi <= 30:
        rsi_state = "oversold"
    else:
        rsi_state = "neutral"
    return {
        "last_price": float(series.iloc[-1]),
        f"sma_{short_window}": float(short_ma),
        f"sma_{long_window}": float(long_ma),
        "trend": "uptrend" if short_ma > long_ma else "downtrend",
        "rsi": float(latest_rsi),
        "rsi_state": rsi_state,
    }
