from __future__ import annotations

from typing import Literal
import xml.etree.ElementTree as ET
import httpx
from pydantic import BaseModel

ProviderName = Literal["crossref", "openalex", "arxiv", "europe_pmc"]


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
    if provider == "openalex":
        return search_openalex(query, page, per_page)
    if provider == "arxiv":
        return search_arxiv(query, page, per_page)
    return search_europe_pmc(query, page, per_page)


def search_arxiv(query: str, page: int, per_page: int, client: httpx.Client | None = None) -> list[AcademicPaper]:
    params = {"search_query": f"all:{query}", "start": (page - 1) * per_page, "max_results": per_page}
    headers = {"User-Agent": "ResearchOS/0.2 (academic literature discovery)"}
    try:
        if client:
            response = client.get("https://export.arxiv.org/api/query", params=params)
        else:
            with httpx.Client(timeout=12.0, follow_redirects=True, headers=headers) as session:
                response = session.get("https://export.arxiv.org/api/query", params=params)
        response.raise_for_status()
        root = ET.fromstring(response.text)
    except (httpx.HTTPError, ET.ParseError, ValueError) as exc:
        raise ProviderError("arXiv search failed. Try again later.") from exc

    ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
    results = []
    for entry in root.findall("atom:entry", ns):
        identifier = entry.findtext("atom:id", default="", namespaces=ns).strip()
        title = " ".join(entry.findtext("atom:title", default="", namespaces=ns).split())
        if not title or not identifier:
            continue
        authors = [item.findtext("atom:name", default="", namespaces=ns).strip()
                   for item in entry.findall("atom:author", ns)]
        published = entry.findtext("atom:published", default="", namespaces=ns)
        year = _year(published[:4] if published else None)
        doi = _clean_doi(entry.findtext("arxiv:doi", default="", namespaces=ns))
        results.append(AcademicPaper(
            provider="arxiv", provider_id=identifier, title=title, authors=authors,
            year=year, doi=doi, abstract=" ".join(entry.findtext("atom:summary", default="", namespaces=ns).split()),
            source_url=identifier,
        ))
    return results


def search_europe_pmc(query: str, page: int, per_page: int, client: httpx.Client | None = None) -> list[AcademicPaper]:
    params = {"query": query, "format": "json", "pageSize": per_page, "page": page}
    try:
        if client:
            response = client.get("https://www.ebi.ac.uk/europepmc/webservices/rest/search", params=params)
        else:
            with httpx.Client(timeout=12.0, follow_redirects=True, headers={"User-Agent": "ResearchOS/0.2"}) as session:
                response = session.get("https://www.ebi.ac.uk/europepmc/webservices/rest/search", params=params)
        response.raise_for_status()
        payload = response.json()["resultList"]["result"]
    except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
        raise ProviderError("Europe PMC search failed. Try again later.") from exc

    results = []
    for item in payload:
        title = (item.get("title") or "").strip()
        if not title:
            continue
        pmcid = item.get("pmcid")
        pmid = item.get("pmid")
        source_url = f"https://europepmc.org/articles/{pmcid}" if pmcid else (f"https://europepmc.org/article/MED/{pmid}" if pmid else None)
        year = _year((item.get("firstPublicationDate") or "")[:4])
        results.append(AcademicPaper(
            provider="europe_pmc", provider_id=pmcid or pmid or item.get("id", title),
            title=title, authors=[name.strip() for name in (item.get("authorString") or "").split(",") if name.strip()],
            year=year, doi=_clean_doi(item.get("doi")), abstract=item.get("abstractText") or "",
            source_url=source_url,
        ))
    return results
