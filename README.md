<div align="center">

# ResearchOS

### An evidence-grounded workspace for reproducible research

Plan research, discover literature, inspect source evidence, validate datasets, run approved analyses, and prepare structured academic manuscripts from one project workspace.

[Architecture](docs/ARCHITECTURE.md) · [Product requirements](docs/PRD.md) · [Autonomous research roadmap](docs/AUTONOMOUS_RESEARCH_ROADMAP.md) · [Development guide](docs/DEVELOPMENT.md)

</div>

---

> **Project status: active development / research MVP.** ResearchOS already supports a working researcher workspace across planning, literature discovery, evidence ingestion, dataset stewardship, approved CPU analyses, manuscript editing, and DOCX/LaTeX/PDF exports. The complete autonomous research lifecycle, stronger semantic evidence retrieval, full publication QA, and production operations are still being developed. Generated AI content remains a candidate until the required evidence and researcher reviews are complete.

## What is ResearchOS?

ResearchOS is a discipline-agnostic research environment designed to support the research lifecycle from the first research question to a reproducible manuscript package.

It is intended for students, independent researchers, literature reviewers, and computational researchers who need to keep research plans, academic sources, datasets, experiment configurations, results, citations, and manuscript revisions connected.

Instead of treating AI-generated prose as verified scholarship, ResearchOS emphasizes:

- **Traceability:** connect research claims to source passages, documents, pages, datasets, and experiment runs.
- **Reproducibility:** preserve dataset fingerprints, configuration hashes, random seeds, package versions, and execution metadata.
- **Researcher control:** use milestone approvals for consequential decisions rather than silently allowing an agent to change research direction.
- **Scientific integrity:** expose uncertainty, missing evidence, limitations, and unreviewed content. Never fabricate sources, datasets, experiments, or findings.
- **Publication workflows:** maintain revisioned manuscripts and export to common academic document formats.

## Research lifecycle

