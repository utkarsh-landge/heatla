"""Table 10 with MAE: within-LA Poisson with 2010 population for density (and weights).

Density = population / Gazetteer-2023 land area (as in the main runs, area held fixed).
2010 population from the 2010 Census Gazetteer ZCTA file. ZIPs without a 2010 match keep
missing density (fold-median imputed) and their original 2020 weight."""
import json
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.base import clone
import la_interpret as L

HERE = Path(__file__).resolve().parent
df = pd.read_csv(HERE / "inputs/la_augmented_acs2018.csv", dtype={"zip": str})
df["zip"] = df["zip"].str.zfill(5)
g10 = pd.read_csv(HERE / "inputs/Gaz_zcta_national_2010.txt", sep="\t", dtype={"GEOID": str})
g10.columns = [c.strip() for c in g10.columns]
pop10 = dict(zip(g10.GEOID.str.zfill(5), g10.POP10))
area = df["population"] / df["pop_density_per_sqmi"]          # 2023 land area implied by main table
df["pop10"] = df["zip"].map(pop10)
y = df[L.TARGET].to_numpy(float)

def run(feats, dens, w):
    d = df.copy(); d["pop_density_per_sqmi"] = dens
    X, g = d[feats], d["group"].to_numpy()
    p = np.full(len(d), np.nan)
    for f in np.unique(g):
        tr, te = g != f, g == f
        p[te] = L.fit(clone(L.models()["poisson"]), "poisson", X[tr], y[tr], w[tr]).predict(X[te])
    return {k: round(float(v), 3) for k, v in L.scores(y, p).items()}

dens20 = df["pop_density_per_sqmi"]
dens10 = (df["pop10"] / area).where(df["pop10"] > 0)
w20 = df["population"].to_numpy(float)
w10 = np.where(df["pop10"].fillna(0) > 0, df["pop10"].fillna(0), w20)
out = {"matched_2010": int(df.pop10.notna().sum())}
for name, feats in [("base", L.BASE), ("augmented", L.AUG)]:
    out[name] = {"pop2020": run(feats, dens20, w20), "density2010": run(feats, dens10, w20),
                 "density_and_weights2010": run(feats, dens10, w10)}
(HERE / "results/pop2010_sensitivity.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
