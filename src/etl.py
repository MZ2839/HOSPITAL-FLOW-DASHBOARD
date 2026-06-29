"""
ETL pipeline: read the raw CSVs, clean them with pandas, and load the result
into a SQLite database.

The raw extracts contain the usual operational data problems: missing wait
times, impossible negative values, stray whitespace in keys, and duplicate
rows. This is the step that fixes them so everything downstream can trust the
data.

Run:  python src/etl.py
Output: hospital.db
"""

from __future__ import annotations

import os
import sqlite3

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA_DIR = os.path.join(ROOT, "data")
DB_PATH = os.path.join(ROOT, "hospital.db")
SCHEMA_PATH = os.path.join(ROOT, "database", "schema.sql")


def clean_wards() -> pd.DataFrame:
    df = pd.read_csv(os.path.join(DATA_DIR, "wards.csv"))
    df["ward_id"] = df["ward_id"].str.strip()
    return df


def clean_bed_occupancy(valid_wards: set[str]) -> pd.DataFrame:
    df = pd.read_csv(os.path.join(DATA_DIR, "bed_occupancy.csv"))
    before = len(df)

    # Trim whitespace from the join key.
    df["ward_id"] = df["ward_id"].str.strip()

    # Parse dates and standardise to ISO text.
    df["record_date"] = pd.to_datetime(df["record_date"]).dt.strftime("%Y-%m-%d")

    # Drop rows for wards that are not in the reference table.
    df = df[df["ward_id"].isin(valid_wards)]

    # Impossible negative occupancy cannot be trusted, so drop those rows.
    df = df[df["occupied_beds"] >= 0]

    # Remove exact duplicates created by the feed.
    df = df.drop_duplicates(subset=["record_date", "ward_id"], keep="first")

    after = len(df)
    print(f"  bed_occupancy: {before} -> {after} rows ({before - after} removed)")
    return df


def clean_ed_activity() -> pd.DataFrame:
    df = pd.read_csv(os.path.join(DATA_DIR, "ed_activity.csv"))
    df["record_date"] = pd.to_datetime(df["record_date"]).dt.strftime("%Y-%m-%d")

    # Fill missing wait times with the median of the surrounding month rather
    # than dropping the day, since the rest of the row is still useful.
    missing = df["avg_wait_minutes"].isna().sum()
    df["month"] = df["record_date"].str.slice(0, 7)
    df["avg_wait_minutes"] = df.groupby("month")["avg_wait_minutes"].transform(
        lambda s: s.fillna(s.median())
    )
    df = df.drop(columns="month")
    print(f"  ed_activity: filled {missing} missing wait-time values")
    return df


def load_to_sqlite(wards, bed, ed):
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    with open(SCHEMA_PATH) as f:
        conn.executescript(f.read())

    wards.to_sql("wards", conn, if_exists="append", index=False)
    bed.to_sql("bed_occupancy", conn, if_exists="append", index=False)
    ed.to_sql("ed_activity", conn, if_exists="append", index=False)

    conn.commit()
    # Quick integrity check.
    for table in ["wards", "bed_occupancy", "ed_activity"]:
        n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  loaded {table}: {n} rows")
    conn.close()


def main():
    print("Cleaning data...")
    wards = clean_wards()
    valid = set(wards["ward_id"])
    bed = clean_bed_occupancy(valid)
    ed = clean_ed_activity()

    print("Loading into SQLite...")
    load_to_sqlite(wards, bed, ed)
    print(f"Done. Database written to {DB_PATH}")


if __name__ == "__main__":
    main()
