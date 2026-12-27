"""Deterministic metadata-quality and DOI update checks for literature sources.

Crossref metadata is a discovery signal, not a peer-review or scientific-quality verdict.
"""
from __future__ import annotations

import re
from urllib.parse import quote
import httpx

CROSSREF_API = "https://api.crossref.org/works/"
USER_AGENT = "ResearchOS/0.2 (literature metadata verification)"


def normalize_doi(value: str | None) -> str | None:
    if not value:
        return None
    doi = value.strip()
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", doi, flags=re.I)
    doi = re.sub(r"^doi:\s*", "", doi, flags=re.I)
    return doi.strip().lower() or None


def assess_source_metadata(source: dict, client: httpx.Client | None = None) -> dict:
    doi = normalize_doi(source.get("doi"))
    title = (source.get("title") or "").strip()
    authors = source.get("authors") or []
    year = source.get("year")
    checks = {
        "has_title": bool(title),
        "has_doi": bool(doi),
        "has_authors": bool(authors),
        "has_publication_year": isinstance(year, int) and 1400 <= year <= 2200,
        "has_source_url": bool(source.get("source_url")),
        "has_abstract": bool(source.get("abstract")),
    }
    warnings = [f"Missing {key.removeprefix('has_').replace('_', ' ')} metadata" for key, ok in checks.items() if not ok]
    update_status = "not_checked"
    update_relations: list[dict] = []
    if doi:
        try:
            if client:
                response = client.get(CROSSREF_API + quote(doi, safe=""))
            else:
                with httpx.Client(timeout=10.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as session:
                    response = session.get(CROSSREF_API + quote(doi, safe=""))
            if response.status_code == 404:
                update_status = "doi_not_found_in_crossref"
                warnings.append("DOI was not found in Crossref; verify DOI and metadata with the publisher.")
            else:
                response.raise_for_status()
                message = response.json().get("message", {})
                relations = message.get("relation", {}) or {}
                for relation_type, records in relations.items():
                    for record in records if isinstance(records, list) else []:
                        update_relations.append({"type": relation_type, "id": record.get("id"), "id_type": record.get("id-type")})
                relation_names = {item["type"].casefold() for item in update_relations}
                if any("retract" in name for name in relation_names):
                    update_status = "possible_retraction_relation"
                    warnings.append("Crossref reports a retraction-related relationship. Inspect the linked update notice before citing.")
                elif any(any(term in name for term in ("correction", "update", "erratum")) for name in relation_names):
                    update_status = "has_update_relation"
                    warnings.append("Crossref reports a correction or update relationship; inspect the linked record.")
                else:
                    update_status = "no_crossref_update_relation_found"
        except (httpx.HTTPError, ValueError, TypeError):
            update_status = "check_unavailable"
            warnings.append("Crossref update/retraction check could not be completed; absence of a warning is not evidence of no retraction.")
    completeness = round(sum(checks.values()) / len(checks), 4)
    return {
        "source": {"title": title, "doi": doi, "source_url": source.get("source_url")},
        "metadata_completeness": completeness,
        "metadata_checks": checks,
        "crossref_update_status": update_status,
        "crossref_update_relations": update_relations,
        "warnings": warnings,
        "limitations": [
            "Metadata completeness is not a measure of methodological quality or truth.",
            "Crossref relationship metadata is incomplete; check publisher and Retraction Watch records independently where appropriate.",
            "A source is never automatically accepted or excluded by this assessment.",
        ],
    }
