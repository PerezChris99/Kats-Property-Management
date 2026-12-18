from datetime import date, timedelta
from app.extensions import db
from app.models import Property, Room, Tenant, Lease, Invoice
from app.communication_models import TenantCommunicationRecipient
from app.extra_models import Notification
from app.notifications import rent_reminder_run
from conftest import auth_client, create_user, csrf


def _active_tenant(app, user, *, property_type="RESIDENTIAL"):
    property_record = Property(
        name="Kampala block", address="Kampala", district="Kampala",
        property_type=property_type,
    )
    db.session.add(property_record)
    db.session.flush()
    room = Room(property_id=property_record.id, number="A-1",
                rent_ugx=500000, deposit_ugx=0)
    tenant = Tenant(user_id=user.id, full_name=user.full_name,
                    phone="0700000000", email=user.email)
    db.session.add_all([room, tenant])
    db.session.flush()
    lease = Lease(tenant_id=tenant.id, room_id=room.id,
                  start_date=date.today() - timedelta(days=30),
                  end_date=date.today() + timedelta(days=330),
                  rent_ugx=500000, deposit_ugx=0, due_day=1, status="ACTIVE")
    db.session.add(lease)
    db.session.commit()
    return property_record, tenant, lease


def test_property_type_validation_and_persistence(app):
    owner = create_user("property-owner@kats.test", "OWNER")
    client = auth_client(app, owner)
    invalid = client.post("/api/v1/properties", headers=csrf(client), json={
        "name": "Bad type", "address": "Kampala", "district": "Kampala",
        "property_type": "INDUSTRIAL",
    })
    assert invalid.status_code == 400
    created = client.post("/api/v1/properties", headers=csrf(client), json={
        "name": "Office block", "address": "Kampala", "district": "Kampala",
        "property_type": "COMMERCIAL",
    })
    assert created.status_code == 201
    assert created.json["property"]["property_type"] == "COMMERCIAL"


def test_communications_target_active_tenancies_and_track_acknowledgements(app):
    owner = create_user("notice-owner@kats.test", "OWNER")
    tenant_user = create_user("tenant-one@kats.test", "TENANT")
    other_user = create_user("tenant-two@kats.test", "TENANT")
    with app.app_context():
        _property, tenant, _lease = _active_tenant(app, tenant_user)
        _other_property, other_tenant, _other_lease = _active_tenant(
            app, other_user, property_type="COMMERCIAL"
        )
        tenant_id, other_id = tenant.id, other_tenant.id

    owner_client = auth_client(app, owner)
    sent = owner_client.post("/api/v1/communications", headers=csrf(owner_client), json={
        "audience": "RESIDENTIAL", "subject": "Water interruption",
        "body": "Water service will be interrupted tomorrow.",
    })
    assert sent.status_code == 201, sent.json
    communication_id = sent.json["communication"]["id"]
    assert sent.json["recipient_count"] == 1

    tenant_client = auth_client(app, tenant_user)
    own = tenant_client.get("/api/v1/communications")
    assert own.status_code == 200
    assert [item["id"] for item in own.json["items"]] == [communication_id]
    ack = tenant_client.post(
        f"/api/v1/communications/{communication_id}/acknowledge",
        headers=csrf(tenant_client), json={},
    )
    assert ack.status_code == 200

    other_client = auth_client(app, other_user)
    other = other_client.get("/api/v1/communications")
    assert other.status_code == 200
    assert other.json["items"] == []

    owner_rows = owner_client.get("/api/v1/communications")
    row = next(item for item in owner_rows.json["items"] if item["id"] == communication_id)
    assert row["recipient_count"] == 1
    assert row["acknowledged_count"] == 1
    with app.app_context():
        recipient = db.session.query(TenantCommunicationRecipient).filter_by(
            communication_id=communication_id, tenant_id=tenant_id
        ).one()
        assert recipient.acknowledged_at is not None
        assert db.session.query(TenantCommunicationRecipient).filter_by(
            communication_id=communication_id, tenant_id=other_id
        ).count() == 0


def test_non_staff_cannot_send_landlord_communications(app):
    tenant_user = create_user("tenant-sender@kats.test", "TENANT")
    client = auth_client(app, tenant_user)
    response = client.post("/api/v1/communications", headers=csrf(client), json={
        "audience": "ALL", "subject": "Not allowed", "body": "No",
    })
    assert response.status_code == 403


def test_rent_reminders_queue_both_in_app_and_email(app):
    tenant_user = create_user("reminder-tenant@kats.test", "TENANT")
    with app.app_context():
        _property, _tenant, lease = _active_tenant(app, tenant_user)
        due = date.today()
        invoice = Invoice(
            invoice_number="KATS-REMINDER-001", lease_id=lease.id,
            tenant_id=lease.tenant_id, period_start=due.replace(day=1),
            period_end=due, due_date=due, total_ugx=500000, paid_ugx=0,
            credit_ugx=0, status="ISSUED",
        )
        db.session.add(invoice)
        db.session.commit()
        result = rent_reminder_run(today=due)
        assert result["notified"] == 2
        channels = {row.channel for row in db.session.query(Notification).all()}
        assert channels == {"IN_APP", "EMAIL"}
