# ResearchOS

An evidence-grounded AI research workspace. ResearchOS aims to help researchers manage projects, discover and analyze literature, track claims and evidence, work with datasets, and draft exportable manuscripts.

> **Status: active MVP development.** ResearchOS now has an authenticated React workspace and a growing backend for literature discovery, source evidence, dataset profiling, and revisioned manuscript exports. Core multi-agent synthesis, semantic retrieval, advanced statistical workflows, and production deployment hardening remain unfinished.

## Current backend features

- FastAPI service with health endpoint and OpenAPI docs.
- Email/password registration and login with bounded PBKDF2 verification, signed JWTs, and project membership roles.
- Shared Redis-backed fixed-window rate limiting for login and registration; Redis failures fail closed.
- LangGraph literature-discovery workflow: retrieve Crossref/OpenAlex/arXiv/Europe PMC records, deduplicate by DOI/title, rank by transparent lexical overlap, and persist researcher-screening candidates.
- CSV, Parquet, JSON, JSONL, and XLSX dataset ingestion with bounded upload size, format-aware validation, row/column limits, duplicate-column checks, SHA-256 deduplication, conservative type inference, project-scoped metadata, filename-based immutable version lineage, and optional source/license provenance.
- Deterministic exploratory data analysis with persisted numeric descriptive statistics, categorical frequency summaries, row bounds, and explicit scientific-interpretation warnings.
- Literature source assessment with metadata completeness and Crossref correction/retraction relationship checks; PDF passage-candidate extraction preserves exact chunk/page provenance for researcher review.
- Dataset stewardship reports for missingness, duplicate rows, constant/high-cardinality columns, schema drift, deterministic random/group/temporal splits, target-feature leakage checks, and cross-partition duplicate-feature diagnostics.
- Approval-gated CPU experiment engine with Welch/paired t-tests, Mann–Whitney U, Pearson/Spearman correlation, chi-square, and Random Forest classification/regression baselines. Each run records dataset/config hashes, seed, package versions, metrics and warnings.
- Versioned research protocols with immutable content hashes, owner-only milestone approvals, revision history, duplicate-pending-approval protection, and approval decisions bound to the exact protocol version.
- Durable research workflow queue with SQLite/PostgreSQL persistence, leased worker claims, append-only lifecycle events, immutable SHA-256 checkpoints, bounded retries with exponential backoff, cancellation, and owner-controlled literature-review approval. Start the separate worker with `python -m app.workflow_worker --poll-seconds 5` from `backend/`.
- Persisted literature candidates with researcher-controlled include/exclude/uncertain screening, decision rationale and audit events; the literature milestone cannot be approved while any candidate remains unscreened or uncertain.
- Revisioned manuscript workspace with optimistic concurrency, project-paper citation ID validation, and DOCX, LaTeX, and PDF export.
- SQLite local/test persistence and a PostgreSQL runtime adapter; Alembic migrations define the production schema, Docker Compose provisions PostgreSQL and Redis, and CI exercises migration plus PostgreSQL CRUD.
- React/TypeScript workspace with sign-in, project management, protocol planning and milestone approvals, literature discovery, paper search/import, PDF upload, evidence-to-claim linking, CSV/Parquet upload and EDA, and manuscript editing/export.
- SQLite persistence for research projects, paper metadata, and project notes.
- Project create/list/get foundation.
- Paper metadata create/list with DOI uniqueness per project.
- Crossref and OpenAlex search adapters with normalized paper metadata.
- Academic search endpoint with query validation, bounded page size, and provider request timeout.
- Import search results into a project with duplicate DOI protection.
- Notes create/list.
- PDF upload with size/type checks, encrypted/malformed PDF handling, SHA-256 deduplication, persistent document records, and PyMuPDF extraction.
- Page-aware text chunking with chunk offsets, page/document provenance, and stable stored evidence references.
- Project-scoped keyword evidence retrieval returning filename, page, chunk, and source offsets (lexical baseline; semantic/vector retrieval is not implemented yet).
- Research claim records with explicit claim types and confidence labels; source passages can be linked as supports, contradicts, qualifies, or mentions.
- Optional OpenAI-compatible LLM paper analysis from stored PDF chunks: structured summary, question, methods, population/dataset, findings, limitations, keywords, evidence statements, and uncertainty.
- LLM analysis stays disabled unless `LLM_API_KEY` is configured; provider/model/timeout/output size are environment-controlled.
- Model evidence references are validated against real document chunk IDs, and quoted passages must match source text exactly. Results are persisted as candidate/unreviewed and include review/context warnings; this is not scientific verification.
- Evidence-link API returns the original passage, PDF filename, page number, and researcher assessment; deterministic integrity checks flag claims without evidence or with mixed/unassessed links.
- Research integrity guardrail: evidence links and heuristic warnings are not proof of truth or formal citations; candidate relations require researcher review.
- Dockerfile and Docker Compose API service.
- Starter API and mocked provider adapter tests.

## Run locally

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -e '.[dev]'
docker compose -f ../docker-compose.yml up -d redis
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs or check http://localhost:8000/health.

