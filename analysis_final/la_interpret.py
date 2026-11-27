"""Final-report analyses on the within-LA design (Table 8 setup).

1. Reproduce Table 8 (base vs augmented, 5 LA spatial folds, published level 4).
2. Add Lasso (standardized features + squares + pairwise interactions), alpha tuned
   by GroupKFold inside the training folds only.
3. Nested spatial tuning of Poisson / RF / GBM hyperparameters (inner GroupKFold).
4. Sensitivity: drop ZIPs with population < 1,000.
5. Permutation feature importance on held-out folds (30 repeats).
6. Out-of-fold SHAP values (TreeExplainer for RF/GBM, LinearExplainer on the
   Poisson log-link scale) + local explanations for consistently mispredicted ZIPs.

Run single-threaded for reproducibility:
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 .venv/bin/python analysis_final/la_interpret.py
"""
from __future__ import annotations

import json
import os
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.base import clone
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LassoCV, PoissonRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import GridSearchCV, GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler

warnings.filterwarnings("ignore")
SEED = 42
HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
OUT.mkdir(exist_ok=True)

BASE = ["pm25", "ozone", "asthma_ed_per10k", "cardiovascular_ed_per10k", "poverty_pct",
        "elderly65_pct", "edu_lt_hs_pct", "ling_isol_pct", "unemployment_pct",
        "housing_burden_pct", "pop_density_per_sqmi"]
EXTRA = ["pct_renters", "pct_no_vehicle", "pct_uninsured", "pct_construction"]
AUG = BASE + EXTRA
TARGET = "excess_er_rate_per_10k"
NICE = {"pm25": "PM2.5", "ozone": "Ozone", "asthma_ed_per10k": "Asthma ER rate",
        "cardiovascular_ed_per10k": "Heart-attack ER rate", "poverty_pct": "Poverty",
        "elderly65_pct": "Age 65+", "edu_lt_hs_pct": "Education", "ling_isol_pct":
        "Linguistic isolation", "unemployment_pct": "Unemployment", "housing_burden_pct":
        "Housing burden", "pop_density_per_sqmi": "Population density", "pct_renters":
        "Renter share", "pct_no_vehicle": "No-vehicle households", "pct_uninsured":
        "Uninsured share", "pct_construction": "Construction-worker share"}


def models() -> dict:
    imp = lambda: SimpleImputer(strategy="median")
    return {
        "poisson": Pipeline([("imp", imp()), ("sc", StandardScaler()),
                             ("m", PoissonRegressor(alpha=1.0, max_iter=5000))]),
        "random_forest": Pipeline([("imp", imp()), ("m", RandomForestRegressor(
            n_estimators=500, min_samples_leaf=2, random_state=SEED, n_jobs=1))]),
        "gradient_boosting": Pipeline([("imp", imp()), ("m", GradientBoostingRegressor(
            random_state=SEED))]),
    }


GRIDS = {
    "poisson": {"m__alpha": [0.01, 0.1, 0.3, 1.0, 3.0]},
    "random_forest": {"m__min_samples_leaf": [1, 2, 5, 10], "m__max_features": [1.0, 0.5, 0.33]},
    "gradient_boosting": {"m__learning_rate": [0.03, 0.1], "m__max_depth": [2, 3],
                          "m__n_estimators": [100, 300], "m__subsample": [1.0, 0.8]},
}


def topk(y, p, frac=0.10):
    k = max(1, int(round(frac * len(y))))
    return len(set(np.argsort(y)[-k:]) & set(np.argsort(p)[-k:])) / k


def scores(y, p):
    return {"r2": r2_score(y, p), "mae": mean_absolute_error(y, p),
            "rmse": float(np.sqrt(np.mean((y - p) ** 2))),
            "spearman": spearmanr(y, p).statistic, "top10": topk(y, p)}


def fit(model, name, X, y, w):
    if name == "poisson":
        model.fit(X, y, m__sample_weight=w)
    else:
        model.fit(X, y)
    return model


def lasso_model(inner_groups):
    return Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()),
                     ("poly", PolynomialFeatures(degree=2, include_bias=False)),
                     ("sc2", StandardScaler()),
                     ("m", LassoCV(cv=list(GroupKFold(n_splits=len(np.unique(inner_groups)))
                                           .split(np.zeros(len(inner_groups)), groups=inner_groups)),
                                   n_alphas=60, max_iter=50000, random_state=SEED))])


def cv_run(df, feats, kind="fixed", name="poisson"):
    X, y, w, g = df[feats], df[TARGET].to_numpy(float), df["population"].to_numpy(float), df["group"].to_numpy()
    pred = np.full(len(df), np.nan)
    chosen = []
    for fold in np.unique(g):
        tr, te = g != fold, g == fold
        if kind == "lasso":
            m = lasso_model(g[tr]).fit(X[tr], y[tr])
            chosen.append(float(m.named_steps["m"].alpha_))
        elif kind == "tuned":
            inner = list(GroupKFold(n_splits=len(np.unique(g[tr]))).split(X[tr], y[tr], g[tr]))
            gs = GridSearchCV(models()[name], GRIDS[name], cv=inner,
                              scoring="neg_mean_absolute_error", n_jobs=1)
            if name == "poisson":
                gs.fit(X[tr], y[tr], m__sample_weight=w[tr])
            else:
                gs.fit(X[tr], y[tr])
            m = gs.best_estimator_
            chosen.append({k: (float(v) if isinstance(v, (int, float, np.floating)) else v)
                           for k, v in gs.best_params_.items()})
        else:
            m = fit(clone(models()[name]), name, X[tr], y[tr], w[tr])
        pred[te] = m.predict(X[te])
    return pred, chosen


