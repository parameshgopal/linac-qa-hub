-- SQLite schema for the Linac QA Analytics & Reporting Hub.
-- Dates are stored as ISO text (YYYY-MM-DD), which sorts correctly in SQLite.

PRAGMA foreign_keys = ON;

CREATE TABLE machines (
    machine_id TEXT PRIMARY KEY            -- e.g. LA1, LA2
);

CREATE TABLE parameters (
    parameter   TEXT PRIMARY KEY,          -- e.g. output_dev_pct
    description TEXT NOT NULL,
    tolerance   REAL NOT NULL,             -- TG-142 tolerance (warning level)
    action      REAL NOT NULL              -- project assumption: 1.5 x tolerance
);

CREATE TABLE measurements (
    id        INTEGER PRIMARY KEY,
    date      TEXT NOT NULL,
    machine   TEXT NOT NULL REFERENCES machines(machine_id),
    parameter TEXT NOT NULL REFERENCES parameters(parameter),
    value     REAL NOT NULL,
    UNIQUE (date, machine, parameter)      -- one reading per machine/parameter/day
);
CREATE INDEX idx_meas_series ON measurements (machine, parameter, date);

-- Known injected problems from the simulator (ground truth for validation).
CREATE TABLE truth_events (
    id                    INTEGER PRIMARY KEY,
    machine               TEXT NOT NULL REFERENCES machines(machine_id),
    parameter             TEXT NOT NULL REFERENCES parameters(parameter),
    kind                  TEXT NOT NULL CHECK (kind IN ('drift', 'step', 'spike')),
    start_date            TEXT NOT NULL,
    first_tolerance_breach TEXT,           -- NULL if never crossed
    first_action_breach    TEXT
);

-- Machine adjustments / recalibrations. Empty for now; later used to explain steps.
CREATE TABLE calibrations (
    id      INTEGER PRIMARY KEY,
    machine TEXT NOT NULL REFERENCES machines(machine_id),
    date    TEXT NOT NULL,
    note    TEXT
);

-- AI-model monitoring (filled in Stage 5).
CREATE TABLE ai_models (
    model_id TEXT PRIMARY KEY,
    task     TEXT NOT NULL                 -- e.g. auto-contouring
);

CREATE TABLE ai_metrics (
    id       INTEGER PRIMARY KEY,
    model_id TEXT NOT NULL REFERENCES ai_models(model_id),
    date     TEXT NOT NULL,
    metric   TEXT NOT NULL,                -- e.g. dice, contour_edit_rate
    value    REAL NOT NULL,
    UNIQUE (model_id, date, metric)
);
