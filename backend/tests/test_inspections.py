from datetime import date, timedelta
from app.extensions import db
from app.models import (
    Property, Room, Tenant, Lease, User, RoomStateHistory, RefreshSession, new_id,
)
from app.communication_models import TenantCommunicationRecipient
from conftest import create_user, auth_client, csrf


def test_termination_sends_notice_without_inspection_and_revokes_final_tenant_access(app):
    manager = create_user("inspections-manager@kats.test", "MANAGER")
    tenant_user = create_user("inspections-tenant@kats.test", "TENANT")
    property_record = Property(
        name="Lease Building", address="Kampala", district="Kampala",
        property_type="RESIDENTIAL",
    )
    db.session.add(property_record)
    db.session.flush()
    room = Room(property_id=property_record.id, number="R1",
                rent_ugx=150000, status="OCCUPIED")
    tenant = Tenant(
        user_id=tenant_user.id, full_name="Tenant",
        phone="+256780000000", email=tenant_user.email,
    )
    db.session.add_all([room, tenant])
    db.session.flush()
    lease = Lease(
        room_id=room.id, tenant_id=tenant.id,
        start_date=date(2026, 1, 1), end_date=date(2027, 1, 1),
        rent_ugx=150000, status="ACTIVE",
    )
    session = RefreshSession(
        user_id=tenant_user.id, token_jti=new_id(),
        expires_at=tenant_user.created_at + timedelta(days=7),
    )
    db.session.add_all([lease, session])
    db.session.commit()

    staff = auth_client(app, manager)
    tenant_client = auth_client(app, tenant_user)
    response = staff.post(
        "/api/v1/leases/" + lease.id + "/terminate",
        headers=csrf(staff),
        json={"reason": "Material breach of the tenancy agreement"},
    )
    assert response.status_code == 200, response.json
    assert response.json["lease"]["status"] == "TERMINATED"
    assert response.json["room"]["status"] == "CLEANING"
    assert response.json["account_access_revoked"] is True
    assert response.json["email_queued"] is True
    assert db.session.get(Lease, lease.id).status == "TERMINATED"
    account = db.session.get(User, tenant_user.id)
    assert account.is_active is False
    assert account.session_version == 1
    assert db.session.get(RefreshSession, session.id).revoked_at is not None
    assert db.session.query(RoomStateHistory).filter_by(room_id=room.id).count() == 1
    assert db.session.query(TenantCommunicationRecipient).filter_by(
        communication_id=response.json["communication"]["id"]
    ).count() == 1

    # Old credentials are invalid after termination; the notice remains durable.
    assert tenant_client.get("/api/v1/auth/me").status_code == 403
    repeated = staff.post(
        "/api/v1/leases/" + lease.id + "/terminate",
        headers=csrf(staff),
        json={"reason": "Repeated command"},
    )
    assert repeated.status_code == 200
    assert repeated.json["communication"]["id"] == response.json["communication"]["id"]
    assert db.session.query(RoomStateHistory).filter_by(room_id=room.id).count() == 1


def test_terminating_one_of_multiple_active_tenancies_preserves_tenant_login(app):
    manager = create_user("multi-owner@kats.test", "MANAGER")
    tenant_user = create_user("multi-tenant@kats.test", "TENANT")
    property_record = Property(name="Properties", address="Kampala",
                               district="Kampala", property_type="COMMERCIAL")
    db.session.add(property_record)
    db.session.flush()
    rooms = [Room(property_id=property_record.id, number=f"U-{n}",
                  rent_ugx=250000, deposit_ugx=0, status="OCCUPIED")
             for n in (1, 2)]
    tenant = Tenant(user_id=tenant_user.id, full_name="Multi Tenant",
                    phone="0700000001", email=tenant_user.email)
    db.session.add_all(rooms + [tenant])
    db.session.flush()
    leases = [Lease(
        tenant_id=tenant.id, room_id=room.id,
        start_date=date.today() - timedelta(days=30),
        end_date=date.today() + timedelta(days=300),
        rent_ugx=250000, deposit_ugx=0, due_day=1, status="ACTIVE",
    ) for room in rooms]
    db.session.add_all(leases)
    db.session.commit()

    staff = auth_client(app, manager)
    response = staff.post(
        f"/api/v1/leases/{leases[0].id}/terminate",
        headers=csrf(staff),
        json={"reason": "Lease ended by mutual agreement"},
    )
    assert response.status_code == 200, response.json
    assert response.json["account_access_revoked"] is False
    assert db.session.get(User, tenant_user.id).is_active is True


def test_tenant_account_can_be_suspended_and_restored_with_recorded_notice(app):
    manager = create_user("tenant-status-manager@kats.test", "MANAGER")
    tenant_user = create_user("tenant-status-user@kats.test", "TENANT")
    tenant = Tenant(
        user_id=tenant_user.id, full_name=tenant_user.full_name,
        phone="0700000002", email=tenant_user.email,
    )
    db.session.add(tenant)
    tenant_user.session_version = 1
    db.session.commit()

    client = auth_client(app, manager)
    suspended = client.post(
        f"/api/v1/tenants/{tenant.id}/account/status",
        headers=csrf(client),
        json={"is_active": False, "reason": "Repeated breach of house rules"},
    )
    assert suspended.status_code == 200, suspended.json
    assert suspended.json["user"]["is_active"] is False
    suspended_id = suspended.json["communication"]["id"]
    assert db.session.query(TenantCommunicationRecipient).filter_by(
        communication_id=suspended_id
    ).one().email_status == "PENDING"

    restored = client.post(
        f"/api/v1/tenants/{tenant.id}/account/status",
        headers=csrf(client),
        json={"is_active": True, "reason": "Review completed and access restored"},
    )
    assert restored.status_code == 200, restored.json
    assert restored.json["user"]["is_active"] is True
    assert db.session.get(User, tenant_user.id).session_version == 3


def test_unaccepted_tenant_invitation_cannot_be_activated_manually(app):
    manager = create_user("tenant-pending-manager@kats.test", "MANAGER")
    tenant_user = create_user("tenant-pending-user@kats.test", "TENANT")
    tenant = Tenant(
        user_id=tenant_user.id, full_name=tenant_user.full_name,
        phone="0700000003", email=tenant_user.email,
    )
    db.session.add(tenant)
    db.session.commit()
    client = auth_client(app, manager)
    response = client.post(
        f"/api/v1/tenants/{tenant.id}/account/status",
        headers=csrf(client),
        json={"is_active": True, "reason": "Manual enable requested"},
    )
    assert response.status_code == 409
