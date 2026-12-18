from datetime import datetime, timezone
from types import SimpleNamespace

from app.extensions import db
from app.quickbooks_models import QuickBooksSyncEvent
from app.quickbooks import enqueue_invoice, enqueue_payment, enqueue_expense, _ensure_customer


def test_invoice_outbox_enqueue_is_idempotent(app):
    invoice = SimpleNamespace(id="invoice-001")
    with app.app_context():
        first, created_first = enqueue_invoice(invoice)
        second, created_second = enqueue_invoice(invoice)
        db.session.commit()
        assert created_first is True
        assert created_second is False
        assert first.id == second.id
        assert first.event_key == "INVOICE:invoice-001:CREATE_INVOICE:v1"
        assert db.session.query(QuickBooksSyncEvent).count() == 1


def test_only_reconciled_payments_are_queued(app):
    pending = SimpleNamespace(id="payment-pending", status="PENDING_REVIEW", settled_at=None)
    verified = SimpleNamespace(
        id="payment-settled", status="RECONCILED",
        settled_at=datetime.now(timezone.utc),
    )
    with app.app_context():
        no_event, created_pending = enqueue_payment(pending)
        event, created_verified = enqueue_payment(verified)
        db.session.commit()
        assert no_event is None
        assert created_pending is False
        assert created_verified is True
        assert event.source_id == "payment-settled"
        assert db.session.query(QuickBooksSyncEvent).count() == 1


def test_only_approved_owner_expenses_are_queued(app):
    pending = SimpleNamespace(id="expense-pending", status="PENDING_APPROVAL")
    approved = SimpleNamespace(id="expense-approved", status="APPROVED")
    with app.app_context():
        no_event, created_pending = enqueue_expense(pending)
        event, created_approved = enqueue_expense(approved)
        db.session.commit()
        assert no_event is None
        assert created_pending is False
        assert created_approved is True
        assert event.source_type == "EXPENSE"
        assert event.source_id == "expense-approved"
        assert db.session.query(QuickBooksSyncEvent).count() == 1


def test_customer_display_names_are_unique_and_deterministic(app, monkeypatch):
    from app import quickbooks
    calls = []
    monkeypatch.setattr(quickbooks, "_map", lambda *args: None)
    monkeypatch.setattr(quickbooks, "_qbo_call", lambda *args, **kwargs: (
        calls.append(kwargs["body"]) or {"Customer": {"Id": "987"}}
    ))
    monkeypatch.setattr(quickbooks, "_save_map", lambda *args: None)
    tenant = SimpleNamespace(
        id="12345678-0000-0000-0000-000000000000",
        full_name="Jane Tenant", email="jane@example.test",
    )
    with app.app_context():
        first = _ensure_customer(SimpleNamespace(realm_id="realm-01"), tenant)
        second = _ensure_customer(SimpleNamespace(realm_id="realm-01"), tenant)
        assert first == second == "987"
        assert calls[0]["DisplayName"] == "Jane Tenant (12345678)"


def test_quickbooks_outbox_rls_is_scoped_and_connection_rls_is_owned_by_workflow_migration():
    from pathlib import Path

    versions = Path(__file__).resolve().parents[1] / "migrations" / "versions"
    outbox_migration = (versions / "0043_quickbooks_sync.py").read_text()
    workflow_migration = (versions / "0047_client_workflow_rls.py").read_text()

    assert 'for table in ("quickbooks_object_maps", "quickbooks_sync_events")' in outbox_migration
    assert 'op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")' in outbox_migration
    assert 'op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")' in outbox_migration
    assert "('OWNER','MANAGER','ACCOUNTANT','SUPER_ADMIN','SERVICE')" in outbox_migration

    # 0047 applies ENABLE/FORCE through one shared migration loop. Verify
    # the concrete QuickBooks tables are in that loop rather than expecting
    # Python f-strings to contain their runtime-expanded SQL text.
    workflow_table_block = workflow_migration.split("for table in (", 1)[1].split("):", 1)[0]
    for table in (
        "tenant_communications",
        "tenant_communication_recipients",
        "quickbooks_oauth_states",
        "quickbooks_connections",
        "quickbooks_object_maps",
        "quickbooks_sync_events",
    ):
        assert f'"{table}"' in workflow_table_block

    assert 'op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")' in workflow_migration
    assert 'op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")' in workflow_migration
    assert "('OWNER','SUPER_ADMIN','SERVICE')" in workflow_migration
    assert "quickbooks_connections_write" in workflow_migration
