"""
Build a static HTML dashboard from the analysed data.

This produces a single self-contained HTML file that anyone can open in a
browser, with no Python or Streamlit required. It is the "read at a glance"
view for ward managers and executives. Every chart is drawn as inline SVG
generated from the real figures, so the report always matches the database.

Run:  python reports/generate_report.py
Output: reports/dashboard.html
"""

from __future__ import annotations

import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

import analysis  # noqa: E402

OUT_PATH = os.path.join(HERE, "dashboard.html")

# Clinical capacity palette. Traffic-light colours are meaningful here:
# they mirror how bed managers flag ward status (safe / watch / escalate).
C = {
    "ink": "#0C2733",
    "page": "#E9EFF1",
    "panel": "#FFFFFF",
    "teal": "#0E7C8B",
    "teal_dark": "#0A5965",
    "green": "#1F9D6B",
    "amber": "#E2A030",
    "red": "#CC2E45",
    "grid": "#D5E0E4",
    "muted": "#5E7884",
    "winter": "#0E7C8B",
}

SAFE = 85.0   # occupancy at or below this is considered safe
WATCH = 95.0  # above this is escalation territory


def occ_colour(pct: float) -> str:
    if pct > WATCH:
        return C["red"]
    if pct > SAFE:
        return C["amber"]
    return C["green"]


