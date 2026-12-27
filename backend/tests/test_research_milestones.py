from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from app.main import app
from app import store
from app.dataset_quality import inspect_dataset, make_split
from app.evidence_extraction import extract_evidence_candidates
from app.literature_quality import assess_source_metadata
from app.academic_search import search_arxiv, search_europe_pmc
from app.experiment_engine import run_experiment

client = TestClient(app)


def auth_headers():
    email = f"r3r5-{uuid4().hex[:10]}@example.org"
    password = "Strong-test-password-2026!"
    response = client.post("/api/v1/auth/register", json={"email": email, "password": password})
    assert response.status_code == 201, response.text
    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def approve(headers, project_id, artifact_type, artifact_id, version, digest, milestone, summary):
    requested = client.post(
        f"/api/v1/projects/{project_id}/approvals",
        headers=headers,
        json={"milestone": milestone, "artifact_type": artifact_type, "artifact_id": artifact_id,
              "artifact_version": version, "artifact_sha256": digest, "summary": summary},
    )
    assert requested.status_code == 201, requested.text
    decision = client.post(
        f"/api/v1/projects/{project_id}/approvals/{requested.json()['id']}/decision",
        headers=headers,
        json={"decision": "approved", "rationale": "Reviewed the exact immutable artifact and approved it."},
    )
    assert decision.status_code == 200, decision.text
    assert decision.json()["status"] == "approved"


def test_source_quality_detects_crossref_retraction_relation():
    def handler(request):
        assert "/works/10.1234%2Fexample" in str(request.url)
        return httpx.Response(200, json={"message": {"relation": {
            "is-retracted-by": [{"id-type": "doi", "id": "10.1234/retraction"}]
        }}})
    with httpx.Client(transport=httpx.MockTransport(handler)) as session:
        result = assess_source_metadata(
            {"title": "Example paper", "authors": ["A. Author"], "year": 2024,
             "doi": "10.1234/example", "abstract": "Abstract", "source_url": "https://doi.org/10.1234/example"},
            client=session,
        )
    assert result["crossref_update_status"] == "possible_retraction_relation"
    assert any("retraction-related" in warning for warning in result["warnings"])


def test_evidence_candidate_extraction_preserves_first_sentence_and_offsets():
    text = "The results show that the proposed method improved accuracy by 12 percent. The method used a controlled experimental procedure with 40 participants."
    candidates = extract_evidence_candidates([{
        "id": "chunk-1", "document_id": "doc-1", "filename": "paper.pdf",
        "page_number": 2, "char_start": 100, "content": text,
    }])
    assert candidates
    assert candidates[0]["text"].startswith("The results show")
    assert candidates[0]["char_start"] == 100
    assert candidates[0]["page_number"] == 2
    assert "results" in candidates[0]["candidate_categories"]


def test_dataset_integrity_and_deterministic_split(tmp_path):
    import csv
    path = tmp_path / "sample.csv"
    rows = [{"x": i, "target": i % 2, "group": f"g{i // 2}"} for i in range(60)]
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=["x", "target", "group"])
        writer.writeheader()
        writer.writerows(rows + [rows[0]])
    from app.dataset_ingestion import infer_csv_schema
    schema = infer_csv_schema(path.read_bytes())
    report = inspect_dataset(str(path), schema)
    assert report["duplicate_row_count"] == 1
    split_a = make_split(str(path), schema, seed=17, train_fraction=.7, validation_fraction=.15,
                         test_fraction=.15, target_column="target", feature_columns=["x", "group"])
    split_b = make_split(str(path), schema, seed=17, train_fraction=.7, validation_fraction=.15,
                         test_fraction=.15, target_column="target", feature_columns=["x", "group"])
    assert split_a["split_sha256"] == split_b["split_sha256"]
    assert not (set(split_a["row_indices"]["train"]) & set(split_a["row_indices"]["test"]))

    grouped = make_split(str(path), schema, seed=19, train_fraction=.7, validation_fraction=.15,
                         test_fraction=.15, strategy="group", group_column="group",
                         target_column="target", feature_columns=["x"])
    rows_with_duplicate = rows + [rows[0]]
    groups_by_partition = {
        name: {rows_with_duplicate[index]["group"] for index in indices}
        for name, indices in grouped["row_indices"].items()
    }
    assert not (groups_by_partition["train"] & groups_by_partition["validation"])
    assert not (groups_by_partition["train"] & groups_by_partition["test"])
    temporal = make_split(str(path), schema, seed=19, train_fraction=.7, validation_fraction=.15,
                          test_fraction=.15, strategy="temporal", time_column="x",
                          target_column="target", feature_columns=["group"])
    assert temporal["temporal_order_valid"] is True

    stratified = make_split(str(path), schema, seed=19, train_fraction=.7, validation_fraction=.15,
                            test_fraction=.15, strategy="stratified", target_column="target",
                            feature_columns=["x", "group"])
    for indices in stratified["row_indices"].values():
        assert {rows_with_duplicate[index]["target"] for index in indices} == {0, 1}


