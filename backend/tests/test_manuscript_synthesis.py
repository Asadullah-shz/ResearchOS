from app.manuscript_synthesis import build_evidence_grounded_sections


class FakeStore:
    def list_evidence_claims(self, project_id):
        return [{"id": "claim-1", "claim_text": "Intervention changes the outcome"}]

    def claim_evidence_summary(self, project_id, claim_id):
        return {"assessment_status": "mixed_evidence", "evidence_count": 2, "supporting_count": 1, "contradicting_count": 1}

    def list_claim_evidence(self, project_id, claim_id):
        return [{"chunk_id": "chunk-a", "filename": "study.pdf", "page_number": 2, "relation": "supports", "assessment": "researcher_assessed", "content": "The source passage reports a measured association."}, {"chunk_id": "chunk-b", "filename": "study.pdf", "page_number": 4, "relation": "contradicts", "assessment": "candidate", "content": "A contrasting result is reported."}]

    def list_experiment_runs(self, project_id, experiment_id):
        return [{
            "id": "run-1", "status": "completed",
            "result": {"model": "RandomForestRegressor", "test_metrics": {"count": 735, "mae": 0.47, "r2": 0.46}},
            "manifest": {"seed": 42, "dataset_sha256": "a" * 64},
        }]


def test_synthesis_builds_scientific_structure_and_preserves_provenance():
    plan = {
        "plan_id": "plan-1", "version": 2, "content_sha256": "b" * 64,
        "content": {
            "title": "A research study", "research_question": "Does the intervention change the outcome?",
            "objectives": ["Estimate the outcome difference"], "hypotheses": ["There is a difference"],
            "methodology": "A prespecified quantitative design with a fixed analysis plan.",
            "inclusion_criteria": ["Relevant studies"], "exclusion_criteria": ["Duplicates"],
        },
    }
    papers = [{"id": "paper-1", "title": "Relevant study", "authors": ["A. Author"], "year": 2024,
               "doi": "10.1234/example", "abstract": "An abstract supplied by the metadata provider."}]
    experiments = [{"id": "experiment-1", "project_id": "project-1", "status": "completed",
                    "dataset_sha256": "a" * 64, "config_sha256": "c" * 64,
                    "config": {"name": "Baseline", "experiment_type": "regression_baseline"}}]
    sections = build_evidence_grounded_sections(plan, papers, experiments, FakeStore(), "project-1")
    by_heading = {section["heading"]: section for section in sections}
    assert "Abstract" in by_heading
    assert "I. Introduction" in by_heading
    assert "II. Related Work" in by_heading
    assert "III. Materials and Methods" in by_heading
    assert "VI. Results" in by_heading
    assert "VII. Discussion" in by_heading
    assert "References" in by_heading
    assert "[1]" in by_heading["II. Related Work"]["body"]
    assert "metadata" in by_heading["II. Related Work"]["body"]
    assert "0.47" in by_heading["VI. Results"]["body"]
    assert by_heading["VI. Results"]["tables"][0]["columns"] == ["Experiment", "Split", "N", "MAE", "RMSE", "R-squared"]
    assert "run-1" in by_heading["VI. Results"]["experiment_run_ids"]
    assert "No causal inference" in by_heading["VII. Discussion"]["body"]
    evidence = by_heading["Evidence Traceability and Review Status"]
    assert "mixed_evidence" in evidence["body"]
    assert evidence["evidence_chunk_ids"] == ["chunk-a", "chunk-b"]
    assert "The source passage reports a measured association." in evidence["body"]
    assert "page 2" in evidence["body"]
