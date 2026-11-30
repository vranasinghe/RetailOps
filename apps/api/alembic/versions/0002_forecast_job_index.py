"""Index forecast rows by job so a finished job can be read without a scan."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_forecast_rows_job", "forecast_rows", ["job_id"])


def downgrade() -> None:
    op.drop_index("ix_forecast_rows_job", table_name="forecast_rows")
