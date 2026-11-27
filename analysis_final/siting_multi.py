"""Multi-metric evaluation of cooling-center plans (final report, Section 6).

Each plan is chosen by the maximal covering ILP (PuLP/CBC) with one weight type, then
scored on four metrics it was not necessarily optimized for:
  burden   - share of total published UCLA level-4 excess visits (label x pop / 1e4)
  pop      - share of LA population covered
  dac_pop  - share of population in disadvantaged ZIPs covered
             (disadvantaged = CalEnviroScreen 4.0 percentile >= 75, the SB 535 cut-off,
              applied at ZIP level; ZIPs without a CES percentile count as not disadvantaged)
  zips     - number of ZIPs covered
Weight types: augmented within-LA OOF Poisson prediction, UCLA label, population,
disadvantaged population, random (mean of 100 random K-subsets, seed 42).
Also traces a burden vs disadvantaged-population trade-off with a weighted-sum ILP.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pulp

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
EARTH_MI = 3958.7613
SEED = 42


def haversine(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return EARTH_MI * 2 * np.arcsin(np.sqrt(a))


def solve(cover, w, k):
    n_zip, n_site = cover.shape
    prob = pulp.LpProblem("mclp", pulp.LpMaximize)
    x = [pulp.LpVariable(f"x{s}", cat="Binary") for s in range(n_site)]
    y = [pulp.LpVariable(f"y{z}", cat="Binary") for z in range(n_zip)]
    prob += pulp.lpSum(float(w[z]) * y[z] for z in range(n_zip))
    prob += pulp.lpSum(x) <= k
    for z in range(n_zip):
        idx = np.where(cover[z])[0]
        prob += (y[z] <= pulp.lpSum(x[s] for s in idx)) if len(idx) else (y[z] == 0)
    prob.solve(pulp.PULP_CBC_CMD(msg=False))
    assert pulp.LpStatus[prob.status] == "Optimal"
    return [s for s in range(n_site) if x[s].value() and x[s].value() > 0.5]


def main():
    z = pd.read_csv(HERE / "inputs" / "la_augmented_acs2018.csv", dtype={"zip": str})
    z["zip"] = z["zip"].str.zfill(5)
    oof = pd.read_csv(HERE / "inputs" / "part2_predictions_oof.csv", dtype={"zip": str})
    oof["zip"] = oof["zip"].str.zfill(5)
    z = z.merge(oof[["zip", "pred_poisson_augmented"]], on="zip", how="left")
    assert z["pred_poisson_augmented"].notna().all() and len(z) == 287
    sites = pd.DataFrame(json.loads((HERE / "inputs" / "centers.json").read_text()))

    pop = z["population"].to_numpy(float)
    burden = z["excess_er_rate_per_10k"].to_numpy(float) * pop / 1e4
    dac = (z["ces4_percentile"].fillna(-1).to_numpy(float) >= 75)
    dac_pop = pop * dac
    weights = {
        "Model (augmented Poisson)": np.clip(z["pred_poisson_augmented"].to_numpy(float), 0, None) * pop / 1e4,
        "UCLA label (reference)": burden,
        "Population": pop,
        "Disadvantaged population": dac_pop,
    }
    dist = haversine(z["lat"].to_numpy()[:, None], z["lon"].to_numpy()[:, None],
                     sites["lat"].to_numpy()[None, :], sites["lon"].to_numpy()[None, :])

    def score(covered):
        return {"burden": float(burden[covered].sum() / burden.sum()),
                "pop": float(pop[covered].sum() / pop.sum()),
                "dac_pop": float(dac_pop[covered].sum() / dac_pop.sum()),
                "zips": int(covered.sum())}

    rows, plans = [], {}
    rng = np.random.default_rng(SEED)
    for r in [1, 2, 3, 5]:
        cover = dist <= r
        for k in [5, 10, 20, 40]:
            for name, w in weights.items():
                chosen = solve(cover, w, k)
                rows.append({"radius_mi": r, "k": k, "method": name, **score(cover[:, chosen].any(1))})
                if r == 2 and k == 20:
                    plans[name] = sites.iloc[chosen][["name", "lat", "lon"]].to_dict("records")
            rand = [score(cover[:, rng.choice(len(sites), k, replace=False)].any(1)) for _ in range(100)]
            rows.append({"radius_mi": r, "k": k, "method": "Random (mean of 100)",
                         **{m: float(np.mean([d[m] for d in rand])) for m in ["burden", "pop", "dac_pop", "zips"]}})
        rows.append({"radius_mi": r, "k": None, "method": "Ceiling (all 153 sites)", **score(cover.any(1))})
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "siting_multi.csv", index=False)

    # weighted-sum trade-off between label burden and disadvantaged population, r=2, k=20
    cover = dist <= 2
    front = []
    b_n, d_n = burden / burden.sum(), dac_pop / dac_pop.sum()
    for lam in np.linspace(0, 1, 11):
        chosen = solve(cover, lam * b_n + (1 - lam) * d_n, 20)
        front.append({"lambda_burden": round(float(lam), 1), **score(cover[:, chosen].any(1))})
    pd.DataFrame(front).to_csv(OUT / "siting_tradeoff_r2_k20.csv", index=False)
    (OUT / "siting_plans_r2_k20.json").write_text(json.dumps(plans, indent=1))
    meta = {"dac_zips": int(dac.sum()), "zips_without_ces_percentile": int(z["ces4_percentile"].isna().sum()),
            "dac_pop_share_of_LA": float(dac_pop.sum() / pop.sum()), "total_label_burden": float(burden.sum())}
    (OUT / "siting_meta.json").write_text(json.dumps(meta, indent=1))
    pd.set_option("display.width", 200)
    print(meta)
    print(res[res.radius_mi == 2].round(3).to_string(index=False))
    print(pd.DataFrame(front).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
