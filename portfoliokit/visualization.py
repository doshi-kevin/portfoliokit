"""Module 6 - Visualization with matplotlib.

Every plotting function:

* accepts an optional ``ax`` (matplotlib Axes) so plots can be combined in
  custom layouts,
* accepts an optional ``save_path`` to write the figure to disk,
* returns the matplotlib ``Figure`` so callers can customise it further.
"""

from typing import Optional, Sequence

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import indicators, risk
from .exceptions import InvalidInputError, PortfolioKitError
from .validation import to_frame, to_series

_COLORS = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f"]


def _get_ax(ax, figsize=(10, 5)):
    if ax is None:
        fig, ax = plt.subplots(figsize=figsize)
        return fig, ax
    if not hasattr(ax, "plot"):
        raise InvalidInputError("ax must be a matplotlib Axes object.")
    return ax.figure, ax


def _finish(fig, save_path: Optional[str]):
    fig.tight_layout()
    if save_path:
        try:
            fig.savefig(save_path, dpi=150, bbox_inches="tight")
        except (OSError, ValueError) as exc:
            raise PortfolioKitError(f"Could not save figure to {save_path}: {exc}") from exc
    return fig


def plot_prices(prices, normalize: bool = False, title: str = "Price History", ax=None,
                save_path: Optional[str] = None):
    """Line chart of one or more price series.

    ``normalize=True`` rebases every series to 100 at the first date so
    assets with very different prices can be compared.
    """
    frame = to_frame(prices, "prices")
    if normalize:
        first = frame.bfill().iloc[0]
        if (first <= 0).any():
            raise InvalidInputError("Cannot normalize: first prices must be positive.")
        frame = frame / first * 100
    fig, ax = _get_ax(ax)
    for i, col in enumerate(frame.columns):
        ax.plot(frame.index, frame[col], label=str(col), color=_COLORS[i % len(_COLORS)], linewidth=1.4)
    ax.set_title(title, fontsize=13, fontweight="bold")
    ax.set_ylabel("Value (start = 100)" if normalize else "Price")
    ax.grid(alpha=0.3)
    ax.legend(loc="upper left", frameon=False)
    return _finish(fig, save_path)


def plot_technical_dashboard(prices, sma_windows: Sequence[int] = (50, 200), bollinger_window: int = 20,
                             title: Optional[str] = None, save_path: Optional[str] = None):
    """Three-panel chart: price + SMAs + Bollinger Bands, RSI, and MACD."""
    series = to_series(prices, "prices")
    name = title or f"{series.name or 'Asset'} - Technical Dashboard"
    fig, (ax1, ax2, ax3) = plt.subplots(
        3, 1, figsize=(11, 8), sharex=True, gridspec_kw={"height_ratios": [3, 1, 1]}
    )
    ax1.plot(series.index, series, color="black", linewidth=1.2, label="Price")
    for i, w in enumerate(sma_windows):
        ax1.plot(series.index, indicators.sma(series, w), linewidth=1.1,
                 color=_COLORS[(i + 1) % len(_COLORS)], label=f"SMA {w}")
    bands = indicators.bollinger_bands(series, bollinger_window)
    ax1.fill_between(series.index, bands["Lower"], bands["Upper"], color="#1f77b4", alpha=0.12,
                     label=f"Bollinger ({bollinger_window}, 2s)")
    signals = indicators.crossover_signals(
        indicators.sma(series, sma_windows[0]), indicators.sma(series, sma_windows[-1])
    ) if len(sma_windows) >= 2 else pd.Series(0, index=series.index)
    ax1.scatter(series.index[signals == 1], series[signals == 1], marker="^", color="green", s=90,
                zorder=5, label="Golden cross")
    ax1.scatter(series.index[signals == -1], series[signals == -1], marker="v", color="red", s=90,
                zorder=5, label="Death cross")
    ax1.set_title(name, fontsize=13, fontweight="bold")
    ax1.legend(loc="upper left", fontsize=8, frameon=False, ncol=3)
    ax1.grid(alpha=0.3)

    r = indicators.rsi(series)
    ax2.plot(r.index, r, color="#9467bd", linewidth=1)
    ax2.axhline(70, color="red", linestyle="--", linewidth=0.8)
    ax2.axhline(30, color="green", linestyle="--", linewidth=0.8)
    ax2.set_ylim(0, 100)
    ax2.set_ylabel("RSI")
    ax2.grid(alpha=0.3)

    m = indicators.macd(series)
    ax3.plot(m.index, m["MACD"], label="MACD", color="#1f77b4", linewidth=1)
    ax3.plot(m.index, m["Signal"], label="Signal", color="#ff7f0e", linewidth=1)
    ax3.bar(m.index, m["Histogram"], color=np.where(m["Histogram"] >= 0, "#2ca02c", "#d62728"),
            width=1.0, alpha=0.5)
    ax3.set_ylabel("MACD")
    ax3.legend(loc="upper left", fontsize=8, frameon=False)
    ax3.grid(alpha=0.3)
    return _finish(fig, save_path)


