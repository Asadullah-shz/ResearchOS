"""LangGraph literature-discovery workflow with explicit screening provenance.

This first workflow orchestrates retrieval, DOI/title deduplication, and
transparent lexical relevance triage. It does not claim to perform a validated
systematic review or scientific synthesis; all candidates require researcher
screening.
"""
from __future__ import annotations

import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.academic_search import ProviderName, search_papers


class LiteratureReviewState(TypedDict, total=False):
    query: str
    provider: ProviderName
    page: int
    per_page: int
    papers: list[dict]
    candidates: list[dict]
    summary: dict
    warnings: list[str]


def _tokens(value: str) -> set[str]:
    return {token for token in re.findall(r"\w+", value.casefold()) if len(token) > 1}


def retrieve_papers(state: LiteratureReviewState) -> dict:
    papers = search_papers(
        state["provider"],
        state["query"],
        state.get("page", 1),
        state.get("per_page", 20),
    )
    return {"papers": [paper.model_dump() for paper in papers]}


def screen_and_rank(state: LiteratureReviewState) -> dict:
    query_terms = _tokens(state["query"])
    seen: set[str] = set()
    candidates: list[dict] = []
    for paper in state.get("papers", []):
        doi = (paper.get("doi") or "").strip().casefold()
        title_key = " ".join(sorted(_tokens(paper.get("title", ""))))
        dedupe_key = f"doi:{doi}" if doi else f"title:{title_key}"
        if not title_key or dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        title_terms = _tokens(paper.get("title", ""))
        abstract_terms = _tokens(paper.get("abstract", ""))
        matched = query_terms.intersection(title_terms | abstract_terms)
        score = round(len(matched) / max(len(query_terms), 1), 4)
        candidates.append({
            **paper,
            "relevance_score": score,
            "matched_query_terms": sorted(matched),
            "screening_status": "awaiting_researcher_screening",
            "screening_rationale": (
                "Lexical overlap only; inspect the abstract and full text before inclusion."
            ),
        })
    candidates.sort(
        key=lambda item: (
            item["relevance_score"],
            item.get("year") or 0,
            item.get("title", "").casefold(),
        ),
        reverse=True,
    )
    return {"candidates": candidates}


def summarize_review(state: LiteratureReviewState) -> dict:
    papers = state.get("papers", [])
    candidates = state.get("candidates", [])
    return {
        "summary": {
            "query": state["query"],
            "provider": state["provider"],
            "retrieved_count": len(papers),
            "unique_candidate_count": len(candidates),
            "awaiting_researcher_screening": len(candidates),
            "status": "candidate_unreviewed",
            "method": "DOI/title deduplication followed by transparent lexical query-term overlap ranking.",
        },
        "warnings": [
            "This is a discovery and triage workflow, not a completed systematic review.",
            "Lexical relevance is not a measure of study quality or scientific validity.",
            "Provider coverage and metadata completeness vary; verify records and screen full texts.",
            "No paper was automatically included or excluded on scientific grounds.",
        ],
    }


def build_literature_review_graph():
    graph = StateGraph(LiteratureReviewState)
    graph.add_node("retrieve_papers", retrieve_papers)
    graph.add_node("screen_and_rank", screen_and_rank)
    graph.add_node("summarize_review", summarize_review)
    graph.add_edge(START, "retrieve_papers")
    graph.add_edge("retrieve_papers", "screen_and_rank")
    graph.add_edge("screen_and_rank", "summarize_review")
    graph.add_edge("summarize_review", END)
    return graph.compile()


_literature_review_graph = build_literature_review_graph()


def run_literature_review(
    query: str,
    provider: ProviderName = "crossref",
    page: int = 1,
    per_page: int = 20,
) -> dict:
    state = _literature_review_graph.invoke({
        "query": query,
        "provider": provider,
        "page": page,
        "per_page": per_page,
    })
    return {
        "query": query,
        "provider": provider,
        "summary": state["summary"],
        "candidates": state["candidates"],
        "warnings": state["warnings"],
        "status": "candidate_unreviewed",
    }
