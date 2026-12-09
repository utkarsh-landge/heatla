"""D: drivers on 2014-2018, same method as the original Part 2 analysis.

Reused unchanged from the repo:
  analysis_final/la_interpret.py      models(), fit(), BASE/AUG, and the permutation-importance loop
                                       (held-out spatial folds, 30 shuffles, MAE increase weighted by fold
                                       size, R2 drop = summed SSE increase / 30 / SST)
  analysis_final/la_interpret_figs.py  Lasso: median impute -> standardize -> squares + pairwise products ->
                                       standardize -> LassoCV (60 alphas, alpha by GroupKFold over the 5 LA
                                       spatial folds), fitted on all 287 ZIPs
Data: Setup 4's 2014-2018 within-LA inputs (la_base.csv / la_augmented.csv, read only), same 5 folds.
Note: like the original Part 2 analysis, Poisson is population-weighted; RF and GBM are unweighted.
"""
import json
import os
import pathlib
import sys

for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(v, "1")
import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LassoCV
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis_final"))
import la_interpret as L  # noqa: E402

SETUP4 = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path.home() / "Downloads/HEATLA_Part2_Setup4_2014-2018/data"
OUT = ROOT / "part1_2014_2018/extra"
SEED = L.SEED


def load():
    df = pd.read_csv(SETUP4 / "la_augmented.csv", dtype={"zip": str})
    base = pd.read_csv(SETUP4 / "la_base.csv", dtype={"zip": str})
    assert len(df) == 287 and set(df.years) == {"2014-2018"} and list(df.zip) == list(base.zip)
    for c in L.BASE + [L.TARGET, "population", "group"]:
        assert np.allclose(df[c].to_numpy(float), base[c].to_numpy(float), equal_nan=True), c
    return df


def lasso(df, feats):
    g = df.group.to_numpy()
    lp = Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()),
                   ("poly", PolynomialFeatures(degree=2, include_bias=False)), ("sc2", StandardScaler()),
                   ("m", LassoCV(cv=list(GroupKFold(n_splits=5).split(df[feats], groups=g)), n_alphas=60,
                                 max_iter=50000, random_state=42))]).fit(df[feats], df[L.TARGET])
    terms = lp.named_steps["poly"].get_feature_names_out([L.NICE[f] for f in feats])
    coef = lp.named_steps["m"].coef_
    main = {L.NICE[f]: round(float(c), 4) for f, c in zip(feats, coef[:len(feats)])}  # first len(feats) terms are linear
    assert list(terms[:len(feats)]) == [L.NICE[f] for f in feats]
    nz = sorted([(t, round(float(c), 3)) for t, c in zip(terms, coef) if abs(c) > 1e-9], key=lambda x: -abs(x[1]))
    return {"alpha": float(lp.named_steps["m"].alpha_), "n_terms": len(terms), "n_nonzero": len(nz),
            "main_effects_per_sd": main, "nonzero_terms": nz}


def pfi(df, feats, rng):
    X, y, w, g = df[feats], df[L.TARGET].to_numpy(float), df.population.to_numpy(float), df.group.to_numpy()
    out = {}
    for name in ["poisson", "random_forest", "gradient_boosting"]:
        dm, dr = {f: [] for f in feats}, {f: [] for f in feats}
        for fold in np.unique(g):
            tr, te = g != fold, g == fold
            m = L.fit(clone(L.models()[name]), name, X[tr], y[tr], w[tr])
            Xte, yte = X[te].reset_index(drop=True), y[te]
            p0 = m.predict(Xte)
            for f in feats:
                for _ in range(30):
                    Xp = Xte.copy()
                    Xp[f] = rng.permutation(Xp[f].to_numpy())
                    pp = m.predict(Xp)
                    dm[f].append((mean_absolute_error(yte, pp) - mean_absolute_error(yte, p0), te.sum()))
                    dr[f].append((np.sum((yte - pp) ** 2) - np.sum((yte - p0) ** 2), te.sum()))
        sst = np.sum((y - y.mean()) ** 2)
        out[name] = {L.NICE[f]: {"mae_increase": float(np.sum([d * n for d, n in dm[f]]) / np.sum([n for _, n in dm[f]])),
                                 "r2_drop": float(np.sum([d for d, _ in dr[f]]) / 30 / sst)} for f in feats}
    return out


def main():
    df = load()
    res = {"data": str(SETUP4), "n": len(df), "folds": df.group.value_counts().sort_index().to_dict(),
           "lasso": {"11_features": lasso(df, L.BASE), "15_features": lasso(df, L.AUG)}}
    rng = np.random.default_rng(SEED)
    res["pfi"] = {"15_features": pfi(df, L.AUG, rng), "11_features": pfi(df, L.BASE, rng)}
    (OUT / "d_drivers_2014_2018.json").write_text(json.dumps(res, indent=1))
    rows = []
    for fs in ("11_features", "15_features"):
        for feat, c in res["lasso"][fs]["main_effects_per_sd"].items():
            rows.append({"feature_set": fs, "feature": feat, "lasso_main_effect_per_sd": c,
                         **{f"pfi_mae_{m}": res["pfi"][fs][m][feat]["mae_increase"] for m in res["pfi"][fs]},
                         **{f"pfi_r2drop_{m}": res["pfi"][fs][m][feat]["r2_drop"] for m in res["pfi"][fs]}})
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "d_drivers_2014_2018.csv", index=False)
    with pd.option_context("display.width", 250):
        print(t.round(3).to_string(index=False))
    for fs in ("11_features", "15_features"):
        l = res["lasso"][fs]
        print(f"\nLasso {fs}: alpha {l['alpha']:.4f}, {l['n_nonzero']} of {l['n_terms']} terms nonzero; top 10:", l["nonzero_terms"][:10])


if __name__ == "__main__":
    main()
