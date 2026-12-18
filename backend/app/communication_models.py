"""Tenant-facing landlord communications and per-recipient delivery receipts."""
from sqlalchemy import CheckConstraint, Index, UniqueConstraint
from .extensions import db
from .models import new_id, utcnow


class TenantCommunication(db.Model):
    __tablename__ = "tenant_communications"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    subject = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    audience = db.Column(db.String(20), nullable=False)
    property_id = db.Column(db.String(36), db.ForeignKey("properties.id", ondelete="RESTRICT"))
    created_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    __table_args__ = (
        CheckConstraint(
            "audience IN ('ALL','RESIDENTIAL','COMMERCIAL','INDIVIDUAL')",
            name="ck_communication_audience",
        ),
        Index("ix_communications_created", "created_at", "id"),
    )


class TenantCommunicationRecipient(db.Model):
    __tablename__ = "tenant_communication_recipients"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    communication_id = db.Column(
        db.String(36),
        db.ForeignKey("tenant_communications.id", ondelete="CASCADE"),
        nullable=False,
    )
    tenant_id = db.Column(db.String(36), db.ForeignKey("tenants.id", ondelete="RESTRICT"), nullable=False)
    tenant_user_id = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"))
    email_address = db.Column(db.String(254))
    email_status = db.Column(db.String(20), nullable=False, default="PENDING")
    email_attempts = db.Column(db.Integer, nullable=False, default=0)
    last_error_code = db.Column(db.String(80))
    email_sent_at = db.Column(db.DateTime(timezone=True))
    acknowledged_at = db.Column(db.DateTime(timezone=True))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    __table_args__ = (
        UniqueConstraint("communication_id", "tenant_id", name="uq_communication_tenant"),
        CheckConstraint(
            "email_status IN ('PENDING','SENT','FAILED','SKIPPED')",
            name="ck_communication_email_state",
        ),
        CheckConstraint("email_attempts >= 0", name="ck_communication_email_attempts"),
        Index("ix_communication_recipient_tenant", "tenant_id", "created_at"),
        Index("ix_communication_email_queue", "email_status", "created_at"),
    )
