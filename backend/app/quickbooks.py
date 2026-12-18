"""QuickBooks Online OAuth and idempotent KATS-to-QBO accounting export.

Only issued invoices, verified payments and approved landlord expenses enter
this outbox. A queue entry is not a QBO posting; only a successful API response
and persisted external ID changes it to SYNCED.
"""
from __future__ import annotations

import base64
import hashlib
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from cryptography.fernet import Fernet, InvalidToken
from flask import Blueprint, abort, current_app, jsonify, redirect, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from .api import current_user, roles, audit, fail
from .extensions import db
from .models import Tenant, User, Invoice, InvoiceLine, Payment, Expense, Lease, Room
from .quickbooks_models import (
    QuickBooksOAuthState, QuickBooksConnection, QuickBooksObjectMap, QuickBooksSyncEvent
)
from .mail import app_origin

quickbooks_api = Blueprint("quickbooks", __name__)
STAFF = {"OWNER", "SUPER_ADMIN", "ACCOUNTANT", "MANAGER"}
OAUTH_AUTHORIZE = "https://appcenter.intuit.com/connect/oauth2"
OAUTH_TOKEN = "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer"
API_BASES = {
    "sandbox": "https://sandbox-quickbooks.api.intuit.com",
    "production": "https://quickbooks.api.intuit.com",
}
SCOPE = "com.intuit.quickbooks.accounting"


class QuickBooksBlocked(ValueError):
    """A source record or integration mapping is not ready for a safe export."""


class QuickBooksRetry(RuntimeError):
    """A transient dependency or ordering condition can be retried."""


def _utcnow():
    return datetime.now(timezone.utc)


def _setting(name):
    return (os.getenv(name) or "").strip()


def _credentials():
    client_id = _setting("QUICKBOOKS_CLIENT_ID")
    client_secret = _setting("QUICKBOOKS_CLIENT_SECRET")
    redirect_uri = _setting("QUICKBOOKS_REDIRECT_URI")
    encryption_key = _setting("QUICKBOOKS_TOKEN_ENCRYPTION_KEY")
    environment = _setting("QUICKBOOKS_ENV").lower()
    if not all((client_id, client_secret, redirect_uri, encryption_key)):
        raise QuickBooksBlocked("QUICKBOOKS_CONFIGURATION_MISSING")
    if environment not in API_BASES:
        raise QuickBooksBlocked("QUICKBOOKS_ENVIRONMENT_INVALID")
    if not redirect_uri.startswith("https://") or any(c in redirect_uri for c in ("#",)):
        raise QuickBooksBlocked("QUICKBOOKS_REDIRECT_URI_INVALID")
    try:
        Fernet(encryption_key.encode("ascii"))
    except (ValueError, UnicodeEncodeError):
        raise QuickBooksBlocked("QUICKBOOKS_ENCRYPTION_KEY_INVALID") from None
    return client_id, client_secret, redirect_uri, encryption_key, environment


def _fernet():
    _, _, _, key, _ = _credentials()
    return Fernet(key.encode("ascii"))


def _encrypt(value):
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def _decrypt(value):
    try:
        return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, UnicodeEncodeError):
        raise QuickBooksBlocked("QUICKBOOKS_TOKEN_DECRYPTION_FAILED") from None


def _api_base(connection):
    return API_BASES[connection.environment]


def _requestid(event_key):
    return "kats-" + hashlib.sha256(event_key.encode("utf-8")).hexdigest()[:40]


def _new_event(source_type, source_id, event_type):
    key = f"{source_type}:{source_id}:{event_type}:v1"
    existing = db.session.query(QuickBooksSyncEvent).filter_by(event_key=key).first()
    if existing:
        return existing, False
    event = QuickBooksSyncEvent(
        event_key=key, source_type=source_type, source_id=source_id,
        event_type=event_type, payload={}, status="PENDING",
        attempt_count=0,
    )
    db.session.add(event)
    db.session.flush()
    return event, True


def enqueue_invoice(invoice):
    return _new_event("INVOICE", invoice.id, "CREATE_INVOICE")


def enqueue_payment(payment):
    if payment.status != "RECONCILED" or payment.settled_at is None:
        return None, False
    return _new_event("PAYMENT", payment.id, "CREATE_PAYMENT")


def enqueue_expense(expense):
    if expense.status != "APPROVED":
        return None, False
    return _new_event("EXPENSE", expense.id, "CREATE_PURCHASE")


