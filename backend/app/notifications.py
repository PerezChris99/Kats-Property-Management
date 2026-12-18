"""Idempotent in-app rent and lease notifications.

SMS and email delivery remain separately configurable and must never falsely
report delivery based on local queue creation.
"""
from datetime import datetime, timedelta
import hashlib
from sqlalchemy import text
from zoneinfo import ZoneInfo
from sqlalchemy.exc import IntegrityError
from .extensions import db
from .models import Invoice, Lease, Tenant, User
from .extra_models import Notification
from .mail import mail_configured, send_transactional_email, MailNotConfigured

KAMPALA = ZoneInfo("Africa/Kampala")
REMINDER_AGE_DAYS = {-7, 0, 1, 7, 14, 30}

def add_notification(user_id, kind, title, body, key, channel="IN_APP"):
    if channel not in ("IN_APP", "EMAIL", "SMS"):
        raise ValueError("Unsupported notification channel")
    record = db.session.query(Notification).filter_by(dedupe_key=key).first()
    if record:
        return record, False
    item = Notification(user_id=user_id, channel=channel, kind=kind,
                        title=title, body=body, dedupe_key=key,
                        status="DELIVERED" if channel == "IN_APP" else "PENDING",
                        delivered_at=datetime.now(KAMPALA) if channel == "IN_APP" else None)
    db.session.add(item)
    return item, True

def notify_operational_event(event_key, kind, title, body, *,
                             roles=(), user_ids=(), exclude_user_id=None):
    """Atomically enqueue in-app alerts to verified recipients in this transaction.

    Recipient roles and IDs come ONLY from server-controlled workflow state.
    PostgreSQL enforces tenant notification RLS. The short-lived SERVICE scope
    here applies solely to these server-generated notification inserts, then
    restores the original authenticated actor context before returning.
    No public endpoint may accept arbitrary recipients.
    """
    if not event_key or not kind or not title or len(title) > 200:
        raise ValueError("Invalid internal notification")
    selected = set(user_ids)
    if roles:
        selected.update(row[0] for row in db.session.query(User.id).filter(
            User.role.in_(tuple(roles)), User.is_active.is_(True)
        ).all())
    if exclude_user_id:
        selected.discard(exclude_user_id)
    if not selected:
        return 0
    # Revalidate explicit recipient IDs against active accounts.
    recipients = db.session.query(User.id).filter(
        User.id.in_(selected), User.is_active.is_(True)
    ).all()
    if not recipients:
        return 0

    db.session.flush()  # Existing business changes are validated as caller.
    postgres = db.engine.dialect.name == "postgresql"
    previous = None
    if postgres:
        previous = tuple(db.session.execute(text("""
            SELECT COALESCE(current_setting('kats.actor_role', true), ''),
                   COALESCE(current_setting('kats.actor_user_id', true), ''),
                   COALESCE(current_setting('kats.actor_tenant_id', true), '')
        """)).one())
        db.session.execute(text("""
            SELECT set_config('kats.actor_role', 'SERVICE', true),
                   set_config('kats.actor_user_id', '', true),
                   set_config('kats.actor_tenant_id', '', true)
        """))
    try:
        count = 0
        for (user_id,) in recipients:
            key = "event:" + hashlib.sha256(
                (event_key + ":" + user_id).encode("utf-8")
            ).hexdigest()
            _row, new = add_notification(user_id, kind, title, body, key)
            count += int(new)
        # Force PostgreSQL RLS and uniqueness validation while SERVICE scope
        # is active. Nothing is emailed, pushed, or marked read by this helper.
        db.session.flush()
        return count
    finally:
        if postgres and db.session.is_active:
            db.session.execute(text("""
                SELECT set_config('kats.actor_role', :role, true),
                       set_config('kats.actor_user_id', :uid, true),
                       set_config('kats.actor_tenant_id', :tid, true)
            """), {"role": previous[0], "uid": previous[1], "tid": previous[2]})


