"""Sensitivity: statewide CV and LA transfer restricted to ZIPs with all CES inputs present.

Same models, features, folds (results/member1/ces40_fixed/fold_assignment_statewide.csv)
and corrected CES 4.0 table as the reported Part 1 runs. Compares the full sample with
the subset of ZIPs that have all ten CES inputs (no ZIP-level imputation of CES)."""
import json
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.base import clone
from sklearn.metrics import r2_score, mean_absolute_error
from scipy.stats import spearmanr
import la_interpret as L

HERE = Path(__file__).resolve().parent
FEAT = ["chs_level", "pm25", "ozone", "asthma_ed_per10k", "cardiovascular_ed_per10k", "poverty_pct",
        "elderly65_pct", "edu_lt_hs_pct", "ling_isol_pct", "unemployment_pct", "housing_burden_pct",
        "pop_density_per_sqmi"]
CES = FEAT[1:-1]
T = "excess_er_rate_per_10k"

df = pd.read_csv(HERE / "inputs/model_table_ca_ces40_fixed.csv")
for c in FEAT + [T, "lat", "lon", "population"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
df = df.dropna(subset=[T, "lat", "lon", "population"]).reset_index(drop=True)
df["zip"] = df["zip"].astype(str).str.replace(r"\.0$", "", regex=True).str.zfill(5)
folds = pd.read_csv(HERE / "inputs/fold_assignment_statewide.csv", dtype={"zip": str})
folds["zip"] = folds["zip"].str.zfill(5)
df = df.merge(folds[["zip", "fold"]], on="zip", how="left")
assert df.fold.notna().all()
complete = df[CES].notna().all(axis=1)

def sc(y, p):
    return {"n": int(len(y)), "r2": round(r2_score(y, p), 3), "mae": round(mean_absolute_error(y, p), 3),
            "rho": round(spearmanr(y, p).statistic, 3), "top10": round(L.topk(y, p), 3)}

def run(d):
    out = {}
    X, y, w, g = d[FEAT], d[T].to_numpy(float), d["population"].to_numpy(float), d["fold"].to_numpy()
    la = (d["county"] == "Los Angeles").to_numpy()
    l4 = (d["chs_level"] == 4).to_numpy()
    for name in ["poisson", "random_forest", "gradient_boosting"]:
        p = np.full(len(d), np.nan)
        for f in np.unique(g):
            tr, te = g != f, g == f
            p[te] = L.fit(clone(L.models()[name]), name, X[tr], y[tr], w[tr]).predict(X[te])
        m = L.fit(clone(L.models()[name]), name, X[~la], y[~la], w[~la])
        pl = m.predict(X[la])
        out[name] = {"cv_pooled": sc(y, p), "cv_L4": sc(y[l4], p[l4]),
                     "la_transfer_L4": sc(y[la & l4], pl[l4[la]])}
    return out

res = {"full": run(df), "complete_ces": run(df[complete].reset_index(drop=True)),
       "zips_full": int(df.zip.nunique()), "zips_complete": int(df[complete].zip.nunique()),
       "la_zips_complete": int(df[complete & (df.county == "Los Angeles")].zip.nunique())}
(HERE / "results/statewide_sensitivity.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
