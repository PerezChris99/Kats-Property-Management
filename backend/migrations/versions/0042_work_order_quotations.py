"""Add private quotation attachments and approval states to work orders."""
from alembic import op
import sqlalchemy as sa

revision = "0042_work_order_quotations"
down_revision = "0041_client_communications"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("work_orders", naming_convention={
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        }) as batch:
        batch.add_column(sa.Column("quotation_document_id", sa.String(36)))
        batch.add_column(sa.Column("quotation_amount_ugx", sa.BigInteger()))
        batch.add_column(sa.Column(
            "quotation_status", sa.String(20), nullable=False,
            server_default="NOT_REQUIRED",
        ))
        batch.add_column(sa.Column("quotation_submitted_by", sa.String(36)))
        batch.add_column(sa.Column("quotation_approved_by", sa.String(36)))
        batch.add_column(sa.Column("quotation_reviewed_at", sa.DateTime(timezone=True)))
        batch.add_column(sa.Column("quotation_review_reason", sa.String(500)))
        batch.create_foreign_key(
            "fk_work_orders_quotation_document", "documents",
            ["quotation_document_id"], ["id"], ondelete="RESTRICT",
        )
        batch.create_foreign_key(
            "fk_work_orders_quotation_submitted_by", "users",
            ["quotation_submitted_by"], ["id"], ondelete="RESTRICT",
        )
        batch.create_foreign_key(
            "fk_work_orders_quotation_approved_by", "users",
            ["quotation_approved_by"], ["id"], ondelete="RESTRICT",
        )
        batch.create_check_constraint(
            "ck_work_quotation_status",
            "quotation_status IN ('NOT_REQUIRED','PENDING','APPROVED','REJECTED')",
        )
        batch.create_check_constraint(
            "ck_work_quotation_amount",
            "quotation_amount_ugx IS NULL OR quotation_amount_ugx >= 0",
        )
    op.create_index("ix_work_orders_quotation_status", "work_orders",
                    ["quotation_status", "assigned_at"])


def downgrade():
    op.drop_index("ix_work_orders_quotation_status", table_name="work_orders")
    with op.batch_alter_table("work_orders", naming_convention={
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        }) as batch:
        batch.drop_constraint("ck_work_quotation_amount", type_="check")
        batch.drop_constraint("ck_work_quotation_status", type_="check")
        batch.drop_constraint("fk_work_orders_quotation_document", type_="foreignkey")
        batch.drop_constraint("fk_work_orders_quotation_submitted_by", type_="foreignkey")
        batch.drop_constraint("fk_work_orders_quotation_approved_by", type_="foreignkey")
        batch.drop_column("quotation_review_reason")
        batch.drop_column("quotation_reviewed_at")
        batch.drop_column("quotation_approved_by")
        batch.drop_column("quotation_submitted_by")
        batch.drop_column("quotation_status")
        batch.drop_column("quotation_amount_ugx")
        batch.drop_column("quotation_document_id")
