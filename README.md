# ResearchOS

An evidence-grounded AI research workspace. ResearchOS aims to help researchers manage projects, discover and analyze literature, track claims and evidence, work with datasets, and draft exportable manuscripts.

> **Status: early backend scaffold.** This branch contains basic project/paper/note APIs and PDF text extraction. It is not yet a complete research product or production-ready.

## Current backend features

- FastAPI service with health endpoint and OpenAPI docs.
- SQLite persistence for research projects, paper metadata, and project notes.
- Project create/list/get foundation.
- Paper metadata create/list with DOI uniqueness per project.
- Notes create/list.
- PDF upload with size/type checks and basic PyMuPDF text extraction preview.
- Dockerfile and Docker Compose API service.
- Starter API tests.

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
- `POST /api/v1/projects/{project_id}/notes`
- `GET /api/v1/projects/{project_id}/notes`
- `POST /api/v1/projects/{project_id}/papers/upload`

## Next milestones

1. Authentication, project membership/RBAC, and rate limiting.
2. PostgreSQL + Alembic schema and production persistence.
3. Academic provider adapters, search, normalization, and deduplication.
4. PDF storage records, page-aware chunking, source provenance, and retrieval.
5. Evidence extraction, claim mapping, grounded literature review workflow.
6. LLM provider abstraction and durable LangGraph checkpoints.
7. Dataset import/validation and bounded approved analysis.
8. Manuscript editing, citation checks, DOCX/LaTeX/PDF export.
9. React/TypeScript frontend, CI, evaluation, security review, backups, monitoring.

See [docs/PRD.md](docs/PRD.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), and [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

ResearchOS must not fabricate sources, citations, research data, or results. AI drafts need source traceability, uncertainty labels, and researcher review.
