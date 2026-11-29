# Capstone Project I - Mutual Fund Analytics

Analysis of Indian mutual-fund data: fund master, NAV history, plus live NAVs from [mfapi.in](https://www.mfapi.in/).

## Project structure

```
mutual-fund-analytics/
├── data/
│   ├── raw/            <- put the 10 provided CSVs here (live API pulls land here too)
│   └── processed/      <- cleaned / derived data
├── notebooks/          <- Jupyter analysis
├── sql/                <- SQL schema & queries
├── dashboard/          <- dashboard code
├── reports/            <- data-quality summary, logs, final report
├── data_ingestion.py   <- Day 1: load, profile, explore, validate
├── live_nav_fetch.py   <- Day 1: live NAV from mfapi.in
└── requirements.txt
```

## Setup

```bash
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell:  .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Day 1 - run order

| Step | Command | Output |
|---|---|---|
| 1. Copy the 10 CSVs into `data/raw/` | - | - |
| 2. Load, profile, explore, validate | `python data_ingestion.py` | `reports/day1_data_quality_summary.md`, `reports/day1_ingestion_log.txt`, `data/processed/day1_*.csv` |
| 3-4. Live NAV (HDFC + 5 schemes) | `python live_nav_fetch.py` | `data/raw/live_nav_<code>.csv`, `live_nav_all.csv`, `live_nav_meta.csv`, `api_json/` |

Useful options:

```bash
python data_ingestion.py --master-file fund_master.csv --nav-file nav_history.csv   # if auto-detect picks the wrong file
python live_nav_fetch.py --codes 125497                                              # Task 3 only
python live_nav_fetch.py --search "hdfc large cap direct"                            # verify / find an AMFI code
```

`live_nav_fetch.py` prints the scheme name the API returns for each code and warns if it does not
look like the expected fund house / large-cap fund - check those lines before trusting a code.

## Git

```bash
git init
git add .
git commit -m "Initial project structure"
git branch -M main
git remote add origin https://github.com/<your-username>/mutual-fund-analytics.git
git push -u origin main

# ... after running the Day 1 scripts:
git add .
git commit -m "Day 1: Data ingestion complete"
git push
```

`data/raw/*` and `data/processed/*` are git-ignored (folders are kept via `.gitkeep`). Remove those
lines from `.gitignore` if your course requires the CSVs in the repo. Reports are committed.