def rent_reminder_run(today=None):
    today = today or datetime.now(KAMPALA).date()
    checked, created = 0, 0
    # Join the account and stream in batches instead of two lookups per invoice.
    invoices = db.session.query(Invoice, User).join(
        Tenant, Invoice.tenant_id == Tenant.id).join(
        User, Tenant.user_id == User.id).filter(
        User.is_active.is_(True),
        Invoice.status.in_(["ISSUED", "PARTIALLY_PAID", "OVERDUE"]),
        Invoice.paid_ugx + Invoice.credit_ugx < Invoice.total_ugx,
        Invoice.due_date >= today - timedelta(days=30),
        Invoice.due_date <= today + timedelta(days=7)
    ).yield_per(200)
    for invoice, user in invoices:
        days = (today - invoice.due_date).days
        if days not in REMINDER_AGE_DAYS:
            continue
        checked += 1
        remaining = invoice.total_ugx - invoice.credit_ugx - invoice.paid_ugx
        label = "due soon" if days < 0 else "due today" if days == 0 else "overdue"
        key = f"rent:{invoice.id}:{today.isoformat()}:{days}"
        _, fresh = add_notification(
            user.id, "RENT_REMINDER", "Rent "+label,
            "A balance of UGX "+format(remaining,",")+" is "+label+
            " for invoice "+invoice.invoice_number+". Check your account for details.",
            key)
        created += int(fresh)
        _, email_fresh = add_notification(
            user.id, "RENT_REMINDER", "Rent " + label,
            "A balance of UGX " + format(remaining, ",") + " is " + label +
            " for invoice " + invoice.invoice_number + ". Check your account for details.",
            key + ":email", channel="EMAIL")
        created += int(email_fresh)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        # Dedupe uniqueness handles concurrent schedulers. A retry will resolve it.
        raise
    return {"checked":checked, "notified":created, "date":today.isoformat()}

def expiring_lease_run(today=None):
    today = today or datetime.now(KAMPALA).date()
    leases = db.session.query(Lease, User).join(
        Tenant, Lease.tenant_id == Tenant.id).join(
        User, Tenant.user_id == User.id).filter(
        User.is_active.is_(True),
        Lease.status == "ACTIVE",
        Lease.end_date >= today, Lease.end_date <= today + timedelta(days=30)
    ).yield_per(200)
    count = 0
    for lease, user in leases:
        left = (lease.end_date - today).days
        if left not in (30,14,7,1,0):
            continue
        _, added = add_notification(user.id, "LEASE_EXPIRY", "Lease expiring",
            f"Your current lease expires in {left} day(s). Contact your manager to discuss renewal.",
            f"lease:{lease.id}:{today.isoformat()}")
        count += int(added)
        _, email_added = add_notification(
            user.id, "LEASE_EXPIRY", "Tenancy agreement expiring",
            f"Your current tenancy agreement expires in {left} day(s). Contact your manager to discuss renewal.",
            f"lease:{lease.id}:{today.isoformat()}:email", channel="EMAIL")
        count += int(email_added)
    db.session.commit()
    return {"created":count}



def dispatch_notification_emails(maximum=100):
    """Send queued reminder emails through TLS SMTP; provider acceptance is not a read receipt."""
    if not mail_configured():
        return {"processed": 0, "waiting_for_mail_config": True}
    if type(maximum) is not int or not 1 <= maximum <= 500:
        raise ValueError("Invalid notification email batch limit")
    rows = (db.session.query(Notification, User)
            .join(User, User.id == Notification.user_id)
            .filter(Notification.channel == "EMAIL", Notification.status == "PENDING")
            .order_by(Notification.created_at, Notification.id)
            .limit(maximum).all())
    processed = sent = failed = 0
    for notification, user in rows:
        processed += 1
        notification.attempt_count += 1
        try:
            send_transactional_email(user.email, notification.title, notification.body)
            notification.status = "DELIVERED"
            notification.delivered_at = datetime.now(KAMPALA)
            notification.last_error_code = None
            sent += 1
        except MailNotConfigured:
            notification.status = "FAILED" if notification.attempt_count >= 5 else "PENDING"
            notification.last_error_code = "SMTP_DELIVERY_FAILED"
            failed += 1
    db.session.commit()
    return {"processed": processed, "sent": sent, "failed": failed,
            "waiting_for_mail_config": False}
