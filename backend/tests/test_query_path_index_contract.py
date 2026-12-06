"""Database query-path index and pagination regression contracts."""
from pathlib import Path

from app.models import (
    CaretakerAssignment,
    Expense,
    Inspection,
    Invoice,
    Lease,
    Property,
    Room,
    Tenant,
    User,
)


ROOT = Path(__file__).resolve().parents[2]


def _indexes(model):
    return {index.name for index in model.__table__.indexes}


def test_high_traffic_list_orders_have_matching_btree_indexes():
    required = {
        User: {
            "ix_users_created_history",
            "ix_users_role_active_name",
        },
        Property: {"ix_properties_name_history"},
        Room: {"ix_rooms_number_history"},
        Tenant: {"ix_tenants_name_history"},
        Lease: {"ix_leases_start_history"},
        Invoice: {"ix_invoices_period_start"},
        Expense: {"ix_expenses_incurred_history"},
        CaretakerAssignment: {"ix_assignments_assigned_history"},
        Inspection: {"ix_inspections_history_seek"},
    }
    for model, expected in required.items():
        assert expected <= _indexes(model), model.__tablename__


def test_postgres_migration_adds_trigram_indexes_for_ilike_search():
    migration = (
        ROOT / "backend" / "migrations" / "versions" /
        "0039_query_path_indexes.py"
    ).read_text(encoding="utf-8")
    assert 'CREATE EXTENSION IF NOT EXISTS pg_trgm' in migration
    assert 'USING gin ("{column}" gin_trgm_ops)' in migration
    for expected in (
        "ix_properties_name_trgm",
        "ix_properties_address_trgm",
        "ix_properties_district_trgm",
        "ix_rooms_number_trgm",
        "ix_tenants_full_name_trgm",
        "ix_tenants_phone_trgm",
        "ix_tenants_email_trgm",
        "ix_invoices_number_trgm",
        "ix_payments_reference_trgm",
        "ix_payments_method_trgm",
        "ix_payments_status_trgm",
        "ix_maintenance_title_trgm",
        "ix_maintenance_description_trgm",
        "ix_expenses_category_trgm",
        "ix_expenses_description_trgm",
    ):
        assert expected in migration


def test_paginated_list_sorting_is_deterministic():
    source = (ROOT / "backend" / "app" / "api.py").read_text(encoding="utf-8")
    for expected in (
        "query.order_by(Property.name, Property.id)",
        "query.order_by(Room.number, Room.id)",
        "Invoice.created_at.desc(), Invoice.id.desc()",
        "Payment.created_at.desc(), Payment.id.desc()",
        "MaintenanceRequest.created_at.desc(), MaintenanceRequest.id.desc()",
        "AuditLog.created_at.desc(), AuditLog.id.desc()",
        "CaretakerAssignment.assigned_at.desc(), CaretakerAssignment.id.desc()",
        "User.created_at.desc(), User.id.desc()",
        "Inspection.created_at.desc(), Inspection.id.desc()",
    ):
        assert expected in source, expected


def test_provisioning_checks_search_indexes_rate_limits_and_forced_rls():
    source = (ROOT / "ops" / "setup_mukono_neon_demo.py").read_text(encoding="utf-8")
    assert "def assert_database_performance_ready(connection)" in source
    assert "ix_rate_limit_counters_expires_at" in source
    assert "pg_trgm" in source
    assert "relforcerowsecurity" in source
    assert "assert_database_performance_ready(connection)" in source
