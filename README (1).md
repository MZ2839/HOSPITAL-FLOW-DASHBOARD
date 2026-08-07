# Hospital Operations Analytics and Demand Forecasting

An end-to-end analytics pipeline built on two years of simulated hospital operational data. The project generates and cleans the data, models it in a SQLite database, forecasts daily emergency department (ED) presentations, and surfaces the results through dashboards aimed at non-technical staff.

## What it does

- **Data generation and cleaning:** builds two years of realistic hospital operational data and cleans it with pandas.
- **Database modelling:** loads the data into a SQLite database with a proper schema and constraints.
- **Demand forecasting:** predicts daily ED presentations using XGBoost and LightGBM, with a time-based train/test split and leakage-safe lag and rolling features. The best model beat a naive baseline by 17% on mean absolute error (MAE).
- **Dashboards and reporting:** presents the analysis through interactive and static dashboards, framed around real operational questions such as occupancy thresholds, the winter surge, and ED wait-time benchmarks.

## Tech stack

Python, pandas, SQLite, XGBoost, LightGBM, and standard plotting libraries for the dashboards.

## Project structure

```
data/         Data generation and cleaning
database/     SQLite schema and load scripts
src/          Core pipeline and modelling code
dashboard/    Interactive and static dashboards
reports/      Generated reports and outputs
run_pipeline.py   Runs the full pipeline end to end
requirements.txt  Dependencies
```

## How to run

```bash
pip install -r requirements.txt
python run_pipeline.py
```

## Results

- Best forecasting model beat a naive baseline by 17% on MAE.
- Validated with a time-based split to avoid data leakage from future dates.
- Analysis framed around occupancy, the winter surge, and ED wait-time benchmarks so non-technical staff can read it at a glance.

## Notes

The data is simulated, not real patient data. The project is designed to mirror the kind of operational forecasting and reporting a hospital would use in practice.
