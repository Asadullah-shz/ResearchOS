"""Add dataset version lineage and provenance metadata.

Revision ID: 0005_dataset_lineage
Revises: 0004_literature_screening
"""
from alembic import op

revision = "0005_dataset_lineage"
down_revision = "0004_literature_screening"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE datasets ADD COLUMN IF NOT EXISTS dataset_group_id TEXT")
    op.execute("ALTER TABLE datasets ADD COLUMN IF NOT EXISTS version INTEGER")
    op.execute("ALTER TABLE datasets ADD COLUMN IF NOT EXISTS parent_dataset_id TEXT REFERENCES datasets(id)")
    op.execute("ALTER TABLE datasets ADD COLUMN IF NOT EXISTS source_url TEXT")
    op.execute("ALTER TABLE datasets ADD COLUMN IF NOT EXISTS license TEXT")
    op.execute("ALTER TABLE datasets ADD COLUMN IF NOT EXISTS provenance_json TEXT NOT NULL DEFAULT '{}'")
    op.execute("UPDATE datasets SET dataset_group_id=id WHERE dataset_group_id IS NULL")
    op.execute("UPDATE datasets SET version=1 WHERE version IS NULL")
    op.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_datasets_group_version_unique ON datasets(project_id,dataset_group_id,version)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_datasets_group_version_unique")
    op.execute("ALTER TABLE datasets DROP COLUMN IF EXISTS provenance_json")
    op.execute("ALTER TABLE datasets DROP COLUMN IF EXISTS license")
    op.execute("ALTER TABLE datasets DROP COLUMN IF EXISTS source_url")
    op.execute("ALTER TABLE datasets DROP COLUMN IF EXISTS parent_dataset_id")
    op.execute("ALTER TABLE datasets DROP COLUMN IF EXISTS version")
    op.execute("ALTER TABLE datasets DROP COLUMN IF EXISTS dataset_group_id")
