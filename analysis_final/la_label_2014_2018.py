"""Robustness check: within-LA Table 8 setup with the UCLA 2014-2018 label.

Same ZIPs, folds, features and models as la_interpret.py (base vs augmented,
5 LA spatial folds, level 4 rate per 10k). Only the target changes from the
2008-2018 published rate to the 2014-2018 ("Last Five Years") published rate.
"""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parent))
import la_interpret as li

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

df = pd.read_csv(HERE / "inputs" / "la_augmented_acs2018.csv", dtype={"zip": str})
df["zip"] = df["zip"].str.zfill(5)
raw = pd.read_csv(ROOT / "data/raw/ucla_excess_er_zip.csv")
raw = raw[(raw.NumRate == "Rate") & (raw.categry == 4)]
raw["zip"] = raw["zip"].astype(str).str.zfill(5)
lab = raw.pivot_table(index="zip", columns="Years", values="excs_ER")

df = df.merge(lab, left_on="zip", right_index=True, how="left")
chk = np.abs(df["2008-2018"] - df[li.TARGET]).max()
print(f"n={len(df)}  missing 2014-18={df['2014-2018'].isna().sum()}  "
      f"max |input target - raw 2008-18 L4 rate| = {chk:.3g}")
print(f"label agreement L4: spearman={spearmanr(df['2008-2018'], df['2014-2018']).statistic:.3f}  "
      f"pearson={np.corrcoef(df['2008-2018'], df['2014-2018'])[0,1]:.3f}  "
      f"mean 08-18={df['2008-2018'].mean():.2f}  mean 14-18={df['2014-2018'].mean():.2f}")

# 90095 (pop 1) and 90073 (pop 8) have 2014-2018 L4 rates of 53.4 and 100.9,
# which dominate unweighted R2/RMSE. Also run on population >= 1,000, the same
# cut as the population sensitivity in la_interpret.py.
rows = []
for subset, base_df in [("all 287", df), ("pop>=1000", df[df.population >= 1000].reset_index(drop=True))]:
  for label in ["2008-2018", "2014-2018"]:
    d = base_df.copy()
    d[li.TARGET] = d[label]
    y = d[li.TARGET].to_numpy(float)
    for fs, feats in [("base", li.BASE), ("augmented", li.AUG)]:
        for name in ["poisson", "random_forest", "gradient_boosting"]:
            p, _ = li.cv_run(d, feats, "fixed", name)
            rows.append({"subset": subset, "n": len(d), "label": label, "features": fs,
                         "model": name, **li.scores(y, p)})
out = pd.DataFrame(rows)
out.to_csv(HERE / "results" / "la_label_2014_2018.csv", index=False)
pd.set_option("display.width", 200)
print(out.round(3).to_string(index=False))
