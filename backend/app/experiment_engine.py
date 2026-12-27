"""Deterministic, bounded statistical tests and CPU baseline models.

Only predefined methods are executable. No user-supplied Python or shell code is run.
"""
from __future__ import annotations

import math
import platform
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version

from app.dataset_analysis import _iter_rows


def _package_version(name: str) -> str | None:
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def _number(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def _run_statistical(config: dict, rows: list[dict]) -> dict:
    from scipy import stats

    method = config["experiment_type"]
    parameters = config.get("parameters", {})
    requested_alpha = float(parameters.get("alpha", 0.05))
    comparison_count = int(parameters.get("comparison_count", 1))
    correction = parameters.get("correction", "none")
    if not 0.0001 <= requested_alpha <= 0.2:
        raise ValueError("alpha must be between 0.0001 and 0.2")
    if not 1 <= comparison_count <= 1000:
        raise ValueError("comparison_count must be between 1 and 1,000")
    if correction not in {"none", "bonferroni"}:
        raise ValueError("correction must be none or bonferroni")
    alpha = requested_alpha / comparison_count if correction == "bonferroni" else requested_alpha

    if method in {"independent_t_test", "mann_whitney_u"}:
        outcome, group = config.get("outcome_column"), config.get("group_column")
        if not outcome or not group:
            raise ValueError("outcome_column and group_column are required")
        labels = sorted({str(row.get(group)) for row in rows if row.get(group) is not None})
        if len(labels) != 2:
            raise ValueError("The selected group column must contain exactly two non-missing groups")
        groups = [[_number(row.get(outcome)) for row in rows if str(row.get(group)) == label] for label in labels]
        groups = [[value for value in values if value is not None] for values in groups]
        if min(map(len, groups)) < 2:
            raise ValueError("Each comparison group must contain at least two numeric observations")
        if method == "independent_t_test":
            test = stats.ttest_ind(groups[0], groups[1], equal_var=False)
            effect = (sum(groups[0]) / len(groups[0]) - sum(groups[1]) / len(groups[1]))
            variance = (((len(groups[0])-1)*stats.tvar(groups[0])) + ((len(groups[1])-1)*stats.tvar(groups[1]))) / (len(groups[0])+len(groups[1])-2)
            cohens_d = effect / math.sqrt(variance) if variance > 0 else None
            var_a, var_b = stats.tvar(groups[0]), stats.tvar(groups[1])
            term_a, term_b = var_a / len(groups[0]), var_b / len(groups[1])
            if term_a + term_b <= 0:
                raise ValueError("The outcome has zero variance in both groups; a t-test is undefined")
            standard_error = math.sqrt(term_a + term_b)
            degrees = (term_a + term_b) ** 2 / ((term_a ** 2 / (len(groups[0])-1)) + (term_b ** 2 / (len(groups[1])-1)))
            critical = float(stats.t.ppf(1 - alpha / 2, degrees))
            confidence_interval = [effect - critical * standard_error, effect + critical * standard_error]
            name = "Welch independent-samples t-test"
            statistic, pvalue = float(test.statistic), float(test.pvalue)
            details = {"mean_difference": effect, "cohens_d": cohens_d,
                       "confidence_interval": confidence_interval, "confidence_level": 1 - alpha,
                       "welch_degrees_of_freedom": degrees}
        else:
            test = stats.mannwhitneyu(groups[0], groups[1], alternative="two-sided")
            statistic, pvalue = float(test.statistic), float(test.pvalue)
            name = "Mann–Whitney U test"
            details = {"rank_biserial_correlation": 1 - (2 * statistic) / (len(groups[0]) * len(groups[1]))}
        return {"method": method, "test_name": name, "groups": labels,
                "sample_sizes": [len(values) for values in groups], "statistic": statistic,
                "p_value": pvalue, "requested_alpha": requested_alpha, "effective_alpha": alpha,
                "correction": correction, "comparison_count": comparison_count, "reject_null": pvalue < alpha,
                "effect": details, "interpretation": "Statistical significance is not proof of causation or practical importance."}

    if method == "paired_t_test":
        first, second = config.get("first_column"), config.get("second_column")
        if not first or not second:
            raise ValueError("first_column and second_column are required")
        pairs = [(_number(row.get(first)), _number(row.get(second))) for row in rows]
        pairs = [(a, b) for a, b in pairs if a is not None and b is not None]
        if len(pairs) < 2:
            raise ValueError("At least two complete paired observations are required")
        left, right = zip(*pairs)
        test = stats.ttest_rel(left, right)
        differences = [a-b for a,b in pairs]
        sd = stats.tstd(differences)
        if not sd or not math.isfinite(float(sd)):
            raise ValueError("Paired differences have zero or undefined variance; a paired t-test is undefined")
        mean_difference = float(stats.tmean(differences))
        effect = mean_difference / sd if sd else None
        standard_error = float(sd / math.sqrt(len(differences))) if sd else 0.0
        critical = float(stats.t.ppf(1 - alpha / 2, len(differences) - 1))
        pvalue = float(test.pvalue)
        return {"method": method, "test_name": "Paired-samples t-test", "n_pairs": len(pairs),
                "statistic": float(test.statistic), "p_value": pvalue,
                "requested_alpha": requested_alpha, "effective_alpha": alpha,
                "correction": correction, "comparison_count": comparison_count,
                "reject_null": pvalue < alpha, "mean_paired_difference": mean_difference,
                "confidence_interval": [mean_difference - critical * standard_error, mean_difference + critical * standard_error],
                "confidence_level": 1 - alpha, "cohens_dz": effect,
                "interpretation": "Paired association is not proof of causation."}

    if method in {"pearson_correlation", "spearman_correlation"}:
        first, second = config.get("first_column"), config.get("second_column")
        if not first or not second:
            raise ValueError("first_column and second_column are required")
        pairs = [(_number(row.get(first)), _number(row.get(second))) for row in rows]
        pairs = [(a, b) for a,b in pairs if a is not None and b is not None]
        if len(pairs) < 3:
            raise ValueError("At least three complete pairs are required")
        left, right = zip(*pairs)
        test = stats.pearsonr(left, right) if method == "pearson_correlation" else stats.spearmanr(left, right)
        pvalue = float(test.pvalue)
        coefficient = float(test.statistic)
        confidence_interval = None
        if method == "pearson_correlation" and len(pairs) > 3:
            clipped = min(max(coefficient, -0.999999999), 0.999999999)
            z_value = math.atanh(clipped)
            standard_error = 1 / math.sqrt(len(pairs) - 3)
            critical = float(stats.norm.ppf(1 - alpha / 2))
            confidence_interval = [math.tanh(z_value - critical * standard_error),
                                  math.tanh(z_value + critical * standard_error)]
        if not math.isfinite(pvalue) or not math.isfinite(coefficient):
            raise ValueError("Correlation is undefined for constant or non-finite input columns")
        return {"method": method, "test_name": "Pearson correlation" if method == "pearson_correlation" else "Spearman rank correlation",
                "n": len(pairs), "coefficient": coefficient,
                "p_value": pvalue, "requested_alpha": requested_alpha, "effective_alpha": alpha,
                "correction": correction, "comparison_count": comparison_count, "reject_null": pvalue < alpha,
                "confidence_interval": confidence_interval,
                "confidence_level": 1 - alpha if confidence_interval else None,
                "interpretation": "Correlation does not establish causation."}

    if method == "chi_square":
        first, second = config.get("first_column"), config.get("second_column")
        if not first or not second:
            raise ValueError("first_column and second_column are required")
        left_labels = sorted({str(row[first]) for row in rows if row.get(first) is not None})
        right_labels = sorted({str(row[second]) for row in rows if row.get(second) is not None})
        if len(left_labels) < 2 or len(right_labels) < 2:
            raise ValueError("Both categorical columns must have at least two categories")
        table = [[sum(1 for row in rows if str(row.get(first)) == a and str(row.get(second)) == b) for b in right_labels] for a in left_labels]
        test = stats.chi2_contingency(table, correction=False)
        pvalue = float(test.pvalue)
        total = sum(sum(row) for row in table)
        denominator = total * min(len(left_labels) - 1, len(right_labels) - 1)
        cramers_v = math.sqrt(float(test.statistic) / denominator) if denominator > 0 else None
        return {"method": method, "test_name": "Pearson chi-square test of independence",
                "n": total, "statistic": float(test.statistic), "cramers_v": cramers_v,
                "degrees_of_freedom": int(test.dof), "p_value": pvalue,
                "requested_alpha": requested_alpha, "effective_alpha": alpha,
                "correction": correction, "comparison_count": comparison_count,
                "reject_null": pvalue < alpha, "expected_frequencies": test.expected_freq.tolist(),
                "warnings": ["Inspect expected cell counts; sparse tables may violate chi-square approximation assumptions."]}

    raise ValueError("Unsupported statistical test")


def _run_baseline(config: dict, rows: list[dict], split: dict) -> dict:
    import numpy as np
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.impute import SimpleImputer
    from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, mean_absolute_error, mean_squared_error, r2_score
    from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor

    features = config.get("feature_columns") or []
    target = config.get("target_column")
    if not features or not target or target in features:
        raise ValueError("Provide feature_columns and a separate target_column")
    if split.get("target_column") != target or set(split.get("feature_columns", [])) != set(features):
        raise ValueError("The approved split manifest must match this experiment's target and feature columns")
    train_ids = split["row_indices"]["train"]
    validation_ids = split["row_indices"]["validation"]
    test_ids = split["row_indices"]["test"]
    if max(train_ids + validation_ids + test_ids) >= len(rows):
        raise ValueError("Split manifest row indices do not match this dataset version")

    def encode_row(row):
        result = {}
        for name in features:
            value = row.get(name)
            if value is None or str(value).strip().casefold() in {"", "na", "n/a", "null", "none", "nan"}:
                result[name] = np.nan
            else:
                number = _number(value)
                result[name] = number if number is not None else str(value)
        return result

    vectorizer = DictVectorizer(sparse=False)
    train_rows = [rows[index] for index in train_ids]
    validation_rows = [rows[index] for index in validation_ids]
    test_rows = [rows[index] for index in test_ids]
    x_train = vectorizer.fit_transform([encode_row(row) for row in train_rows])
    x_validation = vectorizer.transform([encode_row(row) for row in validation_rows])
    x_test = vectorizer.transform([encode_row(row) for row in test_rows])
    imputer = SimpleImputer(strategy="median")
    x_train = imputer.fit_transform(x_train)
    x_validation = imputer.transform(x_validation)
    x_test = imputer.transform(x_test)
    y_all = [row.get(target) for row in rows]
    if any(value is None for value in y_all):
        raise ValueError("Missing target values are not permitted in baseline model runs; define an exclusion rule in the protocol")
    is_classification = config["experiment_type"] == "classification_baseline"
    if is_classification:
        labels = sorted({str(value) for value in y_all})
        if len(labels) < 2:
            raise ValueError("Classification target must contain at least two classes")
        y_all = np.asarray([str(value) for value in y_all])
        model = RandomForestClassifier(n_estimators=200, max_depth=16, min_samples_leaf=2,
                                       max_features="sqrt", max_samples=0.8,
                                       random_state=config["seed"], n_jobs=1, class_weight="balanced")
    else:
        y_all = np.asarray([_number(value) for value in y_all], dtype=float)
        if np.isnan(y_all).any():
            raise ValueError("Regression target must contain only numeric values")
        model = RandomForestRegressor(n_estimators=200, max_depth=16, min_samples_leaf=2,
                                      max_features=1.0, max_samples=0.8,
                                      random_state=config["seed"], n_jobs=1)
    model.fit(x_train, y_all[train_ids])

    def score(indices):
        matrix = x_validation if indices is validation_ids else x_test
        prediction = model.predict(matrix)
        truth = y_all[indices]
        if is_classification:
            return {"count": len(indices), "accuracy": float(accuracy_score(truth, prediction)),
                    "macro_f1": float(f1_score(truth, prediction, average="macro", zero_division=0)),
                    "confusion_matrix": confusion_matrix(truth, prediction, labels=sorted(set(y_all))).tolist(),
                    "labels": sorted(set(y_all))}
        return {"count": len(indices), "mae": float(mean_absolute_error(truth, prediction)),
                "rmse": float(mean_squared_error(truth, prediction) ** 0.5),
                "r2": float(r2_score(truth, prediction)) if len(indices) > 1 else None}

    return {"method": config["experiment_type"], "model": "RandomForestClassifier" if is_classification else "RandomForestRegressor",
            "features": features, "target": target, "training": {"count": len(train_ids)},
            "validation_metrics": score(validation_ids), "test_metrics": score(test_ids),
            "warnings": ["This is a baseline, not a tuned or externally validated model.",
                         "Review class balance, feature leakage, temporal/group split suitability and domain-specific metrics.",
                         "No hyperparameter tuning or causal inference is performed."]}


def run_experiment(config: dict, dataset_path: str, split_manifest: dict | None = None) -> tuple[dict, dict]:
    from pathlib import Path

    rows = list(_iter_rows(Path(dataset_path), 100_000))
    if not rows:
        raise ValueError("Dataset contains no readable rows")
    method = config["experiment_type"]
    if method in {"classification_baseline", "regression_baseline"}:
        if len(rows) > 50_000:
            raise ValueError("CPU baseline experiments are limited to 50,000 rows per run")
        if not split_manifest:
            raise ValueError("An approved, persisted split manifest is required for baseline model experiments")
        result = _run_baseline(config, rows, split_manifest)
    else:
        result = _run_statistical(config, rows)
    manifest = {
        "dataset_sha256": config["dataset_sha256"],
        "dataset_id": config["dataset_id"],
        "experiment_config_sha256": config["config_sha256"],
        "seed": config["seed"],
        "python_version": platform.python_version(),
        "scipy_version": _package_version("scipy"),
        "scikit_learn_version": _package_version("scikit-learn"),
        "execution_mode": "bounded_predefined_cpu_analysis",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "reproducibility_notes": ["The exact dataset bytes and experiment configuration are recorded.",
                                  "Results can vary across library versions and CPU implementations; reproduce with the recorded environment."],
    }
    return result, manifest
