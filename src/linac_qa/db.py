"""SQLite data store for the QA hub.

Builds a database from the simulator output and runs the documented queries.

Usage (from the project folder, environment activated):
    python -m linac_qa.simulate --out data/simulated --seed 42
    python -m linac_qa.db --build
    python -m linac_qa.db --query tolerance_breaches
"""

from __future__ import annotations

import argparse
import re
import sqlite3
from pathlib import Path

import pandas as pd

from linac_qa.simulate import load_limits

HERE = Path(__file__).resolve().parent
SCHEMA_PATH = HERE / "schema.sql"
QUERIES_PATH = HERE / "queries.sql"


def load_queries(path: Path = QUERIES_PATH) -> dict[str, str]:
    """Split queries.sql into {name: sql} using the '-- name: <id>' markers."""
    text = path.read_text(encoding="utf-8")
    parts = re.split(r"^-- name:\s*(\w+)\s*$", text, flags=re.MULTILINE)
    # parts = [preamble, name1, body1, name2, body2, ...]
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}


def build_db(
    db_path: Path,
    measurements: pd.DataFrame,
    truth: pd.DataFrame,
    limits: dict[str, dict] | None = None,
) -> None:
    """Create a fresh database (replacing any existing file) and load the data."""
    limits = limits or load_limits()
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    con = sqlite3.connect(db_path)
    try:
        con.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        con.executemany(
            "INSERT INTO machines VALUES (?)",
            [(m,) for m in sorted(measurements["machine"].unique())],
        )
        con.executemany(
            "INSERT INTO parameters VALUES (?, ?, ?, ?)",
            [(name, v["description"], v["tolerance"], v["action"]) for name, v in limits.items()],
        )
        meas = measurements[["date", "machine", "parameter", "value"]].copy()
        meas["date"] = pd.to_datetime(meas["date"]).dt.strftime("%Y-%m-%d")
        con.executemany(
            "INSERT INTO measurements (date, machine, parameter, value) VALUES (?, ?, ?, ?)",
            meas.itertuples(index=False, name=None),
        )
        for row in truth.itertuples(index=False):
            con.execute(
                "INSERT INTO truth_events (machine, parameter, kind, start_date,"
                " first_tolerance_breach, first_action_breach) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    row.machine,
                    row.parameter,
                    row.kind,
                    row.start_date,
                    row.first_tolerance_breach if isinstance(row.first_tolerance_breach, str) and row.first_tolerance_breach else None,
                    row.first_action_breach if isinstance(row.first_action_breach, str) and row.first_action_breach else None,
                ),
            )
        con.commit()
    finally:
        con.close()


def run_query(db_path: Path, name: str) -> pd.DataFrame:
    queries = load_queries()
    if name not in queries:
        raise KeyError(f"unknown query '{name}'. Available: {', '.join(queries)}")
    con = sqlite3.connect(db_path)
    try:
        return pd.read_sql_query(queries[name], con)
    finally:
        con.close()


def main() -> None:
    p = argparse.ArgumentParser(description="Build the QA database or run a query.")
    p.add_argument("--db", default="data/qa.db", help="database file")
    p.add_argument("--csv-dir", default="data/simulated", help="folder with simulator CSVs")
    p.add_argument("--build", action="store_true", help="(re)build the database from the CSVs")
    p.add_argument("--query", help="name of a query in queries.sql")
    args = p.parse_args()

    if args.build:
        csv_dir = Path(args.csv_dir)
        meas = pd.read_csv(csv_dir / "qa_daily.csv")
        truth = pd.read_csv(csv_dir / "truth_events.csv", keep_default_na=False)
        build_db(Path(args.db), meas, truth)
        print(f"Built {args.db}: {len(meas)} measurements, {len(truth)} truth events")
    if args.query:
        print(run_query(Path(args.db), args.query).to_string(index=False))
    if not args.build and not args.query:
        p.print_help()


if __name__ == "__main__":
    main()
