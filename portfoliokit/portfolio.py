"""Module 4 - Portfolio construction and optimization.

The :class:`Portfolio` class combines several assets with weights and
answers the questions an investor asks:

* What return and risk should I expect from these weights?
* Which assets contribute most to portfolio risk?
* What do the efficient frontier, maximum-Sharpe and minimum-variance
  portfolios look like (Modern Portfolio Theory, Monte Carlo simulation)?
* How would $10,000 have grown, with or without periodic rebalancing?
"""

from typing import Dict, Optional, Sequence, Union

import numpy as np
import pandas as pd

from . import risk
from .exceptions import InsufficientDataError, InvalidInputError
from .validation import (
    ensure_min_length,
    to_frame,
    validate_choice,
    validate_number,
    validate_positive_int,
    validate_weights,
)

WeightsLike = Union[Sequence[float], np.ndarray, Dict[str, float], pd.Series]

_REBALANCE_FREQ = {"none": None, "monthly": "M", "quarterly": "Q", "yearly": "Y"}


class Portfolio:
    """A collection of assets with target weights.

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
    """

    def __init__(
        self,
        prices: pd.DataFrame,
        weights: Optional[WeightsLike] = None,
        risk_free_rate: float = 0.0,
        periods_per_year: int = risk.TRADING_DAYS,
        allow_short: bool = False,
    ):
        if not isinstance(prices, pd.DataFrame):
            raise InvalidInputError(
                f"prices must be a pandas DataFrame with one column per asset, got {type(prices).__name__}."
            )
        frame = to_frame(prices, "prices").dropna(how="any")
        if frame.shape[1] < 2:
            raise InvalidInputError("A portfolio needs at least two assets (columns).")
        ensure_min_length(frame, 3, "Portfolio analysis")

        self.prices = frame
        self.tickers = [str(c) for c in frame.columns]
        self.risk_free_rate = validate_number(risk_free_rate, "risk_free_rate", -1.0, 1.0)
        self.periods_per_year = validate_positive_int(periods_per_year, "periods_per_year")
        self.allow_short = bool(allow_short)
        self.returns = risk.simple_returns(frame)
        self._weights = np.repeat(1.0 / len(self.tickers), len(self.tickers))
        if weights is not None:
            self.set_weights(weights)

    # ------------------------------------------------------------------ weights
    def _coerce_weights(self, weights: Optional[WeightsLike]) -> np.ndarray:
        if weights is None:
            return self._weights
        if isinstance(weights, (dict, pd.Series)):
            mapping = {str(k).upper(): v for k, v in dict(weights).items()}
            unknown = set(mapping) - {t.upper() for t in self.tickers}
            if unknown:
                raise InvalidInputError(f"Unknown tickers in weights: {sorted(unknown)}.")
            weights = [mapping.get(t.upper(), 0.0) for t in self.tickers]
        return validate_weights(weights, len(self.tickers), self.allow_short)

    @property
    def weights(self) -> pd.Series:
        """Current target weights as a Series indexed by ticker."""
        return pd.Series(self._weights, index=self.tickers, name="Weight")

    def set_weights(self, weights: WeightsLike) -> "Portfolio":
        """Validate and store new target weights; returns ``self`` for chaining."""
        self._weights = self._coerce_weights(weights)
        return self

    # ------------------------------------------------------------------ statistics
    @property
    def mean_returns(self) -> pd.Series:
        """Annualized arithmetic mean return of each asset."""
        return self.returns.mean() * self.periods_per_year

    @property
    def cov_matrix(self) -> pd.DataFrame:
        """Annualized covariance matrix of asset returns."""
        return self.returns.cov() * self.periods_per_year

    @property
    def correlation_matrix(self) -> pd.DataFrame:
        """Correlation matrix of asset returns."""
        return self.returns.corr()

    def portfolio_returns(self, weights: Optional[WeightsLike] = None) -> pd.Series:
        """Daily returns of a portfolio rebalanced to ``weights`` every period."""
        w = self._coerce_weights(weights)
        return pd.Series(self.returns.to_numpy() @ w, index=self.returns.index, name="Portfolio")

    def expected_return(self, weights: Optional[WeightsLike] = None) -> float:
        """Annualized expected return ``w' mu``."""
        return float(self._coerce_weights(weights) @ self.mean_returns.to_numpy())

    def volatility(self, weights: Optional[WeightsLike] = None) -> float:
        """Annualized volatility ``sqrt(w' Sigma w)``."""
        w = self._coerce_weights(weights)
        return float(np.sqrt(w @ self.cov_matrix.to_numpy() @ w))

    def sharpe(self, weights: Optional[WeightsLike] = None) -> float:
        """Annualized Sharpe ratio of the portfolio."""
        vol = self.volatility(weights)
        if vol == 0:
            return float("nan")
        return (self.expected_return(weights) - self.risk_free_rate) / vol

    def risk_contribution(self, weights: Optional[WeightsLike] = None) -> pd.Series:
        """Share of total portfolio variance contributed by each asset (sums to 1)."""
        w = self._coerce_weights(weights)
        cov = self.cov_matrix.to_numpy()
        total_var = w @ cov @ w
        if total_var == 0:
            raise InvalidInputError("Portfolio variance is zero; risk contribution is undefined.")
        return pd.Series(w * (cov @ w) / total_var, index=self.tickers, name="Risk Contribution")

    def summary(self, weights: Optional[WeightsLike] = None, benchmark_returns=None) -> pd.Series:
        """Key statistics for the portfolio as a labelled Series."""
        port = self.portfolio_returns(weights)
        table = risk.performance_summary(
            port, benchmark_returns, self.risk_free_rate, periods_per_year=self.periods_per_year
        )
        return table.iloc[:, 0].rename("Portfolio")

    # ------------------------------------------------------------------ optimization
    def simulate_random_portfolios(self, n_portfolios: int = 5000, seed: Optional[int] = None) -> pd.DataFrame:
        """Monte Carlo simulation of random long-only portfolios.

        Returns
        -------
        DataFrame with columns ``Return``, ``Volatility``, ``Sharpe`` and one
        weight column per ticker - ideal for plotting the efficient frontier.
        """
        n_portfolios = validate_positive_int(n_portfolios, "n_portfolios", minimum=10)
        if n_portfolios > 1_000_000:
            raise InvalidInputError("n_portfolios must be <= 1,000,000 to keep memory usage reasonable.")
        rng = np.random.default_rng(seed)
        w = rng.dirichlet(np.ones(len(self.tickers)), size=n_portfolios)
        mu = self.mean_returns.to_numpy()
        cov = self.cov_matrix.to_numpy()
        rets = w @ mu
        vols = np.sqrt(np.einsum("ij,jk,ik->i", w, cov, w))
        with np.errstate(divide="ignore", invalid="ignore"):
            sharpes = np.where(vols > 0, (rets - self.risk_free_rate) / vols, np.nan)
        out = pd.DataFrame({"Return": rets, "Volatility": vols, "Sharpe": sharpes})
        return pd.concat([out, pd.DataFrame(w, columns=self.tickers)], axis=1)

    def max_sharpe_portfolio(self, n_portfolios: int = 20000, seed: Optional[int] = 42) -> pd.Series:
        """Best Sharpe ratio among simulated long-only portfolios."""
        sims = self.simulate_random_portfolios(n_portfolios, seed)
        if sims["Sharpe"].isna().all():
            raise InsufficientDataError("Sharpe ratios are undefined (zero volatility).")
        return sims.loc[sims["Sharpe"].idxmax()]

    def min_variance_portfolio(self, n_portfolios: int = 20000, seed: Optional[int] = 42) -> pd.Series:
        """Lowest-volatility portfolio.

        With ``allow_short=True`` the exact closed-form solution
        ``w = inv(S) 1 / (1' inv(S) 1)`` is used; otherwise the best of
        ``n_portfolios`` simulated long-only portfolios is returned.
        """
        if self.allow_short:
            cov = self.cov_matrix.to_numpy()
            ones = np.ones(len(self.tickers))
            try:
                inv_ones = np.linalg.solve(cov, ones)
            except np.linalg.LinAlgError as exc:
                raise InvalidInputError(
                    "Covariance matrix is singular (assets may be perfectly correlated)."
                ) from exc
            w = inv_ones / inv_ones.sum()
            row = {"Return": self.expected_return(w), "Volatility": self.volatility(w), "Sharpe": self.sharpe(w)}
            row.update(dict(zip(self.tickers, w)))
            return pd.Series(row)
        sims = self.simulate_random_portfolios(n_portfolios, seed)
        return sims.loc[sims["Volatility"].idxmin()]

    @staticmethod
    def weights_from(result: pd.Series, tickers: Sequence[str]) -> pd.Series:
        """Extract the weight entries from an optimizer result row."""
        return result[list(tickers)].astype(float).rename("Weight")

    # ------------------------------------------------------------------ simulation
    def simulate_growth(
        self,
        initial_value: float = 10_000.0,
        weights: Optional[WeightsLike] = None,
        rebalance: str = "none",
    ) -> pd.Series:
        """Historical value of an investment in the portfolio.

        Parameters
        ----------
        initial_value : float
            Starting capital.
        rebalance : {"none", "monthly", "quarterly", "yearly"}
            ``"none"`` = buy-and-hold (weights drift with prices); otherwise
            weights are reset to target at the first trading day of each
            period.
        """
        initial_value = validate_number(initial_value, "initial_value", 0.0, inclusive=False)
        freq_key = validate_choice(rebalance, "rebalance", tuple(_REBALANCE_FREQ))
        target = self._coerce_weights(weights)

        rets = self.returns.to_numpy()
        dates = self.returns.index
        if _REBALANCE_FREQ[freq_key] is None:
            rebalance_days = np.zeros(len(dates), dtype=bool)
        else:
            period = dates.to_period(_REBALANCE_FREQ[freq_key])
            rebalance_days = np.r_[False, period[1:] != period[:-1]]

        holdings = initial_value * target  # money invested in each asset
        values = np.empty(len(dates))
        for i, day_returns in enumerate(rets):
            if rebalance_days[i]:
                holdings = holdings.sum() * target
            holdings = holdings * (1 + day_returns)
            values[i] = holdings.sum()

        start = pd.Series([initial_value], index=[self.prices.index[0]])
        growth = pd.concat([start, pd.Series(values, index=dates)])
        growth.name = f"Portfolio ({freq_key})"
        return growth

    def __repr__(self) -> str:
        weights = ", ".join(f"{t}={w:.1%}" for t, w in zip(self.tickers, self._weights))
        period = f"{self.prices.index[0].date()} to {self.prices.index[-1].date()}"
        return f"Portfolio({weights}; {len(self.prices)} prices, {period})"
