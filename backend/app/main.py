from datetime import datetime, timezone
import json
from pathlib import Path
from uuid import uuid4
import fitz
from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from app.config import settings
from app.auth import AuthenticationError, create_access_token, decode_access_token, hash_password, verify_password
from app.schemas import ManuscriptSynthesisRequest, PublicationPackageRequest, HealthResponse, ProjectCreate, ProjectResponse, PaperCreate, PaperResponse, AcademicPaperResponse, ResearchNoteCreate, ResearchNoteResponse, EvidenceClaimCreate, EvidenceLinkCreate, PaperAnalysisRequest, AnalysisResult, RegisterRequest, LoginRequest, TokenResponse, UserResponse, ProjectMemberCreate, ProjectMemberResponse, LiteratureReviewRequest, LiteratureReviewResponse, DatasetResponse, DatasetAnalysisRequest, DatasetAnalysisResponse, ManuscriptCreate, ManuscriptUpdate, ManuscriptResponse, ManuscriptExportRequest, ResearchPlanCreate, ResearchPlanResponse, ApprovalRequestCreate, ApprovalDecision, ApprovalResponse, LiteratureSourceQualityRequest, DatasetValidationRequest, DatasetSplitRequest, ExperimentCreate, ExperimentResponse, ExperimentRunResponse
from app.auth_rate_limit import AuthRateLimitExceeded, AuthRateLimitUnavailable, enforce_auth_rate_limit
from app import store
from app.academic_search import ProviderError, search_papers
from app.llm_analysis import analyze_with_llm, ProviderDisabled, ProviderFailure
from app.literature_workflow import run_literature_review
from app.dataset_ingestion import DatasetValidationError, infer_dataset_schema
from app.dataset_analysis import analyze_dataset_file
from app.dataset_quality import inspect_dataset, make_split
from app.experiment_engine import run_experiment
from app.literature_quality import assess_source_metadata
from app.evidence_extraction import extract_evidence_candidates
from app.manuscript_export import export_manuscript
from app.manuscript_synthesis import build_evidence_grounded_sections
from app.publication_package import build_publication_package
from app.workflow_api import router as workflow_router
from app.manuscript_readiness_api import router as manuscript_readiness_router
import hashlib

app = FastAPI(title=settings.app_name, version="0.3.0", description="ResearchOS research workspace API")

app.on_event("startup")(store.init_db)

app.include_router(workflow_router)
app.include_router(manuscript_readiness_router)


@app.middleware("http")
async def authenticate_and_authorize(request: Request, call_next):
    path = request.url.path
    public_paths = {settings.api_prefix + "/auth/register", settings.api_prefix + "/auth/login"}
    if request.method == "OPTIONS" or not path.startswith(settings.api_prefix + "/") or path in public_paths:
        return await call_next(request)

    authorization = request.headers.get("authorization", "")
    if not authorization.lower().startswith("bearer "):
        return JSONResponse(status_code=401, content={"detail": "Bearer access token required"}, headers={"WWW-Authenticate": "Bearer"})
    try:
        user_id = decode_access_token(authorization[7:].strip())
    except AuthenticationError:
        return JSONResponse(status_code=401, content={"detail": "Invalid or expired access token"}, headers={"WWW-Authenticate": "Bearer"})

    request.state.user_id = user_id
    segments = path.split("/")
    if len(segments) > 4 and segments[3] == "projects":
        role = store.get_membership(segments[4], user_id)
        if role is None:
            return JSONResponse(status_code=404, content={"detail": "Project not found"})
        if request.method not in {"GET", "HEAD"} and role not in {"owner", "editor"}:
            return JSONResponse(status_code=403, content={"detail": "Project editor permission required"})
    return await call_next(request)



def _enforce_auth_rate_limit(request: Request, action: str) -> None:
    client_ip = request.client.host if request.client else "unknown"
    try:
        enforce_auth_rate_limit(client_ip, action)
    except AuthRateLimitExceeded as exc:
        raise HTTPException(
            429,
            "Too many authentication attempts; try again later",
            headers={"Retry-After": str(exc.retry_after)},
        ) from exc
    except AuthRateLimitUnavailable as exc:
        raise HTTPException(503, "Authentication service is temporarily unavailable") from exc


@app.post(f"{settings.api_prefix}/auth/register", response_model=UserResponse, status_code=201)
def register(request: Request, data: RegisterRequest):
    _enforce_auth_rate_limit(request, "register")
    if store.get_user_by_email(data.email):
        raise HTTPException(409, "An account with this email already exists")
    try:
        return store.create_user(data.email, hash_password(data.password))
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise HTTPException(409, "An account with this email already exists") from exc
        raise


# Perform the same PBKDF2 work for unknown accounts to reduce email-enumeration timing signals.
_DUMMY_PASSWORD_HASH = hash_password("researchos-dummy-login-verification")


@app.post(f"{settings.api_prefix}/auth/login", response_model=TokenResponse)
def login(request: Request, data: LoginRequest):
    _enforce_auth_rate_limit(request, "login")
    user = store.get_user_by_email(data.email)
    password_hash = user["password_hash"] if user else _DUMMY_PASSWORD_HASH
    password_valid = verify_password(data.password, password_hash)
    if not user or not password_valid:
        raise HTTPException(401, "Invalid email or password", headers={"WWW-Authenticate": "Bearer"})
    return {"access_token": create_access_token(user["id"]), "token_type": "bearer", "expires_in": settings.auth_token_minutes * 60}


@app.get("/health", response_model=HealthResponse)

def health(): return HealthResponse(status="ok", service=settings.app_name, timestamp=datetime.now(timezone.utc))



@app.get("/health/live")
def liveness():
    return {"status": "alive", "service": settings.app_name}


@app.get("/health/ready")
def readiness():
    checks = {"database": "ok", "redis": "ok"}
    try:
        with store.connect() as db:
            db.execute("SELECT 1").fetchone()
    except Exception:
        checks["database"] = "unavailable"
    try:
        import redis
        client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1)
        client.ping()
        client.close()
    except Exception:
        checks["redis"] = "unavailable"
    ready = all(value == "ok" for value in checks.values())
    if not ready:
        raise HTTPException(503, {"status": "not_ready", "checks": checks})
    return {"status": "ready", "checks": checks}

@app.post(f"{settings.api_prefix}/projects", response_model=ProjectResponse, status_code=201)
def create_project(request: Request, data: ProjectCreate): return store.create_project(data.model_dump(), request.state.user_id)

@app.get(f"{settings.api_prefix}/projects", response_model=list[ProjectResponse])
def list_projects(request: Request): return store.list_projects(request.state.user_id)


