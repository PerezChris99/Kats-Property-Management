"""Authenticated operational routes with safe third-party boundaries."""
from datetime import datetime, timezone
import os
import uuid
from flask import Blueprint, abort, current_app, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from .extensions import db, limiter
from .api import current_user, roles, data, required_string, ugx, serialize, audit, list_page, fail
from .models import User, Room, Lease, Tenant, Invoice, MaintenanceRequest, CaretakerAssignment
from .extra_models import Notification, WorkOrder, Document, FiscalSubmission, LegalPage, SystemSetting, ContactRequest
from .notifications import notify_operational_event

extra_api = Blueprint("extra_api", __name__)
LEGAL_SLUGS = {"privacy", "terms", "cookies", "refund", "data-protection", "acceptable-use", "disclaimer", "accessibility"}
DOCUMENT_TYPES = {"LEASE", "ID", "RECEIPT", "INSPECTION", "PAYMENT_PROOF", "ROOM_PHOTO"}
MIME = {"application/pdf", "image/jpeg", "image/png", "image/webp"}

def assigned_to(caretaker, room_id):
    return bool(db.session.query(CaretakerAssignment.id).filter_by(
        caretaker_user_id=caretaker.id, room_id=room_id
    ).first())

@extra_api.get("/public/legal/<slug>")
def published_legal(slug):
    if slug not in LEGAL_SLUGS:
        abort(404)
    page = db.session.query(LegalPage).filter_by(slug=slug, published=True).order_by(
        LegalPage.version.desc()).first()
    if not page:
        return fail("Legal page is not published", 404)
    return jsonify(page=serialize(page, "slug", "version", "title", "content", "created_at"))

@extra_api.get("/admin/legal-pages")
@roles("OWNER", "SUPER_ADMIN")
def list_legal(user):
    rows = db.session.query(LegalPage).order_by(LegalPage.slug, LegalPage.version.desc()).limit(200).all()
    return jsonify(items=[serialize(p, "id", "slug", "version", "title", "published", "created_at") for p in rows])

@extra_api.post("/admin/legal-pages")
@roles("OWNER", "SUPER_ADMIN")
def legal_version(user):
    obj = data()
    slug = required_string(obj, "slug", 60)
    if slug not in LEGAL_SLUGS:
        return fail("Unsupported legal page type")
    content = required_string(obj, "content", 100000)
    title = required_string(obj, "title", 200)
    # New content is a draft; publication is a separate explicit action.
    latest = db.session.query(func.max(LegalPage.version)).filter_by(slug=slug).scalar() or 0
    page = LegalPage(slug=slug, version=latest+1, title=title, content=content,
                     published=False, created_by=user.id)
    db.session.add(page)
    try:
        db.session.flush()
        audit(user, "legal.create_version", "legal_page", page.id, slug=slug, version=page.version)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return fail("Conflicting legal page version; retry", 409)
    return jsonify(page=serialize(page, "id", "slug", "version", "published")), 201

@extra_api.post("/admin/legal-pages/<page_id>/publish")
@roles("OWNER", "SUPER_ADMIN")
def publish_legal(user, page_id):
    page = db.session.get(LegalPage, page_id)
    if not page:
        abort(404)
    if not page.published:
        page.published = True
        audit(user, "legal.publish", "legal_page", page.id, slug=page.slug, version=page.version)
        db.session.commit()
    return jsonify(page=serialize(page, "id", "slug", "version", "published"))

@extra_api.get("/notifications/summary")
@jwt_required()
@limiter.limit("30 per minute")
def notifications_summary():
    """Lightweight private poll; count and cursor never reveal other users."""
    user = current_user()
    query = db.session.query(Notification).filter_by(
        user_id=user.id, channel="IN_APP", read_at=None
    )
    unread = query.count()
    latest = query.order_by(Notification.created_at.desc(), Notification.id.desc()).first()
    return jsonify(unread_count=unread,
                   latest=(serialize(latest, "id", "created_at", "kind")
                           if latest else None))


@extra_api.get("/notifications")
@jwt_required()
def user_notifications():
    user = current_user()
    results = list_page(Notification, db.session.query(Notification).filter_by(
        user_id=user.id, channel="IN_APP"
    ).order_by(Notification.created_at.desc(), Notification.id.desc()))
    return jsonify(items=[serialize(n, "id", "kind", "title", "body", "channel", "status", "read_at",
                                    "created_at") for n in results.items], total=results.total,
                   next_cursor=getattr(results, "next_cursor", None))

