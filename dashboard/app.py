"""
Interactive Streamlit dashboard for hospital capacity and patient flow.

This is the interactive companion to the static HTML report. It reads from the
same SQLite database and analysis layer, and adds date and ward filters so a
bed manager can drill into a particular period or unit.

Run:  streamlit run dashboard/app.py
"""

from __future__ import annotations

import os
import sqlite3
import sys

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import analysis  # noqa: E402

DB_PATH = os.path.join(ROOT, "hospital.db")

TEAL = "#0E7C8B"
RED = "#CC2E45"
AMBER = "#E2A030"
GREEN = "#1F9D6B"
INK = "#0C2733"

st.set_page_config(page_title="Hospital Capacity & Patient Flow", layout="wide")


@st.cache_data
def load():
    conn = sqlite3.connect(DB_PATH)
    queries = analysis.load_named_queries()
    bed = pd.read_sql_query(
        "SELECT b.record_date, b.ward_id, w.ward_name, w.total_beds, "
        "b.occupied_beds, b.admissions, b.discharges "
        "FROM bed_occupancy b JOIN wards w ON w.ward_id = b.ward_id",
        conn,
    )
    ed = pd.read_sql_query("SELECT * FROM ed_activity", conn)
    conn.close()
    bed["record_date"] = pd.to_datetime(bed["record_date"])
    ed["record_date"] = pd.to_datetime(ed["record_date"])
    bed["occupancy_pct"] = bed["occupied_beds"] / bed["total_beds"] * 100
    return bed, ed


bed, ed = load()

# --- Sidebar filters ---
st.sidebar.title("Filters")
min_d, max_d = bed["record_date"].min(), bed["record_date"].max()
date_range = st.sidebar.date_input(
    "Date range", value=(min_d, max_d), min_value=min_d, max_value=max_d
)
wards = ["All wards"] + sorted(bed["ward_name"].unique())
ward_pick = st.sidebar.selectbox("Ward", wards)

if isinstance(date_range, tuple) and len(date_range) == 2:
    start, end = pd.to_datetime(date_range[0]), pd.to_datetime(date_range[1])
else:
    start, end = min_d, max_d

bed_f = bed[(bed["record_date"] >= start) & (bed["record_date"] <= end)]
ed_f = ed[(ed["record_date"] >= start) & (ed["record_date"] <= end)]
if ward_pick != "All wards":
    bed_f = bed_f[bed_f["ward_name"] == ward_pick]

# --- Header ---
st.title("Hospital Capacity and Patient Flow")
st.caption(
    f"{start:%d %b %Y} to {end:%d %b %Y} · "
    f"{ward_pick} · synthetic data for portfolio use"
)

# --- KPI row ---
daily_occ = (
    bed_f.groupby("record_date")
    .apply(lambda g: g["occupied_beds"].sum() / g["total_beds"].sum() * 100, include_groups=False)
    .rename("occ")
)
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Average occupancy", f"{daily_occ.mean():.0f}%")
c2.metric("Peak occupancy", f"{daily_occ.max():.0f}%")
c3.metric("Days above 95%", int((daily_occ > 95).sum()))
c4.metric("ED presentations / day", f"{ed_f['presentations'].mean():.0f}")
c5.metric("Avg ED wait", f"{ed_f['avg_wait_minutes'].mean():.0f} min")

st.divider()

# --- Occupancy trend ---
st.subheader("Occupancy over time")
occ_7d = daily_occ.rolling(7, min_periods=1).mean()
fig = go.Figure()
fig.add_trace(
    go.Scatter(x=occ_7d.index, y=occ_7d.values, mode="lines",
               line=dict(color=TEAL, width=2), name="Occupancy (7-day avg)")
)
fig.add_hline(y=85, line=dict(color=AMBER, dash="dash"), annotation_text="85% safe")
fig.add_hline(y=95, line=dict(color=RED, dash="dash"), annotation_text="95% escalation")
fig.update_layout(
    height=360, margin=dict(l=10, r=10, t=10, b=10),
    yaxis_title="Occupancy %", plot_bgcolor="white", paper_bgcolor="white",
)
st.plotly_chart(fig, width='stretch')

# --- Two columns: ward occupancy + patient flow ---
left, right = st.columns(2)

with left:
    st.subheader("Average occupancy by ward")
    ward_occ = (
        bed_f.groupby("ward_name")["occupancy_pct"].mean().sort_values()
    )
    colours = [GREEN if v <= 85 else AMBER if v <= 95 else RED for v in ward_occ.values]
    fig2 = go.Figure(
        go.Bar(x=ward_occ.values, y=ward_occ.index, orientation="h",
               marker_color=colours,
               text=[f"{v:.0f}%" for v in ward_occ.values], textposition="outside")
    )
    fig2.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10),
                       xaxis_title="Occupancy %", plot_bgcolor="white")
    st.plotly_chart(fig2, width='stretch')

with right:
    st.subheader("Patient flow (7-day average)")
    flow = bed_f.groupby("record_date")[["admissions", "discharges"]].sum()
    flow["net"] = (flow["admissions"] - flow["discharges"]).rolling(7, min_periods=1).mean()
    fig3 = go.Figure()
    fig3.add_trace(go.Scatter(x=flow.index, y=flow["net"], mode="lines",
                              line=dict(color=TEAL, width=2), name="Net flow"))
    fig3.add_hline(y=0, line=dict(color=INK, width=1))
    fig3.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10),
                       yaxis_title="Admissions − discharges", plot_bgcolor="white")
    st.plotly_chart(fig3, width='stretch')

# --- ED demand and wait ---
st.subheader("ED demand and wait time by month")
ed_m = ed_f.copy()
ed_m["month"] = ed_m["record_date"].dt.to_period("M").astype(str)
ed_month = ed_m.groupby("month").agg(
    presentations=("presentations", "sum"),
    avg_wait=("avg_wait_minutes", "mean"),
).reset_index()
fig4 = go.Figure()
fig4.add_trace(go.Bar(x=ed_month["month"], y=ed_month["presentations"],
                      marker_color=TEAL, name="Presentations", yaxis="y"))
fig4.add_trace(go.Scatter(x=ed_month["month"], y=ed_month["avg_wait"],
                          mode="lines+markers", line=dict(color=RED, width=2),
                          name="Avg wait (min)", yaxis="y2"))
fig4.update_layout(
    height=380, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="white",
    yaxis=dict(title="Presentations"),
    yaxis2=dict(title="Avg wait (min)", overlaying="y", side="right"),
    legend=dict(orientation="h", y=1.1),
)
st.plotly_chart(fig4, width='stretch')

st.caption(
    "Built with Python, pandas, SQL, Streamlit and Plotly. "
    "All figures are simulated and do not represent any real patient or facility."
)