def _connection():
    row = (db.session.query(QuickBooksConnection)
           .filter_by(status="CONNECTED")
           .order_by(QuickBooksConnection.updated_at.desc(), QuickBooksConnection.id.desc())
           .with_for_update().first())
    if not row:
        raise QuickBooksBlocked("QUICKBOOKS_NOT_CONNECTED")
    return row


def _refresh_access_token(connection):
    client_id, client_secret, _, _, _ = _credentials()
    expiry = connection.access_expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if expiry > _utcnow() + timedelta(minutes=2):
        return _decrypt(connection.access_token_ciphertext)

    try:
        response = httpx.post(
            OAUTH_TOKEN,
            auth=(client_id, client_secret),
            data={"grant_type": "refresh_token",
                  "refresh_token": _decrypt(connection.refresh_token_ciphertext)},
            headers={"Accept": "application/json"},
            timeout=20.0,
        )
    except httpx.HTTPError:
        raise QuickBooksRetry("QuickBooks token refresh network failure") from None
    if response.status_code != 200:
        try:
            error = response.json().get("error", "token_refresh_failed")
        except Exception:
            error = "token_refresh_failed"
        if error == "invalid_grant":
            connection.status = "REAUTH_REQUIRED"
            connection.last_error_code = "REFRESH_TOKEN_REVOKED_OR_EXPIRED"
            connection.updated_at = _utcnow()
            db.session.commit()
            raise QuickBooksBlocked("QUICKBOOKS_REAUTH_REQUIRED")
        raise QuickBooksRetry("QuickBooks token refresh was rejected")

    token = response.json()
    if not token.get("access_token") or not token.get("refresh_token"):
        raise QuickBooksRetry("QuickBooks returned an incomplete token response")
    connection.access_token_ciphertext = _encrypt(token["access_token"])
    connection.refresh_token_ciphertext = _encrypt(token["refresh_token"])
    connection.access_expires_at = _utcnow() + timedelta(seconds=int(token.get("expires_in", 3600)))
    refresh_seconds = token.get("x_refresh_token_expires_in")
    connection.refresh_expires_at = (
        _utcnow() + timedelta(seconds=int(refresh_seconds)) if refresh_seconds else None
    )
    connection.updated_at = _utcnow()
    connection.last_error_code = None
    db.session.flush()
    return token["access_token"]


