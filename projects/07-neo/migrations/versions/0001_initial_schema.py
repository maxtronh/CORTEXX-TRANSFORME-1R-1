"""Initial persistence schema baseline.

This is a create-only baseline. Use a reviewed forward migration for changes;
downgrade is blocked because dropping all metadata tables could destroy user data.
"""
from alembic import op
from neo_api.db.base import Base
from neo_api.db import models  # noqa: F401 - register metadata

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    raise RuntimeError(
        "Destructive downgrade is disabled for the initial baseline; "
        "back up data and create a reviewed migration instead."
    )
