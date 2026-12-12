import json
import httpx
import pytest
from app import store
from app.auth import create_access_token
from app.llm_analysis import analyze_with_llm, ProviderDisabled, ProviderFailure
from app.schemas import PaperAnalysis

SAMPLE = {"summary":"The study reports a limited observational result.","research_question":"Does the approach help?","methods":["observational study"],"population_or_dataset":"A small sample","key_findings":["An association was observed"],"limitations":["Small sample"],"keywords":["study"],"evidence_statements":[{"statement":"An association was observed","chunk_ids":["chunk-a"],"quote":"An association was observed in this sample.","confidence":"moderate"}],"uncertainty":["Causality cannot be inferred"]}


def test_provider_disabled_without_key(monkeypatch):
    monkeypatch.setattr("app.llm_analysis.settings.llm_api_key", "")
    with pytest.raises(ProviderDisabled):
        analyze_with_llm([{"id":"chunk-a","page_number":1,"content":"Source passage text"}])


def test_provider_validates_quote_and_chunk_ids(monkeypatch):
    monkeypatch.setattr("app.llm_analysis.settings.llm_api_key", "test-key")
    monkeypatch.setattr("app.llm_analysis.settings.llm_model", "mock-model")
    def handler(request):
        body = json.loads(request.content)
        assert body["messages"][0]["role"] == "system"
        return httpx.Response(200, json={"choices":[{"message":{"content":json.dumps(SAMPLE)}}]})
    client = httpx.Client(transport=httpx.MockTransport(handler))
    parsed, model, provider = analyze_with_llm([{"id":"chunk-a","page_number":1,"content":"An association was observed in this sample."}], client=client)
    assert parsed.evidence_statements[0].chunk_ids == ["chunk-a"]
    assert model == "mock-model"
    assert provider == "openai-compatible"


def test_provider_rejects_unverified_quote(monkeypatch):
    monkeypatch.setattr("app.llm_analysis.settings.llm_api_key", "test-key")
    invalid = dict(SAMPLE)
    invalid["evidence_statements"] = [{"statement":"This is a claim supported","chunk_ids":["chunk-a"],"quote":"A quote not found in source text.","confidence":"low"}]
    session = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"choices":[{"message":{"content":json.dumps(invalid)}}]})))
    with pytest.raises(ProviderFailure, match="quote"):
        analyze_with_llm([{"id":"chunk-a","page_number":1,"content":"Original passage is stored here."}], client=session)


def test_analysis_endpoint_requires_document(monkeypatch, tmp_path):
    monkeypatch.setattr(store.settings, "database_url", f"sqlite:///{tmp_path}/analysis-api.db")
    store.init_db()
    test_user = store.create_user("analysis-test@example.com", "not-a-real-password-hash")
    project = store.create_project({"name":"Analysis API"}, test_user["id"])
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app, headers={"Authorization": f"Bearer {create_access_token(test_user['id'])}"})
    assert client.post(f"/api/v1/projects/{project['id']}/documents/missing/analysis", json={}).status_code == 404


def test_analysis_schema_bounds_and_defaults():
    parsed = PaperAnalysis.model_validate({"summary":"A concise summary"})
    assert parsed.evidence_statements == []
    assert parsed.uncertainty == []
