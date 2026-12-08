"""Shared input-validation helpers.

All public functions in portfoliokit funnel their arguments through these
helpers so that bad input is rejected early, with a clear message, instead of
surfacing later as an obscure pandas/numpy traceback.

Each helper converts low-level exceptions (``TypeError``, ``ValueError``,
``OverflowError`` ...) into :class:`~portfoliokit.exceptions.InvalidInputError`
inside ``try``/``except`` blocks.
"""

import datetime as dt
import re
from typing import Iterable, Optional, Sequence, Union

import numpy as np
import pandas as pd

from .exceptions import InsufficientDataError, InvalidInputError

DateLike = Union[str, dt.date, dt.datetime, pd.Timestamp]

# Ticker symbols: letters, digits, dot, dash, caret, equals (e.g. BRK-B, ^GSPC, EURUSD=X)
_TICKER_PATTERN = re.compile(r"^[A-Za-z0-9.\-^=]{1,15}$")


def validate_tickers(tickers: Union[str, Iterable[str]]) -> list:
    """Return a clean, upper-case, de-duplicated list of ticker symbols.

    Accepts a single string (``"AAPL"``), a comma/space separated string
    (``"AAPL, MSFT"``) or any iterable of strings.

    Raises
    ------
    InvalidInputError
        If the input is empty, not text, or contains an invalid symbol.
    """
    if tickers is None:
        raise InvalidInputError("tickers must not be None.")
    if isinstance(tickers, str):
        raw = [t for t in re.split(r"[,\s]+", tickers) if t]
    else:
        try:
            raw = list(tickers)
        except TypeError as exc:
            raise InvalidInputError(
                f"tickers must be a string or an iterable of strings, got {type(tickers).__name__}."
            ) from exc

    if not raw:
        raise InvalidInputError("At least one ticker symbol is required.")

    cleaned = []
    for symbol in raw:
        if not isinstance(symbol, str):
            raise InvalidInputError(
                f"Each ticker must be a string, got {symbol!r} ({type(symbol).__name__})."
            )
        symbol = symbol.strip().upper()
        if not _TICKER_PATTERN.match(symbol):
            raise InvalidInputError(f"'{symbol}' is not a valid ticker symbol.")
        if symbol not in cleaned:
            cleaned.append(symbol)
    return cleaned


def validate_date(value: DateLike, name: str = "date") -> pd.Timestamp:
    """Convert ``value`` to a :class:`pandas.Timestamp` or raise a clear error."""
    if value is None:
        raise InvalidInputError(f"{name} must not be None.")
    if isinstance(value, bool) or not isinstance(value, (str, dt.date, dt.datetime, pd.Timestamp)):
        raise InvalidInputError(
            f"{name} must be a date string (YYYY-MM-DD), datetime.date or pandas.Timestamp, "
            f"got {type(value).__name__}."
        )
    try:
        stamp = pd.Timestamp(value)
    except (ValueError, TypeError, OverflowError) as exc:
        raise InvalidInputError(f"Could not parse {name}={value!r} as a date (use YYYY-MM-DD).") from exc
    if pd.isna(stamp):
        raise InvalidInputError(f"{name}={value!r} is not a valid date.")
    return stamp.tz_localize(None) if stamp.tzinfo is not None else stamp


def validate_date_range(start: DateLike, end: Optional[DateLike] = None) -> tuple:
    """Validate a ``(start, end)`` pair; ``end`` defaults to today.

    Raises
    ------
    InvalidInputError
        If either date is invalid, ``start`` is not before ``end``, or
        ``start`` lies in the future.
    """
    start_ts = validate_date(start, "start")
    end_ts = validate_date(end, "end") if end is not None else pd.Timestamp(dt.date.today())
    today = pd.Timestamp(dt.date.today())
    if start_ts >= end_ts:
        raise InvalidInputError(
            f"start ({start_ts.date()}) must be earlier than end ({end_ts.date()})."
        )
    if start_ts > today:
        raise InvalidInputError(f"start ({start_ts.date()}) is in the future.")
    return start_ts, end_ts


def validate_positive_int(value, name: str, minimum: int = 1) -> int:
    """Return ``value`` as an ``int`` that is ``>= minimum``."""
    if isinstance(value, bool):
        raise InvalidInputError(f"{name} must be an integer, got a boolean.")
    try:
        as_float = float(value)
    except (TypeError, ValueError) as exc:
        raise InvalidInputError(f"{name} must be an integer, got {value!r}.") from exc
    if not np.isfinite(as_float) or as_float != int(as_float):
        raise InvalidInputError(f"{name} must be a whole number, got {value!r}.")
    as_int = int(as_float)
    if as_int < minimum:
        raise InvalidInputError(f"{name} must be >= {minimum}, got {as_int}.")
    return as_int


