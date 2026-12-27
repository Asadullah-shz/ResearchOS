from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app import store

client = TestClient(app)


def register_and_login():
    email = f"researcher-{uuid4().hex[:10]}@example.com"
    password = "Strong-test-password-2026!"
    response = client.post("/api/v1/auth/register", json={"email": email, "password": password})
    assert response.status_code == 201
    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"



def test_cors_preflight_does_not_require_bearer_token():
    response = client.options(
        "/api/v1/projects",
        headers={
            "Authorization": "",
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"

def test_authentication_required_for_api():
    response = client.get("/api/v1/projects", headers={"Authorization": ""})
    assert response.status_code == 401


def test_register_login_and_project_ownership(monkeypatch, tmp_path):
    monkeypatch.setattr(store.settings, "database_url", f"sqlite:///{tmp_path}/test.db")
    store.init_db()
    headers = register_and_login()
    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Test project", "description": "test", "research_question": "Does API work?"},
    )
    assert project.status_code == 201
    pid = project.json()["id"]
    assert client.get("/api/v1/projects", headers=headers).json()[0]["id"] == pid
    paper = client.post(
        f"/api/v1/projects/{pid}/papers",
        headers=headers,
        json={"title": "Test paper", "authors": ["A. Author"], "year": 2024, "doi": "10.1234/test"},
    )
    assert paper.status_code == 201
    assert client.get(f"/api/v1/projects/{pid}/papers", headers=headers).json()[0]["title"] == "Test paper"
    note = client.post(
        f"/api/v1/projects/{pid}/notes",
        headers=headers,
        json={"title": "Idea", "content": "An insight"},
    )
    assert note.status_code == 201
    assert client.get(f"/api/v1/projects/{pid}/notes", headers=headers).json()[0]["content"] == "An insight"


def test_user_cannot_access_another_users_project():
    owner_headers = register_and_login()
    project = client.post("/api/v1/projects", headers=owner_headers, json={"name": "Private project"})
    assert project.status_code == 201
    other_headers = register_and_login()
    response = client.get(f"/api/v1/projects/{project.json()['id']}", headers=other_headers)
    assert response.status_code == 404


def test_missing_project_returns_404():
    headers = register_and_login()
    assert client.get("/api/v1/projects/not-found", headers=headers).status_code == 404


def test_login_verifies_dummy_hash_for_unknown_account(monkeypatch):
    from app import main as main_module

    calls = []

    def record_verification(password, encoded):
        calls.append((password, encoded))
        return False

    monkeypatch.setattr(main_module, "verify_password", record_verification)
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "not-registered@example.com", "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"
    assert len(calls) == 1
    assert calls[0][1].startswith("pbkdf2_sha256$310000$")


def test_cors_preflight_allows_manuscript_put():
    response = client.options(
        "/api/v1/projects/example/manuscripts/example",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert response.status_code == 200
    assert "PUT" in response.headers["access-control-allow-methods"]


def test_parquet_dataset_upload_and_analysis(monkeypatch, tmp_path):
    import pyarrow as pa
    import pyarrow.parquet as pq

    monkeypatch.setattr(store.settings, "database_url", f"sqlite:///{tmp_path}/parquet.db")
    monkeypatch.setattr(store.settings, "storage_dir", str(tmp_path / "storage"))
    store.init_db()
    headers = register_and_login()
    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Parquet integration test"},
    )
    assert project.status_code == 201
    project_id = project.json()["id"]

    sink = pa.BufferOutputStream()
    pq.write_table(
        pa.table({"score": [1.0, 2.0, 3.0], "system": ["A", "A", "B"]}),
        sink,
    )
    uploaded = client.post(
        f"/api/v1/projects/{project_id}/datasets/upload",
        headers=headers,
        files={"file": ("benchmark.parquet", sink.getvalue().to_pybytes(), "application/vnd.apache.parquet")},
    )
    assert uploaded.status_code == 201
    dataset = uploaded.json()
    assert dataset["filename"] == "benchmark.parquet"
    assert dataset["row_count"] == 3
    assert dataset["column_count"] == 2

    analysis = client.post(
        f"/api/v1/projects/{project_id}/datasets/{dataset['id']}/analysis",
        headers=headers,
        json={"max_rows": 100},
    )
    assert analysis.status_code == 201
    assert analysis.json()["result"]["source_format"] == "parquet"
    assert analysis.json()["result"]["numeric_summary"][0]["mean"] == 2.0


def test_research_plan_revision_and_milestone_approval(monkeypatch, tmp_path):
    import hashlib
    import json

    monkeypatch.setattr(store.settings, "database_url", f"sqlite:///{tmp_path}/planning.db")
    store.init_db()
    headers = register_and_login()
    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Planning lifecycle", "research_question": "How do AI agents resolve software engineering tasks?"},
    )
    assert project.status_code == 201
    project_id = project.json()["id"]

    payload = {
        "title": "Research protocol",
        "research_question": "How effectively do LLM agents resolve real-world software engineering tasks?",
        "objectives": ["Compare agent architectures", "Assess benchmark limitations"],
        "hypotheses": ["Tool interface design influences task success"],
        "methodology": "Conduct a structured literature review and analyze benchmark-level outcomes.",
        "inclusion_criteria": ["Peer-reviewed or preprint primary studies"],
        "exclusion_criteria": ["Studies without an identifiable evaluation method"],
        "planned_outputs": ["Evidence matrix", "Manuscript"],
        "assumptions": ["Reported benchmark results are independently reproducible only when artifacts are available"],
    }
    created = client.post(f"/api/v1/projects/{project_id}/research-plans", headers=headers, json=payload)
    assert created.status_code == 201, created.text
    plan = created.json()
    assert plan["version"] == 1
    assert plan["status"] == "draft"
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert plan["content_sha256"] == hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    approval_payload = {
        "milestone": "protocol",
        "artifact_type": "research_plan",
        "artifact_id": plan["id"],
        "artifact_version": plan["version"],
        "artifact_sha256": plan["content_sha256"],
        "summary": "Approve the research question, objectives, hypotheses and methodology before evidence collection.",
    }
    approval_response = client.post(f"/api/v1/projects/{project_id}/approvals", headers=headers, json=approval_payload)
    assert approval_response.status_code == 201, approval_response.text
    approval = approval_response.json()
    assert approval["status"] == "pending"
    duplicate = client.post(f"/api/v1/projects/{project_id}/approvals", headers=headers, json=approval_payload)
    assert duplicate.status_code == 409
    assert client.get(f"/api/v1/projects/{project_id}/research-plans/{plan['id']}", headers=headers).json()["status"] == "awaiting_approval"

    revision_payload = {**payload, "methodology": "Revised methodology: conduct a structured literature review, preregister screening criteria, and analyze benchmark-level outcomes."}
    blocked = client.post(f"/api/v1/projects/{project_id}/research-plans/{plan['id']}/revisions", headers=headers, json=revision_payload)
    assert blocked.status_code == 409

    decision = client.post(
        f"/api/v1/projects/{project_id}/approvals/{approval['id']}/decision",
        headers=headers,
        json={"decision": "approved", "rationale": "The protocol scope and proposed methodology are acceptable for the next research stage."},
    )
    assert decision.status_code == 200
    assert decision.json()["status"] == "approved"
    assert client.get(f"/api/v1/projects/{project_id}/research-plans/{plan['id']}", headers=headers).json()["status"] == "approved"

    revised = client.post(f"/api/v1/projects/{project_id}/research-plans/{plan['id']}/revisions", headers=headers, json=revision_payload)
    assert revised.status_code == 201, revised.text
    assert revised.json()["version"] == 2
    assert revised.json()["status"] == "draft"
    assert revised.json()["content_sha256"] != plan["content_sha256"]