The intended workflow connects the stages below. The current implementation covers meaningful vertical slices of this lifecycle; see [implementation status](#implementation-status) for what is and is not complete.

![ResearchOS end-to-end research workflow](docs/assets/researchos-workflow.svg)

1. **Plan:** define a research question, objectives, hypotheses, scope, methods, and a versioned protocol.
2. **Discover:** search academic metadata providers, deduplicate candidate papers, screen sources, ingest PDFs, and extract page-aware evidence passages.
3. **Prepare data:** ingest supported datasets, inspect schemas, profile data quality, preserve dataset lineage, validate leakage risks, and create deterministic splits.
4. **Run analyses:** create approved statistical/model experiment plans and execute bounded CPU analyses with reproducibility metadata.
5. **Synthesize:** create a revisioned manuscript draft from the protocol, linked evidence, literature records, and completed experiment outputs.
6. **Prepare publication files:** export DOCX, LaTeX, and PDF using supported academic style profiles.
7. **Review:** inspect evidence support, citations, statistical interpretation, limitations, formatting, and final artifacts before any external submission.

### Researcher approval gates

The product target is **fully autonomous research execution**: after the researcher supplies a topic, question, dataset, or source materials, ResearchOS should independently select a defensible direction, discover and inspect literature, design methods, prepare data, run and iterate bounded experiments, validate results, synthesize evidence, and prepare the manuscript and publication package. The intended researcher approval point is the **completed final submission package**, not routine intermediate stages.

Autonomy does not authorize fabricated evidence, unsupported claims, unlicensed data use, or bypassing ethics, consent, privacy, institutional, or legal requirements. The system must stop and explain blockers when required evidence, permissions, or execution budgets are unavailable. Final approval is bound to the exact package version and content hash. ResearchOS does not submit papers to journals or conferences on the researcher's behalf.

**Implementation note:** this is the product target, not a claim that every stage is already fully autonomous. Existing approval-gated workflows and worker coverage are still being migrated and tested; see the [autonomous research roadmap](docs/AUTONOMOUS_RESEARCH_ROADMAP.md).

## Features implemented

### Research planning and workflow orchestration
- Authenticated accounts, project creation, project membership roles, and project-scoped records.
- Versioned research protocols with objectives, hypotheses, immutable revisions, SHA-256 content hashes, and owner-only approval decisions.
- Durable workflow queue with worker leases, append-only lifecycle events, immutable stage checkpoints, bounded retries, cancellation, and manual retry.
- Literature candidate screening with include, exclude, and uncertain decisions, rationale, and audit history.

### Academic literature and evidence
- Academic search adapters for Crossref, OpenAlex, arXiv, and Europe PMC.
- Normalized bibliographic records, DOI/title deduplication, bounded provider requests, and persisted project literature candidates.
- Source metadata completeness and available Crossref correction/retraction relationship checks.
- PDF ingestion with validation, SHA-256 duplicate protection, PyMuPDF extraction, page-aware chunks, and source offsets.
- Project-scoped lexical evidence search with source filename, page, excerpt, and provenance.
- Research claims and hypotheses with candidate evidence relations: supports, contradicts, qualifies, and mentions.
- Optional OpenAI-compatible structured PDF analysis when an LLM provider key is configured. Model-generated analysis remains unreviewed candidate content; it is not source verification.

### Dataset stewardship and analysis
- Dataset ingestion: CSV, Parquet, JSON, JSONL, and XLSX.
- File validation, upload bounds, duplicate protection, schema inference, source/license metadata, SHA-256 fingerprints, and immutable dataset version lineage.
- Exploratory data analysis with descriptive statistics and categorical summaries.
- Data-quality diagnostics for missingness, duplicate rows, constant/high-cardinality columns, schema drift, and possible identifiers.
- Deterministic random, stratified, group-aware, and temporal split manifests.
- Target-feature leakage checks and cross-partition duplicate-feature diagnostics.
- Approval-gated CPU experiment plans for Welch and paired t-tests, Mann–Whitney U, Pearson/Spearman correlation, chi-square, and Random Forest classification/regression baselines.
- Reproducibility records containing dataset/configuration hashes, random seed, Python/package versions, metrics, and warnings.
- Confidence intervals and multiple-comparison controls for supported statistical tests.

### Manuscript PDF previews

The sample manuscript is available in two common academic layouts. Open the PDF to inspect the actual page layout, typography, columns, headings, tables, and references.

| Style | Preview | Layout |
|---|---|---|
| IEEE conference | [Open IEEE PDF](docs/examples/ieee_researchos-manuscript-v1.pdf) | Two-column conference format |
| APA 7 | [Open APA 7 PDF](docs/examples/apa7_researchos-manuscript-v1.pdf) | APA-style manuscript layout |

These are generated ResearchOS demonstration artifacts for the same sample study, **“Physicochemical Predictors of White Wine Quality.”** They are formatting demonstrations, not publication-ready scientific papers. The sample itself contains preliminary baseline results, metadata-only literature records, and researcher-review placeholders. Check the manuscript's limitations and review-status sections before interpreting it.

[Example artifact directory](docs/examples/README.md)

### Manuscripts and publication exports
- Revisioned manuscript documents with optimistic concurrency protection.
- Manuscript synthesis candidates based on saved protocol, literature records, linked evidence, and completed experiment runs.
- Citation references validated against project paper records.
- Export formats: DOCX, LaTeX, and PDF.
- Publication style profiles include IEEE conference, ACM article, Springer Nature journal, Elsevier journal, APA 7, Vancouver, PRISMA 2020, STROBE, and generic academic formats.
- IEEE export uses an IEEE conference-oriented two-column layout and IEEEtran LaTeX class.
- Publication-package generation includes manuscript formats, bibliography/source register, integrity report, checklist, and checksums, with approval gates.

**Formatting profiles are starting points, not venue-compliance certification.** Authors must verify the target publisher's latest template, page limits, reference metadata, declarations, and submission requirements.

## Sample E2E research run

A browser-driven E2E run exercised a white-wine-quality research project using the UCI White Wine Quality dataset. It is included as an implementation test example, not as a peer-reviewed study or a validated scientific conclusion.

![ResearchOS sample experiment metrics](docs/assets/e2e-sample-metrics.svg)

| E2E stage | Recorded status |
|---|---|
| Registration and login | PASS |
| Project creation | PASS |
| Protocol approval | PASS |
| Literature discovery and saving | PASS |
| PDF ingestion and claim/evidence linking | PASS |
| Dataset ingestion, EDA, and integrity checks | PASS |
| Random Forest and Pearson experiments | PASS |
| Durable workflow queue check | PASS |
| Manuscript synthesis and publication package | WARN / PARTIAL |

Recorded experiment snapshot:

| Experiment | Recorded output |
|---|---:|
| Random Forest test R² | 0.4698 |
| Random Forest test MAE | 0.4755 |
| Random Forest test RMSE | 0.6454 |
| Alcohol vs. quality Pearson r | 0.4356 |
| Pearson 95% confidence interval | [0.4126, 0.4580] |
| Pearson sample size | 4,898 |

The E2E report recorded successful DOCX, LaTeX, and PDF exports. Manuscript synthesis explicitly warned that the result was a candidate synthesis: bibliographic metadata and abstracts were not verified passage-level evidence, and researcher interpretation was still required. The publication ZIP request was blocked because G5 findings approval for the exact manuscript revision was missing; the browser test also timed out while waiting for the download event.

Do not interpret these metrics as evidence of state-of-the-art performance. The Random Forest is a baseline, not a tuned or externally validated model. Correlation does not establish causation.

### Example artifacts

The `docs/examples/` directory documents the expected locations for the original generated artifacts:

- Generated manuscript PDF: `docs/examples/researchos-manuscript-v1.pdf`
- Sanitized E2E JSON report: `docs/examples/e2e-report.json`

The exact PDF binary and JSON report are not included in this commit. Add the original PDF and a sanitized JSON report at those paths to make the links available. See [example artifact instructions](docs/examples/README.md). Do not commit credentials, tokens, private local paths, user data, or private datasets.

## System architecture

ResearchOS is organized as a React researcher workspace, a FastAPI application, domain services, academic-provider adapters, bounded analysis services, and durable workflow orchestration.

```text
┌───────────────────────────────────────────────────────┐
│             React + TypeScript Research UI            │
│ Projects · Literature · Evidence · Data · Manuscripts │
└───────────────────────────┬───────────────────────────┘
                            │ HTTP / JSON
┌───────────────────────────▼───────────────────────────┐
│                  FastAPI application                  │
│ Authentication · Project RBAC · API validation        │
└───────────────────────────┬───────────────────────────┘
                            │
┌───────────────────────────▼───────────────────────────┐
│                   Domain services                     │
│ Planning · Literature · Evidence · Dataset · Analysis │
│ Experiments · Manuscripts · Publication exports       │
└──────────────┬────────────────────────┬───────────────┘
               │                        │
┌──────────────▼──────────┐  ┌──────────▼───────────────┐
│ Academic provider       │  │ Durable workflow worker  │
│ adapters + optional LLM │  │ checkpoints · retries   │
│ Crossref/OpenAlex/etc.  │  │ cancellation · approvals│
└─────────────────────────┘  └──────────────────────────┘
               │                        │
┌──────────────▼────────────────────────▼───────────────┐
│ PostgreSQL · SQLite (local/test) · Redis · file store │
│ Migrations · provenance · experiment records · audit  │
└───────────────────────────────────────────────────────┘
```

### Technology stack

| Layer | Technologies |
|---|---|
| Frontend | React 18, TypeScript, Vite |
| Backend/API | Python 3.12+, FastAPI, Pydantic |
| Workflow orchestration | LangGraph, durable worker and checkpoint store |
| Persistence | PostgreSQL, SQLAlchemy 2, Alembic; SQLite for local/test use |
| Queue/rate limiting | Redis |
| Academic integrations | Crossref, OpenAlex, arXiv, Europe PMC |
| PDF and evidence processing | PyMuPDF, page-aware chunking, SHA-256 provenance |
| Data and ML | PyArrow, SciPy, scikit-learn, bounded Python analysis |
| Document generation | python-docx, ReportLab, LaTeX/IEEEtran |
| Runtime and CI | Docker Compose, Podman Compose, GitHub Actions |

The repository architecture and product requirements are documented in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/PRD.md](docs/PRD.md).

