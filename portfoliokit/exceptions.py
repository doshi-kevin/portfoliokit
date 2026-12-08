"""Custom exception hierarchy for portfoliokit.

Every error raised deliberately by the package derives from
:class:`PortfolioKitError`, so callers can catch *all* package errors with a
single ``except PortfolioKitError`` clause, or catch a specific subclass when
they want finer control.

``InvalidInputError`` also subclasses :class:`ValueError` so that code written
against standard Python conventions (``except ValueError``) keeps working.
"""


class PortfolioKitError(Exception):
    """Base class for every error raised by portfoliokit."""


class InvalidInputError(PortfolioKitError, ValueError):
    """Raised when a user-supplied argument has the wrong type or value.

    Examples: a negative window length, a confidence level of 1.5, weights
    that do not sum to one, a date string that cannot be parsed.
    """


class DataFetchError(PortfolioKitError):
    """Raised when market data cannot be downloaded or loaded.

    Examples: no internet connection, an unknown ticker symbol, a missing CSV
    file, or a CSV file without a date column.
    """


class InsufficientDataError(PortfolioKitError):
    """Raised when there are too few observations for a calculation.

    Example: asking for a 200-day moving average on 50 days of prices.
    """
