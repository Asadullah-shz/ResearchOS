# ResearchOS — Task Execution Tracker

Last audited: 2026-12-27
Active branch: `Development`
Repository: `Asadullah-shz/ResearchOS`

## Verified baseline

- Development head before this session: `bcd76266cbbcde57cb94df160dd9fcb7b3cf14ca`.
- Backend CI passed on that commit.
- Current Development implementation is an early backend foundation: FastAPI, SQLite persistence, academic metadata search, PDF text ingestion and page provenance, evidence/claim APIs, BM25-style lexical retrieval, authentication/RBAC, and Redis-backed authentication throttling.
- Production PostgreSQL persistence, migrations, frontend, full LangGraph orchestration, dataset workflows, manuscript editing/export, semantic retrieval, and deployment hardening are not present on Development at this baseline.
- A separate open PR (#3) contains a broad MVP milestone. Its CI passed, but GitHub rejected the merge due to conflicts. Do not force-merge or overwrite later project-scope/evidence-ownership fixes. Reconcile each overlapping file and preserve the Development branch protections.

## Completion estimate

Provisional pre-integration estimate: **30%** of the full ResearchOS product scope. This is an engineering-scope estimate, not test coverage. Recalculate against the acceptance criteria below after every substantial milestone. Do not count code that exists only on an unmerged branch.

## Work completed in this session

- Added `backend/app/retrieval_evaluation.py` with Precision@K, Recall@K, Reciprocal Rank, NDCG@K, and a combined per-query evaluation summary.
- Added `backend/tests/test_retrieval_evaluation.py` covering metric semantics, empty judgments, invalid inputs, graded relevance, and combined output.
- Commits: `a8f75e1` and `25b6e1a`.
- Initial CI exposed two incorrect test expectations (empty-set precision and the expected ideal NDCG ordering); the metric implementation was retained and the tests corrected in commit `c43b7ae`.
- Initial failing run: https://github.com/Asadullah-shz/ResearchOS/actions/runs/52122309553.
- Corrected commit CI: https://github.com/Asadullah-shz/ResearchOS/actions/runs/52122443062 (in progress at last check; do not mark the task green until it completes successfully).

## Acceptance workstreams

| Workstream | Completion condition | Status |
|---|---|---|
| Project foundation | Project lifecycle, questions, hypotheses, methods, membership, audit trail | Partial |
| Literature discovery | Provider adapters, normalized records, screening decisions, deduplication | Partial |
| PDF and provenance | Secure ingestion, page/section provenance, scoped retrieval, reprocessing | Partial |
| Retrieval quality | Lexical + semantic/hybrid retrieval, researcher relevance judgments, offline evaluation | Partial |
| Evidence and synthesis | Claim graph, contradiction/gap detection, evidence-grounded synthesis with review | Partial |
| Research workflows | LangGraph workflows, durable checkpoints, retries, cancellation, human approvals | Not started / partial |
| Dataset research | CSV/XLSX/JSON, versioning, reproducible EDA, isolated approved execution | Partial |
| Manuscripts | Structured editor, citation styles, integrity validation, DOCX/LaTeX/PDF artifact tests | Partial |
| Web application | Complete responsive researcher workspace, accessible states, API integration, E2E tests | Not started on Development |
| Production operations | PostgreSQL, migrations, object storage, backups, monitoring, security review, deployment | Not started / partial |

## Next execution order

1. Verify CI for the retrieval-evaluation commits.
2. Reconcile PR #3 with Development without losing the evidence ownership and project-isolation fixes; integrate only after file-level review and green CI.
3. Bring PostgreSQL + migrations and database integration tests onto Development.
4. Integrate Redis auth throttling and validate fail-closed behavior under multi-worker conditions.
5. Integrate and test the frontend against the actual Development API contract.
6. Complete semantic/hybrid retrieval and build a versioned relevance benchmark; report metrics by query/domain.
7. Implement durable research workflows, evidence-grounded synthesis, researcher approval, and failure recovery.
8. Complete dataset versioning and sandboxed, reproducible statistical analysis.
9. Complete manuscript revisions, citation styles, exports, and generated-artifact validation.
10. Complete security, observability, backup/restore, deployment, accessibility, and end-to-end acceptance testing.

## Working rules

- Work directly on the existing `Development` branch.
- Do not create additional branches.
- Leave `main` untouched.
- Never force-push or force-merge.
- Do not claim completion from scaffolding, mocked tests, or CI green alone.
- Keep researcher review explicit for AI-generated interpretations, screening, synthesis, and final manuscripts.
- Record commits, CI results, blockers, and revised completion estimate here.
