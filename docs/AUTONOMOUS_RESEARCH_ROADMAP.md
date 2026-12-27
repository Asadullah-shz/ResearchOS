# ResearchOS — Autonomous Research Roadmap

## Product objective

ResearchOS is a discipline-agnostic, evidence-grounded research environment. A researcher supplies a question and available materials; the system plans and performs bounded research tasks, requests approval at consequential milestones, and prepares a reproducible manuscript and submission package. It must never invent sources, observations, analyses, results, or scientific novelty.

## Operating mode — fully autonomous

- **Autonomy:** fully autonomous by default. Given a topic, question, dataset, or research materials, ResearchOS independently selects a feasible direction, discovers literature, assesses candidate gaps, designs methods, acquires and validates data, runs bounded experiments, iterates, validates findings, writes the manuscript, and prepares the submission package.
- **Researcher approval:** the only normal researcher approval gate is the completed final submission package. Intermediate G1–G6 approvals are removed from the default autonomous path; they remain available as optional supervised-mode controls, not as blockers in fully autonomous mode.
- **Non-waivable authorizations:** ethics approval, consent, privacy/legal permissions, data and software licensing, institutional access, purchases, and other regulated/external authorizations remain mandatory. Autonomous mode cannot manufacture or bypass them.
- **Stop conditions:** stop and report a blocked/inconclusive project when evidence is insufficient, integrity checks fail, novelty cannot be substantiated, the execution budget is exhausted, or a required external authorization is absent. Never fill gaps with invented sources, data, results, or conclusions.
- **Researcher authority:** the researcher owns authorship and responsibility, reviews the completed package, and performs or explicitly authorizes the final external submission. ResearchOS does not silently submit.
- **Execution boundaries:** all generated code runs only through an isolated, resource-bounded execution service. No unbounded shell, arbitrary network access, destructive data operations, or access-control changes.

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
- Implemented: Crossref, OpenAlex, arXiv and Europe PMC search adapters; DOI/title candidate deduplication; persistent researcher include/exclude/uncertain decisions; source metadata completeness assessment; Crossref correction/retraction relationship checks; PDF passage candidate extraction for methods, results, limitations and population with exact chunk/page/character provenance.
- Evidence candidates remain unreviewed until a researcher links and assesses them. Crossref relationship data is incomplete and does not establish scientific quality.
- Remaining: automated open-access full-text acquisition, publisher/retraction registry cross-checks, dual-review conflict resolution, semantic/hybrid retrieval evaluation and systematic evidence synthesis.

### R4 — Dataset acquisition and stewardship
- Target: CSV, Parquet, XLSX, JSON/JSONL ingestion; immutable dataset versions; source/license/provenance; data cards; schema drift, missingness, duplicates, leakage and train/validation/test split checks; license-aware acquisition.
- Implemented: five-format ingestion and descriptive EDA; immutable filename-grouped dataset lineage; source/license/uploader/hash provenance; data-card and schema-drift APIs; missingness, duplicate-row, constant-column and possible-identifier diagnostics; deterministic random, stratified, group-aware and temporal split manifests; target-in-feature validation and cross-partition duplicate-feature warnings.
- Dataset versions and split manifests can be submitted for exact-hash G3 owner approval before experiment planning.
- Remaining: external dataset repository discovery/acquisition, license compatibility automation, dataset-specific validation rules, stronger entity/time leakage detection, and review of split stratification/class balance.

### R5 — Methodology and reproducible analysis
- Target: quantitative, qualitative, mixed-method, observational, experimental, computational and review protocols; analysis plans with assumptions, effect sizes, confidence intervals and multiple-comparison controls; isolated execution with captured code and environment.
- Implemented initial quantitative engine: Welch independent t-test, paired t-test, Mann–Whitney U, Pearson/Spearman correlation, chi-square, and CPU Random Forest classification/regression baselines. Model baselines require persisted train/validation/test splits and do preprocessing fit only on training rows. Experiment plans require the exact approved protocol version and G3 dataset/split approvals; G4 approval is bound to the exact experiment configuration hash and dataset version.
- Each completed run records the dataset/config hashes, seed, Python and package versions, metrics and interpretation warnings. No user-supplied Python or shell commands are executed.
- Implemented inference controls: confidence intervals for Welch and paired t-tests and Pearson correlation; Bonferroni alpha adjustment for declared comparison families; Cramér's V for chi-square. Constant/undefined statistical tests are rejected rather than emitting invalid numeric results.
- Remaining: power analysis, confidence intervals/effect-size intervals for additional non-parametric methods, Holm/FDR procedures, advanced model families, tuning, durable experiment queue and sandbox isolation, hardware/resource telemetry, qualitative/mixed-method tooling and broader statistical validation.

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

- **R0–R2:** dataset foundation, immutable protocol approvals and durable worker-backed literature workflow.
- **R3:** four academic metadata providers; persistent screening; source metadata and Crossref update checks; exact-provenance PDF evidence-passage candidates.
- **R4:** five-format dataset ingestion; lineage and provenance; integrity/data-card/schema-drift reports; deterministic random/group/temporal split manifests and leakage diagnostics.
- **R5:** predefined statistical tests and CPU Random Forest baselines; G3 dataset/split approval and G4 exact experiment approval; persisted results and environment manifests.
- Current implementation is an incremental research platform, not yet a validated autonomous systematic-review or publication engine. Full-text acquisition, semantic evidence retrieval, broad scientific methods, robust execution isolation, manuscript synthesis and publication workflows remain open.
- Latest GitHub Actions checks are being used to validate migrations, backend tests, Ruff, frontend production build, Podman Containerfile builds and Podman Compose configuration; do not infer release readiness until the latest run completes successfully.

