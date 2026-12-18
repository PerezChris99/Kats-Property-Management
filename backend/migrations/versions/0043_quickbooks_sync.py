"""Add encrypted QuickBooks connection data and an idempotent financial sync outbox."""
from alembic import op
import sqlalchemy as sa

revision = "0043_quickbooks_sync"
down_revision = "0042_work_order_quotations"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "quickbooks_oauth_states",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("state_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("initiated_by", sa.String(36),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_qbo_oauth_state_expiry", "quickbooks_oauth_states",
                    ["expires_at", "consumed_at"])
    op.create_table(
        "quickbooks_connections",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("realm_id", sa.String(64), nullable=False, unique=True),
        sa.Column("status", sa.String(25), nullable=False),
        sa.Column("environment", sa.String(15), nullable=False),
        sa.Column("access_token_ciphertext", sa.Text(), nullable=False),
        sa.Column("refresh_token_ciphertext", sa.Text(), nullable=False),
        sa.Column("access_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("refresh_expires_at", sa.DateTime(timezone=True)),
        sa.Column("connected_by", sa.String(36),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("last_sync_at", sa.DateTime(timezone=True)),
        sa.Column("last_error_code", sa.String(80)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('CONNECTED','REAUTH_REQUIRED','DISCONNECTED')",
                           name="ck_qbo_connection_status"),
        sa.CheckConstraint("environment IN ('sandbox','production')",
                           name="ck_qbo_connection_environment"),
    )
    op.create_index("ix_qbo_connection_status", "quickbooks_connections",
                    ["status", "created_at"])
    op.create_table(
        "quickbooks_object_maps",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("realm_id", sa.String(64), nullable=False),
        sa.Column("source_type", sa.String(30), nullable=False),
        sa.Column("source_id", sa.String(64), nullable=False),
        sa.Column("qbo_type", sa.String(30), nullable=False),
        sa.Column("qbo_id", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("realm_id", "source_type", "source_id",
                            name="uq_qbo_source_map"),
        sa.UniqueConstraint("realm_id", "qbo_type", "qbo_id",
                            name="uq_qbo_external_map"),
    )
    op.create_index("ix_qbo_map_source", "quickbooks_object_maps",
                    ["source_type", "source_id"])
    op.create_table(
        "quickbooks_sync_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("event_key", sa.String(180), nullable=False, unique=True),
        sa.Column("source_type", sa.String(30), nullable=False),
        sa.Column("source_id", sa.String(64), nullable=False),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True)),
        sa.Column("qbo_type", sa.String(30)),
        sa.Column("qbo_id", sa.String(64)),
        sa.Column("last_error_code", sa.String(80)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("synced_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("status IN ('PENDING','SYNCED','FAILED','BLOCKED')",
                           name="ck_qbo_sync_status"),
        sa.CheckConstraint("attempt_count >= 0", name="ck_qbo_sync_attempts"),
    )
    op.create_index("ix_qbo_sync_due", "quickbooks_sync_events",
                    ["status", "next_attempt_at", "created_at"])
    op.create_index("ix_qbo_sync_source", "quickbooks_sync_events",
                    ["source_type", "source_id"])

    if op.get_bind().dialect.name == "postgresql":
        # OAuth state hashes and encrypted refresh tokens are just as sensitive
        # as the outbound map/outbox. Apply RLS + FORCE to every QBO table.
        op.execute("ALTER TABLE quickbooks_oauth_states ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE quickbooks_oauth_states FORCE ROW LEVEL SECURITY")
        op.execute("""
            CREATE POLICY quickbooks_oauth_states_owner_service
            ON quickbooks_oauth_states FOR ALL
            USING (
                current_setting('kats.actor_role', true) IN ('OWNER','SUPER_ADMIN','SERVICE')
            ) WITH CHECK (
                current_setting('kats.actor_role', true) IN ('OWNER','SUPER_ADMIN','SERVICE')
            )
        """)
        # The encrypted company/token table is restricted to the connection
        # managers. Managers may create outbox events through normal invoicing
        # and payment review, but cannot read or manage the QBO connection.
        for table in ("quickbooks_connections",):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
            op.execute(f"""
                CREATE POLICY {table}_staff_service ON {table}
                FOR ALL USING (
                    current_setting('kats.actor_role', true) IN
                    ('OWNER','ACCOUNTANT','SUPER_ADMIN','SERVICE')
                ) WITH CHECK (
                    current_setting('kats.actor_role', true) IN
                    ('OWNER','ACCOUNTANT','SUPER_ADMIN','SERVICE')
                )
            """)
        # Managers create sync intents as part of normal financial operations.
        # Read APIs for sync history remain limited to Owner/Accountant/Admin.
        for table in ("quickbooks_object_maps", "quickbooks_sync_events"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
            op.execute(f"""
                CREATE POLICY {table}_staff_service ON {table}
                FOR ALL USING (
                    current_setting('kats.actor_role', true) IN
                    ('OWNER','MANAGER','ACCOUNTANT','SUPER_ADMIN','SERVICE')
                ) WITH CHECK (
                    current_setting('kats.actor_role', true) IN
                    ('OWNER','MANAGER','ACCOUNTANT','SUPER_ADMIN','SERVICE')
                )
            """)


def downgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP POLICY IF EXISTS quickbooks_oauth_states_owner_service ON quickbooks_oauth_states")
        op.execute("ALTER TABLE quickbooks_oauth_states DISABLE ROW LEVEL SECURITY")
        for table in ("quickbooks_sync_events", "quickbooks_object_maps", "quickbooks_connections"):
            op.execute(f"DROP POLICY IF EXISTS {table}_staff_service ON {table}")
            op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    op.drop_index("ix_qbo_sync_source", table_name="quickbooks_sync_events")
    op.drop_index("ix_qbo_sync_due", table_name="quickbooks_sync_events")
    op.drop_table("quickbooks_sync_events")
    op.drop_index("ix_qbo_map_source", table_name="quickbooks_object_maps")
    op.drop_table("quickbooks_object_maps")
    op.drop_index("ix_qbo_connection_status", table_name="quickbooks_connections")
    op.drop_table("quickbooks_connections")
    op.drop_index("ix_qbo_oauth_state_expiry", table_name="quickbooks_oauth_states")
    op.drop_table("quickbooks_oauth_states")
