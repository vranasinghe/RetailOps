"""Record which deployment a rollback reverses, and index pipeline requests by key.

Revision 0001 builds tables from the current models, so a database created after
this change already has the column and the index. Each step checks first.
"""

import sqlalchemy as sa

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

INDEX = "ix_pipeline_requests_flow_key"


def _columns(table: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table)}


def _indexes(table: str) -> set[str]:
    return {str(index["name"]) for index in sa.inspect(op.get_bind()).get_indexes(table)}


def upgrade() -> None:
    if "rollback_of" not in _columns("deployments"):
        with op.batch_alter_table("deployments") as batch:
            batch.add_column(sa.Column("rollback_of", sa.String(length=32), nullable=True))
    if INDEX not in _indexes("pipeline_requests"):
        op.create_index(INDEX, "pipeline_requests", ["flow_name", "idempotency_key"])


def downgrade() -> None:
    if INDEX in _indexes("pipeline_requests"):
        op.drop_index(INDEX, table_name="pipeline_requests")
    if "rollback_of" in _columns("deployments"):
        with op.batch_alter_table("deployments") as batch:
            batch.drop_column("rollback_of")
