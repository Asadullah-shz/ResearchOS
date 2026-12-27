"""Persist researcher screening decisions for literature candidates.

Revision ID: 0004_literature_screening
Revises: 0003_durable_workflows
"""
from alembic import op

revision = "0004_literature_screening"
down_revision = "0003_durable_workflows"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS research_literature_candidates (
            id TEXT PRIMARY KEY,
            workflow_id TEXT NOT NULL REFERENCES research_workflow_runs(id) ON DELETE CASCADE,
            candidate_key TEXT NOT NULL,
            provider TEXT NOT NULL,
            provider_id TEXT NOT NULL,
            doi TEXT,
            title TEXT NOT NULL,
            metadata_json TEXT NOT NULL,
            relevance_score REAL NOT NULL DEFAULT 0,
            screening_status TEXT NOT NULL CHECK(screening_status IN ('awaiting_researcher_screening','included','excluded','uncertain')),
            rationale TEXT NOT NULL DEFAULT '',
            decided_by TEXT REFERENCES users(id),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(workflow_id, candidate_key)
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS idx_literature_candidates_workflow ON research_literature_candidates(workflow_id, screening_status, relevance_score)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS research_literature_candidates")
