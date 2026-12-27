"""Reproducible multi-seed ML + SHAP explainability + statistical evaluation on UCI Adult Income."""

from __future__ import annotations

import itertools
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import shap
from scipy import stats
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
    precision_recall_curve,
)
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier
from sklearn.calibration import calibration_curve
from xgboost import XGBClassifier

ROOT = Path(r"d:\ResearchOS\research_projects\01_explainable_ml_tabular")
PROC = ROOT / "data" / "processed"
EXP_DIR = ROOT / "experiments"
LOG_DIR = EXP_DIR / "logs"
MODEL_DIR = EXP_DIR / "models"
TABLE_DIR = ROOT / "tables"
for d in (LOG_DIR, MODEL_DIR, TABLE_DIR):
    d.mkdir(parents=True, exist_ok=True)

SEEDS = [42, 101, 202, 303, 404]
NUMERIC_COLS = ["age", "education-num", "capital-gain", "capital-loss", "hours-per-week"]
# Drop 'fnlwgt' (survey weight) and 'education' (exact redundant string of 'education-num')
CATEGORICAL_COLS = ["workclass", "marital-status", "occupation", "relationship", "race", "sex", "native-country"]
FEATURE_COLS = NUMERIC_COLS + CATEGORICAL_COLS
TARGET_COL = "target"


def build_preprocessor() -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), NUMERIC_COLS),
            (
                "cat",
                Pipeline([
                    ("imp", SimpleImputer(strategy="most_frequent")),
                    ("ohe", OneHotEncoder(handle_unknown="ignore", sparse_output=False, min_frequency=0.01)),
                ]),
                CATEGORICAL_COLS,
            ),
        ],
        verbose_feature_names_out=True,
    )


def map_encoded_to_original(feature_names: list[str]) -> list[str]:
    mapped = []
    for name in feature_names:
        if name.startswith("num__"):
            mapped.append(name[len("num__"):])
        elif name.startswith("cat__"):
            rest = name[len("cat__"):]
            matched = next((c for c in CATEGORICAL_COLS if rest.startswith(c + "_")), rest)
            mapped.append(matched)
        else:
            mapped.append(name)
    return mapped


def aggregate_shap_by_original(shap_vals: np.ndarray, orig_map: list[str]) -> tuple[np.ndarray, list[str]]:
    """Sum signed SHAP contributions belonging to the same original semantic feature."""
    agg = np.zeros((shap_vals.shape[0], len(FEATURE_COLS)), dtype=float)
    col_to_idx = {c: i for i, c in enumerate(FEATURE_COLS)}
    for j, orig in enumerate(orig_map):
        if orig in col_to_idx:
            agg[:, col_to_idx[orig]] += shap_vals[:, j]
    return agg, FEATURE_COLS


def build_model(name: str, seed: int):
    if name == "Logistic Regression":
        return LogisticRegression(C=1.0, max_iter=1000, random_state=seed)
    if name == "Decision Tree":
        return DecisionTreeClassifier(max_depth=8, min_samples_leaf=20, random_state=seed)
    if name == "Random Forest":
        return RandomForestClassifier(n_estimators=150, max_depth=12, min_samples_leaf=5, n_jobs=-1, random_state=seed)
    if name == "XGBoost":
        return XGBClassifier(
            n_estimators=250, max_depth=6, learning_rate=0.08,
            subsample=0.8, colsample_bytree=0.8, eval_metric="logloss",
            tree_method="hist", n_jobs=-1, random_state=seed, verbosity=0,
        )
    if name == "MLP Neural Network":
        return MLPClassifier(hidden_layer_sizes=(64, 32), alpha=1e-3, early_stopping=True, max_iter=40, random_state=seed)
    raise ValueError(name)


