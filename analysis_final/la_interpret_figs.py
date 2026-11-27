"""Figures + tables for Section 5 from la_interpret.py outputs."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LassoCV
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler

import la_interpret as L

HERE = Path(__file__).resolve().parent
RES, FIG = HERE / "results", HERE / "figures"
FIG.mkdir(exist_ok=True)
r = json.loads((RES / "la_interpret.json").read_text())
df = pd.read_csv(HERE / "inputs" / "la_augmented_acs2018.csv", dtype={"zip": str})
df["zip"] = df["zip"].str.zfill(5)
AUG = L.AUG
names = [L.NICE[f] for f in AUG]

# 1. global importance: PFI (MAE increase) for 3 models + mean |SHAP| for GBM
fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.8))
order = np.argsort([r["pfi"]["gradient_boosting"][f]["mae_increase"] for f in AUG])
ypos = np.arange(len(AUG))
for i, (m, c) in enumerate([("poisson", "#1f5fbf"), ("random_forest", "#2a9d55"), ("gradient_boosting", "#e08a00")]):
    vals = [r["pfi"][m][AUG[j]]["mae_increase"] for j in order]
    axes[0].barh(ypos + (i - 1) * 0.27, vals, height=0.27, color=c, label=m.replace("_", " "))
axes[0].set_yticks(ypos, [names[j] for j in order], fontsize=8.5)
axes[0].set_xlabel("Increase in MAE when the feature is shuffled\n(excess visits per 10,000; mean of 30 shuffles, held-out folds)")
axes[0].legend(fontsize=8)
axes[0].set_title("(a) Permutation feature importance", fontsize=10)
sv = np.load(RES / "shap_oof_gradient_boosting.npy")
Xi = SimpleImputer(strategy="median").fit_transform(df[AUG])
o2 = np.argsort(np.abs(sv).mean(0))
for k, j in enumerate(o2):
    x = Xi[:, j]
    col = (x - x.min()) / (x.max() - x.min() + 1e-12)
    jitter = (np.random.default_rng(0).random(len(x)) - .5) * .5
    axes[1].scatter(sv[:, j], k + jitter, c=col, cmap="coolwarm", s=7, alpha=.8)
axes[1].axvline(0, color="#555", lw=.6)
axes[1].set_yticks(range(len(AUG)), [names[j] for j in o2], fontsize=8.5)
axes[1].set_xlabel("SHAP value (visits per 10,000); color = feature value, blue low, red high")
axes[1].set_title("(b) SHAP values, gradient boosting", fontsize=10)
fig.tight_layout()
fig.savefig(FIG / "importance_pfi_shap.png", dpi=170)

# 2. local SHAP waterfalls for ZIPs every model gets wrong
oof = pd.read_csv(RES / "la_oof_extended.csv", dtype={"zip": str})
oof["zip"] = oof["zip"].str.zfill(5)
base_gb = np.load(RES / "shap_base_gradient_boosting.npy")
cases = ["91767", "93552", "90747"]
fig, axes = plt.subplots(1, 3, figsize=(13, 4.3))
case_info = []
for ax, z in zip(axes, cases):
    i = int(np.where(df.zip == z)[0][0])
    v = sv[i]
    top = np.argsort(np.abs(v))[::-1][:7]
    rest = v.sum() - v[top].sum()
    labels = [f"{names[j]} = {df[AUG[j]].iloc[i]:.3g}" if not np.isnan(df[AUG[j]].iloc[i]) else f"{names[j]} = missing" for j in top] + ["8 other features"]
    vals = list(v[top]) + [rest]
    ax.barh(range(len(vals))[::-1], vals, color=["#c0392b" if x > 0 else "#2e6fbf" for x in vals])
    ax.set_yticks(range(len(vals))[::-1], labels, fontsize=7.5)
    ax.axvline(0, color="#555", lw=.6)
    pred = oof.loc[oof.zip == z, "gradient_boosting_augmented"].iloc[0]
    lab = df[L.TARGET].iloc[i]
    ax.set_title(f"ZIP {z}: label {lab:.1f}, prediction {pred:.1f}\n(base value {base_gb[i]:.1f})", fontsize=9)
    ax.set_xlabel("SHAP contribution (visits per 10,000)", fontsize=8)
    case_info.append({"zip": z, "label": float(lab), "pred_gbm_aug": float(pred), "base": float(base_gb[i]),
                      "pop": float(df.population.iloc[i]), "lat": float(df.lat.iloc[i]),
                      "top": [(names[j], float(df[AUG[j]].iloc[i]), round(float(v[j]), 2)) for j in top]})
fig.tight_layout()
fig.savefig(FIG / "shap_local_cases.png", dpi=170)

# feature context for cases: percentile of each feature within LA
pct = df[AUG].rank(pct=True)
for c in case_info:
    i = int(np.where(df.zip == c["zip"])[0][0])
    c["feature_pct"] = {L.NICE[f]: round(float(pct[f].iloc[i]), 2) for f in AUG}

# 3. Lasso fitted on all 287 ZIPs (alpha by spatial CV) for reading coefficients
for fs, feats in [("augmented", AUG)]:
    g = df.group.to_numpy()
    lp = Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()),
                   ("poly", PolynomialFeatures(degree=2, include_bias=False)), ("sc2", StandardScaler()),
                   ("m", LassoCV(cv=list(GroupKFold(n_splits=5).split(df[feats], groups=g)), n_alphas=60,
                                 max_iter=50000, random_state=42))]).fit(df[feats], df[L.TARGET])
    terms = lp.named_steps["poly"].get_feature_names_out([L.NICE[f] for f in feats])
    coef = lp.named_steps["m"].coef_
    nz = sorted([(t, round(float(c), 3)) for t, c in zip(terms, coef) if abs(c) > 1e-9], key=lambda x: -abs(x[1]))
    lasso_info = {"alpha": float(lp.named_steps["m"].alpha_), "n_terms": len(terms), "n_nonzero": len(nz), "nonzero": nz}

(RES / "la_interpret_extra.json").write_text(json.dumps({"cases": case_info, "lasso": lasso_info}, indent=1))
print(json.dumps({"cases": case_info, "lasso": {**lasso_info, "nonzero": lasso_info["nonzero"][:15]}}, indent=1))
