from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_dataset_upload_persists_metadata_and_enforces_project_scope():
    project = client.post("/api/v1/projects", json={"name": "Dataset test"})
    assert project.status_code == 201
    project_id = project.json()["id"]

    payload = b"subject,score,passed\nA,8.5,true\nB,9.0,false\n"
    uploaded = client.post(
        f"/api/v1/projects/{project_id}/datasets/upload",
        files={"file": ("scores.csv", payload, "text/csv")},
    )
    assert uploaded.status_code == 201
    dataset = uploaded.json()
    assert dataset["row_count"] == 2
    assert dataset["column_count"] == 3
    assert dataset["column_schema"]["columns"][1]["inferred_type"] == "number"

    listed = client.get(f"/api/v1/projects/{project_id}/datasets")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    fetched = client.get(
        f"/api/v1/projects/{project_id}/datasets/{dataset['id']}"
    )
    assert fetched.status_code == 200
    assert fetched.json()["sha256"] == dataset["sha256"]

    duplicate = client.post(
        f"/api/v1/projects/{project_id}/datasets/upload",
        files={"file": ("scores-copy.csv", payload, "text/csv")},
    )
    assert duplicate.status_code == 409

    other_project = client.post("/api/v1/projects", json={"name": "Other dataset project"})
    hidden = client.get(
        f"/api/v1/projects/{other_project.json()['id']}/datasets/{dataset['id']}"
    )
    assert hidden.status_code == 404


def test_dataset_upload_rejects_invalid_csv():
    project = client.post("/api/v1/projects", json={"name": "Invalid dataset test"})
    response = client.post(
        f"/api/v1/projects/{project.json()['id']}/datasets/upload",
        files={"file": ("bad.csv", b"id,id\n1,2\n", "text/csv")},
    )
    assert response.status_code == 422


def test_dataset_upload_rejects_non_csv():
    project = client.post("/api/v1/projects", json={"name": "File type test"})
    response = client.post(
        f"/api/v1/projects/{project.json()['id']}/datasets/upload",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 415


def test_dataset_analysis_is_persisted_and_retrievable():
    project = client.post("/api/v1/projects", json={"name": "EDA test"})
    project_id = project.json()["id"]
    uploaded = client.post(
        f"/api/v1/projects/{project_id}/datasets/upload",
        files={
            "file": (
                "scores.csv",
                b"score,group\n1,A\n2,A\n3,B\n",
                "text/csv",
            )
        },
    )
    assert uploaded.status_code == 201
    dataset_id = uploaded.json()["id"]

    analyzed = client.post(
        f"/api/v1/projects/{project_id}/datasets/{dataset_id}/analysis",
        json={"max_rows": 2},
    )
    assert analyzed.status_code == 201
    assert analyzed.json()["result"]["rows_analyzed"] == 2
    assert analyzed.json()["result"]["numeric_summary"][0]["mean"] == 1.5

    history = client.get(
        f"/api/v1/projects/{project_id}/datasets/{dataset_id}/analysis"
    )
    assert history.status_code == 200
    assert len(history.json()) == 1
