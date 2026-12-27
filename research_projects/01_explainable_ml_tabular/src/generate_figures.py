"""Generate publication-quality 300 DPI figures for Topic 1 from actual experiment logs."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd

ROOT = Path(r"d:\ResearchOS\research_projects\01_explainable_ml_tabular")
LOG_DIR = ROOT / "experiments" / "logs"
TABLE_DIR = ROOT / "tables"
FIG_DIR = ROOT / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Serif",
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.titleweight": "bold",
    "axes.labelsize": 9,
    "legend.fontsize": 7.5,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})

PALETTE = {
    "Logistic Regression": "#1f77b4",
    "Decision Tree": "#9467bd",
    "Random Forest": "#2ca02c",
    "XGBoost": "#d62728",
    "MLP Neural Network": "#ff7f0e",
}


def fig1_pipeline():
    fig, ax = plt.subplots(figsize=(8.2, 2.3))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 2.4)
    ax.axis("off")

    boxes = [
        (0.15, "1. UCI Adult\n48,842 rows\n(CC BY 4.0)\nSHA-256 verified", "#dbeafe"),
        (1.80, "2. Leakage-Free\nPreprocess\nDrop fnlwgt, edu\nFit on Train Only", "#e0e7ff"),
        (3.45, "3. 5 Models x\n5 Random Seeds\nLR, DT, RF,\nXGB, MLP", "#dcfce7"),
        (5.10, "4. SHAP & Perm.\nImportance\nLinear / Tree /\nKernelSHAP", "#fef3c7"),
        (6.75, "5. Stability &\nFaithfulness\nSpearman, Jaccard\nDeletion AUC", "#fee2e2"),
        (8.40, "6. Statistics &\nPublication\nBootstrap, McNemar\nIEEE / APA 7", "#f3e8ff"),
    ]
    for x, label, color in boxes:
        rect = mpatches.FancyBboxPatch(
            (x, 0.45), 1.42, 1.5,
            boxstyle="round,pad=0.06,rounding_size=0.10",
            facecolor=color, edgecolor="#334155", linewidth=1.0,
        )
        ax.add_patch(rect)
        ax.text(x + 0.71, 1.20, label, ha="center", va="center", fontsize=7.0, fontweight="bold", color="#0f172a")
        if x < 8.0:
            ax.annotate("", xy=(x + 1.65, 1.20), xytext=(x + 1.44, 1.20),
                        arrowprops=dict(arrowstyle="->", lw=1.3, color="#334155"))
    ax.set_title("Reproducible ResearchOS Experimental Pipeline (Official Train: 32,561 | Test: 16,281)", fontsize=10, pad=6)
    fig.savefig(FIG_DIR / "fig1_pipeline_architecture.png")
    plt.close(fig)


def fig2_roc_pr(bundle: dict):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.4, 3.6))
    curves = bundle["curves_seed42"]
    summary = {r["model"]: r for r in bundle["summary"]}
    for name, c in curves.items():
        color = PALETTE[name]
        s = summary[name]
        ax1.plot(c["fpr"], c["tpr"], color=color, lw=1.5, label=f"{name} ({s['roc_auc_mean']:.3f})")
        ax2.plot(c["recall"], c["precision"], color=color, lw=1.5, label=f"{name} ({s['pr_auc_mean']:.3f})")
    ax1.plot([0, 1], [0, 1], "k--", lw=0.8, alpha=0.6)
    ax1.set_title("(a) ROC Curves (Mean AUC across 5 Seeds)")
    ax1.set_xlabel("False Positive Rate")
    ax1.set_ylabel("True Positive Rate")
    ax1.legend(loc="lower right", frameon=True)
    ax1.grid(alpha=0.25)

    ax2.axhline(0.2362, color="gray", linestyle="--", lw=0.8, label="Prevalence baseline (0.236)")
    ax2.set_title("(b) Precision–Recall Curves (Mean PR-AUC)")
    ax2.set_xlabel("Recall")
    ax2.set_ylabel("Precision")
    ax2.legend(loc="lower left", frameon=True)
    ax2.grid(alpha=0.25)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig2_roc_pr_curves.png")
    plt.close(fig)


def fig3_calibration_brier(bundle: dict):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.4, 3.5))
    curves = bundle["curves_seed42"]
    for name, c in curves.items():
        ax1.plot(c["cal_pred"], c["cal_true"], marker="o", markersize=3.5, lw=1.3, color=PALETTE[name], label=name)
    ax1.plot([0, 1], [0, 1], "k--", lw=0.8, label="Perfect calibration")
    ax1.set_title("(a) Reliability Diagrams (Seed 42)")
    ax1.set_xlabel("Mean Predicted Probability")
    ax1.set_ylabel("Empirical Positive Fraction")
    ax1.legend(loc="upper left", frameon=True, fontsize=6.8)
    ax1.grid(alpha=0.25)

    rows = sorted(bundle["summary"], key=lambda r: r["brier_mean"])
    names = [r["model"] for r in rows]
    means = [r["brier_mean"] for r in rows]
    stds = [r["brier_std"] for r in rows]
    colors = [PALETTE[n] for n in names]
    y = np.arange(len(names))
    ax2.barh(y, means, xerr=stds, color=colors, edgecolor="#1e293b", capsize=3, height=0.6)
    ax2.set_yticks(y)
    ax2.set_yticklabels(names)
    ax2.invert_yaxis()
    for i, m in enumerate(means):
        ax2.text(m + 0.002, i, f"{m:.4f}", va="center", fontsize=7.5)
    ax2.set_xlim(0, max(means) * 1.25)
    ax2.set_title("(b) Brier Score (Lower is Better)")
    ax2.set_xlabel("Brier Score (mean ± SD, 5 seeds)")
    ax2.grid(axis="x", alpha=0.25)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig3_calibration_brier.png")
    plt.close(fig)


def fig4_shap_comparison():
    df = pd.read_csv(TABLE_DIR / "shap_global_importance.csv")
    models = ["Logistic Regression", "Decision Tree", "Random Forest", "XGBoost", "MLP Neural Network"]
    pct_cols = [f"{m}_pct" for m in models]
    df["avg_pct"] = df[pct_cols].mean(axis=1)
    df = df.sort_values("avg_pct", ascending=True)

    fig, ax = plt.subplots(figsize=(8.0, 4.4))
    y = np.arange(len(df))
    h = 0.16
    for i, m in enumerate(models):
        ax.barh(y + (i - 2) * h, df[f"{m}_pct"], height=h, label=m, color=PALETTE[m], edgecolor="none")
    ax.set_yticks(y)
    ax.set_yticklabels(df["feature"])
    ax.set_xlabel("Normalized Global |SHAP| Attribution Share (%)")
    ax.set_title("Cross-Family Global SHAP Attribution Comparison (12 Semantic Features)")
    ax.legend(loc="lower right", frameon=True, ncol=2)
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig4_shap_global_comparison.png")
    plt.close(fig)


def fig5_shap_beeswarm(bundle: dict):
    data = np.load(LOG_DIR / "shap_seed42_arrays.npz", allow_pickle=True)
    feat_cols = list(data["feature_cols"])
    best = bundle["best_model"]
    key = "sv_" + best.lower().replace(" ", "_")
    sv = data[key]
    mean_abs = np.mean(np.abs(sv), axis=0)
    order = np.argsort(mean_abs)

    fig, ax = plt.subplots(figsize=(7.6, 4.2))
    rng = np.random.default_rng(42)
    for row_idx, f_idx in enumerate(order):
        vals = sv[:, f_idx]
        # Deterministic jitter
        y_jit = row_idx + rng.uniform(-0.24, 0.24, size=len(vals))
        colors = np.where(vals >= 0, "#d62728", "#1f77b4")
        ax.scatter(vals, y_jit, s=6, alpha=0.35, c=colors, linewidths=0)
    ax.axvline(0, color="#0f172a", lw=0.8)
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels([feat_cols[i] for i in order])
    ax.set_xlabel(f"Aggregated SHAP Value (Impact on Log-Odds / Output) — {best}")
    ax.set_title(f"Signed SHAP Attribution Distribution Across Held-Out Test Set (n={sv.shape[0]})")
    pos_patch = mpatches.Patch(color="#d62728", alpha=0.7, label="Increases P(>50K)")
    neg_patch = mpatches.Patch(color="#1f77b4", alpha=0.7, label="Decreases P(>50K)")
    ax.legend(handles=[pos_patch, neg_patch], loc="lower right", frameon=True)
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig5_shap_beeswarm_best.png")
    plt.close(fig)


def fig6_stability_and_faithfulness(bundle: dict):
    stab = pd.DataFrame(bundle["stability"])
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.5, 3.6))

    x = np.arange(len(stab))
    w = 0.26
    ax1.bar(x - w, stab["spearman_mean"], w, label="Seed Spearman ρ", color="#2563eb")
    ax1.bar(x, stab["jaccard_top5_mean"], w, label="Top-5 Jaccard", color="#16a34a")
    ax1.bar(x + w, stab["shap_vs_perm_spearman"], w, label="SHAP vs Perm. ρ", color="#f59e0b")
    ax1.set_xticks(x)
    ax1.set_xticklabels([m.replace(" ", "\n") for m in stab["model"]], fontsize=6.8)
    ax1.set_ylim(0, 1.12)
    ax1.set_ylabel("Agreement / Stability Score")
    ax1.set_title("(a) Attribution Stability & Agreement")
    ax1.legend(loc="lower left", frameon=True, fontsize=6.7)
    ax1.grid(axis="y", alpha=0.25)

    fc = bundle["faithfulness_curves"]
    for name in ["Logistic Regression", "Random Forest", "XGBoost", "MLP Neural Network"]:
        c = fc[name]
        ax2.plot(c["k"], c["shap_deletion_auc"], marker="o", markersize=3, lw=1.4, color=PALETTE[name], label=f"{name} (gap {c['faithfulness_gap']:.3f})")
    ax2.plot(fc["XGBoost"]["k"], fc["XGBoost"]["random_deletion_auc"], "k--", lw=1.0, label="XGBoost random deletion")
    ax2.set_xlabel("Top-k Semantic Features Masked")
    ax2.set_ylabel("ROC-AUC on Test Subset (n=400)")
    ax2.set_title("(b) Deletion Faithfulness Curves")
    ax2.legend(loc="lower left", frameon=True, fontsize=6.4)
    ax2.grid(alpha=0.25)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig6_attribution_stability_faithfulness.png")
    plt.close(fig)


def fig7_confusion_and_heatmap(bundle: dict):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.4, 3.5))
    best = bundle["best_model"]
    cm = np.asarray(bundle["confusion_matrices_seed42"][best], dtype=float)
    cm_norm = cm / cm.sum(axis=1, keepdims=True)
    im1 = ax1.imshow(cm_norm, cmap="Blues", vmin=0, vmax=1)
    for i in range(2):
        for j in range(2):
            ax1.text(j, i, f"{int(cm[i, j]):,}\n({cm_norm[i, j]*100:.1f}%)",
                     ha="center", va="center", color="white" if cm_norm[i, j] > 0.5 else "#0f172a", fontsize=8)
    ax1.set_xticks([0, 1])
    ax1.set_yticks([0, 1])
    ax1.set_xticklabels(["≤50K", ">50K"])
    ax1.set_yticklabels(["≤50K", ">50K"])
    ax1.set_xlabel("Predicted Class")
    ax1.set_ylabel("True Class")
    ax1.set_title(f"(a) {best} Confusion Matrix (n=16,281)")
    fig.colorbar(im1, ax=ax1, fraction=0.046, pad=0.04)

    cf = pd.read_csv(TABLE_DIR / "cross_family_shap_spearman.csv", index_col=0)
    short = [c.replace("Logistic Regression", "LR").replace("Decision Tree", "DT").replace("Random Forest", "RF").replace("XGBoost", "XGB").replace("MLP Neural Network", "MLP") for c in cf.columns]
    im2 = ax2.imshow(cf.to_numpy(), cmap="YlGnBu", vmin=0.4, vmax=1.0)
    for i in range(len(short)):
        for j in range(len(short)):
            val = cf.iloc[i, j]
            ax2.text(j, i, f"{val:.2f}", ha="center", va="center", color="white" if val > 0.78 else "#0f172a", fontsize=7.5)
    ax2.set_xticks(range(len(short)))
    ax2.set_yticks(range(len(short)))
    ax2.set_xticklabels(short)
    ax2.set_yticklabels(short)
    ax2.set_title("(b) Cross-Family SHAP Spearman ρ")
    fig.colorbar(im2, ax=ax2, fraction=0.046, pad=0.04)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig7_confusion_and_agreement.png")
    plt.close(fig)


def main():
    bundle = json.loads((LOG_DIR / "experiment_bundle.json").read_text(encoding="utf-8"))
    fig1_pipeline()
    fig2_roc_pr(bundle)
    fig3_calibration_brier(bundle)
    fig4_shap_comparison()
    fig5_shap_beeswarm(bundle)
    fig6_stability_and_faithfulness(bundle)
    fig7_confusion_and_heatmap(bundle)
    print(f"Generated 7 publication-grade 300 DPI figures in {FIG_DIR}")


if __name__ == "__main__":
    main()