@extra_api.post("/notifications/<notification_id>/read")
@jwt_required()
def mark_read(notification_id):
    user = current_user()
    notification = db.session.query(Notification).filter_by(
        id=notification_id, user_id=user.id, channel="IN_APP"
    ).first()
    if not notification:
        abort(404)
    if notification.read_at is None:
        notification.read_at = datetime.now(timezone.utc)
        db.session.commit()
    return jsonify(notification=serialize(notification, "id", "read_at"))

@extra_api.get("/maintenance/<request_id>/work-orders")
@jwt_required()
def work_orders(request_id):
    user = current_user()
    job = db.session.get(MaintenanceRequest, request_id)
    if not job:
        abort(404)
    if user.role == "TENANT":
        linked = db.session.query(Tenant.id).filter_by(user_id=user.id).scalar()
        if linked is None or job.tenant_id != linked:
            abort(404)
    elif user.role == "CARETAKER":
        if not assigned_to(user, job.room_id):
            abort(404)
    elif user.role not in {"OWNER", "MANAGER", "ACCOUNTANT", "SUPER_ADMIN"}:
        abort(403)
    rows = db.session.query(WorkOrder).filter_by(request_id=job.id).order_by(WorkOrder.assigned_at.desc()).limit(100).all()
    if user.role == "CARETAKER":
        rows = [work for work in rows if work.assigned_user_id == user.id]
    return jsonify(items=[serialize(
        work, "id", "request_id", "assigned_user_id", "scope", "status",
        "estimated_cost_ugx", "actual_cost_ugx", "quotation_document_id",
        "quotation_amount_ugx", "quotation_status", "quotation_review_reason",
        "quotation_reviewed_at", "assigned_at", "completed_at"
    ) for work in rows])

@extra_api.post("/maintenance/<request_id>/work-orders")
@roles("OWNER", "MANAGER", "SUPER_ADMIN")
def create_work_order(user, request_id):
    job = db.session.get(MaintenanceRequest, request_id)
    if not job:
        abort(404)
    if job.status in ("REJECTED", "CANCELLED", "COMPLETED"):
        return fail("Maintenance request is closed", 409)
    obj = data()
    assigned = obj.get("assigned_user_id")
    if assigned:
        worker = db.session.get(User, assigned)
        if not worker or worker.role not in ("CARETAKER", "MANAGER") or not worker.is_active:
            return fail("Invalid technician/employee")
        if worker.role == "CARETAKER" and not assigned_to(worker, job.room_id):
            return fail("Caretaker must be assigned to this room")
    quote_id = obj.get("quotation_document_id")
    quote_amount = obj.get("quotation_amount_ugx")
    quote_doc = None
    quote_status = "NOT_REQUIRED"
    if quote_id:
        quote_doc = db.session.get(Document, quote_id)
        if (not quote_doc or quote_doc.category != "WORK_ORDER_QUOTE"
                or quote_doc.status != "UPLOADED" or quote_doc.room_id != job.room_id
                or quote_doc.owner_user_id != user.id):
            return fail("Quotation must be a verified private quote uploaded by this manager for the same property unit", 409)
        quote_amount = ugx(quote_amount, positive=True)
        quote_status = "PENDING"
    elif quote_amount is not None:
        return fail("Upload and attach a verified quotation before entering its amount", 400)
    work = WorkOrder(request_id=job.id, assigned_user_id=assigned,
                     contractor_name=obj.get("contractor_name"),
                     scope=required_string(obj, "scope", 3000),
                     estimated_cost_ugx=ugx(obj.get("estimated_cost_ugx", 0)),
                     quotation_document_id=quote_id,
                     quotation_amount_ugx=quote_amount,
                     quotation_status=quote_status,
                     quotation_submitted_by=user.id if quote_id else None,
                     status="PENDING_APPROVAL" if quote_id else "OPEN")
    job.status = "ASSIGNED" if not quote_id else "OPEN"
    db.session.add(work)
    db.session.flush()
    audit(user, "maintenance.work_order", "work_order", work.id, request_id=request_id)
    if assigned:
        notify_operational_event(
            "work-order:" + work.id, "WORK_ASSIGNED",
            "New work order", "A maintenance work order has been assigned to you.",
            user_ids=(assigned,), exclude_user_id=user.id)
    if job.tenant_id:
        tenant_account = db.session.query(Tenant.user_id).filter_by(id=job.tenant_id).scalar()
        if tenant_account:
            notify_operational_event(
                "work-order-tenant:" + work.id, "MAINTENANCE_UPDATE",
                "Maintenance work assigned", "Work on your maintenance request has been assigned.",
                user_ids=(tenant_account,), exclude_user_id=user.id)
    db.session.commit()
    return jsonify(work_order=serialize(work, "id", "status", "request_id")), 201

