"""Link a tenancy to its durable termination communication."""
from alembic import op
import sqlalchemy as sa

revision = "0047_termination_notice_link"
down_revision = "0046_document_profile_rls"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("leases", sa.Column(
        "termination_communication_id", sa.String(36),
        sa.ForeignKey("tenant_communications.id", ondelete="SET NULL"),
    ))
    op.create_index(
        "ix_leases_termination_communication",
        "leases",
        ["termination_communication_id"],
    )


def downgrade():
    op.drop_index("ix_leases_termination_communication", table_name="leases")
    op.drop_column("leases", "termination_communication_id")
