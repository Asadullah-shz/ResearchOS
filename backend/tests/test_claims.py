from fastapi.testclient import TestClient
from app.main import app
from app import store
from app.evidence_analysis import validate_candidate_assessment, citation_label, draft_integrity_warnings

client = TestClient(app)


def seed_project_and_chunk(monkeypatch, tmp_path):
    monkeypatch.setattr(store.settings, "database_url", f"sqlite:///{tmp_path}/claims.db")
    store.init_db()
    project = store.create_project({"name": "Evidence graph"})
    document = store.create_document(project["id"], {"filename": "study.pdf", "file_path": "/tmp/study.pdf",
        "sha256": "f" * 64, "page_count": 1, "byte_size": 10}, [
        {"page_number": 1, "chunk_index": 0, "text": "The intervention was associated with better outcomes.", "char_start": 0, "char_end": 50}])
    chunk = store.list_document_chunks(project["id"], document["id"])[0]
    return project, chunk


def test_claim_can_link_to_source_chunk_and_return_provenance(monkeypatch, tmp_path):
    project, chunk = seed_project_and_chunk(monkeypatch, tmp_path)
    response = client.post(f"/api/v1/projects/{project['id']}/claims", json={
        "claim_text": "Intervention associated with better outcomes", "claim_type": "finding"})
    assert response.status_code == 201
    claim = response.json()
    linked = client.post(f"/api/v1/projects/{project['id']}/claims/{claim['id']}/evidence", json={
        "chunk_id": chunk["id"], "relation": "supports", "assessment": "candidate",
        "rationale": "Passage appears relevant; researcher review is still needed."})
    assert linked.status_code == 201, linked.text
    summary = client.get(f"/api/v1/projects/{project['id']}/claims/{claim['id']}/evidence").json()
    assert summary["assessment_status"] == "has_support"
    assert summary["evidence"][0]["page_number"] == 1
    assert summary["evidence"][0]["filename"] == "study.pdf"
    assert "scientific truth" in summary["warning"]


def test_claim_cannot_link_chunk_from_another_project(monkeypatch, tmp_path):
    project, chunk = seed_project_and_chunk(monkeypatch, tmp_path)
    other = store.create_project({"name": "Other"})
    claim = store.create_evidence_claim(other["id"], {"claim_text": "This is a sufficiently long claim", "claim_type": "finding"})
    response = client.post(f"/api/v1/projects/{other['id']}/claims/{claim['id']}/evidence", json={
        "chunk_id": chunk["id"], "relation": "supports", "rationale": "Should not cross project boundary"})
    assert response.status_code == 404


def test_assessment_helpers_are_conservative():
    assessment = validate_candidate_assessment("A substantive research claim", "A supporting text passage", "supports", "The passage discusses the same finding.")
    assert assessment.assessment == "candidate"
    assert citation_label("study.pdf", 7, "chunk-1") == "study.pdf, p. 7 [evidence:chunk-1]"
    warnings = draft_integrity_warnings([{"evidence": [], "assessment_status": "unassessed"}])
    assert any("no linked source evidence" in warning for warning in warnings)
    assert any("cannot establish truth" in warning for warning in warnings)


def test_store_rejects_claim_from_another_project(monkeypatch, tmp_path):
    project, chunk = seed_project_and_chunk(monkeypatch, tmp_path)
    other = store.create_project({"name": "Other claim owner"})
    foreign_claim = store.create_evidence_claim(other["id"], {
        "claim_text": "A claim that belongs to another project", "claim_type": "finding"
    })

    import pytest
    with pytest.raises(ValueError, match="Claim not found in this project"):
        store.link_claim_evidence(
            project["id"], foreign_claim["id"], chunk["id"], "supports", "candidate", "scope test"
        )
