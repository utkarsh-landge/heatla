"""Put the final report's Table 3 (and the numbers quoted with it) side by side for the
2008-2018 labels (results/member1/ces40_fixed, as published) and the 2014-2018 labels
(table3_2014_2018/results/ces40_fixed_2014_2018, this rerun).

Every number is read from the saved run outputs; MAE and label SD are computed from
the saved row-level predictions. No model is refitted here.

Run from the repository root:
  .venv/bin/python table3_2014_2018/compare_table3.py
Outputs: table3_2014_2018/table3_comparison.csv, table3_2014_2018/table3_comparison.md
"""
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
RUNS = {"2008-2018": ROOT / "results/member1/ces40_fixed",
        "2014-2018": ROOT / "table3_2014_2018/results/ces40_fixed_2014_2018",
        "2008-2018, pop>=1000": ROOT / "table3_2014_2018/results/ces40_fixed_pop1000",
        "2014-2018, pop>=1000": ROOT / "table3_2014_2018/results/ces40_fixed_2014_2018_pop1000"}
RUNS = {k: v for k, v in RUNS.items() if (v / "metrics_by_level.csv").exists()}
MODELS = ["poisson", "random_forest", "gradient_boosting"]
ROWS = [("CA, all levels", "spatial_cv", "pooled (levels 1-4)"),
        ("CA, level 4", "spatial_cv", "level 4"),
        ("LA, level 1", "la_holdout", "level 1"),
        ("LA, level 2", "la_holdout", "level 2"),
        ("LA, level 3", "la_holdout", "level 3"),
        ("LA, level 4", "la_holdout", "level 4")]
PRED = {"spatial_cv": "predictions_spatial_cv.csv", "la_holdout": "predictions_la_holdout.csv"}


def mae(df, col):
    return float(np.mean(np.abs(df[col] - df["ucla_label"])))


def subset(df, scope):
    return df if scope.startswith("pooled") else df[df.chs_level == int(scope.split()[-1])]


out = []
for period, run in RUNS.items():
    m = pd.read_csv(run / "metrics_by_level.csv")
    preds = {e: pd.read_csv(run / f) for e, f in PRED.items()}
    for label, ev, scope in ROWS:
        for model in MODELS:
            for config in ("all_level", "level_specific"):
                if config == "level_specific" and scope.startswith("pooled"):
                    continue
                r = m[(m.evaluation == ev) & (m.config == config) & (m.model == model) & (m.scope == scope)]
                if r.empty:
                    continue
                part = subset(preds[ev], scope)
                out.append({"period": period, "row": label, "config": config, "model": model,
                            "n": int(r.n.iloc[0]), "r2": float(r.r2.iloc[0]),
                            "spearman": float(r.spearman.iloc[0]),
                            "top10_recall": float(r.top10_recall.iloc[0]),
                            "mae": mae(part, f"pred_{model}_{config}")})
    b = pd.read_csv(run / "baseline_ces_matched.csv")
    for _, r in b[(b.evaluation == "spatial_cv") & (b.scope == "level 4")].iterrows():
        out.append({"period": period, "row": "Table 5 statewide CV level 4 (CES-matched)",
                    "config": r.config, "model": r.predictor, "n": int(r.n_matched),
                    "spearman": r.spearman, "top10_recall": r.top10_recall})
    # label summaries quoted in Section 4.3
    cv = preds["spatial_cv"]
    la = preds["la_holdout"]
    for lvl in range(1, 5):
        out.append({"period": period, "row": f"label summary level {lvl}", "config": "label",
                    "model": "", "n": int((cv.chs_level == lvl).sum()),
                    "label_mean_statewide": cv.loc[cv.chs_level == lvl, "ucla_label"].mean(),
                    "label_sd_statewide": cv.loc[cv.chs_level == lvl, "ucla_label"].std(),
                    "label_mean_la": la.loc[la.chs_level == lvl, "ucla_label"].mean(),
                    "label_sd_la": la.loc[la.chs_level == lvl, "ucla_label"].std()})

df = pd.DataFrame(out)
df.to_csv(ROOT / "table3_2014_2018/table3_comparison.csv", index=False)

# Report-style Table 3 (all-level models, R2 and rho), both periods
lines = ["# Table 3: 2008-2018 (published) vs 2014-2018 (rerun), all ZIPs and ZIPs with population >= 1,000", "",
         "All-level models (heat level is an input), 11 base features + heat level.", ""]
for period in RUNS:
    t = df[(df.period == period) & (df.config == "all_level")]
    lines += [f"## {period}", "",
              "| Test rows | Poisson R2 | rho | MAE | Forest R2 | rho | MAE | Boosting R2 | rho | MAE |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for label, _, _ in ROWS:
        cells = []
        for model in MODELS:
            r = t[(t.row == label) & (t.model == model)].iloc[0]
            cells += [f"{r.r2:.3f}", f"{r.spearman:.3f}", f"{r.mae:.2f}"]
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    lines.append("")
lines += ["## Level-4-only model (level_specific) vs all-level model, LA level 4", "",
          "| Period | Model | all-level R2 | level-specific R2 | all-level rho | level-specific rho |",
          "|---|---|---|---|---|---|"]
for period in RUNS:
    for model in MODELS:
        a = df[(df.period == period) & (df.row == "LA, level 4") & (df.model == model) & (df.config == "all_level")].iloc[0]
        s = df[(df.period == period) & (df.row == "LA, level 4") & (df.model == model) & (df.config == "level_specific")].iloc[0]
        lines.append(f"| {period} | {model} | {a.r2:.3f} | {s.r2:.3f} | {a.spearman:.3f} | {s.spearman:.3f} |")
lines += ["", "## Table 5 statewide CV row (level 4, ZIPs with CES)", "",
          "| Period | Predictor | config | n | rho | top-10% |", "|---|---|---|---|---|---|"]
for _, r in df[df.row.str.startswith("Table 5")].iterrows():
    lines.append(f"| {r.period} | {r.model} | {r.config} | {r.n} | {r.spearman:.3f} | {r.top10_recall:.3f} |")
lines += ["", "## Label mean / SD per heat level", "",
          "| Period | Level | statewide mean | statewide SD | LA mean | LA SD |", "|---|---|---|---|---|---|"]
for _, r in df[df.config == "label"].iterrows():
    lines.append(f"| {r.period} | {r.row.split()[-1]} | {r.label_mean_statewide:.2f} | {r.label_sd_statewide:.2f} | "
                 f"{r.label_mean_la:.2f} | {r.label_sd_la:.2f} |")
(ROOT / "table3_2014_2018/table3_comparison.md").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
