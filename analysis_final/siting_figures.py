"""Figures for Section 6: multi-objective comparison and maps of selected centers (r=2 mi, K=20)."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import PolyCollection
from matplotlib.patches import Circle

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
FIG = HERE / "figures"
FIG.mkdir(exist_ok=True)
COL = {"Model (augmented Poisson)": "#1f5fbf", "UCLA label (reference)": "#222222",
       "Population": "#e08a00", "Disadvantaged population": "#2a9d55", "Random (mean of 100)": "#999999"}
MK = {"Model (augmented Poisson)": "o", "UCLA label (reference)": "*", "Population": "s",
      "Disadvantaged population": "^", "Random (mean of 100)": "x"}


def multiobjective():
    d = pd.read_csv(RES / "siting_multi.csv")
    d = d[(d.radius_mi == 2) & d.k.notna()]
    tr = pd.read_csv(RES / "siting_tradeoff_r2_k20.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    for ax, xcol, xlab in [(axes[0], "pop", "Share of LA population covered (%)"),
                           (axes[1], "dac_pop", "Share of disadvantaged-ZIP population covered (%)")]:
        for m, g in d.groupby("method"):
            g = g.sort_values("k")
            ax.plot(g[xcol] * 100, g.burden * 100, "-", color=COL[m], lw=1, alpha=.6)
            ax.scatter(g[xcol] * 100, g.burden * 100, marker=MK[m], color=COL[m], s=55 if m != "UCLA label (reference)" else 110,
                       label=m, zorder=3)
            for _, r in g.iterrows():
                if m == "Model (augmented Poisson)":
                    ax.annotate(f"K={int(r.k)}", (r[xcol] * 100, r.burden * 100), textcoords="offset points",
                                xytext=(-28, 4), fontsize=8, color=COL[m])
        if xcol == "dac_pop":
            ax.plot(tr.dac_pop * 100, tr.burden * 100, ":", color="#7b3fa0", lw=1.5,
                    label="Trade-off curve, K=20 (λ·burden + (1−λ)·disadv.)")
        ax.set_xlabel(xlab)
        ax.set_ylabel("Share of UCLA-label heat burden covered (%)")
        ax.grid(alpha=.3)
    axes[1].legend(fontsize=7.5, loc="lower right")
    fig.suptitle("Cooling-center plans at 2-mile coverage radius, budgets K = 5, 10, 20, 40", fontsize=11)
    fig.tight_layout()
    fig.savefig(FIG / "siting_multiobjective.png", dpi=170)


def maps():
    gj = json.loads((HERE / "inputs" / "zips.geojson").read_text())
    z = pd.read_csv(HERE / "inputs" / "la_augmented_acs2018.csv", dtype={"zip": str})
    z["zip"] = z["zip"].str.zfill(5)
    lab = dict(zip(z.zip, z.excess_er_rate_per_10k))
    polys, vals = [], []
    for f in gj["features"]:
        zp = str(f["properties"].get("zip", f["properties"].get("ZCTA5CE20", ""))).zfill(5)
        if zp not in lab:
            continue
        geom = f["geometry"]
        parts = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        for part in parts:
            polys.append(np.asarray(part[0])[:, :2])
            vals.append(lab[zp])
    plans = json.loads((RES / "siting_plans_r2_k20.json").read_text())
    show = ["Model (augmented Poisson)", "Population", "Disadvantaged population"]
    fig, axes = plt.subplots(1, 3, figsize=(13, 5.2))
    coslat = np.cos(np.radians(34.05))
    for ax, m in zip(axes, show):
        pc = PolyCollection(polys, array=np.asarray(vals), cmap="YlOrRd", edgecolor="#bbbbbb", linewidth=.2)
        ax.add_collection(pc)
        for s in plans[m]:
            r_deg = 2 / 69.0
            ax.add_patch(plt.matplotlib.patches.Ellipse((s["lon"], s["lat"]), 2 * r_deg / coslat, 2 * r_deg,
                                                        fill=False, ec=COL[m], lw=.8))
            ax.plot(s["lon"], s["lat"], "o", ms=3.5, color=COL[m])
        allp = np.vstack(polys)
        ax.set_xlim(allp[:, 0].min() - .02, allp[:, 0].max() + .02)
        ax.set_ylim(allp[:, 1].min() - .02, allp[:, 1].max() + .02)
        ax.set_aspect(1 / coslat)
        ax.set_title(f"{m}\n(20 centers, 2-mile circles)", fontsize=9)
        ax.set_xticks([]); ax.set_yticks([])
    cb = fig.colorbar(pc, ax=axes, shrink=.7, pad=.01)
    cb.set_label("Excess ER visits per 10,000")
    fig.savefig(FIG / "siting_maps_k20_r2.png", dpi=170, bbox_inches="tight")


if __name__ == "__main__":
    multiobjective()
    maps()
    print("ok")