def validate_number(
    value,
    name: str,
    minimum: Optional[float] = None,
    maximum: Optional[float] = None,
    inclusive: bool = True,
) -> float:
    """Return ``value`` as a finite ``float`` within optional bounds."""
    if isinstance(value, bool):
        raise InvalidInputError(f"{name} must be a number, got a boolean.")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise InvalidInputError(f"{name} must be a number, got {value!r}.") from exc
    if not np.isfinite(number):
        raise InvalidInputError(f"{name} must be finite, got {value!r}.")
    if minimum is not None:
        bad = number < minimum if inclusive else number <= minimum
        if bad:
            op = ">=" if inclusive else ">"
            raise InvalidInputError(f"{name} must be {op} {minimum}, got {number}.")
    if maximum is not None:
        bad = number > maximum if inclusive else number >= maximum
        if bad:
            op = "<=" if inclusive else "<"
            raise InvalidInputError(f"{name} must be {op} {maximum}, got {number}.")
    return number


def validate_confidence(confidence) -> float:
    """Confidence levels must lie strictly between 0 and 1 (e.g. 0.95)."""
    return validate_number(confidence, "confidence", 0.0, 1.0, inclusive=False)


def to_series(data, name: str = "data") -> pd.Series:
    """Convert list / ndarray / Series / single-column DataFrame to a float Series.

    Raises
    ------
    InvalidInputError
        For multi-column frames, non-numeric values, or empty input.
    """
    if isinstance(data, pd.DataFrame):
        if data.shape[1] != 1:
            raise InvalidInputError(
                f"{name} must be a single price series; got a DataFrame with {data.shape[1]} "
                f"columns. Select one column, e.g. prices['AAPL']."
            )
        data = data.iloc[:, 0]
    if isinstance(data, (str, bytes, dict)) or data is None:
        raise InvalidInputError(
            f"{name} must be a pandas Series, list or numpy array of numbers, got {type(data).__name__}."
        )
    try:
        series = pd.Series(data) if not isinstance(data, pd.Series) else data
        series = series.astype(float)
    except (TypeError, ValueError) as exc:
        raise InvalidInputError(f"{name} contains non-numeric values.") from exc
    if series.empty:
        raise InvalidInputError(f"{name} is empty.")
    return series


def to_frame(data, name: str = "data") -> pd.DataFrame:
    """Convert Series / DataFrame / 2-D array-like into a float DataFrame."""
    if isinstance(data, pd.Series):
        data = data.to_frame(name=data.name if data.name is not None else name)
    if data is None or isinstance(data, (str, bytes)):
        raise InvalidInputError(f"{name} must be a pandas DataFrame or Series, got {type(data).__name__}.")
    try:
        frame = data if isinstance(data, pd.DataFrame) else pd.DataFrame(data)
        frame = frame.astype(float)
    except (TypeError, ValueError) as exc:
        raise InvalidInputError(f"{name} contains non-numeric values.") from exc
    if frame.empty:
        raise InvalidInputError(f"{name} is empty.")
    return frame


def ensure_min_length(data: Union[pd.Series, pd.DataFrame], required: int, what: str) -> None:
    """Raise :class:`InsufficientDataError` if ``data`` has fewer than ``required`` rows."""
    available = len(data.dropna(how="all")) if isinstance(data, pd.DataFrame) else len(data.dropna())
    if available < required:
        raise InsufficientDataError(
            f"{what} needs at least {required} observations, but only {available} are available."
        )


def validate_weights(weights, n_assets: int, allow_short: bool = False, tol: float = 1e-6) -> np.ndarray:
    """Validate portfolio weights and return them as a numpy array.

    Weights must have one entry per asset, be numeric, sum to 1 (within
    ``tol``) and - unless ``allow_short`` - be non-negative.
    """
    if isinstance(weights, (str, bytes)) or weights is None:
        raise InvalidInputError("weights must be a list/array of numbers.")
    try:
        arr = np.asarray(weights, dtype=float).ravel()
    except (TypeError, ValueError) as exc:
        raise InvalidInputError("weights must contain only numbers.") from exc
    if arr.size != n_assets:
        raise InvalidInputError(f"Expected {n_assets} weights (one per asset), got {arr.size}.")
    if not np.all(np.isfinite(arr)):
        raise InvalidInputError("weights must be finite numbers.")
    if not allow_short and np.any(arr < 0):
        raise InvalidInputError("Negative weights (short positions) are not allowed; set allow_short=True.")
    if abs(arr.sum() - 1.0) > tol:
        raise InvalidInputError(f"weights must sum to 1, but they sum to {arr.sum():.6f}.")
    return arr


def validate_choice(value, name: str, choices: Sequence[str]) -> str:
    """Case-insensitive check that ``value`` is one of ``choices``."""
    if not isinstance(value, str) or value.lower() not in [c.lower() for c in choices]:
        raise InvalidInputError(f"{name} must be one of {list(choices)}, got {value!r}.")
    return value.lower()
