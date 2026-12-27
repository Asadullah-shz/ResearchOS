"""Dataset integrity, leakage diagnostics and deterministic split manifests."""
from __future__ import annotations

import hashlib
import json
import random
from collections import Counter

from app.dataset_analysis import _iter_rows


def inspect_dataset(path: str, schema: dict, max_rows: int = 100_000, target_column: str | None = None) -> dict:
    rows = list(_iter_rows(__import__("pathlib").Path(path), max_rows))
    if not rows:
        raise ValueError("Dataset contains no readable rows")
    columns = [column["name"] for column in schema["columns"]]
    row_hashes = Counter(
        hashlib.sha256(json.dumps(row, sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()
        for row in rows
    )
    duplicate_rows = sum(count - 1 for count in row_hashes.values() if count > 1)
    duplicate_groups = sum(1 for count in row_hashes.values() if count > 1)
    duplicate_multiplicity_max = max(row_hashes.values())
    feature_duplicate_diagnostics = {"target_column": target_column, "feature_duplicate_group_count": 0,
                                     "conflicting_target_group_count": 0, "same_target_duplicate_row_count": 0}
    if target_column:
        if target_column not in columns:
            raise ValueError(f"Unknown target column for duplicate diagnostics: {target_column}")
        feature_columns = [name for name in columns if name != target_column]
        grouped_targets = {}
        for row in rows:
            key = hashlib.sha256(json.dumps({name: row.get(name) for name in feature_columns},
                                            sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()
            grouped_targets.setdefault(key, []).append(str(row.get(target_column)))
        repeated = [values for values in grouped_targets.values() if len(values) > 1]
        feature_duplicate_diagnostics.update({
            "feature_duplicate_group_count": len(repeated),
            "conflicting_target_group_count": sum(1 for values in repeated if len(set(values)) > 1),
            "same_target_duplicate_row_count": sum(len(values) - 1 for values in repeated if len(set(values)) == 1),
        })
    missing = {name: sum(1 for row in rows if row.get(name) is None or str(row.get(name)).strip().casefold() in {"", "na", "n/a", "null", "none", "nan"}) for name in columns}
    constant_columns = []
    high_cardinality_columns = []
    for name in columns:
        distinct = len({str(row.get(name)) for row in rows if row.get(name) is not None})
        if distinct <= 1:
            constant_columns.append(name)
        if len(rows) > 10 and distinct / len(rows) >= 0.98:
            high_cardinality_columns.append(name)
    return {
        "status": "candidate_unreviewed",
        "rows_inspected": len(rows),
        "duplicate_row_count": duplicate_rows,
        "duplicate_group_count": duplicate_groups,
        "maximum_duplicate_multiplicity": duplicate_multiplicity_max,
        "feature_duplicate_diagnostics": feature_duplicate_diagnostics,
        "duplicate_row_fraction": round(duplicate_rows / len(rows), 6),
        "missingness": {name: {"count": count, "fraction": round(count / len(rows), 6)} for name, count in missing.items()},
        "constant_columns": constant_columns,
        "possible_identifier_columns": high_cardinality_columns,
        "warnings": [
            "Possible identifier columns are heuristic flags, not proof of leakage.",
            "Duplicate rows may be legitimate repeated measurements; inspect study design before removal.",
            "When a target column is supplied, identical predictor profiles with conflicting targets are separately flagged; do not deduplicate without a documented rule.",
            "This report does not infer causal validity or certify dataset fitness.",
        ],
    }


def make_split(path: str, schema: dict, *, seed: int, train_fraction: float, validation_fraction: float,
               test_fraction: float, strategy: str = "random", group_column: str | None = None,
               time_column: str | None = None, target_column: str | None = None,
               feature_columns: list[str] | None = None, max_rows: int = 100_000) -> dict:
    total = train_fraction + validation_fraction + test_fraction
    if abs(total - 1.0) > 1e-6:
        raise ValueError("Train, validation, and test fractions must sum to 1.0")
    rows = list(_iter_rows(__import__("pathlib").Path(path), max_rows))
    if len(rows) < 3:
        raise ValueError("At least three rows are required for train/validation/test splitting")
    column_names = [column["name"] for column in schema["columns"]]
    columns = set(column_names)
    for name in (group_column, time_column, target_column):
        if name and name not in columns:
            raise ValueError(f"Unknown dataset column: {name}")
    features = feature_columns or [name for name in column_names if name != target_column]
    unknown = set(features) - columns
    if unknown:
        raise ValueError(f"Unknown feature columns: {', '.join(sorted(unknown))}")
    if target_column and target_column in features:
        raise ValueError("Target leakage: target_column must not appear in feature_columns")
    if strategy == "group" and not group_column:
        raise ValueError("group_column is required for group splitting")
    if strategy == "temporal" and not time_column:
        raise ValueError("time_column is required for temporal splitting")
    if strategy not in {"random", "stratified", "group", "temporal"}:
        raise ValueError("Split strategy must be random, stratified, group, or temporal")

    if strategy == "temporal":
        if any(rows[index].get(time_column) is None or not str(rows[index].get(time_column)).strip() for index in range(len(rows))):
            raise ValueError("Temporal split cannot use missing time values; define an explicit exclusion rule first")
        try:
            def time_key(index):
                value = rows[index].get(time_column)
                try:
                    return (0, float(value))
                except (TypeError, ValueError):
                    return (1, str(value))
            ordered = sorted(range(len(rows)), key=time_key)
        except Exception as exc:
            raise ValueError("Unable to sort rows by the selected time column") from exc
        train_end = max(1, int(len(ordered) * train_fraction))
        val_end = max(train_end + 1, int(len(ordered) * (train_fraction + validation_fraction)))
        assignments = {"train": ordered[:train_end], "validation": ordered[train_end:val_end], "test": ordered[val_end:]}
    elif strategy == "stratified":
        if not target_column:
            raise ValueError("target_column is required for stratified splitting")
        by_label: dict[str, list[int]] = {}
        for index, row in enumerate(rows):
            if row.get(target_column) is None or not str(row.get(target_column)).strip():
                raise ValueError("Stratified split requires non-missing target labels")
            by_label.setdefault(str(row.get(target_column)), []).append(index)
        assignments = {"train": [], "validation": [], "test": []}
        rng = random.Random(seed)
        for label, indices in sorted(by_label.items()):
            if len(indices) < 3:
                raise ValueError(f"Class {label!r} has fewer than three rows; stratified three-way splitting is not possible")
            rng.shuffle(indices)
            train_end = max(1, int(len(indices) * train_fraction))
            validation_count = max(1, int(len(indices) * validation_fraction))
            if train_end + validation_count >= len(indices):
                train_end = max(1, len(indices) - validation_count - 1)
            val_end = train_end + validation_count
            assignments["train"].extend(indices[:train_end])
            assignments["validation"].extend(indices[train_end:val_end])
            assignments["test"].extend(indices[val_end:])
        for partition in assignments.values():
            rng.shuffle(partition)
    elif strategy == "group":
        if any(row.get(group_column) is None or not str(row.get(group_column)).strip() for row in rows):
            raise ValueError("Group split cannot use missing group identifiers")
        groups: dict[str, list[int]] = {}
        for index, row in enumerate(rows):
            groups.setdefault(str(row.get(group_column)), []).append(index)
        group_keys = list(groups)
        if len(group_keys) < 3:
            raise ValueError("Group splitting requires at least three distinct groups")
        random.Random(seed).shuffle(group_keys)
        assignments = {"train": [], "validation": [], "test": []}
        targets = {"train": train_fraction * len(rows), "validation": validation_fraction * len(rows), "test": test_fraction * len(rows)}
        for key in group_keys:
            empty = [name for name in ("train", "validation", "test") if not assignments[name]]
            if empty:
                bucket = empty[0]
            else:
                bucket = min(("train", "validation", "test"), key=lambda name: len(assignments[name]) / targets[name])
            assignments[bucket].extend(groups[key])
    else:
        indices = list(range(len(rows)))
        random.Random(seed).shuffle(indices)
        train_end = max(1, int(len(indices) * train_fraction))
        val_end = max(train_end + 1, int(len(indices) * (train_fraction + validation_fraction)))
        assignments = {"train": indices[:train_end], "validation": indices[train_end:val_end], "test": indices[val_end:]}

    if any(not assignments[key] for key in ("train", "validation", "test")):
        raise ValueError("Selected split fractions/strategy produced an empty partition; adjust fractions or dataset size")
    if strategy == "group":
        group_sets = {name: {str(rows[i].get(group_column)) for i in indices} for name, indices in assignments.items()}
        overlaps = (group_sets["train"] & group_sets["validation"]) | (group_sets["train"] & group_sets["test"]) | (group_sets["validation"] & group_sets["test"])
        if overlaps:
            raise ValueError("Group leakage detected across partitions")
    else:
        overlaps = set()
    ordered_time_valid = True
    if strategy == "temporal":
        ordered_time_valid = max(time_key(i) for i in assignments["train"]) <= min(time_key(i) for i in assignments["validation"]) <= min(time_key(i) for i in assignments["test"])
        if not ordered_time_valid:
            raise ValueError("Temporal split ordering is invalid")
    feature_keys = {
        name: {
            hashlib.sha256(json.dumps({column: rows[index].get(column) for column in features},
                                      sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()
            for index in indices
        }
        for name, indices in assignments.items()
    }
    train_validation_overlap = feature_keys["train"] & feature_keys["validation"]
    train_test_overlap = feature_keys["train"] & feature_keys["test"]
    validation_test_overlap = feature_keys["validation"] & feature_keys["test"]
    cross_partition_feature_duplicates = len(train_validation_overlap | train_test_overlap | validation_test_overlap)
    payload = {
        "strategy": strategy, "seed": seed, "dataset_rows": len(rows),
        "fractions_requested": {"train": train_fraction, "validation": validation_fraction, "test": test_fraction},
        "counts": {name: len(indices) for name, indices in assignments.items()},
        "row_indices": assignments, "group_column": group_column, "time_column": time_column,
        "target_column": target_column, "feature_columns": features,
        "group_overlap_count": len(overlaps), "temporal_order_valid": ordered_time_valid,
        "cross_partition_feature_duplicate_count": cross_partition_feature_duplicates,
        "dataset_row_order_sha256": hashlib.sha256("\n".join(str(i) for i in range(len(rows))).encode()).hexdigest(),
        "warnings": ["A split manifest stores row indices, not copied data. Preserve the exact dataset version and row order.",
                     "Review class balance, temporal drift, duplicate entities and preprocessing leakage before model fitting.",
                     "Identical feature rows across partitions are flagged; inspect whether repeated observations can leak target information."],
    }
    payload["split_sha256"] = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return payload
