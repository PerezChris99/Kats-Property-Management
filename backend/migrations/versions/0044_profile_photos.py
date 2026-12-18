"""Add a private, verified profile picture pointer to tenant and staff accounts."""
from alembic import op
import sqlalchemy as sa

revision = "0044_profile_photos"
down_revision = "0043_quickbooks_sync"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column(
        "profile_photo_document_id", sa.String(36),
        sa.ForeignKey("documents.id", ondelete="SET NULL"),
    ))


def downgrade():
    op.drop_column("users", "profile_photo_document_id")