def plot_returns_distribution(returns, confidence: float = 0.95, bins: int = 60, ax=None,
                              save_path: Optional[str] = None):
    """Histogram of returns with the historical VaR and CVaR marked."""
    series = to_series(returns, "returns").dropna()
    var = risk.value_at_risk(series, confidence)
    cvar = risk.conditional_var(series, confidence)
    fig, ax = _get_ax(ax)
    ax.hist(series * 100, bins=bins, color="#1f77b4", alpha=0.75, edgecolor="white")
    ax.axvline(-var * 100, color="#ff7f0e", linestyle="--", linewidth=2,
               label=f"VaR {confidence:.0%}: {var:.2%}")
    ax.axvline(-cvar * 100, color="#d62728", linestyle="--", linewidth=2,
               label=f"CVaR {confidence:.0%}: {cvar:.2%}")
    ax.set_title(f"Distribution of Daily Returns - {series.name or 'Asset'}", fontsize=13, fontweight="bold")
    ax.set_xlabel("Daily return (%)")
    ax.set_ylabel("Frequency")
    ax.legend(frameon=False)
    ax.grid(alpha=0.3)
    return _finish(fig, save_path)


def plot_drawdown(returns, ax=None, save_path: Optional[str] = None):
    """Underwater chart: percentage below the running peak over time."""
    frame = to_frame(returns, "returns")
    dd = risk.drawdown_series(frame) * 100
    fig, ax = _get_ax(ax, figsize=(10, 4))
    for i, col in enumerate(dd.columns):
        color = _COLORS[i % len(_COLORS)]
        ax.plot(dd.index, dd[col], color=color, linewidth=1, label=f"{col} (max {dd[col].min():.1f}%)")
        ax.fill_between(dd.index, dd[col], 0, color=color, alpha=0.15)
    ax.set_title("Drawdown from Peak", fontsize=13, fontweight="bold")
    ax.set_ylabel("Drawdown (%)")
    ax.legend(loc="lower left", frameon=False)
    ax.grid(alpha=0.3)
    return _finish(fig, save_path)


def plot_correlation_heatmap(returns, ax=None, save_path: Optional[str] = None):
    """Heatmap of the correlation matrix of asset returns."""
    frame = to_frame(returns, "returns")
    if frame.shape[1] < 2:
        raise InvalidInputError("Need at least two assets for a correlation heatmap.")
    corr = frame.corr()
    fig, ax = _get_ax(ax, figsize=(1.2 * len(corr) + 3, 1.0 * len(corr) + 2))
    im = ax.imshow(corr.to_numpy(), cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(corr)))
    ax.set_yticks(range(len(corr)))
    ax.set_xticklabels(corr.columns, rotation=45, ha="right")
    ax.set_yticklabels(corr.index)
    for i in range(len(corr)):
        for j in range(len(corr)):
            val = corr.iat[i, j]
            ax.text(j, i, f"{val:.2f}", ha="center", va="center",
                    color="white" if abs(val) > 0.6 else "black", fontsize=9)
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    ax.set_title("Correlation of Daily Returns", fontsize=13, fontweight="bold")
    return _finish(fig, save_path)