@app.post(f"{settings.api_prefix}/projects/{{project_id}}/members", response_model=ProjectMemberResponse, status_code=201)
def add_project_member(project_id: str, request: Request, data: ProjectMemberCreate):
    if store.get_membership(project_id, request.state.user_id) != "owner":
        raise HTTPException(403, "Project owner permission required")
    member = store.add_project_member(project_id, data.email, data.role)
    if not member:
        raise HTTPException(404, "User account not found; ask them to register first")
    return member


@app.get(f"{settings.api_prefix}/projects/{{project_id}}", response_model=ProjectResponse)

def get_project(project_id: str):
    project = store.get_project(project_id)
    if not project: raise HTTPException(404, "Project not found")
    return project

@app.post(f"{settings.api_prefix}/projects/{{project_id}}/papers", response_model=PaperResponse, status_code=201)
def add_paper(project_id: str, data: PaperCreate):
    if not store.get_project(project_id): raise HTTPException(404, "Project not found")
    try: return store.create_paper(project_id, data.model_dump())
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc): raise HTTPException(409, "Duplicate DOI in this project") from exc
        raise

@app.get(f"{settings.api_prefix}/projects/{{project_id}}/papers", response_model=list[PaperResponse])
def list_papers(project_id: str):
    if not store.get_project(project_id): raise HTTPException(404, "Project not found")
    return store.list_papers(project_id)

@app.get(f"{settings.api_prefix}/search/papers", response_model=list[AcademicPaperResponse])
def academic_paper_search(q: str = Query(min_length=2, max_length=300), source: str = Query(default="crossref", pattern="^(crossref|openalex|arxiv|europe_pmc)$"), page: int = Query(default=1, ge=1, le=100), per_page: int = Query(default=10, ge=1, le=20)):
    try: return search_papers(source, q.strip(), page, per_page)
    except ProviderError as exc: raise HTTPException(502, str(exc)) from exc

