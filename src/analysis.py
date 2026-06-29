"""
Analysis layer.

Reads the named queries out of database/queries.sql, runs them against the
SQLite database, and adds a few pandas-side calculations (rolling averages,
headline KPIs) that are easier to express in pandas than SQL.

Both the static report (reports/generate_report.py) and the Streamlit app
(dashboard/app.py) import their data from here, so the numbers stay consistent
wherever they appear.
"""

from __future__ import annotations

import os
import re
import sqlite3

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DB_PATH = os.path.join(ROOT, "hospital.db")
QUERIES_PATH = os.path.join(ROOT, "database", "queries.sql")


def load_named_queries(path: str = QUERIES_PATH) -> dict[str, str]:
    """Split queries.sql into a dict keyed by the -- name: tag."""
    with open(path) as f:
        text = f.read()

    queries: dict[str, str] = {}
    current_name = None
    buffer: list[str] = []

    for line in text.splitlines():
        match = re.match(r"--\s*name:\s*(\w+)", line)
        if match:
            if current_name:
                queries[current_name] = "\n".join(buffer).strip()
            current_name = match.group(1)
            buffer = []
        elif current_name:
            # Skip comment-only lines inside a query block.
            if not line.strip().startswith("--"):
                buffer.append(line)
    if current_name:
        queries[current_name] = "\n".join(buffer).strip()
    return queries


def run_query(name: str, conn: sqlite3.Connection) -> pd.DataFrame:
    queries = load_named_queries()
    if name not in queries:
        raise KeyError(f"Query '{name}' not found in queries.sql")
    return pd.read_sql_query(queries[name], conn)


def get_all_data() -> dict[str, pd.DataFrame]:
    """Run every analytical query and return the results, plus derived frames."""
    conn = sqlite3.connect(DB_PATH)
    queries = load_named_queries()
    data = {name: pd.read_sql_query(sql, conn) for name, sql in queries.items()}
    conn.close()

    # --- Derived: 7-day rolling occupancy ---
    occ = data["daily_occupancy"].copy()
    occ["record_date"] = pd.to_datetime(occ["record_date"])
    occ["occupancy_7d"] = occ["occupancy_pct"].rolling(7, min_periods=1).mean().round(1)
    data["daily_occupancy"] = occ

    # --- Derived: 7-day rolling net flow ---
    flow = data["daily_flow"].copy()
    flow["record_date"] = pd.to_datetime(flow["record_date"])
    flow["net_flow_7d"] = flow["net_flow"].rolling(7, min_periods=1).mean().round(1)
    data["daily_flow"] = flow

    return data


def headline_kpis(data: dict[str, pd.DataFrame]) -> dict[str, float]:
    """Single-number summaries for the dashboard cards."""
    occ = data["daily_occupancy"]
    ed = data["ed_monthly"]
    flow = data["daily_flow"]

    total_presentations = int(ed["presentations"].sum())
    days = len(occ)

    return {
        "avg_occupancy_pct": round(occ["occupancy_pct"].mean(), 1),
        "peak_occupancy_pct": round(occ["occupancy_pct"].max(), 1),
        "days_over_95": int((occ["occupancy_pct"] > 95).sum()),
        "total_presentations": total_presentations,
        "avg_daily_presentations": round(total_presentations / max(days, 1), 1),
        "avg_wait_minutes": round(ed["avg_wait_minutes"].mean(), 1),
        "avg_seen_within_benchmark": round(ed["seen_within_benchmark_pct"].mean(), 1),
        "avg_daily_net_flow": round(flow["net_flow"].mean(), 1),
        "period_start": occ["record_date"].min().strftime("%d %b %Y"),
        "period_end": occ["record_date"].max().strftime("%d %b %Y"),
    }


if __name__ == "__main__":
    d = get_all_data()
    k = headline_kpis(d)
    print("Headline KPIs")
    for key, val in k.items():
        print(f"  {key:>28}: {val}")
    print("\nOccupancy by ward")
    print(d["occupancy_by_ward"].to_string(index=False))
    print("\nWinter comparison")
    print(d["winter_comparison"].to_string(index=False))
