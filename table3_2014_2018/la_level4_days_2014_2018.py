"""Within-LA comparison (Section 4.5, Setup 2 style) on the level-4-days target, 2014-2018.

Same ZIPs, folds, features, models and scoring as analysis_final/la_label_2014_2018.py
(base vs augmented, 5 LA spatial folds, rate per 10,000, Poisson population-weighted).
Only the target changes: UCLA 2014-2018 level-4 rate minus level-3 rate, the burden
added on level-4 days. Also run on ZIPs with at least 1,000 residents.

Writes table3_2014_2018/la_level4_days_2014_2018.csv.
"""
from pathlib import Path
import sys
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "analysis_final"))
import la_interpret as li  # noqa: E402

df = pd.read_csv(ROOT / "analysis_final/inputs/la_augmented_acs2018.csv", dtype={"zip": str})
df["zip"] = df["zip"].str.zfill(5)
raw = pd.read_csv(ROOT / "data/raw/ucla_excess_er_zip.csv")
raw = raw[(raw.NumRate == "Rate") & (raw.Years == "2014-2018") & raw.categry.isin([3, 4])]
raw["zip"] = raw["zip"].astype(str).str.zfill(5)
lab = raw.pivot_table(index="zip", columns="categry", values="excs_ER")
df = df.merge(lab, left_on="zip", right_index=True, how="left")
assert df[[3, 4]].notna().all().all()
df["l4_days"] = df[4] - df[3]
assert (df.l4_days >= 0).all()
print(f"n={len(df)}  L4-days mean={df.l4_days.mean():.2f}  SD={df.l4_days.std():.2f}")

rows = []
for subset, d0 in [("all 287", df), ("pop>=1000", df[df.population >= 1000].reset_index(drop=True))]:
    for target, col in [("level 4 (published)", 4), ("level-4 days (L4-L3)", "l4_days")]:
        d = d0.copy()
        d[li.TARGET] = d[col]
        y = d[li.TARGET].to_numpy(float)
        for fs, feats in [("base", li.BASE), ("augmented", li.AUG)]:
            for name in ["poisson", "random_forest", "gradient_boosting"]:
                p, _ = li.cv_run(d, feats, "fixed", name)
                rows.append({"subset": subset, "n": len(d), "target": target, "features": fs,
                             "model": name, **li.scores(y, p)})
out = pd.DataFrame(rows)
out.to_csv(HERE / "la_level4_days_2014_2018.csv", index=False)
pd.set_option("display.width", 200)
print(out.round(3).to_string(index=False))
