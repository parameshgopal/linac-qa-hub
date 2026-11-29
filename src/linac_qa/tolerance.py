"""Tolerance engine: label every QA measurement as pass, warning or action.

Rules (compared against the ABSOLUTE value of the measurement):
    |value| <= tolerance            -> "pass"
    tolerance < |value| <= action   -> "warning"   (investigate soon)
    |value| > action                -> "action"    (stop and act)

A reading exactly equal to a limit does NOT exceed it, so it keeps the lower
status. This matches the simulator and the SQL queries, which use ">".

Usage (from the project folder, environment activated):
    python -m linac_qa.tolerance
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from linac_qa.simulate import load_limits

STATUSES = ("pass", "warning", "action")


def classify(value: float, tolerance: float, action: float) -> str:
    """Label one reading. Raises ValueError if the limits make no sense."""
    if tolerance < 0 or action < tolerance:
        raise ValueError(f"need 0 <= tolerance <= action, got tolerance={tolerance}, action={action}")
    if pd.isna(value):
        raise ValueError("measurement is missing (NaN)")
    mag = abs(value)
    if mag > action:
        return "action"
    if mag > tolerance:
        return "warning"
    return "pass"


def label_measurements(measurements: pd.DataFrame, limits: dict[str, dict] | None = None) -> pd.DataFrame:
    """Return a copy of `measurements` with a `status` column.

    `measurements` needs columns: parameter, value. Every parameter must have limits.
    """
    limits = limits or load_limits()
    missing = set(measurements["parameter"]) - set(limits)
    if missing:
        raise ValueError(f"no tolerance defined for: {', '.join(sorted(missing))}")
    if measurements["value"].isna().any():
        raise ValueError("measurements contain missing values")

    out = measurements.copy()
    tol = out["parameter"].map(lambda p: limits[p]["tolerance"])
    act = out["parameter"].map(lambda p: limits[p]["action"])
    mag = out["value"].abs()
    out["status"] = np.select([mag > act, mag > tol], ["action", "warning"], default="pass")
    return out


def summarize(labeled: pd.DataFrame) -> pd.DataFrame:
    """Count of pass / warning / action readings per machine and parameter."""
    counts = (
        labeled.groupby(["machine", "parameter", "status"]).size().unstack(fill_value=0)
        .reindex(columns=list(STATUSES), fill_value=0)
    )
    return counts.reset_index()


def main() -> None:
    p = argparse.ArgumentParser(description="Label simulated QA readings pass/warning/action.")
    p.add_argument("--csv", default="data/simulated/qa_daily.csv")
    p.add_argument("--out", default="", help="optional path to write the labeled CSV")
    args = p.parse_args()

    labeled = label_measurements(pd.read_csv(args.csv))
    print(summarize(labeled).to_string(index=False))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        labeled.to_csv(args.out, index=False)
        print(f"Wrote labeled readings to {args.out}")


if __name__ == "__main__":
    main()
