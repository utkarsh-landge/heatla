"""A: statewide level-4 table for 2008-2018 with the same columns, features and cleaning as
part1_2014_2018/statewide_2014_2018_level4.csv. Labels (rate = UCLA 'Rate', count = UCLA 'Number',
pulled by scripts/fetch_statewide.py) and features both come from
data/corrected/model_table_ca_corrected.csv (level-4 rows). Writes only to part1_2014_2018/extra/."""
import pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
BASE = ["pm25", "ozone", "asthma_ed_per10k", "cardiovascular_ed_per10k", "poverty_pct", "elderly65_pct",
        "edu_lt_hs_pct", "ling_isol_pct", "unemployment_pct", "housing_burden_pct", "pop_density_per_sqmi"]
COLS = ["zip", "county", "excess_er_rate_per_10k", "excess_er_number", "population"] + BASE + ["ces4_percentile"]

t = pd.read_csv(ROOT / "data/corrected/model_table_ca_corrected.csv", dtype={"zip": str})
t = t[t.chs_level == 4].copy()
assert set(t.years) == {"2008-2018"} and t.zip.is_unique
for c in BASE + ["ces4_percentile"]:
    t.loc[t[c] <= -999, c] = np.nan
keep = t[["excess_er_rate_per_10k", "lat", "lon", "population"]].notna().all(axis=1) & (t.population > 0)
t = t[keep].sort_values("zip")
new = pd.read_csv(ROOT / "part1_2014_2018/statewide_2014_2018_level4.csv", dtype={"zip": str})
assert list(t.zip) == list(new.zip), "ZIP sets differ between periods"
for c in ["county", "population"] + BASE + ["ces4_percentile"]:
    assert t[c].reset_index(drop=True).equals(new[c].reset_index(drop=True)) or \
        np.allclose(t[c].to_numpy(float), new[c].to_numpy(float), equal_nan=True), c
t[COLS].to_csv(ROOT / "part1_2014_2018/extra/statewide_2008_2018_level4.csv", index=False)
print(f"ZIPs {len(t)} (LA {int((t.county=='Los Angeles').sum())}); identical ZIPs, county, population and features to 2014-2018; only labels differ")
