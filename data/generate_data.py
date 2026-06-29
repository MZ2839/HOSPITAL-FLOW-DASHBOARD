"""
Generate synthetic hospital operational data.

No real patient or facility data is used. Everything here is simulated with
random number generators so the project can be shared publicly. The patterns
(winter surge, weekday peaks, ED triage mix, NSW wait-time benchmarks) are
modelled on publicly reported NSW Health and Bureau of Health Information
trends to keep the output believable.

Run:  python data/generate_data.py
Output: data/wards.csv, data/bed_occupancy.csv, data/ed_activity.csv
"""

from __future__ import annotations

import os
from datetime import date, timedelta

import numpy as np
import pandas as pd

SEED = 42
rng = np.random.default_rng(SEED)

START_DATE = date(2024, 1, 1)
END_DATE = date(2025, 12, 31)

HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------------------
# Reference data: wards
# ---------------------------------------------------------------------------
WARDS = [
    # ward_id, ward_name, ward_type, total_beds, base_occupancy
    ("ED", "Emergency Department", "Emergency", 42, 0.88),
    ("ICU", "Intensive Care Unit", "Critical Care", 14, 0.82),
    ("GMED", "General Medicine", "Inpatient", 64, 0.90),
    ("SURG", "Surgical", "Inpatient", 48, 0.86),
    ("MAT", "Maternity", "Inpatient", 26, 0.74),
    ("PAED", "Paediatrics", "Inpatient", 22, 0.70),
]


def date_range(start: date, end: date):
    days = (end - start).days + 1
    return [start + timedelta(days=i) for i in range(days)]


def winter_factor(d: date) -> float:
    """Australian winter peak (Jun-Aug). Returns a multiplier around 1.0."""
    # Peak in July, trough in January, smooth sine wave.
    day_of_year = d.timetuple().tm_yday
    # Shift so the peak lands in mid-July (~day 196).
    phase = np.sin(2 * np.pi * (day_of_year - 105) / 365)
    return 1.0 + 0.12 * phase


def weekday_factor(d: date, kind: str) -> float:
    """Weekly pattern. ED busier early week, discharges higher on weekdays."""
    wd = d.weekday()  # Mon=0 .. Sun=6
    if kind == "ed":
        # Monday peak, easing through the week, slight weekend lift.
        weights = [1.10, 1.05, 1.00, 0.98, 1.00, 0.96, 1.02]
        return weights[wd]
    if kind == "discharge":
        # Far fewer discharges on weekends.
        weights = [1.05, 1.08, 1.08, 1.10, 1.12, 0.55, 0.50]
        return weights[wd]
    if kind == "admission":
        weights = [1.06, 1.04, 1.02, 1.02, 1.00, 0.85, 0.82]
        return weights[wd]
    return 1.0


# ---------------------------------------------------------------------------
# Bed occupancy
# ---------------------------------------------------------------------------
def build_bed_occupancy(dates) -> pd.DataFrame:
    rows = []
    for wid, _, _, total_beds, base_occ in WARDS:
        # Each ward gets its own slow drift so trends are not identical.
        drift = rng.normal(0, 0.015, size=len(dates)).cumsum() * 0.3
        for i, d in enumerate(dates):
            occ_rate = base_occ * winter_factor(d) + drift[i]
            occ_rate += rng.normal(0, 0.04)
            occupied = int(round(occ_rate * total_beds))
            occupied = max(0, occupied)

            adm = rng.poisson(total_beds * 0.22 * weekday_factor(d, "admission"))
            dis = rng.poisson(total_beds * 0.21 * weekday_factor(d, "discharge"))

            rows.append(
                {
                    "record_date": d.isoformat(),
                    "ward_id": wid,
                    "occupied_beds": occupied,
                    "admissions": int(adm),
                    "discharges": int(dis),
                }
            )
    df = pd.DataFrame(rows)
    return df


