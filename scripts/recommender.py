"""Top-3 funds by Sharpe within the risk grade matching an investor's appetite."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MAP = {"Low": ["Low"], "Moderate": ["Moderate", "Moderately High"], "High": ["High", "Very High"]}

def recommend(appetite: str, n: int = 3, exclude_liquid: bool = True) -> pd.DataFrame:
    perf = pd.read_csv(ROOT/"data/processed/clean_performance.csv")
    if appetite not in MAP:
        raise ValueError(f"appetite must be one of {list(MAP)}")
    d = perf[perf.risk_grade.isin(MAP[appetite])]
    if exclude_liquid and appetite != "Low":
        d = d[d.sharpe_ratio <= 3]            # drop liquid-fund Sharpe artefacts
    return d.nlargest(n, "sharpe_ratio")[["scheme_name","risk_grade","sharpe_ratio","return_3yr_pct","expense_ratio_pct"]]

if __name__ == "__main__":
    for a in MAP:
        print(f"\n=== {a} ===\n{recommend(a).to_string(index=False)}")