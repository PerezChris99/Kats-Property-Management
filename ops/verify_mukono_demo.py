"""Read-only integrity verifier for the isolated synthetic Mukono demo."""
from __future__ import annotations

from collections import Counter
import json
import os
from pathlib import Path
from sys import path as sys_path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys_path:
    sys_path.insert(0, str(BACKEND))

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.document_rls import trusted_worker_scope  # noqa: E402
from app.models import (  # noqa: E402
    AuditLog, Building, CaretakerAssignment, Expense, ExpenseEvent, Floor,
    Inspection, Invoice, InvoiceLine, Lease, LedgerEntry, MaintenanceRequest,
    Payment, Property, Role, RolePermission, Room, RoomStateHistory, Tenant, User,
)
from app.finance.gl_models import GLAccount, GLEvent, GLLine  # noqa: E402
from app.journal_models import JournalEvent  # noqa: E402
from seed_mukono_demo import validate_target_environment  # noqa: E402


def require(condition, message):
    if not condition:
        raise RuntimeError("Mukono demo verification failed: " + message)


def verify():
    validate_target_environment()
    app = create_app()
    with app.app_context(), trusted_worker_scope():
        users = db.session.query(User).all()
        user_roles = Counter(user.role for user in users)
        require(len(users) == 105, f"expected 105 users, found {len(users)}")
        require(user_roles == Counter({
            "OWNER": 1, "SUPER_ADMIN": 1, "MANAGER": 1,
            "ACCOUNTANT": 1, "CARETAKER": 1, "TENANT": 100
        }), f"unexpected role counts: {dict(user_roles)}")
        active_users = [user for user in users if user.is_active]
        active_roles = Counter(user.role for user in active_users)
        require(len(active_users) == 15, f"expected 15 enabled login accounts, found {len(active_users)}")
        require(active_roles == Counter({
            "OWNER": 1, "SUPER_ADMIN": 1, "MANAGER": 1,
            "ACCOUNTANT": 1, "CARETAKER": 1, "TENANT": 10
        }), f"unexpected enabled login counts: {dict(active_roles)}")
        expected_active_tenants = {
            f"tenant{index:03d}@demo.mukono.kats.invalid" for index in range(1, 11)
        }
        actual_active_tenants = {
            user.email for user in active_users if user.role == "TENANT"
        }
        require(actual_active_tenants == expected_active_tenants,
                "only tenant001 through tenant010 may have active tenant logins")
        require(
            sum(user.role == "TENANT" and not user.is_active for user in users) == 90,
            "exactly 90 historical tenant login identities must remain disabled",
        )

        expected_staff = {
            "owner@demo.mukono.kats.invalid": "OWNER",
            "superadmin@demo.mukono.kats.invalid": "SUPER_ADMIN",
            "manager@demo.mukono.kats.invalid": "MANAGER",
            "accountant@demo.mukono.kats.invalid": "ACCOUNTANT",
            "caretaker@demo.mukono.kats.invalid": "CARETAKER",
        }
        for email, role in expected_staff.items():
            account = db.session.query(User).filter_by(email=email).one_or_none()
            require(account is not None and account.role == role, "staff identity/role mismatch for " + email)

        properties = db.session.query(Property).all()
        buildings = db.session.query(Building).count()
        floors = db.session.query(Floor).count()
        rooms = db.session.query(Room).all()
        tenants = db.session.query(Tenant).all()
        leases = db.session.query(Lease).all()
        invoices = db.session.query(Invoice).all()
        invoice_lines = db.session.query(InvoiceLine).count()
        payments = db.session.query(Payment).all()
        expenses = db.session.query(Expense).all()
        expense_events = db.session.query(ExpenseEvent).count()
        maintenance = db.session.query(MaintenanceRequest).count()
        inspections = db.session.query(Inspection).count()
        assignments = db.session.query(CaretakerAssignment).count()
        roles = db.session.query(Role).count()
        permissions = db.session.query(RolePermission).count()

        require(len(properties) == 10 and all(p.district == "Mukono" for p in properties),
                "the ten properties are not all in Mukono District")
        require(buildings == 10 and floors == 30, "building/floor counts differ")
        require(len(rooms) == 120, f"expected 120 rooms, found {len(rooms)}")
        require(sum(room.status == "OCCUPIED" for room in rooms) == 100, "occupied room count differs")
        require(sum(room.status == "VACANT" for room in rooms) == 20, "vacant room count differs")
        require(len(tenants) == 100 and len(leases) == 100, "tenant or lease count differs")
        require(all(lease.status == "ACTIVE" for lease in leases), "a seeded lease is not active")
        require(len(invoices) == 200 and invoice_lines == 200, "invoice/line counts differ")
        require(len(expenses) == 20 and expense_events == 16, "expense/approval counts differ")
        require(maintenance == 25 and inspections == 10, "maintenance/inspection counts differ")
        require(assignments == 120, "caretaker is not assigned to every seeded room")
        require(roles == 6 and permissions > 0, "role/permission registry is not populated")
        require(all(payment.status == "RECONCILED" for payment in payments),
                "a synthetic demo payment is not reconciled")
        require(len(payments) > 0, "no demo payments were seeded")

        # Every tenant login must resolve to its own profile, active lease and
        # two billing periods. This catches accidental orphaned demo accounts.
        for tenant_user in (u for u in users if u.role == "TENANT"):
            tenant = db.session.query(Tenant).filter_by(user_id=tenant_user.id).one_or_none()
            require(tenant is not None, "tenant login has no linked tenant profile")
            active_lease = db.session.query(Lease).filter_by(tenant_id=tenant.id, status="ACTIVE").one_or_none()
            require(active_lease is not None, "tenant login has no active lease")
            invoice_count = db.session.query(Invoice).filter_by(tenant_id=tenant.id).count()
            require(invoice_count == 2, "tenant login does not have two rent invoices")

        paid_total = sum(payment.amount_ugx for payment in payments)
        invoice_paid_total = sum(invoice.paid_ugx for invoice in invoices)
        require(paid_total == invoice_paid_total, "invoice paid totals do not equal reconciled payment rows")

        legacy_invoice_events = db.session.query(LedgerEntry).filter_by(event="INVOICE_ISSUED").count()
        legacy_payment_events = db.session.query(LedgerEntry).filter_by(event="PAYMENT_RECEIVED").count()
        require(legacy_invoice_events == 200, "legacy ledger invoice event count differs")
        require(legacy_payment_events == len(payments), "legacy ledger payment event count differs")

        journal_events = db.session.query(JournalEvent).count()
        gl_accounts = db.session.query(GLAccount).count()
        gl_events = db.session.query(GLEvent).count()
        gl_lines = db.session.query(GLLine).all()
        approved_expenses = sum(expense.status == "APPROVED" for expense in expenses)
        require(journal_events == len(payments), "verified receipt journal count differs")
        require(gl_accounts >= 20, "account chart is incomplete")
        require(gl_events == len(invoices) + len(payments) + approved_expenses,
                "canonical GL event count differs")
        require(len(gl_lines) == gl_events * 2, "canonical GL is missing balanced line pairs")
        require(sum(line.debit_ugx for line in gl_lines) == sum(line.credit_ugx for line in gl_lines),
                "canonical double-entry ledger is not balanced")

        # No real/business identities are permitted in this dataset.
        require(all(user.email.endswith("@demo.mukono.kats.invalid") for user in users),
                "a non-demo identity exists in the synthetic database")
        require(not any(os.getenv(flag, "false").lower() == "true"
                        for flag in ("MTN_MOMO_ENABLED", "AIRTEL_MONEY_ENABLED", "EFRIS_ENABLED")),
                "a live provider is enabled in the demo runtime")

        report = {
            "verified": True,
            "accounts": dict(user_roles),
            "active_login_accounts": dict(active_roles),
            "properties": len(properties),
            "buildings": buildings,
            "floors": floors,
            "rooms": {"total": len(rooms), "occupied": 100, "vacant": 20},
            "tenants": len(tenants),
            "active_leases": len(leases),
            "invoices": len(invoices),
            "invoice_lines": invoice_lines,
            "reconciled_demo_payments": len(payments),
            "maintenance_requests": maintenance,
            "expenses": len(expenses),
            "approved_expenses": approved_expenses,
            "inspections": inspections,
            "caretaker_assignments": assignments,
            "legacy_ledger_events": legacy_invoice_events + legacy_payment_events,
            "receipt_journal_events": journal_events,
            "general_ledger_events": gl_events,
            "general_ledger_lines": len(gl_lines),
            "double_entry_balanced": True,
            "route_permissions": permissions,
        }
        print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    verify()
