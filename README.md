# Mutual Fund Analytics Platform – Bluestock Fintech Capstone

End-to-end data project: raw AMFI/mfapi data → cleaned CSVs → SQLite star schema → risk analytics → Power BI dashboard → final report.

## What is inside
| Folder | Content |
|---|---|
| `data/raw` | 10 original CSV files |
| `data/processed` | cleaned CSVs |
| `sql/` | `schema.sql` (12 tables), `queries.sql` (12 queries) |
| `notebooks/` | 01 ingestion, 02 cleaning, 03 EDA, 04 performance, 05 advanced analytics |
| `scripts/` | ETL, metrics, recommender, `run_pipeline.py` |
| `dashboard/` | `bluestock_mf_dashboard.pbix`, `bluestock_mf_dashboard.pdf` |
| `reports/` | `Final_Report.pdf`, `Bluestock_MF_Presentation.pptx` |

## How to set up
```bash
python -m venv ~/venvs/bluestock
source ~/venvs/bluestock/Scripts/activate      # Windows Git Bash
python -m pip install -r requirements.txt
```

## How to run the ETL
```bash
python scripts/run_pipeline.py
```
This cleans the data, builds `data/db/bluestock_mf.db`, computes metrics and rebuilds the report.
(The `.db` file is not committed; it is re-created by the script.)

## How to open the dashboard
Open `dashboard/bluestock_mf_dashboard.pbix` in Power BI Desktop. Published link: Not published (open the .pbix locally).

## Datasets
10 CSVs from AMFI India, mfapi.in and NSE/BSE public data. NAV and transactions are partly simulated (see Limitations in the report).

## Key results
- 40 schemes, 46,000 NAV rows, 32,778 transactions, 12-table database with 0 foreign-key violations.
- Top fund by composite score: Mirae Asset Large Cap.
- Small cap funds had the deepest drawdowns (up to −52.6%).

## Author
Jammalpur Manideep – Data Analyst Intern, Bluestock Fintech. Educational project, not financial advice.