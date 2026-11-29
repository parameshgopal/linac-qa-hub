import sqlite3

import pytest

from linac_qa.db import build_db, load_queries, run_query
from linac_qa.simulate import simulate


@pytest.fixture(scope="module")
def db_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "qa.db"
    meas, truth = simulate(n_days=260, seed=42)
    build_db(path, meas, truth)
    return path


def count(db_path, table):
    con = sqlite3.connect(db_path)
    try:
        return con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    finally:
        con.close()


def test_row_counts(db_path):
    assert count(db_path, "machines") == 2
    assert count(db_path, "parameters") == 5
    assert count(db_path, "measurements") == 2 * 5 * 260
    assert count(db_path, "truth_events") == 4


def test_duplicate_reading_rejected(db_path):
    con = sqlite3.connect(db_path)
    try:
        con.execute("PRAGMA foreign_keys = ON")
        with pytest.raises(sqlite3.IntegrityError):
            con.execute(
                "INSERT INTO measurements (date, machine, parameter, value)"
                " SELECT date, machine, parameter, value FROM measurements LIMIT 1"
            )
    finally:
        con.close()


def test_unknown_machine_rejected(db_path):
    con = sqlite3.connect(db_path)
    try:
        con.execute("PRAGMA foreign_keys = ON")
        with pytest.raises(sqlite3.IntegrityError):
            con.execute(
                "INSERT INTO measurements (date, machine, parameter, value)"
                " VALUES ('2030-01-01', 'LA99', 'output_dev_pct', 0.1)"
            )
    finally:
        con.close()


def test_three_documented_queries_exist():
    assert {"tolerance_breaches", "monthly_summary", "truth_vs_data"} <= set(load_queries())


def test_tolerance_breaches_finds_the_drifts(db_path):
    df = run_query(db_path, "tolerance_breaches")
    flagged = set(zip(df["machine"], df["parameter"]))
    assert ("LA1", "output_dev_pct") in flagged
    assert ("LA2", "kv_shift_mm") in flagged
    assert ("LA1", "mlc_picket_max_mm") in flagged
    # clean series must not appear
    assert ("LA1", "symmetry_dev_pct") not in flagged


def test_monthly_summary_shape(db_path):
    df = run_query(db_path, "monthly_summary")
    assert df["month"].iloc[0] == "2025-01"
    assert (df["n_readings"] > 0).all()
    assert len(df) == 2 * 5 * df["month"].nunique()


def test_truth_vs_data_has_all_events(db_path):
    df = run_query(db_path, "truth_vs_data")
    assert len(df) == 4
    spike = df[df["kind"] == "spike"].iloc[0]
    assert spike["first_action_breach"] == spike["start_date"]  # one-day spike breaches at once
