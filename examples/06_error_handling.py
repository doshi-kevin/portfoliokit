"""Example 6 - How portfoliokit handles user mistakes gracefully.

Every mistake below raises a clear portfoliokit exception instead of an
obscure pandas/numpy traceback. Run:  python examples/06_error_handling.py
"""

import warnings

import portfoliokit as pk
from portfoliokit import DataFetchError, InsufficientDataError, InvalidInputError, PortfolioKitError
from _common import banner

prices = pk.generate_sample_prices(["AAA", "BBB", "CCC"], periods=120)

mistakes = {
    "Ticker is a number":            lambda: pk.fetch_prices(12345, "2024-01-01"),
    "Start date after end date":     lambda: pk.fetch_prices("AAPL", "2024-06-01", "2024-01-01"),
    "Unparseable date":              lambda: pk.fetch_prices("AAPL", "01/32/2024"),
    "Negative moving-average window": lambda: pk.sma(prices["AAA"], -5),
    "Window longer than the data":   lambda: pk.sma(prices["AAA"], 500),
    "Text instead of prices":        lambda: pk.rsi(["ten", "eleven", "twelve"]),
    "Confidence given as 95":        lambda: pk.value_at_risk(pk.simple_returns(prices["AAA"]), 95),
    "Weights do not sum to 1":       lambda: pk.Portfolio(prices, weights=[0.5, 0.3, 0.1]),
    "Wrong number of weights":       lambda: pk.Portfolio(prices, weights=[0.5, 0.5]),
    "Unknown ticker in weights":     lambda: pk.Portfolio(prices, weights={"ZZZ": 1.0}),
    "Missing CSV file":              lambda: pk.load_csv("does_not_exist.csv"),
    "Position size above 100%":      lambda: pk.run_backtest(prices["AAA"], [2.0] * 120),
    "Unknown rebalance frequency":   lambda: pk.Portfolio(prices).simulate_growth(rebalance="hourly"),
}

banner("Each mistake is caught and explained")
for description, action in mistakes.items():
    try:
        action()
        print(f"[no error] {description}")
    except InvalidInputError as exc:
        print(f"[InvalidInputError]     {description}\n    -> {exc}")
    except InsufficientDataError as exc:
        print(f"[InsufficientDataError] {description}\n    -> {exc}")
    except DataFetchError as exc:
        print(f"[DataFetchError]        {description}\n    -> {exc}")

banner("A misspelled ticker is dropped with a warning; valid ones are kept")
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    try:
        data = pk.fetch_prices(["AAPL", "NOTAREALTICKER"], "2024-01-01", "2024-03-01")
        print("Columns returned:", list(data.columns))
    except PortfolioKitError as exc:  # e.g. no internet connection
        print("Download failed gracefully:", exc)
    for w in caught:
        if issubclass(w.category, UserWarning):
            print("Warning:", w.message)

banner("One except clause catches every package error")
try:
    pk.macd(prices["AAA"], fast=30, slow=10)
except PortfolioKitError as exc:
    print(f"Caught {type(exc).__name__}: {exc}")
