# ResearchOS — Task Execution Tracker

Last audited: 2026-12-27
Repository: `Asadullah-shz/ResearchOS`
Active branch: `Development`
Current audited head: `62b77e9443b008f8e08af1192231fc552934eabc`

## Completion estimate

**Approximately 50% functional-scope completion.** This is a provisional engineering estimate against `docs/PRD.md`, not a test-coverage percentage or production-readiness claim. The merged MVP adds a usable project workspace, literature discovery, evidence and PDF ingestion, dataset workflows, manuscript revisions/exports, PostgreSQL adapter/migrations, Redis throttling, and a React frontend. Major requirements remain incomplete: semantic retrieval, full evidence graph/synthesis, durable workflow execution, XLSX/JSON datasets and reproducible experiment execution, full manuscript citation styles/integrity, complete frontend/E2E coverage, and production operations.

Do not increase the percentage for scaffolding alone. Re-score only when acceptance criteria are implemented and verified.

## Repository state

- The 50% MVP milestone PR #3 is merged into `Development` as merge commit `dafa67f`.
- No open pull requests were present at the latest audit.
- `main` has not been modified by this work.
- Work is being committed directly to the existing `Development` branch; no new branch is to be created.

## Work completed in the current execution session

1. Removed the duplicate `[project].dependencies` key in `backend/pyproject.toml`; retained the full runtime dependency set required by PostgreSQL, LangGraph, and manuscript exports. Commit: `4459609`.
2. Repaired `docker-compose.yml`: removed duplicate Redis volume, API `DATABASE_URL`, and `depends_on` keys; configured PostgreSQL as the application database. Commit: `b002f72`.
3. Updated the API container command to run Alembic migrations before starting Uvicorn. Commit: `bb17223`.
4. Removed duplicate, broken register/login route definitions and consolidated auth throttling on the Redis-backed implementation. Commit: `1ff4c52`.
5. Corrected retrieval-evaluation test expectations for an ideal top-k ranking. Commit: `26ccdfa`.
6. Restored the `POST /api/v1/auth/login` route decorator after CI exposed the missing route. Commit: `b8e794a`.
7. Removed an unused import flagged by Ruff. Commit: `e39bcc0`.
8. Added `PostgresConnection.executemany` support because PDF chunk persistence uses batch inserts; added a regression test for placeholder translation. Commits: `2eae27d`, `39baa9e`.
9. Extended the PostgreSQL integration test to persist and retrieve a PDF evidence chunk. This exposed that psycopg 3 provides `executemany` on cursors, not on the connection. Corrected the adapter to use `connection.cursor().executemany(...)` and updated the fake adapter test to model the cursor API. Commits: `2810c02`, `653ab4d`, `62b77e9`.
9. The branch also contains a PostgreSQL integration test for two-user/two-project isolation (commit `69511fa`) and an updated PostgreSQL implementation note in `docs/DEVELOPMENT.md` (commit `de79ff3`).

## Verification state

- CI run for `b8e794a`: pytest passed; Ruff failed only on an unused `Any` import in `retrieval_evaluation.py`. The unused import was removed in `e39bcc0`.
- CI run for `e39bcc0` passed all gates: pytest, Ruff, frontend build, both Docker builds, and Compose config validation: https://github.com/Asadullah-shz/ResearchOS/actions/runs/52125667919.
- The PostgreSQL PDF-chunk integration test on `2810c02` correctly exposed a real adapter defect (`Connection` has no `executemany`). The adapter was fixed to use a psycopg cursor in `653ab4d`; the fake test was updated in `62b77e9`.
- Latest branch-head CI for `62b77e9` was queued/in progress at the time of this update. Do not mark PostgreSQL batch persistence verified until the latest run passes pytest, Ruff, frontend build, both Docker builds, and Compose validation.
- The previous failing runs are historical and must not be described as current green checks.

## Acceptance workstreams

| Workstream | Completion condition | Status |
|---|---|---|
| Project foundation | Lifecycle, questions, hypotheses, methods, membership, audit trail | Partial |
| Literature discovery | Multiple provider adapters, normalized metadata, screening decisions, deduplication | Partial |
| PDF and provenance | Secure ingestion, page/section provenance, scoped retrieval, reprocessing | Partial |
| Retrieval quality | Lexical + semantic/hybrid retrieval, reranking, benchmark and evaluation | Partial |
| Evidence and synthesis | Typed evidence graph, contradictions/gaps, grounded synthesis and researcher review | Partial |
| Research workflows | Durable checkpoints, retries, cancellation, approvals, execution logs | Partial |
| Dataset research | CSV/XLSX/JSON, versioning, reproducible EDA/statistics and safe execution | Partial |
| Manuscripts | Structured revisions, citation styles, source validation, tested DOCX/LaTeX/PDF exports | Partial |
| Web application | Complete responsive workflows, accessibility, API integration and E2E tests | Partial |
| Production operations | PostgreSQL migrations, object storage, backups, monitoring, security review and deployment | Partial |

