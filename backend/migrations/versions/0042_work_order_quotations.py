"""Add private quotation attachments and approval states to work orders."""
from alembic import op
import sqlalchemy as sa

revision = "0042_work_order_quotations"
down_revision = "0041_client_communications"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("work_orders", sa.Column(
        "quotation_document_id", sa.String(36),
        sa.ForeignKey("documents.id", ondelete="RESTRICT")
    ))
    op.add_column("work_orders", sa.Column("quotation_amount_ugx", sa.BigInteger()))
    op.add_column("work_orders", sa.Column(
        "quotation_status", sa.String(20), nullable=False, server_default="NOT_REQUIRED"
    ))
    op.add_column("work_orders", sa.Column(
        "quotation_submitted_by", sa.String(36),
        sa.ForeignKey("users.id", ondelete="RESTRICT")
    ))
    op.add_column("work_orders", sa.Column(
        "quotation_approved_by", sa.String(36),
        sa.ForeignKey("users.id", ondelete="RESTRICT")
    ))
    op.add_column("work_orders", sa.Column("quotation_reviewed_at", sa.DateTime(timezone=True)))
    op.add_column("work_orders", sa.Column("quotation_review_reason", sa.String(500)))
    op.create_check_constraint(
        "ck_work_quotation_status", "work_orders",
        "quotation_status IN ('NOT_REQUIRED','PENDING','APPROVED','REJECTED')"
    )
    op.create_check_constraint(
        "ck_work_quotation_amount", "work_orders",
        "quotation_amount_ugx IS NULL OR quotation_amount_ugx >= 0"
    )
    op.create_index("ix_work_orders_quotation_status", "work_orders",
                    ["quotation_status", "assigned_at"])


def downgrade():
    op.drop_index("ix_work_orders_quotation_status", table_name="work_orders")
    op.drop_constraint("ck_work_quotation_amount", "work_orders", type_="check")
    op.drop_constraint("ck_work_quotation_status", "work_orders", type_="check")
    op.drop_column("work_orders", "quotation_review_reason")
    op.drop_column("work_orders", "quotation_reviewed_at")
    op.drop_column("work_orders", "quotation_approved_by")
    op.drop_column("work_orders", "quotation_submitted_by")
    op.drop_column("work_orders", "quotation_status")
    op.drop_column("work_orders", "quotation_amount_ugx")
    op.drop_column("work_orders", "quotation_document_id")
