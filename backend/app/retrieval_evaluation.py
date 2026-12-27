"""Offline retrieval metrics for researcher-curated relevance judgments.

These metrics evaluate ranking quality; they do not establish scientific validity.
Judgments are supplied by researchers and should be versioned with the evaluation set.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any


def _validate_k(k: int) -> None:
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError("k must be a positive integer")


def _ranked_ids(ranked: Sequence[str], k: int) -> list[str]:
    _validate_k(k)
    return list(ranked[:k])


def precision_at_k(ranked: Sequence[str], relevant: set[str], k: int) -> float:
    """Fraction of the top-k retrieved items judged relevant."""
    items = _ranked_ids(ranked, k)
    if not items:
        return 0.0
    return sum(item in relevant for item in items) / k


def recall_at_k(ranked: Sequence[str], relevant: set[str], k: int) -> float:
    """Fraction of all judged-relevant items found in the top-k."""
    _validate_k(k)
    if not relevant:
        return 0.0
    return sum(item in relevant for item in ranked[:k]) / len(relevant)


def reciprocal_rank(ranked: Sequence[str], relevant: set[str]) -> float:
    """Reciprocal rank of the first relevant result, or zero when absent."""
    for position, item in enumerate(ranked, start=1):
        if item in relevant:
            return 1.0 / position
    return 0.0


def ndcg_at_k(
    ranked: Sequence[str],
    relevance: Mapping[str, int],
    k: int,
) -> float:
    """Normalized discounted cumulative gain for integer graded judgments."""
    _validate_k(k)
    if any(isinstance(score, bool) or not isinstance(score, int) or score < 0 for score in relevance.values()):
        raise ValueError("relevance grades must be non-negative integers")

    def dcg(items: Sequence[str]) -> float:
        return sum(
            (2 ** relevance.get(item, 0) - 1) / math.log2(position + 1)
            for position, item in enumerate(items, start=1)
        )

    actual = dcg(ranked[:k])
    ideal_items = sorted(relevance, key=lambda item: relevance[item], reverse=True)[:k]
    ideal = dcg(ideal_items)
    return actual / ideal if ideal else 0.0


def evaluate_ranking(
    ranked: Sequence[str],
    relevant: set[str],
    *,
    k: int = 10,
    graded_relevance: Mapping[str, int] | None = None,
) -> dict[str, float | int]:
    """Return a compact, deterministic metric summary for one query."""
    result: dict[str, float | int] = {
        "k": k,
        "retrieved_count": len(ranked),
        "relevant_count": len(relevant),
        "precision_at_k": precision_at_k(ranked, relevant, k),
        "recall_at_k": recall_at_k(ranked, relevant, k),
        "reciprocal_rank": reciprocal_rank(ranked, relevant),
    }
    if graded_relevance is not None:
        result["ndcg_at_k"] = ndcg_at_k(ranked, graded_relevance, k)
    return result
