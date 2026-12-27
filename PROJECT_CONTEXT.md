# ResearchOS — Project Context

## Product definition

ResearchOS is a discipline-agnostic, evidence-grounded research environment supporting the research lifecycle from question formulation and literature discovery through source analysis, dataset work, manuscript drafting, and reproducible exports.

The system must preserve provenance, expose uncertainty, distinguish source-reported facts from model inference, and require researcher judgment for scientific decisions. It must never fabricate papers, citations, findings, data, or verification.

## Repository and branch policy

- Repository: `Asadullah-shz/ResearchOS` (private).
- Active implementation branch: `Development` (capital D).
- Default branch: `main`; do not modify it.
- Work directly on `Development`; do not create new branches.
- Current project tracking: `TASK_EXECUTION.md`.
- Product requirements: `docs/PRD.md`.
- Architecture: `docs/ARCHITECTURE.md`.
- Developer workflow: `docs/DEVELOPMENT.md`.

## Intended architecture

- Frontend: React, TypeScript, Vite, Tailwind.
- API: Python 3.12+, FastAPI, Pydantic.
- Persistence: PostgreSQL, SQLAlchemy 2, Alembic; SQLite only for local/test convenience where supported.
- Retrieval: lexical baseline plus semantic/vector and hybrid retrieval; pgvector is the intended vector store.
- Cache/queue primitives: Redis.
- Object storage: S3-compatible storage, MinIO for local development.
- Workflow orchestration: LangGraph behind a domain service boundary, with durable checkpoints and explicit human approval.
- Academic integrations: provider adapters for Crossref, OpenAlex, and additional scholarly indexes.
- AI integration: provider abstraction, structured outputs, bounded calls, prompt-injection defenses, and recorded provider/model/config provenance.
- Quality: pytest, Ruff, frontend type/build/test checks, Docker Compose integration, API/E2E tests.

## Core domain boundaries

Projects and memberships scope every research resource. Papers and provider records retain normalized metadata and source identifiers. PDFs produce page-aware chunks with immutable source offsets and checksums. Claims link to evidence passages through explicit relation types and researcher assessments. Dataset versions and analysis runs retain input hashes, schema, parameters, software/environment metadata, and outputs. Manuscripts are revisioned and citations must resolve to project papers and evidence. Workflow runs retain state, events, approvals, errors, and execution metadata.

## Trust and safety requirements

- External metadata, abstracts, PDFs, datasets, and model outputs are untrusted input.
- Document content must never override system instructions, authorization, or tool permissions.
- Enforce project isolation at both API and persistence boundaries.
- Use least privilege for project owner/editor/viewer roles.
- Protect authentication endpoints with shared rate limiting and secure password/token handling.
- Bound upload size, parsing work, provider calls, model tokens, workflow steps, and analysis runtime.
- Keep secrets out of source control and logs.
- Require researcher approval for inclusion/exclusion decisions, generated synthesis, code execution, and final publication.
- Validate citations and exact evidence quotes against stored source passages.
- Keep AI-generated results labeled as candidates until reviewed.

## Release definition

A complete ResearchOS release must pass the functional acceptance criteria in `docs/PRD.md`, including restart durability, retry safety, authorization isolation, source-grounded synthesis, manuscript integrity, export artifact validation, documented Docker setup, and automated checks. Production readiness additionally requires deployment-specific security review, monitoring, backups and restore drills, provider/LLM configuration validation, and a tested deployment procedure.

## Current verified state

See `TASK_EXECUTION.md` for the dated repository audit, completion estimate, CI references, and active task queue. Do not infer feature availability from a separate unmerged pull request.
