"""Add recurring Garbage and Internet charges to tenancy billing."""
from alembic import op
import sqlalchemy as sa

revision = "0045_recurring_tenancy_utilities"
down_revision = "0044_profile_photos"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "tenancy_utility_charges",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("lease_id", sa.String(36),
                  sa.ForeignKey("leases.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("charge_type", sa.String(20), nullable=False),
        sa.Column("description", sa.String(250), nullable=False),
        sa.Column("amount_ugx", sa.BigInteger(), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_by", sa.String(36),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("charge_type IN ('GARBAGE','INTERNET')",
                           name="ck_tenancy_utility_charge_type"),
        sa.CheckConstraint("amount_ugx > 0", name="ck_tenancy_utility_amount"),
        sa.CheckConstraint("effective_to IS NULL OR effective_to >= effective_from",
                           name="ck_tenancy_utility_dates"),
    )
    op.create_index("ix_tenancy_utility_charges_lease_id",
                    "tenancy_utility_charges", ["lease_id"])
    op.create_index("ix_tenancy_utility_effective", "tenancy_utility_charges",
                    ["lease_id", "is_active", "effective_from", "effective_to"])

    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE tenancy_utility_charges ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE tenancy_utility_charges FORCE ROW LEVEL SECURITY")
        op.execute("""
            CREATE POLICY tenancy_utility_charges_staff ON tenancy_utility_charges
            FOR ALL USING (
                current_setting('kats.actor_role', true) IN
                ('OWNER','MANAGER','ACCOUNTANT','SUPER_ADMIN','SERVICE')
            ) WITH CHECK (
                current_setting('kats.actor_role', true) IN
                ('OWNER','MANAGER','ACCOUNTANT','SUPER_ADMIN','SERVICE')
            )
        """)
        op.execute("""
            CREATE POLICY tenancy_utility_charges_tenant_read ON tenancy_utility_charges
            FOR SELECT USING (
                current_setting('kats.actor_role', true) = 'TENANT'
                AND EXISTS (
                    SELECT 1 FROM leases
                    WHERE leases.id = tenancy_utility_charges.lease_id
                      AND leases.status = 'ACTIVE'
                      AND leases.tenant_id =
                          NULLIF(current_setting('kats.actor_tenant_id', true), '')
                )
            )
        """)


def downgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP POLICY IF EXISTS tenancy_utility_charges_tenant_read ON tenancy_utility_charges")
        op.execute("DROP POLICY IF EXISTS tenancy_utility_charges_staff ON tenancy_utility_charges")
        op.execute("ALTER TABLE tenancy_utility_charges DISABLE ROW LEVEL SECURITY")
    op.drop_index("ix_tenancy_utility_effective", table_name="tenancy_utility_charges")
    op.drop_index("ix_tenancy_utility_charges_lease_id", table_name="tenancy_utility_charges")
    op.drop_table("tenancy_utility_charges")
