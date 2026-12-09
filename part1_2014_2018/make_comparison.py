"""Step 5: old (2008-2018) vs new (2014-2018) Part 1 comparison -> comparison_old_vs_new.md."""
import pathlib
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
P = ROOT / "part1_2014_2018"
old = pd.read_csv(ROOT / "results/member1/ces40_fixed/metrics_by_level.csv")
old = old[(old.evaluation == "la_holdout") & (old.config == "all_level") & (old.scope == "level 4")].set_index("model")
new = pd.read_csv(P / "metrics_part1_transfer.csv")
nr = new[new.target == "rate"].set_index("model")
nc = new[new.target == "count"].set_index("model")
sold = pd.read_csv(ROOT / "results/siting_decision_check.csv")
sold = sold[(sold.candidates == "centers") & (sold.radius_mi == 2) & (sold.k == 20)].iloc[0]
snew = pd.read_csv(P / "siting/siting_results.csv")
snew = snew[snew.k == 20].set_index("method")

f = lambda x: f"{x:.3f}"
L = ["# Part 1 (train outside LA, test on LA): 2008-2018 vs 2014-2018 labels", "",
     "Old numbers: `results/member1/ces40_fixed/metrics_by_level.csv` (la_holdout, all_level, level 4) and "
     "`results/siting_decision_check.csv` (153 centers, 2 mi, K = 20). New numbers: this folder.", "",
     "**Not a pure label swap.** The old Part 1 trained on all four heat levels pooled (heat level as a feature; "
     "random forest and gradient boosting unweighted) and was scored on the 287 level-4 LA rows. The new run, "
     "following Setup 4, trains on level-4 rows only with population weights for all three models. The old siting "
     "used Part 2's augmented-Poisson out-of-fold predictions and the 2008-2018 label; the new siting uses the Part 1 "
     "transfer predictions and the 2014-2018 label.", "",
     "## Rate target (excess ER visits per 10,000), 287 LA ZIPs", "",
     "| Metric | 2008-2018 | 2014-2018 |", "|---|---|---|"]
for m, lab in (("poisson", "Poisson"), ("random_forest", "Random forest"), ("gradient_boosting", "Gradient boosting")):
    L.append(f"| {lab} Spearman | {f(old.loc[m,'spearman'])} | {f(nr.loc[m,'spearman'])} |")
    L.append(f"| {lab} R² | {f(old.loc[m,'r2'])} | {f(nr.loc[m,'r2'])} |")
    L.append(f"| {lab} top-10% recall | {f(old.loc[m,'top10_recall'])} | {f(nr.loc[m,'top10_found']/nr.loc[m,'top10_k'])} |")
L += ["", "## Siting at K = 20 (153 centers, 2-mile radius), % of real burden covered", "",
      "| Method | 2008-2018 | 2014-2018 |", "|---|---|---|",
      f"| Model predictions (Poisson) | {100*sold.prediction_label_coverage:.1f}% | {snew.loc['model_poisson','burden_covered_pct']:.1f}% |",
      f"| True UCLA label (best case) | {100*sold.label_label_coverage:.1f}% | {snew.loc['label','burden_covered_pct']:.1f}% |",
      f"| Population | {100*sold.population_label_coverage:.1f}% | {snew.loc['population','burden_covered_pct']:.1f}% |",
      f"| Random (mean of 100) | {100*sold.random_mean_label_coverage:.1f}% | {snew.loc['random_mean_100','burden_covered_pct']:.1f}% |",
      "", "## 2014-2018 count target (excess ER visits), 287 LA ZIPs", "",
      "No 2008-2018 count metrics exist in the repo for Part 1, so this table is new-only.", "",
      "| Model | R² | MAE | Spearman | Top-10% found |", "|---|---|---|---|---|"]
for m, lab in (("poisson", "Poisson"), ("random_forest", "Random forest"), ("gradient_boosting", "Gradient boosting"),
               ("poisson_no_er_inputs", "Poisson without ER inputs"), ("population_only", "Population only (baseline)")):
    r = nc.loc[m]
    L.append(f"| {lab} | {f(r.r2)} | {f(r.mae)} | {f(r.spearman)} | {int(r.top10_found)}/{int(r.top10_k)} |")
(P / "comparison_old_vs_new.md").write_text("\n".join(L) + "\n")
print("\n".join(L))