def test_approved_baseline_experiment_is_reproducible_and_gated(monkeypatch, tmp_path):
    monkeypatch.setattr(store.settings, "database_url", f"sqlite:///{tmp_path}/r5.db")
    monkeypatch.setattr(store.settings, "storage_dir", str(tmp_path / "storage"))
    store.init_db()
    headers = auth_headers()
    project = client.post("/api/v1/projects", headers=headers, json={"name": "R5 test"})
    project_id = project.json()["id"]
    plan_response = client.post(
        f"/api/v1/projects/{project_id}/research-plans", headers=headers,
        json={"title": "Approved baseline protocol",
              "research_question": "Can the baseline model classify the supplied observations?",
              "objectives": ["Evaluate a deterministic baseline classifier"],
              "hypotheses": ["The model will learn a measurable signal"],
              "methodology": "Use a predeclared stratified train validation test split and a fixed-seed Random Forest baseline.",
              "inclusion_criteria": ["Rows with complete target labels"],
              "exclusion_criteria": ["Rows with missing target labels"]},
    )
    assert plan_response.status_code == 201, plan_response.text
    plan = plan_response.json()
    approve(headers, project_id, "research_plan", plan["id"], plan["version"], plan["content_sha256"],
            "protocol", "Approve the exact experiment protocol version before dataset and methods work.")

    csv_rows = ["feature,group,target"]
    for index in range(90):
        csv_rows.append(f"{index},{'A' if index % 2 else 'B'},{index % 2}")
    content = ("\n".join(csv_rows) + "\n").encode()
    uploaded = client.post(
        f"/api/v1/projects/{project_id}/datasets/upload", headers=headers,
        files={"file": ("baseline.csv", content, "text/csv")},
    )
    assert uploaded.status_code == 201, uploaded.text
    dataset = uploaded.json()

    validation = client.post(
        f"/api/v1/projects/{project_id}/datasets/{dataset['id']}/validation",
        headers=headers, json={"max_rows": 1000},
    )
    assert validation.status_code == 201, validation.text
    assert validation.json()["result"]["rows_inspected"] == 90

    split = client.post(
        f"/api/v1/projects/{project_id}/datasets/{dataset['id']}/splits",
        headers=headers,
        json={"seed": 42, "train_fraction": .7, "validation_fraction": .15, "test_fraction": .15,
              "strategy": "random", "target_column": "target", "feature_columns": ["feature", "group"]},
    )
    assert split.status_code == 201, split.text
    split_record = split.json()
    approve(headers, project_id, "dataset", dataset["id"], dataset["version"], dataset["sha256"],
            "dataset_methods", "Approve this exact uploaded dataset version and provenance.")
    approve(headers, project_id, "analysis", split_record["id"], 1, split_record["result"]["split_sha256"],
            "dataset_methods", "Approve this exact deterministic train validation test split.")

    experiment = client.post(
        f"/api/v1/projects/{project_id}/experiments", headers=headers,
        json={"name": "Random forest baseline", "dataset_id": dataset["id"],
              "research_plan_id": plan["id"], "research_plan_version": plan["version"],
              "experiment_type": "classification_baseline", "feature_columns": ["feature", "group"],
              "target_column": "target", "split_sha256": split_record["result"]["split_sha256"], "seed": 42},
    )
    assert experiment.status_code == 201, experiment.text
    artifact = experiment.json()
    blocked = client.post(
        f"/api/v1/projects/{project_id}/experiments/{artifact['id']}/run", headers=headers,
    )
    assert blocked.status_code == 409

    approve(headers, project_id, "experiment", artifact["id"], 1, artifact["config_sha256"],
            "experiment_execution", "Approve the exact baseline model, dataset and split configuration.")
    run = client.post(
        f"/api/v1/projects/{project_id}/experiments/{artifact['id']}/run", headers=headers,
    )
    assert run.status_code == 201, run.text
    result = run.json()
    assert result["status"] == "completed"
    assert result["result"]["model"] == "RandomForestClassifier"
    assert result["manifest"]["dataset_sha256"] == dataset["sha256"]
    assert result["manifest"]["seed"] == 42



