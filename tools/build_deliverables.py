"""Build the written deliverables (proposal, final report, slides).

This helper is NOT part of the portfoliokit package. It uses python-docx and
python-pptx only to produce the Word and PowerPoint files that are submitted.
Run from the project root *after* running the example scripts, which create
the charts in examples/output/:

    python tools/build_deliverables.py
"""

import os

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from pptx import Presentation
from pptx.dml.color import RGBColor as PRGB
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches as PI, Pt as PPt

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FIG = os.path.join(ROOT, "examples", "output")
OUT = os.path.join(ROOT, "deliverables")
os.makedirs(OUT, exist_ok=True)

TEAM = ["Kevin Doshi", "Sanjavan Ghodasara", "Smit Vaishnav"]
COURSE = "FE 520 - Introduction to Python for Financial Applications"
TERM = "Fall 2026"

ROLES = [
    (TEAM[0], "Data, robustness & risk lead",
     "data.py, validation.py, exceptions.py, risk.py - yfinance download with retries, CSV I/O, data "
     "cleaning, synthetic data generator, shared validators, exception hierarchy, return/risk metrics, "
     "VaR/CVaR, beta/alpha and the performance summary."),
    (TEAM[1], "Technical analysis, strategy & visualization lead",
     "indicators.py, backtest.py, visualization.py - SMA/EMA/RSI/MACD/Bollinger, crossover signals, "
     "trend summary, backtest engine with costs and no look-ahead bias, three built-in strategies, "
     "and all 9 matplotlib charts."),
    (TEAM[2], "Portfolio, QA & documentation lead",
     "portfolio.py, tests/, examples/, docs - Portfolio class, Monte Carlo efficient frontier, optimizers, "
     "risk contribution, rebalancing simulation, 67 unit tests, 6 example scripts, README and API reference."),
]

MODULES = [
    ("1. data", "Data acquisition & cleaning",
     "fetch_prices (Yahoo! Finance, retries), load_csv / save_csv, clean_prices, generate_sample_prices, "
     "get_prices (with offline fallback)"),
    ("2. indicators", "Technical indicators & trend analysis",
     "sma, ema, rsi (Wilder), macd, bollinger_bands, rate_of_change, crossover_signals, trend_summary"),
    ("3. risk", "Returns & risk metrics",
     "simple/log/cumulative returns, annualized return & volatility, Sharpe, Sortino, Calmar, max drawdown, "
     "historical & parametric VaR, CVaR, beta, Jensen's alpha, performance_summary"),
    ("4. portfolio", "Portfolio analysis & optimization",
     "Portfolio class: expected return/volatility/Sharpe, risk contribution, Monte Carlo efficient frontier, "
     "max-Sharpe & min-variance portfolios, growth with/without rebalancing"),
    ("5. backtest", "Strategy backtesting",
     "run_backtest (transaction costs, 1-day execution lag), SMA-crossover / RSI / Bollinger rules, "
     "BacktestResult.summary, compare_strategies"),
    ("6. visualization", "Charts (matplotlib)",
     "price history, technical dashboard, return distribution with VaR, drawdown, correlation heatmap, "
     "efficient frontier, weights, backtest equity curve, growth comparison"),
]

LIBRARIES = [
    ("pandas", "Core data structure: every price/return set is a date-indexed DataFrame. Used for rolling "
               "windows (SMA, Bollinger), ewm (EMA, MACD), pct_change, resampling periods for rebalancing, "
               "CSV I/O, missing-data handling (ffill/interpolate), quantiles for VaR."),
    ("numpy", "Vectorised maths: covariance-matrix algebra (w'Σw), Cholesky decomposition for correlated "
              "simulations, Dirichlet sampling of random portfolio weights, linear solve for the analytic "
              "minimum-variance portfolio, Wilder RSI recursion, inverse-normal approximation for "
              "parametric VaR (scipy is not allowed)."),
    ("matplotlib", "All 9 charts in visualization.py: line, scatter, histogram, heat-map (imshow), bar, "
                   "fill_between; multi-panel dashboards via subplots with shared x-axis."),
    ("datetime", "Date validation (datetime.date / datetime.datetime accepted everywhere), 'today' as the "
                 "default end date, rejecting start dates in the future."),
    ("yfinance", "Downloading adjusted historical prices for any list of tickers in data.fetch_prices, "
                 "wrapped in try/except with retries and graceful handling of unknown symbols."),
]

ERRORS = [
    ("Wrong data type (e.g. ticker=12345, prices=['a','b'])", "InvalidInputError",
     "type checks + try: float(...) except (TypeError, ValueError)"),
    ("Invalid value (window=-5, confidence=95, weights sum to 0.9)", "InvalidInputError",
     "range checks in validation.py"),
    ("Bad dates (start after end, '2024-13-45', future start)", "InvalidInputError",
     "try: pd.Timestamp(...) except (ValueError, TypeError, OverflowError)"),
    ("No internet / Yahoo! rate limit", "DataFetchError",
     "try/except around yf.download, 2 retries with exponential back-off, optional synthetic fallback"),
    ("Unknown ticker among valid ones", "UserWarning",
     "bad ticker dropped, valid tickers kept"),
    ("Missing / empty / corrupt CSV, missing Date column", "DataFetchError",
     "except FileNotFoundError, EmptyDataError, ParserError, UnicodeDecodeError"),
    ("Too little data (200-day SMA on 50 days)", "InsufficientDataError",
     "ensure_min_length() before every calculation"),
    ("Numerical edge cases (zero volatility, singular covariance)", "NaN / InvalidInputError",
     "tolerance checks, except np.linalg.LinAlgError"),
    ("Cannot save a chart (bad folder)", "PortfolioKitError",
     "except (OSError, ValueError) around savefig"),
]


# =============================================================================== Word helpers
def _doc() -> Document:
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    for section in doc.sections:
        section.left_margin = section.right_margin = Inches(1)
        section.top_margin = section.bottom_margin = Inches(0.9)
    return doc


def _title_block(doc, title, subtitle):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(title)
    r.bold = True
    r.font.size = Pt(22)
    r.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(subtitle)
    r.font.size = Pt(13)
    r.italic = True
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run(f"{COURSE}  |  {TERM}\nTeam: " + ", ".join(TEAM)).font.size = Pt(10)


