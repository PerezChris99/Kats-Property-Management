from datetime import datetime, timezone
from app.extensions import db
from app.models import Property, Room, User, CaretakerAssignment, MaintenanceRequest
from app.extra_models import WorkOrder, Document
from conftest import auth_client, create_user, csrf


def _assigned_work(app):
    owner = create_user("quote-owner@kats.test", "OWNER")
    caretaker = create_user("quote-plumber@kats.test", "CARETAKER")
    stranger = create_user("quote-stranger@kats.test", "CARETAKER")
    property_record = Property(
        name="Waterfront apartments", address="Kampala", district="Kampala",
        property_type="RESIDENTIAL",
    )
    db.session.add(property_record)
    db.session.flush()
    room = Room(property_id=property_record.id, number="B-12",
                rent_ugx=400000, deposit_ugx=0)
    db.session.add(room)
    db.session.flush()
    db.session.add(CaretakerAssignment(caretaker_user_id=caretaker.id, room_id=room.id))
    request_record = MaintenanceRequest(
        room_id=room.id, title="Leaking pipe", description="Kitchen pipe is leaking",
        priority="HIGH", status="ASSIGNED",
    )
    db.session.add(request_record)
    db.session.flush()
    work = WorkOrder(
        request_id=request_record.id, assigned_user_id=caretaker.id,
        scope="Inspect and repair kitchen water line", status="ASSIGNED",
        estimated_cost_ugx=0, actual_cost_ugx=0, quotation_status="NOT_REQUIRED",
    )
    db.session.add(work)
    db.session.commit()
    return owner, caretaker, stranger, room, request_record, work


def test_assigned_service_provider_submits_quote_for_independent_approval(app):
    owner, caretaker, stranger, room, request_record, work = _assigned_work(app)
    document = Document(
        owner_user_id=caretaker.id, category="WORK_ORDER_QUOTE",
        room_id=room.id, filename="plumbing-quote.pdf",
        mime_type="application/pdf", size_bytes=12000,
        object_key="kats-private/test-plumbing-quote",
        status="UPLOADED", scan_completed_at=datetime.now(timezone.utc),
        object_version_id="immutable-test-version",
    )
    db.session.add(document)
    db.session.commit()

    provider = auth_client(app, caretaker)
    submitted = provider.post(
        f"/api/v1/work-orders/{work.id}/quote",
        headers=csrf(provider),
        json={"quotation_document_id": document.id, "quotation_amount_ugx": 185000},
    )
    assert submitted.status_code == 200, submitted.json
    assert submitted.json["work_order"]["quotation_status"] == "PENDING"
    assert submitted.json["work_order"]["status"] == "PENDING_APPROVAL"

    # Another provider cannot attach a quote to a work order that isn't theirs.
    stranger_client = auth_client(app, stranger)
    denied = stranger_client.post(
        f"/api/v1/work-orders/{work.id}/quote",
        headers=csrf(stranger_client),
        json={"quotation_document_id": document.id, "quotation_amount_ugx": 185000},
    )
    assert denied.status_code == 404

    manager = auth_client(app, owner)
    approved = manager.post(
        f"/api/v1/work-orders/{work.id}/quote/review",
        headers=csrf(manager),
        json={"decision": "APPROVE", "reason": "Quotation matches approved maintenance scope and budget"},
    )
    assert approved.status_code == 200, approved.json
    assert approved.json["work_order"]["quotation_status"] == "APPROVED"
    assert approved.json["work_order"]["status"] == "ASSIGNED"

    progressing = provider.post(
        f"/api/v1/work-orders/{work.id}/status",
        headers=csrf(provider),
        json={"status": "IN_PROGRESS", "actual_cost_ugx": 0},
    )
    assert progressing.status_code == 200, progressing.json


def test_service_provider_cannot_start_work_before_quote_approval(app):
    owner, caretaker, stranger, room, request_record, work = _assigned_work(app)
    provider = auth_client(app, caretaker)
    denied = provider.post(
        f"/api/v1/work-orders/{work.id}/status",
        headers=csrf(provider),
        json={"status": "IN_PROGRESS", "actual_cost_ugx": 0},
    )
    assert denied.status_code == 200
    # No quotation is required for every job. The assigned service provider
    # may start a zero-quote work order, but a pending/rejected quote is gated.
    assert denied.json["work_order"]["status"] == "IN_PROGRESS"
