from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_g5_approval_is_bound_to_exact_revision_and_ieee_package_is_gated():
    project = client.post("/api/v1/projects", json={"name": "IEEE manuscript gate"})
    assert project.status_code == 201
    project_id = project.json()["id"]
    manuscript_response = client.post(
        f"/api/v1/projects/{project_id}/manuscripts",
        json={"title": "A Structured Research Paper", "sections": [
            {"heading": "Abstract", "body": "A concise abstract.", "order": 1, "citations": []},
            {"heading": "I. Introduction", "body": "An introduction.", "order": 2, "citations": []},
        ]},
    )
    manuscript = manuscript_response.json()
    manuscript_id = manuscript["id"]

    approval = client.post(
        f"/api/v1/projects/{project_id}/manuscripts/{manuscript_id}/findings-approval"
    )
    assert approval.status_code == 201
    approval_id = approval.json()["id"]
    decision = client.post(
        f"/api/v1/projects/{project_id}/approvals/{approval_id}/decision",
        json={"decision": "approved", "rationale": "Reviewed exact manuscript revision."},
    )
    assert decision.status_code == 200

    ieee_export = client.post(
        f"/api/v1/projects/{project_id}/manuscripts/{manuscript_id}/export",
        json={"format": "latex", "expected_version": 1, "template_id": "ieee_conference_v1"},
    )
    assert ieee_export.status_code == 200
    assert b"\\documentclass[conference]{IEEEtran}" in ieee_export.content

    revision = client.put(
        f"/api/v1/projects/{project_id}/manuscripts/{manuscript_id}",
        json={"title": "Revised Structured Research Paper", "expected_version": 1,
              "sections": [{"heading": "Abstract", "body": "Revised abstract.", "order": 1, "citations": []}]},
    )
    assert revision.status_code == 200
    blocked = client.post(
        f"/api/v1/projects/{project_id}/manuscripts/{manuscript_id}/publication-package",
        json={"expected_version": 2, "target_name": "ieee_conference_v1", "include_formats": ["latex"]},
    )
    assert blocked.status_code == 409

    new_approval = client.post(
        f"/api/v1/projects/{project_id}/manuscripts/{manuscript_id}/findings-approval"
    )
    assert new_approval.status_code == 201
    approved = client.post(
        f"/api/v1/projects/{project_id}/approvals/{new_approval.json()['id']}/decision",
        json={"decision": "approved", "rationale": "Reviewed the revised exact manuscript revision."},
    )
    assert approved.status_code == 200
    package = client.post(
        f"/api/v1/projects/{project_id}/manuscripts/{manuscript_id}/publication-package",
        json={"expected_version": 2, "target_name": "ieee_conference_v1", "include_formats": ["latex"]},
    )
    assert package.status_code == 200
    assert package.headers["content-type"].startswith("application/zip")
