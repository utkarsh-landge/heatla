"""E: LA County heat-level temperature thresholds (2014-2018 vs 2008-2018), cumulative-label checks,
and a map of the 2014-2018 level-4 rate in the style of part2/make_comparison_figures.py
(same ZIP boundaries part2/data/zips.geojson, same draw_map code, YlOrRd, 0-to-max linear scale).
Source: data/raw/ucla_excess_er_zip.csv (UCLA zip_ER layer, LA County, both periods, Rate rows)."""
import json
import pathlib

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.path import Path as MPath
from matplotlib.patches import PathPatch
from matplotlib.ticker import MaxNLocator

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "part1_2014_2018/extra"
SEASON_DAYS = {"2008-2018": 11 * 184, "2014-2018": 5 * 184}  # May-Oct warm season, as in scripts/member3_label_eda.py

raw = pd.read_csv(ROOT / "data/raw/ucla_excess_er_zip.csv")
raw["zip"] = raw["zip"].astype(int).astype(str).str.zfill(5)
la287 = set(pd.read_csv(ROOT / "part1_2014_2018/statewide_2014_2018_level4.csv", dtype={"zip": str})
            .query("county == 'Los Angeles'").zip)
r = raw[(raw.NumRate == "Rate") & raw.zip.isin(la287)]

th_rows, check_rows = [], []
for period, g in r.groupby("Years"):
    first = g.drop_duplicates("zip")
    assert len(first) == 287
    for k in (1, 2, 3, 4):
        s = first[f"lvl{k}_th"]
        th_rows.append({"period": period, "heat_level": k, "zips": int(s.notna().sum()), "mean_F": round(s.mean(), 2),
                        "sd": round(s.std(), 2), "min": s.min(), "median": s.median(), "max": s.max()})
    rate = g.pivot(index="zip", columns="categry", values="excs_ER")
    days = g.pivot(index="zip", columns="categry", values="n_ht_dy")
    check_rows += [
        {"period": period, "check": "ZIPs", "value": len(rate)},
        {"period": period, "check": "rate rises at every level (L1<=L2<=L3<=L4)",
         "value": int(((rate[1] <= rate[2]) & (rate[2] <= rate[3]) & (rate[3] <= rate[4])).sum())},
        {"period": period, "check": "day count rises at every level",
         "value": int(((days[1] <= days[2]) & (days[2] <= days[3]) & (days[3] <= days[4])).sum())},
        {"period": period, "check": f"level-4 day count equals all warm-season days ({SEASON_DAYS[period]})",
         "value": int((days[4] == SEASON_DAYS[period]).sum())},
        {"period": period, "check": "distinct level-4 day counts", "value": int(days[4].nunique())},
    ]
th = pd.DataFrame(th_rows)
ck = pd.DataFrame(check_rows)
th.to_csv(OUT / "e_thresholds_la.csv", index=False)
ck.to_csv(OUT / "e_cumulative_checks.csv", index=False)
print(th.to_string(index=False)); print(); print(ck.to_string(index=False))

# ---- map, drawing code copied from part2/make_comparison_figures.py
plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                     'savefig.facecolor': 'white', 'figure.facecolor': 'white'})
geo = json.loads((ROOT / "part2/data/zips.geojson").read_text())
lab = pd.read_csv(ROOT / "part1_2014_2018/statewide_2014_2018_level4.csv", dtype={"zip": str}).set_index("zip")
assert {str(f["properties"]["zip"]).zfill(5) for f in geo["features"]} == la287


def polygon_patches(geometry):
    polygons = [geometry['coordinates']] if geometry['type'] == 'Polygon' else geometry['coordinates']
    for rings in polygons:
        vertices = []; codes = []
        for ring in rings:
            if len(ring) < 3: continue
            vertices.extend([xy[:2] for xy in ring]); codes.extend([MPath.MOVETO] + [MPath.LINETO] * (len(ring) - 2) + [MPath.CLOSEPOLY])
        yield PathPatch(MPath(vertices, codes))


def draw_map(ax, value, colorfunc):
    for f in geo['features']:
        z = str(f['properties']['zip']).zfill(5)
        for patch in polygon_patches(f['geometry']):
            patch.set_facecolor(colorfunc(lab.loc[z, value])); patch.set_edgecolor('#ffffff'); patch.set_linewidth(.2); ax.add_patch(patch)
    ax.autoscale_view(); ax.set_aspect(1 / np.cos(np.deg2rad(34.1)))
    ax.set_xlabel('Longitude'); ax.set_ylabel('Latitude'); ax.tick_params(labelsize=8)
    ax.xaxis.set_major_locator(MaxNLocator(4))


v = lab.loc[sorted(la287), "excess_er_rate_per_10k"]
norm = Normalize(vmin=min(0., float(v.min())), vmax=float(v.max()))
cmap = plt.get_cmap('YlOrRd')
fig, ax = plt.subplots(figsize=(7, 6.5), layout='constrained')
draw_map(ax, "excess_er_rate_per_10k", lambda x: cmap(norm(x)))
fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), ax=ax, shrink=.75,
             label='Excess ER visits per 10,000 residents')
ax.set_title('UCLA published level-4 label, 2014–2018\n287 LA ZIPs')
fig.savefig(OUT / "map_label_2014_2018.png", dpi=220, bbox_inches='tight')
print(f"\nmap saved; color scale 0 to {v.max()} (max ZIP {v.idxmax()}); median {v.median()}")