## Next execution order

1. Get the latest `Development` branch CI fully green; fix every new failure rather than weakening checks.
2. Expand PostgreSQL integration tests for PDF batch insertion, foreign keys, uniqueness, transaction rollback, and migration upgrades.
3. Replace the minimal psycopg compatibility adapter with a maintainable persistence abstraction and audit SQL dialect/transaction semantics.
4. Implement semantic embeddings and pgvector-backed hybrid retrieval with a versioned, researcher-judged evaluation corpus.
5. Implement durable research workflow state/checkpoint persistence, retries, cancellation, human approvals, and resumability.
6. Extend dataset ingestion to XLSX/JSON, versioned source artifacts, schema validation, reproducible analysis metadata, and bounded execution.
7. Complete evidence graph relations, contradiction/gap analysis, grounded synthesis, and human review.
8. Complete manuscript citation styles and verify source support, not just citation ID existence; test generated artifacts.
9. Complete frontend flows, accessibility, API error/loading states, and browser E2E tests.
10. Complete object storage, observability, backup/restore drills, deployment hardening, and security review.

## Working rules

- Work directly on `Development`; do not create new branches.
- Leave `main` untouched.
- Never force-push or force-merge.
- Preserve existing project-isolation and evidence-provenance guarantees.
- External papers, PDFs, datasets, and model outputs are untrusted input.
- Researcher approval is mandatory for scientific interpretations, screening decisions, generated synthesis, code execution, and final manuscripts.
- Do not claim 100% until every PRD acceptance criterion has implementation evidence and passing automated/manual verification.


## R6–R8 implementation update (2026-12-27)

- R6: synthesis incorporates project claims and researcher-entered evidence relations; mixed/contradictory evidence is flagged with evidence chunk IDs.
- R7: G5-gated publication ZIP export includes manuscript formats, BibTeX, source register, integrity report, checklist and SHA-256 manifest; it requests G6 approval and never submits externally.
- R8: Podman Containerfiles/Compose, non-root application containers, database/Redis readiness checks and Podman CI builds added.
- Remaining acceptance gaps: semantic vector retrieval, rich citation templates, figure/table authoring, journal-specific reporting validation, sandbox isolation, object storage, backup/restore drills, monitoring, threat-model validation, load tests, browser E2E and accessibility.


## R6–R7 manuscript and workflow repair (2026-12-28)

- Replaced protocol-only synthesis with a structured candidate manuscript containing abstract, index terms, introduction, related-work inventory, methods, dataset quality, experiment setup, recorded results, discussion prompts, limitations, conclusion, declarations, references and evidence traceability.
- Added versioned IEEE, ACM, Springer Nature, Elsevier, APA 7, Vancouver, PRISMA 2020, STROBE and generic manuscript profiles.
- Added IEEEtran conference LaTeX export and two-column IEEE-style PDF export; DOCX and generic exports use the same revisioned source.
- Added manuscript G5 approval requests for exact revision/version/hash, including revised manuscripts; export and packaging can select the same template profile.
- Added duplicate-row group and identical-feature/conflicting-target diagnostics. Duplicate rows are not silently deleted.
- Added workflow worker to Podman Compose and active workflow polling in the frontend.
- Verification is pending the branch CI run and a fresh local Podman E2E test. No journal-compliance certification or scientific validity claim is made by selecting a format profile.


- Added structured result tables to manuscript sections and DOCX/LaTeX/PDF renderers; APA author-date bibliography labels now follow the selected citation style.
- Evidence passage extraction now caps candidate count and includes a labelled general fallback for long passages when the pattern dictionary finds no match; candidate status remains unreviewed.


## Fully autonomous P0–P8 execution update (2026-12-28)

User-selected operating mode: **fully autonomous**. The researcher supplies a topic, question, dataset, or research materials. ResearchOS is expected to select the research direction, conduct the complete research lifecycle, iterate and validate findings, prepare the manuscript and submission package, and request researcher approval only for the final submission.

