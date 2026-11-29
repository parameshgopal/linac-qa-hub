import pandas as pd
import pytest

from linac_qa.db import build_db, run_query
from linac_qa.simulate import load_limits, simulate
from linac_qa.tolerance import classify, label_measurements, summarize

TOL, ACT = 3.0, 4.5


@pytest.mark.parametrize(
    "value, expected",
    [
        (0.0, "pass"),
        (2.99, "pass"),
        (3.0, "pass"),        # exactly at tolerance does not exceed it
        (3.01, "warning"),
        (4.5, "warning"),     # exactly at action does not exceed it
        (4.51, "action"),
        (-3.0, "pass"),       # negative values are compared by magnitude
        (-3.5, "warning"),
        (-9.0, "action"),
    ],
)
def test_classify_boundaries(value, expected):
    assert classify(value, TOL, ACT) == expected


def test_classify_rejects_bad_limits():
    with pytest.raises(ValueError):
        classify(1.0, 4.5, 3.0)   # action below tolerance
    with pytest.raises(ValueError):
        classify(1.0, -1.0, 3.0)  # negative tolerance


def test_classify_rejects_missing_value():
    with pytest.raises(ValueError):
        classify(float("nan"), TOL, ACT)


def test_label_uses_each_parameters_own_limits():
    limits = load_limits()
    df = pd.DataFrame(
        {
            "machine": ["LA1", "LA1", "LA1"],
            "parameter": ["output_dev_pct", "kv_shift_mm", "kv_shift_mm"],
            "value": [3.5, 3.5, 2.0],
        }
    )
    out = label_measurements(df, limits)
    # 3.5 is a warning for output (tol 3.0, act 4.5) and an action for kV (tol 2.0, act 3.0)
    assert list(out["status"]) == ["warning", "action", "pass"]
    assert "status" not in df.columns  # input is not modified


def test_label_rejects_unknown_parameter_and_missing_values():
    with pytest.raises(ValueError):
        label_measurements(pd.DataFrame({"machine": ["LA1"], "parameter": ["mystery"], "value": [1.0]}))
    with pytest.raises(ValueError):
        label_measurements(pd.DataFrame({"machine": ["LA1"], "parameter": ["kv_shift_mm"], "value": [float("nan")]}))


def test_clean_simulation_has_no_action_readings():
    meas, _ = simulate(n_days=260, seed=42, events=[])
    labeled = label_measurements(meas)
    assert (labeled["status"] != "action").all()


def test_engine_agrees_with_sql_counts(tmp_path):
    meas, truth = simulate(n_days=260, seed=42)
    db = tmp_path / "qa.db"
    build_db(db, meas, truth)
    sql = run_query(db, "tolerance_breaches").set_index(["machine", "parameter"])

    summary = summarize(label_measurements(meas)).set_index(["machine", "parameter"])
    for key, row in sql.iterrows():
        s = summary.loc[key]
        assert s["warning"] + s["action"] == row["days_over_tolerance"]
        assert s["action"] == row["days_over_action"]
