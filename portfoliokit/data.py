"""Module 1 - Data acquisition and cleaning.

Functions to download historical prices from Yahoo! Finance (via
``yfinance``), load/save prices from CSV files, clean real-world data problems
(missing values, bad prices, unusable tickers), and generate synthetic prices
for offline work and testing.

Every function returns a :class:`pandas.DataFrame` indexed by date with one
column per ticker - the common format consumed by all other modules.
"""

import datetime as dt
import os
import time
import warnings
from typing import Iterable, Optional, Union

import numpy as np
import pandas as pd

from .exceptions import DataFetchError, InsufficientDataError, InvalidInputError
from .validation import (
    DateLike,
    to_frame,
    validate_choice,
    validate_date,
    validate_date_range,
    validate_number,
    validate_positive_int,
    validate_tickers,
)

try:  # yfinance is only needed for live downloads; the rest works offline.
    import yfinance as yf
except ImportError:  # pragma: no cover - exercised only when yfinance is absent
    yf = None

_VALID_FIELDS = ("Close", "Open", "High", "Low", "Volume")
_VALID_INTERVALS = ("1d", "5d", "1wk", "1mo", "3mo")


def fetch_prices(
    tickers: Union[str, Iterable[str]],
    start: DateLike,
    end: Optional[DateLike] = None,
    interval: str = "1d",
    field: str = "Close",
    auto_adjust: bool = True,
    retries: int = 2,
    retry_delay: float = 1.0,
) -> pd.DataFrame:
    """Download historical prices from Yahoo! Finance.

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
    """
    symbols = validate_tickers(tickers)
    start_ts, end_ts = validate_date_range(start, end)
    if interval not in _VALID_INTERVALS:
        raise InvalidInputError(f"interval must be one of {_VALID_INTERVALS}, got {interval!r}.")
    if field not in _VALID_FIELDS:
        raise InvalidInputError(f"field must be one of {_VALID_FIELDS}, got {field!r}.")
    if yf is None:
        raise DataFetchError("yfinance is not installed. Run: pip install yfinance")

    retries = validate_positive_int(retries, "retries", minimum=0)
    retry_delay = validate_number(retry_delay, "retry_delay", 0.0)

    raw, last_error = None, None
    for attempt in range(retries + 1):
        if attempt:
            time.sleep(retry_delay * 2 ** (attempt - 1))  # exponential back-off
        try:
            raw = yf.download(
                symbols,
                start=start_ts.strftime("%Y-%m-%d"),
                end=end_ts.strftime("%Y-%m-%d"),
                interval=interval,
                auto_adjust=auto_adjust,
                progress=False,
                group_by="column",
            )
        except Exception as exc:  # yfinance raises many different network/parse errors
            raw, last_error = None, exc
            continue
        if raw is not None and not raw.empty and raw.notna().any().any():
            break

    if raw is None and last_error is not None:
        raise DataFetchError(
            f"Failed to download data for {symbols} after {retries + 1} attempt(s): {last_error}. "
            "Check your internet connection."
        ) from last_error
    if raw is None or raw.empty or not raw.notna().any().any():
        raise DataFetchError(
            f"No data returned for {symbols} between {start_ts.date()} and {end_ts.date()}. "
            "Check the ticker symbols and date range."
        )

    try:
        if isinstance(raw.columns, pd.MultiIndex):
            prices = raw[field].copy()
        else:  # older yfinance versions return flat columns for one ticker
            prices = raw[[field]].copy()
            prices.columns = symbols[:1]
    except KeyError as exc:
        raise DataFetchError(f"Downloaded data has no '{field}' column.") from exc

    prices = prices.reindex(columns=[s for s in symbols if s in prices.columns])
    empty_cols = [c for c in prices.columns if prices[c].dropna().empty]
    missing = [s for s in symbols if s not in prices.columns] + empty_cols
    if missing:
        warnings.warn(f"No data found for {missing}; they were dropped.", UserWarning, stacklevel=2)
        prices = prices.drop(columns=empty_cols)
    if prices.empty or prices.shape[1] == 0:
        raise DataFetchError(f"None of the tickers {symbols} returned usable data.")

    prices.index = pd.to_datetime(prices.index).tz_localize(None)
    prices.index.name = "Date"
    prices.columns.name = None
    return prices.sort_index()