# ---------------------------------------------------------------------------
# SVG helpers
# ---------------------------------------------------------------------------
def hero_line(occ: pd.DataFrame) -> str:
    """Occupancy trend over time with winter periods shaded."""
    w, h = 920, 300
    pad_l, pad_r, pad_t, pad_b = 48, 16, 20, 36
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    s = occ.sort_values("record_date").reset_index(drop=True)
    y = s["occupancy_7d"].to_numpy()
    x_dates = s["record_date"]
    n = len(s)

    y_min, y_max = 60, 100
    def px(i): return pad_l + plot_w * i / (n - 1)
    def py(v): return pad_t + plot_h * (1 - (v - y_min) / (y_max - y_min))

    # Winter bands (Jun-Aug each year).
    bands = ""
    months = x_dates.dt.month.to_numpy()
    years = x_dates.dt.year.to_numpy()
    for yr in sorted(set(years)):
        mask = (years == yr) & (months >= 6) & (months <= 8)
        idx = [i for i in range(n) if mask[i]]
        if idx:
            x0, x1 = px(idx[0]), px(idx[-1])
            bands += (
                f'<rect x="{x0:.1f}" y="{pad_t}" width="{x1 - x0:.1f}" '
                f'height="{plot_h}" fill="{C["winter"]}" opacity="0.08"/>'
            )
            bands += (
                f'<text x="{(x0 + x1) / 2:.1f}" y="{pad_t + 14}" text-anchor="middle" '
                f'font-size="11" fill="{C["teal_dark"]}" font-family="IBM Plex Mono">'
                f'Winter {yr}</text>'
            )

    # Gridlines + y labels.
    grid = ""
    for v in [60, 70, 80, 85, 90, 95, 100]:
        gy = py(v)
        dash = ' stroke-dasharray="3 3"' if v in (85, 95) else ""
        col = C["amber"] if v == 85 else (C["red"] if v == 95 else C["grid"])
        grid += (
            f'<line x1="{pad_l}" y1="{gy:.1f}" x2="{w - pad_r}" y2="{gy:.1f}" '
            f'stroke="{col}" stroke-width="1"{dash}/>'
        )
        grid += (
            f'<text x="{pad_l - 8}" y="{gy + 4:.1f}" text-anchor="end" font-size="11" '
            f'fill="{C["muted"]}" font-family="IBM Plex Mono">{v}%</text>'
        )

    # The trend line.
    pts = " ".join(f"{px(i):.1f},{py(y[i]):.1f}" for i in range(n))
    line = f'<polyline points="{pts}" fill="none" stroke="{C["teal"]}" stroke-width="2"/>'

    # X labels: first of each quarter.
    xlabels = ""
    seen = set()
    for i in range(n):
        d = x_dates.iloc[i]
        key = (d.year, (d.month - 1) // 3)
        if d.month in (1, 4, 7, 10) and d.day == 1 and key not in seen:
            seen.add(key)
            xlabels += (
                f'<text x="{px(i):.1f}" y="{h - 10}" text-anchor="middle" font-size="10" '
                f'fill="{C["muted"]}" font-family="IBM Plex Mono">'
                f'{d.strftime("%b %y")}</text>'
            )

    return (
        f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" '
        f'aria-label="Hospital occupancy over time">'
        f"{bands}{grid}{line}{xlabels}</svg>"
    )


def ward_bars(df: pd.DataFrame) -> str:
    """Horizontal occupancy bars per ward, coloured by threshold."""
    w, h = 440, 250
    pad_l, pad_r, pad_t, pad_b = 120, 44, 12, 24
    plot_w = w - pad_l - pad_r
    rows = df.sort_values("avg_occupancy_pct", ascending=False).reset_index(drop=True)
    n = len(rows)
    band = (h - pad_t - pad_b) / n
    bar_h = band * 0.56

    out = ""
    # 100% reference line.
    x100 = pad_l + plot_w
    out += (
        f'<line x1="{x100}" y1="{pad_t}" x2="{x100}" y2="{h - pad_b}" '
        f'stroke="{C["grid"]}" stroke-width="1" stroke-dasharray="3 3"/>'
    )
    for i, r in rows.iterrows():
        cy = pad_t + band * i + (band - bar_h) / 2
        pct = r["avg_occupancy_pct"]
        bw = plot_w * pct / 100
        out += (
            f'<rect x="{pad_l}" y="{cy:.1f}" width="{plot_w}" height="{bar_h:.1f}" '
            f'rx="3" fill="{C["page"]}"/>'
        )
        out += (
            f'<rect x="{pad_l}" y="{cy:.1f}" width="{bw:.1f}" height="{bar_h:.1f}" '
            f'rx="3" fill="{occ_colour(pct)}"/>'
        )
        out += (
            f'<text x="{pad_l - 10}" y="{cy + bar_h / 2 + 4:.1f}" text-anchor="end" '
            f'font-size="12" fill="{C["ink"]}" font-family="IBM Plex Sans">'
            f'{r["ward_name"]}</text>'
        )
        out += (
            f'<text x="{pad_l + bw + 6:.1f}" y="{cy + bar_h / 2 + 4:.1f}" '
            f'font-size="12" font-weight="600" fill="{C["ink"]}" '
            f'font-family="IBM Plex Mono">{pct:.0f}%</text>'
        )
    return (
        f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" '
        f'aria-label="Average occupancy by ward">{out}</svg>'
    )


def ed_monthly_chart(df: pd.DataFrame) -> str:
    """Monthly ED presentations (bars) with average wait time (line)."""
    w, h = 920, 300
    pad_l, pad_r, pad_t, pad_b = 48, 48, 20, 40
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b
    n = len(df)

    pres = df["presentations"].to_numpy()
    wait = df["avg_wait_minutes"].to_numpy()
    p_max = (pres.max() // 1000 + 1) * 1000
    wt_max = 60

    band = plot_w / n
    bar_w = band * 0.6

    out = ""
    # Left axis (presentations).
    for v in range(0, int(p_max) + 1, 1000):
        gy = pad_t + plot_h * (1 - v / p_max)
        out += (
            f'<line x1="{pad_l}" y1="{gy:.1f}" x2="{w - pad_r}" y2="{gy:.1f}" '
            f'stroke="{C["grid"]}" stroke-width="1"/>'
        )
        out += (
            f'<text x="{pad_l - 8}" y="{gy + 4:.1f}" text-anchor="end" font-size="10" '
            f'fill="{C["muted"]}" font-family="IBM Plex Mono">{v // 1000}k</text>'
        )

    # Bars.
    for i in range(n):
        bx = pad_l + band * i + (band - bar_w) / 2
        bh = plot_h * pres[i] / p_max
        by = pad_t + plot_h - bh
        out += (
            f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" '
            f'rx="2" fill="{C["teal"]}" opacity="0.85"/>'
        )

    # Wait-time line (right axis).
    def wy(v): return pad_t + plot_h * (1 - v / wt_max)
    pts = " ".join(
        f"{pad_l + band * i + band / 2:.1f},{wy(wait[i]):.1f}" for i in range(n)
    )
    out += f'<polyline points="{pts}" fill="none" stroke="{C["red"]}" stroke-width="2"/>'
    for i in range(n):
        cx = pad_l + band * i + band / 2
        out += f'<circle cx="{cx:.1f}" cy="{wy(wait[i]):.1f}" r="2.4" fill="{C["red"]}"/>'

    # Right axis labels (wait minutes).
    for v in [0, 20, 40, 60]:
        out += (
            f'<text x="{w - pad_r + 8}" y="{wy(v) + 4:.1f}" font-size="10" '
            f'fill="{C["red"]}" font-family="IBM Plex Mono">{v}m</text>'
        )

    # X labels every 3 months.
    for i in range(n):
        if i % 3 == 0:
            cx = pad_l + band * i + band / 2
            lbl = pd.to_datetime(df["month"].iloc[i] + "-01").strftime("%b %y")
            out += (
                f'<text x="{cx:.1f}" y="{h - 12}" text-anchor="middle" font-size="10" '
                f'fill="{C["muted"]}" font-family="IBM Plex Mono">{lbl}</text>'
            )
    return (
        f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" '
        f'aria-label="Monthly ED presentations and wait times">{out}</svg>'
    )


def triage_bars(row: pd.Series) -> str:
    """Total presentations by triage category."""
    w, h = 440, 250
    pad_l, pad_r, pad_t, pad_b = 132, 56, 12, 12
    plot_w = w - pad_l - pad_r
    cats = [
        ("Cat 1 - Resuscitation", row["cat_1"]),
        ("Cat 2 - Emergency", row["cat_2"]),
        ("Cat 3 - Urgent", row["cat_3"]),
        ("Cat 4 - Semi-urgent", row["cat_4"]),
        ("Cat 5 - Non-urgent", row["cat_5"]),
    ]
    vmax = max(v for _, v in cats)
    n = len(cats)
    band = (h - pad_t - pad_b) / n
    bar_h = band * 0.56
    shades = [C["red"], C["amber"], C["teal"], C["teal_dark"], C["muted"]]

    out = ""
    for i, (label, val) in enumerate(cats):
        cy = pad_t + band * i + (band - bar_h) / 2
        bw = plot_w * val / vmax
        out += (
            f'<rect x="{pad_l}" y="{cy:.1f}" width="{bw:.1f}" height="{bar_h:.1f}" '
            f'rx="3" fill="{shades[i]}"/>'
        )
        out += (
            f'<text x="{pad_l - 10}" y="{cy + bar_h / 2 + 4:.1f}" text-anchor="end" '
            f'font-size="11" fill="{C["ink"]}" font-family="IBM Plex Sans">{label}</text>'
        )
        out += (
            f'<text x="{pad_l + bw + 6:.1f}" y="{cy + bar_h / 2 + 4:.1f}" font-size="11" '
            f'fill="{C["ink"]}" font-family="IBM Plex Mono">{val:,}</text>'
        )
    return (
        f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" '
        f'aria-label="Presentations by triage category">{out}</svg>'
    )


def kpi_card(value, label, sub="", accent=None):
    accent = accent or C["teal"]
    sub_html = f'<div class="kpi-sub">{sub}</div>' if sub else ""
    return (
        f'<div class="kpi"><div class="kpi-bar" style="background:{accent}"></div>'
        f'<div class="kpi-value">{value}</div>'
        f'<div class="kpi-label">{label}</div>{sub_html}</div>'
    )


# ---------------------------------------------------------------------------
# Page assembly
# ---------------------------------------------------------------------------
def build():
    data = analysis.get_all_data()
    k = analysis.headline_kpis(data)
    wc = data["winter_comparison"]
    winter = wc[wc["season"].str.startswith("Winter")].iloc[0]
    rest = wc[wc["season"].str.startswith("Rest")].iloc[0]

    kpis = "".join(
        [
            kpi_card(f'{k["avg_occupancy_pct"]:.0f}%', "Average occupancy", "across all wards", C["teal"]),
            kpi_card(f'{k["peak_occupancy_pct"]:.0f}%', "Peak occupancy", "busiest single day", C["amber"]),
            kpi_card(f'{k["days_over_95"]}', "Days above 95%", "escalation territory", C["red"]),
            kpi_card(f'{k["avg_daily_presentations"]:.0f}', "ED presentations / day", "two-year average", C["teal"]),
            kpi_card(f'{k["avg_wait_minutes"]:.0f}m', "Average ED wait", "time to be seen", C["amber"]),
            kpi_card(f'{k["avg_seen_within_benchmark"]:.0f}%', "Seen within benchmark", "NSW triage targets", C["green"]),
        ]
    )

    delta_pres = winter["avg_daily_presentations"] - rest["avg_daily_presentations"]
    delta_wait = winter["avg_wait_minutes"] - rest["avg_wait_minutes"]

    html = f"""<!doctype html>
<html lang="en-AU">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hospital Capacity and Patient Flow Dashboard</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<style>
  :root {{
    --ink:{C['ink']}; --page:{C['page']}; --panel:{C['panel']}; --teal:{C['teal']};
    --teal-dark:{C['teal_dark']}; --green:{C['green']}; --amber:{C['amber']};
    --red:{C['red']}; --grid:{C['grid']}; --muted:{C['muted']};
  }}
  * {{ box-sizing:border-box; }}
  body {{
    margin:0; background:var(--page); color:var(--ink);
    font-family:"IBM Plex Sans",system-ui,sans-serif; line-height:1.5;
    -webkit-font-smoothing:antialiased;
  }}
  .wrap {{ max-width:1040px; margin:0 auto; padding:32px 24px 56px; }}
  header.top {{
    border-left:5px solid var(--teal); padding:4px 0 4px 18px; margin-bottom:24px;
  }}
  .eyebrow {{
    font-family:"IBM Plex Mono",monospace; font-size:12px; letter-spacing:.14em;
    text-transform:uppercase; color:var(--teal-dark); margin:0 0 6px;
  }}
  h1 {{ font-size:26px; font-weight:700; margin:0 0 6px; letter-spacing:-0.01em; }}
  .period {{ font-family:"IBM Plex Mono",monospace; font-size:13px; color:var(--muted); }}
  .kpis {{ display:grid; grid-template-columns:repeat(6,1fr); gap:12px; margin:0 0 28px; }}
  .kpi {{
    background:var(--panel); border-radius:10px; padding:16px 14px 14px;
    position:relative; overflow:hidden; box-shadow:0 1px 2px rgba(12,39,51,.06);
  }}
  .kpi-bar {{ position:absolute; top:0; left:0; width:100%; height:3px; }}
  .kpi-value {{ font-family:"IBM Plex Mono",monospace; font-size:26px; font-weight:600; line-height:1; }}
  .kpi-label {{ font-size:12px; font-weight:600; margin-top:8px; }}
  .kpi-sub {{ font-size:11px; color:var(--muted); margin-top:2px; }}
  .panel {{
    background:var(--panel); border-radius:12px; padding:20px 22px;
    box-shadow:0 1px 2px rgba(12,39,51,.06); margin-bottom:18px;
  }}
  .panel h2 {{ font-size:15px; font-weight:600; margin:0 0 2px; }}
  .panel .note {{ font-size:13px; color:var(--muted); margin:0 0 14px; max-width:62ch; }}
  .row {{ display:grid; grid-template-columns:1fr 1fr; gap:18px; }}
  .legend {{ font-family:"IBM Plex Mono",monospace; font-size:11px; color:var(--muted); display:flex; gap:16px; flex-wrap:wrap; margin-top:10px; }}
  .legend span {{ display:inline-flex; align-items:center; gap:6px; }}
  .dot {{ width:10px; height:10px; border-radius:2px; display:inline-block; }}
  .compare {{ display:grid; grid-template-columns:1fr 1fr; gap:14px; }}
  .compare .cell {{ background:var(--page); border-radius:8px; padding:14px; }}
  .compare .cell.winter {{ background:rgba(14,124,139,.10); }}
  .compare h3 {{ font-family:"IBM Plex Mono",monospace; font-size:12px; text-transform:uppercase; letter-spacing:.08em; margin:0 0 10px; color:var(--teal-dark); }}
  .stat {{ display:flex; justify-content:space-between; font-size:13px; padding:4px 0; border-bottom:1px solid var(--grid); }}
  .stat:last-child {{ border-bottom:none; }}
  .stat b {{ font-family:"IBM Plex Mono",monospace; font-weight:600; }}
  .takeaway {{ font-size:13px; color:var(--ink); background:rgba(226,160,48,.12); border-left:3px solid var(--amber); padding:10px 14px; border-radius:0 8px 8px 0; margin-top:14px; }}
  footer {{ font-size:12px; color:var(--muted); margin-top:28px; border-top:1px solid var(--grid); padding-top:14px; }}
  footer code {{ font-family:"IBM Plex Mono",monospace; }}
  @media (max-width:860px) {{
    .kpis {{ grid-template-columns:repeat(2,1fr); }}
    .row, .compare {{ grid-template-columns:1fr; }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <header class="top">
    <p class="eyebrow">NSW District Hospital · Operational dashboard</p>
    <h1>Hospital Capacity &amp; Patient Flow</h1>
    <p class="period">{k['period_start']} &ndash; {k['period_end']} · synthetic data</p>
  </header>

  <section class="kpis">{kpis}</section>

  <section class="panel">
    <h2>Hospital occupancy over time</h2>
    <p class="note">Seven-day rolling occupancy across all wards. The 85% line marks
       safe occupancy; sustained operation above 95% signals capacity escalation.
       Shaded periods are the winter months (June to August).</p>
    {hero_line(data['daily_occupancy'])}
    <div class="legend">
      <span><i class="dot" style="background:var(--teal)"></i>Occupancy (7-day average)</span>
      <span><i class="dot" style="background:var(--amber)"></i>85% safe threshold</span>
      <span><i class="dot" style="background:var(--red)"></i>95% escalation</span>
    </div>
    <p class="takeaway">Occupancy climbs every winter and pushed above 95% on
       {k['days_over_95']} days over the two years, almost all of them in the June to August surge.</p>
  </section>

  <div class="row">
    <section class="panel">
      <h2>Average occupancy by ward</h2>
      <p class="note">Coloured by status: green is safe, amber is watch, red is escalation.</p>
      {ward_bars(data['occupancy_by_ward'])}
    </section>
    <section class="panel">
      <h2>Presentations by triage category</h2>
      <p class="note">Most ED demand sits in categories 3 and 4, the urgent and
         semi-urgent cases that drive everyday workload.</p>
      {triage_bars(data['triage_mix'].iloc[0])}
    </section>
  </div>

  <section class="panel">
    <h2>ED demand and wait times by month</h2>
    <p class="note">Bars show monthly presentations; the red line is the average
       time to be seen. Waits track demand and peak with the winter caseload.</p>
    {ed_monthly_chart(data['ed_monthly'])}
    <div class="legend">
      <span><i class="dot" style="background:var(--teal)"></i>Presentations</span>
      <span><i class="dot" style="background:var(--red)"></i>Average wait (minutes)</span>
    </div>
  </section>

  <section class="panel">
    <h2>Winter pressure</h2>
    <p class="note">Comparing the June to August surge against the rest of the year.</p>
    <div class="compare">
      <div class="cell winter">
        <h3>Winter (Jun&ndash;Aug)</h3>
        <div class="stat"><span>Presentations / day</span><b>{winter['avg_daily_presentations']:.0f}</b></div>
        <div class="stat"><span>Average wait</span><b>{winter['avg_wait_minutes']:.0f} min</b></div>
        <div class="stat"><span>Seen within benchmark</span><b>{winter['seen_within_benchmark_pct']:.0f}%</b></div>
      </div>
      <div class="cell">
        <h3>Rest of year</h3>
        <div class="stat"><span>Presentations / day</span><b>{rest['avg_daily_presentations']:.0f}</b></div>
        <div class="stat"><span>Average wait</span><b>{rest['avg_wait_minutes']:.0f} min</b></div>
        <div class="stat"><span>Seen within benchmark</span><b>{rest['seen_within_benchmark_pct']:.0f}%</b></div>
      </div>
    </div>
    <p class="takeaway">Winter brings about {delta_pres:.0f} extra presentations a day and
       adds roughly {delta_wait:.0f} minutes to the average wait, dragging benchmark
       performance down by {rest['seen_within_benchmark_pct'] - winter['seen_within_benchmark_pct']:.0f} points.</p>
  </section>

  <footer>
    Built with Python, pandas and SQL. All figures are simulated for portfolio use and do
    not represent any real patient, ward or facility. Source data generated by
    <code>data/generate_data.py</code>, cleaned and loaded via <code>src/etl.py</code>,
    analysed in <code>src/analysis.py</code>.
  </footer>
</div>
</body>
</html>"""

    with open(OUT_PATH, "w") as f:
        f.write(html)
    print(f"Wrote {OUT_PATH} ({len(html):,} bytes)")


if __name__ == "__main__":
    build()
