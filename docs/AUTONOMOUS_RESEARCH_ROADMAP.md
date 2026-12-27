# ResearchOS — Autonomous Research Roadmap

## Product objective

ResearchOS is a discipline-agnostic, evidence-grounded research environment. A researcher supplies a question and available materials; the system plans and performs bounded research tasks, requests approval at consequential milestones, and prepares a reproducible manuscript and submission package. It must never invent sources, observations, analyses, results, or scientific novelty.

## Operating mode

- **Autonomy:** high. Agents may plan and execute reversible, low-risk tasks without asking at every step.
- **Approval:** milestone gates. A workflow pauses when a decision changes research scope, methodology, dataset inclusion, experiment execution, interpretation, or publication readiness.
- **Researcher authority:** the researcher owns the research question, approves the protocol, accepts/rejects evidence and interpretations, approves the manuscript, and performs the final external submission.
- **Boundaries:** no autonomous journal submission, purchases, access-control changes, destructive data operations, or unbounded code execution.

## Target architecture

```text
React / TypeScript Research Workspace
  | projects, uploads, evidence review, approvals, manuscript
FastAPI API + project RBAC
  | typed commands and queries
Research Application Services
  | planning | literature | datasets | methods | experiments | manuscripts
Durable Workflow Orchestrator (LangGraph)
  | checkpoints | retries | idempotency | cancellation | approval interrupts
Specialist Agents (strict structured I/O)
  | tool allowlists | budgets | provenance | model/config records
Integration Adapters
  | Crossref | OpenAlex | arXiv | PubMed/Europe PMC | repositories | LLMs
Research Execution Boundary
  | isolated containers | CPU/memory/time/network limits | approved code only
Persistence
  | PostgreSQL | pgvector | Redis | object storage (MinIO/S3)
Observability and Audit
  | workflow events | agent runs | approvals | artifacts | costs | failures
```

### Core domain records

ResearchProject, ResearchQuestion, Objective, Hypothesis, ResearchProtocol, MethodPlan, Milestone, ApprovalRequest, WorkflowRun, WorkflowCheckpoint, AgentRun, SourceRecord, PaperVersion, Dataset, DatasetVersion, DataValidationReport, AnalysisPlan, Experiment, ExperimentRun, ResultArtifact, EvidenceItem, ResearchClaim, EvidenceRelationship, Manuscript, ManuscriptSection, Citation, ManuscriptRevision, GeneratedArtifact, AuditEvent.

All research artifacts must be project-scoped and versioned. Every result must point to the exact source/dataset version, code/configuration, execution environment, and workflow run that produced it.

### Agent responsibilities

| Agent | Responsibility | Must return |
|---|---|---|
| Research planner | Scope, objectives, questions, hypotheses, protocol draft | Versioned research plan and unresolved decisions |
| Literature scout | Search academic providers and repositories | Normalized source records with provider identifiers |
| Screening assistant | Deduplicate and assess relevance against criteria | Include/exclude/uncertain recommendations with rationale |
| Source analyst | Extract methods, populations, findings, limitations | Source-grounded statements and exact passage references |
| Gap analyst | Compare evidence and identify unresolved questions | Candidate gaps with supporting and contradicting sources |
| Dataset scout | Discover candidate datasets and access conditions | Dataset provenance, license, schema and acquisition status |
| Data steward | Validate, profile, version and split datasets | Data card, integrity report and leakage warnings |
| Methodologist | Propose designs, variables, controls and analysis plans | Protocol draft, assumptions, threats and approval request |
| Analyst | Run approved descriptive/inferential analysis | Reproducible analysis outputs with uncertainty |
| Experiment operator | Execute approved scripts/models in sandbox | Logs, metrics, artifacts and environment manifest |
| Evidence synthesizer | Reconcile findings and contradictions | Claim-evidence graph and synthesis draft |
| Academic writer | Draft sections from approved claims and sources | Section drafts with claim/citation mapping |
| Integrity reviewer | Check evidence, citations, methods, statistics and reporting | Blocking issues, warnings and review report |
| Publication preparer | Apply target venue requirements and package files | Venue checklist and submission-ready artifacts |

Agents are logical roles; they need not be separate deployed services. The orchestrator controls tools and state. Agent text is never treated as verified evidence merely because a model produced it.

## Milestone approval policy

| Gate | Required researcher decision |
|---|---|
| G1 — Research protocol | Approve scope, question, objectives, hypotheses and inclusion/exclusion criteria |
| G2 — Evidence base | Approve screening decisions and acknowledge inaccessible/low-quality sources |
| G3 — Dataset and methods | Approve dataset versions, licenses, exclusions, preprocessing, splits and analysis plan |
| G4 — Execution | Approve computational experiment plan, resource budget and executable code |
| G5 — Findings | Review statistical outputs, uncertainty, limitations and claim-evidence links |
| G6 — Manuscript | Approve complete manuscript, citations, authorship and disclosure statements |
| G7 — Publication package | Approve venue, formatting, declarations and final files; researcher submits externally |