def load_csv(path: str, date_column: str = "Date", columns: Optional[Iterable[str]] = None) -> pd.DataFrame:
    """Load prices from a CSV file with a date column and one column per ticker.

    Raises
    ------
    DataFetchError
        If the file does not exist, cannot be parsed, or lacks ``date_column``.
    InvalidInputError
        If requested ``columns`` are missing or the data is not numeric.
    """
    if not isinstance(path, (str, os.PathLike)):
        raise InvalidInputError(f"path must be a string or path-like object, got {type(path).__name__}.")
    try:
        frame = pd.read_csv(path)
    except FileNotFoundError as exc:
        raise DataFetchError(f"CSV file not found: {path}") from exc
    except pd.errors.EmptyDataError as exc:
        raise DataFetchError(f"CSV file is empty: {path}") from exc
    except (pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise DataFetchError(f"Could not parse CSV file {path}: {exc}") from exc

    if date_column not in frame.columns:
        raise DataFetchError(
            f"Column '{date_column}' not found in {path}. Available columns: {list(frame.columns)}"
        )
    try:
        frame[date_column] = pd.to_datetime(frame[date_column])
    except (ValueError, TypeError) as exc:
        raise DataFetchError(f"Column '{date_column}' in {path} does not contain valid dates.") from exc
    frame = frame.set_index(date_column).sort_index()
    frame.index.name = "Date"

    if columns is not None:
        wanted = list(columns)
        absent = [c for c in wanted if c not in frame.columns]
        if absent:
            raise InvalidInputError(f"Columns {absent} not found in {path}.")
        frame = frame[wanted]

    # Coerce text such as "n/a" to NaN so that clean_prices() can deal with it.
    frame = frame.apply(pd.to_numeric, errors="coerce")
    if frame.dropna(how="all").empty:
        raise InvalidInputError(f"{path} contains no numeric price data.")
    return frame


def save_csv(prices: pd.DataFrame, path: str) -> str:
    """Save a price DataFrame to CSV (with a ``Date`` column) and return the path."""
    frame = to_frame(prices, "prices")
    try:
        frame.to_csv(path, index_label="Date")
    except OSError as exc:
        raise DataFetchError(f"Could not write CSV file {path}: {exc}") from exc
    return path


def clean_prices(
    prices: pd.DataFrame,
    fill_method: str = "ffill",
    max_missing_frac: float = 0.2,
) -> pd.DataFrame:
    """Clean a price DataFrame so it is safe to analyse.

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
    """
    frame = to_frame(prices, "prices")
    method = validate_choice(fill_method, "fill_method", ("ffill", "interpolate", "drop"))
    max_missing_frac = validate_number(max_missing_frac, "max_missing_frac", 0.0, 1.0)

    frame = frame[~frame.index.duplicated(keep="last")].sort_index()
    frame = frame.where(frame > 0)

    missing_frac = frame.isna().mean()
    too_sparse = missing_frac[missing_frac > max_missing_frac].index.tolist()
    if too_sparse:
        warnings.warn(
            f"Dropping {too_sparse}: more than {max_missing_frac:.0%} of values are missing.",
            UserWarning,
            stacklevel=2,
        )
        frame = frame.drop(columns=too_sparse)
    if frame.shape[1] == 0:
        raise InsufficientDataError("All tickers were dropped during cleaning; no usable data remains.")

    if method == "ffill":
        frame = frame.ffill()
    elif method == "interpolate":
        frame = frame.interpolate(method="linear", limit_area="inside").ffill()
    frame = frame.dropna(how="any")

    if frame.empty:
        raise InsufficientDataError("No complete rows remain after cleaning.")
    return frame


def generate_sample_prices(
    tickers: Union[str, Iterable[str]] = ("AAA", "BBB", "CCC"),
    start: DateLike = "2022-01-03",
    periods: int = 504,
    annual_return: Union[float, Iterable[float]] = 0.08,
    annual_volatility: Union[float, Iterable[float]] = 0.20,
    start_price: float = 100.0,
    correlation: float = 0.3,
    seed: Optional[int] = 42,
) -> pd.DataFrame:
    """Generate synthetic correlated prices with geometric Brownian motion.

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
    """
    symbols = validate_tickers(tickers)
    n = len(symbols)
    periods = validate_positive_int(periods, "periods", minimum=2)
    start_price = validate_number(start_price, "start_price", 0.0, inclusive=False)
    correlation = validate_number(correlation, "correlation", -1.0, 1.0, inclusive=False)
    start_ts = validate_date(start, "start")

    def _per_asset(value, name):
        arr = np.atleast_1d(np.asarray(value, dtype=float)) if not isinstance(value, str) else None
        if arr is None:
            raise InvalidInputError(f"{name} must be a number or list of numbers.")
        if arr.size == 1:
            arr = np.repeat(arr, n)
        if arr.size != n:
            raise InvalidInputError(f"{name} must have one value per ticker ({n}), got {arr.size}.")
        return arr

    try:
        mu = _per_asset(annual_return, "annual_return")
        sigma = _per_asset(annual_volatility, "annual_volatility")
    except (TypeError, ValueError) as exc:
        if isinstance(exc, InvalidInputError):
            raise
        raise InvalidInputError("annual_return/annual_volatility must be numeric.") from exc
    if np.any(sigma < 0):
        raise InvalidInputError("annual_volatility must be non-negative.")

    corr = np.full((n, n), correlation)
    np.fill_diagonal(corr, 1.0)
    try:
        chol = np.linalg.cholesky(corr)
    except np.linalg.LinAlgError as exc:
        raise InvalidInputError(
            f"correlation={correlation} is not valid for {n} assets (matrix not positive definite)."
        ) from exc

    rng = np.random.default_rng(seed)
    dt_year = 1.0 / 252
    shocks = rng.standard_normal((periods - 1, n)) @ chol.T
    log_ret = (mu - 0.5 * sigma**2) * dt_year + sigma * np.sqrt(dt_year) * shocks
    paths = start_price * np.exp(np.vstack([np.zeros(n), np.cumsum(log_ret, axis=0)]))

    index = pd.bdate_range(start=start_ts, periods=periods, name="Date")
    return pd.DataFrame(paths, index=index, columns=symbols)


def get_prices(
    tickers: Union[str, Iterable[str]],
    start: DateLike,
    end: Optional[DateLike] = None,
    clean: bool = True,
    fallback_to_sample: bool = False,
) -> pd.DataFrame:
    """Convenience wrapper: download, then clean, with optional offline fallback.

    If the download fails and ``fallback_to_sample`` is ``True``, synthetic
    data with the same tickers is returned and a ``UserWarning`` explains
    why - so classroom demos keep working without internet access.
    """
    try:
        prices = fetch_prices(tickers, start, end)
    except DataFetchError as exc:
        if not fallback_to_sample:
            raise
        warnings.warn(f"{exc} Using synthetic sample data instead.", UserWarning, stacklevel=2)
        start_ts, end_ts = validate_date_range(start, end)
        periods = max(len(pd.bdate_range(start_ts, end_ts)), 2)
        prices = generate_sample_prices(tickers, start=start_ts, periods=periods)
    return clean_prices(prices) if clean else prices