# ---------------------------------------------------------------------------
# ED activity
# ---------------------------------------------------------------------------
# NSW triage benchmarks (minutes to be seen) by category.
TRIAGE_BENCHMARK_MINUTES = {1: 0, 2: 10, 3: 30, 4: 60, 5: 120}
# Rough share of presentations by triage category.
TRIAGE_MIX = {1: 0.01, 2: 0.11, 3: 0.31, 4: 0.43, 5: 0.14}


def build_ed_activity(dates) -> pd.DataFrame:
    rows = []
    for d in dates:
        base = 185 * winter_factor(d) * weekday_factor(d, "ed")
        presentations = int(rng.normal(base, 18))
        presentations = max(60, presentations)

        cats = {}
        running = 0
        for cat in [1, 2, 3, 4, 5]:
            n = int(round(presentations * TRIAGE_MIX[cat]))
            cats[cat] = n
            running += n
        # Push any rounding remainder into category 4 (the largest bucket).
        cats[4] += presentations - running

        # Wait time worsens with demand and in winter.
        load = presentations / 185
        avg_wait = rng.normal(34 * load * winter_factor(d), 6)
        avg_wait = max(8, avg_wait)

        # Share seen within benchmark falls as waits rise.
        seen_pct = np.clip(0.92 - (avg_wait - 30) * 0.012 + rng.normal(0, 0.02), 0.55, 0.99)

        admitted = int(presentations * rng.uniform(0.24, 0.30))
        did_not_wait = int(presentations * np.clip((avg_wait - 25) * 0.004, 0.005, 0.06))

        rows.append(
            {
                "record_date": d.isoformat(),
                "presentations": presentations,
                "triage_1": cats[1],
                "triage_2": cats[2],
                "triage_3": cats[3],
                "triage_4": cats[4],
                "triage_5": cats[5],
                "admitted_via_ed": admitted,
                "did_not_wait": did_not_wait,
                "avg_wait_minutes": round(avg_wait, 1),
                "seen_within_benchmark_pct": round(float(seen_pct), 3),
            }
        )
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Inject realistic data quality issues
# ---------------------------------------------------------------------------
def dirty_up(bed: pd.DataFrame, ed: pd.DataFrame):
    """Add the kind of mess real operational extracts arrive with."""
    bed = bed.copy()
    ed = ed.copy()

    # 1. Missing wait times on a handful of days (system outage).
    miss_idx = rng.choice(ed.index, size=12, replace=False)
    ed.loc[miss_idx, "avg_wait_minutes"] = np.nan

    # 2. A few impossible negative occupancy values (bad feed).
    neg_idx = rng.choice(bed.index, size=6, replace=False)
    bed.loc[neg_idx, "occupied_beds"] = -1

    # 3. Stray whitespace in ward_id (common with text exports).
    ws_idx = rng.choice(bed.index, size=20, replace=False)
    bed.loc[ws_idx, "ward_id"] = bed.loc[ws_idx, "ward_id"] + " "

    # 4. Duplicate rows.
    dup_rows = bed.sample(8, random_state=SEED)
    bed = pd.concat([bed, dup_rows], ignore_index=True)

    return bed, ed


def main():
    dates = date_range(START_DATE, END_DATE)

    wards = pd.DataFrame(
        [
            {"ward_id": w[0], "ward_name": w[1], "ward_type": w[2], "total_beds": w[3]}
            for w in WARDS
        ]
    )
    bed = build_bed_occupancy(dates)
    ed = build_ed_activity(dates)
    bed, ed = dirty_up(bed, ed)

    wards.to_csv(os.path.join(HERE, "wards.csv"), index=False)
    bed.to_csv(os.path.join(HERE, "bed_occupancy.csv"), index=False)
    ed.to_csv(os.path.join(HERE, "ed_activity.csv"), index=False)

    print(f"Wards:          {len(wards):>6} rows")
    print(f"Bed occupancy:  {len(bed):>6} rows")
    print(f"ED activity:    {len(ed):>6} rows")
    print(f"Date range:     {dates[0]} to {dates[-1]}")


if __name__ == "__main__":
    main()
