"""Operational in-app alerts stay private to their intended staff or tenant.

These tests exercise public intake, owner notification lists, the unread
summary, role scoping, and one-time event generation without any SMTP/Redis.
"""
from datetime import date
from app.extensions import db
from app.models import Property, Room, Tenant, Lease, User
from app.extra_models import Notification
from conftest import create_user, auth_client, csrf


def test_public_access_request_alerts_owner_not_tenants(app):
    owner = create_user("notification-owner@kats.test", "OWNER")
    other = create_user("notification-reader@kats.test", "TENANT")
    public = app.test_client()
    response = public.post("/api/v1/public/access-requests", json={
        "full_name": "Fictional Review Applicant", "email": "review@example.invalid",
        "subject": "ACCESS", "message": "Request permission to test the preview workspace.",
        "consent": True,
    })
    assert response.status_code == 201, response.json
    owner_client = auth_client(app, owner)
    tenant_client = auth_client(app, other)
    summary = owner_client.get("/api/v1/notifications/summary")
    assert summary.status_code == 200, summary.json
    assert summary.json["unread_count"] == 1
    assert summary.json["latest"]["kind"] == "ACCESS_REQUEST"
    assert "body" not in summary.json["latest"]
    notice = owner_client.get("/api/v1/notifications").json["items"][0]
    assert notice["title"] == "New website inquiry"
    assert "review@example.invalid" not in str(notice)
    assert tenant_client.get("/api/v1/notifications/summary").json["unread_count"] == 0
    assert tenant_client.get("/api/v1/notifications").json["items"] == []
    assert tenant_client.post("/api/v1/notifications/" + notice["id"] + "/read",
                              headers=csrf(tenant_client)).status_code == 404
    read = owner_client.post("/api/v1/notifications/" + notice["id"] + "/read",
                             headers=csrf(owner_client))
    assert read.status_code == 200
    assert owner_client.get("/api/v1/notifications/summary").json == {
        "unread_count": 0, "latest": None
    }
    assert app.test_client().get("/api/v1/notifications/summary").status_code in (401, 422)


def test_tenant_maintenance_alerts_staff_and_idempotent_replay_is_silent(app):
    owner = create_user("alert-maintenance-owner@kats.test", "OWNER")
    manager = create_user("alert-maintenance-manager@kats.test", "MANAGER")
    tenant = create_user("alert-maintenance-tenant@kats.test", "TENANT")
    stranger = create_user("alert-maintenance-other@kats.test", "TENANT")
    prop = Property(name="Demo Court", address="Kampala (fictional)", district="Kampala")
    db.session.add(prop)
    db.session.flush()
    room = Room(property_id=prop.id, number="DEMO01", rent_ugx=300000,
                status="OCCUPIED")
    linked = Tenant(user_id=tenant.id, full_name="Fictional Tenant", phone="0700000000")
    db.session.add_all([room, linked])
    db.session.flush()
    db.session.add(Lease(room_id=room.id, tenant_id=linked.id,
        start_date=date(2026, 1, 1), end_date=date(2028, 12, 31),
        rent_ugx=300000, deposit_ugx=300000))
    db.session.commit()
    client = auth_client(app, tenant)
    payload = {"room_id": room.id, "title": "Kitchen tap leaking",
               "description": "Demo issue in kitchen, no actual property.",
               "priority": "HIGH", "idempotency_key": "notification-demo-001"}
    created = client.post("/api/v1/maintenance", headers=csrf(client), json=payload)
    assert created.status_code == 201, created.json
    owner_client, manager_client = auth_client(app, owner), auth_client(app, manager)
    assert owner_client.get("/api/v1/notifications/summary").json["unread_count"] == 1
    assert manager_client.get("/api/v1/notifications/summary").json["unread_count"] == 1
    assert auth_client(app, stranger).get("/api/v1/notifications/summary").json["unread_count"] == 0
    assert client.get("/api/v1/notifications/summary").json["unread_count"] == 0
    repeated = client.post("/api/v1/maintenance", headers=csrf(client), json=payload)
    assert repeated.status_code == 200, repeated.json
    assert owner_client.get("/api/v1/notifications/summary").json["unread_count"] == 1
    assert db.session.query(Notification).filter_by(kind="MAINTENANCE_NEW").count() == 2


def test_owners_and_tenants_receive_privacy_decision_and_dispute_updates(app):
    owner = create_user("alert-privacy-owner@kats.test", "OWNER")
    tenant = create_user("alert-privacy-tenant@kats.test", "TENANT")
    outsider = create_user("alert-privacy-outsider@kats.test", "TENANT")
    c_tenant = auth_client(app, tenant)
    c_owner = auth_client(app, owner)
    submitted = c_tenant.post("/api/v1/privacy/requests", headers=csrf(c_tenant), json={
        "kind": "ACCESS", "details": "Please review my fictional account details"
    })
    assert submitted.status_code == 201, submitted.json
    assert c_owner.get("/api/v1/notifications/summary").json["unread_count"] == 1
    reviewed = c_owner.post("/api/v1/privacy/requests/" + submitted.json["request"]["id"] + "/review",
        headers=csrf(c_owner), json={
            "status": "IN_REVIEW", "decision_notes": "The owner is reviewing test records"
        })
    assert reviewed.status_code == 200, reviewed.json
    assert c_tenant.get("/api/v1/notifications/summary").json["unread_count"] == 1
    assert auth_client(app, outsider).get("/api/v1/notifications").json["items"] == []
