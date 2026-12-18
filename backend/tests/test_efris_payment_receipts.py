from datetime import date, datetime, timezone

from app.extensions import db
from app.models import Property, Room, Tenant, Lease, Invoice, Payment
from app.extra_models import FiscalSubmission
from app.efris_gateway import enqueue_efris_payment, run_fiscal_batch, FiscalReply
from conftest import create_user


def _settled_payment_context():
    owner = create_user("efris-payment-owner@kats.test", "OWNER")
    tenant_user = create_user("efris-payment-tenant@kats.test", "TENANT")
    property_record = Property(
        name="EFRIS receipt property", address="Kampala", district="Kampala",
        property_type="RESIDENTIAL",
    )
    db.session.add(property_record)
    db.session.flush()
    room = Room(
        property_id=property_record.id, number="EFRIS-1",
        rent_ugx=500000, deposit_ugx=0,
    )
    tenant = Tenant(
        user_id=tenant_user.id, full_name=tenant_user.full_name,
        phone="+256700001111", email=tenant_user.email,
    )
    db.session.add_all([room, tenant])
    db.session.flush()
    lease = Lease(
        room_id=room.id, tenant_id=tenant.id,
        start_date=date(2026, 1, 1), end_date=date(2027, 1, 1),
        rent_ugx=500000, deposit_ugx=0, status="ACTIVE",
    )
    db.session.add(lease)
    db.session.flush()
    invoice = Invoice(
        invoice_number="KATS-EFRIS-RECEIPT-001",
        lease_id=lease.id, tenant_id=tenant.id,
        period_start=date(2026, 11, 1), period_end=date(2026, 11, 30),
        due_date=date(2026, 11, 5), total_ugx=500000, paid_ugx=100000,
        credit_ugx=0, status="PARTIALLY_PAID",
    )
    db.session.add(invoice)
    db.session.flush()
    pending = Payment(
        invoice_id=invoice.id, amount_ugx=100000, method="MOBILE_MONEY",
        idempotency_key="pending-payment-efris-001",
        created_by=owner.id, status="PENDING_PROVIDER",
    )
    settled = Payment(
        invoice_id=invoice.id, amount_ugx=100000, method="MOBILE_MONEY",
        idempotency_key="settled-payment-efris-001",
        created_by=owner.id, status="RECONCILED",
        settled_at=datetime(2026, 11, 5, 8, 30, tzinfo=timezone.utc),
    )
    db.session.add_all([pending, settled])
    db.session.flush()
    return invoice, pending, settled


def test_efris_payment_receipt_is_queued_only_after_reconciliation(app):
    with app.app_context():
        invoice, pending, settled = _settled_payment_context()
        no_event, queued = enqueue_efris_payment(pending, invoice)
        event, first = enqueue_efris_payment(settled, invoice)
        replay, second = enqueue_efris_payment(settled, invoice)
        db.session.commit()

        assert no_event is None and queued is False
        assert first is True and second is False
        assert event.id == replay.id
        assert event.document_type == "PAYMENT_RECEIPT"
        assert event.invoice_id == invoice.id
        assert event.payment_id == settled.id
        assert event.state == "PENDING_FISCALIZATION"
        assert db.session.query(FiscalSubmission).count() == 1


def test_efris_payment_receipt_cannot_be_accepted_by_an_unauthenticated_adapter_reply(app):
    class Adapter:
        def submit_payment_receipt(self, *, payment, invoice, idempotency_key):
            return FiscalReply(
                status="ACCEPTED",
                fiscal_document_number="UNTRUSTED-123",
                qr_payload="untrusted-payload",
                verification_url="https://ura.go.ug/verify/untrusted",
                provider_response_id="untrusted-response",
                authenticated=False,
            )

    with app.app_context():
        invoice, _pending, settled = _settled_payment_context()
        event, _ = enqueue_efris_payment(settled, invoice)
        db.session.commit()
        result = run_fiscal_batch(adapter=Adapter())
        db.session.refresh(event)
        assert result["processed"] == 1
        assert result["accepted"] == 0
        assert event.state == "RETRYING"
        assert event.fiscal_document_number is None
        assert event.qr_payload is None
