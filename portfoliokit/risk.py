"""Module 3 - Returns and risk metrics.

Functions to turn prices into returns and measure risk-adjusted
performance: annualized return/volatility, Sharpe and Sortino ratios,
maximum drawdown, Value-at-Risk (VaR), Conditional VaR (Expected Shortfall),
beta and Jensen's alpha.

Functions accept a Series (one asset) or a DataFrame (one column per asset).
Series in -> scalar out; DataFrame in -> Series (one value per asset) out.
"""

from typing import Union

import numpy as np
import pandas as pd

from .exceptions import InvalidInputError
from .validation import (
    ensure_min_length,
    to_frame,
    to_series,
    validate_choice,
    validate_confidence,
    validate_number,
    validate_positive_int,
)

TRADING_DAYS = 252
_ZERO_TOL = 1e-12  # volatility below this is treated as zero (floating-point noise)
Data = Union[pd.Series, pd.DataFrame]


# --------------------------------------------------------------------------- helpers
def _as_data(data, name: str = "returns") -> Data:
    """Validate input, keeping Series as Series and frames as frames."""
    if isinstance(data, pd.DataFrame):
        return to_frame(data, name)
    return to_series(data, name)


def _scalar_or_series(result):
    """Collapse 0-d / single numpy results into python floats."""
    if isinstance(result, pd.Series):
        return result.astype(float)
    return float(result)


