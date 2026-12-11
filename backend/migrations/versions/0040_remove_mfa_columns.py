"""Remove legacy TOTP authenticator metadata from user accounts.

The authenticator feature has been retired. Dropping these columns also purges
previously stored encrypted authenticator secrets from the application schema.
"""
from alembic import op
import sqlalchemy as sa

revision = "0040_remove_mfa_columns"
down_revision = "0039_query_path_indexes"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_column("users", "mfa_last_step")
    op.drop_column("users", "mfa_enabled")
    op.drop_column("users", "mfa_secret_encrypted")


def downgrade():
    # A downgrade can restore the legacy columns, but cannot restore the
    # encrypted secrets that upgrade deliberately removes.
    op.add_column("users", sa.Column("mfa_secret_encrypted", sa.String(512), nullable=True))
    op.add_column("users", sa.Column(
        "mfa_enabled", sa.Boolean(), nullable=False, server_default=sa.false()
    ))
    op.add_column("users", sa.Column("mfa_last_step", sa.BigInteger(), nullable=True))
