"""Master script: runs the whole project from raw CSVs to the final report."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STEPS = [
    "scripts/etl_pipeline.py",
    "scripts/compute_metrics.py",
    "scripts/build_dashboard_data.py",
    "scripts/make_data_dictionary.py",
    "scripts/report_builder/analyze.py",
    "scripts/report_builder/build_report.py",
]

for step in STEPS:
    print(f"Running {step} ...")
    result = subprocess.run(
        [sys.executable, str(ROOT / step)],
        cwd=ROOT,
        env={**os.environ, "RAW_DIR": "data/raw"},
    )
    if result.returncode != 0:
        sys.exit(f"STOPPED: {step} failed. Read the error above.")

final = ROOT / "Final_Report.pdf"
if final.exists():
    final.replace(ROOT / "reports" / "Final_Report.pdf")
print("All steps finished.")