from datetime import date

from app.extensions import db
from app.models import Property, Room, Tenant, Lease, Invoice, InvoiceLine, Payment
from app.payment_reasons import validate_payment_reason, default_payment_reason
from conftest import create_user, auth_client, csrf


def _itemized_invoice():
    prop = Property(name="Reason test", address="Kampala", district="Kampala",
                    property_type="RESIDENTIAL")
    db.session.add(prop)
    db.session.flush()
    room = Room(property_id=prop.id, number="R-1", rent_ugx=300000, deposit_ugx=0)
    tenant = Tenant(full_name="Reason tenant", phone="0700000000")
    db.session.add_all([room, tenant])
    db.session.flush()
    lease = Lease(
        room_id=room.id, tenant_id=tenant.id,
        start_date=date(2026, 1, 1), end_date=date(2027, 1, 1),
        rent_ugx=300000, deposit_ugx=0,
    )
    db.session.add(lease)
    db.session.flush()
    invoice = Invoice(
        invoice_number="KATS-PAYMENT-REASON",
        lease_id=lease.id, tenant_id=tenant.id,
        period_start=date(2026, 11, 1), period_end=date(2026, 11, 30),
        due_date=date(2026, 11, 5), total_ugx=375000,
    )
    db.session.add(invoice)
    db.session.flush()
    db.session.add_all([
        InvoiceLine(invoice_id=invoice.id, description="November rent",
                    charge_type="RENT", quantity=1,
                    unit_price_ugx=300000, amount_ugx=300000),
        InvoiceLine(invoice_id=invoice.id, description="Water usage",
                    charge_type="WATER", quantity=1,
                    unit_price_ugx=25000, amount_ugx=25000),
        InvoiceLine(invoice_id=invoice.id, description="Garbage collection",
                    charge_type="GARBAGE", quantity=1,
                    unit_price_ugx=50000, amount_ugx=50000),
    ])
    db.session.commit()
    return invoice


def test_payment_reason_must_match_an_itemized_invoice(app):
    with app.app_context():
        invoice = _itemized_invoice()
        assert default_payment_reason(invoice.id) is None
        assert validate_payment_reason(invoice.id, "RENT") is None
        assert validate_payment_reason(invoice.id, "WATER") is None
        assert validate_payment_reason(invoice.id, "GARBAGE") is None
        assert validate_payment_reason(invoice.id, "INTERNET") is not None
        assert validate_payment_reason(invoice.id, "UNALLOCATED") is not None
        assert validate_payment_reason(invoice.id, "UNKNOWN") is not None


def test_manual_payment_records_selected_reason_and_idempotency_includes_it(app):
    owner = create_user("payment-reason-owner@kats.test", "OWNER")
    with app.app_context():
        invoice = _itemized_invoice()
        invoice_id = invoice.id
    client = auth_client(app, owner)
    payload = {
        "invoice_id": invoice_id, "method": "CASH", "amount_ugx": 25000,
        "charge_type": "WATER", "idempotency_key": "water-charge-001",
    }
    first = client.post("/api/v1/payments/manual", headers=csrf(client), json=payload)
    assert first.status_code == 201, first.json
    assert first.json["payment"]["charge_type"] == "WATER"
    conflict = client.post(
        "/api/v1/payments/manual", headers=csrf(client),
        json=dict(payload, charge_type="GARBAGE"),
    )
    assert conflict.status_code == 409
    with app.app_context():
        saved = db.session.query(Payment).filter_by(idempotency_key="water-charge-001").one()
        assert saved.charge_type == "WATER"


def test_unitemized_legacy_invoice_uses_explicit_unallocated_reason(app):
    prop = Property(name="Legacy invoice", address="Kampala", district="Kampala")
    db.session.add(prop)
    db.session.flush()
    room = Room(property_id=prop.id, number="OLD-1", rent_ugx=100000, deposit_ugx=0)
    tenant = Tenant(full_name="Old tenant", phone="0700000001")
    db.session.add_all([room, tenant])
    db.session.flush()
    lease = Lease(
        room_id=room.id, tenant_id=tenant.id,
        start_date=date(2026, 1, 1), end_date=date(2027, 1, 1),
        rent_ugx=100000, deposit_ugx=0,
    )
    db.session.add(lease)
    db.session.flush()
    invoice = Invoice(
        invoice_number="KATS-LEGACY-REASON", lease_id=lease.id, tenant_id=tenant.id,
        period_start=date(2026, 11, 1), period_end=date(2026, 11, 30),
        due_date=date(2026, 11, 5), total_ugx=100000,
    )
    db.session.add(invoice)
    db.session.commit()
    assert default_payment_reason(invoice.id) == "UNALLOCATED"
    assert validate_payment_reason(invoice.id, "UNALLOCATED") is None
    assert validate_payment_reason(invoice.id, "RENT") is not None
