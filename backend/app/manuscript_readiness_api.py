"""Project-scoped manuscript readiness endpoint."""
from fastapi import APIRouter, HTTPException

from app import store
from app.manuscript_readiness import assess_manuscript_readiness

router = APIRouter()


@router.get(
    "/api/v1/projects/{project_id}/manuscripts/{manuscript_id}/readiness",
)
def manuscript_readiness(project_id: str, manuscript_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    manuscript = store.get_manuscript(project_id, manuscript_id)
    if not manuscript:
        raise HTTPException(404, "Manuscript not found")

    papers = store.list_papers(project_id)
    evidence_links = []
    for claim in store.list_evidence_claims(project_id):
        for link in store.list_claim_evidence(project_id, claim["id"]):
            evidence_links.append({
                "claim_id": claim["id"],
                "source_id": link.get("chunk_id"),
                "relation": link.get("relation"),
                "assessment": link.get("assessment"),
            })

    experiments = store.list_experiments(project_id)
    runs = []
    for experiment in experiments:
        runs.extend(store.list_experiment_runs(project_id, experiment["id"]))

    datasets = store.list_datasets(project_id)
    used_dataset_hashes = {
        run.get("manifest", {}).get("dataset_sha256")
        for run in runs
        if run.get("manifest", {}).get("dataset_sha256")
    }
    selected_dataset = next(
        (item for item in datasets if item.get("sha256") in used_dataset_hashes),
        None,
    )
    dataset_manifest = None
    if selected_dataset:
        dataset_manifest = {
            "sha256": selected_dataset.get("sha256"),
            "source": selected_dataset.get("source_url") or selected_dataset.get("provenance", {}).get("source"),
            "license": selected_dataset.get("license"),
        }

    readiness = assess_manuscript_readiness(
        {
            "title": manuscript["title"],
            "sections": manuscript["sections"],
        },
        references=papers,
        evidence_links=evidence_links,
        dataset_manifest=dataset_manifest,
        experiment_runs=runs,
        # Ethics declarations are not yet persisted as a first-class,
        # reviewed artifact. Fail closed instead of inferring exemption.
        ethics={},
    )
    return {
        "manuscript_id": manuscript_id,
        "manuscript_version": manuscript["version"],
        **readiness,
    }