def _table(doc, header, rows, widths=None):
    table = doc.add_table(rows=1, cols=len(header))
    table.style = "Light Grid Accent 1"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for cell, text in zip(table.rows[0].cells, header):
        cell.text = ""
        run = cell.paragraphs[0].add_run(text)
        run.bold = True
        run.font.size = Pt(10)
    for row in rows:
        cells = table.add_row().cells
        for cell, text in zip(cells, row):
            cell.text = ""
            cell.paragraphs[0].add_run(str(text)).font.size = Pt(9.5)
    if widths:
        for row in table.rows:
            for cell, w in zip(row.cells, widths):
                cell.width = Inches(w)
    doc.add_paragraph()
    return table


def _code(doc, text):
    for line in text.strip("\n").split("\n"):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.left_indent = Inches(0.3)
        r = p.add_run(line if line else " ")
        r.font.name = "Consolas"
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(0x20, 0x20, 0x60)
    doc.add_paragraph()


def _bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        if isinstance(item, tuple):
            p.add_run(item[0]).bold = True
            p.add_run(" " + item[1])
        else:
            p.add_run(item)


def _figure(doc, filename, caption, width=6.0):
    path = os.path.join(FIG, filename)
    if not os.path.exists(path):
        doc.add_paragraph(f"[Figure missing: run examples first - {filename}]")
        return
    doc.add_picture(path, width=Inches(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(caption)
    r.italic = True
    r.font.size = Pt(9)


# =============================================================================== proposal
def build_proposal():
    doc = _doc()
    _title_block(doc, "Project Proposal: portfoliokit",
                 "A Python package for stock portfolio risk & strategy analytics")

    doc.add_heading("1. Package description and purpose", level=1)
    doc.add_paragraph(
        "portfoliokit is a Python package that takes users from raw market data to evidence-based "
        "investment decisions. With a few function calls a user can download prices, measure the risk "
        "of individual stocks and of a whole portfolio, find better portfolio weights, and test whether "
        "a trading rule would really have beaten simply buying and holding. Existing tools are either "
        "spreadsheets (manual, error-prone) or large professional libraries with many dependencies and "
        "a steep learning curve. portfoliokit fills the gap with a small, well-documented, robust "
        "toolkit built only on pandas, numpy, matplotlib, datetime and yfinance."
    )
    doc.add_paragraph("Purpose: to answer four practical questions every investor asks:")
    _bullets(doc, [
        ("How risky is it?", "Volatility, drawdowns, Value-at-Risk, beta."),
        ("Was the risk worth it?", "Sharpe, Sortino and Calmar ratios, alpha."),
        ("How should I combine assets?", "Efficient frontier, optimal weights, risk contribution, rebalancing."),
        ("Does this trading rule work?", "Backtests with realistic costs, compared with buy-and-hold."),
    ])

    doc.add_heading("2. Target audience", level=1)
    _bullets(doc, [
        ("Finance students", "learning portfolio theory and risk management, who want to see the formulas "
                             "work on real data."),
        ("Individual investors", "who want to evaluate their own portfolios without paying for professional software."),
        ("Junior analysts", "who need quick, reproducible risk reports and charts in Python."),
    ])

    doc.add_heading("3. Planned modules and functionality", level=1)
    doc.add_paragraph("The package will contain six modules, double the required minimum of three. "
                      "All modules share one data format: a date-indexed pandas DataFrame with one column per ticker.")
    _table(doc, ["Module", "Purpose", "Main functions / classes"], MODULES, [1.1, 1.6, 3.8])
    doc.add_paragraph("Two supporting modules provide shared infrastructure: exceptions.py (custom error "
                      "classes) and validation.py (reusable input checks).")

    doc.add_heading("4. Handling potential user errors", level=1)
    doc.add_paragraph(
        "Our design principle is to fail early, clearly and politely. Every public function validates its "
        "inputs before doing any work, and try-except blocks convert low-level errors (TypeError, "
        "ValueError, network errors, file errors, linear-algebra errors) into a small hierarchy of custom "
        "exceptions with messages that tell the user what went wrong and how to fix it."
    )
    _code(doc, """
PortfolioKitError                 # base class: one except catches everything
 |- InvalidInputError (ValueError) # wrong type / value
 |- DataFetchError                 # download or file problems
 |- InsufficientDataError          # not enough observations
""")
    _table(doc, ["Potential user error", "Raised as", "How it is handled"], ERRORS, [2.4, 1.3, 2.8])

    doc.add_heading("5. How each allowed package will be used", level=1)
    _table(doc, ["Package", "Planned use"], LIBRARIES, [1.1, 5.4])

    doc.add_heading("6. Work plan and division of labour", level=1)
    _table(doc, ["Member", "Role", "Deliverables"], ROLES, [1.3, 1.6, 3.6])
    _table(doc, ["Week", "Milestone"], [
        ("1", "Proposal; agree on the common data format and the exception hierarchy"),
        ("2", "Modules 1-3 implemented with unit tests"),
        ("3", "Modules 4-6 implemented with unit tests; example scripts"),
        ("4", "Documentation, final report, presentation, final testing on real data"),
    ], [0.8, 5.7])
    path = os.path.join(OUT, "Project_Proposal.docx")
    doc.save(path)
    return path


# =============================================================================== report
def build_report():
    doc = _doc()
    _title_block(doc, "Final Report: portfoliokit",
                 "Design decisions, implementation and challenges")

    doc.add_heading("1. Introduction", level=1)
    doc.add_paragraph(
        "portfoliokit (version 1.0.0) is a Python package for stock portfolio risk and strategy analytics. "
        "It uses only the five allowed libraries (pandas, numpy, matplotlib, datetime, yfinance) and is "
        "organised into six functional modules: data, indicators, risk, portfolio, backtest and "
        "visualization. The package has 49 documented public functions and classes, 67 unit tests (all "
        "passing), six runnable example scripts, a README and an API reference. This report explains "
        "the main design decisions, the error-handling strategy, how we tested the package, the results "
        "on real market data and the challenges we met."
    )

    doc.add_heading("2. Architecture", level=1)
    _code(doc, """
Yahoo! Finance / CSV --> data --> indicators --> backtest
                           |                        |
                           +--> risk --> portfolio -+--> visualization
          (all modules use validation.py and exceptions.py)
""")
    _table(doc, ["Module", "Purpose", "Main functions / classes"], MODULES, [1.1, 1.6, 3.8])

    doc.add_heading("3. Key design decisions", level=1)
    decisions = [
        ("One shared data format.",
         "Every module takes and returns date-indexed pandas objects with one column per ticker, so the "
         "output of any step can be passed straight into the next one (prices -> returns -> metrics -> "
         "charts). There are no custom data containers to learn."),
        ("Series in gives a scalar out; DataFrame in gives a Series out.",
         "Every risk metric works on a single asset or on many assets at once. For example, "
         "sharpe_ratio(df) returns one Sharpe ratio per column. This matches how pandas itself behaves "
         "and avoids writing loops."),
        ("Functions for calculations, classes for state.",
         "Indicators and risk metrics are pure functions (easy to test and combine). The Portfolio is a "
         "class because it holds state (prices, weights, risk-free rate) that many methods share. "
         "BacktestResult is a dataclass that bundles the equity curve, positions and summary."),
        ("Validate first, compute second.",
         "Every public function starts with validation helpers from validation.py, so all user "
         "mistakes are caught in one consistent place."),
        ("No look-ahead bias in backtests.",
         "A signal computed from day t's close is applied to day t+1's return (positions.shift(1)). "
         "Without this the backtest 'knows the future', a very common mistake in student and amateur "
         "backtests. A dedicated unit test checks it."),
        ("Realistic costs.",
         "Every change in position pays a proportional transaction cost (10 bps by default). Example 5 "
         "shows that raising the cost from 0% to 1% cuts the RSI strategy's final value from $20,994 to "
         "$16,824."),
        ("No scipy, so we implemented the maths ourselves.",
         "Parametric VaR needs the inverse normal CDF. We implemented Acklam's rational approximation "
         "(accurate to about 1e-9) in numpy. Long-only optimization without scipy.optimize uses Monte "
         "Carlo sampling of Dirichlet-distributed weights. When shorting is allowed, the exact "
         "closed-form minimum-variance solution w = inv(S)1 / (1'inv(S)1) is used."),
        ("Charts that can be combined.",
         "Each plotting function accepts an optional matplotlib Axes and save_path and returns the Figure. "
         "Users can drop our charts into their own layouts or save them in one call."),
        ("Offline-first testing.",
         "yfinance is mocked in the tests and generate_sample_prices creates reproducible, correlated "
         "geometric-Brownian-motion prices, so all 67 tests run in under a second without internet."),
    ]
    _bullets(doc, decisions)

    doc.add_heading("4. Error handling", level=1)
    doc.add_paragraph(
        "All errors raised by the package inherit from PortfolioKitError, so users can catch any of them "
        "with a single except clause. InvalidInputError also subclasses ValueError, which keeps the package "
        "compatible with standard Python conventions. Errors are re-raised with 'raise ... from exc' so the "
        "original cause is kept for debugging. The table lists the user errors we identified and how each "
        "one is handled."
    )
    _table(doc, ["Potential user error", "Raised as", "How it is handled"], ERRORS, [2.4, 1.3, 2.8])
    doc.add_paragraph("Example: example script 06 runs 13 common mistakes. Each one produces a clear message:")
    _code(doc, """
[InvalidInputError]     Confidence given as 95
    -> confidence must be < 1.0, got 95.0.
[InvalidInputError]     Weights do not sum to 1
    -> weights must sum to 1, but they sum to 0.900000.
[InsufficientDataError] Window longer than the data
    -> SMA(500) needs at least 500 observations, but only 120 are available.
[DataFetchError]        Missing CSV file
    -> CSV file not found: does_not_exist.csv
Warning: No data found for ['NOTAREALTICKER']; they were dropped.
""")

    doc.add_heading("5. Use of the allowed packages", level=1)
    _table(doc, ["Package", "How it is used"], LIBRARIES, [1.1, 5.4])
    doc.add_paragraph("Only standard-library helpers (warnings, time, re, os, typing, dataclasses) are used "
                      "in addition. The tests use the standard-library unittest and unittest.mock modules.")

    doc.add_heading("6. Testing", level=1)
    _table(doc, ["Test file", "Covers", "Highlights"], [
        ("test_validation_and_data.py", "validation, data", "mocked yfinance (success, bad ticker, network "
         "failure, rate-limit retry, offline fallback), CSV round trip and corrupt files, cleaning rules"),
        ("test_indicators.py", "indicators", "RSI matches the published StockCharts Wilder example; SMA/EMA "
         "known values; crossover signals; MACD identity; band ordering"),
        ("test_risk.py", "risk", "Sharpe/Sortino formulas; drawdown on a hand-computed path; VaR on a "
         "uniform grid; inverse-normal accuracy; beta = 2 for a 2x series; DataFrame/Series consistency"),
        ("test_portfolio_backtest_viz.py", "portfolio, backtest, visualization",
         "portfolio statistics equal matrix algebra; risk contributions sum to 1; buy-and-hold equals price "
         "drift; no-look-ahead test; transaction costs lower returns; every chart renders headlessly and saves"),
    ], [1.8, 1.3, 3.4])
    doc.add_paragraph("Result: 67 tests, all passing (python -m unittest discover -s tests -t .). In addition, "
                      "all six example scripts were run end-to-end on live Yahoo! Finance data.")

    doc.add_heading("7. Results on real market data", level=1)
    doc.add_paragraph("All results use adjusted daily closes from Yahoo! Finance up to 28 Nov 2025.")
    doc.add_heading("7.1 Technical analysis (AAPL)", level=2)
    _figure(doc, "02_dashboard.png", "Figure 1 - Technical dashboard: price with SMA 50/200, Bollinger Bands "
                                     "and golden/death crosses, plus RSI and MACD panels.")
    doc.add_heading("7.2 Risk analysis", level=2)
    doc.add_paragraph(
        "For TSLA the 99% historical VaR (9.28%) is higher than the normal-distribution VaR (8.83%), and "
        "the same holds for KO and SPY. Real returns have fat tails, so a model that assumes normal returns "
        "underestimates crash risk. CVaR (11.75%) shows how large the average loss is on those worst days. "
        "TSLA's beta is 2.03 and KO's is 0.32, so TSLA amplifies market moves while KO is defensive."
    )
    _figure(doc, "03_tsla_var.png", "Figure 2 - Distribution of TSLA daily returns with 95% VaR and CVaR.", 5.5)
    doc.add_heading("7.3 Portfolio optimization", level=2)
    doc.add_paragraph(
        "A tech-heavy portfolio (30% AAPL, 30% MSFT, 10% each of JNJ, XOM, GLD and TLT, 2020-2025) had an "
        "expected return of 20.1% at 19.3% volatility (Sharpe 0.83). The risk-contribution analysis shows "
        "that AAPL and MSFT are 60% of the weight but 86% of the risk. The max-Sharpe portfolio found by "
        "20,000 Monte Carlo simulations delivers the same 20.2% return at only 14.5% volatility "
        "(Sharpe 1.12), mainly by holding more gold. Quarterly rebalancing turned $10,000 into $29,528, "
        "compared with $28,531 for buy-and-hold."
    )
    _figure(doc, "04_frontier.png", "Figure 3 - Monte Carlo efficient frontier with the current, max-Sharpe "
                                    "and min-volatility portfolios.")
    doc.add_heading("7.4 Backtesting (SPY, 2015-2025, 10 bps costs)", level=2)
    _table(doc, ["Metric", "SMA 50/200", "RSI 30/70", "Bollinger", "Buy & Hold"], [
        ("Total return", "136.6%", "105.4%", "66.4%", "299.4%"),
        ("Annual return", "8.2%", "6.8%", "4.8%", "13.6%"),
        ("Annual volatility", "14.5%", "14.5%", "12.9%", "17.9%"),
        ("Sharpe ratio", "0.62", "0.53", "0.43", "0.80"),
        ("Max drawdown", "-33.7%", "-28.4%", "-29.7%", "-33.7%"),
        ("Trades", "11", "22", "100", "1"),
        ("Time in market", "74%", "33%", "17%", "100%"),
    ], [1.6, 1.2, 1.2, 1.2, 1.2])
    doc.add_paragraph(
        "None of the three rules beat buy-and-hold over this strongly rising decade. Surprisingly, the SMA "
        "50/200 rule had the same maximum drawdown as buy-and-hold even though it was out of the market "
        "26% of the time. It is a slow signal and did not exit before the fast COVID-19 crash in "
        "March 2020. This is exactly the kind of evidence-based conclusion the package is designed to "
        "produce."
    )
    _figure(doc, "05_backtest.png", "Figure 4 - SMA 50/200 strategy vs buy-and-hold; shaded = invested.")

    doc.add_heading("8. Challenges faced and solutions", level=1)
    challenges = [
        ("Unreliable data source.",
         "During testing, Yahoo! Finance sometimes returned an empty result for valid tickers (for "
         "example, AAPL was reported as 'possibly delisted'), which is rate limiting. We added automatic "
         "retries with exponential back-off to fetch_prices, and get_prices(fallback_to_sample=True) for "
         "demos. A mocked test checks that the retry recovers."),
        ("Changing yfinance output format.",
         "Recent yfinance versions return MultiIndex columns (field, ticker) even for a single ticker, "
         "while older versions returned flat columns. fetch_prices handles both. Failed tickers appear "
         "as all-NaN columns, which we detect and drop with a warning."),
        ("Messy real-world data.",
         "We needed a clear policy for gaps, holidays, zero or negative prints and tickers that are mostly "
         "empty. clean_prices applies documented steps: de-duplicate, treat non-positive prices as "
         "missing, drop columns with too many missing values (with a warning), then fill or interpolate."),
        ("Getting RSI exactly right.",
         "Our first RSI used pandas ewm, which starts the average from a single observation. The early "
         "values were therefore wrong (the chart started near 8 before jumping to 40). We re-implemented "
         "Wilder's method (seed with the simple average of the first 14 changes, then apply the "
         "recursion) and added a test against the published StockCharts example."),
        ("Floating-point edge cases.",
         "A constant return series has a standard deviation of about 1e-18 rather than exactly 0, which "
         "gave meaningless Sharpe ratios in the billions. We now treat volatility below 1e-12 as zero and "
         "return NaN."),
        ("No scipy.",
         "We wrote our own inverse-normal function for parametric VaR and used Monte Carlo and "
         "closed-form solutions for optimization (see Section 3)."),
        ("Look-ahead bias.",
         "The easiest way to write a backtest is to apply each day's signal to that same day's return. "
         "This quietly uses future information and makes strategies look far better than they are. We "
         "designed the engine to shift positions by one day and wrote a regression test that fails if "
         "same-day trading is ever reintroduced."),
        ("Testing charts and network code.",
         "Charts are tested with matplotlib's headless 'Agg' backend. Network code is tested with "
         "unittest.mock, so the tests are fast, deterministic and work offline."),
    ]
    _bullets(doc, challenges)

    doc.add_heading("9. Limitations and future work", level=1)
    _bullets(doc, [
        "Monte Carlo optimization is approximate for long-only portfolios. An exact quadratic-programming "
        "solver could be added if more libraries were allowed.",
        "Backtests trade a single asset at the close. Future versions could support multi-asset "
        "strategies, intraday data, slippage models and position sizing.",
        "Risk metrics are historical. Forward-looking models (e.g. GARCH volatility) and factor models "
        "are natural extensions.",
        "Past performance, especially in a backtest, does not predict future results. The package is "
        "for education, not investment advice.",
    ])

    doc.add_heading("10. Team contributions", level=1)
    _table(doc, ["Member", "Role", "Contribution"], ROLES, [1.3, 1.6, 3.6])

    doc.add_heading("Appendix - How to install and run", level=1)
    _code(doc, """
pip install -e .                               # install package + dependencies
python -m unittest discover -s tests -t .      # run 67 tests
cd examples && python 01_quickstart.py         # run an example
""")
    path = os.path.join(OUT, "Final_Report.docx")
    doc.save(path)
    return path


# =============================================================================== slides
NAVY = PRGB(0x1F, 0x3A, 0x5F)
ACCENT = PRGB(0x2E, 0x86, 0xC1)
LIGHT = PRGB(0xF4, 0xF7, 0xFA)
GREY = PRGB(0x55, 0x5F, 0x6B)
WHITE = PRGB(0xFF, 0xFF, 0xFF)


def _rect(slide, x, y, w, h, color):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    return shape


def _text(slide, x, y, w, h, text, size=18, bold=False, color=GREY, align=PP_ALIGN.LEFT, font="Calibri"):
    box = slide.shapes.add_textbox(x, y, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    lines = text if isinstance(text, list) else [text]
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        run = p.add_run()
        run.text = line
        run.font.size = PPt(size)
        run.font.bold = bold
        run.font.color.rgb = color
        run.font.name = font
    return box


def _bullet_box(slide, x, y, w, h, items, size=17):
    box = slide.shapes.add_textbox(x, y, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = PPt(9)
        head, _, rest = item.partition("|")
        r = p.add_run()
        r.text = "▸ " + head
        r.font.size = PPt(size)
        r.font.color.rgb = NAVY
        r.font.bold = bool(rest)
        if rest:
            r2 = p.add_run()
            r2.text = " " + rest
            r2.font.size = PPt(size)
            r2.font.color.rgb = GREY
    return box


def _code_box(slide, x, y, w, h, code, size=12):
    _rect(slide, x, y, w, h, PRGB(0x1E, 0x1E, 0x2E))
    _text(slide, x + PI(0.15), y + PI(0.1), w - PI(0.3), h - PI(0.2), code.strip("\n").split("\n"),
          size=size, color=PRGB(0xD8, 0xE6, 0xF3), font="Consolas")


def _slide(prs, title, number, notes):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _rect(slide, 0, 0, prs.slide_width, PI(1.0), NAVY)
    _rect(slide, 0, PI(1.0), prs.slide_width, PI(0.06), ACCENT)
    _text(slide, PI(0.5), PI(0.18), PI(11.5), PI(0.7), title, size=28, bold=True, color=WHITE)
    _text(slide, PI(12.2), PI(7.0), PI(1.0), PI(0.4), str(number), size=11, color=GREY, align=PP_ALIGN.RIGHT)
    _text(slide, PI(0.5), PI(7.0), PI(6), PI(0.4), "portfoliokit  |  " + COURSE.split(" - ")[0], size=11)
    slide.notes_slide.notes_text_frame.text = notes
    return slide


def _image(slide, filename, x, y, w=None, h=None):
    path = os.path.join(FIG, filename)
    if os.path.exists(path):
        return slide.shapes.add_picture(path, x, y, width=w, height=h)
    _text(slide, x, y, PI(4), PI(1), f"[missing {filename}]")
    return None


def _image_fit(slide, filename, x, y, max_w, max_h):
    """Insert an image scaled to fit inside a max_w x max_h box, centred in it."""
    pic = _image(slide, filename, x, y)
    if pic is None:
        return None
    scale = min(max_w / pic.width, max_h / pic.height)
    pic.width, pic.height = int(pic.width * scale), int(pic.height * scale)
    pic.left = int(x + (max_w - pic.width) / 2)
    pic.top = int(y + (max_h - pic.height) / 2)
    return pic


def build_slides():
    prs = Presentation()
    prs.slide_width, prs.slide_height = PI(13.333), PI(7.5)
    n = 0

    # 1 - title
    n += 1
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _rect(s, 0, 0, prs.slide_width, prs.slide_height, NAVY)
    _rect(s, PI(0.8), PI(3.55), PI(4), PI(0.07), ACCENT)
    _text(s, PI(0.8), PI(1.9), PI(11), PI(1.2), "portfoliokit", size=60, bold=True, color=WHITE)
    _text(s, PI(0.8), PI(2.9), PI(11.5), PI(0.7), "Stock portfolio risk & strategy analytics in Python",
          size=26, color=PRGB(0xCF, 0xE3, 0xF2))
    _text(s, PI(0.8), PI(3.9), PI(11.5), PI(1.6),
          [COURSE + "  |  Final Project  |  " + TERM, "Team: " + ", ".join(TEAM)], size=16, color=WHITE)
    s.notes_slide.notes_text_frame.text = (
        "(~0:30) Good morning. We are presenting portfoliokit, a Python package for stock portfolio risk "
        "and strategy analytics. In the next 15 minutes we will cover the problem, the six modules, our "
        "error-handling design, testing, results on real data and the challenges we faced.")

    # 2 - motivation
    n += 1
    s = _slide(prs, "The problem: four questions every investor asks", n,
               "(~1:00) Investors keep asking the same four questions. Spreadsheets make these painful and "
               "error-prone. Professional libraries are heavy and hard for beginners. Our package answers "
               "all four in a few lines of code, using only the five allowed libraries. Target users: "
               "finance students, individual investors and junior analysts.")
    qs = [("How risky is it?", "Volatility, drawdown, VaR / CVaR, beta"),
          ("Was the risk worth it?", "Sharpe, Sortino, Calmar, alpha"),
          ("How should I combine assets?", "Efficient frontier, optimal weights, rebalancing"),
          ("Does this trading rule work?", "Backtests with costs vs buy-and-hold")]
    for i, (q, a) in enumerate(qs):
        x = PI(0.6 + (i % 2) * 6.2)
        y = PI(1.5 + (i // 2) * 2.4)
        _rect(s, x, y, PI(5.9), PI(2.1), LIGHT)
        _rect(s, x, y, PI(0.12), PI(2.1), ACCENT)
        _text(s, x + PI(0.35), y + PI(0.3), PI(5.4), PI(0.6), q, size=22, bold=True, color=NAVY)
        _text(s, x + PI(0.35), y + PI(1.05), PI(5.4), PI(0.8), a, size=17)
    _text(s, PI(0.6), PI(6.4), PI(12), PI(0.5),
          "Audience: finance students  •  individual investors  •  junior analysts", size=16,
          bold=True, color=ACCENT)

    # 3 - architecture
    n += 1
    s = _slide(prs, "Package at a glance: 6 modules, one data format", n,
               "(~1:00) The package has six modules, double the required three. They all share one data "
               "format, a date-indexed pandas DataFrame with one column per ticker, so the output of one "
               "step feeds straight into the next. Two support files, validation and exceptions, give us "
               "consistent error handling across every module.")
    boxes = [("data", "download • clean • CSV • simulate", 0.5, 1.6),
             ("indicators", "SMA • EMA • RSI • MACD • Bollinger", 4.65, 1.6),
             ("backtest", "rules • costs • vs buy & hold", 8.8, 1.6),
             ("risk", "Sharpe • drawdown • VaR • beta", 4.65, 3.5),
             ("portfolio", "frontier • optimize • rebalance", 8.8, 3.5),
             ("visualization", "9 matplotlib charts", 8.8, 5.4)]
    for name, desc, x, y in boxes:
        _rect(s, PI(x), PI(y), PI(3.9), PI(1.4), NAVY)
        _text(s, PI(x), PI(y + 0.15), PI(3.9), PI(0.6), name, 22, True, WHITE, PP_ALIGN.CENTER, "Consolas")
        _text(s, PI(x), PI(y + 0.75), PI(3.9), PI(0.5), desc, 13, False, PRGB(0xCF, 0xE3, 0xF2), PP_ALIGN.CENTER)
    for x1, y1, x2, y2 in [(4.4, 2.3, 4.65, 2.3), (8.55, 2.3, 8.8, 2.3), (2.45, 3.0, 4.65, 4.2),
                           (8.55, 4.2, 8.8, 4.2), (10.75, 4.9, 10.75, 5.4)]:
        line = s.shapes.add_connector(1, PI(x1), PI(y1), PI(x2), PI(y2))
        line.line.color.rgb = ACCENT
        line.line.width = PPt(3)
    _rect(s, PI(0.5), PI(5.4), PI(7.9), PI(1.4), LIGHT)
    _text(s, PI(0.7), PI(5.5), PI(7.6), PI(1.3),
          ["Shared: validation.py (input checks) + exceptions.py (error classes)",
           "Common format: DataFrame, index = dates, columns = tickers",
           "49 public functions/classes • 67 unit tests • 6 examples"], 15, False, NAVY)

    # 4 - allowed packages
    n += 1
    s = _slide(prs, "How we use each allowed package", n,
               "(~0:45) Every allowed package has a clear job. Since scipy is not allowed, we implemented the "
               "inverse-normal function ourselves with numpy for parametric VaR, and we used numpy linear "
               "algebra for portfolio maths.")
    for i, (lib, use) in enumerate(LIBRARIES):
        y = PI(1.35 + i * 1.12)
        _rect(s, PI(0.5), y, PI(2.2), PI(0.95), ACCENT)
        _text(s, PI(0.5), y + PI(0.22), PI(2.2), PI(0.6), lib, 20, True, WHITE, PP_ALIGN.CENTER, "Consolas")
        _text(s, PI(2.9), y + PI(0.02), PI(10), PI(1.0), use, 13)

    # 5 - data module
    n += 1
    s = _slide(prs, "Module 1 — data: reliable prices from messy sources", n,
               "(~1:00) Module 1 is the entry point. fetch_prices wraps yfinance with validation, retries "
               "and graceful handling of bad tickers. clean_prices handles real-world problems like gaps "
               "and bad prints. generate_sample_prices creates correlated synthetic prices, so demos and "
               "tests work offline.")
    _bullet_box(s, PI(0.5), PI(1.4), PI(6.2), PI(5.4), [
        "fetch_prices|Yahoo! Finance, any tickers, intervals and fields",
        "Retries|exponential back-off when Yahoo rate-limits",
        "Bad tickers|dropped with a warning, the rest is kept",
        "clean_prices|de-duplicate, remove bad prices, drop sparse tickers, ffill / interpolate",
        "load_csv / save_csv|work offline and share data",
        "generate_sample_prices|correlated GBM via Cholesky, reproducible seed",
    ], 16)
    _code_box(s, PI(7.0), PI(1.4), PI(5.85), PI(5.3), """
import portfoliokit as pk

prices = pk.get_prices(
    ["AAPL", "MSFT", "JPM", "XOM", "SPY"],
    start="2021-01-01",
    fallback_to_sample=True)   # offline-safe

prices.tail(2)
#               AAPL    MSFT    JPM ...
# 2025-11-26  276.59  481.51  301.83
# 2025-11-28  277.88  487.97  307.16

pk.save_csv(prices, "prices.csv")
""", 13)

    # 6 - indicators
    n += 1
    s = _slide(prs, "Module 2 — indicators: trend & momentum", n,
               "(~1:00) Module 2 has the classic technical indicators. This is our technical dashboard for "
               "AAPL: moving averages, Bollinger Bands, golden and death crosses, RSI and MACD in one call. "
               "RSI uses Wilder's exact method, and we verified it against a published reference example. "
               "trend_summary gives a plain-language reading for beginners.")
    _image(s, "02_dashboard.png", PI(0.4), PI(1.25), h=PI(5.65))
    _bullet_box(s, PI(8.2), PI(1.4), PI(4.8), PI(3.2), [
        "sma, ema|moving averages",
        "rsi|Wilder, verified vs reference",
        "macd|line, signal & histogram",
        "bollinger_bands|volatility bands",
        "crossover_signals|golden / death cross",
        "trend_summary|plain-English snapshot",
    ], 15)
    _code_box(s, PI(8.2), PI(4.75), PI(4.8), PI(2.1), """
pk.trend_summary(prices["AAPL"])
{'trend': 'uptrend',
 'sma_50': 261.55, 'sma_200': 225.97,
 'rsi': 68.4, 'rsi_state': 'neutral'}
""", 12)

    # 7 - risk
    n += 1
    s = _slide(prs, "Module 3 — risk: one table, every metric", n,
               "(~1:15) Module 3 turns returns into risk metrics. One call to performance_summary gives "
               "annual return, volatility, Sharpe, Sortino, max drawdown, VaR, CVaR, beta and alpha for "
               "every asset. The chart shows fat tails: TSLA's historical 99% VaR is higher than the normal "
               "model predicts, so assuming normal returns underestimates crash risk.")
    _code_box(s, PI(0.4), PI(1.3), PI(6.6), PI(4.6), """
r = pk.simple_returns(prices)
pk.performance_summary(r, benchmark_returns=r["SPY"])

                    AAPL    JPM     XOM     SPY
Annual Return      0.177  0.237   0.286   0.150
Annual Volatility  0.281  0.243   0.272   0.172
Sharpe Ratio       0.576  0.834   0.915   0.665
Max Drawdown      -0.334 -0.388  -0.205  -0.245
VaR 95% (daily)    0.029  0.023   0.027   0.017
CVaR 95% (daily)   0.039  0.035   0.037   0.025
Beta               1.239  0.883   0.543   1.000
Alpha (annual)     0.020  0.101   0.186   0.000

# TSLA 99% VaR: historical 9.28% vs normal 8.83%
#  -> fat tails: normal model underestimates risk
""", 12)
    _image(s, "03_tsla_var.png", PI(7.2), PI(1.5), w=PI(5.8))
    _text(s, PI(7.2), PI(5.6), PI(5.8), PI(1.2),
          "Series in → number out;  DataFrame in → one value per asset", 15, True, ACCENT)

    # 8 - portfolio
    n += 1
    s = _slide(prs, "Module 4 — portfolio: find better weights", n,
               "(~1:15) The Portfolio class combines assets. We simulate 20,000 random long-only portfolios "
               "to draw the efficient frontier. The white dot is our tech-heavy starting portfolio. The red "
               "star, the max-Sharpe portfolio, earns the same 20% return with 14.5% volatility instead of "
               "19.3%, raising the Sharpe ratio from 0.83 to 1.12.")
    _image(s, "04_frontier.png", PI(0.4), PI(1.25), h=PI(5.6))
    _bullet_box(s, PI(9.5), PI(1.4), PI(3.6), PI(5.5), [
        "Current|30/30 AAPL/MSFT + 4 x 10%",
        "|return 20.1%, vol 19.3%, Sharpe 0.83",
        "Max-Sharpe ★|return 20.2%, vol 14.5%, Sharpe 1.12",
        "Same return,|25% less risk",
        "Exact|min-variance formula when shorting is allowed",
    ], 15)

    # 9 - risk contribution & rebalancing
    n += 1
    s = _slide(prs, "Portfolio insights: where the risk really comes from", n,
               "(~0:45) Weights are not the same as risk. AAPL and MSFT are 60% of the money but 86% of the "
               "risk. The growth simulation compares buy-and-hold with periodic rebalancing; over this "
               "period quarterly rebalancing ended about $1,000 higher.")
    _image(s, "04_risk_contrib.png", PI(0.4), PI(1.3), w=PI(5.6))
    _image(s, "04_growth.png", PI(6.2), PI(1.3), w=PI(6.9))
    _text(s, PI(0.5), PI(5.9), PI(12.4), PI(1.0),
          ["AAPL + MSFT = 60% of the money but 86% of the risk",
           "$10,000 → $28,531 buy-and-hold  |  $29,528 rebalanced quarterly"], 17, True, NAVY)

    # 10 - backtest
    n += 1
    s = _slide(prs, "Module 5 — backtest: does the rule beat buy-and-hold?", n,
               "(~1:15) Module 5 backtests trading rules with transaction costs and without look-ahead bias: "
               "a signal from today's close is only traded tomorrow. On SPY over 2015 to 2025, none of the "
               "three rules beat buy-and-hold. Interestingly, the 50/200 rule had the same max drawdown as "
               "buy-and-hold, because it was too slow to exit before the COVID-19 crash.")
    _image(s, "05_backtest.png", PI(0.4), PI(1.25), w=PI(7.4))
    rows = [("", "SMA", "RSI", "BB", "B&H"), ("Total", "137%", "105%", "66%", "299%"),
            ("Sharpe", "0.62", "0.53", "0.43", "0.80"), ("Max DD", "-34%", "-28%", "-30%", "-34%"),
            ("Trades", "11", "22", "100", "1")]
    tbl = s.shapes.add_table(len(rows), 5, PI(8.0), PI(1.35), PI(5.0), PI(2.4)).table
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            para = tbl.cell(i, j).text_frame.paragraphs[0]
            run = para.add_run()
            run.text = val
            run.font.size = PPt(14)
            run.font.bold = i == 0 or j == 0
            para.alignment = PP_ALIGN.CENTER
    _bullet_box(s, PI(8.0), PI(4.0), PI(5.0), PI(3.0), [
        "No look-ahead|trade on the next day",
        "Costs matter|0% → 1% cost: $20,994 → $16,824",
        "Bring your own rule|any positions Series in [-1, 1]",
    ], 14)
    _text(s, PI(0.5), PI(5.55), PI(7.4), PI(1.2), "SPY 2015-2025, 10 bps per trade. Shaded = invested.", 13)

    # 11 - visualization
    n += 1
    s = _slide(prs, "Module 6 — visualization: 9 ready-made charts", n,
               "(~0:45) Every chart is one function call. All of them accept an existing matplotlib Axes "
               "for custom layouts and a save_path, and all return the Figure. Here are four more from our "
               "examples: normalized prices, drawdowns, the correlation heatmap and the optimal weights.")
    for i, f in enumerate(["01_prices.png", "03_drawdown.png", "03_correlation.png", "04_weights.png"]):
        x = PI(0.4 + (i % 2) * 6.35)
        y = PI(1.25 + (i // 2) * 2.85)
        _image_fit(s, f, x, y, PI(6.2), PI(2.75))

    # 12 - error handling
    n += 1
    s = _slide(prs, "Robustness: errors that explain themselves", n,
               "(~1:30) Robustness was a core requirement. Every function validates first, and try/except "
               "blocks turn low-level errors into three clear exception types that share one base class. "
               "Bad tickers are dropped with a warning, Yahoo rate limits trigger retries, and numerical "
               "edge cases like zero volatility return NaN instead of crashing. Example script 6 shows 13 "
               "common mistakes, each with a helpful message.")
    _code_box(s, PI(0.4), PI(1.3), PI(4.9), PI(2.3), """
PortfolioKitError
 |- InvalidInputError (ValueError)
 |- DataFetchError
 |- InsufficientDataError
""", 15)
    _bullet_box(s, PI(0.4), PI(3.85), PI(4.9), PI(3.1), [
        "Validate first|types, ranges, dates, lengths",
        "Translate|TypeError, ParserError, LinAlgError...",
        "Degrade|drop bad tickers, retry, offline fallback",
        "Keep cause|raise ... from exc",
    ], 15)
    _code_box(s, PI(5.6), PI(1.3), PI(7.4), PI(5.5), """
>>> pk.value_at_risk(returns, confidence=95)
InvalidInputError: confidence must be < 1.0, got 95.0.

>>> pk.Portfolio(prices, weights=[0.5, 0.3, 0.1])
InvalidInputError: weights must sum to 1, but they sum to 0.900000.

>>> pk.sma(prices["AAA"], 500)
InsufficientDataError: SMA(500) needs at least 500
observations, but only 120 are available.

>>> pk.load_csv("does_not_exist.csv")
DataFetchError: CSV file not found: does_not_exist.csv

>>> pk.fetch_prices(["AAPL", "NOTAREALTICKER"], "2024-01-01")
UserWarning: No data found for ['NOTAREALTICKER']; dropped.
""", 12)

    # 13 - testing & quality
    n += 1
    s = _slide(prs, "Quality: 67 tests, documented, packaged", n,
               "(~1:00) We tested every module with 67 unit tests. They include known-value checks, every "
               "error path and mocked yfinance downloads, so the suite runs offline in under a second. The "
               "package installs with pip, follows PEP 8 naming, and every public function has a NumPy-style "
               "docstring; the API reference is generated from those docstrings.")
    stats = [("67", "unit tests,\nall passing"), ("49", "documented public\nfunctions & classes"),
             ("6", "runnable example\nscripts"), ("< 1 s", "offline test run\n(mocked yfinance)")]
    for i, (big, small) in enumerate(stats):
        x = PI(0.5 + i * 3.15)
        _rect(s, x, PI(1.4), PI(2.9), PI(2.1), LIGHT)
        _text(s, x, PI(1.5), PI(2.9), PI(0.9), big, 40, True, ACCENT, PP_ALIGN.CENTER)
        _text(s, x, PI(2.45), PI(2.9), PI(1.0), small.split("\n"), 14, False, GREY, PP_ALIGN.CENTER)
    _bullet_box(s, PI(0.5), PI(3.85), PI(12.3), PI(3.0), [
        "Known values|RSI vs StockCharts example • beta = 2 for a 2x series • hand-computed drawdown",
        "Error paths|every invalid input, network failure, rate-limit retry, corrupt CSV",
        "Finance logic|no look-ahead bias • costs reduce returns • buy-and-hold = price drift",
        "Packaging|pyproject.toml • pip install -e . • README + API reference • MIT license",
    ], 16)

    # 14 - challenges
    n += 1
    s = _slide(prs, "Challenges we faced — and how we solved them", n,
               "(~1:30) These are our main challenges. Yahoo sometimes returned nothing for valid tickers, "
               "so we added retries. Our first RSI looked wrong at the start of the series; we traced it to "
               "pandas ewm seeding and re-implemented Wilder's method. To avoid look-ahead bias, the backtest "
               "trades on the next day, and a test enforces this. Floating-point noise gave huge "
               "Sharpe ratios on flat data, which we fixed with a tolerance. And without scipy we wrote our "
               "own inverse-normal function.")
    challenges = [("Yahoo rate limits", "Retries + back-off; offline fallback"),
                  ("yfinance format changes", "Handle MultiIndex & flat columns"),
                  ("RSI wrong at start", "Wilder seeding; reference test"),
                  ("Look-ahead bias", "Trade next day; dedicated test"),
                  ("Std = 1e-18, not 0", "Tolerance → NaN Sharpe"),
                  ("No scipy allowed", "Own inverse-normal; Monte Carlo + closed form")]
    for i, (c, sol) in enumerate(challenges):
        x = PI(0.5 + (i % 2) * 6.25)
        y = PI(1.35 + (i // 2) * 1.85)
        _rect(s, x, y, PI(6.0), PI(1.65), LIGHT)
        _rect(s, x, y, PI(0.12), PI(1.65), PRGB(0xD6, 0x27, 0x28))
        _text(s, x + PI(0.3), y + PI(0.15), PI(5.6), PI(0.6), c, 19, True, NAVY)
        _text(s, x + PI(0.3), y + PI(0.8), PI(5.6), PI(0.7), "→ " + sol, 16)

    # 15 - demo / install
    n += 1
    s = _slide(prs, "Try it: install and run in one minute", n,
               "(~1:00) Installing is one pip command, and the quick start is about ten lines. If time "
               "allows, we run example 1 live. Otherwise the outputs shown earlier came from these scripts.")
    _code_box(s, PI(0.4), PI(1.3), PI(5.3), PI(2.0), """
pip install -e .
python -m unittest discover -s tests -t .
cd examples
python 01_quickstart.py
""", 15)
    _bullet_box(s, PI(0.4), PI(3.6), PI(5.3), PI(3.3), [
        "01|quick start & metric table",
        "02|technical analysis dashboard",
        "03|VaR, CVaR & beta",
        "04|portfolio optimization",
        "05|strategy backtests",
        "06|error-handling showcase",
    ], 15)
    _code_box(s, PI(6.0), PI(1.3), PI(7.0), PI(5.5), """
import portfoliokit as pk
from portfoliokit import visualization as viz

prices = pk.get_prices(["AAPL", "MSFT", "SPY"],
                       start="2021-01-01")
r = pk.simple_returns(prices)
print(pk.performance_summary(r, r["SPY"]))

pf = pk.Portfolio(prices, risk_free_rate=0.04)
best = pf.max_sharpe_portfolio()

res = pk.run_backtest(prices["SPY"],
          pk.sma_crossover_positions(prices["SPY"]))
print(res.summary())

viz.plot_efficient_frontier(
    pf.simulate_random_portfolios(10_000), best)
""", 13)

    # 16 - conclusion
    n += 1
    s = _slide(prs, "Summary & next steps", n,
               "(~0:45) To summarize: six modules that go from data to decisions, robust error handling, 67 "
               "tests and full documentation. Next we would add an exact optimizer, multi-asset backtests and "
               "forward-looking risk models. Each team member owned clear parts of the package, as shown. "
               "Thank you, and we are happy to take questions.")
    _bullet_box(s, PI(0.5), PI(1.4), PI(6.3), PI(5.0), [
        "6 modules|data → indicators → risk → portfolio → backtest → charts",
        "Robust|custom exceptions, validation, retries",
        "Verified|67 tests + real-data examples",
        "Documented|README, API reference, examples",
        "Next|exact QP optimizer, multi-asset backtests, GARCH risk",
    ], 17)
    for i, (member, role, _) in enumerate(ROLES):
        y = PI(1.4 + i * 1.25)
        _rect(s, PI(7.2), y, PI(5.7), PI(1.05), LIGHT)
        _text(s, PI(7.4), y + PI(0.08), PI(5.4), PI(0.5), member, 16, True, NAVY)
        _text(s, PI(7.4), y + PI(0.52), PI(5.4), PI(0.5), role, 13)
    _text(s, PI(0.5), PI(6.3), PI(6), PI(0.6), "Thank you — questions?", 26, True, ACCENT)

    path = os.path.join(OUT, "Presentation.pptx")
    prs.save(path)
    return path, n


if __name__ == "__main__":
    print(build_proposal())
    print(build_report())
    p, count = build_slides()
    print(p, f"({count} slides)")