def test_only_project_owner_can_approve_research_milestones(monkeypatch, tmp_path):
    monkeypatch.setattr(store.settings, "database_url", f"sqlite:///{tmp_path}/approval-owner.db")
    store.init_db()
    owner_headers = register_and_login()
    project = client.post("/api/v1/projects", headers=owner_headers, json={"name": "Owner approval"})
    project_id = project.json()["id"]

    editor_email = f"editor-{uuid4().hex[:10]}@example.com"
    editor_password = "Strong-editor-password-2026!"
    registered = client.post("/api/v1/auth/register", json={"email": editor_email, "password": editor_password})
    assert registered.status_code == 201
    editor_login = client.post("/api/v1/auth/login", json={"email": editor_email, "password": editor_password})
    editor_headers = {"Authorization": f"Bearer {editor_login.json()['access_token']}"}
    added = client.post(
        f"/api/v1/projects/{project_id}/members",
        headers=owner_headers,
        json={"email": editor_email, "role": "editor"},
    )
    assert added.status_code == 201

    payload = {
        "title": "Protocol",
        "research_question": "How do autonomous agents perform on software engineering benchmarks?",
        "objectives": ["Compare approaches"],
        "methodology": "Review primary studies and compare their documented benchmark methodology.",
    }
    plan = client.post(f"/api/v1/projects/{project_id}/research-plans", headers=owner_headers, json=payload).json()
    approval = client.post(
        f"/api/v1/projects/{project_id}/approvals",
        headers=owner_headers,
        json={
            "milestone": "protocol",
            "artifact_type": "research_plan",
            "artifact_id": plan["id"],
            "artifact_version": 1,
            "artifact_sha256": plan["content_sha256"],
            "summary": "Owner approval required before evidence collection begins.",
        },
    ).json()

    denied = client.post(
        f"/api/v1/projects/{project_id}/approvals/{approval['id']}/decision",
        headers=editor_headers,
        json={"decision": "approved", "rationale": "Attempted editor approval."},
    )
    assert denied.status_code == 403


