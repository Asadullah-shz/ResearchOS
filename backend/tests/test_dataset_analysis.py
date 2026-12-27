from app.dataset_analysis import analyze_dataset_file


def test_dataset_analysis_returns_descriptive_statistics(tmp_path):
    path = tmp_path / "sample.csv"
    path.write_text(
        "score,group,active\n1,A,true\n2,A,false\n3,B,true\n",
        encoding="utf-8",
    )
    schema = {
        "columns": [
            {"name": "score", "inferred_type": "integer"},
            {"name": "group", "inferred_type": "string"},
            {"name": "active", "inferred_type": "boolean"},
        ]
    }
    result = analyze_dataset_file(str(path), schema)
    numeric = result["numeric_summary"][0]
    assert numeric["column"] == "score"
    assert numeric["mean"] == 2.0
    assert numeric["median"] == 2.0
    assert numeric["minimum"] == 1.0
    assert numeric["maximum"] == 3.0
    assert result["categorical_summary"][0]["distinct_count"] == 2
    assert result["status"] == "candidate_unreviewed"


def test_dataset_analysis_respects_row_limit(tmp_path):
    path = tmp_path / "sample.csv"
    path.write_text("value\n1\n2\n3\n", encoding="utf-8")
    result = analyze_dataset_file(
        str(path),
        {"columns": [{"name": "value", "inferred_type": "integer"}]},
        max_rows=2,
    )
    assert result["rows_analyzed"] == 2
    assert result["numeric_summary"][0]["maximum"] == 2.0


def test_parquet_dataset_analysis_returns_descriptive_statistics(tmp_path):
    import pyarrow as pa
    import pyarrow.parquet as pq

    path = tmp_path / "benchmark.parquet"
    pq.write_table(
        pa.table({
            "runtime_seconds": [1.0, 2.0, 3.0],
            "agent": ["alpha", "alpha", "beta"],
            "passed": [True, False, True],
        }),
        path,
    )
    schema = {
        "columns": [
            {"name": "runtime_seconds", "inferred_type": "number"},
            {"name": "agent", "inferred_type": "string"},
            {"name": "passed", "inferred_type": "boolean"},
        ]
    }

    result = analyze_dataset_file(str(path), schema)
    numeric = result["numeric_summary"][0]

    assert result["source_format"] == "parquet"
    assert result["rows_analyzed"] == 3
    assert numeric["mean"] == 2.0
    assert numeric["median"] == 2.0
    assert numeric["minimum"] == 1.0
    assert numeric["maximum"] == 3.0
    assert result["categorical_summary"][0]["distinct_count"] == 2


def test_parquet_dataset_analysis_respects_row_limit(tmp_path):
    import pyarrow as pa
    import pyarrow.parquet as pq

    path = tmp_path / "bounded.parquet"
    pq.write_table(pa.table({"value": [1, 2, 3]}), path)
    result = analyze_dataset_file(
        str(path),
        {"columns": [{"name": "value", "inferred_type": "integer"}]},
        max_rows=2,
    )

    assert result["rows_analyzed"] == 2
    assert result["numeric_summary"][0]["maximum"] == 2.0