An approval request stores the exact artifact version and a content hash. If that artifact changes, the previous approval becomes stale and must be requested again. Rejections and requested revisions are retained in the audit trail.

## Workflow state model

`DRAFT → PLANNING → AWAITING_PROTOCOL_APPROVAL → LITERATURE_REVIEW → AWAITING_EVIDENCE_APPROVAL → DATA_ACQUISITION → DATA_VALIDATION → AWAITING_METHODS_APPROVAL → ANALYSIS_READY → AWAITING_EXECUTION_APPROVAL → EXECUTING → RESULTS_REVIEW → AWAITING_FINDINGS_APPROVAL → SYNTHESIS → MANUSCRIPT_DRAFT → AWAITING_MANUSCRIPT_APPROVAL → PUBLICATION_PREPARATION → AWAITING_PUBLICATION_APPROVAL → COMPLETED`

Any stage may enter `FAILED`, `CANCELLED`, or `NEEDS_RESEARCHER_INPUT`. Retryable failures resume from the last durable checkpoint. No transition may bypass its required approval gate.

## Implementation roadmap and exit criteria

### R0 — Dataset foundation (first implementation increment)
- Support CSV and native Parquet ingestion.
- Enforce upload, row and column bounds; reject malformed or duplicate-column files.
- Preserve original bytes and SHA-256 identity; record source format and inferred schema.
- Run bounded descriptive EDA against both formats.
- Tests: schema validation, malformed input, bounds, API upload-to-analysis, existing CSV regression.

### R2 — Durable workflow execution (initial vertical slice)
- Added a separate worker process (`python -m app.workflow_worker`) so provider calls do not depend on an API request staying open.
- Added durable workflow run records, lifecycle event history, and immutable SHA-256 stage checkpoints.
- Worker claims use conditional updates and expiring leases; an expired running lease can be reclaimed after a worker crash.
- Provider failures are recorded and automatically requeued up to three attempts with exponential backoff; terminal failures remain inspectable.
- Added cancellation, manual retry for eligible failed runs, event/checkpoint inspection, and project-owner decisions at the literature-discovery approval gate.
- A workflow can only start against the exact approved research-plan version.
- Scope boundary: this increment checkpoints completed workflow stages around the existing LangGraph literature graph. It does **not** yet persist LangGraph internal node state, implement distributed queue fairness/heartbeats, or orchestrate dataset experiments and manuscript synthesis. Those remain work before the broader autonomy target is met.
- Tests cover protocol gating, queued state, event persistence, checkpoint creation, owner approval, retry exhaustion, and cancellation. CI confirmation is required before accepting R2.

### R3 — Literature screening (first implementation increment)
- Durable literature-discovery results are materialized as project-scoped candidate records with provider identifiers, DOI, metadata, relevance score, and stable candidate keys.
- Researchers can record include, exclude, or uncertain decisions with rationale; each decision is appended to the workflow audit history.
- The literature milestone cannot be approved until all candidates have an include/exclude decision. Uncertain records remain blocked pending full-text inspection.
- Candidate writes are idempotent across worker recovery because candidate identity is stable within a workflow.
- Scope boundary: provider retrieval remains Crossref/OpenAlex metadata search; automatic full-text acquisition, retraction/correction screening, formal dual-review conflict resolution, and evidence extraction from full texts are not yet implemented.
- Tests cover persisted candidate records, screening decisions, approval blocking, and checkpoint integrity. CI confirmation is required before accepting this increment.

### R1 — Research planning and milestone approvals
- Add versioned research plans, objectives, hypotheses, methods and milestone records.
- Add approval request/approve/reject/revise endpoints and UI.
- Bind approvals to immutable artifact versions and hashes.
- Tests: project isolation, role permissions, stale approvals, transition rules, idempotency.

### R2 — Durable orchestration
- Replace request-lifetime workflow execution with durable LangGraph workflows.
- Persist checkpoints, step outputs, retries, cancellation, deadlines, budgets and progress events.
- Resume safely after process restart; prevent duplicate side effects.
- Add an approval interrupt/resume path and audit history.

### R3 — Literature and evidence quality
- Add provider adapters (Crossref, OpenAlex, arXiv, PubMed/Europe PMC as permitted).
- Store provider IDs, retrieval timestamps, source URLs, access state and raw metadata.
- Add screening criteria, decision history, DOI/title resolution and retraction/correction checks where provider data exists.
- Add semantic/hybrid retrieval only with an evaluated embedding model and a gold-query benchmark.
- Extract claim-evidence relations with exact quotes, page/section offsets and researcher assessment.