def plot_efficient_frontier(simulations: pd.DataFrame, max_sharpe: Optional[pd.Series] = None,
                            min_variance: Optional[pd.Series] = None, current: Optional[tuple] = None,
                            ax=None, save_path: Optional[str] = None):
    """Scatter of simulated portfolios coloured by Sharpe ratio.

    Parameters
    ----------
    simulations : DataFrame
        Output of :meth:`Portfolio.simulate_random_portfolios`.
    max_sharpe, min_variance : Series, optional
        Optimizer results to highlight.
    current : (volatility, return) tuple, optional
        Mark the user's current portfolio.
    """
    if not isinstance(simulations, pd.DataFrame) or not {"Return", "Volatility", "Sharpe"} <= set(simulations):
        raise InvalidInputError("simulations must be the DataFrame returned by simulate_random_portfolios().")
    fig, ax = _get_ax(ax, figsize=(10, 6))
    sc = ax.scatter(simulations["Volatility"] * 100, simulations["Return"] * 100, c=simulations["Sharpe"],
                    cmap="viridis", s=6, alpha=0.6)
    fig.colorbar(sc, ax=ax, label="Sharpe ratio")
    if max_sharpe is not None:
        ax.scatter(max_sharpe["Volatility"] * 100, max_sharpe["Return"] * 100, marker="*", s=400,
                   color="red", edgecolor="black", label="Max Sharpe", zorder=5)
    if min_variance is not None:
        ax.scatter(min_variance["Volatility"] * 100, min_variance["Return"] * 100, marker="D", s=150,
                   color="orange", edgecolor="black", label="Min Volatility", zorder=5)
    if current is not None:
        ax.scatter(current[0] * 100, current[1] * 100, marker="o", s=150, color="white",
                   edgecolor="black", label="Current", zorder=5)
    ax.set_xlabel("Annual volatility (%)")
    ax.set_ylabel("Annual expected return (%)")
    ax.set_title("Efficient Frontier (Monte Carlo)", fontsize=13, fontweight="bold")
    ax.grid(alpha=0.3)
    if max_sharpe is not None or min_variance is not None or current is not None:
        ax.legend(loc="upper left", frameon=True)
    return _finish(fig, save_path)


def plot_weights(weights, title: str = "Portfolio Weights", ax=None, save_path: Optional[str] = None):
    """Horizontal bar chart of portfolio weights (or risk contributions)."""
    series = to_series(weights, "weights").sort_values()
    fig, ax = _get_ax(ax, figsize=(7, 0.5 * len(series) + 2))
    ax.barh([str(i) for i in series.index], series * 100, color=_COLORS[0])
    for i, v in enumerate(series * 100):
        ax.text(v, i, f" {v:.1f}%", va="center")
    ax.set_xlabel("Percent")
    ax.set_title(title, fontsize=13, fontweight="bold")
    ax.grid(alpha=0.3, axis="x")
    return _finish(fig, save_path)


def plot_backtest(result, ax=None, save_path: Optional[str] = None):
    """Equity curve of a :class:`~portfoliokit.backtest.BacktestResult` vs buy-and-hold."""
    if not all(hasattr(result, a) for a in ("equity", "benchmark", "positions")):
        raise InvalidInputError("result must be a BacktestResult returned by run_backtest().")
    fig, ax = _get_ax(ax)
    ax.plot(result.equity.index, result.equity, label=result.name, color="#1f77b4", linewidth=1.5)
    ax.plot(result.benchmark.index, result.benchmark, label="Buy & Hold", color="gray", linewidth=1.2,
            linestyle="--")
    in_market = result.positions.reindex(result.equity.index).fillna(0) > 0
    ax.fill_between(result.equity.index, 0, 1, where=in_market, color="#2ca02c", alpha=0.08,
                    transform=ax.get_xaxis_transform(), label="Invested")
    ax.set_title(f"Backtest: {result.name}", fontsize=13, fontweight="bold")
    ax.set_ylabel("Portfolio value ($)")
    ax.legend(loc="upper left", frameon=False)
    ax.grid(alpha=0.3)
    return _finish(fig, save_path)


def plot_growth(series_list, title: str = "Growth of Investment", ax=None, save_path: Optional[str] = None):
    """Compare one or more value-over-time Series (e.g. rebalancing choices)."""
    if isinstance(series_list, pd.Series):
        series_list = [series_list]
    if not series_list:
        raise InvalidInputError("series_list must contain at least one Series.")
    fig, ax = _get_ax(ax)
    for i, s in enumerate(series_list):
        s = to_series(s, "series")
        ax.plot(s.index, s, label=s.name, color=_COLORS[i % len(_COLORS)], linewidth=1.4)
    ax.set_title(title, fontsize=13, fontweight="bold")
    ax.set_ylabel("Value ($)")
    ax.legend(loc="upper left", frameon=False)
    ax.grid(alpha=0.3)
    return _finish(fig, save_path)
