"""Create the initial attendance schema."""

from alembic import op
from app import models  # noqa: F401
from app.core.database import Base

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create all initial application tables."""
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    """Drop all application tables."""
    Base.metadata.drop_all(bind=op.get_bind())
