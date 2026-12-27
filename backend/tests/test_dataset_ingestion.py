import pytest

from app.dataset_ingestion import DatasetValidationError, infer_csv_schema, infer_parquet_schema


def test_csv_schema_inference_and_missing_values():
    result = infer_csv_schema(
        b"age,score,active,joined,name\n21,8.5,true,2026-01-02,Ada\n22,9.0,false,2026-01-03,Lin\n,7.5,true,2026-01-04,\n"
    )
    assert result["row_count"] == 3
    assert result["column_count"] == 5
    columns = {column["name"]: column for column in result["columns"]}
    assert columns["age"]["inferred_type"] == "integer"
    assert columns["score"]["inferred_type"] == "number"
    assert columns["active"]["inferred_type"] == "boolean"
    assert columns["joined"]["inferred_type"] == "date"
    assert columns["name"]["missing_count"] == 1


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"\xff\xfe",
        b",value\n1,x\n",
        b"id,id\n1,2\n",
        b"id,value\n1,a,b\n",
        b"id,value\n",
    ],
)
def test_csv_rejects_invalid_or_empty_files(content):
    with pytest.raises(DatasetValidationError):
        infer_csv_schema(content)


def test_csv_row_limit_is_enforced():
    with pytest.raises(DatasetValidationError, match="row limit"):
        infer_csv_schema(b"id\n1\n2\n3\n", max_rows=2)


def test_parquet_schema_inference_preserves_native_types():
    import pyarrow as pa
    import pyarrow.parquet as pq

    sink = pa.BufferOutputStream()
    table = pa.table({
        "issue_id": [101, 102, 103],
        "resolution_time": [1.5, 2.0, None],
        "resolved": [True, False, True],
        "repository": ["alpha", "beta", "alpha"],
    })
    pq.write_table(table, sink)

    result = infer_parquet_schema(sink.getvalue().to_pybytes())
    columns = {column["name"]: column for column in result["columns"]}

    assert result["row_count"] == 3
    assert result["column_count"] == 4
    assert result["encoding"] == "parquet"
    assert columns["issue_id"]["inferred_type"] == "integer"
    assert columns["resolution_time"]["inferred_type"] == "number"
    assert columns["resolution_time"]["missing_count"] == 1
    assert columns["resolved"]["inferred_type"] == "boolean"
    assert columns["repository"]["inferred_type"] == "string"


def test_parquet_schema_inference_rejects_invalid_and_oversized_inputs():
    import pyarrow as pa
    import pyarrow.parquet as pq

    with pytest.raises(DatasetValidationError, match="invalid"):
        infer_parquet_schema(b"not a parquet file")

    sink = pa.BufferOutputStream()
    pq.write_table(pa.table({"id": [1, 2, 3]}), sink)
    with pytest.raises(DatasetValidationError, match="row limit"):
        infer_parquet_schema(sink.getvalue().to_pybytes(), max_rows=2)