When running the backend from `backend/`, copy the root `.env.example` to `backend/.env` for configuration. Never commit secrets, private PDFs, or research datasets.

## Run with Docker or Podman

Docker Compose starts the React web app, API, PostgreSQL, and Redis services. The bundled database credentials are for local development only.

```bash
# Docker
docker compose up --build

# Podman (requires a running Podman machine and a Compose provider)
podman machine start
podman compose -f podman-compose.yml up --build
```

Web app: http://localhost:5173
API: http://localhost:8000
OpenAPI docs: http://localhost:8000/docs

## Frontend development

```bash
cd frontend
npm install
npm run dev
```

The Vite app defaults to `http://localhost:5173` and uses `VITE_API_URL` to locate the API. The default value is `http://localhost:8000/api/v1`.

## API endpoints (starter)

- `GET /health`
- `POST /api/v1/projects`
- `GET /api/v1/projects`
- `GET /api/v1/projects/{project_id}`
- `POST /api/v1/projects/{project_id}/papers`
- `GET /api/v1/projects/{project_id}/papers`
- `GET /api/v1/search/papers?q=research+topic&source=crossref&page=1&per_page=10` — provider can be `crossref`, `openalex`, `arxiv`, or `europe_pmc`
- `POST /api/v1/projects/{project_id}/papers/import` — save normalized search result; duplicate DOI returns 409
- `POST /api/v1/projects/{project_id}/notes`
- `GET /api/v1/projects/{project_id}/notes`
- `POST /api/v1/projects/{project_id}/literature/reviews` — run and persist LangGraph literature discovery
- `POST /api/v1/projects/{project_id}/research-plans` — create a versioned research protocol draft
- `POST /api/v1/projects/{project_id}/research-workflows` — enqueue durable literature discovery; requires approval of the exact protocol version
- `GET /api/v1/projects/{project_id}/research-workflows` and `GET /api/v1/projects/{project_id}/research-workflows/{workflow_id}` — inspect workflow state
- `GET /api/v1/projects/{project_id}/research-workflows/{workflow_id}/events` and `/checkpoints` — inspect lifecycle events and immutable stage checkpoints
- `GET /api/v1/projects/{project_id}/research-workflows/{workflow_id}/candidates` — inspect persisted literature candidates and screening status
- `POST /api/v1/projects/{project_id}/research-workflows/{workflow_id}/candidates/{candidate_id}/decision` — include, exclude, or mark a candidate uncertain with researcher rationale
- `POST /api/v1/projects/{project_id}/research-workflows/{workflow_id}/decision` — owner approval, change request, or rejection of the literature-discovery milestone
- `POST /api/v1/projects/{project_id}/research-workflows/{workflow_id}/cancel` and `/retry` — cancel or requeue eligible failed workflows
- `GET /api/v1/projects/{project_id}/research-plans` and `GET /api/v1/projects/{project_id}/research-plans/{plan_id}` — list and retrieve protocol versions
- `POST /api/v1/projects/{project_id}/research-plans/{plan_id}/revisions` — create a new immutable protocol version (blocked while the current version awaits approval)
- `POST /api/v1/projects/{project_id}/approvals` — request milestone approval for an exact research-plan version and SHA-256 digest
- `GET /api/v1/projects/{project_id}/approvals` — list milestone decisions
- `POST /api/v1/projects/{project_id}/approvals/{approval_id}/decision` — project-owner approval, change request, or rejection
- `GET /api/v1/projects/{project_id}/literature/reviews` — list literature workflows
- `GET /api/v1/projects/{project_id}/literature/reviews/{workflow_id}` — retrieve a saved workflow
- `POST /api/v1/projects/{project_id}/datasets/upload` — validate and register a CSV, Parquet, JSON, JSONL, or XLSX dataset
- `GET /api/v1/projects/{project_id}/datasets` — list dataset metadata and inferred schemas
- `GET /api/v1/projects/{project_id}/datasets/{dataset_id}` — retrieve dataset metadata
- `POST /api/v1/projects/{project_id}/datasets/{dataset_id}/analysis` — run descriptive EDA
- `GET /api/v1/projects/{project_id}/datasets/{dataset_id}/data-card` and `/schema-drift` — inspect dataset provenance and compare adjacent versions
- `POST /api/v1/projects/{project_id}/datasets/{dataset_id}/validation` — save integrity and leakage diagnostics
- `POST /api/v1/projects/{project_id}/datasets/{dataset_id}/splits` — create deterministic random, group-aware, or temporal split manifests
- `POST /api/v1/projects/{project_id}/literature/source-quality` and `GET .../literature/source-quality` — assess and list source metadata/update checks
- `GET /api/v1/projects/{project_id}/documents/{document_id}/evidence-candidates` — retrieve exact, unreviewed method/results/limitations passage candidates
- `POST /api/v1/projects/{project_id}/experiments` — create a predefined statistical/model experiment after exact protocol and G3 dataset/split approvals
- `POST /api/v1/projects/{project_id}/experiments/{experiment_id}/run` — execute only after G4 approval of the exact experiment hash
- `GET /api/v1/projects/{project_id}/experiments` and `/experiments/{experiment_id}/runs` — inspect experiment plans and reproducibility records
- `GET /api/v1/projects/{project_id}/datasets/{dataset_id}/analysis` — retrieve saved EDA runs
- `POST /api/v1/projects/{project_id}/manuscripts` — create a revisioned manuscript
- `GET /api/v1/projects/{project_id}/manuscripts` — list manuscripts
- `GET /api/v1/projects/{project_id}/manuscripts/{manuscript_id}` — retrieve a manuscript
- `PUT /api/v1/projects/{project_id}/manuscripts/{manuscript_id}` — save a new manuscript revision
- `GET /api/v1/projects/{project_id}/manuscripts/{manuscript_id}/integrity` — validate project paper IDs
- `POST /api/v1/projects/{project_id}/manuscripts/{manuscript_id}/export` — export DOCX, LaTeX, or PDF
- `POST /api/v1/projects/{project_id}/manuscripts/synthesize` — synthesize candidate sections from approved protocol, literature, linked evidence and completed runs
- `POST /api/v1/projects/{project_id}/manuscripts/{manuscript_id}/publication-package` — create a G5-gated ZIP with manuscript formats, BibTeX, source register, integrity report, checklist and checksums; requests G6 approval
- `POST /api/v1/projects/{project_id}/papers/upload` — store a PDF and create page-provenance chunks
- `GET /api/v1/projects/{project_id}/documents` — list uploaded document metadata
- `GET /api/v1/projects/{project_id}/documents/{document_id}/chunks` — inspect extracted chunks with page/offset provenance
- `GET /api/v1/projects/{project_id}/evidence/search?q=methods&limit=8` — bounded lexical search across project PDF chunks
- `POST /api/v1/projects/{project_id}/claims` — create a research claim or hypothesis
- `GET /api/v1/projects/{project_id}/claims` — list project claims
- `POST /api/v1/projects/{project_id}/claims/{claim_id}/evidence` — attach a source chunk and proposed relation
- `GET /api/v1/projects/{project_id}/claims/{claim_id}/evidence` — show linked passages, page provenance, and evidence counts
- `POST /api/v1/projects/{project_id}/documents/{document_id}/analysis` — optionally analyze up to 60 stored chunks; returns 503 when provider key is not configured
- `GET /api/v1/projects/{project_id}/documents/{document_id}/analysis` — list persisted candidate analyses

