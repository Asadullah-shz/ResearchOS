"""Bounded CSV ingestion and conservative schema inference."""
from __future__ import annotations

import csv
import io
import json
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
    column_count = len(schema)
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


def _infer_object_rows(rows, source_format: str, *, max_rows: int = 100_000, max_columns: int = 200) -> dict[str, Any]:
    iterator = iter(rows)
    try:
        first = next(iterator)
    except StopIteration as exc:
        raise DatasetValidationError("Dataset contains no data rows") from exc
    if not isinstance(first, dict) or not first:
        raise DatasetValidationError("Each dataset row must be a non-empty object")
    headers = list(first.keys())
    if any(not isinstance(name, str) or not name.strip() for name in headers):
        raise DatasetValidationError("Dataset column names must be non-empty strings")
    if len(headers) > max_columns:
        raise DatasetValidationError(f"Dataset exceeds the {max_columns}-column limit")
    if len(set(headers)) != len(headers):
        raise DatasetValidationError("Dataset column names must be unique")
    values = {name: [] for name in headers}
    missing = {name: 0 for name in headers}
    row_count = 0
    for row in _prepend(first, iterator):
        if row_count >= max_rows:
            raise DatasetValidationError(f"Dataset exceeds the {max_rows}-row limit")
        if not isinstance(row, dict) or set(row) - set(headers):
            raise DatasetValidationError("Dataset rows must use a consistent set of column names")
        row_count += 1
        for name in headers:
            raw = row.get(name)
            value = "" if raw is None else str(raw).strip()
            if value.casefold() in _NULLS:
                missing[name] += 1
            elif len(values[name]) < 1000:
                values[name].append(value[:500])
    columns = []
    for name in headers:
        sample = values[name]
        lowered = {value.casefold() for value in sample}
        if not sample:
            inferred_type = "unknown"
        elif all(_is_integer(value) for value in sample):
            inferred_type = "integer"
        elif all(_is_number(value) for value in sample):
            inferred_type = "number"
        elif lowered <= {"true", "false", "yes", "no"}:
            inferred_type = "boolean"
        elif all(_is_date(value) for value in sample):
            inferred_type = "date"
        else:
            inferred_type = "string"
        columns.append({"name": name, "inferred_type": inferred_type, "missing_count": missing[name], "sample_values": sample[:5]})
    return {
        "row_count": row_count,
        "column_count": len(columns),
        "columns": columns,
        "encoding": source_format,
        "inference_note": "Types are inferred from up to 1,000 non-missing values per column; verify before analysis.",
    }


def _prepend(first, iterator):
    yield first
    yield from iterator


def infer_json_schema(content: bytes, *, max_rows: int = 100_000, max_columns: int = 200) -> dict[str, Any]:
    try:
        decoded = json.loads(content.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise DatasetValidationError("JSON must be valid UTF-8 containing a top-level array of objects") from exc
    if not isinstance(decoded, list):
        raise DatasetValidationError("JSON dataset must be a top-level array of row objects")
    if len(decoded) > max_rows:
        raise DatasetValidationError(f"JSON exceeds the {max_rows}-row limit")
    return _infer_object_rows(decoded, "json", max_rows=max_rows, max_columns=max_columns)


def infer_jsonl_schema(content: bytes, *, max_rows: int = 100_000, max_columns: int = 200) -> dict[str, Any]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DatasetValidationError("JSONL must be UTF-8 encoded") from exc
    def rows():
        for line_number, line in enumerate(text.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise DatasetValidationError(f"Invalid JSONL record on line {line_number}") from exc
            if not isinstance(value, dict):
                raise DatasetValidationError(f"JSONL record on line {line_number} must be an object")
            yield value
    return _infer_object_rows(rows(), "jsonl", max_rows=max_rows, max_columns=max_columns)


def infer_xlsx_schema(content: bytes, *, max_rows: int = 100_000, max_columns: int = 200) -> dict[str, Any]:
    try:
        from openpyxl import load_workbook
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        worksheet = workbook.active
        iterator = worksheet.iter_rows(values_only=True)
        headers = next(iterator, None)
        if not headers:
            raise DatasetValidationError("XLSX worksheet is empty")
        normalized = [str(value).strip() if value is not None else "" for value in headers]
        if any(not name for name in normalized):
            raise DatasetValidationError("XLSX must contain non-empty column headers")
        if len(normalized) > max_columns:
            raise DatasetValidationError(f"XLSX exceeds the {max_columns}-column limit")
        if len(set(normalized)) != len(normalized):
            raise DatasetValidationError("XLSX column headers must be unique")
        def rows():
            for values in iterator:
                yield {name: values[index] if index < len(values) else None for index, name in enumerate(normalized)}
        result = _infer_object_rows(rows(), "xlsx", max_rows=max_rows, max_columns=max_columns)
        workbook.close()
        return result
    except DatasetValidationError:
        raise
    except Exception as exc:
        raise DatasetValidationError("XLSX workbook is invalid or cannot be decoded") from exc


def infer_dataset_schema(content: bytes, extension: str) -> dict[str, Any]:
    suffix = extension.lower()
    if suffix == ".csv":
        return infer_csv_schema(content)
    if suffix == ".parquet":
        return infer_parquet_schema(content)
    if suffix == ".json":
        return infer_json_schema(content)
    if suffix == ".jsonl":
        return infer_jsonl_schema(content)
    if suffix == ".xlsx":
        return infer_xlsx_schema(content)
    raise DatasetValidationError("Unsupported dataset format")
