"""Deterministic exploratory summaries for registered CSV datasets."""
from __future__ import annotations

import csv
import math
from collections import Counter
from pathlib import Path
from statistics import mean, median, stdev


def analyze_dataset_file(file_path: str, column_schema: dict, max_rows: int = 100_000) -> dict:
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError("Dataset source file is unavailable")

    numeric_types = {"integer", "number"}
    numeric_names = {
        column["name"] for column in column_schema["columns"]
        if column["inferred_type"] in numeric_types
    }
    categorical_names = {
        column["name"] for column in column_schema["columns"]
        if column["inferred_type"] in {"string", "boolean"}
    }
    numeric_values = {name: [] for name in numeric_names}
    category_counts = {name: Counter() for name in categorical_names}
    missing_counts = {column["name"]: 0 for column in column_schema["columns"]}
    rows_analyzed = 0

    with path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        for row in reader:
            if rows_analyzed >= max_rows:
                break
            rows_analyzed += 1
            for column in column_schema["columns"]:
                name = column["name"]
                value = (row.get(name) or "").strip()
                if value.casefold() in {"", "na", "n/a", "null", "none", "nan"}:
                    missing_counts[name] += 1
                    continue
                if name in numeric_values:
                    try:
                        number = float(value)
                        if math.isfinite(number):
                            numeric_values[name].append(number)
                    except ValueError:
                        missing_counts[name] += 1
                elif name in category_counts:
                    category_counts[name][value] += 1

    numeric_summary = []
    for name, values in numeric_values.items():
        if not values:
            continue
        numeric_summary.append({
            "column": name,
            "count": len(values),
            "missing_count": missing_counts[name],
            "mean": round(mean(values), 6),
            "median": round(median(values), 6),
            "standard_deviation": round(stdev(values), 6) if len(values) > 1 else None,
            "minimum": min(values),
            "maximum": max(values),
        })

    categorical_summary = []
    for name, counts in category_counts.items():
        categorical_summary.append({
            "column": name,
            "count": sum(counts.values()),
            "missing_count": missing_counts[name],
            "distinct_count": len(counts),
            "top_values": [
                {"value": value, "count": count}
                for value, count in counts.most_common(10)
            ],
        })

    return {
        "status": "candidate_unreviewed",
        "rows_analyzed": rows_analyzed,
        "numeric_summary": numeric_summary,
        "categorical_summary": categorical_summary,
        "warnings": [
            "Descriptive statistics are computed from the uploaded CSV only; they do not establish causality.",
            "Column types are inferred heuristically and should be checked before interpreting results.",
            "This analysis does not perform hypothesis testing, missing-data imputation, or model fitting.",
        ],
    }