### R4 — Dataset acquisition and stewardship
- Add CSV, Parquet, XLSX and JSON/JSONL ingestion with format-specific validation.
- Add immutable dataset versions, source/license/provenance, data cards and integrity manifests.
- Add schema drift, missingness, duplicates, leakage and train/validation/test split checks.
- Dataset acquisition must respect license, access terms and personal-data controls.

### R4 — Dataset format expansion (first implementation increment)
- Dataset upload and descriptive EDA now accept CSV, Parquet, JSON arrays of row objects, JSONL records, and XLSX workbooks.
- Format-specific validation enforces non-empty unique columns, consistent JSON object columns, row/column bounds, and conservative type inference.
- XLSX is parsed in read-only/data-only mode; Parquet remains batch-oriented. JSON/JSONL inputs are bounded by the upload and row limits.
- Added integration coverage for JSON, JSONL, and XLSX upload-to-EDA paths.
- Added immutable dataset version lineage grouped by project and filename, parent-version links, and optional source URL/license metadata with uploader/hash provenance.
- Scope boundary: schema-drift checks, leakage diagnostics, dataset split validation, and richer data cards remain to be implemented.

### R5 — Methodology and reproducible analysis
- Support quantitative, qualitative, mixed-method, observational, experimental, computational and review protocols.
- Generate analysis plans with variables, assumptions, tests, effect sizes, confidence intervals, multiple-comparison controls and power considerations where appropriate.
- Require G3 approval before analysis plans are accepted and G4 before executable experiments run.
- Execute only approved jobs in isolated, resource-bounded containers; capture code, package lock, seed, hardware and logs.
- Never infer causal effects from descriptive correlations.

### R6 — Evidence-grounded synthesis and writing
- Build a typed claim-evidence graph linking papers, passages, datasets, methods, experiments and results.
- Detect unsupported claims, contradictory evidence, duplicated citations and missing limitations.
- Generate structured sections only from approved evidence/results; mark inference and uncertainty.
- Add citation styles, figure/table assets, version diffs and source-to-claim traceability.

### R7 — Publication preparation
- Add journal/conference requirements as versioned templates, not hard-coded assumptions.
- Validate manuscript structure, references, figures, tables, ethics, data/code availability and reporting checklists.
- Export validated DOCX, LaTeX and PDF from one manuscript source.
- Produce a submission checklist and package; final submission remains researcher-controlled.

### R8 — Production readiness
- Complete threat modeling, prompt-injection isolation, SSRF/file scanning, sandbox security and least-privilege tool access.
- Verify PostgreSQL migrations, backup/restore, retention, object storage, Redis recovery and secret rotation.
- Add observability, audit export, cost budgets, rate limits, accessibility and end-to-end tests.
- Run load, failure-recovery and reproducibility tests before production claims.

## Release acceptance

ResearchOS is not complete merely because agents can write text. A release is accepted only when:

1. A researcher can create a protocol and approve it at G1.
2. Literature sources are deduplicated, identifiable and screenable, with provenance.
3. Documents and datasets are versioned, validated and retrievable after restart.
4. Analysis and experiments run only under approved plans and resource limits.
5. Every reported result is reproducible from stored inputs, code and environment metadata.
6. Claims in the synthesis/manuscript map to source passages or recorded experiment outputs.
7. Contradictions, uncertainty, missing data, failed experiments and limitations remain visible.
8. Approval gates cannot be bypassed and stale approvals cannot authorize changed artifacts.
9. Manuscript exports pass structural and citation checks.
10. Backend, frontend, integration, security and recovery checks pass in CI.

## Implementation progress (2026-12-27)

### R0 — Dataset foundation
- CSV and native Parquet upload, validation, schema inference and descriptive EDA are implemented.
- Parquet schema inspection and EDA iterate in bounded record batches.
- CI initially exposed an incorrect test expectation (analysis creation returns HTTP 201); the assertion was corrected and a fresh CI run was queued. Do not treat the Parquet milestone as green until that run completes.

### R1 — Research planning and milestone approvals
- Added versioned research protocol records with canonical JSON SHA-256 content digests.
- Added protocol revision endpoint; a new revision is blocked while the current version awaits approval.
- Added milestone approval requests bound to protocol ID, version and content digest.
- Only the project owner can record an approval decision; editors cannot approve.
- Duplicate pending requests for the same protocol version are rejected.
- Added Planning workspace in the React frontend and Alembic revision `0002_research_planning`.
- Current approval implementation is intentionally limited to `research_plan` artifacts. Dataset, analysis, experiment and manuscript approval adapters remain future work.
- R1 still requires CI confirmation and broader permission, migration, concurrency and stale-artifact tests before acceptance.

## Current baseline

The existing MVP already provides authentication/project membership, Crossref/OpenAlex literature discovery, PDF text extraction and page-aware chunks, lexical evidence retrieval, candidate claim/evidence links, basic CSV descriptive EDA, and revisioned DOCX/LaTeX/PDF manuscript export. These foundations are retained. They do not yet constitute a durable autonomous research lifecycle.
