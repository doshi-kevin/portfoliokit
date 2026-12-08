"""Generate docs/API_REFERENCE.md from the package docstrings.

Run from the project root:  python tools/generate_api_docs.py
"""

import inspect
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import portfoliokit  # noqa: E402
from portfoliokit import backtest, data, exceptions, indicators, portfolio, risk, visualization  # noqa: E402

MODULES = [
    ("Module 1 - Data", data),
    ("Module 2 - Technical indicators", indicators),
    ("Module 3 - Risk metrics", risk),
    ("Module 4 - Portfolio", portfolio),
    ("Module 5 - Backtesting", backtest),
    ("Module 6 - Visualization", visualization),
    ("Exceptions", exceptions),
]


def _doc(obj) -> str:
    return inspect.cleandoc(obj.__doc__ or "*(no docstring)*")


def _block(name, obj, level="###") -> list:
    try:
        sig = str(inspect.signature(obj))
    except (TypeError, ValueError):
        sig = ""
    return [f"{level} `{name}{sig}`", "", "```text", _doc(obj), "```", ""]


def main() -> None:
    lines = [
        "# portfoliokit API Reference",
        "",
        f"Version {portfoliokit.__version__}. Generated automatically from the docstrings by "
        "`tools/generate_api_docs.py`.",
        "",
        "Everything listed here can be imported from the top-level package, for example "
        "`pk.sharpe_ratio` or `pk.Portfolio`, unless it is marked as module-only.",
        "",
        "## Contents",
        "",
    ]
    for title, mod in MODULES:
        lines.append(f"- [{title}](#{title.lower().replace(' ', '-').replace('---', '--')}) (`{mod.__name__}`)")
    lines.append("")

    for title, mod in MODULES:
        lines += [f"## {title}", "", f"`{mod.__name__}`", "", _doc(mod), ""]
        members = [
            (n, o) for n, o in vars(mod).items()
            if not n.startswith("_") and (inspect.isfunction(o) or inspect.isclass(o))
            and getattr(o, "__module__", None) == mod.__name__
        ]
        for name, obj in members:
            lines += _block(name, obj)
            if inspect.isclass(obj) and not issubclass(obj, Exception):
                for mname, member in vars(obj).items():
                    if mname.startswith("_"):
                        continue
                    if isinstance(member, property):
                        lines += [f"#### `{name}.{mname}` *(property)*", "", "```text", _doc(member), "```", ""]
                    elif isinstance(member, staticmethod):
                        lines += _block(f"{name}.{mname}", member.__func__, "####")
                    elif inspect.isfunction(member):
                        lines += _block(f"{name}.{mname}", member, "####")
    path = os.path.join(os.path.dirname(__file__), "..", "docs", "API_REFERENCE.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    print(f"Wrote {os.path.abspath(path)} ({len(lines)} lines)")


if __name__ == "__main__":
    main()
