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



def test_quickbooks_oauth_tokens_and_sync_records_are_forced_under_postgres_rls():
    from pathlib import Path
    migration = (Path(__file__).resolve().parents[1]
                 / "migrations" / "versions" / "0043_quickbooks_sync.py").read_text()
    # OAuth state has its own strict one-time callback policy.
    for statement in (
        "ALTER TABLE quickbooks_oauth_states ENABLE ROW LEVEL SECURITY",
        "ALTER TABLE quickbooks_oauth_states FORCE ROW LEVEL SECURITY",
    ):
        assert statement in migration
    # Connections are restricted to users allowed to link/manage a company.
    assert 'for table in ("quickbooks_connections",)' in migration
    # Managers may create outbox entries via billing/payment routes, but the
    # public API does not grant them the QuickBooks sync-history endpoints.
    assert 'for table in ("quickbooks_object_maps", "quickbooks_sync_events")' in migration
    assert "ALTER TABLE {table} ENABLE ROW LEVEL SECURITY" in migration
    assert "ALTER TABLE {table} FORCE ROW LEVEL SECURITY" in migration
    assert "('OWNER','SUPER_ADMIN','SERVICE')" in migration
    assert "('OWNER','ACCOUNTANT','SUPER_ADMIN','SERVICE')" in migration
    assert "('OWNER','MANAGER','ACCOUNTANT','SUPER_ADMIN','SERVICE')" in migration
