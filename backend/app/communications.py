"""Tenant communications, delivery tracking, and explicit read acknowledgements."""
from datetime import datetime, timezone
from flask import Blueprint, abort, jsonify
from flask_jwt_extended import jwt_required
from sqlalchemy import case, func
from sqlalchemy.exc import IntegrityError
from .api import current_user, data, required_string, serialize, audit, fail
from .extensions import db
from .models import Property, Room, Lease, Tenant, User
from .communication_models import TenantCommunication, TenantCommunicationRecipient
from .notifications import notify_operational_event
from .mail import mail_configured, send_transactional_email, app_origin, MailNotConfigured

communications_api = Blueprint("communications", __name__)
STAFF = {"OWNER", "MANAGER", "SUPER_ADMIN"}


def _staff(user):
    if user.role not in STAFF:
        abort(403)


@communications_api.get("/communications")
@jwt_required()
def list_communications():
    user = current_user()
    if user.role == "TENANT":
        tenant_id = db.session.query(Tenant.id).filter_by(user_id=user.id).scalar()
        if not tenant_id:
            return jsonify(items=[], total=0)
        rows = (
            db.session.query(TenantCommunication, TenantCommunicationRecipient)
            .join(TenantCommunicationRecipient,
                  TenantCommunicationRecipient.communication_id == TenantCommunication.id)
            .filter(TenantCommunicationRecipient.tenant_id == tenant_id)
            .order_by(TenantCommunication.created_at.desc(), TenantCommunication.id.desc())
            .limit(100).all()
        )
        return jsonify(items=[{
            **serialize(message, "id", "subject", "body", "audience", "created_at"),
            "email_status": recipient.email_status,
            "email_sent_at": recipient.email_sent_at,
            "acknowledged_at": recipient.acknowledged_at,
        } for message, recipient in rows], total=len(rows))

    _staff(user)
    messages = (db.session.query(TenantCommunication)
                .order_by(TenantCommunication.created_at.desc(), TenantCommunication.id.desc())
                .limit(100).all())
    if not messages:
        return jsonify(items=[], total=0)
    ids = [item.id for item in messages]
    counts = db.session.query(
        TenantCommunicationRecipient.communication_id,
        func.count(TenantCommunicationRecipient.id),
        func.sum(case((TenantCommunicationRecipient.acknowledged_at.is_not(None), 1), else_=0)),
        func.sum(case((TenantCommunicationRecipient.email_status == "SENT", 1), else_=0)),
        func.sum(case((TenantCommunicationRecipient.email_status == "PENDING", 1), else_=0)),
    ).filter(TenantCommunicationRecipient.communication_id.in_(ids)).group_by(
        TenantCommunicationRecipient.communication_id
    ).all()
    totals = {row[0]: row[1:] for row in counts}
    items = []
    for message in messages:
        total, acknowledged, sent, pending = totals.get(message.id, (0, 0, 0, 0))
        items.append({
            **serialize(message, "id", "subject", "body", "audience", "property_id", "created_at"),
            "recipient_count": int(total or 0),
            "acknowledged_count": int(acknowledged or 0),
            "email_sent_count": int(sent or 0),
            "email_pending_count": int(pending or 0),
        })
    return jsonify(items=items, total=len(items))


