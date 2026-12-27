from app.manuscript_readiness import assess_manuscript_readiness


def _complete_inputs():
    names = (
        "abstract", "introduction", "related_work", "methods", "results",
        "discussion", "limitations", "conclusion", "references",
    )
    return {
        "manuscript": {
            "title": "A reproducible study",
            "sections": {name: f"Substantive {name} text." for name in names},
        },
        "references": [{"doi": "10.1234/example"}],
        "evidence_links": [{"claim_id": "c1", "source_id": "s1", "relation": "supports"}],
        "dataset_manifest": {"sha256": "a" * 64, "source": "user_upload", "license": "CC-BY-4.0"},
        "experiment_runs": [{"status": "completed", "result": {"metric": 0.8}}],
        "ethics": {"status": "not_required", "rationale": "Public, non-personal benchmark dataset."},
    }


def test_complete_traceable_package_is_ready_only_for_human_review():
    result = assess_manuscript_readiness(**_complete_inputs())
    assert result["status"] == "ready_for_human_scientific_review"
    assert result["publishability_certified"] is False
    assert result["blocker_count"] == 0


def test_missing_provenance_experiments_and_ethics_fail_closed():
    inputs = _complete_inputs()
    inputs["dataset_manifest"] = {"source": "unknown"}
    inputs["experiment_runs"] = []
    inputs["ethics"] = {}
    result = assess_manuscript_readiness(**inputs)
    codes = {item["code"] for item in result["issues"]}
    assert result["status"] == "blocked"
    assert "dataset_manifest_missing_sha256" in codes
    assert "no_completed_experiments" in codes
    assert "ethics_status_unresolved" in codes


def test_empty_manuscript_cannot_be_marked_ready():
    result = assess_manuscript_readiness({"title": "", "sections": {}})
    assert result["status"] == "blocked"
    assert result["blocker_count"] >= 10
