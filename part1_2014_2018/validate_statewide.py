"""Step 2: validate part1_2014_2018/statewide_2014_2018_level4.csv against Setup 4's la_base.csv."""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
SETUP4 = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path.home() / "Downloads/HEATLA_Part2_Setup4_2014-2018/data/la_base.csv"
BASE = ["pm25", "ozone", "asthma_ed_per10k", "cardiovascular_ed_per10k", "poverty_pct", "elderly65_pct",
        "edu_lt_hs_pct", "ling_isol_pct", "unemployment_pct", "housing_burden_pct", "pop_density_per_sqmi"]
CHECK = ["population", "excess_er_rate_per_10k", "excess_er_number"] + BASE

d = pd.read_csv(ROOT / "part1_2014_2018/statewide_2014_2018_level4.csv", dtype={"zip": str})
s4 = pd.read_csv(SETUP4, dtype={"zip": str})
la = d[d.county == "Los Angeles"]
print(f"ZIPs total {len(d)} | outside LA {len(d) - len(la)} | in LA {len(la)}")
print(f"Setup 4 la_base: {len(s4)} rows, years {s4.years.unique()}, level {s4.chs_level.unique()}")

only_ours, only_s4 = sorted(set(la.zip) - set(s4.zip)), sorted(set(s4.zip) - set(la.zip))
print("LA ZIPs only in ours:", only_ours or "none", "| only in Setup 4:", only_s4 or "none")
m = la.merge(s4, on="zip", suffixes=("", "_s4"))
bad = []
for c in CHECK:
    a, b = m[c].to_numpy(float), m[f"{c}_s4"].to_numpy(float)
    diff = ~((np.isnan(a) & np.isnan(b)) | np.isclose(a, b, rtol=0, atol=1e-6))
    for z, x, y in zip(m.zip[diff], a[diff], b[diff]):
        bad.append((c, z, x, y))
    print(f"  {c:28s} mismatches: {int(diff.sum())}")
for c, z, x, y in bad[:40]:
    print(f"    {c} {z}: ours {x} vs setup4 {y}")

num = d.select_dtypes("number")
print("any value <= -999:", bool((num <= -999).any().any()))
print("missing values per feature (statewide | LA):")
for c in BASE + ["ces4_percentile"]:
    print(f"  {c:28s} {int(d[c].isna().sum()):4d} | {int(la[c].isna().sum()):3d}")
print("population < 1,000: statewide", int((d.population < 1000).sum()), "| LA", int((la.population < 1000).sum()))
print("missing label values: rate", int(d.excess_er_rate_per_10k.isna().sum()), "| count", int(d.excess_er_number.isna().sum()))
