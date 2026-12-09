# ResearchOS — Product Requirements

## Vision
A discipline-agnostic research environment that supports researchers from question formulation through evidence-grounded, reproducible manuscript drafting, while exposing uncertainty and never inventing scholarship.

## Users
- Students and independent researchers managing projects, questions, hypotheses, scope, methods, and milestones.
- Literature reviewers searching sources, screening papers, extracting evidence, comparing findings, and synthesizing reviews.
- Experimental/computational researchers importing datasets, validating data, planning analyses, and preserving provenance.
- Authors drafting, revising, citing, and exporting manuscripts with integrity checks.

## Functional requirements

### Project planning
Create/edit/archive projects; manage questions, hypotheses, objectives, scope, methods, milestones, notes, activity history, and resumable workflows. Enforce ownership and membership authorization.

### Literature discovery
Integrate providers through isolated adapters (initial candidates: OpenAlex, Crossref, Semantic Scholar, arXiv, PubMed/Europe PMC, CORE, DOAJ). Normalize title, authors, year, abstract, venue, DOI, provider IDs, URLs, and access status. Deduplicate by DOI/provider ID and conservative metadata matching. Researcher controls screening. Clearly distinguish abstract-only from full-text access.

### Paper ingestion and analysis
Validate upload size/type/ownership; extract PDF text, headings, sections, references, DOI, and page-aware chunks. Preserve paper/page/section/chunk and processing provenance. Produce structured summaries of question, method, data/sample, findings, limitations, and relevance. Separate source-reported facts, model inference, and unknowns.

### Evidence and synthesis
Represent papers, passages, claims, questions, hypotheses, datasets, findings, methods, and manuscript sections. Support SUPPORTS, CONTRADICTS, QUALIFIES, DERIVED_FROM, CITES, REPORTS, TESTS, USES_METHOD. Generate literature drafts with provenance, flag gaps/contradictions/unsupported claims, and disclose verification limits. Never fabricate references, DOIs, findings, or data.

### Methods, datasets, experiments
Support systematic/scoping review, qualitative, quantitative, mixed-method, experimental, observational, computational, simulation, and case-study planning. Assist with design, variables, sampling, confounders, bias, and analysis plans subject to researcher review. Import CSV/XLSX/JSON with validation, metadata, versioning, and provenance. Provide EDA and reproducible statistical workflows. Execute approved code only in a bounded isolated environment; never fabricate observations.

### Durable orchestration
Stateful workflows with structured outputs, retries, checkpoints, cancellation, human approval, status/timing/cost logs, and error recovery. Bound steps, time, and budget to prevent runaway loops.

### Manuscript and exports
Structured revisioned manuscript sections: title, abstract, keywords, introduction, background/literature review, gap, questions/hypotheses, methods, results, discussion, limitations, conclusion, references, appendices. Map citations/claims to evidence, flag unsupported content, export DOCX/LaTeX/PDF from common source data, preserve figures/tables/captions, and validate artifacts. APA/IEEE/Chicago styles are configurable templates.

## Non-functional requirements
Security (authentication, project RBAC, validation, secrets, rate limiting, audit, safe files, prompt-injection defense); reliability (durable state, idempotent retry, health checks, backup/restore); reproducibility (version datasets, analyses, manuscript, artifacts); performance (async long jobs, pagination, bounded provider requests); accessibility (keyboard, contrast, responsive UI); observability (structured logs, correlation IDs, workflow events).

## Release acceptance
A researcher can create a project, search/store papers, ingest a PDF, inspect provenance, generate an evidence-linked literature synthesis, edit a manuscript, validate citations/unsupported claims, and export it. Work survives restarts, failed tasks retry safely, authorization tests pass, Docker setup is documented, and automated checks pass. Production readiness also requires deployment-specific security review, monitoring, backups, and provider/LLM configuration validation.

## Limitations
AI output does not replace researcher judgment or peer review. Provider coverage and full-text availability vary. Citation/claim verification can be probabilistic unless checked against source passages. Analysis tooling does not guarantee sound design or causal validity.