## Current baseline

The existing MVP already provides authentication/project membership, Crossref/OpenAlex literature discovery, PDF text extraction and page-aware chunks, lexical evidence retrieval, candidate claim/evidence links, basic CSV descriptive EDA, and revisioned DOCX/LaTeX/PDF manuscript export. These foundations are retained. They do not yet constitute a durable autonomous research lifecycle.


### R6 implementation increment (2026-12-27)

- Added a deterministic candidate manuscript synthesis endpoint at `POST /api/v1/projects/{project_id}/manuscripts/synthesize`.
- Synthesis requires the exact approved research protocol version, accepts project experiment IDs, and includes only completed runs. If no IDs are supplied, it includes all completed project experiments.
- Creates versioned manuscript sections for objectives/hypotheses, a candidate literature inventory, protocol-derived methods, recorded results with run IDs and reproducibility manifests, researcher-led discussion, and limitations.
- Adds G5 findings approval bound to the exact manuscript content hash; approval becomes stale if the manuscript is edited.
- Safety boundary: saved paper metadata is not represented as verified passage-level evidence; no automatic causal interpretation or unsupported conclusions are generated.
- Remaining R6 work: claim-to-passage evidence graph integration, contradiction detection, semantic synthesis, citation style rendering, integrity review, researcher editing UI and end-to-end acceptance tests.


### R6–R8 implementation increment (2026-12-27)

- R6: manuscript synthesis now includes researcher-entered claim/evidence links, page-source chunk IDs, and explicit flags for claims with contradictory or mixed evidence. These flags summarize recorded assessments; they do not autonomously determine scientific truth.
- R7: added a publication-package endpoint gated on G5 approval for the exact manuscript version and content hash. The ZIP contains selected DOCX/LaTeX/PDF outputs, BibTeX, source register, integrity report, submission checklist, package README and SHA-256 manifest. It creates a G6 publication approval request; no external submission is performed.
- R8: added Podman-native Containerfiles and Podman Compose configuration, non-root runtime for application containers, and liveness/readiness endpoints that check PostgreSQL/SQLite and Redis connectivity.
- R8 remains incomplete pending security threat-model verification, sandbox isolation, secret rotation, backup/restore drills, object storage, monitoring/alerting, load/recovery testing, accessibility and browser E2E coverage.


## R6–R7 manuscript synthesis and formatting hardening

The current implementation now generates a structured candidate manuscript with abstract, index terms, introduction, related work inventory, materials and methods, dataset quality, experimental setup, recorded results, discussion prompts, limitations, conclusion, declarations, references and evidence traceability. Sections distinguish metadata-only source records from researcher-reviewed passage evidence. Interpretation and novelty claims remain researcher responsibilities.

Versioned format profiles include IEEE conference, ACM article, Springer Nature journal, Elsevier journal, APA 7, Vancouver, PRISMA 2020, STROBE and generic academic. IEEE LaTeX uses the IEEEtran conference class; PDF uses a two-column conference layout; exports preserve numbered citation references. These profiles are starting templates only; target venue instructions and current versions must be checked.

A researcher can request a fresh G5 findings approval for a revised manuscript. The approval is bound to the exact revision version and SHA-256 content hash. Publication package creation remains blocked until that exact version is approved.

## Workflow worker deployment

Podman Compose includes a separate worker service running `python -m app.workflow_worker --poll-seconds 3`. The frontend polls active workflow state and events while a workflow is queued or running, so progress is not left at a stale initial 0% state. The worker waits for the API readiness check before processing jobs.


### R6 structured result tables and evidence extraction fallback

Completed experiment metrics are emitted as structured manuscript tables and rendered in DOCX, IEEE LaTeX and PDF exports. Tables retain the exact recorded split counts and metrics; the system does not invent missing values. Passage extraction retains pattern-specific categories and now provides a clearly marked general-candidate fallback for sufficiently long sentences when a PDF's terminology does not match the heuristics. All candidates remain unreviewed until a researcher assesses them.


## Fully autonomous execution policy (2026-12-28)

The runtime policy primitives live in `backend/app/autonomy_policy.py`. They define:
- autonomous permission for reversible research tasks;
- autonomous permission for resource-bounded experiment execution;
- explicit external authorization for regulated, privacy-sensitive, licensed, or account-scoped activity;
- explicit researcher approval for final external submission only;
- fail-closed behavior for integrity blockers and exhausted execution budgets.

The policy module is a foundation, not a complete end-to-end autonomous research engine. Existing API/workflow paths still contain milestone approval requirements and the current worker primarily executes literature discovery. P0–P8 are not complete until the corresponding services, UI, integrations, isolation controls, and end-to-end tests satisfy their acceptance criteria. The autonomous mode must not be advertised as operational until those integrations are implemented and verified.
