import pytest

from app.evidence_extraction import extract_evidence_candidates


def test_general_fallback_surfaces_long_nonstandard_source_passages():
    text = "The dataset was collected from several independent production facilities and contains measurements recorded under the same standardized laboratory protocol."
    result = extract_evidence_candidates([{"id": "chunk-1", "document_id": "doc-1", "filename": "short.pdf",
                                           "page_number": 1, "char_start": 100, "content": text}])
    assert len(result) == 1
    assert result[0]["candidate_categories"] == ["general"]
    assert result[0]["char_start"] == 100
    assert result[0]["status"] == "candidate_unreviewed"


def test_pattern_matches_keep_specific_categories_and_candidate_limit():
    chunks = [{"id": str(i), "content": "The results showed accuracy improved by a measurable amount in the independent validation sample."} for i in range(5)]
    result = extract_evidence_candidates(chunks, max_candidates=2)
    assert len(result) == 2
    assert "results" in result[0]["candidate_categories"]


def test_candidate_limit_must_be_positive():
    with pytest.raises(ValueError):
        extract_evidence_candidates([], max_candidates=0)
