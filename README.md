<div align="center">

# ResearchOS

### From research question to a reproducible research paper.

ResearchOS is an AI-assisted research workspace that connects academic literature, research evidence, datasets, experiments, manuscript development, and publication preparation in one project-centered environment.

**Research planning · Academic discovery · Evidence analysis · Dataset stewardship · Statistical experiments · Manuscript generation · Publication preparation**

</div>

---

## The research journey

Research is an iterative process. ResearchOS helps keep the sources, evidence, datasets, methods, findings, and manuscript connected as a project develops.

![ResearchOS end-to-end research workflow](docs/assets/researchos-workflow.svg)

1. **Start with a research idea** — create a project around a topic, question, hypothesis, dataset, or source material.
2. **Discover academic work** — search scholarly sources and collect relevant publication records.
3. **Screen the literature** — organize candidate papers and record inclusion, exclusion, or uncertain decisions.
4. **Inspect source material** — ingest PDFs, retrieve relevant passages, and preserve page-level provenance.
5. **Prepare research data** — import datasets, inspect quality, document lineage, and create analysis splits.
6. **Plan and run analyses** — define experiment configurations and run supported statistical or machine-learning methods.
7. **Review findings** — inspect metrics, uncertainty, evidence relationships, and limitations.
8. **Develop the manuscript** — assemble structured sections, references, tables, and research outputs.
9. **Prepare publication materials** — format the manuscript and create a supporting publication package.
10. **Make the final decision** — review authorship, declarations, and final files before any external submission.

The workflow can return to earlier stages when new literature, data-quality issues, or experimental findings change the direction of the research.

## Current research capabilities

### 1. Research workspace and project management

- Create research projects and manage project membership.
- Organize research questions, hypotheses, protocols, papers, datasets, evidence, experiments, and manuscript revisions within project boundaries.
- Use authenticated access and project roles to separate owners, editors, and viewers.
- Preserve research artifacts and workflow history as work progresses.

### 2. Academic literature discovery and screening

ResearchOS currently connects to these academic metadata providers:

- **Crossref** — publication metadata and DOI records.
- **OpenAlex** — scholarly works and author/publication metadata.
- **arXiv** — preprint discovery.
- **Europe PMC** — biomedical and life-sciences literature.

Literature workflows include:

- Normalize and compare publication records, with DOI/title-based duplicate checks.
- Review candidate papers and record include, exclude, or uncertain screening decisions.
- Assess metadata completeness and identify available source information.
- Check available Crossref correction and retraction relationships.
- Import selected literature records into a project paper library for manuscript referencing.

Provider metadata, abstracts, and retraction relationships are useful discovery signals; they are not substitutes for reading and evaluating the underlying research.

### 3. PDF intelligence and evidence traceability

- Ingest research PDFs and extract text into page-aware passages.
- Search extracted passages using lexical relevance ranking.
- Retain source filename, page, chunk, and passage provenance with retrieved evidence.
- Extract candidate passages relating to methods, results, limitations, and study populations.
- Create research claims and link candidate supporting evidence to them.
- Preserve researcher assessments and distinguish candidate evidence from reviewed evidence.

Evidence retrieval is currently lexical rather than fully semantic. Extracted passages and claim relationships require researcher assessment; automated extraction does not establish that a claim is scientifically true.

### 4. Dataset ingestion and data stewardship

ResearchOS currently supports **CSV, Parquet, XLSX, JSON, and JSONL** dataset ingestion.

Dataset workflows include:

- Preserve dataset versions, source details, uploader information, and file hashes.
- Generate dataset descriptions and data-card information.
- Inspect schema changes and data-quality indicators.
- Identify missing values, duplicate rows, constant columns, and possible identifier columns.
- Create reproducible random, stratified, group-aware, and temporal split manifests.
- Check target-column configuration and flag selected leakage risks, including duplicate features across partitions.
- Retain dataset and split provenance for experiment planning and approval.

These diagnostics help identify potential problems; they do not guarantee that a dataset is unbiased, representative, or free of leakage.

### 5. Statistical analysis and machine-learning experiments

The current analysis toolkit includes:

- **Statistical tests:** Welch independent t-test, paired t-test, Mann–Whitney U, Pearson correlation, Spearman correlation, and chi-square.
- **Effect and uncertainty measures:** supported confidence intervals, Bonferroni adjustment for declared comparison families, and Cramér's V for chi-square.
- **Machine learning:** CPU-based Random Forest classification and regression baselines.
- **Experiment records:** dataset and configuration hashes, random seed, software versions, metrics, split information, and interpretation warnings.

Experiment planning is tied to approved research protocol and dataset/split versions. Execution is limited to supported predefined analysis methods; ResearchOS does not execute arbitrary user-supplied Python or shell commands.

### 6. Durable research workflows

ResearchOS includes a persistent workflow lifecycle for supported research tasks:

- Queue and track literature workflow jobs.
- Preserve workflow events and stage checkpoints.
- Recover work after worker interruptions and retry eligible failures.
- Support cancellation and manual retry.
- Display active workflow status and progress in the workspace.
- Apply bounded retries and approval checks to supported workflow stages.