### Implemented in this increment
- Added `backend/app/autonomy_policy.py` with typed action classes, execution limits, and fail-closed authorization decisions.
- Reversible research tasks and resource-bounded execution are allowed autonomously without intermediate approval.
- Regulated/external actions require their own legal, ethics, privacy, licensing, or account authorization.
- Final external submission requires explicit researcher approval.
- Integrity blockers and budget overruns deny execution.
- Added `backend/tests/test_autonomy_policy.py` covering these policy boundaries.
- Updated the autonomous roadmap and project context to record the new operating mode.

### Remaining P0–P8 implementation gaps — NOT COMPLETE
- P0 orchestration: migrate existing literature-only worker to a durable, resumable end-to-end research graph with stage adapters, run budgets, retries, cancellation, and recovery.
- P1 literature/novelty: full-text acquisition where licensed, semantic/hybrid retrieval, source-quality and retraction checks, novelty evidence and dual-review conflict handling.
- P2 data: repository discovery, license-aware acquisition, dataset cards, versioning and domain-specific validation.
- P3 methodology: discipline-specific study design, hypothesis generation, protocol selection and power/sample-size planning.
- P4 experiments: isolated execution, code generation/review, broader methods, experiment search/iteration and resource telemetry.
- P5 validation: independent statistical review, robustness/sensitivity, multiple-testing controls, uncertainty, reproducibility and failure reporting.
- P6 scientific review: typed claim-evidence graph, contradiction/unsupported-claim detection, source-grounded synthesis and independent review agents.
- P7 publication: venue-specific current requirements, reporting checklists, citation/figure/table validation, declarations, rendered-artifact QA and final-only approval.
- P8 operations: threat model, prompt-injection defenses, sandbox security, secrets, object storage, backups/restore, monitoring, load/recovery, accessibility and full browser E2E.
- Frontend: expose autonomous run creation, live stage/progress, budgets, pause/cancel, blockers, audit trail, review findings and final submission approval.
- Existing milestone approval endpoints and literature worker still enforce supervised behavior. They have not yet been converted to the fully autonomous path.

### Verification
- The new policy tests were added but have not been executed in this GitHub connector session.
- GitHub Actions on the updated `Development` branch must pass backend tests, Ruff, frontend build, container builds, Compose validation and integration tests before this increment is considered verified.
- Do not mark P0–P8 complete or claim ResearchOS can already autonomously produce submission-ready papers. This commit establishes the selected policy and acceptance direction; the actual end-to-end engine remains implementation work.

### Working rules
- Continue directly on `Development`; do not create branches or modify `main`.
- Keep final external submission researcher-controlled.
- Never bypass external ethics/legal/privacy/licensing authorization.
- Never fabricate novelty, evidence, data, experiments, results or citations.


### P0 orchestration contract increment (2026-12-28)
- Added `backend/app/autonomous_orchestrator.py`: typed P0–P8 stage contracts, ordered progression, required-artifact checks, blocked/resume handling, and final-submission-only approval state.
- Added `backend/tests/test_autonomous_orchestrator.py`: covers all-stage progression without intermediate approval, missing artifacts, out-of-order execution, blockers/resume, and final approval.
- This is a tested-by-design orchestration contract, not yet wired to the durable database worker or API. P0 remains **partial** until run persistence, worker dispatch, stage adapters, budget enforcement, cancellation/recovery and UI integration are connected.
- Latest GitHub Actions run for commit `869710f` is pending: https://github.com/Asadullah-shz/ResearchOS/actions/runs/52170620562. Do not report tests as passed until the run completes successfully.


### Manuscript readiness gate increment (2026-12-28)
- Added a fail-closed structural/provenance readiness evaluator. It blocks absent core sections, verifiable references, claim-evidence links, dataset provenance, completed experiment results, unresolved ethics status, and venue-required sections.
- Added project-scoped read-only endpoint: `GET /api/v1/projects/{project_id}/manuscripts/{manuscript_id}/readiness`.
- The endpoint uses persisted project papers, evidence links, dataset records, and actual experiment runs. Ethics is deliberately reported unresolved because the current data model does not persist a reviewed ethics determination.
- A successful result means only **ready for human scientific review**; the gate explicitly never certifies scientific validity, novelty, ethical compliance, or acceptance.
- Added unit tests for complete inputs, missing evidence/provenance/ethics, and empty manuscripts.
- Integration gaps remain: ethics/declarations need a reviewed first-class record; dataset selection must be tied exactly to each run's dataset hash; venue requirements need current source-backed profiles; the new endpoint needs frontend exposure and end-to-end tests.
- CI for the recent readiness test commit `815a897` failed. GitHub's job-log endpoint returned no retained log, so the failure cause is not established. Treat CI as red until rerun and verified.
