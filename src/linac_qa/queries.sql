-- Documented queries. Each starts with "-- name: <id>" and a plain-English purpose.
-- Run one with:  python -m linac_qa.db --query <id>

-- name: tolerance_breaches
-- Purpose: how many days each machine/parameter went beyond its tolerance and its
--          action level, and the worst reading seen. Rows with zero days are hidden.
SELECT m.machine,
       m.parameter,
       SUM(ABS(m.value) > p.tolerance) AS days_over_tolerance,
       SUM(ABS(m.value) > p.action)    AS days_over_action,
       ROUND(MAX(ABS(m.value)), 2)     AS worst_abs_value
FROM measurements m
JOIN parameters p ON p.parameter = m.parameter
GROUP BY m.machine, m.parameter
HAVING days_over_tolerance > 0
ORDER BY days_over_action DESC, days_over_tolerance DESC;

-- name: monthly_summary
-- Purpose: monthly mean and worst absolute reading per machine/parameter,
--          the basis of the monthly QA report.
SELECT substr(date, 1, 7)              AS month,
       machine,
       parameter,
       COUNT(*)                        AS n_readings,
       ROUND(AVG(value), 3)            AS mean_value,
       ROUND(MAX(ABS(value)), 3)       AS worst_abs_value
FROM measurements
GROUP BY month, machine, parameter
ORDER BY month, machine, parameter;

-- name: truth_vs_data
-- Purpose: for each injected problem, the date it started and the first date the
--          data crossed tolerance and action. Days between start and action
--          breach is the time window a detector has to warn early.
SELECT machine,
       parameter,
       kind,
       start_date,
       first_tolerance_breach,
       first_action_breach,
       CAST(julianday(first_action_breach) - julianday(start_date) AS INTEGER)
           AS calendar_days_start_to_action
FROM truth_events
ORDER BY start_date;
