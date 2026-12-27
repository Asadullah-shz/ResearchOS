from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    service: str
    timestamp: datetime


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=4000)
    research_question: str = Field(default="", max_length=4000)


class ProjectResponse(ProjectCreate):
    id: str
    created_at: datetime
    updated_at: datetime


class PaperCreate(BaseModel):
    title: str = Field(min_length=1, max_length=1000)
    authors: list[str] = Field(default_factory=list)
    year: int | None = Field(default=None, ge=1400, le=2200)
    doi: str | None = Field(default=None, max_length=255)
    abstract: str = Field(default="", max_length=30000)
    source_url: str | None = Field(default=None, max_length=2000)


class PaperResponse(PaperCreate):
    id: str
    project_id: str
    created_at: datetime


class AcademicPaperResponse(BaseModel):
    provider: Literal["crossref", "openalex", "arxiv", "europe_pmc"]
    provider_id: str
    title: str
    authors: list[str] = Field(default_factory=list)
    year: int | None = None
    doi: str | None = None
    abstract: str = ""
    source_url: str | None = None


class DocumentResponse(BaseModel):
    id: str
    project_id: str
    filename: str
    sha256: str = Field(pattern=r"^[a-fA-F0-9]{64}$")
    page_count: int = Field(ge=1)
    text_chars: int = Field(ge=0)
    created_at: datetime


    sha256: str
    page_count: int
    text_chars: int
    created_at: datetime

class DocumentChunkResponse(BaseModel):
    id: str
    document_id: str
    project_id: str
    page_number: int = Field(ge=1)
    chunk_index: int = Field(ge=0)
    text: str = Field(min_length=1)
    char_start: int = Field(ge=0)
    char_end: int = Field(gt=0)

    page_number: int
    chunk_index: int
    text: str
    char_start: int
    char_end: int

class ResearchNoteCreate(BaseModel):
    title: str = Field(min_length=1, max_length=250)
    content: str = Field(min_length=1, max_length=30000)
    tags: list[str] = Field(default_factory=list)


class ResearchNoteResponse(ResearchNoteCreate):
    id: str
    project_id: str
    created_at: datetime


class EvidenceClaimCreate(BaseModel):
    claim_text: str = Field(min_length=8, max_length=3000)
    claim_type: Literal["hypothesis", "finding", "interpretation", "limitation", "method"] = "finding"
    confidence: Literal["unassessed", "low", "moderate", "high"] = "unassessed"
    notes: str = Field(default="", max_length=4000)


class EvidenceLinkCreate(BaseModel):
    chunk_id: str
    relation: Literal["supports", "contradicts", "qualifies", "mentions"]
    assessment: Literal["researcher_assessed", "candidate", "uncertain"] = "candidate"
    rationale: str = Field(default="", max_length=3000)


class PaperAnalysisRequest(BaseModel):
    max_chunks: int = Field(default=24, ge=1, le=60)


class EvidenceStatement(BaseModel):
    statement: str = Field(min_length=8, max_length=1500)
    chunk_ids: list[str] = Field(min_length=1, max_length=8)
    quote: str = Field(min_length=8, max_length=1200)
    confidence: Literal["low", "moderate", "high", "uncertain"] = "uncertain"


class PaperAnalysis(BaseModel):
    summary: str = Field(max_length=5000)
    research_question: str = Field(default="", max_length=2000)
    methods: list[str] = Field(default_factory=list, max_length=30)
    population_or_dataset: str = Field(default="", max_length=2000)
    key_findings: list[str] = Field(default_factory=list, max_length=30)
    limitations: list[str] = Field(default_factory=list, max_length=30)
    keywords: list[str] = Field(default_factory=list, max_length=30)
    evidence_statements: list[EvidenceStatement] = Field(default_factory=list, max_length=40)
    uncertainty: list[str] = Field(default_factory=list, max_length=30)


class AnalysisResult(BaseModel):
    document_id: str
    filename: str
    status: Literal["candidate_unreviewed"] = "candidate_unreviewed"
    provider: str
    model: str
    analysis: PaperAnalysis
    validated_chunk_ids: list[str]
    warnings: list[str] = Field(default_factory=list)


class RegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: str = Field(min_length=12, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class UserResponse(BaseModel):
    id: str
    email: str
    created_at: datetime


class ProjectMemberCreate(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    role: Literal["editor", "viewer"]


class ProjectMemberResponse(BaseModel):
    project_id: str
    user_id: str
    email: str
    role: Literal["owner", "editor", "viewer"]


class LiteratureReviewRequest(BaseModel):
    query: str = Field(min_length=3, max_length=300)
    provider: Literal["crossref", "openalex", "arxiv", "europe_pmc"] = "crossref"
    page: int = Field(default=1, ge=1, le=100)
    per_page: int = Field(default=20, ge=1, le=20)


class LiteratureReviewResponse(BaseModel):
    id: str
    project_id: str
    query: str
    provider: Literal["crossref", "openalex", "arxiv", "europe_pmc"]
    status: Literal["candidate_unreviewed"]
    summary: dict
    candidates: list[dict]
    warnings: list[str]
    created_at: datetime


class DatasetResponse(BaseModel):
    id: str
    project_id: str
    dataset_group_id: str
    version: int = Field(ge=1)
    parent_dataset_id: str | None = None
    source_url: str | None = None
    license: str | None = None
    provenance: dict = Field(default_factory=dict)
    filename: str
    sha256: str = Field(pattern=r"^[a-fA-F0-9]{64}$")
    byte_size: int = Field(gt=0)
    row_count: int = Field(ge=1)
    column_count: int = Field(ge=1)
    column_schema: dict
    created_at: datetime


class DatasetAnalysisRequest(BaseModel):
    max_rows: int = Field(default=100000, ge=1, le=100000)


class DatasetAnalysisResponse(BaseModel):
    id: str
    project_id: str
    dataset_id: str
    status: Literal["candidate_unreviewed"]
    result: dict
    created_at: datetime


class ManuscriptTable(BaseModel):
    caption: str = Field(min_length=1, max_length=500)
    columns: list[str] = Field(min_length=1, max_length=20)
    rows: list[list[str]] = Field(default_factory=list, max_length=500)
    note: str = Field(default="", max_length=2000)


class ManuscriptFigure(BaseModel):
    path: str = Field(min_length=1, max_length=1000)
    caption: str = Field(min_length=1, max_length=500)
    note: str = Field(default="", max_length=2000)


class ManuscriptSectionInput(BaseModel):
    heading: str = Field(min_length=1, max_length=250)
    body: str = Field(default="", max_length=50000)
    order: int = Field(default=0, ge=0, le=500)
    citations: list[str] = Field(default_factory=list, max_length=100)
    tables: list[ManuscriptTable] = Field(default_factory=list, max_length=20)
    figures: list[ManuscriptFigure] = Field(default_factory=list, max_length=20)


class ManuscriptCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    sections: list[ManuscriptSectionInput] = Field(default_factory=list, max_length=100)


class ManuscriptUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    expected_version: int = Field(ge=1)
    sections: list[ManuscriptSectionInput] = Field(default_factory=list, max_length=100)


class ManuscriptResponse(BaseModel):
    id: str
    project_id: str
    title: str
    version: int
    sections: list[dict]
    created_at: datetime
    updated_at: datetime


class ManuscriptExportRequest(BaseModel):
    format: Literal["docx", "latex", "pdf"]
    expected_version: int = Field(ge=1)
    template_id: Literal["generic_academic_v1", "ieee_conference_v1", "acm_article_v1", "springer_journal_v1", "elsevier_journal_v1", "apa7_manuscript_v1", "vancouver_biomedical_v1", "prisma_2020_v1", "strobe_v4_v1"] = "ieee_conference_v1"


class ResearchPlanCreate(BaseModel):
    title: str = Field(min_length=3, max_length=300)
    research_question: str = Field(min_length=10, max_length=4000)
    objectives: list[str] = Field(min_length=1, max_length=30)
    hypotheses: list[str] = Field(default_factory=list, max_length=30)
    methodology: str = Field(min_length=20, max_length=20000)
    inclusion_criteria: list[str] = Field(default_factory=list, max_length=50)
    exclusion_criteria: list[str] = Field(default_factory=list, max_length=50)
    planned_outputs: list[str] = Field(default_factory=list, max_length=30)
    assumptions: list[str] = Field(default_factory=list, max_length=50)


class ResearchPlanResponse(BaseModel):
    id: str
    project_id: str
    version: int
    status: Literal["draft", "awaiting_approval", "approved", "changes_requested"]
    content: dict
    content_sha256: str
    created_by: str
    created_at: datetime


class ApprovalRequestCreate(BaseModel):
    milestone: Literal["protocol", "evidence_base", "dataset_methods", "experiment_execution", "findings", "manuscript", "publication"]
    artifact_type: Literal["research_plan", "dataset", "analysis", "experiment", "manuscript", "workflow"]
    artifact_id: str = Field(min_length=1, max_length=100)
    artifact_version: int = Field(ge=1)
    artifact_sha256: str = Field(pattern=r"^[a-fA-F0-9]{64}$")
    summary: str = Field(min_length=10, max_length=5000)


class ApprovalDecision(BaseModel):
    decision: Literal["approved", "changes_requested", "rejected"]
    rationale: str = Field(min_length=5, max_length=5000)


class ApprovalResponse(BaseModel):
    id: str
    project_id: str
    milestone: str
    artifact_type: str
    artifact_id: str
    artifact_version: int
    artifact_sha256: str
    summary: str
    status: Literal["pending", "approved", "changes_requested", "rejected", "stale"]
    requested_by: str
    decided_by: str | None = None
    rationale: str
    created_at: datetime
    decided_at: datetime | None = None


class ResearchWorkflowCreate(BaseModel):
    plan_id: str = Field(min_length=1, max_length=100)
    plan_version: int = Field(ge=1)
    query: str = Field(default="", max_length=300)
    provider: Literal["crossref", "openalex", "arxiv", "europe_pmc"] = "crossref"


class ResearchWorkflowDecision(BaseModel):
    decision: Literal["approved", "changes_requested", "rejected"]
    rationale: str = Field(default="", max_length=4000)


class LiteratureScreeningDecision(BaseModel):
    decision: Literal["included", "excluded", "uncertain"]
    rationale: str = Field(default="", max_length=4000)


class LiteratureSourceQualityRequest(BaseModel):
    title: str = Field(default="", max_length=2000)
    authors: list[str] = Field(default_factory=list, max_length=100)
    year: int | None = Field(default=None, ge=1400, le=2200)
    doi: str | None = Field(default=None, max_length=255)
    abstract: str = Field(default="", max_length=30000)
    source_url: str | None = Field(default=None, max_length=2000)


class DatasetValidationRequest(BaseModel):
    max_rows: int = Field(default=100000, ge=1, le=100000)
    target_column: str | None = Field(default=None, max_length=200)


class DatasetSplitRequest(BaseModel):
    seed: int = Field(default=42, ge=0, le=2_147_483_647)
    train_fraction: float = Field(default=0.7, gt=0, lt=1)
    validation_fraction: float = Field(default=0.15, gt=0, lt=1)
    test_fraction: float = Field(default=0.15, gt=0, lt=1)
    strategy: Literal["random", "stratified", "group", "temporal"] = "random"
    group_column: str | None = Field(default=None, max_length=200)
    time_column: str | None = Field(default=None, max_length=200)
    target_column: str | None = Field(default=None, max_length=200)
    feature_columns: list[str] = Field(default_factory=list, max_length=200)
    max_rows: int = Field(default=100000, ge=3, le=100000)


class ExperimentCreate(BaseModel):
    name: str = Field(min_length=3, max_length=250)
    dataset_id: str = Field(min_length=1, max_length=100)
    research_plan_id: str = Field(min_length=1, max_length=100)
    research_plan_version: int = Field(ge=1)
    experiment_type: Literal["independent_t_test", "paired_t_test", "mann_whitney_u", "pearson_correlation", "spearman_correlation", "chi_square", "classification_baseline", "regression_baseline"]
    outcome_column: str | None = Field(default=None, max_length=200)
    group_column: str | None = Field(default=None, max_length=200)
    first_column: str | None = Field(default=None, max_length=200)
    second_column: str | None = Field(default=None, max_length=200)
    feature_columns: list[str] = Field(default_factory=list, max_length=200)
    target_column: str | None = Field(default=None, max_length=200)
    split_sha256: str | None = Field(default=None, pattern=r"^[a-fA-F0-9]{64}$")
    seed: int = Field(default=42, ge=0, le=2_147_483_647)
    parameters: dict = Field(default_factory=dict)


class ExperimentResponse(BaseModel):
    id: str
    project_id: str
    dataset_id: str
    dataset_sha256: str
    config: dict
    config_sha256: str
    status: Literal["awaiting_approval", "approved", "running", "completed", "failed"]
    created_by: str
    created_at: datetime


class ExperimentRunResponse(BaseModel):
    id: str
    project_id: str
    experiment_id: str
    status: Literal["completed", "failed"]
    result: dict
    manifest: dict
    created_at: datetime


class ManuscriptSynthesisRequest(BaseModel):
    research_plan_id: str = Field(min_length=1, max_length=100)
    research_plan_version: int = Field(ge=1)
    experiment_ids: list[str] = Field(default_factory=list, max_length=50)
    title: str | None = Field(default=None, min_length=3, max_length=300)


class PublicationPackageRequest(BaseModel):
    expected_version: int = Field(ge=1)
    target_name: Literal["generic_academic_v1", "ieee_conference_v1", "acm_article_v1", "springer_journal_v1", "elsevier_journal_v1", "apa7_manuscript_v1", "vancouver_biomedical_v1", "prisma_2020_v1", "strobe_v4_v1"] = "ieee_conference_v1"
    include_formats: list[Literal["docx", "latex", "pdf"]] = Field(default_factory=lambda: ["docx", "latex", "pdf"], min_length=1, max_length=3)
