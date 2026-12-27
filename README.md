<div align="center">

# ResearchOS

### An evidence-grounded workspace for reproducible research

Plan research, discover academic literature, inspect source evidence, prepare datasets, run analyses, and create structured academic manuscripts in one workspace.

[Architecture](docs/ARCHITECTURE.md) · [Product requirements](docs/PRD.md) · [Research workflow](docs/assets/researchos-workflow.svg) · [Sample PDFs](docs/examples/README.md)

</div>

---

## What is ResearchOS?

ResearchOS is a discipline-agnostic research environment for students, independent researchers, literature reviewers, and computational researchers. It connects research plans, academic sources, datasets, experiment configurations, results, citations, and manuscript revisions in a single project workspace.

ResearchOS is designed around four principles:

- **Traceability:** connect research claims to source passages, documents, pages, datasets, and experiment runs.
- **Reproducibility:** preserve dataset fingerprints, configuration hashes, random seeds, package versions, and execution metadata.
- **Scientific integrity:** expose uncertainty, missing evidence, limitations, and unreviewed content. Never fabricate sources, datasets, experiments, or findings.
- **Researcher control:** keep consequential research decisions reviewable and auditable.

## Research workflow

![ResearchOS end-to-end research workflow](docs/assets/researchos-workflow.svg)

1. **Plan** — define the research question, objectives, hypotheses, scope, methods, and protocol.
2. **Discover** — search academic metadata providers, screen candidate papers, ingest PDFs, and extract page-aware evidence.
3. **Prepare data** — ingest datasets, inspect schemas, profile data quality, preserve lineage, and validate data splits.
4. **Analyze** — run supported statistical tests and machine-learning baselines with reproducibility metadata.
5. **Synthesize** — prepare a revisioned manuscript using research plans, literature records, evidence, and experiment outputs.
6. **Export** — generate DOCX, LaTeX, and PDF manuscripts using academic style profiles.
7. **Review** — inspect citations, evidence support, statistical interpretation, limitations, and publication files.

## Core capabilities

- Research projects, versioned protocols, hypotheses, and workflow tracking.
- Academic metadata search and literature discovery through Crossref, OpenAlex, arXiv, and Europe PMC.
- PDF ingestion, page-aware text extraction, evidence search, and claim-to-evidence relationships.
- Dataset ingestion for CSV, Parquet, JSON, JSONL, and XLSX, with schema inspection and data-quality diagnostics.
- Exploratory data analysis, deterministic data splits, and leakage diagnostics.
- Supported statistical tests and Random Forest classification/regression baselines.
- Experiment records with dataset/configuration hashes, seeds, software versions, metrics, and warnings.
- Revisioned manuscript editing, citation checks, and DOCX, LaTeX, and PDF exports.
- Academic style profiles including IEEE conference, ACM, Springer Nature, Elsevier, APA 7, Vancouver, PRISMA 2020, and STROBE.

## Manuscript format examples

The repository includes sample manuscript previews in two widely used academic formats:

| Style | PDF preview | Layout |
|---|---|---|
| IEEE conference | [Open IEEE PDF](docs/examples/ieee_researchos-manuscript-v1.pdf) | Two-column conference layout |
| APA 7 | [Open APA 7 PDF](docs/examples/apa7_researchos-manuscript-v1.pdf) | APA-style manuscript layout |

Both examples demonstrate formatting using the sample study, **“Physicochemical Predictors of White Wine Quality.”** They are demonstration artifacts, not publication-ready scientific papers. Review their limitations and placeholder sections before interpreting the content.

See [the example artifact notes](docs/examples/README.md).

## Getting started

### Prerequisites

- Python 3.12+
- Node.js 22+
- Docker Engine/Desktop or Podman with a Compose provider
- Git

### Start with Docker Compose

From the repository root:

```bash
docker compose up --build
```

Services:

- Frontend: http://localhost:5173
- API: http://localhost:8000
- Interactive API documentation: http://localhost:8000/docs
- Health check: http://localhost:8000/health

### Run the frontend separately

```bash
cd frontend
npm install
npm run dev
```

### Run the backend separately

```bash
cd backend
python -m venv .venv

# Windows PowerShell
.venv\\Scripts\\Activate.ps1

# macOS / Linux
source .venv/bin/activate

pip install -e ".[dev]"
uvicorn app.main:app --reload
```

Configure environment values using the root `.env.example`. Never commit credentials, tokens, private papers, or private datasets.

## Research integrity

ResearchOS supports research work; it does not replace domain expertise, statistical review, ethics approval, peer review, or author responsibility.

- Distinguish bibliographic metadata and abstracts from inspected full-text evidence.
- Treat model-generated claims and evidence links as candidates until reviewed.
- Preserve dataset, source, experiment, and manuscript provenance.
- Report null, negative, and inconclusive results honestly.
- Document assumptions, limitations, uncertainty, and threats to validity.
- Verify citations against authoritative publisher or registry records.
- The researcher remains responsible for authorship, ethics, disclosure, licensing, and external submission.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Product requirements](docs/PRD.md)
- [Development guide, implementation status, and engineering notes](docs/DEVELOPMENT.md)
- [Autonomous research roadmap](docs/AUTONOMOUS_RESEARCH_ROADMAP.md)
- [Example manuscript artifacts](docs/examples/README.md)
