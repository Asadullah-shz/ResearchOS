# ResearchOS

An evidence-grounded AI research workspace. ResearchOS aims to help researchers manage projects, discover and analyze literature, track claims and evidence, work with datasets, and draft exportable manuscripts.

> **Status: early backend scaffold.** This branch contains project/paper/note APIs, academic metadata search/import, and basic PDF text extraction. It is not yet a complete research product or production-ready.

## Current backend features

- FastAPI service with health endpoint and OpenAPI docs.
- SQLite persistence for research projects, paper metadata, and project notes.
- Project create/list/get foundation.
- Paper metadata create/list with DOI uniqueness per project.
- Crossref and OpenAlex search adapters with normalized paper metadata.
- Academic search endpoint with query validation, bounded page size, and provider request timeout.
- Import search results into a project with duplicate DOI protection.
- Notes create/list.
- PDF upload with size/type checks and basic PyMuPDF text extraction preview.
- Dockerfile and Docker Compose API service.
- Starter API and mocked provider adapter tests.

## Run locally

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -e '.[dev]'
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs or check http://localhost:8000/health.

Copy the root `.env.example` to `.env` for configuration. Never commit secrets, private PDFs, or research datasets.

## Run with Docker

```bash
docker compose up --build
```

API: http://localhost:8000
OpenAPI docs: http://localhost:8000/docs

## API endpoints (starter)

- `GET /health`
- `POST /api/v1/projects`
- `GET /api/v1/projects`
- `GET /api/v1/projects/{project_id}`
- `POST /api/v1/projects/{project_id}/papers`
- `GET /api/v1/projects/{project_id}/papers`
- `GET /api/v1/search/papers?q=research+topic&source=crossref&page=1&per_page=10` — provider can be `crossref` or `openalex`
- `POST /api/v1/projects/{project_id}/papers/import` — save normalized search result; duplicate DOI returns 409
- `POST /api/v1/projects/{project_id}/notes`
- `GET /api/v1/projects/{project_id}/notes`
- `POST /api/v1/projects/{project_id}/papers/upload`

## Next milestones

1. Authentication, project membership/RBAC, and rate limiting.
2. PostgreSQL + Alembic schema and production persistence.
3. PDF storage records, page-aware chunking, source provenance, and retrieval.
4. Evidence extraction, claim mapping, grounded literature review workflow.
5. LLM provider abstraction and durable LangGraph checkpoints.
6. Dataset import/validation and bounded approved analysis.
7. Manuscript editing, citation checks, DOCX/LaTeX/PDF export.
8. React/TypeScript frontend, CI, evaluation, security review, backups, monitoring.

See [docs/PRD.md](docs/PRD.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), and [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

ResearchOS must not fabricate sources, citations, research data, or results. AI drafts need source traceability, uncertainty labels, and researcher review.