def _qbo_call(connection, method, resource, *, params=None, body=None, event_key=None):
    token = _refresh_access_token(connection)
    url = _api_base(connection) + f"/v3/company/{connection.realm_id}/" + resource.lstrip("/")
    query = dict(params or {})
    headers = {"Authorization": "Bearer " + token, "Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if event_key and method.upper() == "POST":
        query["requestid"] = _requestid(event_key)
    try:
        response = httpx.request(
            method, url, params=query, json=body, headers=headers,
            timeout=httpx.Timeout(30.0, connect=10.0),
        )
    except httpx.HTTPError:
        raise QuickBooksRetry("QuickBooks accounting API network failure") from None
    if response.status_code in (429, 500, 502, 503, 504):
        raise QuickBooksRetry("QuickBooks accounting API is temporarily unavailable")
    if response.status_code in (401, 403):
        raise QuickBooksBlocked("QUICKBOOKS_AUTHORIZATION_REJECTED")
    if response.status_code >= 400:
        raise QuickBooksBlocked("QUICKBOOKS_API_REJECTED_" + str(response.status_code))
    try:
        return response.json()
    except ValueError:
        raise QuickBooksRetry("QuickBooks returned an unreadable response") from None


def _map(realm_id, source_type, source_id):
    return db.session.query(QuickBooksObjectMap).filter_by(
        realm_id=realm_id, source_type=source_type, source_id=str(source_id)
    ).first()


def _save_map(connection, source_type, source_id, qbo_type, qbo_id):
    if _map(connection.realm_id, source_type, source_id):
        return
    db.session.add(QuickBooksObjectMap(
        realm_id=connection.realm_id, source_type=source_type,
        source_id=str(source_id), qbo_type=qbo_type, qbo_id=str(qbo_id),
    ))
    db.session.flush()


def _ensure_customer(connection, tenant):
    mapped = _map(connection.realm_id, "TENANT", tenant.id)
    if mapped:
        return mapped.qbo_id
    if not tenant.full_name.strip():
        raise QuickBooksBlocked("TENANT_NAME_REQUIRED_FOR_CUSTOMER")
    customer = {
        # QBO requires company-wide unique customer display names. Keep the
        # human name and add a stable short tenant suffix to avoid collisions.
        "DisplayName": (tenant.full_name.strip()[:88] + " (" + tenant.id[:8] + ")")[:100],
        "Active": True,
    }
    if tenant.email and "@" in tenant.email:
        customer["PrimaryEmailAddr"] = {"Address": tenant.email[:254]}
    response = _qbo_call(
        connection, "POST", "customer",
        body=customer, event_key="customer:" + tenant.id,
    )
    value = response.get("Customer", {})
    if not value.get("Id"):
        raise QuickBooksRetry("QuickBooks customer response omitted its ID")
    _save_map(connection, "TENANT", tenant.id, "Customer", value["Id"])
    return str(value["Id"])


def _verify_currency(connection):
    configured = _setting("QUICKBOOKS_CURRENCY_CODE").upper()
    if not re.fullmatch(r"[A-Z]{3}", configured):
        raise QuickBooksBlocked("QUICKBOOKS_CURRENCY_MAPPING_MISSING")
    response = _qbo_call(connection, "GET", "preferences")
    preferences = response.get("Preferences", {})
    currency_prefs = preferences.get("CurrencyPrefs", {})
    home = currency_prefs.get("HomeCurrency", {})
    home_code = home.get("value") if isinstance(home, dict) else home
    if not home_code:
        raise QuickBooksBlocked("QUICKBOOKS_HOME_CURRENCY_UNVERIFIED")
    if str(home_code).upper() != configured:
        raise QuickBooksBlocked("QUICKBOOKS_HOME_CURRENCY_MISMATCH")
    return configured


def _source_property_id(invoice):
    return (db.session.query(Room.property_id)
            .join(Lease, Lease.room_id == Room.id)
            .filter(Lease.id == invoice.lease_id).scalar())


def _create_invoice(connection, invoice, event):
    if invoice.status == "VOID":
        raise QuickBooksBlocked("VOID_INVOICE_NOT_EXPORTABLE")
    mapped = _map(connection.realm_id, "INVOICE", invoice.id)
    if mapped:
        return mapped.qbo_id
    tenant = db.session.get(Tenant, invoice.tenant_id)
    if not tenant:
        raise QuickBooksBlocked("INVOICE_TENANT_MISSING")
    customer_id = _ensure_customer(connection, tenant)
    lines = db.session.query(InvoiceLine).filter_by(invoice_id=invoice.id).order_by(InvoiceLine.id).all()
    if not lines:
        raise QuickBooksBlocked("INVOICE_LINES_MISSING")
    qbo_lines = []
    for line in lines:
        key = "QUICKBOOKS_ITEM_ID_" + re.sub(r"[^A-Z0-9]", "_", line.charge_type.upper())
        item_id = _setting(key)
        if not item_id:
            raise QuickBooksBlocked("QUICKBOOKS_ITEM_MAPPING_MISSING_" + line.charge_type.upper())
        detail = {
            "ItemRef": {"value": item_id},
            "Qty": line.quantity,
            "UnitPrice": line.unit_price_ugx,
        }
        qbo_lines.append({
            "Amount": line.amount_ugx,
            "DetailType": "SalesItemLineDetail",
            "Description": line.description[:4000],
            "SalesItemLineDetail": detail,
        })
    currency = _verify_currency(connection)
    payload = {
        "DocNumber": invoice.invoice_number[:21],
        "TxnDate": invoice.period_start.isoformat(),
        "DueDate": invoice.due_date.isoformat(),
        "CustomerRef": {"value": customer_id},
        "CurrencyRef": {"value": currency},
        "Line": qbo_lines,
        "PrivateNote": "KATS source invoice " + invoice.id,
    }
    response = _qbo_call(
        connection, "POST", "invoice", body=payload, event_key=event.event_key,
    )
    value = response.get("Invoice", {})
    if not value.get("Id"):
        raise QuickBooksRetry("QuickBooks invoice response omitted its ID")
    _save_map(connection, "INVOICE", invoice.id, "Invoice", value["Id"])
    return str(value["Id"])


def _create_payment(connection, payment, event):
    if payment.status != "RECONCILED" or payment.settled_at is None:
        raise QuickBooksBlocked("UNVERIFIED_PAYMENT_NOT_EXPORTABLE")
    mapped = _map(connection.realm_id, "PAYMENT", payment.id)
    if mapped:
        return mapped.qbo_id
    invoice_map = _map(connection.realm_id, "INVOICE", payment.invoice_id)
    if not invoice_map:
        raise QuickBooksRetry("Invoice has not synced yet; payment is waiting for its invoice mapping")
    invoice = db.session.get(Invoice, payment.invoice_id)
    if not invoice:
        raise QuickBooksBlocked("PAYMENT_INVOICE_MISSING")
    tenant = db.session.get(Tenant, invoice.tenant_id)
    if not tenant:
        raise QuickBooksBlocked("PAYMENT_TENANT_MISSING")
    customer = _map(connection.realm_id, "TENANT", tenant.id)
    if not customer:
        raise QuickBooksRetry("Tenant customer mapping is not ready")
    deposit_account = _setting("QUICKBOOKS_DEPOSIT_ACCOUNT_ID")
    if not deposit_account:
        raise QuickBooksBlocked("QUICKBOOKS_DEPOSIT_ACCOUNT_MAPPING_MISSING")
    currency = _verify_currency(connection)
    payload = {
        "CustomerRef": {"value": customer.qbo_id},
        "TotalAmt": payment.amount_ugx,
        "TxnDate": payment.settled_at.date().isoformat(),
        "CurrencyRef": {"value": currency},
        "DepositToAccountRef": {"value": deposit_account},
        "Line": [{
            "Amount": payment.amount_ugx,
            "LinkedTxn": [{"TxnId": invoice_map.qbo_id, "TxnType": "Invoice"}],
        }],
        "PrivateNote": "KATS verified " + payment.charge_type.replace("_", " ").lower()
            + " payment " + payment.id,
    }
    response = _qbo_call(
        connection, "POST", "payment", body=payload, event_key=event.event_key,
    )
    value = response.get("Payment", {})
    if not value.get("Id"):
        raise QuickBooksRetry("QuickBooks payment response omitted its ID")
    _save_map(connection, "PAYMENT", payment.id, "Payment", value["Id"])
    return str(value["Id"])


def _create_expense(connection, expense, event):
    if expense.status != "APPROVED":
        raise QuickBooksBlocked("UNAPPROVED_OWNER_EXPENSE_NOT_EXPORTABLE")
    mapped = _map(connection.realm_id, "EXPENSE", expense.id)
    if mapped:
        return mapped.qbo_id
    bank_account = _setting("QUICKBOOKS_EXPENSE_BANK_ACCOUNT_ID")
    if not bank_account:
        raise QuickBooksBlocked("QUICKBOOKS_EXPENSE_BANK_MAPPING_MISSING")
    category_key = re.sub(r"[^A-Z0-9]", "_", expense.category.upper())
    expense_account = _setting("QUICKBOOKS_EXPENSE_ACCOUNT_ID_" + category_key)
    if not expense_account:
        expense_account = _setting("QUICKBOOKS_EXPENSE_ACCOUNT_ID_DEFAULT")
    if not expense_account:
        raise QuickBooksBlocked("QUICKBOOKS_EXPENSE_ACCOUNT_MAPPING_MISSING")
    currency = _verify_currency(connection)
    payload = {
        "PaymentType": "Cash",
        "AccountRef": {"value": bank_account},
        "TxnDate": expense.incurred_on.isoformat(),
        "CurrencyRef": {"value": currency},
        "Line": [{
            "Amount": expense.amount_ugx,
            "DetailType": "AccountBasedExpenseLineDetail",
            "Description": expense.description[:4000],
            "AccountBasedExpenseLineDetail": {"AccountRef": {"value": expense_account}},
        }],
        "PrivateNote": "KATS approved owner expense " + expense.id,
    }
    response = _qbo_call(
        connection, "POST", "purchase", body=payload, event_key=event.event_key,
    )
    value = response.get("Purchase", {})
    if not value.get("Id"):
        raise QuickBooksRetry("QuickBooks purchase response omitted its ID")
    _save_map(connection, "EXPENSE", expense.id, "Purchase", value["Id"])
    return str(value["Id"])


def _process_event(connection, event):
    if event.source_type == "INVOICE":
        source = db.session.get(Invoice, event.source_id)
        if not source:
            raise QuickBooksBlocked("SOURCE_INVOICE_MISSING")
        return _create_invoice(connection, source, event), "Invoice"
    if event.source_type == "PAYMENT":
        source = db.session.get(Payment, event.source_id)
        if not source:
            raise QuickBooksBlocked("SOURCE_PAYMENT_MISSING")
        return _create_payment(connection, source, event), "Payment"
    if event.source_type == "EXPENSE":
        source = db.session.get(Expense, event.source_id)
        if not source:
            raise QuickBooksBlocked("SOURCE_EXPENSE_MISSING")
        return _create_expense(connection, source, event), "Purchase"
    raise QuickBooksBlocked("UNKNOWN_SOURCE_TYPE")


def dispatch_quickbooks_batch(maximum=20):
    """Run from the trusted scheduled worker only; never called by a public API."""
    if type(maximum) is not int or not 1 <= maximum <= 100:
        raise ValueError("Invalid QuickBooks batch limit")
    configured = _credentials()
    environment = configured[-1]
    connection = _connection()
    if connection.environment != environment:
        raise QuickBooksBlocked("QUICKBOOKS_ENVIRONMENT_MISMATCH")
    processed = synced = blocked = retried = 0
    now = _utcnow()
    pending = (db.session.query(QuickBooksSyncEvent)
               .filter(
                   QuickBooksSyncEvent.status == "PENDING",
                   (QuickBooksSyncEvent.next_attempt_at.is_(None)
                    | (QuickBooksSyncEvent.next_attempt_at <= now)),
               )
               .order_by(QuickBooksSyncEvent.created_at, QuickBooksSyncEvent.id)
               .limit(maximum).all())
    for event in pending:
        processed += 1
        try:
            qbo_id, qbo_type = _process_event(connection, event)
            event.qbo_id = qbo_id
            event.qbo_type = qbo_type
            event.status = "SYNCED"
            event.synced_at = _utcnow()
            event.attempt_count += 1
            event.last_error_code = None
            connection.last_sync_at = _utcnow()
            connection.last_error_code = None
            connection.updated_at = _utcnow()
            db.session.commit()
            synced += 1
        except QuickBooksBlocked as error:
            event.status = "BLOCKED"
            event.attempt_count += 1
            event.last_error_code = str(error)[:80]
            connection.last_error_code = str(error)[:80]
            db.session.commit()
            blocked += 1
        except QuickBooksRetry as error:
            event.attempt_count += 1
            event.next_attempt_at = _utcnow() + timedelta(
                seconds=min(3600, 30 * (2 ** min(event.attempt_count, 7)))
            )
            event.last_error_code = hashlib.sha256(str(error).encode()).hexdigest()[:24]
            db.session.commit()
            retried += 1
        except Exception:
            db.session.rollback()
            raise
    return {"processed": processed, "synced": synced, "blocked": blocked, "retried": retried}


@quickbooks_api.get("/quickbooks/connect")
@roles("OWNER", "SUPER_ADMIN")
def quickbooks_connect(user):
    try:
        client_id, _, redirect_uri, _, _ = _credentials()
    except QuickBooksBlocked as error:
        return fail("QuickBooks is not configured: " + str(error), 503)
    raw_state = secrets.token_urlsafe(48)
    db.session.add(QuickBooksOAuthState(
        state_hash=hashlib.sha256(raw_state.encode("ascii")).hexdigest(),
        initiated_by=user.id,
        expires_at=_utcnow() + timedelta(minutes=10),
    ))
    audit(user, "quickbooks.oauth_started", "quickbooks", "connection")
    db.session.commit()
    params = {
        "client_id": client_id,
        "response_type": "code",
        "scope": SCOPE,
        "redirect_uri": redirect_uri,
        "state": raw_state,
    }
    return redirect(OAUTH_AUTHORIZE + "?" + urlencode(params), code=302)


@quickbooks_api.get("/quickbooks/callback")
def quickbooks_callback():
    from .document_rls import trusted_integration_scope
    with trusted_integration_scope():
        return _quickbooks_callback_scoped()


def _quickbooks_callback_scoped():
    raw_state = request.args.get("state", "")
    code = request.args.get("code", "")
    realm_id = request.args.get("realmId", "")
    if not isinstance(raw_state, str) or not 40 <= len(raw_state) <= 150:
        return fail("Invalid QuickBooks authorization state", 400)
    digest = hashlib.sha256(raw_state.encode("ascii", errors="ignore")).hexdigest()
    oauth_state = db.session.query(QuickBooksOAuthState).filter_by(
        state_hash=digest, consumed_at=None
    ).with_for_update().first()
    if not oauth_state or oauth_state.expires_at <= _utcnow():
        return fail("QuickBooks authorization state expired; reconnect from KATS", 400)
    oauth_state.consumed_at = _utcnow()
    account = db.session.get(User, oauth_state.initiated_by)
    if not account or not account.is_active or account.role not in {"OWNER", "SUPER_ADMIN"}:
        db.session.commit()
        return fail("The KATS account that started this connection is no longer authorized", 403)
    if request.args.get("error"):
        db.session.commit()
        return redirect(app_origin() + "/quickbooks?connected=0", code=302)
    if not code or not re.fullmatch(r"[0-9]{5,32}", realm_id):
        db.session.commit()
        return fail("QuickBooks did not return an authorization code and company ID", 400)
    try:
        client_id, client_secret, redirect_uri, _, environment = _credentials()
        response = httpx.post(
            OAUTH_TOKEN,
            auth=(client_id, client_secret),
            data={"grant_type": "authorization_code", "code": code,
                  "redirect_uri": redirect_uri},
            headers={"Accept": "application/json"},
            timeout=20.0,
        )
        if response.status_code != 200:
            db.session.commit()
            return fail("QuickBooks token exchange was rejected; reconnect and check Intuit app settings", 502)
        tokens = response.json()
        if not tokens.get("access_token") or not tokens.get("refresh_token"):
            db.session.commit()
            return fail("QuickBooks returned an incomplete authorization response", 502)
        now = _utcnow()
        connection = db.session.query(QuickBooksConnection).filter_by(realm_id=realm_id).with_for_update().first()
        if not connection:
            connection = QuickBooksConnection(
                realm_id=realm_id, status="CONNECTED", environment=environment,
                access_token_ciphertext=_encrypt(tokens["access_token"]),
                refresh_token_ciphertext=_encrypt(tokens["refresh_token"]),
                access_expires_at=now + timedelta(seconds=int(tokens.get("expires_in", 3600))),
                refresh_expires_at=(
                    now + timedelta(seconds=int(tokens["x_refresh_token_expires_in"]))
                    if tokens.get("x_refresh_token_expires_in") else None
                ),
                connected_by=account.id,
            )
            db.session.add(connection)
        else:
            connection.status = "CONNECTED"
            connection.environment = environment
            connection.access_token_ciphertext = _encrypt(tokens["access_token"])
            connection.refresh_token_ciphertext = _encrypt(tokens["refresh_token"])
            connection.access_expires_at = now + timedelta(seconds=int(tokens.get("expires_in", 3600)))
            connection.refresh_expires_at = (
                now + timedelta(seconds=int(tokens["x_refresh_token_expires_in"]))
                if tokens.get("x_refresh_token_expires_in") else None
            )
            connection.connected_by = account.id
            connection.updated_at = now
            connection.last_error_code = None
        audit(account, "quickbooks.oauth_connected", "quickbooks", realm_id)
        db.session.commit()
    except QuickBooksBlocked:
        db.session.rollback()
        return fail("QuickBooks token encryption is not configured correctly", 503)
    except httpx.HTTPError:
        db.session.rollback()
        return fail("QuickBooks authorization could not be completed; reconnect to retry", 502)
    return redirect(app_origin() + "/quickbooks?connected=1", code=302)


@quickbooks_api.get("/quickbooks/status")
@roles("OWNER", "SUPER_ADMIN", "ACCOUNTANT")
def quickbooks_status(user):
    connection = (db.session.query(QuickBooksConnection)
                  .order_by(QuickBooksConnection.updated_at.desc(), QuickBooksConnection.id.desc())
                  .first())
    counts = dict(db.session.query(
        QuickBooksSyncEvent.status, func.count(QuickBooksSyncEvent.id)
    ).group_by(QuickBooksSyncEvent.status).all())
    configured = all(_setting(name) for name in (
        "QUICKBOOKS_CLIENT_ID", "QUICKBOOKS_CLIENT_SECRET",
        "QUICKBOOKS_REDIRECT_URI", "QUICKBOOKS_TOKEN_ENCRYPTION_KEY",
        "QUICKBOOKS_CURRENCY_CODE",
    )) and _setting("QUICKBOOKS_ENV").lower() in API_BASES
    return jsonify(
        configured=configured,
        connected=bool(connection and connection.status == "CONNECTED"),
        status=connection.status if connection else "NOT_CONNECTED",
        environment=connection.environment if connection else _setting("QUICKBOOKS_ENV") or None,
        realm_id=connection.realm_id if connection else None,
        last_sync_at=connection.last_sync_at if connection else None,
        last_error_code=connection.last_error_code if connection else None,
        pending=int(counts.get("PENDING", 0)),
        blocked=int(counts.get("BLOCKED", 0)),
        failed=int(counts.get("FAILED", 0)),
        synced=int(counts.get("SYNCED", 0)),
    )


@quickbooks_api.get("/quickbooks/events")
@roles("OWNER", "SUPER_ADMIN", "ACCOUNTANT")
def quickbooks_events(user):
    rows = (db.session.query(QuickBooksSyncEvent)
            .order_by(QuickBooksSyncEvent.created_at.desc(), QuickBooksSyncEvent.id.desc())
            .limit(100).all())
    return jsonify(items=[{
        "id": row.id, "source_type": row.source_type, "source_id": row.source_id,
        "event_type": row.event_type, "status": row.status,
        "attempt_count": row.attempt_count, "last_error_code": row.last_error_code,
        "created_at": row.created_at, "synced_at": row.synced_at,
    } for row in rows])


@quickbooks_api.post("/quickbooks/sync")
@roles("OWNER", "SUPER_ADMIN")
def queue_quickbooks_sync(user):
    connection = (db.session.query(QuickBooksConnection)
                  .filter_by(status="CONNECTED")
                  .order_by(QuickBooksConnection.updated_at.desc(),
                            QuickBooksConnection.id.desc()).first())
    if not connection:
        return fail("Connect an authorized QuickBooks company before queuing financial records", 409)
    try:
        configured = _credentials()
    except QuickBooksBlocked as error:
        return fail("QuickBooks configuration is incomplete: " + str(error), 503)
    if connection.environment != configured[-1]:
        return fail("Connected QuickBooks company environment does not match server configuration", 409)
    invoices = db.session.query(Invoice).filter(Invoice.status != "VOID").order_by(Invoice.created_at).limit(5000).all()
    payments = db.session.query(Payment).filter(Payment.status == "RECONCILED").order_by(Payment.created_at).limit(5000).all()
    expenses = db.session.query(Expense).filter(Expense.status == "APPROVED").order_by(Expense.created_at).limit(5000).all()
    created = 0
    for invoice in invoices:
        event, fresh = enqueue_invoice(invoice)
        created += int(fresh)
        if event.status == "BLOCKED":
            event.status = "PENDING"
            event.next_attempt_at = None
            event.last_error_code = None
    for payment in payments:
        event, fresh = enqueue_payment(payment)
        created += int(fresh)
        if event and event.status == "BLOCKED":
            event.status = "PENDING"
            event.next_attempt_at = None
            event.last_error_code = None
    for expense in expenses:
        event, fresh = enqueue_expense(expense)
        created += int(fresh)
        if event and event.status == "BLOCKED":
            event.status = "PENDING"
            event.next_attempt_at = None
            event.last_error_code = None
    audit(user, "quickbooks.sync_queued", "quickbooks", "financial-history",
          invoices=len(invoices), payments=len(payments), expenses=len(expenses),
          new_events=created)
    db.session.commit()
    try:
        from .tasks import sync_quickbooks
        sync_quickbooks.delay()
    except Exception:
        current_app.logger.info("QuickBooks outbox queued; external worker will process it")
    return jsonify(
        queued=created,
        invoice_sources=len(invoices),
        verified_payment_sources=len(payments),
        approved_expense_sources=len(expenses),
        message="Eligible accounting records were queued. Check the sync register for provider-confirmed results."
    ), 202


@quickbooks_api.post("/quickbooks/disconnect")
@roles("OWNER", "SUPER_ADMIN")
def disconnect_quickbooks(user):
    row = (db.session.query(QuickBooksConnection)
           .order_by(QuickBooksConnection.updated_at.desc(), QuickBooksConnection.id.desc())
           .with_for_update().first())
    if not row:
        return fail("No QuickBooks connection exists", 404)
    row.status = "DISCONNECTED"
    row.access_token_ciphertext = ""
    row.refresh_token_ciphertext = ""
    row.updated_at = _utcnow()
    audit(user, "quickbooks.disconnected", "quickbooks", row.realm_id)
    db.session.commit()
    return jsonify(status="DISCONNECTED", message="QuickBooks connection disconnected.")
