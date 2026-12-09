"""HEATLA Part 1 with UCLA 2014-2018 labels: train outside LA, test on LA.

Mirrors Part 2 Setup 4 (same models, same settings, population-weighted
training, rate target, counts for scoring) so Part 1 and Part 2 are comparable.

Input: ONE statewide CSV, one row per ZIP (heat level 4, years 2014-2018),
with the same column names as Part 2's data/la_base.csv:
  zip, county, excess_er_rate_per_10k, excess_er_number, population,
  the 11 base features, and optionally ces4_percentile.

Usage:
  python train_part1_2014_2018.py --data statewide_2014_2018_level4.csv

Writes to part1_2014_2018/ only. It never touches the 2008-2018 outputs.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import PoissonRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

BASE = ["pm25", "ozone", "asthma_ed_per10k", "cardiovascular_ed_per10k", "poverty_pct",
        "elderly65_pct", "edu_lt_hs_pct", "ling_isol_pct", "unemployment_pct",
        "housing_burden_pct", "pop_density_per_sqmi"]
NO_ER = [f for f in BASE if f not in ("asthma_ed_per10k", "cardiovascular_ed_per10k")]


def build(name):
    steps = [("impute", SimpleImputer(strategy="median"))]
    if name == "poisson":
        steps += [("scale", StandardScaler()), ("model", PoissonRegressor(alpha=1.0, max_iter=5000))]
    elif name == "random_forest":
        steps.append(("model", RandomForestRegressor(n_estimators=500, min_samples_leaf=2, n_jobs=1, random_state=42)))
    else:
        steps.append(("model", GradientBoostingRegressor(loss="squared_error", random_state=42)))
    return Pipeline(steps)


def topk(actual, predicted, zips, k):
    a = set(np.lexsort((zips, -actual))[:k])
    p = set(np.lexsort((zips, -predicted))[:k])
    return len(a & p)


def score(actual, predicted, zips):
    k = max(1, round(len(actual) * 0.10))
    return {
        "n": len(actual),
        "r2": r2_score(actual, predicted),
        "mae": mean_absolute_error(actual, predicted),
        "spearman": pd.Series(actual).rank().corr(pd.Series(predicted).rank()),
        "top10_found": topk(actual, predicted, zips, k),
        "top10_k": k,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("part1_2014_2018"))
    ap.add_argument("--la-name", default="Los Angeles")
    args = ap.parse_args()

    d = pd.read_csv(args.data, dtype={"zip": str}).sort_values("zip").reset_index(drop=True)
    need = ["zip", "county", "excess_er_rate_per_10k", "excess_er_number", "population"] + BASE
    missing = [c for c in need if c not in d.columns]
    assert not missing, f"missing columns: {missing}"
    assert d.zip.is_unique, "expected one row per ZIP (level 4, 2014-2018 only)"
    for col in ("years", "chs_level"):
        if col in d.columns:
            assert d[col].nunique() == 1, f"{col} must have a single value, got {d[col].unique()}"
    # CalEnviroScreen codes missing values as -999: never let them reach the model
    assert not (d[BASE] <= -999).any().any(), "found -999 in features: convert to NaN first"
    assert (d.population > 0).all() and (d.excess_er_rate_per_10k >= 0).all()

    la = d.county.eq(args.la_name).to_numpy()
    tr, te = d[~la], d[la]
    print(f"train ZIPs outside LA: {len(tr)}   test ZIPs in LA: {len(te)}")
    assert len(te) > 0 and len(tr) > 0

    zips = te.zip.to_numpy()
    pop = te.population.to_numpy(float)
    y_rate = te.excess_er_rate_per_10k.to_numpy(float)
    y_count = te.excess_er_number.to_numpy(float)
    w = tr.population.to_numpy(float)

    rows, preds = [], te[["zip", "population"]].copy()
    preds["y_rate"], preds["y_count"] = y_rate, y_count

    def add(label, features, rate_pred):
        count_pred = rate_pred * pop / 10000
        preds[f"pred_rate_{label}"] = rate_pred
        rows.append({"model": label, "features": features, "target": "rate", **score(y_rate, rate_pred, zips)})
        rows.append({"model": label, "features": features, "target": "count", **score(y_count, count_pred, zips)})

    for name in ("poisson", "random_forest", "gradient_boosting"):
        m = build(name)
        m.fit(tr[BASE], tr.excess_er_rate_per_10k, model__sample_weight=w)
        add(name, "base11", m.predict(te[BASE]))

    # Does the model still work without the two ER-rate inputs?
    m = build("poisson")
    m.fit(tr[NO_ER], tr.excess_er_rate_per_10k, model__sample_weight=w)
    add("poisson_no_er_inputs", "base9", m.predict(te[NO_ER]))

    # Baselines: one average rate for every ZIP (so counts follow population only)
    mean_rate = np.average(tr.excess_er_rate_per_10k, weights=w)
    rows.append({"model": "population_only", "features": "none", "target": "count",
                 **score(y_count, mean_rate * pop / 10000, zips)})

    # CalEnviroScreen index as a ranker, on the LA ZIPs that have a percentile
    if "ces4_percentile" in te.columns:
        ok = te.ces4_percentile.notna().to_numpy()
        ces = te.ces4_percentile.to_numpy(float)[ok]
        k = max(1, round(ok.sum() * 0.10))
        for target, actual in (("rate", y_rate[ok]), ("count", y_count[ok])):
            rows.append({"model": "calenviroscreen_index", "features": "index", "target": target, "n": int(ok.sum()),
                         "r2": np.nan, "mae": np.nan,
                         "spearman": pd.Series(actual).rank().corr(pd.Series(ces).rank()),
                         "top10_found": topk(actual, ces, zips[ok], k), "top10_k": k})
        # the Poisson model on the same ZIPs, for a like-for-like comparison
        pr = preds["pred_rate_poisson"].to_numpy()[ok]
        rows.append({"model": "poisson_same_zips_as_ces", "features": "base11", "target": "rate",
                     **score(y_rate[ok], pr, zips[ok])})

    args.out.mkdir(parents=True, exist_ok=True)
    out = pd.DataFrame(rows)
    out.to_csv(args.out / "metrics_part1_transfer.csv", index=False)
    preds.to_csv(args.out / "predictions_la_transfer.csv", index=False)
    with pd.option_context("display.width", 200):
        print(out.round(3).to_string(index=False))
    small = te.population.lt(1000).sum()
    print(f"\nLA ZIPs with fewer than 1,000 residents: {small} (these distort rate metrics)")
    print(f"written to {args.out}/")


if __name__ == "__main__":
    main()
