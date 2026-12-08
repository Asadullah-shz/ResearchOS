# ResearchOS — Architecture

## System boundary

```text
React / TypeScript Web App
          | HTTPS
       FastAPI API -------- Authentication / Project RBAC
          |
   Domain application services
   |       |        |
Projects  Papers  Manuscript / Export / Evidence / Data Analysis
   \       |        /
   Durable Workflow Orchestrator (LangGraph adapter)
              |
 Academic Provider Adapters / LLM Adapter / Bounded Analysis Sandbox
              |
 PostgreSQL + pgvector | Redis | S3-compatible Object Storage
```

## Design rules
- Thin API routes; services own business logic; integrations behind adapters.
- PostgreSQL stores structured records and provenance; object storage stores PDFs/artifacts.
- Start with relational evidence tables; a separate graph DB is not required initially.
- LLM calls use provider abstraction, strict structured outputs, timeouts/retries, and recorded model/config metadata.
- Retrieved abstracts, provider records, and PDF content are untrusted, not instructions.
- Workflows are durable, bounded, and include human approval states.
- Migrations manage schema evolution; secrets stay in environment/secret manager.

## Proposed domain tables
users, organizations, organization_members, research_projects, project_members, research_questions, hypotheses, research_methods, research_notes, papers, paper_authors, paper_sources, paper_versions, paper_files, paper_chunks, literature_reviews, review_papers, evidence_items, research_claims, evidence_relationships, datasets, dataset_versions, experiments, experiment_results, analysis_jobs, manuscript_documents, manuscript_sections, manuscript_citations, manuscript_revisions, workflow_runs, workflow_checkpoints, agent_runs, agent_outputs, evaluation_runs, generated_artifacts, audit_logs.

Use UUID primary keys, foreign keys, project scoping, timestamps, versions, JSONB for provider metadata, unique DOI/provider keys where valid, and track embedding model/version alongside pgvector embeddings.

## Workflow patterns
1. Research planning: question -> scope/objectives -> methodology suggestions -> plan -> researcher approval.
2. Literature review: search -> normalize/deduplicate -> rank -> researcher screen -> PDF retrieval -> parse -> evidence extraction -> provenance checks -> synthesis -> draft -> review.
3. Dataset analysis: register -> validate -> EDA -> propose plan -> approval -> bounded execution -> persist outputs/environment -> interpretation with limitations.
4. Manuscript: outline -> evidence-based drafting -> citation mapping -> integrity checks -> researcher approval -> export -> artifact validation.

## Trust boundaries
Treat external records, PDFs, and datasets as untrusted. Document content cannot alter agent instructions, tool permissions, or access control. Preserve page/section evidence. Require approval for code execution, destructive actions, external publication, and final research decisions. Surface missing source access, incomplete parsing, uncertainty, and unverified citations.