@communications_api.post("/communications")
@jwt_required()
def create_communication():
    user = current_user()
    _staff(user)
    obj = data()
    audience = required_string(obj, "audience", 20).upper()
    if audience not in ("ALL", "RESIDENTIAL", "COMMERCIAL", "INDIVIDUAL"):
        return fail("Choose all tenants, residential, commercial, or individual tenants")
    property_id = obj.get("property_id") or None
    if property_id and not db.session.get(Property, property_id):
        abort(404)

    query = (db.session.query(Tenant)
             .join(Lease, Lease.tenant_id == Tenant.id)
             .join(Room, Room.id == Lease.room_id)
             .join(Property, Property.id == Room.property_id)
             .filter(Lease.status == "ACTIVE"))
    if property_id:
        query = query.filter(Property.id == property_id)
    if audience in ("RESIDENTIAL", "COMMERCIAL"):
        query = query.filter(Property.property_type == audience)
    elif audience == "INDIVIDUAL":
        selected = obj.get("tenant_ids")
        if (not isinstance(selected, list) or not selected or len(selected) > 100
                or any(not isinstance(value, str) or not value.strip() for value in selected)):
            return fail("Select between one and one hundred tenants")
        query = query.filter(Tenant.id.in_(set(selected)))
    elif audience == "ALL" and not property_id:
        pass

    # A normal DISTINCT removes duplicate tenants even when a tenant has more
    # than one active lease. Fetch one extra row to detect an oversized audience.
    recipients = query.distinct().order_by(Tenant.full_name, Tenant.id).limit(501).all()
    if not recipients:
        return fail("No active tenancies match this audience", 409)
    if len(recipients) > 500:
        return fail("Audience exceeds the 500-recipient limit; narrow it by property", 413)

    message = TenantCommunication(
        subject=required_string(obj, "subject", 200),
        body=required_string(obj, "body", 10000),
        audience=audience,
        property_id=property_id,
        created_by=user.id,
    )
    db.session.add(message)
    db.session.flush()
    user_ids = []
    created = 0
    email_queued = 0
    for tenant in recipients:
        account = db.session.get(User, tenant.user_id) if tenant.user_id else None
        email = (tenant.email or (account.email if account else None) or "").strip().lower() or None
        recipient = TenantCommunicationRecipient(
            communication_id=message.id,
            tenant_id=tenant.id,
            tenant_user_id=tenant.user_id,
            email_address=email,
            email_status="PENDING" if email else "SKIPPED",
        )
        db.session.add(recipient)
        email_queued += int(bool(email))
        if tenant.user_id:
            user_ids.append(tenant.user_id)
        created += 1

    db.session.flush()
    notify_operational_event(
        "tenant-communication:" + message.id,
        "LANDLORD_COMMUNICATION",
        message.subject,
        message.body,
        user_ids=tuple(user_ids),
        exclude_user_id=user.id,
    )
    audit(user, "communication.created", "tenant_communication", message.id,
          audience=audience, recipient_count=created, property_id=property_id)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return fail("Communication could not be saved; retry", 409)
    return jsonify(communication=serialize(
        message, "id", "subject", "audience", "property_id", "created_at"
    ), recipient_count=created,
       email_queued=email_queued,
       notice="Email delivery is queued; tenant acknowledgement is tracked separately."), 201


@communications_api.post("/communications/<communication_id>/acknowledge")
@jwt_required()
def acknowledge_communication(communication_id):
    user = current_user()
    if user.role != "TENANT":
        abort(403)
    tenant_id = db.session.query(Tenant.id).filter_by(user_id=user.id).scalar()
    if not tenant_id:
        abort(404)
    recipient = db.session.query(TenantCommunicationRecipient).filter_by(
        communication_id=communication_id, tenant_id=tenant_id
    ).with_for_update().first()
    if not recipient:
        abort(404)
    if recipient.acknowledged_at is None:
        recipient.acknowledged_at = datetime.now(timezone.utc)
        audit(user, "communication.acknowledged", "tenant_communication",
              communication_id, tenant_id=tenant_id)
        db.session.commit()
    return jsonify(acknowledged_at=recipient.acknowledged_at)


def dispatch_communication_emails(maximum=100):
    """Deliver queued notices through configured TLS SMTP; never claim inbox receipt."""
    if not mail_configured():
        return {"processed": 0, "waiting_for_mail_config": True}
    if type(maximum) is not int or not 1 <= maximum <= 500:
        raise ValueError("Invalid communication email batch limit")
    rows = (db.session.query(TenantCommunicationRecipient, TenantCommunication)
            .join(TenantCommunication,
                  TenantCommunication.id == TenantCommunicationRecipient.communication_id)
            .filter(TenantCommunicationRecipient.email_status == "PENDING")
            .order_by(TenantCommunicationRecipient.created_at,
                      TenantCommunicationRecipient.id)
            .limit(maximum).all())
    processed = sent = failed = 0
    origin = app_origin()
    for recipient, message in rows:
        processed += 1
        recipient.email_attempts += 1
        try:
            body = (message.body + "\n\nView this communication in your KATS tenant portal: "
                    + origin + "/communications")
            send_transactional_email(
                recipient.email_address,
                "KATS notice: " + message.subject,
                body,
            )
            recipient.email_status = "SENT"
            recipient.email_sent_at = datetime.now(timezone.utc)
            recipient.last_error_code = None
            sent += 1
        except MailNotConfigured:
            recipient.email_status = "FAILED" if recipient.email_attempts >= 5 else "PENDING"
            recipient.last_error_code = "SMTP_DELIVERY_FAILED"
            failed += 1
    db.session.commit()
    return {"processed": processed, "sent": sent, "failed": failed,
            "waiting_for_mail_config": False}
