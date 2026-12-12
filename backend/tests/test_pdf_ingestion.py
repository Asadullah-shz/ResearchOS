from io import BytesIO

import fitz
from fastapi.testclient import TestClient

from app import store
from app.main import app
from app.pdf_ingestion import chunk_page_text, sha256_bytes

client = TestClient(app)


def make_pdf(pages: list[str]) -> bytes:
    pdf = fitz.open()
    for text in pages:
        page = pdf.new_page()
        page.insert_text((72, 72), text)
    payload = pdf.tobytes()
    pdf.close()
    return payload


def test_chunking_keeps_page_and_offsets():
    chunks = chunk_page_text(3, "A useful evidence passage. " * 90, max_chars=300, overlap=40)
    assert len(chunks) > 1
    assert all(chunk.page_number == 3 for chunk in chunks)
    assert all(chunk.char_end > chunk.char_start for chunk in chunks)
    assert chunks[0].char_start == 0


def test_pdf_upload_records_pages_and_retrieval(monkeypatch, tmp_path):
    monkeypatch.setattr(store.settings, "database_url", f"sqlite:///{tmp_path}/research.db")
    monkeypatch.setattr(store.settings, "storage_dir", str(tmp_path / "uploads"))
    store.init_db()
    project = client.post("/api/v1/projects", json={"name": "PDF test"}).json()
    pdf = make_pdf(["Page one contains grounded evidence about retrieval.", "Page two discusses reproducibility and methods."])
    response = client.post(f"/api/v1/projects/{project['id']}/papers/upload",
        files={"file": ("paper.pdf", BytesIO(pdf), "application/pdf")})
    assert response.status_code == 201, response.text
    record = response.json()
    assert record["pages"] == 2
    assert record["text_chunks"] >= 2
    docs = client.get(f"/api/v1/projects/{project['id']}/documents").json()
    assert docs[0]["sha256"] == sha256_bytes(pdf)
    chunks = client.get(f"/api/v1/projects/{project['id']}/documents/{record['id']}/chunks").json()
    assert {item["page_number"] for item in chunks} == {1, 2}
    found = client.get(f"/api/v1/projects/{project['id']}/evidence/search?q=reproducibility").json()
    assert found and found[0]["page_number"] == 2
    assert found[0]["filename"] == "paper.pdf"


def test_duplicate_pdf_returns_conflict(monkeypatch, tmp_path):
    monkeypatch.setattr(store.settings, "database_url", f"sqlite:///{tmp_path}/dupe.db")
    monkeypatch.setattr(store.settings, "storage_dir", str(tmp_path / "uploads"))
    store.init_db()
    project = client.post("/api/v1/projects", json={"name": "Duplicate test"}).json()
    pdf = make_pdf(["Duplicate PDF text"])
    for expected in (201, 409):
        response = client.post(f"/api/v1/projects/{project['id']}/papers/upload",
            files={"file": ("paper.pdf", BytesIO(pdf), "application/pdf")})
        assert response.status_code == expected


def test_document_and_evidence_search_are_project_scoped(monkeypatch, tmp_path):
    monkeypatch.setattr(store.settings, "database_url", f"sqlite:///{tmp_path}/scope.db")
    monkeypatch.setattr(store.settings, "storage_dir", str(tmp_path / "uploads"))
    store.init_db()
    owner = client.post("/api/v1/projects", json={"name": "Owner project"}).json()
    other = client.post("/api/v1/projects", json={"name": "Other project"}).json()
    pdf = make_pdf(["Private project evidence mentions secure microscopy reproducibility."])
    uploaded = client.post(f"/api/v1/projects/{owner['id']}/papers/upload",
        files={"file": ("private-paper.pdf", BytesIO(pdf), "application/pdf")})
    assert uploaded.status_code == 201, uploaded.text
    document_id = uploaded.json()["id"]
    assert client.get(f"/api/v1/projects/{owner['id']}/documents/{document_id}/chunks").status_code == 200
    assert client.get(f"/api/v1/projects/{other['id']}/documents/{document_id}/chunks").status_code == 404
    leaked = client.get(f"/api/v1/projects/{other['id']}/evidence/search?q=microscopy").json()
    assert leaked == []


def test_analysis_runs_are_project_scoped(monkeypatch, tmp_path):
    monkeypatch.setattr(store.settings, "database_url", f"sqlite:///{tmp_path}/analysis-scope.db")
    monkeypatch.setattr(store.settings, "storage_dir", str(tmp_path / "uploads"))
    store.init_db()
    owner = client.post("/api/v1/projects", json={"name": "Analysis owner"}).json()
    other = client.post("/api/v1/projects", json={"name": "Analysis other"}).json()
    pdf = make_pdf(["Analysis scope test passage with traceable source evidence."])
    uploaded = client.post(
        f"/api/v1/projects/{owner['id']}/papers/upload",
        files={"file": ("analysis.pdf", BytesIO(pdf), "application/pdf")},
    )
    assert uploaded.status_code == 201, uploaded.text
    document_id = uploaded.json()["id"]
    chunks = store.list_document_chunks(owner["id"], document_id)
    store.save_analysis_run(
        owner["id"],
        document_id,
        "test-provider",
        "test-model",
        {"summary": "candidate test output"},
        [chunk["id"] for chunk in chunks],
        ["unreviewed test result"],
    )
    owner_runs = store.list_analysis_runs(owner["id"], document_id)
    assert len(owner_runs) == 1
    assert owner_runs[0]["status"] == "candidate_unreviewed"
    assert store.list_analysis_runs(other["id"], document_id) == []
