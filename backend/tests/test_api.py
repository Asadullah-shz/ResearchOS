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
    import pyarrow.BufferOutputStream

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
    assert analysis.status_code == 200
    assert analysis.json()["result"]["source_format"] == "parquet"
    assert analysis.json()["result"]["numeric_summary"][0]["mean"] == 2.0
