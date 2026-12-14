"""Lightweight lexical relevance ranking for evidence chunks.

This is a transparent BM25-style baseline, not embedding/semantic retrieval.
It returns source chunk records unchanged except for a numeric relevance score.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from typing import Iterable

_TOKEN_RE = re.compile(r"[^\W_][\w-]*", re.UNICODE)


def tokenize(text: str) -> list[str]:
    return [token.lower() for token in _TOKEN_RE.findall(text) if len(token) >= 2]


def rank_chunks(query: str, chunks: Iterable[dict], limit: int = 8) -> list[dict]:
    query_terms = list(dict.fromkeys(tokenize(query)))
    if not query_terms or limit < 1:
        return []

    documents = list(chunks)
    if not documents:
        return []

    tokenized = [tokenize(item.get("content", "")) for item in documents]
    lengths = [len(tokens) for tokens in tokenized]
    average_length = sum(lengths) / max(len(lengths), 1)

    # Count each query term once per chunk. Precomputing document frequency
    # avoids rescanning every token list separately for every query term.
    query_term_set = set(query_terms)
    document_frequency = Counter(
        term
        for tokens in tokenized
        for term in set(tokens).intersection(query_term_set)
    )

    ranked = []
    k1, b = 1.5, 0.75
    query_phrase = " ".join(query_terms)
    for item, tokens, length in zip(documents, tokenized, lengths):
        frequencies = Counter(tokens)
        score = 0.0
        for term in query_terms:
            frequency = frequencies[term]
            if not frequency:
                continue
            df = document_frequency[term]
            idf = math.log(1 + (len(documents) - df + 0.5) / (df + 0.5))
            denominator = frequency + k1 * (1 - b + b * length / max(average_length, 1))
            score += idf * frequency * (k1 + 1) / denominator
        coverage = sum(1 for term in query_terms if frequencies[term]) / len(query_terms)
        score += coverage * 0.35
        content = item.get("content", "").lower()
        if query_phrase and query_phrase in content:
            score += 1.0
        if score <= 0:
            continue
        ranked.append({**item, "relevance_score": round(score, 6)})

    ranked.sort(key=lambda item: (-item["relevance_score"], item.get("page_number", 0), item.get("chunk_index", 0)))
    return ranked[:limit]