def _norm_ppf(p: float) -> float:
    """Inverse of the standard normal CDF (Acklam's rational approximation).

    Accurate to about 1e-9 - implemented here because scipy is not an
    allowed dependency.
    """
    if not 0 < p < 1:
        raise InvalidInputError("probability must be strictly between 0 and 1.")
    a = [-3.969683028665376e01, 2.209460984245205e02, -2.759285104469687e02,
         1.383577518672690e02, -3.066479806614716e01, 2.506628277459239e00]
    b = [-5.447609879822406e01, 1.615858368580409e02, -1.556989798598866e02,
         6.680131188771972e01, -1.328068155288572e01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e00,
         -2.549732539343734e00, 4.374664141464968e00, 2.938163982698783e00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e00,
         3.754408661907416e00]
    p_low = 0.02425
    if p < p_low:
        q = np.sqrt(-2 * np.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    if p > 1 - p_low:
        return -_norm_ppf(1 - p)
    q = p - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
           (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)


# --------------------------------------------------------------------------- returns
def simple_returns(prices: Data) -> Data:
    """Period-over-period percentage returns, ``P_t / P_{t-1} - 1``."""
    data = _as_data(prices, "prices")
    ensure_min_length(data, 2, "Returns")
    if (data.dropna() <= 0).to_numpy().any():
        raise InvalidInputError("prices must be strictly positive to compute returns.")
    return data.pct_change(fill_method=None).iloc[1:]


def log_returns(prices: Data) -> Data:
    """Continuously-compounded returns, ``ln(P_t / P_{t-1})``."""
    data = _as_data(prices, "prices")
    ensure_min_length(data, 2, "Returns")
    if (data.dropna() <= 0).to_numpy().any():
        raise InvalidInputError("prices must be strictly positive to compute log returns.")
    return np.log(data / data.shift(1)).iloc[1:]


def cumulative_returns(returns: Data) -> Data:
    """Growth of 1 unit of currency minus 1, i.e. ``prod(1 + r) - 1``."""
    data = _as_data(returns)
    return (1 + data.fillna(0)).cumprod() - 1


# --------------------------------------------------------------------------- metrics
def annualized_return(returns: Data, periods_per_year: int = TRADING_DAYS):
    """Compound annual growth rate implied by periodic ``returns``."""
    data = _as_data(returns).dropna(how="all")
    periods_per_year = validate_positive_int(periods_per_year, "periods_per_year")
    ensure_min_length(data, 1, "Annualized return")
    growth = (1 + data).prod()
    n = data.count()
    return _scalar_or_series(growth ** (periods_per_year / n) - 1)


def annualized_volatility(returns: Data, periods_per_year: int = TRADING_DAYS):
    """Standard deviation of returns scaled by ``sqrt(periods_per_year)``."""
    data = _as_data(returns)
    periods_per_year = validate_positive_int(periods_per_year, "periods_per_year")
    ensure_min_length(data, 2, "Volatility")
    return _scalar_or_series(data.std(ddof=1) * np.sqrt(periods_per_year))


def sharpe_ratio(returns: Data, risk_free_rate: float = 0.0, periods_per_year: int = TRADING_DAYS):
    """Annualized excess return per unit of total volatility.

    ``risk_free_rate`` is an *annual* rate, e.g. ``0.04`` for 4 %.
    Returns NaN when volatility is zero.
    """
    data = _as_data(returns)
    rf = validate_number(risk_free_rate, "risk_free_rate", -1.0, 1.0)
    periods_per_year = validate_positive_int(periods_per_year, "periods_per_year")
    ensure_min_length(data, 2, "Sharpe ratio")
    excess = data - rf / periods_per_year
    vol = excess.std(ddof=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = excess.mean() / vol * np.sqrt(periods_per_year)
    if isinstance(ratio, pd.Series):
        ratio = ratio.where(vol > _ZERO_TOL)
    elif vol <= _ZERO_TOL:
        ratio = float("nan")
    return _scalar_or_series(ratio)


def sortino_ratio(returns: Data, risk_free_rate: float = 0.0, periods_per_year: int = TRADING_DAYS):
    """Like Sharpe, but only penalises *downside* volatility."""
    data = _as_data(returns)
    rf = validate_number(risk_free_rate, "risk_free_rate", -1.0, 1.0)
    periods_per_year = validate_positive_int(periods_per_year, "periods_per_year")
    ensure_min_length(data, 2, "Sortino ratio")
    excess = data - rf / periods_per_year
    downside = np.sqrt((excess.clip(upper=0) ** 2).mean())
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = excess.mean() / downside * np.sqrt(periods_per_year)
    if isinstance(ratio, pd.Series):
        ratio = ratio.where(downside > _ZERO_TOL)
    elif downside <= _ZERO_TOL:
        ratio = float("nan")
    return _scalar_or_series(ratio)


def drawdown_series(returns: Data) -> Data:
    """Percentage decline from the running peak at each date (values <= 0)."""
    data = _as_data(returns)
    wealth = (1 + data.fillna(0)).cumprod()
    peak = wealth.cummax().clip(lower=1.0)  # start counting from initial capital
    return wealth / peak - 1


def max_drawdown(returns: Data):
    """Largest peak-to-trough loss, as a negative number (e.g. -0.35)."""
    data = _as_data(returns)
    ensure_min_length(data, 1, "Max drawdown")
    return _scalar_or_series(drawdown_series(data).min())


def calmar_ratio(returns: Data, periods_per_year: int = TRADING_DAYS):
    """Annualized return divided by the absolute maximum drawdown."""
    ann = annualized_return(returns, periods_per_year)
    mdd = max_drawdown(returns)
    with np.errstate(divide="ignore", invalid="ignore"):
        if isinstance(mdd, pd.Series):
            return (ann / mdd.abs()).where(mdd < 0)
        return float("nan") if mdd == 0 else float(ann / abs(mdd))


def value_at_risk(returns: Data, confidence: float = 0.95, method: str = "historical"):
    """One-period Value-at-Risk, reported as a *positive* loss fraction.

    A 95 % VaR of 0.02 means: on 95 % of days the loss should not exceed 2 %.

    Parameters
    ----------
    method : {"historical", "parametric"}
        ``historical`` uses the empirical quantile of past returns;
        ``parametric`` assumes normally distributed returns.
    """
    data = _as_data(returns)
    confidence = validate_confidence(confidence)
    method = validate_choice(method, "method", ("historical", "parametric"))
    ensure_min_length(data, 2, "Value-at-Risk")
    if method == "historical":
        var = -data.quantile(1 - confidence)
    else:
        z = _norm_ppf(1 - confidence)
        var = -(data.mean() + z * data.std(ddof=1))
    return _scalar_or_series(var)


def conditional_var(returns: Data, confidence: float = 0.95):
    """Expected Shortfall: average loss on the days that breach the VaR."""
    data = _as_data(returns)
    confidence = validate_confidence(confidence)
    ensure_min_length(data, 2, "Conditional VaR")

    def _cvar(col: pd.Series) -> float:
        col = col.dropna()
        cutoff = col.quantile(1 - confidence)
        return float(-col[col <= cutoff].mean())

    if isinstance(data, pd.DataFrame):
        return data.apply(_cvar).astype(float)
    return _cvar(data)


def _align(asset: Data, benchmark) -> tuple:
    asset = _as_data(asset)
    bench = to_series(benchmark, "benchmark_returns")
    if not isinstance(benchmark, pd.Series):
        if len(bench) != len(asset):
            raise InvalidInputError("benchmark_returns must have the same length as returns.")
        bench.index = asset.index
    joined_index = asset.dropna(how="all").index.intersection(bench.dropna().index)
    if len(joined_index) < 3:
        raise InvalidInputError("returns and benchmark_returns share fewer than 3 dates.")
    return asset.loc[joined_index], bench.loc[joined_index]


def beta(returns: Data, benchmark_returns):
    """Sensitivity of the asset to the benchmark: ``cov(r, m) / var(m)``."""
    asset, bench = _align(returns, benchmark_returns)
    var_m = bench.var(ddof=1)
    if var_m == 0:
        raise InvalidInputError("benchmark_returns have zero variance; beta is undefined.")
    if isinstance(asset, pd.DataFrame):
        return asset.apply(lambda col: col.cov(bench) / var_m).astype(float)
    return float(asset.cov(bench) / var_m)


def alpha(returns: Data, benchmark_returns, risk_free_rate: float = 0.0,
          periods_per_year: int = TRADING_DAYS):
    """Jensen's alpha (annualized): return in excess of what CAPM predicts."""
    rf = validate_number(risk_free_rate, "risk_free_rate", -1.0, 1.0)
    periods_per_year = validate_positive_int(periods_per_year, "periods_per_year")
    asset, bench = _align(returns, benchmark_returns)
    b = beta(asset, bench)
    rf_p = rf / periods_per_year
    daily_alpha = (asset.mean() - rf_p) - b * (bench.mean() - rf_p)
    return _scalar_or_series(daily_alpha * periods_per_year)


def performance_summary(
    returns: Data,
    benchmark_returns=None,
    risk_free_rate: float = 0.0,
    confidence: float = 0.95,
    periods_per_year: int = TRADING_DAYS,
) -> pd.DataFrame:
    """One table with every key metric; rows = metrics, columns = assets.

    If ``benchmark_returns`` is provided, beta and alpha rows are added.
    """
    frame = to_frame(returns, "returns")
    rows = {
        "Annual Return": annualized_return(frame, periods_per_year),
        "Annual Volatility": annualized_volatility(frame, periods_per_year),
        "Sharpe Ratio": sharpe_ratio(frame, risk_free_rate, periods_per_year),
        "Sortino Ratio": sortino_ratio(frame, risk_free_rate, periods_per_year),
        "Max Drawdown": max_drawdown(frame),
        "Calmar Ratio": calmar_ratio(frame, periods_per_year),
        f"VaR {confidence:.0%} (daily)": value_at_risk(frame, confidence),
        f"CVaR {confidence:.0%} (daily)": conditional_var(frame, confidence),
    }
    if benchmark_returns is not None:
        rows["Beta"] = beta(frame, benchmark_returns)
        rows["Alpha (annual)"] = alpha(frame, benchmark_returns, risk_free_rate, periods_per_year)
    return pd.DataFrame(rows).T
