"""Deterministic exploratory summaries for registered CSV and Parquet datasets."""
from __future__ import annotations

import csv
import math
from collections import Counter
from pathlib import Path
from statistics import mean, median, stdev
from typing import Iterable


_NULLS = {"", "na", "n/a", "null", "none", "nan"}


def _iter_rows(path: Path, max_rows: int) -> Iterable[dict]:
    if path.suffix.lower() == ".parquet":
        import pyarrow.parquet as pq

        parquet_file = pq.ParquetFile(path)
        remaining = max_rows
        for batch in parquet_file.iter_batches(batch_size=min(4096, max_rows)):
            rows = batch.to_pylist()
            for row in rows:
                if remaining <= 0:
                    return
                yield row
                remaining -= 1
        return

    with path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        for index, row in enumerate(reader):
            if index >= max_rows:
                break
            yield row


def analyze_dataset_file(file_path: str, column_schema: dict, max_rows: int = 100_000) -> dict:
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError("Dataset source file is unavailable")
    if path.suffix.lower() not in {".csv", ".parquet"}:
        raise ValueError("Unsupported dataset format for analysis")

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

    for row in _iter_rows(path, max_rows):
        rows_analyzed += 1
        for column in column_schema["columns"]:
            name = column["name"]
            raw_value = row.get(name)
            value = "" if raw_value is None else str(raw_value).strip()
            if value.casefold() in _NULLS:
                missing_counts[name] += 1
                continue
            if name in numeric_values:
                try:
                    number = float(value)
                    if math.isfinite(number):
                        numeric_values[name].append(number)
                    else:
                        missing_counts[name] += 1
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

    source_format = path.suffix.lower().lstrip(".")
    return {
        "status": "candidate_unreviewed",
        "source_format": source_format,
        "rows_analyzed": rows_analyzed,
        "numeric_summary": numeric_summary,
        "categorical_summary": categorical_summary,
        "warnings": [
            f"Descriptive statistics are computed from the uploaded {source_format.upper()} dataset only; they do not establish causality.",
            "Column types are inferred from file metadata or sampled values and should be checked before interpreting results.",
            "This analysis does not perform hypothesis testing, missing-data imputation, or model fitting.",
        ],
    }