The durable workflow foundation is not yet a fully autonomous orchestration of every research stage. Dataset experimentation, manuscript synthesis, and the complete research lifecycle are not all executed as one autonomous workflow.

### 7. Manuscript development and academic formatting

ResearchOS can generate structured, revisioned candidate manuscripts with sections such as:

- Abstract and index terms
- Introduction and related-work inventory
- Materials and methods
- Dataset quality and experimental setup
- Recorded results and structured metric tables
- Discussion prompts and limitations
- Conclusion, declarations, references, and evidence traceability

The manuscript workflow supports:

- Revisioned manuscript sections and saved project papers.
- Citation association and citation-ID integrity checks.
- DOCX, LaTeX, and PDF exports.
- Structured experiment-result tables across supported export formats.
- Candidate synthesis using recorded protocols, experiments, and researcher-entered evidence links.
- Exact-revision approval checks before publication packaging.

Generated synthesis is a draft for researcher review. Metadata-only literature records are not presented as verified passage-level support, and interpretation or novelty claims still require scientific judgment.

### 8. Publication preparation and supporting materials

Available manuscript format profiles include:

**IEEE conference · ACM article · Springer Nature journal · Elsevier journal · APA 7 · Vancouver · PRISMA 2020 · STROBE · Generic academic**

Publication-package preparation can collect selected manuscript exports and supporting materials, including:

- DOCX, LaTeX, and PDF files
- BibTeX references and a source register
- Research-integrity report and submission checklist
- Package README and SHA-256 file manifest

Package creation is approval-gated for the exact manuscript revision. ResearchOS prepares materials; it does not submit a paper to a journal or conference on the researcher's behalf.

## Demonstrated research results

The following results were recorded in a ResearchOS end-to-end test using the **UCI White Wine Quality dataset**. They demonstrate a baseline analysis workflow; they are not state-of-the-art results or independently validated scientific conclusions.


---
<div align="center">

| Analysis | Metric | Recorded result |
|---|---|---:|
| Random Forest baseline | Test R² | **0.4698** |
| Random Forest baseline | Test MAE | **0.4755** |
| Random Forest baseline | Test RMSE | **0.6454** |
| Alcohol vs. wine quality | Pearson correlation (r) | **0.4356** |
| Alcohol vs. wine quality | 95% confidence interval | **[0.4126, 0.4580]** |
| Alcohol vs. wine quality | Observations (n) | **4,898** |

</div>

---

![ResearchOS white wine experiment results](docs/assets/researchos-white-wine-results-live.svg)

**Interpretation:** the Random Forest metrics are baseline performance. The correlation indicates an association; it does not show that alcohol content causes a change in wine quality.

## Research integrity and current boundaries

![ResearchOS manuscript integrity results](docs/assets/researchos-manuscript-integrity.svg)

ResearchOS is designed to support researchers, not replace scientific judgment, peer review, or author responsibility.

- Research claims should be traceable to source passages or recorded experiment outputs.
- Bibliographic metadata and abstracts must not be mistaken for verified full-text evidence.
- Uncertainty, contradictory findings, incomplete source access, and limitations should remain visible.
- Results must be reported honestly, including negative or inconclusive findings.
- Dataset licenses, privacy, consent, ethics, and access requirements must be respected.
- Researchers remain responsible for interpretation, authorship, final review, and external submission.

**Autonomy status:** ResearchOS has foundations for autonomous task execution and bounded workflow recovery, but it is not yet a fully autonomous research system. Full-text acquisition, semantic/hybrid evidence retrieval, broader research methods, complete end-to-end orchestration, and production hardening remain areas of active development. The current capabilities should be treated as an evolving research platform, not a guarantee of publication acceptance or scientific validity.

## A generated research paper

A sample IEEE-style manuscript produced from the White Wine Quality research workflow:

| Manuscript page 1 | Manuscript page 2 |
| :---: | :---: |
| [![Sample paper page 1](docs/assets/white-wine-paper-page-1.png)](docs/assets/Physicochemical_Predictors_White_Wine_Quality_IEEE-1.pdf) | [![Sample paper page 2](docs/assets/white-wine-paper-page-2.png)](docs/assets/Physicochemical_Predictors_White_Wine_Quality_IEEE-1.pdf) |

<details>
<summary><b>View pages 3–4</b></summary>

| Manuscript page 3 | Manuscript page 4 |
| :---: | :---: |
| [![Sample paper page 3](docs/assets/white-wine-paper-page-3.png)](docs/assets/Physicochemical_Predictors_White_Wine_Quality_IEEE-1.pdf) | [![Sample paper page 4](docs/assets/white-wine-paper-page-4.png)](docs/assets/Physicochemical_Predictors_White_Wine_Quality_IEEE-1.pdf) |

</details>

## Research artifacts

A project can bring together:

- Research questions, objectives, hypotheses, and protocol versions.
- Academic publication records, ingested papers, and passage-level evidence.
- Dataset versions, data-quality reports, and split manifests.
- Experiment configurations, metrics, reproducibility metadata, and visualizations.
- Revisioned manuscript sections, citations, figures, and tables.
- Integrity assessments, limitations, publication checklists, and packaged files.

---

<div align="center">

**ResearchOS — connecting literature, data, experiments, and scientific writing in one research journey.**

</div>