@extra_api.post("/work-orders/<work_id>/quote")
@jwt_required()
def submit_work_order_quote(work_id):
    user = current_user()
    work = db.session.query(WorkOrder).filter_by(id=work_id).with_for_update().first()
    if not work:
        abort(404)
    request_record = db.session.get(MaintenanceRequest, work.request_id)
    if not request_record:
        abort(404)
    caretaker_submission = user.role == "CARETAKER"
    if caretaker_submission:
        # A provider can quote only a work order assigned to their own active
        # room assignment. Other tenants/providers learn nothing about IDs.
        if work.assigned_user_id != user.id or not assigned_to(user, request_record.room_id):
            abort(404)
    elif user.role not in {"OWNER", "MANAGER", "SUPER_ADMIN"}:
        abort(403)
    if work.status in ("COMPLETED", "CANCELLED"):
        return fail("Finalized work orders cannot accept a new quotation", 409)
    if work.quotation_status == "APPROVED":
        return fail("An approved quotation cannot be replaced; use a separately approved variation", 409)
    if work.quotation_status == "PENDING":
        return fail("This work order already has a quotation awaiting review", 409)
    obj = data()
    doc = db.session.get(Document, required_string(obj, "quotation_document_id"))
    amount = ugx(obj.get("quotation_amount_ugx"), positive=True)
    if (not doc or doc.category != "WORK_ORDER_QUOTE" or doc.status != "UPLOADED"
            or not doc.scan_completed_at or doc.room_id != request_record.room_id
            or doc.owner_user_id != user.id):
        return fail("Attach a verified private quotation uploaded by your account for this assigned unit", 409)
    work.quotation_document_id = doc.id
    work.quotation_amount_ugx = amount
    work.quotation_status = "PENDING"
    work.quotation_submitted_by = user.id
    work.quotation_approved_by = None
    work.quotation_reviewed_at = None
    work.quotation_review_reason = None
    work.status = "PENDING_APPROVAL"
    audit(user, "work_order.quotation_submitted", "work_order", work.id,
          quotation_document_id=doc.id, quotation_amount_ugx=amount,
          submitted_by_role=user.role)
    if caretaker_submission:
        reviewers = tuple(row[0] for row in db.session.query(User.id).filter(
            User.is_active.is_(True),
            User.role.in_(("OWNER", "MANAGER", "SUPER_ADMIN")),
        ).order_by(User.id).limit(100).all())
        notify_operational_event(
            "work-order-quote-submitted:" + work.id,
            "WORK_ORDER_APPROVAL",
            "Service provider quotation submitted",
            "A quotation for your assigned maintenance work is awaiting independent approval.",
            user_ids=reviewers,
            exclude_user_id=user.id,
        )
    db.session.commit()
    return jsonify(work_order=serialize(
        work, "id", "status", "quotation_status", "quotation_amount_ugx",
        "quotation_document_id"
    )), 200


@extra_api.post("/work-orders/<work_id>/quote/review")
@roles("OWNER", "MANAGER", "SUPER_ADMIN")
def review_work_order_quote(user, work_id):
    work = db.session.query(WorkOrder).filter_by(id=work_id).with_for_update().first()
    if not work:
        abort(404)
    obj = data()
    decision = required_string(obj, "decision", 20).upper()
    reason = required_string(obj, "reason", 500)
    if decision not in ("APPROVE", "REJECT"):
        return fail("Decision must be APPROVE or REJECT")
    if work.quotation_status != "PENDING" or not work.quotation_document_id:
        return fail("There is no quotation awaiting review", 409)
    if work.quotation_submitted_by == user.id:
        return fail("The person who submitted the quotation cannot approve it", 403)
    work.quotation_status = "APPROVED" if decision == "APPROVE" else "REJECTED"
    work.quotation_approved_by = user.id
    work.quotation_reviewed_at = datetime.now(timezone.utc)
    work.quotation_review_reason = reason
    work.status = "ASSIGNED" if decision == "APPROVE" else "QUOTE_REJECTED"
    record = db.session.get(MaintenanceRequest, work.request_id)
    if record:
        record.status = "ASSIGNED" if decision == "APPROVE" else "OPEN"
    audit(user, "work_order.quotation_review", "work_order", work.id,
          decision=decision, reason=reason, quotation_amount_ugx=work.quotation_amount_ugx)
    if decision == "APPROVE" and work.assigned_user_id:
        notify_operational_event(
            "work-order-approved:" + work.id, "WORK_ASSIGNED",
            "Quotation approved", "The quotation for your assigned work order was approved.",
            user_ids=(work.assigned_user_id,), exclude_user_id=user.id)
    db.session.commit()
    return jsonify(work_order=serialize(
        work, "id", "status", "quotation_status", "quotation_amount_ugx",
        "quotation_review_reason", "quotation_reviewed_at"
    ))


