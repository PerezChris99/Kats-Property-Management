"""Extend private document RLS for profile images and assigned work-order quotes."""
from alembic import op

revision = "0046_document_profile_rls"
down_revision = "0045_recurring_tenancy_utilities"
branch_labels = None
depends_on = None


_POLICY = """
CREATE POLICY kats_document_scope ON documents
FOR ALL
USING (
    current_setting('kats.actor_role', true) IN
      ('SUPER_ADMIN','OWNER','MANAGER','ACCOUNTANT')
    OR (
      current_setting('kats.actor_role', true) = 'TENANT'
      AND tenant_id = NULLIF(current_setting('kats.actor_tenant_id', true), '')
    )
    OR (
      category = 'PROFILE_PHOTO'
      AND owner_user_id = NULLIF(current_setting('kats.actor_user_id', true), '')
    )
    OR (
      current_setting('kats.actor_role', true) = 'CARETAKER'
      AND category IN ('ROOM_PHOTO','INSPECTION','WORK_ORDER_QUOTE')
      AND room_id IS NOT NULL
      AND EXISTS (
        SELECT 1 FROM caretaker_assignments assignment
        WHERE assignment.room_id = documents.room_id
          AND assignment.caretaker_user_id =
             current_setting('kats.actor_user_id', true)
      )
    )
)
WITH CHECK (
    current_setting('kats.actor_role', true) IN
      ('SUPER_ADMIN','OWNER','MANAGER','ACCOUNTANT')
    OR (
      category = 'PROFILE_PHOTO'
      AND owner_user_id = NULLIF(current_setting('kats.actor_user_id', true), '')
      AND tenant_id IS NULL AND lease_id IS NULL AND room_id IS NULL
    )
    OR (
      current_setting('kats.actor_role', true) = 'TENANT'
      AND tenant_id = NULLIF(current_setting('kats.actor_tenant_id', true), '')
      AND category IN ('PAYMENT_PROOF','INSPECTION','LEASE')
    )
    OR (
      current_setting('kats.actor_role', true) = 'CARETAKER'
      AND category IN ('ROOM_PHOTO','INSPECTION','WORK_ORDER_QUOTE')
      AND room_id IS NOT NULL
      AND EXISTS (
        SELECT 1 FROM caretaker_assignments assignment
        WHERE assignment.room_id = documents.room_id
          AND assignment.caretaker_user_id =
             current_setting('kats.actor_user_id', true)
      )
    )
)
"""


def upgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP POLICY IF EXISTS kats_document_scope ON documents")
        op.execute(_POLICY)


def downgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP POLICY IF EXISTS kats_document_scope ON documents")
        op.execute("""
            CREATE POLICY kats_document_scope ON documents
            FOR ALL
            USING (
                current_setting('kats.actor_role', true) IN
                  ('SUPER_ADMIN','OWNER','MANAGER','ACCOUNTANT')
                OR (
                  current_setting('kats.actor_role', true) = 'TENANT'
                  AND tenant_id = NULLIF(current_setting('kats.actor_tenant_id', true), '')
                )
                OR (
                  current_setting('kats.actor_role', true) = 'CARETAKER'
                  AND category IN ('ROOM_PHOTO','INSPECTION')
                  AND room_id IS NOT NULL
                  AND EXISTS (
                    SELECT 1 FROM caretaker_assignments assignment
                    WHERE assignment.room_id = documents.room_id
                      AND assignment.caretaker_user_id =
                         current_setting('kats.actor_user_id', true)
                  )
                )
            )
            WITH CHECK (
                current_setting('kats.actor_role', true) IN
                  ('SUPER_ADMIN','OWNER','MANAGER','ACCOUNTANT')
                OR (
                  current_setting('kats.actor_role', true) = 'TENANT'
                  AND tenant_id = NULLIF(current_setting('kats.actor_tenant_id', true), '')
                  AND category IN ('PAYMENT_PROOF','INSPECTION','LEASE')
                )
                OR (
                  current_setting('kats.actor_role', true) = 'CARETAKER'
                  AND category IN ('ROOM_PHOTO','INSPECTION')
                  AND room_id IS NOT NULL
                  AND EXISTS (
                    SELECT 1 FROM caretaker_assignments assignment
                    WHERE assignment.room_id = documents.room_id
                      AND assignment.caretaker_user_id =
                         current_setting('kats.actor_user_id', true)
                  )
                )
            )
        """)
