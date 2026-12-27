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

### R1 — Research planning and milestone approvals
- Add versioned research plans, objectives, hypotheses, methods and milestone records.
- Add approval request/approve/reject/revise endpoints and UI.
- Bind approvals to immutable artifact versions and hashes.
- Implemented: immutable, versioned research protocol drafts; owner-only approval; approval bound to exact protocol version and SHA-256; revision blocked while approval is pending.
- Remaining: extend approval adapters to dataset, analysis, experiment and manuscript artifacts; broaden concurrency and stale-artifact tests.

### R2 — Durable orchestration
- Target: durable LangGraph workflows with persisted internal node checkpoints, step outputs, retries, cancellation, deadlines, budgets and progress events.
- Implemented initial vertical slice: separate worker process, persistent workflow runs, expiring leases, worker recovery, append-only event history, immutable SHA-256 stage checkpoints, bounded exponential retry, cancellation, manual retry, and owner approval gate.
- State transitions and their audit events are committed atomically. Stale workers cannot overwrite cancellation or a newer lease.
- Current limitation: checkpoints wrap completed literature stages; LangGraph's internal node state, distributed queue fairness/heartbeats, dataset experiments and manuscript synthesis are not yet orchestrated.

### R3 — Literature and evidence quality
- Target: provider adapters (Crossref, OpenAlex, arXiv, PubMed/Europe PMC as permitted), normalized source records, DOI/title resolution, retraction/correction checks, semantic/hybrid retrieval, passage-level evidence extraction and claim-evidence relations.
- Implemented initial screening increment: persist project-scoped literature candidates with provider IDs, DOI, metadata and stable candidate keys; researchers can include, exclude or mark uncertain with rationale; decisions are audited.
- The literature milestone is blocked until every candidate is screened as included or excluded. Uncertain candidates require further review.
- Remaining: automatic full-text acquisition, retraction/correction screening, formal dual-review conflict resolution, full-text evidence extraction and evaluated semantic retrieval.

### R4 — Dataset acquisition and stewardship
- Target: CSV, Parquet, XLSX, JSON/JSONL ingestion; immutable dataset versions; source/license/provenance; data cards; schema drift, missingness, duplicates, leakage and train/validation/test split checks; license-aware acquisition.
- Implemented initial increment: bounded CSV/Parquet/JSON/JSONL/XLSX validation and descriptive EDA; filename-grouped dataset version lineage with parent links; optional source URL and license metadata; uploader/hash provenance.
- Remaining: schema-drift checks, leakage diagnostics, split validation, richer data cards and automated dataset discovery/acquisition.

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

- **R0:** CSV and Parquet ingestion, validation, schema inference and bounded descriptive EDA.
- **R1:** versioned research protocols, SHA-256-bound owner approvals, revision controls and Planning UI.
- **R2:** durable worker-backed literature workflow, leases, checkpoints, retries, cancellation, event history and approval controls.
- **R3:** persisted literature candidates, researcher screening decisions, audit history and screening-gated milestone approval.
- **R4:** JSON/JSONL/XLSX added alongside CSV/Parquet; descriptive EDA supports all five formats; dataset version lineage and optional source/license provenance.
- CI has passed the R2 implementation through backend tests, Ruff, frontend build, Docker builds and Compose validation. R3 and R4 implementation changes have passed backend tests, Ruff and frontend build in intermediate commits; the latest migration, API and UI changes are awaiting their own final CI confirmation.
- No release-completion claim is made. Reproducible ML experiments, advanced statistics, full-text evidence extraction, autonomous synthesis, publication preparation and production hardening remain open milestones.

## Current baseline

The existing MVP already provides authentication/project membership, Crossref/OpenAlex literature discovery, PDF text extraction and page-aware chunks, lexical evidence retrieval, candidate claim/evidence links, basic CSV descriptive EDA, and revisioned DOCX/LaTeX/PDF manuscript export. These foundations are retained. They do not yet constitute a durable autonomous research lifecycle.