@extra_api.post("/work-orders/<work_id>/status")
@jwt_required()
def complete_work_order(work_id):
    user = current_user()
    work = db.session.query(WorkOrder).filter_by(id=work_id).with_for_update().first()
    if not work:
        abort(404)
    if user.role == "CARETAKER":
        if work.assigned_user_id != user.id:
            abort(404)
        request_record = db.session.get(MaintenanceRequest, work.request_id)
        if not request_record or not assigned_to(user, request_record.room_id):
            abort(404)
    elif user.role not in {"OWNER", "MANAGER", "SUPER_ADMIN"}:
        abort(403)
    obj = data()
    state = required_string(obj, "status").upper()
    if state not in ("IN_PROGRESS", "ON_HOLD", "COMPLETED", "CANCELLED"):
        return fail("Invalid work order state")
    if work.quotation_status in ("PENDING", "REJECTED") or work.status in ("PENDING_APPROVAL", "QUOTE_REJECTED"):
        return fail("A quotation must be approved before work can start", 409)
    if work.status in ("CANCELLED", "COMPLETED") and state != work.status:
        return fail("Finalized work orders require a separate correction", 409)
    cost = ugx(obj.get("actual_cost_ugx", work.actual_cost_ugx))
    work.status = state
    work.actual_cost_ugx = cost
    if state == "COMPLETED":
        work.completed_at = datetime.now(timezone.utc)
    audit(user, "maintenance.work_order_status", "work_order", work.id, state=state, actual_cost_ugx=cost)
    if state in ("COMPLETED", "CANCELLED"):
        request_record = db.session.get(MaintenanceRequest, work.request_id)
        if request_record and request_record.tenant_id:
            tenant_account = db.session.query(Tenant.user_id).filter_by(id=request_record.tenant_id).scalar()
            if tenant_account:
                notify_operational_event(
                    "work-order-status:" + work.id + ":" + state, "MAINTENANCE_UPDATE",
                    "Maintenance work updated",
                    "A work order for your maintenance request was " +
                    ("completed." if state == "COMPLETED" else "cancelled."),
                    user_ids=(tenant_account,), exclude_user_id=user.id)
    db.session.commit()
    return jsonify(work_order=serialize(work, "id", "status", "actual_cost_ugx"))

@extra_api.post("/efris/queue")
@roles("OWNER", "ACCOUNTANT", "SUPER_ADMIN")
def queue_efris(user):
    obj = data()
    invoice_id = required_string(obj, "invoice_id")
    invoice = db.session.get(Invoice, invoice_id)
    if not invoice or invoice.status == "VOID":
        return fail("A valid invoice is required")
    key = "efris-invoice-" + invoice.id
    existing = db.session.query(FiscalSubmission).filter_by(idempotency_key=key).first()
    if existing:
        return jsonify(submission=serialize(existing, "id", "invoice_id", "state")), 200
    item = FiscalSubmission(invoice_id=invoice.id, document_type="INVOICE", idempotency_key=key,
                            state="PENDING_FISCALIZATION",
                            payload={"invoice_number":invoice.invoice_number, "net_amount_ugx":
                                     invoice.total_ugx-invoice.credit_ugx, "paid_ugx":invoice.paid_ugx})
    db.session.add(item)
    try:
        db.session.flush()
        audit(user, "efris.queue", "efris_submission", item.id, invoice_id=invoice.id)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return fail("Fiscal submission already queued", 409)
    return jsonify(submission=serialize(item, "id", "invoice_id", "state"),
                   notice="Queued only. No URA fiscal document was issued."), 202

