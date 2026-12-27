<div align="center">

# ResearchOS

### An evidence-grounded, reproducible research workspace

ResearchOS brings research planning, academic literature, source evidence, datasets, statistical analysis, experiments, manuscript development, and publication preparation into one traceable workspace.

**From research question to a reviewable research package — with provenance and scientific integrity at every stage.**

[Research workflow](docs/assets/researchos-workflow.svg) · [Architecture](docs/ARCHITECTURE.md) · [Autonomous research roadmap](docs/AUTONOMOUS_RESEARCH_ROADMAP.md) · [Sample manuscripts](docs/examples/README.md)

</div>

---

## What is ResearchOS?

ResearchOS is a discipline-agnostic research platform for students, independent researchers, literature reviewers, and computational researchers. It connects research questions, protocols, academic sources, evidence, datasets, analysis plans, experiment runs, findings, citations, and manuscript revisions in a single project workspace.

The long-term goal is to make research execution highly autonomous: a researcher provides a topic, question, dataset, or source materials; ResearchOS identifies a feasible direction, investigates the literature, prepares and validates data, designs and runs bounded analyses, evaluates findings, and prepares a complete manuscript and publication package.

That is the **product target**, not a claim that every stage is already autonomous or production-ready. Current implementation status is shown below.

### Core principles

- **Evidence traceability** — connect research claims to source records, inspected passages, page/chunk provenance, datasets, and experiment outputs.
- **Reproducibility** — preserve dataset versions and hashes, analysis configuration, random seeds, software versions, metrics, and run metadata.
- **Scientific integrity** — surface uncertainty, contradictory evidence, missing sources, limitations, and unreviewed claims. Never fabricate references, data, experiments, or findings.
- **Bounded autonomy** — automate reversible research work while enforcing execution budgets, isolation, licensing, privacy, ethics, and external authorization boundaries.
- **Researcher accountability** — the researcher retains authorship and responsibility and controls the final external submission.

## End-to-end research workflow

![ResearchOS end-to-end research workflow](docs/assets/researchos-workflow.svg)

The complete target workflow is an iterative research lifecycle, not simply a document generator:

1. **Research initiation and planning** — accept a topic, research question, dataset, or source materials; define objectives, hypotheses, scope, and a versioned protocol.
2. **Literature intelligence** — discover academic records, normalize and deduplicate sources, screen relevance, inspect accessible papers, and extract page-aware evidence.
3. **Research-gap assessment** — compare supporting and contradicting evidence, identify unresolved questions, and qualify candidate novelty rather than asserting unsupported originality.
4. **Dataset discovery and stewardship** — identify candidate datasets and access conditions; ingest, version, profile, validate, and document data quality, provenance, licensing, and leakage risks.
5. **Methodology and experiment design** — propose variables, controls, sampling, splits, statistical methods, model baselines, assumptions, and threats to validity.
6. **Bounded experimentation** — execute supported analyses, record metrics and uncertainty, preserve run manifests, and iterate within resource and integrity limits.
7. **Independent scientific review** — examine evidence support, contradictions, statistical interpretation, reproducibility, bias, limitations, and reporting completeness.
8. **Manuscript development** — synthesize reviewed claims, literature, methods, and recorded results into revisioned academic sections with citation and evidence traceability.
9. **Publication preparation** — apply a target style profile, validate manuscript structure and references, produce export artifacts, and assemble a submission checklist and package.
10. **Final researcher decision** — the researcher reviews authorship, ethics, declarations, evidence, and final files and performs or explicitly authorizes any external submission.

The intended autonomous mode removes routine intermediate approvals for reversible tasks. It does **not** bypass ethics approval, consent, licensing, privacy/legal permissions, institutional access, purchases, or other required external authorizations. ResearchOS must stop and report blockers when evidence is insufficient, integrity checks fail, execution budgets are exhausted, or required permissions are missing. It does not silently submit research to a publisher.

## P0–P8 architecture and implementation status

P0–P8 define the major capabilities required to reach the complete ResearchOS vision. They are architectural priorities, **not a declaration that all nine are complete**.

