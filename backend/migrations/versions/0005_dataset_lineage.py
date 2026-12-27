"""Add dataset version lineage and provenance metadata.

Revision ID: 0005_dataset_lineage
Revises: 0004_literature_screening
"""
import sqlalchemy as sa
from alembic import op

revision = "0005_dataset_lineage"
down_revision = "0004_literature_screening"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    existing = {column["name"] for column in sa.inspect(bind).get_columns("datasets")}
    additions = [
        sa.Column("dataset_group_id", sa.Text(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=True),
        sa.Column("parent_dataset_id", sa.Text(), sa.ForeignKey("datasets.id"), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("license", sa.Text(), nullable=True),
        sa.Column("provenance_json", sa.Text(), nullable=False, server_default=sa.text("'{}'")),
    ]
    for column in additions:
        if column.name not in existing:
            op.add_column("datasets", column)
    op.execute("UPDATE datasets SET dataset_group_id=id WHERE dataset_group_id IS NULL")
    op.execute("UPDATE datasets SET version=1 WHERE version IS NULL")
    indexes = {index["name"] for index in sa.inspect(bind).get_indexes("datasets")}
    if "idx_datasets_group_version_unique" not in indexes:
        op.create_index(
            "idx_datasets_group_version_unique",
            "datasets",
            ["project_id", "dataset_group_id", "version"],
            unique=True,
        )


def downgrade() -> None:
    bind = op.get_bind()
    indexes = {index["name"] for index in sa.inspect(bind).get_indexes("datasets")}
    if "idx_datasets_group_version_unique" in indexes:
        op.drop_index("idx_datasets_group_version_unique", table_name="datasets")
    existing = {column["name"] for column in sa.inspect(bind).get_columns("datasets")}
    for name in ("provenance_json", "license", "source_url", "parent_dataset_id", "version", "dataset_group_id"):
        if name in existing:
            op.drop_column("datasets", name)
