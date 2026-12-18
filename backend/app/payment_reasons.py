"""Validate auditable payment-purpose tags against invoice line items."""
from sqlalchemy import func
from .extensions import db
from .models import InvoiceLine

PAYMENT_REASON_TYPES = (
    "RENT", "WATER", "ELECTRICITY", "GARBAGE", "INTERNET",
    "SECURITY_DEPOSIT", "MAINTENANCE", "PARKING", "CLEANING",
    "DAMAGE", "LATE_FEE", "MISCELLANEOUS", "UNALLOCATED",
)


def validate_payment_reason(invoice_id: str, charge_type: str) -> str | None:
    """Return a safe validation message, or None when the reason is valid.

    Historical/unitemized invoices may be paid as UNALLOCATED. An itemized
    invoice requires the payment purpose to match one of its actual charge
    lines; this is an audit tag and does not replace invoice balance controls.
    """
    if charge_type not in PAYMENT_REASON_TYPES:
        return "Choose a supported payment reason"
    line_count = db.session.query(func.count(InvoiceLine.id)).filter_by(
        invoice_id=invoice_id
    ).scalar() or 0
    if line_count == 0:
        if charge_type != "UNALLOCATED":
            return "This legacy invoice has no itemized charges; use Unallocated balance"
        return None
    if charge_type == "UNALLOCATED":
        return "Choose the itemized charge this payment is for"
    exists = db.session.query(InvoiceLine.id).filter_by(
        invoice_id=invoice_id, charge_type=charge_type
    ).first()
    if not exists:
        return "Selected payment reason is not an item on this invoice"
    return None
