import httpx
from fastapi.testclient import TestClient
from app.main import app
from app import store
from app.academic_search import search_crossref, search_openalex

client = TestClient(app)


def test_crossref_adapter_normalizes_metadata():
    def handler(request):
        return httpx.Response(200, json={"message": {"items": [{
            "title": ["Evidence and AI"],
            "author": [{"given": "Ada", "family": "Lovelace"}],
            "published": {"date-parts": [[2023, 4]]},
            "DOI": "https://doi.org/10.1234/ABC",
            "URL": "https://doi.org/10.1234/ABC",
            "abstract": "Sample abstract"
        }]}})
    session = httpx.Client(transport=httpx.MockTransport(handler))
    result = search_crossref("AI research", 1, 10, client=session)
    assert result[0].title == "Evidence and AI"
    assert result[0].authors == ["Ada Lovelace"]
    assert result[0].year == 2023
    assert result[0].doi == "10.1234/abc"
    assert result[0].abstract == "Sample abstract"


def test_openalex_adapter_normalizes_metadata():
    def handler(request):
        return httpx.Response(200, json={"results": [{
            "id": "https://openalex.org/W123",
            "title": "Research methods",
            "publication_year": 2021,
            "doi": "https://doi.org/10.2222/xyz",
            "authorships": [{"author": {"display_name": "Grace Hopper"}}]
        }]})
    session = httpx.Client(transport=httpx.MockTransport(handler))
    result = search_openalex("research methods", 2, 5, client=session)
    assert result[0].provider == "openalex"
    assert result[0].provider_id == "https://openalex.org/W123"
    assert result[0].authors == ["Grace Hopper"]
    assert result[0].year == 2021


def test_search_endpoint_validates_and_returns_normalized_results(monkeypatch):
    monkeypatch.setattr("app.main.search_papers", lambda source, q, page, per_page: [{
        "provider": source, "provider_id": "10.1234/demo", "title": q,
        "authors": [], "year": 2024, "doi": "10.1234/demo", "abstract": "", "source_url": None
    }])
    response = client.get("/api/v1/search/papers?q=AI+research&source=openalex&page=2&per_page=5")
    assert response.status_code == 200
    assert response.json()[0]["provider"] == "openalex"
    assert response.json()[0]["title"] == "AI research"
    assert client.get("/api/v1/search/papers?q=x").status_code == 422
    assert client.get("/api/v1/search/papers?q=valid&per_page=50").status_code == 422


def test_import_academic_paper_and_doi_duplicate(monkeypatch, tmp_path):
    monkeypatch.setattr(store.settings, "database_url", f"sqlite:///{tmp_path}/import.db")
    store.init_db()
    project = client.post("/api/v1/projects", json={"name": "Import test"})
    pid = project.json()["id"]
    payload = {
        "provider": "crossref", "provider_id": "10.1234/import",
        "title": "Imported paper", "authors": ["A. Researcher"],
        "year": 2022, "doi": "10.1234/import", "abstract": "Abstract",
        "source_url": "https://doi.org/10.1234/import"
    }
    first = client.post(f"/api/v1/projects/{pid}/papers/import", json=payload)
    assert first.status_code == 201
    assert first.json()["title"] == "Imported paper"
    second = client.post(f"/api/v1/projects/{pid}/papers/import", json=payload)
    assert second.status_code == 409
    assert client.get(f"/api/v1/projects/{pid}/papers").json()[0]["doi"] == "10.1234/import"
