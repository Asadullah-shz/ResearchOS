"""Extract reviewable evidence-passage candidates from ingested PDF chunks.

Pattern matches are preferred; sufficiently long unmatched sentences are surfaced as
general candidates so short or non-standard PDFs do not silently produce zero review items.
"""
from __future__ import annotations

import re

_PATTERNS = {
    "methods": re.compile(r"\b(methods?|methodology|we used|we conducted|participants were|dataset consisted|experimental setup|procedure)\b", re.I),
    "results": re.compile(r"\b(results?|we found|we observed|accuracy|precision|recall|significant(?:ly)?|outperformed|improved by)\b", re.I),
    "limitations": re.compile(r"\b(limitations?|threats to validity|future work|however|limitation|not generaliz|small sample|bias)\b", re.I),
    "population": re.compile(r"\b(participants?|patients?|subjects?|cohort|sample size|n\s*=\s*\d+)\b", re.I),
}


def extract_evidence_candidates(chunks: list[dict], max_candidates: int = 100) -> list[dict]:
    if max_candidates < 1:
        raise ValueError("max_candidates must be at least 1")
    candidates = []
    seen = set()
    for chunk in chunks:
        content = chunk.get("content", "")
        for match in re.finditer(r"[^.!?]+[.!?]?", content):
            sentence = match.group(0).strip()
            start, end = match.start(), match.end()
            if len(sentence) < 35 or len(sentence) > 1200:
                continue
            labels = [name for name, pattern in _PATTERNS.items() if pattern.search(sentence)]
            if not labels and len(sentence) >= 80:
                labels = ["general"]
            if not labels:
                continue
            key = (chunk.get("id"), sentence.casefold())
            if key in seen:
                continue
            seen.add(key)
            candidates.append({
                "document_id": chunk.get("document_id"),
                "chunk_id": chunk.get("id"),
                "filename": chunk.get("filename"),
                "page_number": chunk.get("page_number"),
                "char_start": (chunk.get("char_start") or 0) + start,
                "char_end": (chunk.get("char_start") or 0) + end,
                "text": sentence,
                "candidate_categories": labels,
                "status": "candidate_unreviewed",
                "warning": "Pattern-based passage retrieval with a general-sentence fallback; assess context, study design, and exact claim support.",
            })
            if len(candidates) >= max_candidates:
                return candidates
    return candidates
