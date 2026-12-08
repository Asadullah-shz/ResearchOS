from __future__ import annotations

from typing import Literal
import httpx
from pydantic import BaseModel

ProviderName = Literal["crossref", "openalex"]


class AcademicPaper(BaseModel):
    provider: ProviderName
    provider_id: str
    title: str
    authors: list[str] = []
    year: int | None = None
    doi: str | None = None
    abstract: str = ""
    source_url: str | None = None


class ProviderError(RuntimeError):
    """Raised when an academic metadata provider is unavailable or returns invalid data."""


def _clean_doi(value: str | None) -> str | None:
    if not value:
        return None
    value = value.strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if value.lower().startswith(prefix):
            value = value[len(prefix):]
    return value.strip().lower() or None


def _year(value: object) -> int | None:
    try:
        year = int(value)  # type: ignore[arg-type]
        return year if 1400 <= year <= 2200 else None
    except (TypeError, ValueError):
        return None


def search_crossref(query: str, page: int, per_page: int, client: httpx.Client | None = None) -> list[AcademicPaper]:
    params = {"query": query, "rows": per_page, "offset": (page - 1) * per_page}
    try:
        if client:
            response = client.get("https://api.crossref.org/works", params=params)
        else:
            with httpx.Client(timeout=8.0, follow_redirects=True, headers={"User-Agent": "ResearchOS/0.1 (academic metadata search)"}) as session:
                response = session.get("https://api.crossref.org/works", params=params)
        response.raise_for_status()
        payload = response.json()["message"]["items"]
    except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
        raise ProviderError("Crossref search failed. Try again later.") from exc

    results = []
    for item in payload:
        title = (item.get("title") or [""])[0].strip()
        if not title:
            continue
        authors = [f"{a.get('given', '').strip()} {a.get('family', '').strip()}".strip()
                   for a in item.get("author", []) if a.get("family") or a.get("given")]
        date_parts = item.get("published", {}).get("date-parts", [[]])
        year = _year(date_parts[0][0]) if date_parts and date_parts[0] else None
        doi = _clean_doi(item.get("DOI"))
        results.append(AcademicPaper(
            provider="crossref", provider_id=doi or item.get("URL", title),
            title=title, authors=authors, year=year, doi=doi,
            abstract=item.get("abstract", ""),
            source_url=item.get("URL") or (f"https://doi.org/{doi}" if doi else None),
        ))
    return results


def search_openalex(query: str, page: int, per_page: int, client: httpx.Client | None = None) -> list[AcademicPaper]:
    params = {"search": query, "per-page": per_page, "page": page}
    try:
        if client:
            response = client.get("https://api.openalex.org/works", params=params)
        else:
            with httpx.Client(timeout=8.0, follow_redirects=True, headers={"User-Agent": "ResearchOS/0.1"}) as session:
                response = session.get("https://api.openalex.org/works", params=params)
        response.raise_for_status()
        payload = response.json()["results"]
    except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
        raise ProviderError("OpenAlex search failed. Try again later.") from exc

    results = []
    for item in payload:
        title = (item.get("title") or "").strip()
        if not title:
            continue
        authors = [auth.get("author", {}).get("display_name", "").strip()
                   for auth in item.get("authorships", []) if auth.get("author", {}).get("display_name")]
        doi = _clean_doi(item.get("doi"))
        results.append(AcademicPaper(
            provider="openalex", provider_id=item.get("id", doi or title),
            title=title, authors=authors, year=_year(item.get("publication_year")),
            doi=doi, abstract="", source_url=item.get("doi") or item.get("id"),
        ))
    return results


def search_papers(provider: ProviderName, query: str, page: int, per_page: int) -> list[AcademicPaper]:
    if provider == "crossref":
        return search_crossref(query, page, per_page)
    return search_openalex(query, page, per_page)
