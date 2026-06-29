"""
Run the whole pipeline end to end:

  1. generate the synthetic data
  2. clean it and load it into SQLite
  3. build the static HTML dashboard

Run:  python run_pipeline.py
Then: streamlit run dashboard/app.py   (for the interactive version)
"""

import runpy
import os

HERE = os.path.dirname(os.path.abspath(__file__))

STEPS = [
    ("Generating synthetic data", "data/generate_data.py"),
    ("Cleaning and loading into SQLite", "src/etl.py"),
    ("Building static HTML dashboard", "reports/generate_report.py"),
]

for title, script in STEPS:
    print(f"\n=== {title} ===")
    runpy.run_path(os.path.join(HERE, script), run_name="__main__")

print("\nPipeline complete.")
print("Open reports/dashboard.html in a browser, or run:")
print("  streamlit run dashboard/app.py")
