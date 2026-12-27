"""Create the initial ResearchOS relational schema.

Revision ID: 0001_initial
Revises:
"""
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    statements = [
        "CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, created_at TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '', research_question TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL, owner_user_id TEXT REFERENCES users(id))",
        "CREATE TABLE IF NOT EXISTS project_members (project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE, role TEXT NOT NULL CHECK(role IN ('owner','editor','viewer')), created_at TEXT NOT NULL, PRIMARY KEY(project_id,user_id))",
        "CREATE TABLE IF NOT EXISTS papers (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, title TEXT NOT NULL, authors TEXT NOT NULL DEFAULT '[]', year INTEGER, doi TEXT, abstract TEXT NOT NULL DEFAULT '', source_url TEXT, created_at TEXT NOT NULL, UNIQUE(project_id, doi))",
        "CREATE TABLE IF NOT EXISTS notes (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, title TEXT NOT NULL, content TEXT NOT NULL, tags TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS documents (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, filename TEXT NOT NULL, file_path TEXT NOT NULL, sha256 TEXT NOT NULL, page_count INTEGER NOT NULL, byte_size INTEGER NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(project_id, sha256))",
        "CREATE TABLE IF NOT EXISTS document_chunks (id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, page_number INTEGER NOT NULL, chunk_index INTEGER NOT NULL, content TEXT NOT NULL, char_start INTEGER NOT NULL, char_end INTEGER NOT NULL, UNIQUE(document_id, page_number, chunk_index))",
        "CREATE TABLE IF NOT EXISTS evidence_claims (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, claim_text TEXT NOT NULL, claim_type TEXT NOT NULL, confidence TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS claim_evidence (id TEXT PRIMARY KEY, claim_id TEXT NOT NULL REFERENCES evidence_claims(id) ON DELETE CASCADE, chunk_id TEXT NOT NULL REFERENCES document_chunks(id) ON DELETE CASCADE, relation TEXT NOT NULL CHECK(relation IN ('supports','contradicts','qualifies','mentions')), assessment TEXT NOT NULL, rationale TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, UNIQUE(claim_id,chunk_id,relation))",
        "CREATE TABLE IF NOT EXISTS analysis_runs (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE, provider TEXT NOT NULL, model TEXT NOT NULL, status TEXT NOT NULL, result_json TEXT NOT NULL, input_chunk_ids TEXT NOT NULL, warnings_json TEXT NOT NULL, created_at TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS workflow_runs (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, workflow_type TEXT NOT NULL, query TEXT NOT NULL, provider TEXT NOT NULL, status TEXT NOT NULL, result_json TEXT NOT NULL, created_at TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS datasets (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, filename TEXT NOT NULL, file_path TEXT NOT NULL, sha256 TEXT NOT NULL, byte_size INTEGER NOT NULL, row_count INTEGER NOT NULL, column_count INTEGER NOT NULL, schema_json TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(project_id, sha256))",
        "CREATE TABLE IF NOT EXISTS dataset_analyses (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, dataset_id TEXT NOT NULL REFERENCES datasets(id) ON DELETE CASCADE, status TEXT NOT NULL, result_json TEXT NOT NULL, created_at TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS manuscripts (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, title TEXT NOT NULL, current_version INTEGER NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS manuscript_revisions (id TEXT PRIMARY KEY, manuscript_id TEXT NOT NULL REFERENCES manuscripts(id) ON DELETE CASCADE, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, version INTEGER NOT NULL, content_json TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(manuscript_id, version))",
        "CREATE INDEX IF NOT EXISTS idx_papers_project ON papers(project_id)",
        "CREATE INDEX IF NOT EXISTS idx_notes_project ON notes(project_id)",
        "CREATE INDEX IF NOT EXISTS idx_documents_project ON documents(project_id)",
        "CREATE INDEX IF NOT EXISTS idx_chunks_project ON document_chunks(project_id)",
        "CREATE INDEX IF NOT EXISTS idx_claims_project ON evidence_claims(project_id)",
        "CREATE INDEX IF NOT EXISTS idx_claim_evidence_claim ON claim_evidence(claim_id)",
        "CREATE INDEX IF NOT EXISTS idx_analysis_document ON analysis_runs(project_id, document_id, created_at)",
        "CREATE INDEX IF NOT EXISTS idx_workflow_runs_project ON workflow_runs(project_id, created_at)",
        "CREATE INDEX IF NOT EXISTS idx_datasets_project ON datasets(project_id, created_at)",
        "CREATE INDEX IF NOT EXISTS idx_dataset_analyses_dataset ON dataset_analyses(project_id, dataset_id, created_at)",
        "CREATE INDEX IF NOT EXISTS idx_manuscripts_project ON manuscripts(project_id, updated_at)",
    ]
    for statement in statements:
        op.execute(statement)


def downgrade() -> None:
    for table in (
        "manuscript_revisions",
        "manuscripts",
        "dataset_analyses",
        "datasets",
        "workflow_runs",
        "analysis_runs",
        "claim_evidence",
        "evidence_claims",
        "document_chunks",
        "documents",
        "notes",
        "papers",
        "project_members",
        "projects",
        "users",
    ):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
