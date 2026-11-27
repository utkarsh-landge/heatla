"""Reproduce the R2 / MAE / Spearman / top-10% values of the LA transfer tables
(final report Tables 4, 5 and 6) from the saved Part 1 predictions.

Inputs (committed): results/member1/<variant>/predictions_la_holdout.csv
  ces40_fixed                    main run (Tables 4 and 5)
  ces40_fixed_no_ed              asthma and heart-attack ER rates removed (Table 6)
  ces40_fixed_level_only         level-4-only target (Table 6)
  ces40_fixed_level_only_no_ed   level-4-only target, ER rates removed (Table 6)

Each file holds out-of-sample predictions for the 287 LA ZIPs x 4 heat levels from
models trained on the 1,388 ZIPs outside LA. "all_level" columns come from one model
with heat level as an input; "level_specific" columns from a model trained on one
level only. No model is refitted here.

Run from the repository root:
  .venv/bin/python analysis_final/transfer_metrics_tables_4_6.py
Output: analysis_final/results/transfer_metrics_tables_4_6.csv
"""
import sys
from pathlib import Path

import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import mean_absolute_error, r2_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from heatla.model import top_k_recall  # the same function Part 1 used

VARIANTS = ["ces40_fixed", "ces40_fixed_no_ed", "ces40_fixed_level_only",
            "ces40_fixed_level_only_no_ed"]
MODELS = ["poisson", "random_forest", "gradient_boosting"]


def scores(df, col):
    y, p = df["ucla_label"].to_numpy(float), df[col].to_numpy(float)
    return {"n": len(df), "r2": r2_score(y, p), "mae": mean_absolute_error(y, p),
            "spearman": spearmanr(y, p).statistic, "top10": top_k_recall(y, p, 0.10)}


rows = []
for variant in VARIANTS:
    df = pd.read_csv(ROOT / "results/member1" / variant / "predictions_la_holdout.csv")
    for model in MODELS:
        scopes = [("pooled", df, f"pred_{model}_all_level")]
        scopes += [(f"level {L}", df[df.chs_level == L], f"pred_{model}_all_level") for L in range(1, 5)]
        scopes += [("level 4, level-specific model", df[df.chs_level == 4], f"pred_{model}_level_specific")]
        for scope, part, col in scopes:
            rows.append({"variant": variant, "model": model, "scope": scope, **scores(part, col)})

out = pd.DataFrame(rows)
dest = ROOT / "analysis_final/results/transfer_metrics_tables_4_6.csv"
out.to_csv(dest, index=False)
pd.set_option("display.width", 200)
print(out.round(3).to_string(index=False))
print(f"\nwritten: {dest.relative_to(ROOT)}")
