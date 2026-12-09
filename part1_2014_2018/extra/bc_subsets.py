"""B: rate metrics on LA ZIPs with population >= 1,000, both periods.
C: 2014-2018 rate Spearman / top-10% found on the 273 LA ZIPs with a CalEnviroScreen percentile.
Scoring reuses score()/topk() from train_part1_2014_2018.py (ties by ascending ZIP)."""
import pathlib
import sys
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from train_part1_2014_2018 import score, topk  # noqa: E402

P = ROOT / "part1_2014_2018"
RUNS = {"2008-2018": P / "extra/part1_2008_2018_same_setup/predictions_la_transfer.csv",
        "2014-2018": P / "predictions_la_transfer.csv"}
MODELS = ["poisson", "random_forest", "gradient_boosting", "poisson_no_er_inputs"]

rows = []
for period, f in RUNS.items():
    p = pd.read_csv(f, dtype={"zip": str}).sort_values("zip")
    big = p[p.population >= 1000]
    for m in MODELS:
        s = score(big.y_rate.to_numpy(), big[f"pred_rate_{m}"].to_numpy(), big.zip.to_numpy())
        rows.append({"period": period, "model": m, **s})
b = pd.DataFrame(rows)
b.to_csv(P / "extra/b_rate_pop_ge_1000.csv", index=False)
print("B. rate metrics, LA ZIPs with population >= 1,000 (n =", int(b.n.iloc[0]), ")")
print(b.round(3).to_string(index=False))

sw = pd.read_csv(P / "statewide_2014_2018_level4.csv", dtype={"zip": str})
p = pd.read_csv(RUNS["2014-2018"], dtype={"zip": str}).merge(sw[["zip", "ces4_percentile"]], on="zip").sort_values("zip")
ok = p[p.ces4_percentile.notna()]
k = max(1, round(len(ok) * 0.10))
y, z = ok.y_rate.to_numpy(), ok.zip.to_numpy()
c = []
for lab, col in [("Poisson, 11 inputs", "pred_rate_poisson"), ("Poisson, without the 2 ER inputs", "pred_rate_poisson_no_er_inputs"),
                 ("Random forest", "pred_rate_random_forest"), ("CalEnviroScreen index", "ces4_percentile")]:
    x = ok[col].to_numpy(float)
    c.append({"ranker": lab, "n": len(ok), "spearman": pd.Series(y).rank().corr(pd.Series(x).rank()),
              "top10_found": topk(y, x, z, k), "top10_k": k})
c = pd.DataFrame(c)
c.to_csv(P / "extra/c_ces_like_for_like_2014_2018.csv", index=False)
print("\nC. 2014-2018 rate, LA ZIPs with a CalEnviroScreen percentile")
print(c.round(3).to_string(index=False))
