"""Support one idempotent URA receipt intent per independently reconciled payment."""
from alembic import op
import sqlalchemy as sa

revision = "0048_efris_payment_receipts"
down_revision = "0047_client_workflow_rls"
branch_labels = None
depends_on = None


def upgrade():
    # Batch mode makes the constraint/column change work on SQLite CI as well
    # as PostgreSQL production. PostgreSQL executes native ALTER statements.
    with op.batch_alter_table("efris_submissions") as batch:
        batch.drop_constraint("uq_fiscal_document_intent", type_="unique")
        batch.add_column(sa.Column("payment_id", sa.String(36), nullable=True))
        batch.create_foreign_key(
            "fk_efris_submissions_payment", "payments",
            ["payment_id"], ["id"], ondelete="RESTRICT",
        )
        batch.create_check_constraint(
            "ck_efris_submission_document_link",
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
    with op.batch_alter_table("efris_submissions") as batch:
        batch.drop_constraint("ck_efris_submission_document_link", type_="check")
        batch.drop_constraint("fk_efris_submissions_payment", type_="foreignkey")
        batch.drop_column("payment_id")
        batch.create_unique_constraint(
            "uq_fiscal_document_intent", ["invoice_id", "document_type"],
        )