## Implementation status

ResearchOS is an active MVP, not a finished autonomous scientist or a production-certified publication platform.

| Area | Current state |
|---|---|
| Authentication and project workspace | Implemented |
| Academic metadata discovery and candidate screening | Implemented initial provider workflows |
| PDF ingestion and page-aware evidence | Implemented; retrieval is lexical |
| Research claims and evidence relations | Implemented with researcher assessment required |
| Dataset ingestion, lineage, EDA, quality checks, and splits | Implemented initial workflows |
| Approval-gated statistical and ML baselines | Implemented bounded CPU methods |
| Durable literature workflow | Implemented initial worker/checkpoint lifecycle |
| Manuscript revisions and DOCX/LaTeX/PDF export | Implemented initial workflow |
| Manuscript synthesis | Candidate synthesis; evidence review and researcher interpretation required |
| Publication package | Implemented with G5/G6 approval requirements; E2E attempt not completed |
| Semantic/hybrid retrieval and evaluated reranking | Not yet complete |
| Full multi-agent autonomous research across all disciplines | Roadmap / not complete |
| Production security, backups, monitoring, and deployment hardening | Not complete |

For the detailed milestone plan and acceptance criteria, see [docs/AUTONOMOUS_RESEARCH_ROADMAP.md](docs/AUTONOMOUS_RESEARCH_ROADMAP.md). For task history, see [TASK_EXECUTION.md](TASK_EXECUTION.md) and [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md).

## Getting started

### Prerequisites

- Python 3.12+
- Node.js 22+
- Docker Engine/Desktop or Podman with a Compose provider
- Git

### Run the full stack with Docker Compose

From the repository root:

```bash
docker compose up --build
```

Services:

- Frontend: http://localhost:5173
- API: http://localhost:8000
- OpenAPI docs: http://localhost:8000/docs
- Health: http://localhost:8000/health

