"""Reproduce Part 2, Setup 4 from the included LA model inputs."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

# Match the original experiment's single-threaded numerical setup.
for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import PoissonRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent
MODELS = ("poisson", "random_forest", "gradient_boosting")


def build_model(name, settings):
    parameters = settings["models"][name]
    steps = [("impute", SimpleImputer(strategy="median"))]
    if name == "poisson":
        steps.extend([("scale", StandardScaler()), ("model", PoissonRegressor(**parameters))])
    elif name == "random_forest":
        steps.append(("model", RandomForestRegressor(**parameters)))
    else:
        steps.append(("model", GradientBoostingRegressor(**parameters)))
    return Pipeline(steps)


def score_counts(actual, predicted, zips):
    result = {
        "n": len(actual), "r2": r2_score(actual, predicted),
        "rmse": np.sqrt(mean_squared_error(actual, predicted)), "mae": mean_absolute_error(actual, predicted),
        "spearman": pd.Series(actual).rank().corr(pd.Series(predicted).rank()),
    }
    for percentile in (10, 20):
        k = max(1, round(len(actual) * percentile / 100))
        observed = np.lexsort((zips, -actual))[:k]
        estimated = np.lexsort((zips, -predicted))[:k]
        recovered = len(set(observed) & set(estimated))
        result[f"top{percentile}_recall"] = recovered / k
        if percentile == 10:
            result["top10_n_recovered"], result["top10_k"] = recovered, k
    return result


def verify_reference(metrics, predictions):
    expected_metrics = pd.read_csv(ROOT / "reference/metrics.csv").sort_values(["model", "features"]).reset_index(drop=True)
    expected_oof = pd.read_csv(ROOT / "reference/predictions_oof.csv", dtype={"zip": str}).sort_values("zip").reset_index(drop=True)
    pd.testing.assert_frame_equal(
        metrics[expected_metrics.columns], expected_metrics, check_dtype=False, rtol=1e-9, atol=1e-9,
    )
    pd.testing.assert_frame_equal(
        predictions[expected_oof.columns], expected_oof, check_dtype=False, rtol=1e-9, atol=1e-9,
    )
    print("Verified against the saved Setup 4 metrics and all six ZIP-level prediction series.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "reproduced")
    parser.add_argument("--verify-reference", action="store_true")
    args = parser.parse_args()

    settings = json.loads((ROOT / "setup4_config.json").read_text(encoding="utf-8"))
    frames = {
        name: pd.read_csv(ROOT / f"data/la_{name}.csv", dtype={"zip": str}).sort_values("zip").reset_index(drop=True)
        for name in ("base", "augmented")
    }
    base, augmented = frames["base"], frames["augmented"]
    pd.testing.assert_frame_equal(base, augmented[base.columns])
    assert len(base) == 287 and base.zip.is_unique
    assert base.years.eq(settings["ucla_period"]).all() and base.chs_level.eq(settings["heat_level"]).all()
    assert base.groupby("group").size().sort_index().tolist() == settings["fold_sizes"]

    groups, zips = base.group.to_numpy(), base.zip.to_numpy()
    population = base.population.to_numpy(float)
    rate = base.excess_er_rate_per_10k.to_numpy(float)
    count = base.excess_er_number.to_numpy(float)
    assert np.isfinite(np.column_stack([population, rate, count])).all()
    assert (population > 0).all() and (rate >= 0).all() and (count >= 0).all()
    predictions = base[["zip", "group", "population"]].copy()
    predictions["y_count"], predictions["y_rate"] = count, rate
    rows = []
    for name, frame in frames.items():
        x = frame[settings["features"][name]]
        for model_name in MODELS:
            oof = np.full(len(base), np.nan)
            visits = np.zeros(len(base), dtype=int)
            for fold in np.unique(groups):
                train, test = groups != fold, groups == fold
                assert x.loc[train].notna().any(axis=0).all()
                model = build_model(model_name, settings)
                model.fit(x.loc[train], rate[train], model__sample_weight=population[train])
                oof[test] = model.predict(x.loc[test])
                visits[test] += 1
            assert (visits == 1).all() and np.isfinite(oof).all()
            count_oof = oof * population / 10000
            predictions[f"pred_rate_{model_name}_{name}"] = oof
            predictions[f"pred_count_{model_name}_{name}"] = count_oof
            rows.append({"model": model_name, "features": name, **score_counts(count, count_oof, zips)})
    summary = pd.DataFrame(rows).sort_values(["model", "features"]).reset_index(drop=True)
    if args.verify_reference:
        verify_reference(summary, predictions)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    summary.to_csv(args.output_dir / "metrics.csv", index=False)
    predictions.to_csv(args.output_dir / "predictions_oof.csv", index=False)
    print(summary[["model", "features", "mae", "r2", "top10_n_recovered", "top10_k"]].to_string(index=False))


if __name__ == "__main__":
    main()
