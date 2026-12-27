from docx import Document
from fastapi.testclient import TestClient
import fitz

from app.main import app

client = TestClient(app)


def test_manuscript_revision_integrity_and_all_exports():
    project = client.post("/api/v1/projects", json={"name": "Manuscript project"})
    project_id = project.json()["id"]
    paper = client.post(
        f"/api/v1/projects/{project_id}/papers",
        json={
            "title": "A Grounded Study",
            "authors": ["A. Researcher"],
            "year": 2025,
            "doi": "10.1000/grounded",
        },
    )
    paper_id = paper.json()["id"]

    created = client.post(
        f"/api/v1/projects/{project_id}/manuscripts",
        json={
            "title": "Research Manuscript",
            "sections": [
                {
                    "heading": "Introduction",
                    "body": "A source-grounded introduction.",
                    "order": 0,
                    "citations": [paper_id],
                }
            ],
        },
    )
    assert created.status_code == 201
    manuscript_id = created.json()["id"]
    assert created.json()["version"] == 1

    integrity = client.get(
        f"/api/v1/projects/{project_id}/manuscripts/{manuscript_id}/integrity"
    )
    assert integrity.status_code == 200
    assert integrity.json()["valid"] is True

    updated = client.put(
        f"/api/v1/projects/{project_id}/manuscripts/{manuscript_id}",
        json={
            "title": "Revised Research Manuscript",
            "expected_version": 1,
            "sections": [
                {
                    "heading": "Introduction",
                    "body": "A revised source-grounded introduction.",
                    "order": 0,
                    "citations": [paper_id],
                },
                {
                    "heading": "Methods",
                    "body": "Methods are documented here.",
                    "order": 1,
                    "citations": [],
                },
            ],
        },
    )
    assert updated.status_code == 200
    assert updated.json()["version"] == 2

    stale = client.put(
        f"/api/v1/projects/{project_id}/manuscripts/{manuscript_id}",
        json={"title": "Stale edit", "expected_version": 1, "sections": []},
    )
    assert stale.status_code == 409

    docx_response = client.post(
        f"/api/v1/projects/{project_id}/manuscripts/{manuscript_id}/export",
        json={"format": "docx", "expected_version": 2},
    )
    assert docx_response.status_code == 200
    from io import BytesIO
    docx_text = "\n".join(p.text for p in Document(BytesIO(docx_response.content)).paragraphs)
    assert "Revised Research Manuscript" in docx_text
    assert "A Grounded Study" in docx_text

    latex_response = client.post(
        f"/api/v1/projects/{project_id}/manuscripts/{manuscript_id}/export",
        json={"format": "latex", "expected_version": 2},
    )
    assert latex_response.status_code == 200
    assert b"\\begin{thebibliography}" in latex_response.content

    pdf_response = client.post(
        f"/api/v1/projects/{project_id}/manuscripts/{manuscript_id}/export",
        json={"format": "pdf", "expected_version": 2},
    )
    assert pdf_response.status_code == 200
    pdf = fitz.open(stream=pdf_response.content, filetype="pdf")
    pdf_text = "\n".join(page.get_text() for page in pdf)
    pdf.close()
    assert "Revised Research Manuscript" in pdf_text


def test_manuscript_citation_integrity_flags_unknown_paper_ids():
    project = client.post("/api/v1/projects", json={"name": "Citation validation"})
    project_id = project.json()["id"]
    manuscript = client.post(
        f"/api/v1/projects/{project_id}/manuscripts",
        json={
            "title": "Citation test",
            "sections": [
                {
                    "heading": "Background",
                    "body": "This statement cites an unavailable paper.",
                    "citations": ["not-a-project-paper"],
                }
            ],
        },
    )
    result = client.get(
        f"/api/v1/projects/{project_id}/manuscripts/{manuscript.json()['id']}/integrity"
    )
    assert result.status_code == 200
    assert result.json()["valid"] is False
    assert result.json()["unknown_citation_ids"] == ["not-a-project-paper"]