The Compose stack provisions the web app, API, PostgreSQL, Redis, and the workflow worker. Default Compose credentials are for local development only.

### Run the backend locally

```bash
cd backend
python -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

pip install -e ".[dev]"
docker compose -f ../docker-compose.yml up -d redis
uvicorn app.main:app --reload
```

When running from `backend/`, copy the root `.env.example` to `backend/.env` and configure the required values. Never commit secrets.

### Run the frontend locally

```bash
cd frontend
npm install
npm run dev
```

The Vite app defaults to http://localhost:5173 and uses `VITE_API_URL` to locate the API. The default API base is `http://localhost:8000/api/v1`.

### Run with Podman

```bash
podman machine start
podman compose -f podman-compose.yml up --build -d
podman compose -f podman-compose.yml ps
```

On Linux without a Podman machine, omit the first command. Install a Compose provider if your Podman installation does not include one.

### Run the workflow worker separately

For a local backend process where the worker is not started by Compose:

```bash
cd backend
python -m app.workflow_worker --poll-seconds 5
```

## API overview

The API is versioned under `/api/v1`. Interactive endpoint schemas are available at `/docs` when the service is running.

Major endpoint groups include:

- **Projects and identity:** registration, login, project creation, membership, and project-scoped access.
- **Literature:** provider search, import, discovery workflows, candidate screening, and source-quality checks.
- **Documents and evidence:** PDF upload, extracted chunks, evidence search, research claims, and claim-evidence links.
- **Research planning:** protocol versions, milestone approval requests, approval decisions, and workflow status/events/checkpoints.
- **Datasets:** upload, list/detail, EDA, data cards, schema drift, validation, and deterministic split manifests.
- **Experiments:** approved experiment creation, execution, result history, and reproducibility records.
- **Manuscripts:** create, revise, integrity checks, synthesis, DOCX/LaTeX/PDF export, and publication-package requests.

## Development and quality checks

Backend checks:

```bash
cd backend
pytest -q
ruff check app tests
```

Frontend production build:

```bash
cd frontend
npm ci
npm run build
```

GitHub Actions runs the repository CI workflow on pushes and pull requests. Treat CI as the verification gate; do not mark a change as passing until the relevant workflow run has completed successfully.

## Repository structure

```text
ResearchOS/
├── backend/
│   ├── app/                 # API, services, workflows, data and export logic
│   ├── migrations/          # Alembic schema migrations
│   └── tests/               # Backend unit and integration tests
├── frontend/                # React + TypeScript + Vite application
├── docs/
│   ├── assets/              # README diagrams and sample metric visuals
│   ├── examples/             # Locations and notes for E2E artifacts
│   ├── ARCHITECTURE.md
│   ├── PRD.md
│   └── AUTONOMOUS_RESEARCH_ROADMAP.md
├── .github/workflows/       # CI automation
├── docker-compose.yml
├── podman-compose.yml
├── PROJECT_CONTEXT.md
├── TASK_EXECUTION.md
└── README.md
```

## Research integrity and responsible use

ResearchOS is a research-support system. It does not replace domain expertise, statistical review, ethics approval, peer review, or author responsibility.

- Never invent sources, DOI records, datasets, observations, model runs, or findings.
- Distinguish metadata and abstracts from inspected full-text evidence.
- Treat model-generated claims and evidence links as candidates until reviewed.
- Preserve dataset, source, experiment, and manuscript provenance.
- Report null, negative, and inconclusive results honestly.
- Document assumptions, limitations, uncertainty, and threats to validity.
- Verify all citations against authoritative publisher or registry records.
- Obtain the required researcher approvals before treating a manuscript or package as final.
- The researcher is responsible for authorship, ethics, disclosure, licensing, and external submission.

## Roadmap

The next development priorities include:

1. Strengthen source-to-claim verification and semantic/hybrid retrieval evaluation.
2. Complete dataset, experiment, findings, manuscript, and publication milestone workflows.
3. Improve manuscript synthesis so every substantive claim is mapped to inspected evidence or actual experiment outputs.
4. Expand experimental methods, uncertainty estimates, statistical validation, and isolated execution.
5. Improve export fidelity, document rendering, and automated PDF/DOCX/LaTeX QA.
6. Complete frontend E2E/accessibility coverage and workflow progress visibility.
7. Complete production security review, backups, monitoring, deployment configuration, and operational runbooks.

## Contributing

Development currently happens on the existing `Development` branch. Keep `main` untouched unless a maintainer explicitly requests a release or merge. Read [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md), `PROJECT_CONTEXT.md`, and `TASK_EXECUTION.md` before making substantial changes.

## License

See [LICENSE](LICENSE).

---

<div align="center">

**ResearchOS — make research traceable, reproducible, and reviewable.**

</div>