| Priority | Capability | What it covers | Current implementation status |
|---|---|---|---|
| **P0** | Autonomous orchestration and persistent execution | Coordinate research stages, persist workflow state, checkpoint progress, retry recoverable failures, enforce budgets, and resume safely. | **Partial** — worker-backed persistent literature workflow, leases, events, checkpoints, retries, and cancellation exist. Full multi-stage autonomous orchestration and durable experiment/manuscript execution remain incomplete. |
| **P1** | Literature intelligence and novelty verification | Academic discovery, deduplication, screening, source inspection, evidence extraction, contradiction analysis, and defensible gap assessment. | **Partial** — Crossref, OpenAlex, arXiv, and Europe PMC discovery; screening; PDF passage candidates with provenance; and correction/retraction relationship checks exist. Automated full-text acquisition, semantic/hybrid retrieval, systematic synthesis, and robust novelty verification remain incomplete. |
| **P2** | Dataset discovery and management | Discover datasets, assess access and licenses, ingest and version data, profile quality, preserve lineage, and detect leakage. | **Partial** — CSV, Parquet, XLSX, JSON, and JSONL ingestion; lineage, data cards, schema-drift and quality diagnostics; and deterministic split manifests exist. External repository discovery/acquisition and automated license compatibility remain incomplete. |
| **P3** | Autonomous methodology and experiment generation | Select and justify research designs, formulate hypotheses, create analysis plans, define variables and controls, and document assumptions. | **Partial** — versioned protocol foundations and quantitative experiment plans exist, with approval-bound dataset and configuration records. Broad autonomous design across qualitative, mixed-method, observational, experimental, and review research is not complete. |
| **P4** | Iterative experimentation and statistical validation | Run bounded analyses, evaluate baselines, quantify uncertainty, control comparisons, iterate, and preserve reproducibility metadata. | **Partial** — supported statistical tests and CPU Random Forest classification/regression baselines record configuration, seeds, environment, metrics, and warnings. Advanced methods, tuning, broader validation, and isolated execution infrastructure remain incomplete. |
| **P5** | Independent scientific review | Review evidence quality, unsupported claims, contradictions, methods, statistics, bias, reproducibility, and reporting limitations. | **Partial** — integrity checks, provenance, warnings, and evidence-assessment structures exist. A complete independent review agent and comprehensive automated scientific-review suite are not established. |
| **P6** | Complete manuscript generation | Build structured academic manuscripts from sources and results, map claims to evidence, manage revisions, and export publication formats. | **Partial** — revisioned manuscripts, candidate synthesis, evidence-link fields, structured result tables, and DOCX/LaTeX/PDF exports exist. Semantic evidence-grounded synthesis, full citation rendering/verification, and end-to-end acceptance remain open. |
| **P7** | Publication compliance and final approval | Apply venue requirements, validate references and reporting, check declarations, and assemble a final submission package. | **Partial** — versioned style profiles and an approval-gated package endpoint with supporting files/checklists exist. A recorded end-to-end package attempt did not complete; venue-specific compliance and final package validation need further verification. |
| **P8** | End-to-end reliability and reproducibility testing | Verify security, isolation, recovery, migrations, backups, observability, accessibility, load behavior, and reproducible end-to-end execution. | **Partial** — container/health-check foundations, automated tests, and CI workflows exist. Production security, sandbox isolation, backup/restore, monitoring, load/recovery, accessibility, and complete browser E2E coverage remain incomplete. |

For the implementation details, acceptance criteria, and remaining work behind these priorities, see the [Autonomous Research Roadmap](docs/AUTONOMOUS_RESEARCH_ROADMAP.md) and [Development Guide](docs/DEVELOPMENT.md).

## Research capabilities

### Research projects and protocols
- Organize work into projects with authenticated accounts and project membership.
- Maintain research questions, objectives, hypotheses, methods, notes, and versioned protocols.
- Preserve protocol versions and bind recorded approvals to exact artifact versions and content hashes.

### Academic literature and evidence
- Discover academic metadata through Crossref, OpenAlex, arXiv, and Europe PMC.
- Normalize and deduplicate candidate records and retain provider identifiers.
- Screen sources and preserve include, exclude, and uncertain decisions.
- Ingest PDFs, extract page-aware text chunks, and retrieve evidence with source provenance.
- Record candidate claims and relationships to evidence; researcher assessment remains necessary.

### Dataset stewardship and analysis
- Ingest CSV, Parquet, XLSX, JSON, and JSONL datasets.
- Preserve dataset identity, versions, hashes, and source/license metadata.
- Inspect schemas, missingness, duplicate rows, constant columns, possible identifiers, and schema drift.
- Create deterministic random, stratified, group-aware, and temporal split manifests.
- Run descriptive EDA, supported statistical tests, and CPU Random Forest classification/regression baselines.
- Preserve experiment configuration, dataset references, seeds, environment versions, metrics, and interpretation warnings.

### Manuscript and publication artifacts
- Maintain revisioned manuscript sections and candidate research synthesis.
- Include structured methods, dataset-quality descriptions, experimental setup, recorded results, discussion prompts, limitations, declarations, references, and evidence traceability.
- Render structured experiment result tables in manuscript exports.
- Export DOCX, LaTeX, and PDF.
- Prepare publication-package contents such as BibTeX, source register, integrity report, submission checklist, package README, and SHA-256 manifest when the required approval conditions are met.

## Research approaches and publication styles

The product is designed to support multiple research disciplines and research designs, including:

- **Quantitative and computational:** statistical analysis, machine learning, observational studies, experiments, and simulation.
- **Qualitative and mixed-method:** qualitative inquiry, combined qualitative/quantitative designs, and case studies.
- **Evidence synthesis:** systematic and scoping reviews, literature reviews, and comparative evidence synthesis.

These are product-scope research approaches; they should not be read as a claim that every methodology has a complete automated implementation today. The currently implemented analysis engine is primarily an initial quantitative/statistical and CPU machine-learning foundation.