def extract_shap_values(name: str, model, X_bg: np.ndarray, X_eval: np.ndarray) -> np.ndarray:
    if name == "Logistic Regression":
        explainer = shap.LinearExplainer(model, X_bg)
        vals = explainer.shap_values(X_eval)
        return np.asarray(vals)
    if name in ("Decision Tree", "Random Forest"):
        explainer = shap.TreeExplainer(model)
        vals = explainer.shap_values(X_eval)
        # sklearn classifiers can return (n, p, 2) or list[2]
        if isinstance(vals, list):
            return np.asarray(vals[1])
        vals = np.asarray(vals)
        if vals.ndim == 3:
            return vals[:, :, 1]
        return vals
    if name == "XGBoost":
        explainer = shap.TreeExplainer(model)
        vals = explainer.shap_values(X_eval)
        return np.asarray(vals)
    if name == "MLP Neural Network":
        # KernelSHAP on compact background for faithful model-agnostic SHAP
        bg_small = shap.kmeans(X_bg, 15)
        explainer = shap.KernelExplainer(lambda z: model.predict_proba(z)[:, 1], bg_small)
        vals = explainer.shap_values(X_eval, silent=True)
        return np.asarray(vals)
    raise ValueError(name)


def jaccard_topk(v1: np.ndarray, v2: np.ndarray, k: int = 5) -> float:
    s1 = set(np.argsort(v1)[-k:])
    s2 = set(np.argsort(v2)[-k:])
    return float(len(s1 & s2) / len(s1 | s2))