def main():
    df = pd.read_csv(HERE / "inputs" / "la_augmented_acs2018.csv", dtype={"zip": str})
    df["zip"] = df["zip"].str.zfill(5)
    y = df[TARGET].to_numpy(float)
    res = {"n": len(df), "folds": df.group.value_counts().sort_index().to_dict()}
    oof = df[["zip", "group", "population", "lat", "lon", TARGET]].copy()

    # 1+2+3: fixed, lasso, tuned
    rows = []
    for fs_name, feats in [("base", BASE), ("augmented", AUG)]:
        for name in ["poisson", "random_forest", "gradient_boosting"]:
            p, _ = cv_run(df, feats, "fixed", name)
            oof[f"{name}_{fs_name}"] = p
            rows.append({"features": fs_name, "model": name, "setting": "fixed", **scores(y, p)})
            p, ch = cv_run(df, feats, "tuned", name)
            oof[f"{name}_{fs_name}_tuned"] = p
            rows.append({"features": fs_name, "model": name, "setting": "tuned", "chosen": ch, **scores(y, p)})
            print(fs_name, name, "done", flush=True)
        p, ch = cv_run(df, feats, "lasso")
        oof[f"lasso_{fs_name}"] = p
        rows.append({"features": fs_name, "model": "lasso_quadratic", "setting": "alpha by inner spatial CV",
                     "chosen": ch, **scores(y, p)})
    res["table8_extended"] = rows

    # 4: small-population sensitivity (drop pop < 1000)
    big = df["population"] >= 1000
    sens = []
    for fs_name in ["base", "augmented"]:
        for name in ["poisson", "random_forest", "gradient_boosting"]:
            sens.append({"features": fs_name, "model": name, "n": int(big.sum()),
                         "eval_only_drop": scores(y[big], oof[f"{name}_{fs_name}"].to_numpy()[big]),
                         "refit_without": scores(y[big], cv_run(df[big].reset_index(drop=True),
                                                                BASE if fs_name == "base" else AUG,
                                                                "fixed", name)[0])})
    res["small_pop_sensitivity"] = sens
    res["small_pop_zips"] = df.loc[~big, ["zip", "population"]].to_dict("records")

    # shrinkage diagnostics
    shrink = {}
    for c in [c for c in oof.columns if c.endswith(("_base", "_augmented"))]:
        p = oof[c].to_numpy()
        shrink[c] = {"slope": float(np.polyfit(y, p, 1)[0]), "sd_ratio": float(p.std() / y.std())}
    res["shrinkage"] = shrink

    # 5+6: PFI and OOF SHAP for augmented fixed models
    import shap
    X, w, g = df[AUG], df["population"].to_numpy(float), df["group"].to_numpy()
    rng = np.random.default_rng(SEED)
    pfi = {}
    shap_oof = {}
    for name in ["poisson", "random_forest", "gradient_boosting"]:
        drops_r2 = {f: [] for f in AUG}
        drops_mae = {f: [] for f in AUG}
        sv = np.zeros((len(df), len(AUG)))
        base_vals = np.zeros(len(df))
        for fold in np.unique(g):
            tr, te = g != fold, g == fold
            m = fit(clone(models()[name]), name, X[tr], y[tr], w[tr])
            Xte, yte = X[te].reset_index(drop=True), y[te]
            p0 = m.predict(Xte)
            for f in AUG:
                for _ in range(30):
                    Xp = Xte.copy()
                    Xp[f] = rng.permutation(Xp[f].to_numpy())
                    pp = m.predict(Xp)
                    # weight each fold's change by its size when averaging
                    drops_mae[f].append((mean_absolute_error(yte, pp) - mean_absolute_error(yte, p0), te.sum()))
                    drops_r2[f].append((np.sum((yte - pp) ** 2) - np.sum((yte - p0) ** 2), te.sum()))
            Xtr_t = m[:-1].transform(X[tr])
            Xte_t = m[:-1].transform(X[te])
            if name == "poisson":
                expl = shap.LinearExplainer(m.named_steps["m"], Xtr_t)
            else:
                expl = shap.TreeExplainer(m.named_steps["m"])
            e = expl(Xte_t)
            sv[te] = e.values
            base_vals[te] = np.broadcast_to(e.base_values, (te.sum(),))
        sst = np.sum((y - y.mean()) ** 2)
        pfi[name] = {f: {"mae_increase": float(np.sum([d * n for d, n in drops_mae[f]]) / np.sum([n for _, n in drops_mae[f]])),
                         "r2_drop": float(np.sum([d for d, _ in drops_r2[f]]) / 30 / sst)} for f in AUG}
        shap_oof[name] = sv
        np.save(OUT / f"shap_oof_{name}.npy", sv)
        np.save(OUT / f"shap_base_{name}.npy", base_vals)
        print("pfi/shap", name, flush=True)
    res["pfi"] = pfi
    res["mean_abs_shap"] = {n: dict(zip(AUG, np.abs(v).mean(0).round(4).tolist())) for n, v in shap_oof.items()}

    oof.to_csv(OUT / "la_oof_extended.csv", index=False)
    (OUT / "la_interpret.json").write_text(json.dumps(res, indent=2, default=float))
    print(json.dumps({k: res[k] for k in ["table8_extended"]}, indent=1, default=float)[:6000])


if __name__ == "__main__":
    main()
