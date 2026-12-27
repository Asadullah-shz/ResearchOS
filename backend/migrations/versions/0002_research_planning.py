"""Add versioned research plans and milestone approvals.

Revision ID: 0002_research_planning
Revises: 0001_initial
"""
from alembic import op

revision = "0002_research_planning"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS research_plans (
            plan_id TEXT NOT NULL,
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            version INTEGER NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('draft','awaiting_approval','approved','changes_requested')),
            content_json TEXT NOT NULL,
            content_sha256 TEXT NOT NULL,
            created_by TEXT NOT NULL REFERENCES users(id),
            created_at TEXT NOT NULL,
            PRIMARY KEY(plan_id, version)
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS idx_research_plans_project ON research_plans(project_id, created_at)")
    op.execute("""
        CREATE TABLE IF NOT EXISTS approval_requests (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            milestone TEXT NOT NULL,
            artifact_type TEXT NOT NULL,
            artifact_id TEXT NOT NULL,
            artifact_version INTEGER NOT NULL,
            artifact_sha256 TEXT NOT NULL,
            summary TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('pending','approved','changes_requested','rejected','stale')),
            requested_by TEXT NOT NULL REFERENCES users(id),
            decided_by TEXT REFERENCES users(id),
            rationale TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            decided_at TEXT
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS idx_approvals_project ON approval_requests(project_id, created_at)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS approval_requests")
    op.execute("DROP TABLE IF EXISTS research_plans")