@app.post(f"{settings.api_prefix}/projects/{{project_id}}/datasets/{{dataset_id}}/analysis", response_model=DatasetAnalysisResponse, status_code=201)
def analyze_dataset(project_id: str, dataset_id: str, data: DatasetAnalysisRequest):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    dataset = store.get_dataset(project_id, dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    try:
        result = analyze_dataset_file(dataset["file_path"], dataset["schema"], data.max_rows)
    except FileNotFoundError as exc:
        raise HTTPException(404, "Dataset source file is unavailable") from exc
    saved = store.save_dataset_analysis(project_id, dataset_id, result)
    return saved


@app.get(f"{settings.api_prefix}/projects/{{project_id}}/datasets/{{dataset_id}}/analysis")
def list_dataset_analyses(project_id: str, dataset_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    if not store.get_dataset(project_id, dataset_id):
        raise HTTPException(404, "Dataset not found")
    return store.list_dataset_analyses(project_id, dataset_id)


@app.get(f"{settings.api_prefix}/projects/{{project_id}}/datasets/{{dataset_id}}/data-card")
def get_dataset_data_card(project_id: str, dataset_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    dataset = store.get_dataset(project_id, dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    analyses = store.list_dataset_analyses(project_id, dataset_id)
    latest_integrity = next((item for item in analyses if item["result"].get("report_type") == "dataset_integrity"), None)
    return {
        "dataset_id": dataset["id"], "filename": dataset["filename"], "version": dataset["version"],
        "dataset_group_id": dataset["dataset_group_id"], "parent_dataset_id": dataset["parent_dataset_id"],
        "sha256": dataset["sha256"], "byte_size": dataset["byte_size"],
        "row_count": dataset["row_count"], "column_count": dataset["column_count"],
        "source_url": dataset["source_url"], "license": dataset["license"],
        "provenance": dataset["provenance"], "schema": dataset["schema"],
        "integrity_report": latest_integrity["result"] if latest_integrity else None,
        "warnings": ([] if dataset["license"] else ["Dataset license is not recorded; verify reuse permissions before publication."])
                    + ([] if dataset["source_url"] else ["Dataset source URL is not recorded; provenance is incomplete."]),
        "created_at": dataset["created_at"],
    }


@app.get(f"{settings.api_prefix}/projects/{{project_id}}/datasets/{{dataset_id}}/schema-drift")
def get_dataset_schema_drift(project_id: str, dataset_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    dataset = store.get_dataset(project_id, dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    if not dataset["parent_dataset_id"]:
        return {"dataset_id": dataset_id, "status": "baseline_version", "changes": [], "message": "No earlier version exists for comparison."}
    parent = store.get_dataset(project_id, dataset["parent_dataset_id"])
    if not parent:
        raise HTTPException(409, "Parent dataset version is unavailable")
    previous = {item["name"]: item["inferred_type"] for item in parent["schema"]["columns"]}
    current = {item["name"]: item["inferred_type"] for item in dataset["schema"]["columns"]}
    changes = []
    for name in sorted(current.keys() - previous.keys()):
        changes.append({"column": name, "change": "added", "new_type": current[name]})
    for name in sorted(previous.keys() - current.keys()):
        changes.append({"column": name, "change": "removed", "previous_type": previous[name]})
    for name in sorted(current.keys() & previous.keys()):
        if current[name] != previous[name]:
            changes.append({"column": name, "change": "type_changed", "previous_type": previous[name], "new_type": current[name]})
    return {"dataset_id": dataset_id, "parent_dataset_id": parent["id"], "status": "changes_detected" if changes else "no_schema_drift",
            "changes": changes, "warning": "Schema compatibility requires domain review even when inferred types match."}


@app.post(f"{settings.api_prefix}/projects/{{project_id}}/datasets/{{dataset_id}}/validation", status_code=201)
def validate_dataset(project_id: str, dataset_id: str, data: DatasetValidationRequest):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    dataset = store.get_dataset(project_id, dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    try:
        result = inspect_dataset(dataset["file_path"], dataset["schema"], data.max_rows, data.target_column)
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    result.update({"report_type": "dataset_integrity", "dataset_id": dataset_id, "dataset_sha256": dataset["sha256"]})
    return store.save_dataset_analysis(project_id, dataset_id, result)


@app.post(f"{settings.api_prefix}/projects/{{project_id}}/datasets/{{dataset_id}}/splits", status_code=201)
def create_dataset_split(project_id: str, dataset_id: str, data: DatasetSplitRequest):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    dataset = store.get_dataset(project_id, dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    try:
        result = make_split(
            dataset["file_path"], dataset["schema"], seed=data.seed,
            train_fraction=data.train_fraction, validation_fraction=data.validation_fraction,
            test_fraction=data.test_fraction, strategy=data.strategy, group_column=data.group_column,
            time_column=data.time_column, target_column=data.target_column,
            feature_columns=data.feature_columns or None, max_rows=data.max_rows,
        )
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    result.update({"report_type": "dataset_split", "dataset_id": dataset_id, "dataset_sha256": dataset["sha256"]})
    return store.save_dataset_analysis(project_id, dataset_id, result)


@app.post(f"{settings.api_prefix}/projects/{{project_id}}/experiments", response_model=ExperimentResponse, status_code=201)
def create_experiment(project_id: str, request: Request, data: ExperimentCreate):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    dataset = store.get_dataset(project_id, data.dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    approved_plan = store.get_research_plan(project_id, data.research_plan_id, data.research_plan_version)
    if not approved_plan or approved_plan["status"] != "approved":
        raise HTTPException(409, "Experiment planning requires approval of the exact research protocol version")
    available = {column["name"] for column in dataset["schema"]["columns"]}
    dataset_gate = any(
        item["artifact_type"] == "dataset" and item["artifact_id"] == dataset["id"]
        and item["artifact_version"] == dataset["version"] and item["artifact_sha256"] == dataset["sha256"]
        and item["milestone"] == "dataset_methods" and item["status"] == "approved"
        for item in store.list_approval_requests(project_id)
    )
    if not dataset_gate:
        raise HTTPException(409, "The exact dataset version must be approved at the dataset_methods milestone before experiment planning")
    config = data.model_dump()
    config["dataset_sha256"] = dataset["sha256"]
    for name in ("outcome_column", "group_column", "first_column", "second_column", "target_column"):
        if config.get(name) and config[name] not in available:
            raise HTTPException(422, f"Unknown dataset column: {config[name]}")
    unknown_features = set(config["feature_columns"]) - available
    if unknown_features:
        raise HTTPException(422, f"Unknown feature columns: {', '.join(sorted(unknown_features))}")
    if len(set(config["feature_columns"])) != len(config["feature_columns"]):
        raise HTTPException(422, "Feature columns must be unique")
    numeric_columns = {column["name"] for column in dataset["schema"]["columns"] if column["inferred_type"] in {"integer", "number"}}
    if data.experiment_type in {"independent_t_test", "mann_whitney_u"}:
        if not data.outcome_column or not data.group_column:
            raise HTTPException(422, "These tests require outcome_column and group_column")
        if data.outcome_column not in numeric_columns:
            raise HTTPException(422, "The outcome column must be numeric")
    elif data.experiment_type in {"paired_t_test", "pearson_correlation", "spearman_correlation"}:
        if not data.first_column or not data.second_column:
            raise HTTPException(422, "This test requires first_column and second_column")
        if data.first_column not in numeric_columns or data.second_column not in numeric_columns:
            raise HTTPException(422, "Both selected columns must be numeric")
    elif data.experiment_type == "chi_square":
        if not data.first_column or not data.second_column:
            raise HTTPException(422, "Chi-square requires first_column and second_column")
    if data.experiment_type in {"classification_baseline", "regression_baseline"}:
        if not data.split_sha256 or not data.target_column or not data.feature_columns:
            raise HTTPException(422, "Baseline models require a persisted split manifest, target column, and feature columns")
        if data.target_column in data.feature_columns:
            raise HTTPException(422, "Target leakage: target_column must not appear in feature_columns")
        if data.experiment_type == "regression_baseline" and data.target_column not in numeric_columns:
            raise HTTPException(422, "Regression baseline requires a numeric target column")
        split_record = next((item for item in store.list_dataset_analyses(project_id, data.dataset_id)
                             if item["result"].get("split_sha256") == data.split_sha256
                             and item["result"].get("report_type") == "dataset_split"), None)
        if not split_record:
            raise HTTPException(404, "Matching dataset split manifest not found")
        if split_record["result"].get("dataset_sha256") != dataset["sha256"]:
            raise HTTPException(409, "Split manifest belongs to a different dataset version")
        split_gate = any(
            item["artifact_type"] == "analysis" and item["artifact_id"] == split_record["id"]
            and item["artifact_sha256"] == data.split_sha256 and item["milestone"] == "dataset_methods"
            and item["status"] == "approved"
            for item in store.list_approval_requests(project_id)
        )
        if not split_gate:
            raise HTTPException(409, "The exact dataset split manifest must be approved at the dataset_methods milestone")
    canonical = json.dumps(config, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    experiment = store.create_experiment(project_id, request.state.user_id, dataset, config, digest)
    return {"id": experiment["id"], "project_id": project_id, "dataset_id": experiment["dataset_id"],
            "dataset_sha256": experiment["dataset_sha256"], "config": experiment["config"],
            "config_sha256": experiment["config_sha256"], "status": experiment["status"],
            "created_by": experiment["created_by"], "created_at": experiment["created_at"]}


@app.get(f"{settings.api_prefix}/projects/{{project_id}}/experiments", response_model=list[ExperimentResponse])
def list_experiments(project_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    return [{"id": item["id"], "project_id": project_id, "dataset_id": item["dataset_id"],
             "dataset_sha256": item["dataset_sha256"], "config": item["config"],
             "config_sha256": item["config_sha256"], "status": item["status"],
             "created_by": item["created_by"], "created_at": item["created_at"]}
            for item in store.list_experiments(project_id)]


@app.post(f"{settings.api_prefix}/projects/{{project_id}}/experiments/{{experiment_id}}/run", response_model=ExperimentRunResponse, status_code=201)
def execute_experiment(project_id: str, experiment_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    experiment = store.get_experiment(project_id, experiment_id)
    if not experiment:
        raise HTTPException(404, "Experiment not found")
    if experiment["status"] != "approved":
        raise HTTPException(409, "Experiment must receive owner approval before execution")
    approvals = [item for item in store.list_approval_requests(project_id)
                 if item["artifact_type"] == "experiment" and item["artifact_id"] == experiment_id
                 and item["status"] == "approved" and item["artifact_sha256"] == experiment["config_sha256"]]
    if not approvals:
        raise HTTPException(409, "No approved execution gate exists for this exact experiment configuration")
    dataset = store.get_dataset(project_id, experiment["dataset_id"])
    if not dataset or dataset["sha256"] != experiment["dataset_sha256"]:
        raise HTTPException(409, "The approved dataset version is unavailable or has changed")
    split_manifest = None
    split_hash = experiment["config"].get("split_sha256")
    if split_hash:
        split_record = next((item for item in store.list_dataset_analyses(project_id, dataset["id"])
                             if item["result"].get("split_sha256") == split_hash
                             and item["result"].get("report_type") == "dataset_split"), None)
        if not split_record:
            raise HTTPException(409, "Approved dataset split manifest is no longer available")
        split_manifest = split_record["result"]
    store.set_experiment_status(project_id, experiment_id, "running")
    run_config = {**experiment["config"], "dataset_id": dataset["id"],
                  "dataset_sha256": dataset["sha256"], "config_sha256": experiment["config_sha256"]}
    try:
        result, manifest = run_experiment(run_config, dataset["file_path"], split_manifest)
        saved = store.save_experiment_run(project_id, experiment_id, "completed", result, manifest)
    except Exception as exc:
        error = {"error_type": type(exc).__name__, "message": str(exc),
                 "warning": "Execution failed; inspect the design and data before requesting a revised run."}
        manifest = {"dataset_sha256": dataset["sha256"], "experiment_config_sha256": experiment["config_sha256"]}
        saved = store.save_experiment_run(project_id, experiment_id, "failed", error, manifest)
        raise HTTPException(422, error) from exc
    return saved


@app.get(f"{settings.api_prefix}/projects/{{project_id}}/experiments/{{experiment_id}}/runs", response_model=list[ExperimentRunResponse])
def list_experiment_runs(project_id: str, experiment_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    if not store.get_experiment(project_id, experiment_id):
        raise HTTPException(404, "Experiment not found")
    return store.list_experiment_runs(project_id, experiment_id)


@app.post(f"{settings.api_prefix}/projects/{{project_id}}/research-plans", response_model=ResearchPlanResponse, status_code=201)
def create_research_plan(project_id: str, request: Request, data: ResearchPlanCreate):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    content = data.model_dump()
    canonical = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    plan = store.create_research_plan(project_id, request.state.user_id, content, digest)
    return {
        "id": plan["plan_id"], "project_id": project_id, "version": plan["version"],
        "status": plan["status"], "content": plan["content"],
        "content_sha256": plan["content_sha256"], "created_by": plan["created_by"],
        "created_at": plan["created_at"],
    }


@app.post(f"{settings.api_prefix}/projects/{{project_id}}/research-plans/{{plan_id}}/revisions", response_model=ResearchPlanResponse, status_code=201)
def revise_research_plan(project_id: str, plan_id: str, request: Request, data: ResearchPlanCreate):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    previous = store.get_research_plan(project_id, plan_id)
    if not previous:
        raise HTTPException(404, "Research plan not found")
    if previous["status"] == "awaiting_approval":
        raise HTTPException(409, "Resolve the pending milestone approval before creating a new revision")
    content = data.model_dump()
    canonical = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    plan = store.create_research_plan(project_id, request.state.user_id, content, digest, plan_id=plan_id)
    return {
        "id": plan["plan_id"], "project_id": project_id, "version": plan["version"],
        "status": plan["status"], "content": plan["content"],
        "content_sha256": plan["content_sha256"], "created_by": plan["created_by"],
        "created_at": plan["created_at"],
    }


@app.get(f"{settings.api_prefix}/projects/{{project_id}}/research-plans", response_model=list[ResearchPlanResponse])
def list_research_plans(project_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    return [{
        "id": plan["plan_id"], "project_id": project_id, "version": plan["version"],
        "status": plan["status"], "content": plan["content"],
        "content_sha256": plan["content_sha256"], "created_by": plan["created_by"],
        "created_at": plan["created_at"],
    } for plan in store.list_research_plans(project_id)]


@app.get(f"{settings.api_prefix}/projects/{{project_id}}/research-plans/{{plan_id}}", response_model=ResearchPlanResponse)
def get_research_plan(project_id: str, plan_id: str, version: int | None = Query(default=None, ge=1)):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    plan = store.get_research_plan(project_id, plan_id, version)
    if not plan:
        raise HTTPException(404, "Research plan not found")
    return {
        "id": plan["plan_id"], "project_id": project_id, "version": plan["version"],
        "status": plan["status"], "content": plan["content"],
        "content_sha256": plan["content_sha256"], "created_by": plan["created_by"],
        "created_at": plan["created_at"],
    }


@app.post(f"{settings.api_prefix}/projects/{{project_id}}/approvals", response_model=ApprovalResponse, status_code=201)
def request_milestone_approval(project_id: str, request: Request, data: ApprovalRequestCreate):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    if data.artifact_type == "manuscript":
        artifact = store.get_manuscript(project_id, data.artifact_id)
        if not artifact:
            raise HTTPException(404, "Manuscript not found")
        if data.milestone != "findings":
            raise HTTPException(422, "Manuscript approval requests through this endpoint are for the G5 findings milestone")
        if artifact["version"] != data.artifact_version:
            raise HTTPException(409, "Manuscript version does not match the selected artifact")
        payload = {"title": artifact["title"], "sections": artifact["sections"]}
        actual_hash = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    elif data.artifact_type == "research_plan":
        artifact = store.get_research_plan(project_id, data.artifact_id, data.artifact_version)
        actual_hash = artifact["content_sha256"] if artifact else None
        if not artifact:
            raise HTTPException(404, "Research plan version not found")
        if artifact["status"] == "approved":
            raise HTTPException(409, "This research plan version is already approved")
    elif data.artifact_type == "dataset":
        artifact = store.get_dataset(project_id, data.artifact_id)
        actual_hash = artifact["sha256"] if artifact else None
        if not artifact:
            raise HTTPException(404, "Dataset not found")
        if artifact["version"] != data.artifact_version:
            raise HTTPException(409, "Dataset version does not match the selected artifact")
    elif data.artifact_type == "analysis":
        artifact = store.get_dataset_analysis(project_id, data.artifact_id)
        actual_hash = (artifact.get("result") or {}).get("split_sha256") if artifact else None
        if not artifact or not actual_hash:
            raise HTTPException(404, "Dataset split analysis not found")
        if data.artifact_version != 1:
            raise HTTPException(422, "Dataset split reports currently use artifact version 1")
    elif data.artifact_type == "experiment":
        artifact = store.get_experiment(project_id, data.artifact_id)
        actual_hash = artifact["config_sha256"] if artifact else None
        if not artifact:
            raise HTTPException(404, "Experiment not found")
        if data.artifact_version != 1:
            raise HTTPException(422, "Experiment configurations currently use artifact version 1")
    else:
        raise HTTPException(422, "Approval is not yet supported for this artifact type")
    if actual_hash != data.artifact_sha256:
        raise HTTPException(409, "Artifact hash does not match the selected immutable version")
    existing_pending = [
        item for item in store.list_approval_requests(project_id)
        if item["status"] == "pending"
        and item["artifact_type"] == data.artifact_type
        and item["artifact_id"] == data.artifact_id
        and item["artifact_version"] == data.artifact_version
    ]
    if existing_pending:
        raise HTTPException(409, "A pending approval already exists for this exact research plan version")
    saved = store.create_approval_request(project_id, request.state.user_id, data.model_dump())
    if data.artifact_type == "research_plan":
        store.set_research_plan_status(project_id, data.artifact_id, data.artifact_version, "awaiting_approval")
    return saved


@app.get(f"{settings.api_prefix}/projects/{{project_id}}/approvals", response_model=list[ApprovalResponse])
def list_milestone_approvals(project_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    return store.list_approval_requests(project_id)


@app.post(f"{settings.api_prefix}/projects/{{project_id}}/approvals/{{approval_id}}/decision", response_model=ApprovalResponse)
def decide_milestone_approval(project_id: str, approval_id: str, request: Request, data: ApprovalDecision):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    if store.get_membership(project_id, request.state.user_id) != "owner":
        raise HTTPException(403, "Only the project owner can approve research milestones")
    try:
        result = store.decide_approval_request(project_id, approval_id, request.state.user_id, data.decision, data.rationale)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    if not result:
        raise HTTPException(404, "Approval request not found")
    return result


@app.post(f"{settings.api_prefix}/projects/{{project_id}}/manuscripts/synthesize", status_code=201)
def synthesize_manuscript(project_id: str, request: Request, data: ManuscriptSynthesisRequest):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    plan = store.get_research_plan(project_id, data.research_plan_id, data.research_plan_version)
    if not plan or plan["status"] != "approved":
        raise HTTPException(409, "Manuscript synthesis requires the exact approved research protocol version")
    papers = store.list_papers(project_id)
    experiments = store.list_experiments(project_id)
    selected_ids = set(data.experiment_ids)
    if selected_ids - {item["id"] for item in experiments}:
        raise HTTPException(404, "One or more experiment IDs do not belong to this project")
    if not selected_ids:
        selected_ids = {item["id"] for item in experiments if item["status"] == "completed"}
    completed = [item for item in experiments if item["id"] in selected_ids and item["status"] == "completed"]
    if selected_ids and len(completed) != len(selected_ids):
        raise HTTPException(409, "Only completed experiment runs can be included in synthesis")
    sections = build_evidence_grounded_sections(plan, papers, completed, store, project_id)
    candidate_title = str(plan["content"].get("title") or "").strip()
    if candidate_title.lower().endswith(" protocol"):
        candidate_title = candidate_title[:-9].strip()
    if candidate_title.casefold() in {"", "research", "study", "project"}:
        candidate_title = plan["content"].get("research_question", "Research study").strip().rstrip("?")[:180]
    manuscript = store.create_manuscript(project_id, data.title or candidate_title, sections)
    payload = {"title": manuscript["title"], "sections": manuscript["sections"]}
    artifact_hash = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    approval = store.create_approval_request(project_id, request.state.user_id, {
        "milestone": "findings", "artifact_type": "manuscript", "artifact_id": manuscript["id"],
        "artifact_version": manuscript["version"], "artifact_sha256": artifact_hash,
        "summary": "Review the evidence-grounded synthesis, experiment outputs, limitations and provenance before manuscript drafting proceeds.",
    })
    return {"manuscript": manuscript, "findings_approval": approval,
            "provenance": {"research_plan_id": plan["plan_id"], "research_plan_version": plan["version"],
                           "paper_ids": [paper["id"] for paper in papers],
                           "experiment_ids": [item["id"] for item in completed]},
            "warnings": ["Candidate synthesis only; not a publication-ready manuscript.",
                         "Paper metadata and abstracts are not verified passage-level evidence.",
                         "Researcher review is required for interpretation, contradictions and claim support."]}

@app.post(f"{settings.api_prefix}/projects/{{project_id}}/manuscripts", response_model=ManuscriptResponse, status_code=201)
def create_manuscript(project_id: str, data: ManuscriptCreate):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    sections = [section.model_dump() for section in data.sections]
    return store.create_manuscript(project_id, data.title, sections)


@app.get(f"{settings.api_prefix}/projects/{{project_id}}/manuscripts", response_model=list[ManuscriptResponse])
def list_manuscripts(project_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    return store.list_manuscripts(project_id)


@app.get(f"{settings.api_prefix}/projects/{{project_id}}/manuscripts/{{manuscript_id}}", response_model=ManuscriptResponse)
def get_manuscript(project_id: str, manuscript_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    manuscript = store.get_manuscript(project_id, manuscript_id)
    if not manuscript:
        raise HTTPException(404, "Manuscript not found")
    return manuscript


@app.put(f"{settings.api_prefix}/projects/{{project_id}}/manuscripts/{{manuscript_id}}", response_model=ManuscriptResponse)
def update_manuscript(project_id: str, manuscript_id: str, data: ManuscriptUpdate):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    sections = [section.model_dump() for section in data.sections]
    try:
        manuscript = store.update_manuscript(project_id, manuscript_id, data.title, sections, data.expected_version)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    if not manuscript:
        raise HTTPException(404, "Manuscript not found")
    return manuscript


@app.get(f"{settings.api_prefix}/projects/{{project_id}}/manuscripts/{{manuscript_id}}/integrity")
def validate_manuscript_integrity(project_id: str, manuscript_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    manuscript = store.get_manuscript(project_id, manuscript_id)
    if not manuscript:
        raise HTTPException(404, "Manuscript not found")
    papers = store.list_papers(project_id)
    known_ids = {paper["id"] for paper in papers}
    cited_ids = {
        citation
        for section in manuscript["sections"]
        for citation in section.get("citations", [])
    }
    unknown_ids = sorted(cited_ids - known_ids)
    uncited_sections = [
        section["heading"]
        for section in manuscript["sections"]
        if section.get("body", "").strip() and not section.get("citations")
    ]
    claim_reviews = []
    for claim in store.list_evidence_claims(project_id):
        summary = store.claim_evidence_summary(project_id, claim["id"])
        links = store.list_claim_evidence(project_id, claim["id"])
        claim_reviews.append({
            "claim_id": claim["id"], "claim_text": claim["claim_text"],
            "status": summary.get("assessment_status", summary.get("status", "unassessed")), "evidence_count": summary.get("evidence_count", 0),
            "supporting_count": summary.get("supporting_count", 0),
            "contradicting_count": summary.get("contradicting_count", 0),
            "source_passages": [{"chunk_id": link["chunk_id"], "filename": link["filename"], "page_number": link["page_number"], "passage_text": link.get("content", ""), "relation": link["relation"], "assessment": link["assessment"]} for link in links],
        })
    unsupported_claims = [item["claim_id"] for item in claim_reviews if item["evidence_count"] == 0]
    contradictory_claims = [item["claim_id"] for item in claim_reviews if item["contradicting_count"] > 0]
    return {
        "manuscript_id": manuscript_id,
        "version": manuscript["version"],
        "valid": not unknown_ids,
        "unknown_citation_ids": unknown_ids,
        "uncited_content_sections": uncited_sections,
        "claim_evidence_review": claim_reviews,
        "unsupported_claim_ids": unsupported_claims,
        "contradictory_claim_ids": contradictory_claims,
        "warnings": [
            "Citation existence checks do not verify that a source supports the associated text.",
            "Uncited sections are flagged for researcher review; they are not automatically considered incorrect.",
        ],
    }


@app.post(f"{settings.api_prefix}/projects/{{project_id}}/manuscripts/{{manuscript_id}}/findings-approval", response_model=ApprovalResponse, status_code=201)
def request_manuscript_findings_approval(project_id: str, manuscript_id: str, request: Request):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    manuscript = store.get_manuscript(project_id, manuscript_id)
    if not manuscript:
        raise HTTPException(404, "Manuscript not found")
    payload = {"title": manuscript["title"], "sections": manuscript["sections"]}
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    exact = [item for item in store.list_approval_requests(project_id)
             if item["milestone"] == "findings" and item["artifact_type"] == "manuscript"
             and item["artifact_id"] == manuscript_id and item["artifact_version"] == manuscript["version"]
             and item["artifact_sha256"] == digest]
    if any(item["status"] == "approved" for item in exact):
        raise HTTPException(409, "This exact manuscript version already has G5 findings approval")
    if any(item["status"] == "pending" for item in exact):
        raise HTTPException(409, "A G5 approval request already exists for this exact manuscript version")
    return store.create_approval_request(project_id, request.state.user_id, {
        "milestone": "findings", "artifact_type": "manuscript", "artifact_id": manuscript_id,
        "artifact_version": manuscript["version"], "artifact_sha256": digest,
        "summary": "Review the complete manuscript, evidence traceability, methods, recorded results, interpretation, limitations and declarations for this exact revision.",
    })


@app.post(f"{settings.api_prefix}/projects/{{project_id}}/manuscripts/{{manuscript_id}}/export")
def export_manuscript_file(project_id: str, manuscript_id: str, data: ManuscriptExportRequest):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    manuscript = store.get_manuscript(project_id, manuscript_id)
    if not manuscript:
        raise HTTPException(404, "Manuscript not found")
    if manuscript["version"] != data.expected_version:
        raise HTTPException(409, "Manuscript version changed; fetch the latest revision before exporting")
    papers = store.list_papers(project_id)
    known_ids = {paper["id"] for paper in papers}
    cited_ids = {
        citation
        for section in manuscript["sections"]
        for citation in section.get("citations", [])
    }
    unknown_ids = sorted(cited_ids - known_ids)
    if unknown_ids:
        raise HTTPException(422, {"detail": "Manuscript contains unknown project paper IDs", "unknown_citation_ids": unknown_ids})
    export_dir = Path(settings.storage_dir) / project_id / "exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    export_id = str(uuid4())
    path = export_dir / f"{export_id}.{data.format}"
    export_manuscript(manuscript, papers, data.format, str(path), data.template_id)
    media_types = {
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "latex": "application/x-tex",
        "pdf": "application/pdf",
    }
    return FileResponse(path, media_type=media_types[data.format], filename=f"researchos-manuscript-v{manuscript['version']}.{data.format}")


@app.post(f"{settings.api_prefix}/projects/{{project_id}}/manuscripts/{{manuscript_id}}/publication-package")
def create_publication_package(project_id: str, manuscript_id: str, request: Request, data: PublicationPackageRequest):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    manuscript = store.get_manuscript(project_id, manuscript_id)
    if not manuscript:
        raise HTTPException(404, "Manuscript not found")
    if manuscript["version"] != data.expected_version:
        raise HTTPException(409, "Manuscript version changed; fetch the latest revision before packaging")
    papers = store.list_papers(project_id)
    known_ids = {paper["id"] for paper in papers}
    cited_ids = {citation for section in manuscript["sections"] for citation in section.get("citations", [])}
    unknown_ids = sorted(cited_ids - known_ids)
    if unknown_ids:
        raise HTTPException(422, {"detail": "Manuscript contains unknown project paper IDs", "unknown_citation_ids": unknown_ids})
    payload = {"title": manuscript["title"], "sections": manuscript["sections"]}
    manuscript_hash = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    findings = [item for item in store.list_approval_requests(project_id)
                if item["milestone"] == "findings" and item["artifact_type"] == "manuscript"
                and item["artifact_id"] == manuscript_id and item["artifact_version"] == manuscript["version"]
                and item["artifact_sha256"] == manuscript_hash and item["status"] == "approved"]
    if not findings:
        raise HTTPException(409, "G5 findings approval for this exact manuscript version and content hash is required")
    export_dir = Path(settings.storage_dir) / project_id / "publication-packages"
    export_dir.mkdir(parents=True, exist_ok=True)
    package_path, package_manifest = build_publication_package(
        manuscript, papers, data.include_formats, data.target_name, str(export_dir),
        store.list_evidence_claims(project_id), store,
    )
    approval = store.create_approval_request(project_id, request.state.user_id, {
        "milestone": "publication", "artifact_type": "manuscript", "artifact_id": manuscript_id,
        "artifact_version": manuscript["version"], "artifact_sha256": manuscript_hash,
        "summary": "Review the generated submission package, reporting checklist, source register, ethics/data/code declarations and checksums. External submission remains researcher-controlled.",
    })
    return FileResponse(package_path, media_type="application/zip",
        filename=f"researchos-submission-{manuscript_id}-v{manuscript['version']}.zip",
        headers={"X-ResearchOS-Publication-Approval": approval["id"],
                 "X-ResearchOS-Package-Status": "awaiting_researcher_publication_approval"})


@app.post(f"{settings.api_prefix}/projects/{{project_id}}/datasets/upload", response_model=DatasetResponse, status_code=201)
async def upload_dataset(project_id: str, request: Request, file: UploadFile = File(...), source_url: str | None = Form(default=None, max_length=2000), license_name: str | None = Form(default=None, max_length=300, alias="license")):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    if not file.filename:
        raise HTTPException(415, "A supported tabular dataset filename is required")
    extension = Path(file.filename).suffix.lower()
    if extension not in {".csv", ".parquet", ".json", ".jsonl", ".xlsx"}:
        raise HTTPException(415, "Supported dataset formats are CSV, Parquet, JSON, JSONL, and XLSX")
    allowed_types = {
        ".csv": {"text/csv", "application/csv", "application/vnd.ms-excel", "application/octet-stream"},
        ".parquet": {"application/vnd.apache.parquet", "application/octet-stream", "binary/octet-stream"},
        ".json": {"application/json", "application/octet-stream"},
        ".jsonl": {"application/x-ndjson", "application/jsonl", "application/json", "application/octet-stream"},
        ".xlsx": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "application/octet-stream"},
    }
    if file.content_type not in allowed_types[extension]:
        raise HTTPException(415, "Unsupported dataset content type")
    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(413, "Dataset exceeds configured upload limit")
    try:
        column_schema = infer_dataset_schema(content, extension)
    except DatasetValidationError as exc:
        raise HTTPException(422, str(exc)) from exc

    dataset_id = str(uuid4())
    filename = Path(file.filename).name
    digest = hashlib.sha256(content).hexdigest()
    storage = Path(settings.storage_dir) / project_id / "datasets"
    storage.mkdir(parents=True, exist_ok=True)
    file_path = storage / f"{dataset_id}{extension}"
    file_path.write_bytes(content)
    try:
        dataset = store.create_dataset(project_id, {
            "id": dataset_id,
            "filename": filename,
            "file_path": str(file_path),
            "sha256": digest,
            "byte_size": len(content),
            "row_count": column_schema["row_count"],
            "column_count": column_schema["column_count"],
            "schema": column_schema,
            "source_url": source_url,
            "license": license_name,
            "provenance": {"uploaded_by": request.state.user_id, "source_url": source_url, "license": license_name, "sha256": digest},
        })
    except Exception as exc:
        file_path.unlink(missing_ok=True)
        if "unique" in str(exc).lower():
            raise HTTPException(409, "Dataset already exists or its version changed concurrently; refresh the project and retry") from exc
        raise
    return {
        **{key: dataset[key] for key in ("id", "project_id", "dataset_group_id", "version", "parent_dataset_id", "source_url", "license", "provenance", "filename", "sha256", "byte_size", "row_count", "column_count", "created_at")},
        "column_schema": dataset["schema"],
    }


@app.get(f"{settings.api_prefix}/projects/{{project_id}}/datasets", response_model=list[DatasetResponse])
def list_datasets(project_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    return [
        {
            **{key: item[key] for key in ("id", "project_id", "dataset_group_id", "version", "parent_dataset_id", "source_url", "license", "provenance", "filename", "sha256", "byte_size", "row_count", "column_count", "created_at")},
            "column_schema": item["schema"],
        }
        for item in store.list_datasets(project_id)
    ]


@app.get(f"{settings.api_prefix}/projects/{{project_id}}/datasets/{{dataset_id}}", response_model=DatasetResponse)
def get_dataset(project_id: str, dataset_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    dataset = store.get_dataset(project_id, dataset_id)
    if not dataset:
        raise HTTPException(404, "Dataset not found")
    return {
        **{key: dataset[key] for key in ("id", "project_id", "dataset_group_id", "version", "parent_dataset_id", "source_url", "license", "provenance", "filename", "sha256", "byte_size", "row_count", "column_count", "created_at")},
        "column_schema": dataset["schema"],
    }


@app.post(f"{settings.api_prefix}/projects/{{project_id}}/literature/reviews", response_model=LiteratureReviewResponse, status_code=201)
def create_literature_review(project_id: str, data: LiteratureReviewRequest):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    try:
        result = run_literature_review(data.query.strip(), data.provider, data.page, data.per_page)
    except ProviderError as exc:
        raise HTTPException(502, str(exc)) from exc
    saved = store.save_workflow_run(
        project_id,
        "literature_discovery",
        data.query.strip(),
        data.provider,
        result["status"],
        result,
    )
    return {
        "id": saved["id"],
        "project_id": project_id,
        "query": result["query"],
        "provider": result["provider"],
        "status": result["status"],
        "summary": result["summary"],
        "candidates": result["candidates"],
        "warnings": result["warnings"],
        "created_at": saved["created_at"],
    }


@app.get(f"{settings.api_prefix}/projects/{{project_id}}/literature/reviews")
def list_literature_reviews(project_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    return store.list_workflow_runs(project_id, "literature_discovery")


@app.get(f"{settings.api_prefix}/projects/{{project_id}}/literature/reviews/{{workflow_id}}")
def get_literature_review(project_id: str, workflow_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    review = store.get_workflow_run(project_id, workflow_id)
    if not review or review["workflow_type"] != "literature_discovery":
        raise HTTPException(404, "Literature review workflow not found")
    return review


@app.post(f"{settings.api_prefix}/projects/{{project_id}}/papers/import", response_model=PaperResponse, status_code=201)
def import_academic_paper(project_id: str, data: AcademicPaperResponse):
    if not store.get_project(project_id): raise HTTPException(404, "Project not found")
    paper = PaperCreate(title=data.title, authors=data.authors, year=data.year, doi=data.doi, abstract=data.abstract, source_url=data.source_url)
    try: return store.create_paper(project_id, paper.model_dump())
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc): raise HTTPException(409, "Paper with this DOI is already saved in this project") from exc
        raise

@app.post(f"{settings.api_prefix}/projects/{{project_id}}/notes", response_model=ResearchNoteResponse, status_code=201)
def add_note(project_id: str, data: ResearchNoteCreate):
    if not store.get_project(project_id): raise HTTPException(404, "Project not found")
    return store.create_note(project_id, data.model_dump())

@app.get(f"{settings.api_prefix}/projects/{{project_id}}/notes", response_model=list[ResearchNoteResponse])
def list_notes(project_id: str):
    if not store.get_project(project_id): raise HTTPException(404, "Project not found")
    return store.list_notes(project_id)

@app.post(f"{settings.api_prefix}/projects/{{project_id}}/papers/upload", status_code=201)
async def upload_pdf(project_id: str, file: UploadFile = File(...)):
    if not store.get_project(project_id): raise HTTPException(404, "Project not found")
    if file.content_type != "application/pdf" or not file.filename or not file.filename.lower().endswith(".pdf"): raise HTTPException(415, "Only PDF uploads are accepted")
    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes: raise HTTPException(413, "PDF exceeds configured upload limit")
    try:
        doc = fitz.open(stream=content, filetype="pdf")
        if doc.is_encrypted: raise HTTPException(422, "Encrypted PDFs are not supported")
        page_texts = [page.get_text("text") for page in doc]
        page_count = len(doc)
        doc.close()
    except HTTPException: raise
    except Exception as exc: raise HTTPException(422, "PDF could not be parsed") from exc
    from app.pdf_ingestion import chunk_page_text, sha256_bytes
    chunks = []
    for page_index, page_text in enumerate(page_texts, start=1):
        for chunk in chunk_page_text(page_index, page_text): chunks.append({"page_number": chunk.page_number, "chunk_index": chunk.chunk_index, "text": chunk.text, "char_start": chunk.char_start, "char_end": chunk.char_end})
    digest = sha256_bytes(content)
    storage = Path(settings.storage_dir) / project_id
    storage.mkdir(parents=True, exist_ok=True)
    file_id = str(uuid4()); file_path = storage / (file_id + ".pdf"); file_path.write_bytes(content)
    try:
        record = store.create_document(project_id, {"id": file_id, "filename": Path(file.filename).name, "file_path": str(file_path), "sha256": digest, "page_count": page_count, "byte_size": len(content), "status": "indexed" if chunks else "no_text"}, chunks)
    except Exception as exc:
        file_path.unlink(missing_ok=True)
        if "UNIQUE constraint failed" in str(exc): raise HTTPException(409, "This PDF is already uploaded to this project") from exc
        raise
    return {"id": record["id"], "filename": record["filename"], "pages": record["page_count"], "text_chunks": len(chunks), "status": record["status"], "sha256": digest, "message": "PDF stored and page-provenance chunks indexed."}

@app.get(f"{settings.api_prefix}/projects/{{project_id}}/documents")
def list_documents(project_id: str):
    if not store.get_project(project_id): raise HTTPException(404, "Project not found")
    return store.list_documents(project_id)

@app.get(f"{settings.api_prefix}/projects/{{project_id}}/documents/{{document_id}}/chunks")
def get_document_chunks(project_id: str, document_id: str):
    if not store.get_project(project_id): raise HTTPException(404, "Project not found")
    if not store.get_document(project_id, document_id): raise HTTPException(404, "Document not found")
    return store.list_document_chunks(project_id, document_id)

@app.get(f"{settings.api_prefix}/projects/{{project_id}}/evidence/search")
def search_project_evidence(project_id: str, q: str = Query(min_length=2, max_length=300), limit: int = Query(default=8, ge=1, le=20)):
    if not store.get_project(project_id): raise HTTPException(404, "Project not found")
    return store.search_chunks(project_id, q.strip(), limit)

@app.post(f"{settings.api_prefix}/projects/{{project_id}}/literature/source-quality", status_code=201)
def assess_literature_source(project_id: str, request: Request, data: LiteratureSourceQualityRequest):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    source = data.model_dump()
    assessment = assess_source_metadata(source)
    return store.save_source_quality_assessment(project_id, request.state.user_id, source, assessment)


@app.get(f"{settings.api_prefix}/projects/{{project_id}}/literature/source-quality")
def list_literature_source_assessments(project_id: str):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    return store.list_source_quality_assessments(project_id)


@app.get(f"{settings.api_prefix}/projects/{{project_id}}/documents/{{document_id}}/evidence-candidates")
def get_document_evidence_candidates(project_id: str, document_id: str, limit: int = Query(default=100, ge=1, le=200)):
    if not store.get_project(project_id):
        raise HTTPException(404, "Project not found")
    document = store.get_document(project_id, document_id)
    if not document:
        raise HTTPException(404, "Document not found")
    chunks = store.list_document_chunks(project_id, document_id)
    for chunk in chunks:
        chunk["filename"] = document["filename"]
    candidates = extract_evidence_candidates(chunks, limit)
    return {
        "document_id": document_id,
        "candidate_count": len(candidates),
        "status": "candidate_unreviewed",
        "candidates": candidates,
        "warning": "Candidates preserve source passages but are not verified claims or evidence assessments.",
    }


@app.post(f"{settings.api_prefix}/projects/{{project_id}}/claims", status_code=201)
def create_claim(project_id: str, data: EvidenceClaimCreate):
    if not store.get_project(project_id): raise HTTPException(404, "Project not found")
    return store.create_evidence_claim(project_id, data.model_dump())

@app.get(f"{settings.api_prefix}/projects/{{project_id}}/claims")
def list_claims(project_id: str):
    if not store.get_project(project_id): raise HTTPException(404, "Project not found")
    return store.list_evidence_claims(project_id)

@app.post(f"{settings.api_prefix}/projects/{{project_id}}/claims/{{claim_id}}/evidence", status_code=201)
def link_claim_to_evidence(project_id: str, claim_id: str, data: EvidenceLinkCreate):
    if not store.get_project(project_id): raise HTTPException(404, "Project not found")
    if not store.get_evidence_claim(project_id, claim_id): raise HTTPException(404, "Claim not found")
    try: return store.link_claim_evidence(project_id, claim_id, data.chunk_id, data.relation, data.assessment, data.rationale)
    except ValueError as exc: raise HTTPException(404, str(exc)) from exc
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc): raise HTTPException(409, "This claim already has this evidence link") from exc
        raise


@app.get(f"{settings.api_prefix}/projects/{{project_id}}/claims/{{claim_id}}/evidence")
def get_claim_evidence(project_id: str, claim_id: str):
    if not store.get_project(project_id): raise HTTPException(404, "Project not found")
    summary = store.claim_evidence_summary(project_id, claim_id)
    if not summary: raise HTTPException(404, "Claim not found")
    return summary

@app.post(f"{settings.api_prefix}/projects/{{project_id}}/documents/{{document_id}}/analysis", response_model=AnalysisResult, status_code=201)
def analyze_document(project_id: str, document_id: str, request: PaperAnalysisRequest):
    if not store.get_project(project_id): raise HTTPException(404, "Project not found")
    document = store.get_document(project_id, document_id)
    if not document: raise HTTPException(404, "Document not found")
    chunks = store.list_document_chunks(project_id, document_id)[:request.max_chunks]
    if not chunks: raise HTTPException(422, "Document has no extracted text chunks to analyze")
    try: analysis, model, provider = analyze_with_llm(chunks)
    except ProviderDisabled as exc: raise HTTPException(503, str(exc)) from exc
    except ProviderFailure as exc: raise HTTPException(502, str(exc)) from exc
    warnings = ["AI extraction is unreviewed; researcher verification is required.", "This analysis covers only the selected stored text chunks; omitted sections may contain relevant context.", "Evidence quotes and chunk IDs were checked against this document, but the interpretation may still be wrong."]
    result = {"document_id": document_id, "filename": document["filename"], "status": "candidate_unreviewed", "provider": provider, "model": model, "analysis": analysis.model_dump(), "validated_chunk_ids": [c["id"] for c in chunks], "warnings": warnings}
    store.save_analysis_run(project_id, document_id, provider, model, result, [c["id"] for c in chunks], warnings)
    return result

@app.get(f"{settings.api_prefix}/projects/{{project_id}}/documents/{{document_id}}/analysis")
def list_document_analysis(project_id: str, document_id: str):
    if not store.get_project(project_id): raise HTTPException(404, "Project not found")
    if not store.get_document(project_id, document_id): raise HTTPException(404, "Document not found")
    return store.list_analysis_runs(project_id, document_id)


app = CORSMiddleware(
    app=app,
    allow_origins=settings.cors_origins,
    allow_origin_regex=(
        r"^https?://(?:localhost|127\.0\.0\.1)(?::\d+)?$"
        if settings.environment.strip().lower() in {"development", "test"}
        else None
    ),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-ResearchOS-Publication-Approval", "X-ResearchOS-Package-Status"],
)
