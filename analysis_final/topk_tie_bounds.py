"""Bounds on top-10% recall when labels are tied at the top-k cut-off.

For each top-10% recall in the transfer tables (5, 6) and the CES comparison
(Table 7), the "true top 10%" is ambiguous when several ZIPs share the label value
at the cut-off (the CES percentile can tie as well). This script reports:
  reported  the value from heatla.model.top_k_recall (what Tables 5-7 show)
  min/max   the lowest and highest recall over every way of choosing which tied
            ZIPs fill the remaining top-k places, on both the label and the
            predictor side
Rows without a label tie at the cut-off have min = max = reported.

Inputs (committed): results/member1/<variant>/predictions_la_holdout.csv and
predictions_spatial_cv.csv
Run from the repository root:
  .venv/bin/python analysis_final/topk_tie_bounds.py
Output: analysis_final/results/topk_tie_bounds.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from heatla.model import top_k_recall  # noqa: E402

MODELS = ["poisson", "random_forest", "gradient_boosting"]
# (table row, variant, scope, prediction-column suffix)
ROWS = [("Table 5", "ces40_fixed", "pooled", "all_level"),
        ("Table 5", "ces40_fixed", "level 1", "all_level"),
        ("Table 5", "ces40_fixed", "level 2", "all_level"),
        ("Table 5", "ces40_fixed", "level 3", "all_level"),
        ("Table 5", "ces40_fixed", "level 4", "all_level"),
        ("Table 5", "ces40_fixed", "level 4", "level_specific"),
        ("Table 6", "ces40_fixed_no_ed", "level 4", "all_level"),
        ("Table 6", "ces40_fixed_level_only", "level 4", "all_level"),
        ("Table 6", "ces40_fixed_level_only_no_ed", "level 4", "all_level")]


def _split(v, k):
    """Indicator of values surely in the top k, of the tied group at the cut-off,
    and how many places the tied group must fill."""
    cut = np.sort(v)[::-1][k - 1]
    above, tied = v > cut, v == cut
    return above, tied, k - int(above.sum())


def bounds(y, p, k):
    """Min and max |true top-k & predicted top-k| over all tie resolutions of y and p."""
    y, p = np.asarray(y, float), np.asarray(p, float)
    ay, ty, ny = _split(y, k)
    ap, tp, np_ = _split(p, k)
    base = int((ay & ap).sum())
    ty_ap = int((ty & ap).sum())            # tied labels already in predicted top
    ty_tp = int((ty & tp).sum())            # tied on both sides
    ty_rest = int((ty & ~ap & ~tp).sum())
    tp_ay = int((tp & ay).sum())            # tied predictions already in true top
    tp_rest = int((tp & ~ay & ~ty).sum())
    lo, hi = None, None
    for i in range(min(ty_ap, ny) + 1):                 # tied labels taken from ty_ap
        for j in range(min(ty_tp, ny - i) + 1):         # ... from ty_tp
            if ny - i - j > ty_rest:
                continue
            for m in range(min(tp_ay, np_) + 1):        # tied predictions taken from tp_ay
                for l in range(min(ty_tp, np_ - m) + 1):  # ... from ty_tp
                    if np_ - m - l > tp_rest:
                        continue
                    both_lo, both_hi = max(0, j + l - ty_tp), min(j, l)
                    lo = base + i + m + both_lo if lo is None else min(lo, base + i + m + both_lo)
                    hi = base + i + m + both_hi if hi is None else max(hi, base + i + m + both_hi)
    return lo, hi, int(ty.sum()), ny, int(tp.sum())


def row(table, variant, scope, predictor, y, p):
    k = max(1, int(round(0.10 * len(y))))
    lo, hi, n_tied, need, p_tied = bounds(y, p, k)
    return {"table": table, "variant": variant, "scope": scope, "predictor": predictor,
            "n": len(y), "k": k, "labels_tied_at_cutoff": n_tied,
            "tied_places_in_top_k": need, "predictor_tied_at_cutoff": p_tied,
            "reported": top_k_recall(y, p, 0.10), "min": lo / k, "max": hi / k,
            "spread_zips": hi - lo}


out = []
for table, variant, scope, kind in ROWS:
    df = pd.read_csv(ROOT / "results/member1" / variant / "predictions_la_holdout.csv")
    part = df if scope == "pooled" else df[df.chs_level == int(scope[-1])]
    y = part["ucla_label"].to_numpy(float)
    for model in MODELS:
        out.append(row(table, variant, f"{scope} ({kind})", model, y,
                       part[f"pred_{model}_{kind}"].to_numpy(float)))

# Table 7: CES percentile vs Poisson on the level-4 rows that have a CES percentile.
for variant in ["ces40_fixed", "ces40_fixed_level_only"]:
    for design, fname in [("LA transfer", "predictions_la_holdout.csv"),
                          ("statewide CV", "predictions_spatial_cv.csv")]:
        df = pd.read_csv(ROOT / "results/member1" / variant / fname)
        part = df[(df.chs_level == 4) & df.ces4_percentile.notna()]
        y = part["ucla_label"].to_numpy(float)
        for predictor, col in [("CES percentile", "ces4_percentile"),
                               ("poisson", "pred_poisson_all_level")]:
            out.append(row("Table 7", variant, design, predictor, y, part[col].to_numpy(float)))

res = pd.DataFrame(out)
dest = ROOT / "analysis_final/results/topk_tie_bounds.csv"
res.to_csv(dest, index=False)
pd.set_option("display.width", 220)
print(res.round(3).to_string(index=False))
print(f"\nwritten: {dest.relative_to(ROOT)}")
