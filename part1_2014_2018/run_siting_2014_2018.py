"""Step 4: cooling-center siting with the 2014-2018 Part 1 transfer predictions.

Reuses src/heatla/siting.py unchanged: same 153 LA County regional cooling centers,
haversine coverage from ZIP centroids, exact maximal covering problem (PuLP/CBC).
Radius 2 miles, budgets K = 5, 10, 20, 40.

Plans are chosen with five kinds of weights and ALWAYS scored on the real UCLA
2014-2018 level-4 excess_er_number (never on predictions):
  model_poisson / model_random_forest : predicted rate x population / 10,000
  label        : real 2014-2018 excess_er_number (best case, perfect information)
  population   : ZIP population
  disadvantaged: population of ZIPs with CalEnviroScreen 4.0 percentile >= 75 (others 0)
  random       : mean over 100 random K-subsets of the centers (seed 42)
Writes only to part1_2014_2018/siting/.
"""
import json
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from heatla import siting as S  # noqa: E402

OUT = ROOT / "part1_2014_2018/siting"
RADIUS, BUDGETS, N_RANDOM, SEED = 2.0, [5, 10, 20, 40], 100, 42


def demand() -> pd.DataFrame:
    sw = pd.read_csv(ROOT / "part1_2014_2018/statewide_2014_2018_level4.csv", dtype={"zip": str})
    pr = pd.read_csv(ROOT / "part1_2014_2018/predictions_la_transfer.csv", dtype={"zip": str})
    cent = pd.read_csv(ROOT / S.BASE_PATH, dtype={"zip": str})[["zip", "lat", "lon"]]
    la = sw[sw.county == "Los Angeles"][["zip", "population", "excess_er_number", "ces4_percentile"]]
    df = (la.merge(cent, on="zip", validate="1:1")
            .merge(pr[["zip", "pred_rate_poisson", "pred_rate_random_forest"]], on="zip", validate="1:1"))
    assert len(df) == 287 and df[["lat", "lon"]].notna().all().all()
    pop = df.population.to_numpy(float)
    df["w_model_poisson"] = np.clip(df.pred_rate_poisson, 0, None) * pop / 1e4
    df["w_model_random_forest"] = np.clip(df.pred_rate_random_forest, 0, None) * pop / 1e4
    df["w_label"] = df.excess_er_number.astype(float)
    df["w_population"] = pop
    df["disadvantaged"] = df.ces4_percentile.ge(75)  # missing CES -> not disadvantaged
    df["w_disadvantaged"] = np.where(df.disadvantaged, pop, 0.0)
    return df.sort_values("zip").reset_index(drop=True)


def score(df, covered) -> dict:
    burden, pop = df.excess_er_number.to_numpy(float), df.population.to_numpy(float)
    dis = df.disadvantaged.to_numpy()
    return {"burden_covered_pct": 100 * burden[covered].sum() / burden.sum(),
            "population_covered_pct": 100 * pop[covered].sum() / pop.sum(),
            "disadvantaged_covered_pct": 100 * pop[covered & dis].sum() / pop[dis].sum(),
            "zips_covered": int(covered.sum())}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df, sites = demand(), S.load_sites()
    assert len(sites) == 153
    cover = S.coverage_matrix(df, sites, RADIUS)
    rng = np.random.default_rng(SEED)
    rows, plans = [], []
    ceiling = score(df, cover.any(axis=1))
    for k in BUDGETS:
        for method in ("model_poisson", "model_random_forest", "label", "population", "disadvantaged"):
            chosen = S.exact(cover, df[f"w_{method}"].to_numpy(float), k)
            covered = cover[:, chosen].any(axis=1)
            rows.append({"k": k, "method": method, **score(df, covered)})
            for rank, s in enumerate(chosen, 1):
                zc = cover[:, s]
                plans.append({"k": k, "method": method, "site": sites.iloc[s]["site"],
                              "lat": sites.iloc[s]["lat"], "lon": sites.iloc[s]["lon"],
                              "zips_within_2mi": int(zc.sum()),
                              "burden_within_2mi": float(df.excess_er_number[zc].sum())})
        draws = [score(df, cover[:, rng.choice(len(sites), size=k, replace=False)].any(axis=1))
                 for _ in range(N_RANDOM)]
        rows.append({"k": k, "method": "random_mean_100", **pd.DataFrame(draws).mean().to_dict()})
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "siting_results.csv", index=False)
    pd.DataFrame(plans).to_csv(OUT / "selected_sites.csv", index=False)
    meta = {"radius_mi": RADIUS, "budgets": BUDGETS, "n_zips": len(df), "n_sites": len(sites),
            "n_disadvantaged_zips": int(df.disadvantaged.sum()),
            "n_zips_missing_ces": int(df.ces4_percentile.isna().sum()),
            "ceiling_all_153_centers": ceiling, "random_seed": SEED, "n_random": N_RANDOM,
            "scored_on": "real UCLA 2014-2018 level-4 excess_er_number"}
    (OUT / "siting_meta.json").write_text(json.dumps(meta, indent=2, default=float))
    with pd.option_context("display.width", 200):
        print(res.round(1).to_string(index=False))
    print(json.dumps(meta, indent=2, default=float))


if __name__ == "__main__":
    main()
