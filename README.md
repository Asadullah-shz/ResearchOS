<div align="center">

# ResearchOS

### An evidence-grounded workspace for reproducible research

Plan research, discover academic literature, inspect source evidence, prepare datasets, run analyses, and create structured academic manuscripts in one workspace.

[Research workflow](docs/assets/researchos-workflow.svg) · [Architecture](docs/ARCHITECTURE.md) · [Sample manuscripts](docs/examples/README.md) · [Get started](docs/GETTING_STARTED.md)

</div>

---


## What is ResearchOS?

ResearchOS is a discipline-agnostic research environment for students, independent researchers, literature reviewers, and computational researchers. It connects research plans, academic sources, datasets, experiment configurations, results, citations, and manuscript revisions in a single project workspace.

ResearchOS is designed around four principles:

- **Traceability:** connect research claims to source passages, documents, pages, datasets, and experiment runs.
- **Reproducibility:** preserve dataset fingerprints, configuration hashes, random seeds, package versions, and execution metadata.
- **Scientific integrity:** expose uncertainty, missing evidence, limitations, and unreviewed content. Never fabricate sources, datasets, experiments, or findings.
- **Researcher control:** keep consequential research decisions reviewable and auditable.


## One of the Research Paper
*Click any page below to open the full generated IEEE PDF manuscript.*

| Page 1 | Page 2 |
| :---: | :---: |
| [![Page 1](docs/assets/white-wine-paper-page-1.png)](docs/assets/Physicochemical_Predictors_White_Wine_Quality_IEEE-1.pdf) | [![Page 2](docs/assets/white-wine-paper-page-2.png)](docs/assets/Physicochemical_Predictors_White_Wine_Quality_IEEE-1.pdf) |

<details>
<summary><b>View remaining pages (Pages 3–4)</b></summary>

| Page 3 | Page 4 |
| :---: | :---: |
| [![Page 3](docs/assets/white-wine-paper-page-3.png)](docs/assets/Physicochemical_Predictors_White_Wine_Quality_IEEE-1.pdf) | [![Page 4](docs/assets/white-wine-paper-page-4.png)](docs/assets/Physicochemical_Predictors_White_Wine_Quality_IEEE-1.pdf) |

</details>


## Research workflow

![ResearchOS end-to-end research workflow](docs/assets/researchos-workflow.svg)

1. **Plan** — define the research question, objectives, hypotheses, scope, methods, and protocol.
2. **Discover** — search academic metadata providers, screen candidate papers, ingest PDFs, and extract page-aware evidence.
3. **Prepare data** — ingest datasets, inspect schemas, profile data quality, preserve lineage, and validate data splits.
4. **Analyze** — run supported statistical tests and machine-learning baselines with reproducibility metadata.
5. **Synthesize** — prepare a revisioned manuscript using research plans, literature records, evidence, and experiment outputs.
6. **Export** — generate DOCX, LaTeX, and PDF manuscripts using academic style profiles.
7. **Review** — inspect citations, evidence support, statistical interpretation, limitations, and publication files.

## Results and metrics

The following figures come from a recorded browser-driven end-to-end test using the UCI White Wine Quality dataset. They demonstrate that ResearchOS can execute selected analysis workflows and record their outputs. They are **test-run results, not state-of-the-art claims or independently validated scientific findings**.

### Recorded experiment results

| Experiment | Metric | Recorded result |
|---|---|---:|
| Random Forest baseline | Test R² | **0.4698** |
| Random Forest baseline | Test MAE | **0.4755** |
| Random Forest baseline | Test RMSE | **0.6454** |
| Alcohol vs. quality | Pearson correlation (r) | **0.4356** |
| Alcohol vs. quality | 95% confidence interval | **[0.4126, 0.4580]** |
| Alcohol vs. quality | Sample size (n) | **4,898** |

### Results

![Result](docs/assets/researchos-white-wine-results-live.svg)


### Manuscript integrity report
![Integrity Report](docs/assets/researchos-manuscript-integrity.svg)



The Random Forest is a baseline, not a tuned or externally validated model. The correlation is an association and does not establish causation.

### End-to-end workflow evidence

The recorded run completed registration and login, project creation, protocol approval, literature discovery, PDF ingestion, claim/evidence linking, dataset ingestion, exploratory data analysis, integrity checks, Random Forest and Pearson experiments, and a durable workflow queue check.

DOCX, LaTeX, and PDF export artifacts were recorded. Manuscript synthesis and publication-package completion were **partial**: synthesis retained warnings about unverified passage-level evidence and the need for researcher interpretation. The publication ZIP was blocked because approval for the exact manuscript revision was missing; the browser test also timed out while waiting for the download event.

These results describe one test scenario. They do not establish full autonomous research capability, publication readiness, or production reliability.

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

- [Getting started: installation, configuration, and run commands](docs/GETTING_STARTED.md)
- [Technical development guide and implementation status](docs/DEVELOPMENT.md)
- [Product requirements](docs/PRD.md)
- [System architecture](docs/ARCHITECTURE.md)
- [Autonomous research roadmap](docs/AUTONOMOUS_RESEARCH_ROADMAP.md)
- [Sample manuscript artifacts and notes](docs/examples/README.md)

The root README is the project overview and results page. Setup instructions, environment configuration, Docker/Podman commands, local run commands, test commands, CI details, and engineering implementation notes are maintained in the linked technical documentation.
