"""Add durable research workflow runs, events, and immutable checkpoints.

Revision ID: 0003_durable_workflows
Revises: 0002_research_planning
"""
from alembic import op

revision = "0003_durable_workflows"
down_revision = "0002_research_planning"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS research_workflow_runs (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            plan_id TEXT NOT NULL,
            plan_version INTEGER NOT NULL,
            workflow_type TEXT NOT NULL,
            query TEXT NOT NULL,
            provider TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('queued','running','awaiting_approval','completed','failed','cancelled','rejected','needs_changes')),
            current_stage TEXT NOT NULL,
            progress INTEGER NOT NULL DEFAULT 0 CHECK(progress >= 0 AND progress <= 100),
            attempt INTEGER NOT NULL DEFAULT 0,
            max_attempts INTEGER NOT NULL DEFAULT 3,
            lease_owner TEXT,
            lease_expires_at TEXT,
            last_error TEXT NOT NULL DEFAULT '',
            result_json TEXT NOT NULL DEFAULT '{}',
            created_by TEXT NOT NULL REFERENCES users(id),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            started_at TEXT,
            finished_at TEXT
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS idx_research_workflow_project ON research_workflow_runs(project_id, created_at)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_research_workflow_queue ON research_workflow_runs(status, lease_expires_at, created_at)")
    op.execute("""
        CREATE TABLE IF NOT EXISTS research_workflow_events (
            id TEXT PRIMARY KEY,
            workflow_id TEXT NOT NULL REFERENCES research_workflow_runs(id) ON DELETE CASCADE,
            event_type TEXT NOT NULL,
            stage TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS idx_research_workflow_events ON research_workflow_events(workflow_id, created_at)")
    op.execute("""
        CREATE TABLE IF NOT EXISTS research_workflow_checkpoints (
            id TEXT PRIMARY KEY,
            workflow_id TEXT NOT NULL REFERENCES research_workflow_runs(id) ON DELETE CASCADE,
            stage TEXT NOT NULL,
            checkpoint_key TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            payload_sha256 TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(workflow_id, stage, checkpoint_key)
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS idx_research_workflow_checkpoints ON research_workflow_checkpoints(workflow_id, stage)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS research_workflow_checkpoints")
    op.execute("DROP TABLE IF EXISTS research_workflow_events")
    op.execute("DROP TABLE IF EXISTS research_workflow_runs")
