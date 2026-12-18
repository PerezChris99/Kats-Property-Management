"""Link a tenancy to its durable termination communication."""
from alembic import op
import sqlalchemy as sa

revision = "0047_termination_notice_link"
down_revision = "0046_document_profile_rls"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("leases", naming_convention={
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        }) as batch:
        batch.add_column(sa.Column("termination_communication_id", sa.String(36)))
        batch.create_foreign_key(
            "fk_leases_termination_communication", "tenant_communications",
            ["termination_communication_id"], ["id"], ondelete="SET NULL",
        )
    op.create_index(
        "ix_leases_termination_communication",
        "leases",
        ["termination_communication_id"],
    )


def downgrade():
    op.drop_index("ix_leases_termination_communication", table_name="leases")
    with op.batch_alter_table("leases", naming_convention={
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        }) as batch:
        batch.drop_constraint("fk_leases_termination_communication", type_="foreignkey")
        batch.drop_column("termination_communication_id")
