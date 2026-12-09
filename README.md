# ResearchOS

ResearchOS is an evidence-grounded AI research workspace for managing research projects, discovering and analyzing academic literature, organizing claims and evidence, conducting reproducible data analysis, and drafting exportable manuscripts.

> **Status:** Initial engineering scaffold. Features are not considered complete until implemented and verified by tests.

## Product principles

- Trace substantive research claims to source evidence or explicitly label them as inference.
- Never fabricate papers, DOIs, citations, datasets, or experimental results.
- Keep researchers in control of screening, methodology, analysis execution, and manuscript approval.
- Persist workflow state so long-running jobs can recover and resume.
- Treat papers, uploaded documents, and retrieved content as untrusted input.
- Make exports reproducible from versioned project and manuscript data.

## Planned capabilities

1. Research project, question, hypothesis, and method management.
2. Multi-provider academic discovery, normalized metadata, deduplication, and paper library.
3. PDF parsing, section/chunk extraction, and page-level provenance.
4. Literature synthesis, evidence extraction, contradiction/gap tracking, and citation verification.
5. Research-method planning and dataset/experiment management with reproducible analysis.
6. Claim and evidence traceability across papers, findings, and manuscript sections.
7. Stateful LangGraph orchestration with checkpoints, retries, approvals, and run logs.
8. Manuscript editing and DOCX, LaTeX, and PDF export.
9. Authentication, project authorization, audit trails, and Docker deployment.

## Target architecture

- **Frontend:** React, TypeScript, Vite, Tailwind CSS.
- **API:** Python, FastAPI, Pydantic.
- **Workflow orchestration:** LangGraph behind a service boundary.
- **Persistence:** PostgreSQL + pgvector; Redis; S3-compatible object storage.
- **Processing:** PyMuPDF, pandas/scientific Python, python-docx, configurable LaTeX engine.
- **Deployment:** Docker Compose, environment-based configuration, health checks, and automated tests.

See [`docs/PRD.md`](docs/PRD.md), [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), and [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md).

## Quick start

Runnable services and the development setup are being added incrementally. Do not consider this repository production-ready until documented setup, migrations, tests, security review, and deployment checks pass.

## Research integrity

AI-generated text is a draft, not verified scholarship. ResearchOS must expose source provenance, mark uncertain/unverified statements, require human approval for consequential research decisions, and distinguish source-reported findings from model-generated interpretation.

## License

MIT. See [`LICENSE`](LICENSE).