@extra_api.get("/efris")
@roles("OWNER", "ACCOUNTANT", "SUPER_ADMIN")
def efris_queue(user):
    results = list_page(FiscalSubmission, db.session.query(FiscalSubmission).order_by(
        FiscalSubmission.created_at.desc()))
    return jsonify(items=[serialize(f, "id", "invoice_id", "payment_id", "document_type", "state",
                                    "fiscal_document_number", "verification_url", "attempt_count",
                                    "last_error_code", "created_at")
                          for f in results.items], total=results.total)

@extra_api.get("/admin/system-settings")
@roles("OWNER", "SUPER_ADMIN")
def settings_list(user):
    rows = db.session.query(SystemSetting).order_by(SystemSetting.key).limit(200).all()
    return jsonify(items=[serialize(x, "key", "value", "updated_at") for x in rows])

@extra_api.put("/admin/system-settings/<key>")
@roles("OWNER", "SUPER_ADMIN")
def setting_update(user, key):
    if key not in ("rent_reminder_days", "business_display_name", "support_email", "default_late_fee_days"):
        return fail("Setting cannot be modified from public API", 403)
    obj = data()
    val = obj.get("value")
    if key in ("rent_reminder_days", "default_late_fee_days"):
        if type(val) is not int or not 0 <= val <= 60:
            return fail("Setting must be integer from 0 to 60")
    elif not isinstance(val, str) or len(val) > 200:
        return fail("Setting must be text no longer than 200 characters")
    item = db.session.get(SystemSetting, key)
    if item is None:
        item = SystemSetting(key=key, value=val, updated_by=user.id)
        db.session.add(item)
    else:
        item.value = val
        item.updated_by = user.id
        item.updated_at = datetime.now(timezone.utc)
    audit(user, "system.setting", "setting", user.id, key=key)
    db.session.commit()
    return jsonify(setting=serialize(item, "key", "value"))


@extra_api.post("/public/access-requests")
@extra_api.post("/public/contact-requests")  # Existing clients; do not break the API.
@limiter.limit("3 per hour")
def public_contact():
    obj=data()
    # Honeypot blocks trivial scripted spam without collecting more personal data.
    if obj.get("website"):
        return jsonify(message="Request accepted"),202
    full_name=required_string(obj,"full_name",160)
    email=required_string(obj,"email",254).lower()
    import re
    if not re.fullmatch(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}",email):
        return fail("Enter a valid email address")
    message=required_string(obj,"message",3000)
    if len(message)<20:
        return fail("Please include at least 20 characters describing your request")
    subject=required_string(obj,"subject",120)
    if subject not in ("ACCESS","DEMO","PRICING","SUPPORT","OTHER"):
        return fail("Invalid request subject")
    if obj.get("consent") is not True:
        return fail("Privacy consent is required")
    phone=obj.get("phone")
    if phone is not None and (not isinstance(phone,str) or len(phone)>30):
        return fail("Invalid optional phone")
    record=ContactRequest(full_name=full_name,email=email,phone=phone,subject=subject,
                          message=message,consent=True,status="NEW")
    db.session.add(record)
    db.session.flush()
    notify_operational_event(
        "access-request:" + record.id, "ACCESS_REQUEST",
        "New website inquiry", "A new access or contact request needs review.",
        roles=("OWNER", "SUPER_ADMIN"))
    db.session.commit()
    return jsonify(request_id=record.id,message=("Request submitted for administrator review. No account has been created." if subject == "ACCESS" else "Your request has been recorded.")),201

@extra_api.get("/admin/contact-requests")
@roles("OWNER","SUPER_ADMIN")
def contact_inbox(user):
    results=list_page(ContactRequest,db.session.query(ContactRequest).order_by(ContactRequest.created_at.desc()))
    return jsonify(items=[serialize(r,"id","full_name","email","phone","subject",
                                    "message","status","created_at") for r in results.items],
                   total=results.total)

@extra_api.post("/admin/contact-requests/<request_id>/resolve")
@roles("OWNER","SUPER_ADMIN")
def contact_review(user,request_id):
    req=db.session.get(ContactRequest,request_id)
    if not req:
        abort(404)
    status=required_string(data(),"status",20).upper()
    if status not in ("NEW","IN_PROGRESS","RESOLVED","SPAM"):
        return fail("Invalid inquiry status")
    req.status=status
    req.reviewed_by=user.id
    req.reviewed_at=datetime.now(timezone.utc)
    audit(user,"contact.review","contact_request",req.id,status=status)
    db.session.commit()
    return jsonify(inquiry=serialize(req,"id","status"))