## Podman deployment

Install Podman Desktop (Windows/macOS), then install the `podman-compose` provider (`pip install podman-compose`) if it is not already available. On Linux, install Podman Engine and `podman-compose`. Then run:

```bash
podman machine start
podman-compose -f podman-compose.yml up --build -d
podman-compose -f podman-compose.yml ps
```

On Linux without a Podman machine, omit `podman machine start`. API liveness/readiness: `/health/live` and `/health/ready`; API docs: `http://localhost:8000/docs`; frontend: `http://localhost:5173`. Builds use `backend/Containerfile` and `frontend/Containerfile`.

## Next milestones

1. Extend Alembic migration coverage, add safe schema/data migration procedures, and validate production backup/restore and rollback operations.
2. Production proxy configuration, Redis operations, auth recovery, and security hardening.
3. pgvector embeddings, hybrid semantic retrieval, reranking, and evaluation.
4. LLM-assisted claim extraction and grounded literature synthesis with researcher-confirmed assessments.
5. Extend the initial LangGraph literature-discovery pipeline into durable workflows with checkpoints, retries, cancellation, and human approval.
6. Dataset versioning, approved statistical test plans, reproducible execution, and experiment tracking.
7. Extend manuscript editing with rich formatting, citation styles, source-to-claim support checks, and export validation.
8. Frontend E2E/accessibility tests, workflow progress UI, backups, monitoring, and deployment.

See [docs/PRD.md](docs/PRD.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/AUTONOMOUS_RESEARCH_ROADMAP.md](docs/AUTONOMOUS_RESEARCH_ROADMAP.md), and [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

ResearchOS must not fabricate sources, citations, research data, or results. AI drafts need source traceability, uncertainty labels, and researcher review.


## Scientific manuscript formats

Manuscript export and publication-package generation support versioned starting profiles for IEEE conference, ACM article, Springer Nature journal, Elsevier journal, APA 7, Vancouver biomedical, PRISMA 2020, STROBE and generic academic manuscripts. IEEE exports use the IEEEtran conference class for LaTeX and a two-column PDF layout. Select the same profile for individual exports and the submission ZIP.

Profiles provide structure and rendering defaults, not venue-specific compliance certification. Before submission, replace author/affiliation placeholders, verify the current target venue template and page limits, validate references against publisher records, complete reporting checklists and declarations, and obtain G5/G6 approvals for the exact manuscript revision.

A revised manuscript requires a new G5 findings approval because approvals are bound to the exact revision and SHA-256 content hash. The publication ZIP remains blocked until the current revision is approved.

The Podman Compose stack includes a dedicated durable workflow worker. It starts after API readiness and processes queued literature workflows; the frontend refreshes active workflow progress automatically.
