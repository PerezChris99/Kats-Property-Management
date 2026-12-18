"""QuickBooks Online OAuth, source mapping, and transactional sync outbox."""
from sqlalchemy import CheckConstraint, Index, UniqueConstraint
from .extensions import db
from .models import new_id, utcnow


class QuickBooksOAuthState(db.Model):
    __tablename__ = "quickbooks_oauth_states"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    state_hash = db.Column(db.String(64), nullable=False, unique=True)
    initiated_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    consumed_at = db.Column(db.DateTime(timezone=True))


class QuickBooksConnection(db.Model):
    __tablename__ = "quickbooks_connections"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    realm_id = db.Column(db.String(64), nullable=False, unique=True)
    status = db.Column(db.String(25), nullable=False, default="CONNECTED")
    environment = db.Column(db.String(15), nullable=False)
    access_token_ciphertext = db.Column(db.Text, nullable=False)
    refresh_token_ciphertext = db.Column(db.Text, nullable=False)
    access_expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    refresh_expires_at = db.Column(db.DateTime(timezone=True))
    connected_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    last_sync_at = db.Column(db.DateTime(timezone=True))
    last_error_code = db.Column(db.String(80))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    __table_args__ = (
        CheckConstraint("status IN ('CONNECTED','REAUTH_REQUIRED','DISCONNECTED')",
                        name="ck_qbo_connection_status"),
        CheckConstraint("environment IN ('sandbox','production')",
                        name="ck_qbo_connection_environment"),
        Index("ix_qbo_connection_status", "status", "created_at"),
    )


class QuickBooksObjectMap(db.Model):
    __tablename__ = "quickbooks_object_maps"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    realm_id = db.Column(db.String(64), nullable=False)
    source_type = db.Column(db.String(30), nullable=False)
    source_id = db.Column(db.String(64), nullable=False)
    qbo_type = db.Column(db.String(30), nullable=False)
    qbo_id = db.Column(db.String(64), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    __table_args__ = (
        UniqueConstraint("realm_id", "source_type", "source_id", name="uq_qbo_source_map"),
        UniqueConstraint("realm_id", "qbo_type", "qbo_id", name="uq_qbo_external_map"),
        Index("ix_qbo_map_source", "source_type", "source_id"),
    )


class QuickBooksSyncEvent(db.Model):
    __tablename__ = "quickbooks_sync_events"
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    event_key = db.Column(db.String(180), nullable=False, unique=True)
    source_type = db.Column(db.String(30), nullable=False)
    source_id = db.Column(db.String(64), nullable=False)
    event_type = db.Column(db.String(40), nullable=False)
    payload = db.Column(db.JSON, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="PENDING")
    attempt_count = db.Column(db.Integer, nullable=False, default=0)
    next_attempt_at = db.Column(db.DateTime(timezone=True))
    qbo_type = db.Column(db.String(30))
    qbo_id = db.Column(db.String(64))
    last_error_code = db.Column(db.String(80))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    synced_at = db.Column(db.DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint("status IN ('PENDING','SYNCED','FAILED','BLOCKED')",
                        name="ck_qbo_sync_status"),
        CheckConstraint("attempt_count >= 0", name="ck_qbo_sync_attempts"),
        Index("ix_qbo_sync_due", "status", "next_attempt_at", "created_at"),
        Index("ix_qbo_sync_source", "source_type", "source_id"),
    )
