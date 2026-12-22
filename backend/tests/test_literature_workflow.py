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
