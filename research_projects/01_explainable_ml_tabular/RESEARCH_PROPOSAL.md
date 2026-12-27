# Research Proposal & Preregistered Protocol — Topic 1

## Title
**Accuracy–Explainability Stability Trade-offs in Tabular Classification: A Multi-Seed Empirical Evaluation of Linear, Ensemble, and Neural Models with SHAP Attribution Analysis on Census Income Data**

## Protocol Metadata
- **Domain:** Explainable Artificial Intelligence (XAI) / Tabular Machine Learning
- **Dataset:** UCI Adult (Census Income), DOI: `10.24432/C5XW20`, License: `CC BY 4.0`
- **Official Split:** Train = `32,561` rows (`adult.data`); Test = `16,281` rows (`adult.test`)
- **Random Seeds:** `[42, 101, 202, 303, 404]`
- **Status:** Preregistered prior to experimental execution

## Research Problem & Motivation
High-stakes tabular classification increasingly pairs gradient-boosted ensembles or neural networks with post-hoc SHAP explanations to justify individual and global decisions. However, common empirical studies report a single SHAP ranking from one random seed and one tree model, leaving three critical questions under-quantified:
1. Are global SHAP attributions stable across random training seeds?
2. Do different model families agree on which semantic features drive predictions?
3. Do SHAP rankings faithfully reflect predictive reliance when top-ranked features are masked?

## Research Objectives
1. Compare five distinct model families (`Logistic Regression`, `Decision Tree`, `Random Forest`, `XGBoost`, and `MLP Neural Network`) on an imbalanced mixed-type tabular benchmark using official held-out evaluation.
2. Quantify predictive discrimination, calibration, and computational cost (`ROC-AUC`, `PR-AUC`, `F1`, `Balanced Accuracy`, `Brier Score`, `Log-Loss`, training time, inference latency).
3. Quantify post-hoc explanation stability (`Spearman ρ`, `Top-5/Top-8 Jaccard` across seeds), cross-family agreement (`SHAP` vs `SHAP`), method agreement (`SHAP` vs `Permutation Importance`), and deletion faithfulness (`Deletion AUC gap`).
4. Apply formal statistical inference (`paired bootstrap 95% CIs`, `McNemar's test`, `paired Cohen's d`, `Bonferroni-adjusted α = 0.0125`).

## Research Questions & Hypotheses
- **RQ1 (Predictive Trade-off):** Do gradient-boosted trees significantly outperform linear, bagging, and neural baselines in both discrimination (`ROC-AUC`, `PR-AUC`) and probability calibration (`Brier Score`)?
  - *H1:* `XGBoost` achieves significantly higher test `ROC-AUC` and lower `Brier Score` than `Logistic Regression`, `Decision Tree`, and `Random Forest` (Bonferroni-adjusted `p < 0.0125`).
- **RQ2 (Attribution Stability):** How stable are semantic-level global SHAP rankings across random seeds for deterministic linear/tree models versus stochastic ensemble/neural models?
  - *H2:* Linear and tree-based ensembles exhibit high rank stability (`Spearman ρ ≥ 0.90`), whereas deeper stochastic neural networks show greater cross-seed variance.
- **RQ3 (Disagreement & Faithfulness):** Do SHAP rankings agree across model families and with model-agnostic permutation importance, and do they outperform random feature masking in deletion faithfulness?
  - *H3:* Cross-family rank correlations are positive (`ρ > 0.60`) yet imperfect due to differing inductive biases; top-SHAP deletion degrades `ROC-AUC` substantially faster than random deletion.

## Identified Research Gap
Verified literature (`verified_references.json`, 27 references) establishes (a) the dominance of tree ensembles on tabular data (Grinsztajn et al., 2022; Shwartz-Ziv & Armon, 2021), (b) the theoretical power and estimation challenges of Shapley attributions (Lundberg & Lee, 2017; Lundberg et al., 2020; Sundararajan & Najmi, 2019; PNAS, 2024), and (c) the disagreement problem and adversarial vulnerability of post-hoc explanations (Krishna et al., 2023; Slack et al., 2020). Existing applied Adult Income studies frequently report **only accuracy and a single visual SHAP bar chart**. This controlled benchmark jointly reports **multi-seed performance + calibration + semantic-aggregated cross-seed SHAP stability + SHAP/permutation agreement + deletion faithfulness + Bonferroni-corrected significance tests** inside a single fully traceable pipeline.

## Preprocessing & Leakage-Prevention Protocol
1. Exclude `fnlwgt` (Census sampling weight, not an intrinsic individual attribute).
2. Exclude redundant text column `education` (exact 1:1 ordinal mapping already present in `education-num`).
3. Fit `SimpleImputer` (`median` numeric, `most_frequent` categorical), `StandardScaler`, and `OneHotEncoder(min_frequency=0.01, handle_unknown="ignore")` **strictly on the official training split**.
4. Audit exact duplicates and train/test feature overlap before modeling.
5. Aggregate encoded one-hot SHAP attributions back to the **12 original semantic features** for apples-to-apples cross-family comparison.

## Limitations & Ethics
- **Dataset bias & fairness:** The 1994 U.S. Census Adult dataset encodes historical demographic disparities (`sex`, `race`). It is used strictly as an academic ML/XAI benchmark—not for real-world credit, hiring, or eligibility decisions.
- **Post-hoc caveats:** SHAP values measure model-output attributions under a chosen background distribution, **not causal effects**.
- **Single-dataset scope:** Findings characterize mixed-type tabular income prediction and require multi-dataset replication before broad generalization.
