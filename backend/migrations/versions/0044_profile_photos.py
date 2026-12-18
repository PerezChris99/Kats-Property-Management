"""Add a private, verified profile picture pointer to tenant and staff accounts."""
from alembic import op
import sqlalchemy as sa

revision = "0044_profile_photos"
down_revision = "0043_quickbooks_sync"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("users", naming_convention={
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        }) as batch:
        batch.add_column(sa.Column("profile_photo_document_id", sa.String(36)))
        batch.create_foreign_key(
            "fk_users_profile_photo_document", "documents",
            ["profile_photo_document_id"], ["id"], ondelete="SET NULL",
        )


def downgrade():
    with op.batch_alter_table("users", naming_convention={
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        }) as batch:
        batch.drop_constraint("fk_users_profile_photo_document", type_="foreignkey")
        batch.drop_column("profile_photo_document_id")
