"""Durable forecast work and paged reads."""

import sqlalchemy as sa

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspect = sa.inspect(op.get_bind())
    if not inspect.has_table("forecast_tasks"):
        op.create_table(
            "forecast_tasks",
            sa.Column("job_id", sa.String(32), sa.ForeignKey("forecast_jobs.id"), primary_key=True),
            sa.Column("fingerprint", sa.String(64), unique=True),
            sa.Column("filters", sa.Text, nullable=False),
            sa.Column("attempts", sa.Integer, nullable=False),
            sa.Column("ready", sa.Float(precision=53), nullable=False, index=True),
            sa.Column("done", sa.Integer, nullable=False),
            sa.Column("total", sa.Integer, nullable=False),
            sa.Column("failure", sa.Text),
            sa.Column("owner", sa.String(128), nullable=False),
        )
    if not any(i["name"] == "ix_forecast_page" for i in inspect.get_indexes("forecast_rows")):
        op.create_index("ix_forecast_page", "forecast_rows", ["job_id", "id"])


def downgrade() -> None:
    op.drop_index("ix_forecast_page", table_name="forecast_rows")
    op.drop_table("forecast_tasks")
