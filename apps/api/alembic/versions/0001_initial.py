"""Initial application schema."""

from alembic import op
from app.db import tables as app_tables
from app.db.base import Base

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None
_ = app_tables


def upgrade() -> None:
    Base.metadata.create_all(op.get_bind())


def downgrade() -> None:
    Base.metadata.drop_all(op.get_bind())