def compute_metrics(y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.5) -> dict:
    y_pred = (y_prob >= threshold).astype(int)
    return {
        "roc_auc": float(roc_auc_score(y_true, y_prob)),
        "pr_auc": float(average_precision_score(y_true, y_prob)),
        "f1": float(f1_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred)),
        "recall": float(recall_score(y_true, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "brier": float(brier_score_loss(y_true, y_prob)),
        "log_loss": float(log_loss(y_true, np.clip(y_prob, 1e-7, 1 - 1e-7))),
    }


def bootstrap_metric_ci(y_true: np.ndarray, y_prob: np.ndarray, metric_fn, n_boot: int = 1000, seed: int = 42) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    n = len(y_true)
    scores = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        if len(np.unique(y_true[idx])) < 2:
            continue
        scores.append(metric_fn(y_true[idx], y_prob[idx]))
    return float(np.percentile(scores, 2.5)), float(np.percentile(scores, 97.5))


def paired_bootstrap_diff(y_true: np.ndarray, p_a: np.ndarray, p_b: np.ndarray, metric_fn, n_boot: int = 1000, seed: int = 42) -> dict:
    rng = np.random.default_rng(seed)
    n = len(y_true)
    diffs = []
    obs = float(metric_fn(y_true, p_a) - metric_fn(y_true, p_b))
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        if len(np.unique(y_true[idx])) < 2:
            continue
        diffs.append(float(metric_fn(y_true[idx], p_a[idx]) - metric_fn(y_true[idx], p_b[idx])))
    diffs_arr = np.asarray(diffs)
    lo, hi = float(np.percentile(diffs_arr, 2.5)), float(np.percentile(diffs_arr, 97.5))
    # Two-sided bootstrap p-value around 0
    p_val = float(2 * min(np.mean(diffs_arr <= 0), np.mean(diffs_arr >= 0)))
    return {"diff": obs, "ci_low": lo, "ci_high": hi, "p_value": max(p_val, 1.0 / (n_boot + 1))}


def mcnemar_test(y_true: np.ndarray, y_pred_a: np.ndarray, y_pred_b: np.ndarray) -> dict:
    correct_a = y_pred_a == y_true
    correct_b = y_pred_b == y_true
    b = int(np.sum(correct_a & ~correct_b))
    c = int(np.sum(~correct_a & correct_b))
    if b + c == 0:
        return {"b": b, "c": c, "chi2": 0.0, "p_value": 1.0}
    chi2 = float(((abs(b - c) - 1) ** 2) / (b + c))
    p_val = float(1 - stats.chi2.cdf(chi2, df=1))
    return {"b": b, "c": c, "chi2": chi2, "p_value": p_val}


def main():
    t0_all = time.time()
    print("Loading cleaned UCI Adult official train/test splits...", flush=True)
    train_df = pd.read_csv(PROC / "adult_train_clean.csv")
    test_df = pd.read_csv(PROC / "adult_test_clean.csv")

    X_train_raw = train_df[FEATURE_COLS]
    y_train = train_df[TARGET_COL].to_numpy(dtype=int)
    X_test_raw = test_df[FEATURE_COLS]
    y_test = test_df[TARGET_COL].to_numpy(dtype=int)

    # Fit preprocessor STRICTLY on training set
    pre = build_preprocessor()
    X_train = pre.fit_transform(X_train_raw)
    X_test = pre.transform(X_test_raw)
    feature_names = list(pre.get_feature_names_out())
    orig_map = map_encoded_to_original(feature_names)
    joblib.dump(pre, MODEL_DIR / "preprocessor.joblib")
    print(f"Encoded shape: train={X_train.shape}, test={X_test.shape}, semantic_features={len(FEATURE_COLS)}", flush=True)

    # Fixed stratified test subset for SHAP + deletion faithfulness (apples-to-apples)
    rng = np.random.default_rng(42)
    pos_idx = np.where(y_test == 1)[0]
    neg_idx = np.where(y_test == 0)[0]
    shap_idx = np.concatenate([rng.choice(pos_idx, 100, replace=False), rng.choice(neg_idx, 300, replace=False)])
    rng.shuffle(shap_idx)
    mlp_shap_idx = shap_idx[:150]  # KernelSHAP subset (documented explicitly)
    bg_idx = rng.choice(len(X_train), 200, replace=False)
    X_bg = X_train[bg_idx]
    X_shap = X_test[shap_idx]
    y_shap = y_test[shap_idx]
    X_train_med = np.median(X_train, axis=0)

    model_names = ["Logistic Regression", "Decision Tree", "Random Forest", "XGBoost", "MLP Neural Network"]
    all_runs = []
    seed42_probs: dict[str, np.ndarray] = {}
    seed42_cms: dict[str, list] = {}
    seed42_curves: dict[str, dict] = {}
    shap_global_by_model_seed: dict[str, dict[int, np.ndarray]] = {m: {} for m in model_names}
    perm_global_by_model: dict[str, np.ndarray] = {}
    seed42_shap_raw_agg: dict[str, np.ndarray] = {}
    faithfulness_curves: dict[str, dict] = {}

    for name in model_names:
        print(f"\n=== Model: {name} ===", flush=True)
        for seed in SEEDS:
            model = build_model(name, seed)
            t0 = time.perf_counter()
            model.fit(X_train, y_train)
            train_time = time.perf_counter() - t0

            t1 = time.perf_counter()
            y_prob = model.predict_proba(X_test)[:, 1]
            inf_ms_per_1k = (time.perf_counter() - t1) * 1000.0 * (1000.0 / len(X_test))

            metrics = compute_metrics(y_test, y_prob)
            metrics.update({"model": name, "seed": seed, "train_time_s": train_time, "inference_ms_per_1k": inf_ms_per_1k})
            all_runs.append(metrics)
            print(
                f"  seed={seed}: ROC-AUC={metrics['roc_auc']:.4f} PR-AUC={metrics['pr_auc']:.4f} "
                f"F1={metrics['f1']:.4f} Brier={metrics['brier']:.4f} time={train_time:.2f}s",
                flush=True,
            )

            # SHAP values across seeds (for MLP compute on seeds 42, 101, 202 for speed & disclose)
            if name != "MLP Neural Network" or seed in (42, 101, 202):
                t_s = time.perf_counter()
                eval_X = X_test[mlp_shap_idx] if name == "MLP Neural Network" else X_shap
                sv_enc = extract_shap_values(name, model, X_bg, eval_X)
                sv_agg, _ = aggregate_shap_by_original(sv_enc, orig_map)
                global_abs = np.mean(np.abs(sv_agg), axis=0)
                shap_global_by_model_seed[name][seed] = global_abs
                print(f"    SHAP computed ({eval_X.shape[0]} rows) in {time.perf_counter() - t_s:.2f}s", flush=True)
                if seed == 42:
                    seed42_shap_raw_agg[name] = sv_agg

            if seed == 42:
                seed42_probs[name] = y_prob
                seed42_cms[name] = confusion_matrix(y_test, (y_prob >= 0.5).astype(int)).tolist()
                fpr, tpr, _ = roc_curve(y_test, y_prob)
                prec, rec, _ = precision_recall_curve(y_test, y_prob)
                prob_true, prob_pred = calibration_curve(y_test, y_prob, n_bins=10, strategy="uniform")
                # Downsample curves cleanly for JSON storage
                step_r = max(1, len(fpr) // 250)
                step_p = max(1, len(prec) // 250)
                seed42_curves[name] = {
                    "fpr": fpr[::step_r].round(5).tolist(),
                    "tpr": tpr[::step_r].round(5).tolist(),
                    "precision": prec[::step_p].round(5).tolist(),
                    "recall": rec[::step_p].round(5).tolist(),
                    "cal_true": prob_true.round(5).tolist(),
                    "cal_pred": prob_pred.round(5).tolist(),
                }
                joblib.dump(model, MODEL_DIR / f"{name.lower().replace(' ', '_')}_seed42.joblib")

                # Permutation importance on same held-out subset (n=800)
                pi = permutation_importance(model, X_shap, y_shap, n_repeats=5, random_state=42, scoring="roc_auc", n_jobs=-1)
                pi_agg = np.zeros(len(FEATURE_COLS), dtype=float)
                col_to_idx = {c: i for i, c in enumerate(FEATURE_COLS)}
                for j, orig in enumerate(orig_map):
                    if orig in col_to_idx:
                        pi_agg[col_to_idx[orig]] += max(0.0, float(pi.importances_mean[j]))
                perm_global_by_model[name] = pi_agg

                # Deletion faithfulness curve (top-k SHAP features replaced with training median)
                ranked = np.argsort(shap_global_by_model_seed[name][42])[::-1]
                shap_aucs = []
                rand_aucs_all = []
                for k in range(len(FEATURE_COLS) + 1):
                    X_mod = X_shap.copy()
                    drop_origs = {FEATURE_COLS[i] for i in ranked[:k]}
                    drop_cols = [j for j, o in enumerate(orig_map) if o in drop_origs]
                    if drop_cols:
                        X_mod[:, drop_cols] = X_train_med[drop_cols]
                    shap_aucs.append(float(roc_auc_score(y_shap, model.predict_proba(X_mod)[:, 1])))

                rng_f = np.random.default_rng(42)
                for _rep in range(5):
                    perm_order = rng_f.permutation(len(FEATURE_COLS))
                    rep_aucs = []
                    for k in range(len(FEATURE_COLS) + 1):
                        X_mod = X_shap.copy()
                        drop_origs = {FEATURE_COLS[i] for i in perm_order[:k]}
                        drop_cols = [j for j, o in enumerate(orig_map) if o in drop_origs]
                        if drop_cols:
                            X_mod[:, drop_cols] = X_train_med[drop_cols]
                        rep_aucs.append(float(roc_auc_score(y_shap, model.predict_proba(X_mod)[:, 1])))
                    rand_aucs_all.append(rep_aucs)
                rand_mean = np.mean(rand_aucs_all, axis=0)
                faithfulness_curves[name] = {
                    "k": list(range(len(FEATURE_COLS) + 1)),
                    "shap_deletion_auc": [round(x, 5) for x in shap_aucs],
                    "random_deletion_auc": [round(float(x), 5) for x in rand_mean],
                    "shap_auc_area": float(np.trapezoid(shap_aucs, dx=1 / len(FEATURE_COLS))),
                    "random_auc_area": float(np.trapezoid(rand_mean, dx=1 / len(FEATURE_COLS))),
                    "faithfulness_gap": float(np.trapezoid(rand_mean, dx=1 / len(FEATURE_COLS)) - np.trapezoid(shap_aucs, dx=1 / len(FEATURE_COLS))),
                }

    # Save raw run logs
    runs_df = pd.DataFrame(all_runs)
    runs_df.to_csv(LOG_DIR / "all_seed_runs.csv", index=False)

    # Aggregate summary table (mean ± std across 5 seeds + seed-42 bootstrap 95% CIs)
    summary_rows = []
    for name in model_names:
        sub = runs_df[runs_df["model"] == name]
        row = {"model": name}
        for col in ["roc_auc", "pr_auc", "f1", "precision", "recall", "balanced_accuracy", "accuracy", "brier", "log_loss", "train_time_s", "inference_ms_per_1k"]:
            row[f"{col}_mean"] = float(sub[col].mean())
            row[f"{col}_std"] = float(sub[col].std(ddof=1))
        lo, hi = bootstrap_metric_ci(y_test, seed42_probs[name], roc_auc_score, n_boot=1000, seed=42)
        pr_lo, pr_hi = bootstrap_metric_ci(y_test, seed42_probs[name], average_precision_score, n_boot=1000, seed=42)
        f1_lo, f1_hi = bootstrap_metric_ci(y_test, (seed42_probs[name] >= 0.5).astype(int), f1_score, n_boot=1000, seed=42)
        row["roc_auc_ci95"] = [round(lo, 5), round(hi, 5)]
        row["pr_auc_ci95"] = [round(pr_lo, 5), round(pr_hi, 5)]
        row["f1_ci95"] = [round(f1_lo, 5), round(f1_hi, 5)]
        summary_rows.append(row)

    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_csv(TABLE_DIR / "model_comparison_summary.csv", index=False)

    # Cross-seed SHAP stability
    stability_rows = []
    for name in model_names:
        vecs = shap_global_by_model_seed[name]
        seeds_used = sorted(vecs.keys())
        rhos, jac5s, jac8s = [], [], []
        for s1, s2 in itertools.combinations(seeds_used, 2):
            rho, _ = stats.spearmanr(vecs[s1], vecs[s2])
            rhos.append(float(rho))
            jac5s.append(jaccard_topk(vecs[s1], vecs[s2], k=5))
            jac8s.append(jaccard_topk(vecs[s1], vecs[s2], k=8))
        pi_rho, _ = stats.spearmanr(vecs[42], perm_global_by_model[name])
        stability_rows.append({
            "model": name,
            "n_seeds_shap": len(seeds_used),
            "n_eval_rows": 150 if name == "MLP Neural Network" else 400,
            "spearman_mean": float(np.mean(rhos)),
            "spearman_std": float(np.std(rhos, ddof=1)) if len(rhos) > 1 else 0.0,
            "jaccard_top5_mean": float(np.mean(jac5s)),
            "jaccard_top8_mean": float(np.mean(jac8s)),
            "shap_vs_perm_spearman": float(pi_rho),
            "faithfulness_gap": faithfulness_curves[name]["faithfulness_gap"],
        })
    stability_df = pd.DataFrame(stability_rows)
    stability_df.to_csv(TABLE_DIR / "explainability_stability.csv", index=False)

    # Cross-family SHAP Spearman matrix (seed 42)
    cross_family = pd.DataFrame(index=model_names, columns=model_names, dtype=float)
    for m1 in model_names:
        for m2 in model_names:
            rho, _ = stats.spearmanr(shap_global_by_model_seed[m1][42], shap_global_by_model_seed[m2][42])
            cross_family.loc[m1, m2] = round(float(rho), 4)
    cross_family.to_csv(TABLE_DIR / "cross_family_shap_spearman.csv")

    # Save global SHAP table (normalized % share per model for clean visual comparison)
    shap_table = pd.DataFrame({"feature": FEATURE_COLS})
    for name in model_names:
        v = shap_global_by_model_seed[name][42]
        shap_table[f"{name}_abs"] = v
        shap_table[f"{name}_pct"] = (v / (v.sum() or 1.0)) * 100.0
    shap_table.to_csv(TABLE_DIR / "shap_global_importance.csv", index=False)

    # Statistical comparisons: Best model (by mean ROC-AUC) vs every other model
    best_model = summary_df.sort_values("roc_auc_mean", ascending=False).iloc[0]["model"]
    n_comp = len(model_names) - 1
    alpha_bonf = 0.05 / n_comp
    stat_rows = []
    for other in model_names:
        if other == best_model:
            continue
        roc_diff = paired_bootstrap_diff(y_test, seed42_probs[best_model], seed42_probs[other], roc_auc_score, n_boot=1000, seed=42)
        pr_diff = paired_bootstrap_diff(y_test, seed42_probs[best_model], seed42_probs[other], average_precision_score, n_boot=1000, seed=42)
        mc = mcnemar_test(y_test, (seed42_probs[best_model] >= 0.5).astype(int), (seed42_probs[other] >= 0.5).astype(int))
        # Paired Cohen's d across 5 seeds for ROC-AUC & Brier
        a_auc = runs_df[runs_df["model"] == best_model].sort_values("seed")["roc_auc"].to_numpy()
        b_auc = runs_df[runs_df["model"] == other].sort_values("seed")["roc_auc"].to_numpy()
        d_auc = float(np.mean(a_auc - b_auc) / (np.std(a_auc - b_auc, ddof=1) + 1e-12))
        a_brier = runs_df[runs_df["model"] == best_model].sort_values("seed")["brier"].to_numpy()
        b_brier = runs_df[runs_df["model"] == other].sort_values("seed")["brier"].to_numpy()
        d_brier = float(np.mean(b_brier - a_brier) / (np.std(b_brier - a_brier, ddof=1) + 1e-12))
        stat_rows.append({
            "reference_model": best_model,
            "comparison_model": other,
            "roc_auc_diff": roc_diff["diff"],
            "roc_auc_diff_ci95": [roc_diff["ci_low"], roc_diff["ci_high"]],
            "roc_auc_boot_p": roc_diff["p_value"],
            "pr_auc_diff": pr_diff["diff"],
            "pr_auc_diff_ci95": [pr_diff["ci_low"], pr_diff["ci_high"]],
            "pr_auc_boot_p": pr_diff["p_value"],
            "mcnemar_b": mc["b"],
            "mcnemar_c": mc["c"],
            "mcnemar_chi2": mc["chi2"],
            "mcnemar_p": mc["p_value"],
            "cohens_d_roc_auc_seeds": d_auc,
            "cohens_d_brier_gain_seeds": d_brier,
            "bonferroni_alpha": alpha_bonf,
            "significant_roc_auc_bonf": bool(roc_diff["p_value"] < alpha_bonf),
            "significant_mcnemar_bonf": bool(mc["p_value"] < alpha_bonf),
        })
    stats_df = pd.DataFrame(stat_rows)
    stats_df.to_csv(TABLE_DIR / "statistical_comparisons.csv", index=False)

    # Save rich JSON bundle for figure generation & manuscript synthesis
    np.savez_compressed(
        LOG_DIR / "shap_seed42_arrays.npz",
        X_shap=X_shap,
        y_shap=y_shap,
        feature_cols=np.array(FEATURE_COLS),
        **{f"sv_{m.lower().replace(' ', '_')}": v for m, v in seed42_shap_raw_agg.items()},
    )
    bundle = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total_runtime_s": round(time.time() - t0_all, 2),
        "dataset": "UCI Adult Income (adult.data / adult.test)",
        "train_rows": int(len(train_df)),
        "test_rows": int(len(test_df)),
        "encoded_features": int(X_train.shape[1]),
        "semantic_features": FEATURE_COLS,
        "seeds": SEEDS,
        "best_model": best_model,
        "summary": summary_rows,
        "stability": stability_rows,
        "cross_family_spearman": cross_family.to_dict(),
        "statistical_comparisons": stat_rows,
        "confusion_matrices_seed42": seed42_cms,
        "curves_seed42": seed42_curves,
        "faithfulness_curves": faithfulness_curves,
    }
    (LOG_DIR / "experiment_bundle.json").write_text(json.dumps(bundle, indent=2), encoding="utf-8")
    print(f"\n=== DONE in {bundle['total_runtime_s']}s | Best model: {best_model} ===")
    print(summary_df[["model", "roc_auc_mean", "pr_auc_mean", "f1_mean", "brier_mean", "train_time_s_mean"]].to_string(index=False))
    print("\nExplainability stability:")
    print(stability_df.to_string(index=False))


if __name__ == "__main__":
    main()
