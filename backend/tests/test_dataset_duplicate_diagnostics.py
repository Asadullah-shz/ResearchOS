from app.dataset_quality import inspect_dataset


def test_duplicate_diagnostics_separate_exact_and_conflicting_target_rows(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("feature,target\n1,A\n1,A\n1,B\n2,A\n", encoding="utf-8")
    schema = {"columns": [{"name": "feature", "inferred_type": "integer"},
                          {"name": "target", "inferred_type": "string"}]}
    result = inspect_dataset(str(path), schema, target_column="target")
    assert result["duplicate_row_count"] == 1
    assert result["duplicate_group_count"] == 1
    assert result["feature_duplicate_diagnostics"]["feature_duplicate_group_count"] == 1
    assert result["feature_duplicate_diagnostics"]["conflicting_target_group_count"] == 1
    assert any("do not deduplicate" in warning for warning in result["warnings"])
