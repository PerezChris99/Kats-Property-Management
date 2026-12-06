"""Index high-traffic list, filter, and substring-search paths.

The initial Neon deployment is empty, so these transactional index builds are
safe to apply with the normal Alembic chain. For later large production
databases, use a separately reviewed CONCURRENTLY migration.
"""
from alembic import op

revision = "0039_query_path_indexes"
down_revision = "0038_rent_advances"
branch_labels = None
depends_on = None

BTREE_INDEXES = (
    ("users", "ix_users_created_history", ("created_at", "id")),
    ("users", "ix_users_role_active_name", ("role", "is_active", "full_name", "id")),
    ("properties", "ix_properties_name_history", ("name", "id")),
    ("rooms", "ix_rooms_number_history", ("number", "id")),
    ("tenants", "ix_tenants_name_history", ("full_name", "id")),
    ("leases", "ix_leases_start_history", ("start_date", "id")),
    ("invoices", "ix_invoices_period_start", ("period_start",)),
    ("expenses", "ix_expenses_incurred_history", ("incurred_on", "id")),
    ("caretaker_assignments", "ix_assignments_assigned_history", ("assigned_at", "id")),
    ("inspections", "ix_inspections_history_seek", ("created_at", "id")),
)

TRIGRAM_INDEXES = (
    ("properties", "name", "ix_properties_name_trgm"),
    ("properties", "address", "ix_properties_address_trgm"),
    ("properties", "district", "ix_properties_district_trgm"),
    ("rooms", "number", "ix_rooms_number_trgm"),
    ("tenants", "full_name", "ix_tenants_full_name_trgm"),
    ("tenants", "phone", "ix_tenants_phone_trgm"),
    ("tenants", "email", "ix_tenants_email_trgm"),
    ("invoices", "invoice_number", "ix_invoices_number_trgm"),
    ("payments", "reference", "ix_payments_reference_trgm"),
    ("payments", "method", "ix_payments_method_trgm"),
    ("payments", "status", "ix_payments_status_trgm"),
    ("maintenance_requests", "title", "ix_maintenance_title_trgm"),
    ("maintenance_requests", "description", "ix_maintenance_description_trgm"),
    ("expenses", "category", "ix_expenses_category_trgm"),
    ("expenses", "description", "ix_expenses_description_trgm"),
)


def upgrade():
    for table, name, columns in BTREE_INDEXES:
        op.create_index(name, table, list(columns))

    if op.get_bind().dialect.name != "postgresql":
        return

    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    for table, column, name in TRIGRAM_INDEXES:
        op.execute(
            f'CREATE INDEX "{name}" ON "{table}" '
            f'USING gin ("{column}" gin_trgm_ops)'
        )


def downgrade():
    if op.get_bind().dialect.name == "postgresql":
        for _table, _column, name in reversed(TRIGRAM_INDEXES):
            op.execute(f'DROP INDEX IF EXISTS "{name}"')
    for table, name, _columns in reversed(BTREE_INDEXES):
        op.drop_index(name, table_name=table)
