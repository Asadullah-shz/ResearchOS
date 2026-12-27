from app.manuscript_synthesis import build_evidence_grounded_sections


class FakeStore:
    def list_evidence_claims(self, project_id):
        return [{"id": "claim-1", "claim_text": "Intervention changes the outcome"}]

    def claim_evidence_summary(self, project_id, claim_id):
        return {"status": "mixed_evidence", "evidence_count": 2, "supporting_count": 1, "contradicting_count": 1}

    def list_claim_evidence(self, project_id, claim_id):
        return [{"chunk_id": "chunk-a"}, {"chunk_id": "chunk-b"}]

    def list_experiment_runs(self, project_id, experiment_id):
        return [{
            "id": "run-1", "status": "completed",
            "result": {"metric": 0.91}, "manifest": {"seed": 42, "dataset_sha256": "a" * 64},
        }]


def test_synthesis_preserves_provenance_and_does_not_invent_interpretation():
    plan = {
        "plan_id": "plan-1", "version": 2, "content_sha256": "b" * 64,
        "content": {
            "title": "A research study", "research_question": "Does the intervention change the outcome?",
            "objectives": ["Estimate the outcome difference"], "hypotheses": ["There is a difference"],
            "methodology": "A prespecified quantitative design with a fixed analysis plan.",
        },
    }
    papers = [{"id": "paper-1", "title": "Relevant study", "authors": ["A. Author"], "year": 2024, "doi": "10.1234/example"}]
    experiments = [{"id": "experiment-1", "project_id": "project-1", "status": "completed",
                    "config": {"name": "Baseline", "experiment_type": "classification_baseline"}}]
    sections = build_evidence_grounded_sections(plan, papers, experiments, FakeStore(), "project-1")
    by_heading = {section["heading"]: section for section in sections}
    assert by_heading["Literature inventory (candidate sources)"]["citations"] == ["paper-1"]
    assert "run-1" in by_heading["Results (recorded outputs)"]["experiment_run_ids"]
    assert "0.91" in by_heading["Results (recorded outputs)"]["body"]
    assert "No causal or generalizable conclusion" in by_heading["Discussion (researcher interpretation required)"]["body"]
    evidence_map = by_heading["Evidence map and contradictions"]
    assert "mixed_evidence" in evidence_map["body"]
    assert "contradictory or mixed evidence" in evidence_map["body"]
    assert evidence_map["evidence_chunk_ids"] == ["chunk-a", "chunk-b"]