Versioned manuscript style profiles currently documented include **IEEE conference, ACM article, Springer Nature journal, Elsevier journal, APA 7, Vancouver, PRISMA 2020, STROBE, and generic academic**. These are starting templates. Authors must verify the current instructions and requirements of their chosen journal, conference, or institution.

## Recorded experiment results

The following figures come from a recorded browser-driven end-to-end test using the UCI White Wine Quality dataset. They demonstrate selected analysis and workflow capabilities. They are **test-run outputs, not state-of-the-art claims, independently validated scientific findings, or evidence of full autonomous research**.

| Experiment | Metric | Recorded result |
|---|---|---:|
| Random Forest baseline | Test R² | **0.4698** |
| Random Forest baseline | Test MAE | **0.4755** |
| Random Forest baseline | Test RMSE | **0.6454** |
| Alcohol vs. quality | Pearson correlation (r) | **0.4356** |
| Alcohol vs. quality | 95% confidence interval | **[0.4126, 0.4580]** |
| Alcohol vs. quality | Sample size (n) | **4,898** |

![ResearchOS recorded white-wine experiment results](docs/assets/researchos-white-wine-results-live.svg)

The Random Forest result is a baseline, not a tuned or externally validated model. The correlation is an association and does not establish causation.

### What the recorded end-to-end run covered

The recorded browser test completed registration and login, project creation, protocol approval, literature discovery, PDF ingestion, claim/evidence linking, dataset ingestion, exploratory data analysis, integrity checks, Random Forest and Pearson experiments, and a durable workflow queue check.

DOCX, LaTeX, and PDF export artifacts were recorded. Manuscript synthesis and publication-package completion were **partial**: synthesis retained warnings that bibliographic metadata and abstracts were not verified passage-level evidence and that researcher interpretation remained necessary. The publication ZIP was blocked because approval for the exact manuscript revision was missing; the browser test also timed out while waiting for the download event.

This is one test scenario, not a complete P0–P8 acceptance run.

## Example generated research paper

*Open the sample IEEE-style manuscript generated from the recorded White Wine Quality research workflow.*

| Page 1 | Page 2 |
| :---: | :---: |
| [![Sample manuscript page 1](docs/assets/white-wine-paper-page-1.png)](docs/assets/Physicochemical_Predictors_White_Wine_Quality_IEEE-1.pdf) | [![Sample manuscript page 2](docs/assets/white-wine-paper-page-2.png)](docs/assets/Physicochemical_Predictors_White_Wine_Quality_IEEE-1.pdf) |

<details>
<summary><b>View remaining manuscript pages (Pages 3–4)</b></summary>

| Page 3 | Page 4 |
| :---: | :---: |
| [![Sample manuscript page 3](docs/assets/white-wine-paper-page-3.png)](docs/assets/Physicochemical_Predictors_White_Wine_Quality_IEEE-1.pdf) | [![Sample manuscript page 4](docs/assets/Physicochemical_Predictors_White_Wine_Quality_IEEE-1.pdf) | [![Sample manuscript page 4](docs/assets/white-wine-paper-page-4.png)](docs/assets/Physicochemical_Predictors_White_Wine_Quality_IEEE-1.pdf) |

</details>

See [sample manuscript artifacts and notes](docs/examples/README.md) for context and limitations.

## Scientific integrity and researcher responsibility

ResearchOS is designed to support rigorous research, not to replace domain expertise, statistical review, ethics approval, peer review, or author responsibility.

- Distinguish bibliographic metadata and abstracts from inspected full-text evidence.
- Treat model-generated claims and evidence links as candidates until assessed against source material.
- Preserve dataset, source, experiment, and manuscript provenance.
- Report null, negative, inconclusive, and failed results honestly.
- Document assumptions, limitations, uncertainty, and threats to validity.
- Do not bypass data/software licenses, consent, privacy rules, ethics approval, or institutional permissions.
- Keep final authorship, declarations, and external submission under researcher control.

## Documentation

| Resource | Contents |
|---|---|
| [Autonomous research roadmap](docs/AUTONOMOUS_RESEARCH_ROADMAP.md) | P0–P8 target architecture, autonomy policy, agent responsibilities, implementation increments, and exit criteria. |
| [System architecture](docs/ARCHITECTURE.md) | Application boundaries, services, workflow patterns, persistence, and trust boundaries. |
| [Product requirements](docs/PRD.md) | Product vision, users, functional scope, non-functional requirements, and release acceptance. |
| [Development guide](docs/DEVELOPMENT.md) | Verified implementation notes, current status, engineering decisions, and remaining work. |
| [Getting started](docs/GETTING_STARTED.md) | Installation, configuration, local run, and verification instructions. |
| [Sample manuscript artifacts](docs/examples/README.md) | Generated manuscript examples and their interpretation. |

The root README is the public product overview: capabilities, workflow, architecture priorities, results, and examples. **All installation steps, environment configuration, commands, test instructions, CI details, and engineering notes remain in the separate technical documentation.**