def test_json_jsonl_and_xlsx_dataset_upload_and_analysis(monkeypatch, tmp_path):
    from io import BytesIO
    from openpyxl import Workbook

    monkeypatch.setattr(store.settings, "database_url", f"sqlite:///{tmp_path}/tabular-formats.db")
    monkeypatch.setattr(store.settings, "storage_dir", str(tmp_path / "storage"))
    store.init_db()
    headers = register_and_login()
    project = client.post("/api/v1/projects", headers=headers, json={"name": "Tabular formats"})
    project_id = project.json()["id"]

    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["score", "system"])
    sheet.append([1, "A"])
    sheet.append([2, "A"])
    sheet.append([3, "B"])
    xlsx = BytesIO()
    workbook.save(xlsx)
    workbook.close()

    fixtures = [
        ("scores.json", b'[{"score":1,"system":"A"},{"score":2,"system":"A"},{"score":3,"system":"B"}]', "application/json", "json"),
        ("scores.jsonl", b'{"score":1,"system":"A"}\n{"score":2,"system":"A"}\n{"score":3,"system":"B"}\n', "application/x-ndjson", "jsonl"),
        ("scores.xlsx", xlsx.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
    ]
    for filename, content, content_type, source_format in fixtures:
        uploaded = client.post(
            f"/api/v1/projects/{project_id}/datasets/upload",
            headers=headers,
            files={"file": (filename, content, content_type)},
        )
        assert uploaded.status_code == 201, uploaded.text
        dataset = uploaded.json()
        assert dataset["row_count"] == 3
        analysis = client.post(
            f"/api/v1/projects/{project_id}/datasets/{dataset['id']}/analysis",
            headers=headers,
            json={"max_rows": 100},
        )
        assert analysis.status_code == 201, analysis.text
        result = analysis.json()["result"]
        assert result["source_format"] == source_format
        assert result["numeric_summary"][0]["mean"] == 2.0


def test_dataset_upload_creates_version_lineage_and_provenance(monkeypatch, tmp_path):
    monkeypatch.setattr(store.settings, "database_url", f"sqlite:///{tmp_path}/dataset-lineage.db")
    monkeypatch.setattr(store.settings, "storage_dir", str(tmp_path / "storage"))
    store.init_db()
    headers = register_and_login()
    project = client.post("/api/v1/projects", headers=headers, json={"name": "Dataset lineage"})
    project_id = project.json()["id"]

    first = client.post(
        f"/api/v1/projects/{project_id}/datasets/upload",
        headers=headers,
        data={"source_url": "https://example.org/dataset-v1", "license": "CC BY 4.0"},
        files={"file": ("benchmark.csv", b"score,system\n1,A\n2,B\n", "text/csv")},
    )
    assert first.status_code == 201, first.text
    first_data = first.json()
    assert first_data["version"] == 1
    assert first_data["parent_dataset_id"] is None
    assert first_data["license"] == "CC BY 4.0"

    second = client.post(
        f"/api/v1/projects/{project_id}/datasets/upload",
        headers=headers,
        data={"source_url": "https://example.org/dataset-v2", "license": "CC BY 4.0"},
        files={"file": ("benchmark.csv", b"score,system,split\n1,A,train\n2,B,test\n3,C,validation\n", "text/csv")},
    )
    assert second.status_code == 201, second.text
    second_data = second.json()
    assert second_data["version"] == 2
    assert second_data["dataset_group_id"] == first_data["dataset_group_id"]
    assert second_data["parent_dataset_id"] == first_data["id"]
    drift = client.get(f"/api/v1/projects/{project_id}/datasets/{second_data['id']}/schema-drift", headers=headers)
    assert drift.status_code == 200, drift.text
    assert any(item["column"] == "split" and item["change"] == "added" for item in drift.json()["changes"])
    card = client.get(f"/api/v1/projects/{project_id}/datasets/{second_data['id']}/data-card", headers=headers)
    assert card.status_code == 200, card.text
    assert card.json()["sha256"] == second_data["sha256"]
    assert card.json()["license"] == "CC BY 4.0"
