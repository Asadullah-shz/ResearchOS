from app.academic_search import AcademicPaper
from app import literature_workflow


def test_literature_workflow_deduplicates_and_ranks(monkeypatch):
    papers = [
        AcademicPaper(
            provider="crossref",
            provider_id="doi:one",
            title="Graph neural networks for drug discovery",
            authors=["A. Researcher"],
            year=2025,
            doi="10.1000/one",
            abstract="Graph learning improves molecular property prediction.",
        ),
        AcademicPaper(
            provider="openalex",
            provider_id="doi:one-copy",
            title="Graph neural networks for drug discovery",
            authors=["B. Researcher"],
            year=2024,
            doi="10.1000/one",
            abstract="Duplicate metadata record.",
        ),
        AcademicPaper(
            provider="crossref",
            provider_id="doi:two",
            title="A survey of climate adaptation",
            year=2022,
            doi="10.1000/two",
            abstract="Climate policy and adaptation planning.",
        ),
    ]
    monkeypatch.setattr(literature_workflow, "search_papers", lambda *args: papers)

    result = literature_workflow.run_literature_review(
        "graph neural networks drug discovery",
        provider="crossref",
        page=1,
        per_page=10,
    )

    assert result["status"] == "candidate_unreviewed"
    assert result["summary"]["retrieved_count"] == 3
    assert result["summary"]["unique_candidate_count"] == 2
    assert result["candidates"][0]["doi"] == "10.1000/one"
    assert result["candidates"][0]["relevance_score"] > result["candidates"][1]["relevance_score"]
    assert result["candidates"][0]["screening_status"] == "awaiting_researcher_screening"
    assert len(result["warnings"]) >= 3


def test_literature_workflow_handles_empty_search(monkeypatch):
    monkeypatch.setattr(literature_workflow, "search_papers", lambda *args: [])
    result = literature_workflow.run_literature_review("rare research question")
    assert result["summary"]["retrieved_count"] == 0
    assert result["candidates"] == []


def test_literature_review_api_persists_and_scopes_workflow(monkeypatch):
    from fastapi.testclient import TestClient

    from app import main as main_module
    from app.main import app

    client = TestClient(app)
    project = client.post("/api/v1/projects", json={"name": "Literature review test"})
    assert project.status_code == 201
    project_id = project.json()["id"]

    expected = {
        "query": "graph neural networks",
        "provider": "crossref",
        "summary": {
            "query": "graph neural networks",
            "provider": "crossref",
            "retrieved_count": 1,
            "unique_candidate_count": 1,
            "awaiting_researcher_screening": 1,
            "status": "candidate_unreviewed",
            "method": "test ranking",
        },
        "candidates": [{
            "title": "Graph neural networks in science",
            "doi": "10.1000/test",
            "relevance_score": 1.0,
            "screening_status": "awaiting_researcher_screening",
        }],
        "warnings": ["Researcher screening is required."],
        "status": "candidate_unreviewed",
    }
    monkeypatch.setattr(main_module, "run_literature_review", lambda *args: expected)

    response = client.post(
        f"/api/v1/projects/{project_id}/literature/reviews",
        json={"query": "graph neural networks", "provider": "crossref"},
    )
    assert response.status_code == 201
    workflow_id = response.json()["id"]
    assert response.json()["candidates"] == expected["candidates"]

    fetched = client.get(
        f"/api/v1/projects/{project_id}/literature/reviews/{workflow_id}"
    )
    assert fetched.status_code == 200
    assert fetched.json()["result"]["summary"] == expected["summary"]

    listed = client.get(f"/api/v1/projects/{project_id}/literature/reviews")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    other_project = client.post("/api/v1/projects", json={"name": "Other project"})
    other_id = other_project.json()["id"]
    hidden = client.get(
        f"/api/v1/projects/{other_id}/literature/reviews/{workflow_id}"
    )
    assert hidden.status_code == 404
