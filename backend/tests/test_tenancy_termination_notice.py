from datetime import date, timedelta
from app.extensions import db
from app.models import Property, Room, Tenant, Lease, User, RefreshSession
from app.communication_models import TenantCommunicationRecipient
from app.models import new_id
from conftest import auth_client, create_user, csrf


def test_termination_queues_notice_and_revokes_final_tenant_account(app):
    owner = create_user("terminating-owner@kats.test", "OWNER")
    tenant_user = create_user("terminated-tenant@kats.test", "TENANT")
    with app.app_context():
        property_record = Property(
            name="Residential block", address="Kampala", district="Kampala",
            property_type="RESIDENTIAL",
        )
        db.session.add(property_record)
        db.session.flush()
        room = Room(property_id=property_record.id, number="T-1",
                    rent_ugx=300000, deposit_ugx=0, status="OCCUPIED")
        tenant = Tenant(user_id=tenant_user.id, full_name="Tenant One",
                        phone="0700000000", email=tenant_user.email)
        db.session.add_all([room, tenant])
        db.session.flush()
        lease = Lease(
            tenant_id=tenant.id, room_id=room.id,
            start_date=date.today() - timedelta(days=30),
            end_date=date.today() + timedelta(days=300),
            rent_ugx=300000, deposit_ugx=0, due_day=1, status="ACTIVE",
        )
        db.session.add(lease)
        db.session.flush()
        session = RefreshSession(
            user_id=tenant_user.id, token_jti=new_id(),
            expires_at=tenant_user.created_at + timedelta(days=7),
        )
        db.session.add(session)
        db.session.commit()
        lease_id = lease.id
        tenant_user_id = tenant_user.id
        session_id = session.id

    client = auth_client(app, owner)
    response = client.post(
        f"/api/v1/leases/{lease_id}/terminate",
        headers=csrf(client),
        json={"reason": "Material breach of the tenancy agreement"},
    )
    assert response.status_code == 200, response.json
    assert response.json["account_access_revoked"] is True
    assert response.json["email_queued"] is True
    with app.app_context():
        account = db.session.get(User, tenant_user_id)
        session = db.session.get(RefreshSession, session_id)
        recipient = db.session.query(TenantCommunicationRecipient).filter_by(
            communication_id=response.json["communication"]["id"]
        ).one()
        lease = db.session.get(Lease, lease_id)
        assert not account.is_active
        assert account.session_version == 1
        assert session.revoked_at is not None
        assert recipient.email_status == "PENDING"
        assert lease.status == "TERMINATED"


def test_terminating_one_of_multiple_active_tenancies_preserves_tenant_login(app):
    owner = create_user("multi-owner@kats.test", "OWNER")
    tenant_user = create_user("multi-tenant@kats.test", "TENANT")
    with app.app_context():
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
        first_id = leases[0].id
        tenant_id = tenant_user.id

    client = auth_client(app, owner)
    response = client.post(
        f"/api/v1/leases/{first_id}/terminate",
        headers=csrf(client),
        json={"reason": "Lease ended by mutual agreement"},
    )
    assert response.status_code == 200, response.json
    assert response.json["account_access_revoked"] is False
    with app.app_context():
        assert db.session.get(User, tenant_id).is_active
