-- Analytical queries for the Hospital Capacity and Patient Flow dashboard.
-- Each query is named with a -- name: tag so it can be pulled out and run
-- individually from Python (see src/analysis.py).

-- name: occupancy_by_ward
-- Average occupancy rate per ward across the whole period.
SELECT
    w.ward_id,
    w.ward_name,
    w.ward_type,
    w.total_beds,
    ROUND(AVG(b.occupied_beds), 1)                         AS avg_occupied,
    ROUND(AVG(b.occupied_beds) * 100.0 / w.total_beds, 1)  AS avg_occupancy_pct,
    MAX(b.occupied_beds)                                   AS peak_occupied
FROM bed_occupancy b
JOIN wards w ON w.ward_id = b.ward_id
GROUP BY w.ward_id, w.ward_name, w.ward_type, w.total_beds
ORDER BY avg_occupancy_pct DESC;

-- name: daily_occupancy
-- Daily total occupancy rate across the whole hospital.
SELECT
    b.record_date,
    SUM(b.occupied_beds)                                       AS occupied_beds,
    SUM(w.total_beds)                                          AS total_beds,
    ROUND(SUM(b.occupied_beds) * 100.0 / SUM(w.total_beds), 1) AS occupancy_pct
FROM bed_occupancy b
JOIN wards w ON w.ward_id = b.ward_id
GROUP BY b.record_date
ORDER BY b.record_date;

-- name: daily_flow
-- Daily admissions, discharges and net patient flow across the hospital.
SELECT
    record_date,
    SUM(admissions)                  AS admissions,
    SUM(discharges)                  AS discharges,
    SUM(admissions - discharges)     AS net_flow
FROM bed_occupancy
GROUP BY record_date
ORDER BY record_date;

-- name: ed_monthly
-- Monthly ED demand and wait-time performance.
SELECT
    substr(record_date, 1, 7)               AS month,
    SUM(presentations)                      AS presentations,
    ROUND(AVG(avg_wait_minutes), 1)         AS avg_wait_minutes,
    ROUND(AVG(seen_within_benchmark_pct) * 100, 1) AS seen_within_benchmark_pct,
    SUM(admitted_via_ed)                    AS admitted_via_ed,
    SUM(did_not_wait)                       AS did_not_wait
FROM ed_activity
GROUP BY substr(record_date, 1, 7)
ORDER BY month;

-- name: triage_mix
-- Total presentations by triage category.
SELECT
    SUM(triage_1) AS cat_1,
    SUM(triage_2) AS cat_2,
    SUM(triage_3) AS cat_3,
    SUM(triage_4) AS cat_4,
    SUM(triage_5) AS cat_5
FROM ed_activity;

-- name: winter_comparison
-- Compare ED demand in winter (Jun-Aug) against the rest of the year.
SELECT
    CASE
        WHEN CAST(substr(record_date, 6, 2) AS INTEGER) BETWEEN 6 AND 8
        THEN 'Winter (Jun-Aug)'
        ELSE 'Rest of year'
    END                                         AS season,
    ROUND(AVG(presentations), 1)                AS avg_daily_presentations,
    ROUND(AVG(avg_wait_minutes), 1)             AS avg_wait_minutes,
    ROUND(AVG(seen_within_benchmark_pct) * 100, 1) AS seen_within_benchmark_pct
FROM ed_activity
GROUP BY season
ORDER BY avg_daily_presentations DESC;
