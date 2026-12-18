"""Add property classification and auditable tenant communications."""
from alembic import op
import sqlalchemy as sa

revision = "0041_client_communications"
down_revision = "0040_remove_mfa_columns"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("properties", naming_convention={
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        }) as batch:
        batch.add_column(sa.Column(
            "property_type", sa.String(20), nullable=False, server_default="RESIDENTIAL"
        ))
        batch.create_check_constraint(
            "ck_property_type",
            "property_type IN ('RESIDENTIAL','COMMERCIAL')",
        )
    op.create_table(
        "tenant_communications",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("subject", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("audience", sa.String(20), nullable=False),
        sa.Column("property_id", sa.String(36),
                  sa.ForeignKey("properties.id", ondelete="RESTRICT")),
        sa.Column("created_by", sa.String(36),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "audience IN ('ALL','RESIDENTIAL','COMMERCIAL','INDIVIDUAL')",
            name="ck_communication_audience",
        ),
    )
    op.create_index("ix_communications_created", "tenant_communications",
                    ["created_at", "id"])
    op.create_table(
        "tenant_communication_recipients",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("communication_id", sa.String(36),
                  sa.ForeignKey("tenant_communications.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", sa.String(36),
                  sa.ForeignKey("tenants.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("tenant_user_id", sa.String(36),
                  sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("email_address", sa.String(254)),
        sa.Column("email_status", sa.String(20), nullable=False, server_default="PENDING"),
        sa.Column("email_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error_code", sa.String(80)),
        sa.Column("email_sent_at", sa.DateTime(timezone=True)),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("communication_id", "tenant_id",
                            name="uq_communication_tenant"),
        sa.CheckConstraint(
            "email_status IN ('PENDING','SENT','FAILED','SKIPPED')",
            name="ck_communication_email_state",
        ),
        sa.CheckConstraint("email_attempts >= 0",
                           name="ck_communication_email_attempts"),
    )
    op.create_index("ix_communication_recipient_tenant",
                    "tenant_communication_recipients", ["tenant_id", "created_at"])
    op.create_index("ix_communication_email_queue",
                    "tenant_communication_recipients", ["email_status", "created_at"])

    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE tenant_communications ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE tenant_communication_recipients ENABLE ROW LEVEL SECURITY")
        op.execute("""
            CREATE POLICY tenant_communications_read ON tenant_communications
            FOR SELECT USING (
                current_setting('kats.actor_role', true) IN
                    ('OWNER','MANAGER','SUPER_ADMIN','SERVICE')
                OR EXISTS (
                    SELECT 1 FROM tenant_communication_recipients recipient
                    WHERE recipient.communication_id = tenant_communications.id
                      AND recipient.tenant_id =
                          NULLIF(current_setting('kats.actor_tenant_id', true), '')
                )
            )
        """)
        op.execute("""
            CREATE POLICY tenant_communications_write ON tenant_communications
            FOR ALL USING (
                current_setting('kats.actor_role', true) IN
                    ('OWNER','MANAGER','SUPER_ADMIN','SERVICE')
            ) WITH CHECK (
                current_setting('kats.actor_role', true) IN
                    ('OWNER','MANAGER','SUPER_ADMIN','SERVICE')
            )
        """)
        op.execute("""
            CREATE POLICY tenant_communication_recipients_staff ON tenant_communication_recipients
            FOR ALL USING (
                current_setting('kats.actor_role', true) IN
                    ('OWNER','MANAGER','SUPER_ADMIN','SERVICE')
            ) WITH CHECK (
                current_setting('kats.actor_role', true) IN
                    ('OWNER','MANAGER','SUPER_ADMIN','SERVICE')
            )
        """)
        op.execute("""
            CREATE POLICY tenant_communication_recipients_tenant_read ON tenant_communication_recipients
            FOR SELECT USING (
                current_setting('kats.actor_role', true) = 'TENANT'
                AND tenant_id = NULLIF(current_setting('kats.actor_tenant_id', true), '')
            )
        """)
        op.execute("""
            CREATE POLICY tenant_communication_recipients_tenant_ack ON tenant_communication_recipients
            FOR UPDATE USING (
                current_setting('kats.actor_role', true) = 'TENANT'
                AND tenant_id = NULLIF(current_setting('kats.actor_tenant_id', true), '')
            ) WITH CHECK (
                current_setting('kats.actor_role', true) = 'TENANT'
                AND tenant_id = NULLIF(current_setting('kats.actor_tenant_id', true), '')
            )
        """)


def downgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP POLICY IF EXISTS tenant_communication_recipients_tenant_ack ON tenant_communication_recipients")
        op.execute("DROP POLICY IF EXISTS tenant_communication_recipients_tenant_read ON tenant_communication_recipients")
        op.execute("DROP POLICY IF EXISTS tenant_communication_recipients_staff ON tenant_communication_recipients")
        op.execute("DROP POLICY IF EXISTS tenant_communications_write ON tenant_communications")
        op.execute("DROP POLICY IF EXISTS tenant_communications_read ON tenant_communications")
        op.execute("ALTER TABLE tenant_communication_recipients DISABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE tenant_communications DISABLE ROW LEVEL SECURITY")
    op.drop_index("ix_communication_email_queue", table_name="tenant_communication_recipients")
    op.drop_index("ix_communication_recipient_tenant", table_name="tenant_communication_recipients")
    op.drop_table("tenant_communication_recipients")
    op.drop_index("ix_communications_created", table_name="tenant_communications")
    op.drop_table("tenant_communications")
    with op.batch_alter_table("properties", naming_convention={
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        }) as batch:
        batch.drop_constraint("ck_property_type", type_="check")
        batch.drop_column("property_type")