def test_arxiv_and_europe_pmc_adapters_normalize_records():
    arxiv_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
      <entry><id>https://arxiv.org/abs/2401.12345</id><published>2024-01-02T00:00:00Z</published>
      <title>Evidence grounded research agents</title><summary>Methods and findings in research agents.</summary>
      <author><name>Example Author</name></author><arxiv:doi>10.1234/example</arxiv:doi></entry>
    </feed>"""
    def arxiv_handler(request):
        return httpx.Response(200, text=arxiv_xml, headers={"Content-Type": "application/atom+xml"})
    with httpx.Client(transport=httpx.MockTransport(arxiv_handler)) as session:
        arxiv = search_arxiv("research agents", 1, 10, session)
    assert arxiv[0].provider == "arxiv"
    assert arxiv[0].year == 2024
    assert arxiv[0].doi == "10.1234/example"

    def epmc_handler(request):
        return httpx.Response(200, json={"resultList": {"result": [{
            "id": "123", "pmid": "123", "pmcid": "PMC123", "title": "Clinical evidence study",
            "authorString": "One Author, Two Author", "firstPublicationDate": "2023-05-01",
            "doi": "10.5678/clinical", "abstractText": "A structured clinical abstract."
        }]}})
    with httpx.Client(transport=httpx.MockTransport(epmc_handler)) as session:
        epmc = search_europe_pmc("clinical evidence", 1, 10, session)
    assert epmc[0].provider == "europe_pmc"
    assert epmc[0].source_url == "https://europepmc.org/articles/PMC123"
    assert len(epmc[0].authors) == 2



def test_welch_experiment_records_confidence_interval_and_bonferroni(tmp_path):
    path = tmp_path / "groups.csv"
    path.write_text(
        "group,outcome\nA,1\nA,2\nA,3\nA,4\nA,5\nB,5\nB,6\nB,7\nB,8\nB,9\n",
        encoding="utf-8",
    )
    config = {
        "experiment_type": "independent_t_test", "outcome_column": "outcome",
        "group_column": "group", "parameters": {"alpha": 0.05, "comparison_count": 2, "correction": "bonferroni"},
        "dataset_id": "dataset-1", "dataset_sha256": "a" * 64,
        "config_sha256": "b" * 64, "seed": 42,
    }
    result, manifest = run_experiment(config, str(path))
    assert result["test_name"] == "Welch independent-samples t-test"
    assert result["effective_alpha"] == 0.025
    assert result["correction"] == "bonferroni"
    assert len(result["effect"]["confidence_interval"]) == 2
    assert manifest["dataset_sha256"] == "a" * 64



def test_source_quality_api_persists_assessment(monkeypatch, tmp_path):
    monkeypatch.setattr(store.settings, "database_url", f"sqlite:///{tmp_path}/source-quality.db")
    monkeypatch.setattr(store.settings, "storage_dir", str(tmp_path / "storage"))
    store.init_db()
    headers = auth_headers()
    project = client.post("/api/v1/projects", headers=headers, json={"name": "Source quality"})
    project_id = project.json()["id"]
    response = client.post(
        f"/api/v1/projects/{project_id}/literature/source-quality",
        headers=headers,
        json={"title": "A paper without DOI", "authors": ["Researcher"], "year": 2024},
    )
    assert response.status_code == 201, response.text
    assert response.json()["assessment"]["metadata_completeness"] < 1
    history = client.get(f"/api/v1/projects/{project_id}/literature/source-quality", headers=headers)
    assert history.status_code == 200
    assert len(history.json()) == 1
