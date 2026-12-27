"""Project-scoped API for durable research workflow runs."""
from fastapi import APIRouter, HTTPException, Request

from app import store
from app.schemas import ResearchWorkflowCreate, ResearchWorkflowDecision, LiteratureScreeningDecision
from app.workflow_store import (
    cancel_run, decide_run, get_run, list_checkpoints, list_events, list_runs,
    retry_run, create_run, list_literature_candidates, decide_literature_candidate,
)

router = APIRouter()


def _project_or_404(project_id: str) -> None:
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")


@router.post("/api/v1/projects/{project_id}/research-workflows", status_code=201)
def start_research_workflow(project_id: str, request: Request, data: ResearchWorkflowCreate):
    _project_or_404(project_id)
    plan = store.get_research_plan(project_id, data.plan_id, data.plan_version)
    if not plan:
        raise HTTPException(404, "Research plan version not found")
    if plan["status"] != "approved":
        raise HTTPException(409, "The exact research protocol version must be approved before starting an autonomous workflow")
    query = data.query.strip() or plan["content"]["research_question"].strip()
    if len(query) < 3:
        raise HTTPException(422, "A research question is required")
    return create_run(project_id, request.state.user_id, data.plan_id, data.plan_version, query, data.provider)


@router.get("/api/v1/projects/{project_id}/research-workflows")
def get_research_workflows(project_id: str):
    _project_or_404(project_id)
    return list_runs(project_id)


@router.get("/api/v1/projects/{project_id}/research-workflows/{workflow_id}")
def get_research_workflow(project_id: str, workflow_id: str):
    _project_or_404(project_id)
    run = get_run(project_id, workflow_id)
    if not run:
        raise HTTPException(404, "Research workflow not found")
    return run


@router.get("/api/v1/projects/{project_id}/research-workflows/{workflow_id}/events")
def get_research_workflow_events(project_id: str, workflow_id: str):
    _project_or_404(project_id)
    if not get_run(project_id, workflow_id):
        raise HTTPException(404, "Research workflow not found")
    return list_events(workflow_id)


@router.get("/api/v1/projects/{project_id}/research-workflows/{workflow_id}/checkpoints")
def get_research_workflow_checkpoints(project_id: str, workflow_id: str):
    _project_or_404(project_id)
    if not get_run(project_id, workflow_id):
        raise HTTPException(404, "Research workflow not found")
    return list_checkpoints(workflow_id)


@router.get("/api/v1/projects/{project_id}/research-workflows/{workflow_id}/candidates")
def get_literature_candidates(project_id: str, workflow_id: str):
    _project_or_404(project_id)
    if not get_run(project_id, workflow_id):
        raise HTTPException(404, "Research workflow not found")
    return list_literature_candidates(project_id, workflow_id)


@router.post("/api/v1/projects/{project_id}/research-workflows/{workflow_id}/candidates/{candidate_id}/decision")
def screen_literature_candidate(project_id: str, workflow_id: str, candidate_id: str,
                                request: Request, data: LiteratureScreeningDecision):
    _project_or_404(project_id)
    try:
        result = decide_literature_candidate(
            project_id, workflow_id, candidate_id, request.state.user_id,
            data.decision, data.rationale,
        )
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    if not result:
        raise HTTPException(404, "Literature candidate not found")
    return result


@router.post("/api/v1/projects/{project_id}/research-workflows/{workflow_id}/decision")
def decide_research_workflow(project_id: str, workflow_id: str, request: Request, data: ResearchWorkflowDecision):
    _project_or_404(project_id)
    if store.get_membership(project_id, request.state.user_id) != "owner":
        raise HTTPException(403, "Only the project owner can approve research workflow milestones")
    try:
        result = decide_run(project_id, workflow_id, request.state.user_id, data.decision, data.rationale)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    if not result:
        raise HTTPException(404, "Research workflow not found")
    return result


@router.post("/api/v1/projects/{project_id}/research-workflows/{workflow_id}/cancel")
def cancel_research_workflow(project_id: str, workflow_id: str):
    _project_or_404(project_id)
    try:
        result = cancel_run(project_id, workflow_id)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    if not result:
        raise HTTPException(404, "Research workflow not found")
    return result


@router.post("/api/v1/projects/{project_id}/research-workflows/{workflow_id}/retry")
def retry_research_workflow(project_id: str, workflow_id: str):
    _project_or_404(project_id)
    try:
        result = retry_run(project_id, workflow_id)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    if not result:
        raise HTTPException(404, "Research workflow not found")
    return result
