"""Shared helpers for the example scripts (not part of the package)."""

import os

import matplotlib

matplotlib.use("Agg")  # write PNG files; works on machines without a display

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
os.makedirs(OUTPUT_DIR, exist_ok=True)


def out(filename: str) -> str:
    """Path inside examples/output/ for a generated chart."""
    return os.path.join(OUTPUT_DIR, filename)


def banner(text: str) -> None:
    print("\n" + "=" * 70 + f"\n{text}\n" + "=" * 70)
