import pytest

from app.retrieval_evaluation import (
    evaluate_ranking,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)


def test_precision_at_k_uses_k_as_denominator():
    assert precision_at_k(["a", "x", "b"], {"a", "b"}, 4) == 0.5


def test_recall_at_k_uses_all_relevant_judgments():
    assert recall_at_k(["x", "a", "b"], {"a", "b", "c"}, 2) == pytest.approx(1 / 3)


def test_reciprocal_rank_uses_first_relevant_position():
    assert reciprocal_rank(["x", "y", "a"], {"a", "b"}) == pytest.approx(1 / 3)
    assert reciprocal_rank(["x", "y"], {"a"}) == 0.0


def test_ndcg_rewards_better_ordering():
    judgments = {"high": 3, "low": 1, "irrelevant": 0}
    ideal = ndcg_at_k(["high", "low", "irrelevant"], judgments, 3)
    reversed_order = ndcg_at_k(["low", "high", "irrelevant"], judgments, 3)
    assert ideal == pytest.approx(1.0)
    assert reversed_order < ideal


def test_empty_judgments_are_well_defined():
    assert precision_at_k(["a"], set(), 5) == pytest.approx(0.2)
    assert recall_at_k(["a"], set(), 5) == 0.0
    assert ndcg_at_k(["a"], {}, 5) == 0.0


@pytest.mark.parametrize("k", [0, -1, True, 1.5])
def test_metrics_reject_invalid_k(k):
    with pytest.raises(ValueError, match="positive integer"):
        precision_at_k(["a"], {"a"}, k)


def test_ndcg_rejects_invalid_grades():
    with pytest.raises(ValueError, match="non-negative integers"):
        ndcg_at_k(["a"], {"a": -1}, 1)


def test_evaluate_ranking_returns_expected_metrics():
    result = evaluate_ranking(
        ["paper-1", "paper-3", "paper-2"],
        {"paper-1", "paper-2"},
        k=2,
        graded_relevance={"paper-1": 2, "paper-2": 1, "paper-3": 0},
    )
    assert result["retrieved_count"] == 3
    assert result["relevant_count"] == 2
    assert result["precision_at_k"] == 0.5
    assert result["recall_at_k"] == 0.5
    assert result["reciprocal_rank"] == 1.0
    assert result["ndcg_at_k"] == pytest.approx(1.0)
