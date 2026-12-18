"""Merge the two client-revision migration branches into one Alembic head."""
revision = "0049_merge_client_revision_heads"
down_revision = ("0048_efris_payment_receipts", "0048_payment_reason_type")
branch_labels = None
depends_on = None


def upgrade():
    # Both parent branches are additive and independent. This merge revision
    # establishes a single linear head for subsequent production migrations.
    pass


def downgrade():
    # A merge-only revision has no schema changes to reverse.
    pass
