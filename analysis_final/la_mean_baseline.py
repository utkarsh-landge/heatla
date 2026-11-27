"""Training-fold mean baseline for the within-LA design (Table 8, "Reference" row).

Same 287 ZIPs, 5 LA spatial folds and published level-4 label as la_interpret.py.
For each fold, every held-out ZIP is predicted by the mean label of the other four
folds. Scores use la_interpret.scores (R2, MAE, RMSE). Spearman and top-10% are not
reported in the table, because the prediction is constant within each fold.

Run from the repository root:
  .venv/bin/python analysis_final/la_mean_baseline.py
Output: analysis_final/results/la_mean_baseline.json
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import la_interpret as li  # noqa: E402

df = pd.read_csv(HERE / "inputs" / "la_augmented_acs2018.csv", dtype={"zip": str})
y, g = df[li.TARGET].to_numpy(float), df["group"].to_numpy()
pred = np.empty_like(y)
for fold in np.unique(g):
    pred[g == fold] = y[g != fold].mean()

s = li.scores(y, pred)
out = {"n": len(y), "folds": df.group.value_counts().sort_index().to_dict(),
       "r2": s["r2"], "mae": s["mae"], "rmse": s["rmse"]}
dest = HERE / "results" / "la_mean_baseline.json"
dest.write_text(json.dumps(out, indent=2, default=int))
print(json.dumps(out, indent=2, default=int))
