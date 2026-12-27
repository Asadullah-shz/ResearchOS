"""Persist source assessments and reproducible experiments.

Revision ID: 0006_research_quality_experiments
Revises: 0005_dataset_lineage
"""
from alembic import op

revision = "0006_research_quality_experiments"
down_revision = "0005_dataset_lineage"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS literature_source_assessments (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            source_json TEXT NOT NULL,
            assessment_json TEXT NOT NULL,
            assessed_by TEXT REFERENCES users(id),
            created_at TEXT NOT NULL
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS idx_source_assessments_project ON literature_source_assessments(project_id,created_at)")
    op.execute("""
        CREATE TABLE IF NOT EXISTS experiments (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            dataset_id TEXT NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
            dataset_sha256 TEXT NOT NULL,
            config_json TEXT NOT NULL,
            config_sha256 TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('awaiting_approval','approved','running','completed','failed')),
            created_by TEXT NOT NULL REFERENCES users(id),
            created_at TEXT NOT NULL
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS idx_experiments_project ON experiments(project_id,created_at)")
    op.execute("""
        CREATE TABLE IF NOT EXISTS experiment_runs (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            experiment_id TEXT NOT NULL REFERENCES experiments(id) ON DELETE CASCADE,
            status TEXT NOT NULL CHECK(status IN ('completed','failed')),
            result_json TEXT NOT NULL,
            manifest_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS idx_experiment_runs_experiment ON experiment_runs(experiment_id,created_at)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS experiment_runs")
    op.execute("DROP TABLE IF EXISTS experiments")
    op.execute("DROP TABLE IF EXISTS literature_source_assessments")
