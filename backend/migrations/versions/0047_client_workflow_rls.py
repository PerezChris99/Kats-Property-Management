"""Force row-level security on new communications and QuickBooks records."""
from alembic import op

revision = "0047_client_workflow_rls"
down_revision = "0046_document_profile_rls"
branch_labels = None
depends_on = None


def upgrade():
    if op.get_bind().dialect.name != "postgresql":
        return

    # FORCE RLS prevents the application table owner from bypassing these
    # policies. Celery's trusted worker scope and the state-verified Intuit
    # callback use the narrow SERVICE actor set in document_rls.py.
    for table in (
        "tenant_communications",
        "tenant_communication_recipients",
        "quickbooks_oauth_states",
        "quickbooks_connections",
        "quickbooks_object_maps",
        "quickbooks_sync_events",
    ):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")

    # Existing communication policies remain the authorization boundary.
    # QuickBooks OAuth state is writable only by the owner/super-admin or
    # the server-side single-use OAuth callback.
    op.execute("""
        CREATE POLICY quickbooks_oauth_state_owner_service
        ON quickbooks_oauth_states
        FOR ALL
        USING (
            current_setting('kats.actor_role', true) IN
            ('OWNER','SUPER_ADMIN','SERVICE')
        )
        WITH CHECK (
            current_setting('kats.actor_role', true) IN
            ('OWNER','SUPER_ADMIN','SERVICE')
        )
    """)

    # Token ciphertext is never exposed by an API serializer. Only owner,
    # super-admin and the trusted worker/callback can mutate the connection.
    op.execute("""
        CREATE POLICY quickbooks_connections_read
        ON quickbooks_connections
        FOR SELECT
        USING (
            current_setting('kats.actor_role', true) IN
            ('OWNER','SUPER_ADMIN','ACCOUNTANT','SERVICE')
        )
    """)
    op.execute("""
        CREATE POLICY quickbooks_connections_write
        ON quickbooks_connections
        FOR ALL
        USING (
            current_setting('kats.actor_role', true) IN
            ('OWNER','SUPER_ADMIN','SERVICE')
        )
        WITH CHECK (
            current_setting('kats.actor_role', true) IN
            ('OWNER','SUPER_ADMIN','SERVICE')
        )
    """)


def downgrade():
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("DROP POLICY IF EXISTS quickbooks_connections_write ON quickbooks_connections")
    op.execute("DROP POLICY IF EXISTS quickbooks_connections_read ON quickbooks_connections")
    op.execute("DROP POLICY IF EXISTS quickbooks_oauth_state_owner_service ON quickbooks_oauth_states")
    for table in (
        "quickbooks_sync_events",
        "quickbooks_object_maps",
        "quickbooks_connections",
        "quickbooks_oauth_states",
        "tenant_communication_recipients",
        "tenant_communications",
    ):
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
