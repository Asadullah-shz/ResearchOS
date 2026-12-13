from app.retrieval import rank_chunks, tokenize


def test_rank_chunks_prefers_relevant_passage_over_page_order():
    chunks = [
        {"id": "first", "page_number": 1, "chunk_index": 0, "content": "General discussion about methods and data."},
        {"id": "second", "page_number": 8, "chunk_index": 0, "content": "Evidence retrieval with reproducibility and microscopy results."},
        {"id": "third", "page_number": 2, "chunk_index": 0, "content": "Microscopy evidence retrieval methods are reproducible."},
    ]
    ranked = rank_chunks("microscopy evidence retrieval reproducible", chunks, limit=3)
    assert ranked[0]["id"] == "third"
    assert ranked[0]["relevance_score"] > ranked[-1]["relevance_score"]
    assert all("relevance_score" in item for item in ranked)


def test_rank_chunks_returns_empty_for_no_match_or_blank_query():
    chunks = [{"id": "x", "content": "Unrelated document contents"}]
    assert rank_chunks(" ", chunks) == []
    assert rank_chunks("quantumbiology", chunks) == []


def test_tokenize_handles_case_and_punctuation():
    assert tokenize("Evidence-Graph, AI retrieval!") == ["evidence-graph", "ai", "retrieval"]


def test_tokenize_preserves_unicode_academic_terms():
    assert tokenize("Évidence, Ελληνική μεθοδολογία; análisis") == [
        "évidence",
        "ελληνική",
        "μεθοδολογία",
        "análisis",
    ]


def test_unicode_query_ranks_matching_source_chunk():
    chunks = [
        {"id": "unrelated", "content": "General discussion of results."},
        {"id": "match", "content": "Évidence and análisis support the methodology."},
    ]
    ranked = rank_chunks("évidence análisis", chunks)
    assert ranked[0]["id"] == "match"
