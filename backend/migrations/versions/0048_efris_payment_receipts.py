"""Support one idempotent URA receipt intent per independently reconciled payment."""
from alembic import op
import sqlalchemy as sa

revision = "0048_efris_payment_receipts"
down_revision = "0047_client_workflow_rls"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint(
        "uq_fiscal_document_intent", "efris_submissions", type_="unique"
    )
    op.add_column("efris_submissions", sa.Column(
        "payment_id", sa.String(36),
        sa.ForeignKey("payments.id", ondelete="RESTRICT"),
        nullable=True,
    ))
    op.create_check_constraint(
        "ck_efris_submission_document_link", "efris_submissions",
        "(document_type = 'INVOICE' AND payment_id IS NULL) OR "
        "(document_type = 'PAYMENT_RECEIPT' AND payment_id IS NOT NULL)"
    )
    op.create_index(
        "uq_fiscal_invoice_intent", "efris_submissions", ["invoice_id"],
        unique=True, postgresql_where=sa.text("document_type = 'INVOICE'"),
        sqlite_where=sa.text("document_type = 'INVOICE'"),
    )
    op.create_index(
        "uq_fiscal_payment_receipt_intent", "efris_submissions", ["payment_id"],
        unique=True,
        postgresql_where=sa.text(
            "document_type = 'PAYMENT_RECEIPT' AND payment_id IS NOT NULL"
        ),
        sqlite_where=sa.text(
            "document_type = 'PAYMENT_RECEIPT' AND payment_id IS NOT NULL"
        ),
    )


def downgrade():
    op.drop_index("uq_fiscal_payment_receipt_intent", table_name="efris_submissions")
    op.drop_index("uq_fiscal_invoice_intent", table_name="efris_submissions")
    op.drop_constraint("ck_efris_submission_document_link", "efris_submissions", type_="check")
    op.drop_column("efris_submissions", "payment_id")
    op.create_unique_constraint(
        "uq_fiscal_document_intent", "efris_submissions",
        ["invoice_id", "document_type"],
    )
