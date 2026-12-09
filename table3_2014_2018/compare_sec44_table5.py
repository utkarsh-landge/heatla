"""Section 4.4 (ER-rate ablation, level-4-days target) and Table 5 (rows that used the
2008-2018 labels), for the published 2008-2018 runs and the 2014-2018 reruns.

Published 2008-2018 runs (results/member1/):
  ces40_fixed, ces40_fixed_no_ed, ces40_fixed_level_only, ces40_fixed_level_only_no_ed
2014-2018 reruns (table3_2014_2018/results/): the same four, on all ZIPs and on ZIPs
with population >= 1,000.

"no_ed" = asthma and heart-attack ER rates removed. "level_only" = level 4 minus level 3
(burden of level-4 days alone). Model = Poisson, all-level configuration, LA transfer
level 4 and statewide CV level 4, as quoted in the report. Every number is read from
the saved run outputs.

Run from the repository root:
  .venv/bin/python table3_2014_2018/compare_sec44_table5.py
Output: table3_2014_2018/sec44_table5_comparison.md and .csv
"""
import pathlib

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
R = ROOT / "table3_2014_2018/results"
M = ROOT / "results/member1"
PERIODS = {
    "2008-2018 (published)": {"cum": M / "ces40_fixed", "cum_no_ed": M / "ces40_fixed_no_ed",
                              "l4d": M / "ces40_fixed_level_only", "l4d_no_ed": M / "ces40_fixed_level_only_no_ed"},
    "2014-2018": {"cum": R / "ces40_fixed_2014_2018", "cum_no_ed": R / "ces40_fixed_2014_2018_no_ed",
                  "l4d": R / "ces40_fixed_2014_2018_level_only",
                  "l4d_no_ed": R / "ces40_fixed_2014_2018_level_only_no_ed"},
    "2014-2018, pop>=1000": {"cum": R / "ces40_fixed_2014_2018_pop1000",
                             "cum_no_ed": R / "ces40_fixed_2014_2018_pop1000_no_ed",
                             "l4d": R / "ces40_fixed_2014_2018_pop1000_level_only",
                             "l4d_no_ed": R / "ces40_fixed_2014_2018_pop1000_level_only_no_ed"},
}
EVALS = {"la_holdout": "LA transfer", "spatial_cv": "Statewide CV"}
TARGET = {"cum": "Level 4", "cum_no_ed": "Level 4, no ER rates",
          "l4d": "L4 days", "l4d_no_ed": "L4 days, no ER rates"}

rows = []
for period, runs in PERIODS.items():
    for key, run in runs.items():
        m = pd.read_csv(run / "metrics_by_level.csv")
        b = pd.read_csv(run / "baseline_ces_matched.csv")
        for ev, ev_name in EVALS.items():
            r = m[(m.evaluation == ev) & (m.config == "all_level") & (m.model == "poisson")
                  & (m.scope == "level 4")].iloc[0]
            bb = b[(b.evaluation == ev) & (b.scope == "level 4")]
            idx = bb[bb.predictor.str.startswith("CES")].iloc[0]
            mod = bb[(bb.predictor == "poisson") & (bb.config == "all_level")].iloc[0]
            rows.append({"period": period, "test": ev_name, "target": TARGET[key],
                         "n": int(r.n), "poisson_r2": r.r2, "poisson_rho": r.spearman,
                         "ces_matched_n": int(idx.n_matched), "index_rho": idx.spearman,
                         "model_rho_matched": mod.spearman, "index_top10": idx.top10_recall,
                         "model_top10_matched": mod.top10_recall})
df = pd.DataFrame(rows)
df.to_csv(ROOT / "table3_2014_2018/sec44_table5_comparison.csv", index=False)

lines = ["# Section 4.4 and Table 5: 2008-2018 (published) vs 2014-2018", "",
         "Poisson, all-level model, level-4 rows. R2 and rho on all test ZIPs; the CES columns use",
         "only the ZIPs that have a CES percentile (Table 5 setup).", "",
         "| Period | Test | Target | n | Poisson R2 | Poisson rho | CES n | Index rho | Model rho | Index top 10% | Model top 10% |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
for _, r in df.iterrows():
    lines.append(f"| {r.period} | {r.test} | {r.target} | {r.n} | {r.poisson_r2:.3f} | {r.poisson_rho:.3f} | "
                 f"{r.ces_matched_n} | {r.index_rho:.3f} | {r.model_rho_matched:.3f} | "
                 f"{r.index_top10:.3f} | {r.model_top10_matched:.3f} |")
(ROOT / "table3_2014_2018/sec44_table5_comparison.md").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
