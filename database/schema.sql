-- Hospital Capacity and Patient Flow - database schema (SQLite)
-- Run via src/etl.py, which creates the database and loads the cleaned CSVs.

DROP TABLE IF EXISTS bed_occupancy;
DROP TABLE IF EXISTS ed_activity;
DROP TABLE IF EXISTS wards;

CREATE TABLE wards (
    ward_id     TEXT PRIMARY KEY,
    ward_name   TEXT NOT NULL,
    ward_type   TEXT NOT NULL,
    total_beds  INTEGER NOT NULL CHECK (total_beds > 0)
);

CREATE TABLE bed_occupancy (
    record_date    TEXT NOT NULL,
    ward_id        TEXT NOT NULL,
    occupied_beds  INTEGER NOT NULL CHECK (occupied_beds >= 0),
    admissions     INTEGER NOT NULL CHECK (admissions >= 0),
    discharges     INTEGER NOT NULL CHECK (discharges >= 0),
    PRIMARY KEY (record_date, ward_id),
    FOREIGN KEY (ward_id) REFERENCES wards (ward_id)
);

CREATE TABLE ed_activity (
    record_date                TEXT PRIMARY KEY,
    presentations              INTEGER NOT NULL,
    triage_1                   INTEGER NOT NULL,
    triage_2                   INTEGER NOT NULL,
    triage_3                   INTEGER NOT NULL,
    triage_4                   INTEGER NOT NULL,
    triage_5                   INTEGER NOT NULL,
    admitted_via_ed            INTEGER NOT NULL,
    did_not_wait               INTEGER NOT NULL,
    avg_wait_minutes           REAL,
    seen_within_benchmark_pct  REAL
);

CREATE INDEX idx_bed_date ON bed_occupancy (record_date);
CREATE INDEX idx_bed_ward ON bed_occupancy (ward_id);
