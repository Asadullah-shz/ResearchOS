"""Bounded CSV ingestion and conservative schema inference."""
from __future__ import annotations

import csv
import io
from datetime import date, datetime
from typing import Any


_NULLS = {"", "na", "n/a", "null", "none", "nan"}


class DatasetValidationError(ValueError):
    """Raised when a CSV cannot be safely interpreted as a tabular dataset."""


def _is_integer(value: str) -> bool:
    try:
        int(value)
        return True
    except ValueError:
        return False


def _is_number(value: str) -> bool:
    try:
        float(value)
        return True
    except ValueError:
        return False


def _is_date(value: str) -> bool:
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        try:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
            return True
        except ValueError:
            return False


def infer_csv_schema(content: bytes, *, max_rows: int = 100_000, max_columns: int = 200) -> dict[str, Any]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DatasetValidationError("CSV must be UTF-8 encoded") from exc
    if not text.strip():
        raise DatasetValidationError("CSV file is empty")

    try:
        reader = csv.DictReader(io.StringIO(text, newline=""))
        headers = reader.fieldnames
        if not headers or any(not name or not name.strip() for name in headers):
            raise DatasetValidationError("CSV must contain non-empty column headers")
        if len(headers) > max_columns:
            raise DatasetValidationError(f"CSV exceeds the {max_columns}-column limit")
        normalized = [name.strip() for name in headers]
        if len(set(normalized)) != len(normalized):
            raise DatasetValidationError("CSV column headers must be unique")

        values: dict[str, list[str]] = {name: [] for name in normalized}
        missing = {name: 0 for name in normalized}
        row_count = 0
        for row in reader:
            if row_count >= max_rows:
                raise DatasetValidationError(f"CSV exceeds the {max_rows}-row limit")
            if None in row:
                raise DatasetValidationError("CSV rows contain more values than the header")
            row_count += 1
            for original, name in zip(headers, normalized):
                value = (row.get(original) or "").strip()
                if value.casefold() in _NULLS:
                    missing[name] += 1
                elif len(values[name]) < 1000:
                    values[name].append(value)
        if row_count == 0:
            raise DatasetValidationError("CSV contains headers but no data rows")
    except csv.Error as exc:
        raise DatasetValidationError("CSV contains malformed quoting or delimiters") from exc

    columns = []
    for name in normalized:
        sample = values[name]
        lowered = {value.casefold() for value in sample}
        if not sample:
            data_type = "unknown"
        elif all(_is_integer(value) for value in sample):
            data_type = "integer"
        elif all(_is_number(value) for value in sample):
            data_type = "number"
        elif lowered <= {"true", "false", "yes", "no"}:
            data_type = "boolean"
        elif all(_is_date(value) for value in sample):
            data_type = "date"
        else:
            data_type = "string"
        columns.append({
            "name": name,
            "inferred_type": data_type,
            "missing_count": missing[name],
            "sample_values": sample[:5],
        })

    return {
        "row_count": row_count,
        "column_count": len(columns),
        "columns": columns,
        "encoding": "utf-8",
        "inference_note": "Types are inferred from up to 1,000 non-missing values per column; verify before analysis.",
    }


def infer_parquet_schema(content: bytes, *, max_rows: int = 100_000, max_columns: int = 200) -> dict[str, Any]:
    """Validate Parquet metadata and infer a conservative schema in bounded batches."""
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq

        parquet_file = pq.ParquetFile(pa.BufferReader(content))
    except Exception as exc:
        raise DatasetValidationError("Parquet file is invalid or cannot be decoded") from exc

    metadata = parquet_file.metadata
    schema = parquet_file.schema_arrow
    column_count = schema.num_fields
    if metadata.num_rows < 1 or column_count < 1:
        raise DatasetValidationError("Parquet dataset must contain at least one row and one column")
    if metadata.num_rows > max_rows:
        raise DatasetValidationError(f"Parquet exceeds the {max_rows}-row limit")
    if column_count > max_columns:
        raise DatasetValidationError(f"Parquet exceeds the {max_columns}-column limit")

    names = list(schema.names)
    if any(not isinstance(name, str) or not name.strip() for name in names):
        raise DatasetValidationError("Parquet must contain non-empty column names")
    if len(set(names)) != len(names):
        raise DatasetValidationError("Parquet column names must be unique")

    columns = []
    missing_counts = [0] * column_count
    samples = [[] for _ in range(metadata.num_columns)]
    for batch in parquet_file.iter_batches(batch_size=2048):
        for index, values in enumerate(batch.columns):
            missing_counts[index] += values.null_count
            if len(samples[index]) < 5:
                for value in values.to_pylist():
                    if value is not None:
                        samples[index].append(str(value)[:500])
                        if len(samples[index]) == 5:
                            break

    for index, name in enumerate(names):
        arrow_type = schema.field(index).type
        if pa.types.is_integer(arrow_type):
            inferred_type = "integer"
        elif pa.types.is_floating(arrow_type) or pa.types.is_decimal(arrow_type):
            inferred_type = "number"
        elif pa.types.is_boolean(arrow_type):
            inferred_type = "boolean"
        elif pa.types.is_date(arrow_type) or pa.types.is_timestamp(arrow_type):
            inferred_type = "date"
        elif pa.types.is_string(arrow_type) or pa.types.is_large_string(arrow_type):
            inferred_type = "string"
        else:
            inferred_type = "unknown"

        columns.append({
            "name": name,
            "inferred_type": inferred_type,
            "missing_count": missing_counts[index],
            "sample_values": samples[index],
            "source_type": str(arrow_type),
        })

    return {
        "row_count": metadata.num_rows,
        "column_count": column_count,
        "columns": columns,
        "encoding": "parquet",
        "inference_note": "Types are inferred from native Parquet schema; verify complex and domain-specific fields before analysis.",
    }
