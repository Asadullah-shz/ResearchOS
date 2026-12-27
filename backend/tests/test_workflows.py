import json
import pytest
from app import store
from app.auth import create_access_token
from app.workflow_store import (
    create_run, get_run, get_checkpoint, list_events, save_checkpoint,
)
from app.workflow_worker import process_one
from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


def _auth():
    return {"Authorization": f"Bearer {create_access_token('pytest-default-user')}"}


def _approved_plan(project_id):
    user_id = "pytest-default-user"
    content = {
        "title": "Durable workflow test",
        "research_question": "How do software engineering agents perform on benchmark tasks?",
        "objectives": ["Compare methods"],
        "hypotheses": [],
        "methodology": "Use documented search and screening criteria.",
        "inclusion_criteria": [],
        "exclusion_criteria": [],
        "planned_outputs": [],
        "assumptions": [],
    }
    import hashlib
    digest = hashlib.sha256(json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
    plan = store.create_research_plan(project_id, user_id, content, digest)
    store.set_research_plan_status(project_id, plan["plan_id"], plan["version"], "approved")
    return plan


def test_workflow_requires_approved_protocol_and_persists_events(monkeypatch):
    project = store.create_project({"name": "Durable workflow", "research_question": "Agent benchmark"}, "pytest-default-user")
    headers = _auth()
    draft = store.create_research_plan(project["id"], "pytest-default-user", {"research_question": "Agent benchmark"}, "a" * 64)
    response = client.post(
        f"/api/v1/projects/{project['id']}/research-workflows",
        headers=headers,
        json={"plan_id": draft["plan_id"], "plan_version": 1, "query": "agent benchmark", "provider": "crossref"},
    )
    assert response.status_code == 409

    plan = _approved_plan(project["id"])
    response = client.post(
        f"/api/v1/projects/{project['id']}/research-workflows",
        headers=headers,
        json={"plan_id": plan["plan_id"], "plan_version": 1, "query": "", "provider": "crossref"},
    )
    assert response.status_code == 201, response.text
    run = response.json()
    assert run["status"] == "queued"
    assert run["progress"] == 0
    assert len(client.get(f"/api/v1/projects/{project['id']}/research-workflows/{run['id']}/events", headers=headers).json()) == 1


def test_worker_checkpoint_and_owner_approval(monkeypatch):
    project = store.create_project({"name": "Worker pipeline"}, "pytest-default-user")
    plan = _approved_plan(project["id"])
    run = create_run(project["id"], "pytest-default-user", plan["plan_id"], 1, "agent benchmark", "crossref")

    def fake_review(query, provider, page, per_page):
        return {"query": query, "provider": provider, "status": "candidate_unreviewed", "summary": {}, "candidates": [{"title": "A real candidate record"}], "warnings": ["Unreviewed"]}

    monkeypatch.setattr("app.workflow_worker.run_literature_review", fake_review)
    assert process_one("pytest-worker") is True
    saved = get_run(project["id"], run["id"])
    assert saved["status"] == "awaiting_approval"
    assert saved["progress"] == 70
    checkpoint = get_checkpoint(run["id"], "literature_discovery")
    assert checkpoint["payload"]["candidates"][0]["title"] == "A real candidate record"
    events = list_events(run["id"])
    assert [item["event_type"] for item in events][-2:] == ["literature_candidates_persisted", "approval_required"]
    candidates_response = client.get(
        f"/api/v1/projects/{project['id']}/research-workflows/{run['id']}/candidates",
        headers=_auth(),
    )
    assert candidates_response.status_code == 200
    candidate = candidates_response.json()[0]
    blocked = client.post(
        f"/api/v1/projects/{project['id']}/research-workflows/{run['id']}/decision",
        headers=_auth(),
        json={"decision": "approved", "rationale": "Attempt before screening."},
    )
    assert blocked.status_code == 409
    screened = client.post(
        f"/api/v1/projects/{project['id']}/research-workflows/{run['id']}/candidates/{candidate['id']}/decision",
        headers=_auth(),
        json={"decision": "included", "rationale": "Title and abstract meet the protocol criteria; full-text verification remains required."},
    )
    assert screened.status_code == 200
    assert screened.json()["screening_status"] == "included"

    decision = client.post(
        f"/api/v1/projects/{project['id']}/research-workflows/{run['id']}/decision",
        headers=_auth(),
        json={"decision": "approved", "rationale": "Reviewed the retrieved candidate set."},
    )
    assert decision.status_code == 200
    assert decision.json()["status"] == "completed"
    assert decision.json()["progress"] == 100


def test_workflow_worker_retry_and_cancellation(monkeypatch):
    project = store.create_project({"name": "Retry workflow"}, "pytest-default-user")
    plan = _approved_plan(project["id"])
    run = create_run(project["id"], "pytest-default-user", plan["plan_id"], 1, "agent benchmark", "crossref")

    monkeypatch.setattr("app.workflow_worker.run_literature_review", lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("provider unavailable")))
    assert process_one("pytest-worker") is True
    failed = get_run(project["id"], run["id"])
    assert failed["status"] == "queued"
    assert failed["attempt"] == 1
    # Advance the persisted backoff clock to exercise retries deterministically.
    with store.connect() as db:
        db.execute("UPDATE research_workflow_runs SET lease_expires_at=? WHERE id=?", ("2000-01-01T00:00:00+00:00", run["id"]))
    assert process_one("pytest-worker") is True
    with store.connect() as db:
        db.execute("UPDATE research_workflow_runs SET lease_expires_at=? WHERE id=?", ("2000-01-01T00:00:00+00:00", run["id"]))
    assert process_one("pytest-worker") is True
    failed = get_run(project["id"], run["id"])
    assert failed["status"] == "failed"
    assert failed["attempt"] == 3
    retried = client.post(f"/api/v1/projects/{project['id']}/research-workflows/{run['id']}/retry", headers=_auth())
    assert retried.status_code == 200
    assert retried.json()["status"] == "queued"
    assert retried.json()["attempt"] == 0

    another = create_run(project["id"], "pytest-default-user", plan["plan_id"], 1, "agent benchmark", "crossref")
    cancelled = client.post(f"/api/v1/projects/{project['id']}/research-workflows/{another['id']}/cancel", headers=_auth())
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"


def test_checkpoint_hash_detects_payload_tampering():
    project = store.create_project({"name": "Checkpoint integrity"}, "pytest-default-user")
    plan = _approved_plan(project["id"])
    run = create_run(project["id"], "pytest-default-user", plan["plan_id"], 1, "agent benchmark", "crossref")
    save_checkpoint(run["id"], "literature_discovery", "result", {"candidates": [{"title": "Original"}]})
    with store.connect() as db:
        db.execute(
            "UPDATE research_workflow_checkpoints SET payload_json=? WHERE workflow_id=?",
            ('{"candidates":[{"title":"Tampered"}]}', run["id"]),
        )
    with pytest.raises(RuntimeError, match="integrity verification failed"):
        get_checkpoint(run["id"], "literature_discovery")
