"""Create a 100-profile Mukono dataset with ten enabled tenant demo logins.

This is an operator-run, one-time seed for the dedicated Neon mukono-demo
branch only. It refuses any other project, branch, host, database, or non-empty
operational database. It creates 100 linked tenant profiles but enables only
tenant001–tenant010 for sign-in; the remaining 90 identities stay disabled so
historical lease and financial records remain intact. Landlord and tenant demo
passwords are public preview credentials; the staff password remains private.
"""
from __future__ import annotations

import os
import stat
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from sys import path as sys_path
from urllib.parse import parse_qs, urlparse

from argon2 import PasswordHasher

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys_path:
    sys_path.insert(0, str(BACKEND))

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import (  # noqa: E402
    AuditLog, Building, CaretakerAssignment, Expense, ExpenseEvent, Floor,
    Inspection, Invoice, InvoiceLine, Lease, LedgerEntry, MaintenanceRequest,
    Permission, Payment, Property, Role, RolePermission, Room, RoomStateHistory,
    Tenant, User,
)
from app.document_rls import trusted_worker_scope  # noqa: E402

PROJECT_ID = "little-mountain-04838983"
BRANCH_ID = "br-aged-art-bc5duvy4"
DATABASE_NAME = "katsproperty"
DATABASE_HOSTS = {
    "ep-lucky-wildflower-bc3vozmv.c-16.us-east-1.aws.neon.tech",
    "ep-lucky-wildflower-bc3vozmv-pooler.c-16.us-east-1.aws.neon.tech",
}
EMAIL_DOMAIN = "demo.mukono.kats.invalid"
STAFF = (
    ("OWNER", "Demo Landlord — Grace Namatovu", "owner"),
    ("SUPER_ADMIN", "Demo Super Admin — Peter Waiswa", "superadmin"),
    ("MANAGER", "Demo Property Manager — Brian Ssemakula", "manager"),
    ("ACCOUNTANT", "Demo Accountant — Esther Nakato", "accountant"),
    ("CARETAKER", "Demo Caretaker — Isaac Mugisha", "caretaker"),
)
FIRST_NAMES = (
    "Sarah", "Brian", "Esther", "Isaac", "Ruth",
    "Daniel", "Mariam", "Paul", "Grace", "Peter",
)
FAMILY_NAMES = (
    "Namusoke", "Ssemakula", "Nakato", "Mugisha", "Nanyonjo",
    "Kato", "Nankya", "Ssewankambo", "Achieng", "Waiswa",
)
# The administrative names are district localities, not invented postal
# addresses. All buildings and residents below are synthetic demo records.
PROPERTIES = (
    ("Mukono Central Court (Demo)", "Mukono Central Division", 230_000),
    ("Goma-Seeta Residences (Demo)", "Goma Division / Seeta corridor", 220_000),
    ("Seeta-Namuganga Flats (Demo)", "Seeta-Namuganga Sub-county", 205_000),
    ("Nakisunga Garden Court (Demo)", "Nakisunga Sub-county", 190_000),
    ("Nama Hill Apartments (Demo)", "Nama Sub-county", 185_000),
    ("Kyampisi Family Homes (Demo)", "Kyampisi Sub-county", 175_000),
    ("Kasawo Market View (Demo)", "Kasawo Sub-county", 165_000),
    ("Nagojje Court (Demo)", "Nagojje Sub-county", 155_000),
    ("Ntunda Homes (Demo)", "Ntunda Sub-county", 150_000),
    ("Katosi Lakeside Court (Demo)", "Katosi Town Council", 180_000),
)
OCCUPIED_TENANTS = 100
ACTIVE_TENANT_LOGINS = 10
ROOMS_PER_PROPERTY = 12
EXPECTED_USERS = OCCUPIED_TENANTS + len(STAFF)
EXPECTED_ACTIVE_USERS = ACTIVE_TENANT_LOGINS + len(STAFF)


def validate_target_environment(environ=None):
    """Validate the exact isolated Neon target before creating the Flask app."""
    env = os.environ if environ is None else environ
    expected = {
        "APP_ENV": "staging",
        "KATS_MUKONO_DEMO_SEED": "1",
        "KATS_MUKONO_NEON_PROJECT_ID": PROJECT_ID,
        "KATS_MUKONO_NEON_BRANCH_ID": BRANCH_ID,
    }
    for key, value in expected.items():
        if env.get(key) != value:
            raise RuntimeError(f"{key} must equal the approved Mukono demo target value")

    raw_url = env.get("DATABASE_URL", "")
    parsed = urlparse(raw_url)
    ssl_mode = parse_qs(parsed.query).get("sslmode", [""])[0]
    if (
        parsed.scheme not in ("postgresql", "postgresql+psycopg")
        or parsed.hostname not in DATABASE_HOSTS
        or parsed.path != f"/{DATABASE_NAME}"
        or parsed.username != "katsproperty_owner"
        or not parsed.password
        or ssl_mode != "verify-full"
    ):
        raise RuntimeError(
            "DATABASE_URL must use katsproperty_owner on the exact Mukono Neon endpoint/database "
            "with credentials and sslmode=verify-full"
        )
    for provider in ("MTN_MOMO_ENABLED", "AIRTEL_MONEY_ENABLED", "EFRIS_ENABLED"):
        if env.get(provider, "false").lower() == "true":
            raise RuntimeError("Synthetic demo seeding cannot enable live financial providers")
    passwords = {
        "landlord": env.get("KATS_MUKONO_LANDLORD_PASSWORD", ""),
        "staff": env.get("KATS_MUKONO_STAFF_PASSWORD", ""),
        "tenant": env.get("KATS_MUKONO_TENANT_PASSWORD", ""),
    }
    for account_group, password in passwords.items():
        if len(password) < 16 or password.startswith(("REPLACE", "development")):
            raise RuntimeError(
                f"A 16+ character synthetic {account_group} demo password is required"
            )
    return parsed


def previous_month(value: date) -> date:
    return (value.replace(day=1) - timedelta(days=1)).replace(day=1)


def month_end(value: date) -> date:
    return (value.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


def make_tenant_name(index: int) -> str:
    # A deterministic 10 x 10 matrix produces 100 distinctive but explicitly
    # fictional Ugandan-style names. "Demo Tenant NNN" prevents real-person use.
    given = FIRST_NAMES[(index - 1) // len(FAMILY_NAMES)]
    family = FAMILY_NAMES[(index - 1) % len(FAMILY_NAMES)]
    return f"Demo Tenant {index:03d} — {given} {family}"


def email_for_tenant(index: int) -> str:
    return f"tenant{index:03d}@{EMAIL_DOMAIN}"


def ensure_permissions(app) -> int:
    """Seed the route-role registry without changing any existing grant."""
    role_names = ("OWNER", "MANAGER", "ACCOUNTANT", "CARETAKER", "TENANT", "SUPER_ADMIN")
    for name in role_names:
        if db.session.get(Role, name) is None:
            db.session.add(Role(name=name, description="Kats " + name.replace("_", " ").title()))
    db.session.flush()

    created = 0
    for endpoint, view in app.view_functions.items():
        allowed = getattr(view, "__allowed_roles__", None)
        if allowed is None:
            continue
        permission_name = "route:" + endpoint
        if db.session.get(Permission, permission_name) is not None:
            continue
        db.session.add(Permission(name=permission_name, description="Route " + endpoint))
        db.session.flush()
        for role_name in allowed:
            db.session.add(RolePermission(role_name=role_name, permission_name=permission_name))
        created += 1
    return created


def existing_seed_state():
    """Return true only for a complete, untouched existing Mukono fixture."""
    total_users = db.session.query(User.id).count()
    if total_users == 0:
        operational_models = (
            Property, Building, Floor, Room, Tenant, Lease, Invoice, Payment,
            LedgerEntry, MaintenanceRequest, Expense, ExpenseEvent, Inspection,
            CaretakerAssignment, AuditLog, RoomStateHistory,
        )
        occupied = [model.__tablename__ for model in operational_models
                    if db.session.query(model).limit(1).first() is not None]
        if occupied:
            raise RuntimeError(
                "Database has operational data but no demo users; refusing to mix datasets: "
                + ", ".join(occupied)
            )
        return False

    expected_emails = {f"{local_part}@{EMAIL_DOMAIN}" for _role, _name, local_part in STAFF}
    expected_emails.update(email_for_tenant(i) for i in range(1, OCCUPIED_TENANTS + 1))
    users = db.session.query(User).all()
    actual_emails = {user.email for user in users}
    if total_users != EXPECTED_USERS or actual_emails != expected_emails:
        raise RuntimeError("Database is not empty and is not the complete Mukono demo; refusing changes")
    expected_roles = {f"{local_part}@{EMAIL_DOMAIN}": role for role, _name, local_part in STAFF}
    expected_roles.update({email_for_tenant(i): "TENANT" for i in range(1, OCCUPIED_TENANTS + 1)})
    if any(expected_roles.get(user.email) != user.role for user in users):
        raise RuntimeError("A Mukono demo account has an unexpected role; refusing changes")

    expected_active_emails = {
        f"{local_part}@{EMAIL_DOMAIN}" for _role, _name, local_part in STAFF
    }
    expected_active_emails.update(
        email_for_tenant(i) for i in range(1, ACTIVE_TENANT_LOGINS + 1)
    )
    actual_active_emails = {user.email for user in users if user.is_active}
    if actual_active_emails != expected_active_emails:
        raise RuntimeError(
            "Existing Mukono demo must have exactly five active staff logins and "
            "the first ten active tenant logins; refusing changes"
        )
    counts = {
        "properties": db.session.query(Property.id).count(),
        "rooms": db.session.query(Room.id).count(),
        "tenants": db.session.query(Tenant.id).count(),
        "leases": db.session.query(Lease.id).count(),
        "invoices": db.session.query(Invoice.id).count(),
    }
    if counts != {
        "properties": 10, "rooms": 120, "tenants": 100, "leases": 100, "invoices": 200
    }:
        raise RuntimeError("Existing Mukono demo is incomplete; passwords and seed data will not be reset")
    return True


def ensure_schema():
    from sqlalchemy import inspect
    expected_tables = (
        "users", "roles", "permissions", "role_permissions", "properties",
        "buildings", "floors", "rooms", "tenants", "leases", "invoices",
        "invoice_lines", "payments", "ledger_entries", "maintenance_requests",
        "expenses", "expense_events", "inspections", "caretaker_assignments",
        "room_state_history", "audit_logs", "journal_events", "journal_lines",
        "gl_accounts", "gl_events", "gl_lines",
    )
    inspector = inspect(db.engine)
    missing = [name for name in expected_tables if not inspector.has_table(name)]
    if missing:
        raise RuntimeError(
            "Run the full Alembic migration chain before seeding. Missing: "
            + ", ".join(missing)
        )


def write_credentials(rows):
    """Write public demo account identities to a Git-ignored local reference file."""
    target = Path(os.getenv(
        "KATS_MUKONO_CREDENTIALS_FILE",
        str(ROOT / ".local" / "mukono-demo-credentials.txt"),
    )).expanduser()
    if not target.is_absolute():
        target = ROOT / target
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise RuntimeError(
            f"Credential file already exists at {target}; refusing to overwrite it"
        ) from None
    content = [
        "KATS MUKONO DISTRICT — SYNTHETIC DEMO LOGINS",
        "All names, accounts, records, properties and payment references are fictitious.",
        "The shared synthetic demo password is intentionally public and is also shown on the sign-in form.",
        "",
    ]
    content.extend(f"{name}\nRole: {role}\nEmail: {email}\nPassword: {password}\n"
                   for name, role, email, password in rows)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write("\n".join(content))
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(target, stat.S_IRUSR | stat.S_IWUSR)
    except Exception:
        try:
            target.unlink(missing_ok=True)
        finally:
            raise
    return target


def create_account(hasher, credentials, role, full_name, email, password, *, is_active=True):
    if len(password) < 16:
        raise RuntimeError("Synthetic demo account password is too short")
    user = User(
        full_name=full_name,
        email=email,
        password_hash=hasher.hash(password),
        role=role,
        is_active=is_active,
    )
    db.session.add(user)
    db.session.flush()
    # Only enabled sign-in identities belong in the private demo login sheet.
    if is_active:
        credentials.append((full_name, role, email, password))
    return user


def seed():
    validate_target_environment()
    app = create_app()
    credentials = []
    credential_file = None

    with app.app_context(), trusted_worker_scope():
        ensure_schema()
        landlord_password = os.environ["KATS_MUKONO_LANDLORD_PASSWORD"]
        staff_password = os.environ["KATS_MUKONO_STAFF_PASSWORD"]
        tenant_password = os.environ["KATS_MUKONO_TENANT_PASSWORD"]
        if existing_seed_state():
            print(
                "[MUKONO] Complete 100-profile dataset with ten active tenant logins "
                "already exists. No passwords or records were changed. Use the existing "
                "private credential file or the account recovery workflow."
            )
            return

        permissions_created = ensure_permissions(app)
        hasher = PasswordHasher()
        owner = None
        staff_users = {}
        for role, name, local_part in STAFF:
            account_password = landlord_password if role == "OWNER" else staff_password
            user = create_account(
                hasher, credentials, role, name,
                f"{local_part}@{EMAIL_DOMAIN}", account_password,
            )
            staff_users[role] = user
            if role == "OWNER":
                owner = user

        caretaker = staff_users["CARETAKER"]
        manager = staff_users["MANAGER"]
        accountant = staff_users["ACCOUNTANT"]
        now_local = datetime.now(timezone(timedelta(hours=3)))
        today = now_local.date()
        billing_months = (previous_month(today), today.replace(day=1))
        all_rooms = []
        property_rows = []

        for property_index, (property_name, locality, base_rent) in enumerate(PROPERTIES):
            prop = Property(
                name=property_name,
                address=f"{locality}, Mukono District, Uganda",
                district="Mukono",
            )
            db.session.add(prop)
            db.session.flush()
            property_rows.append(prop)

            building = Building(
                property_id=prop.id,
                name="Main Residential Block",
                description="Synthetic Mukono acceptance dataset; not a real building",
            )
            db.session.add(building)
            db.session.flush()

            floors = []
            for level, label in enumerate(("Ground Floor", "First Floor", "Second Floor")):
                floor = Floor(building_id=building.id, level=level, label=label)
                db.session.add(floor)
                db.session.flush()
                floors.append(floor)

            for room_index in range(ROOMS_PER_PROPERTY):
                if room_index < 3:
                    unit_type, uplift = "Single room", 0
                elif room_index < 6:
                    unit_type, uplift = "Self-contained", 120_000
                elif room_index < 10:
                    unit_type, uplift = "One-bedroom", 250_000
                else:
                    unit_type, uplift = "Two-bedroom", 400_000
                variation = (property_index * 947 + room_index * 731) % 45_000
                rent = base_rent + uplift + variation
                floor_index = room_index // 4
                room = Room(
                    property_id=prop.id,
                    floor_id=floors[floor_index].id,
                    number=f"MU{property_index + 1:02d}-{room_index + 1:02d}",
                    status="VACANT",
                    rent_ugx=rent,
                    deposit_ugx=rent,
                )
                db.session.add(room)
                all_rooms.append((prop, room, unit_type, locality))

        db.session.flush()
        # One hundred linked tenants occupy the first ten rooms in each
        # property. Two two-bedroom rooms remain vacant in every building.
        tenant_rows = []
        invoice_count = 0
        payment_count = 0
        maintenance_count = 0

        for index in range(1, OCCUPIED_TENANTS + 1):
            property_index = (index - 1) // 10
            unit_index = (index - 1) % 10
            prop, room, unit_type, locality = all_rooms[
                property_index * ROOMS_PER_PROPERTY + unit_index
            ]
            name = make_tenant_name(index)
            email = email_for_tenant(index)
            user = create_account(
                hasher, credentials, "TENANT", name, email, tenant_password,
                is_active=index <= ACTIVE_TENANT_LOGINS,
            )

            tenant = Tenant(
                user_id=user.id,
                full_name=name,
                phone=f"DEMO-MUKONO-{index:04d}",
                email=email,
            )
            db.session.add(tenant)
            db.session.flush()

            lease_start = today - timedelta(days=390 + (index % 360))
            lease_end = today + timedelta(days=365 + (index % 180))
            lease = Lease(
                tenant_id=tenant.id,
                room_id=room.id,
                start_date=lease_start,
                end_date=lease_end,
                rent_ugx=room.rent_ugx,
                deposit_ugx=room.deposit_ugx,
                due_day=5,
                status="ACTIVE",
            )
            db.session.add(lease)
            room.status = "OCCUPIED"
            db.session.flush()
            tenant_rows.append((user, tenant, lease, room, prop))

            db.session.add(RoomStateHistory(
                room_id=room.id,
                old_status="VACANT",
                new_status="OCCUPIED",
                reason="Synthetic Mukono demo lease",
                actor_id=owner.id,
            ))

            for period_index, month in enumerate(billing_months):
                payment_pattern = (index * 3 + month.month + period_index) % 7
                paid = (
                    room.rent_ugx if payment_pattern in (0, 1, 2)
                    else room.rent_ugx // 2 if payment_pattern in (3, 4)
                    else 0
                )
                invoice = Invoice(
                    invoice_number=f"MUK-DEMO-{index:03d}-{month:%Y%m}",
                    lease_id=lease.id,
                    tenant_id=tenant.id,
                    period_start=month,
                    period_end=month_end(month),
                    due_date=month.replace(day=5),
                    total_ugx=room.rent_ugx,
                    paid_ugx=paid,
                    status=(
                        "PAID" if paid == room.rent_ugx
                        else "PARTIALLY_PAID" if paid else "ISSUED"
                    ),
                )
                db.session.add(invoice)
                db.session.flush()
                invoice_count += 1

                invoice_line = InvoiceLine(
                    invoice_id=invoice.id,
                    description=f"Monthly rent — {unit_type.lower()} (synthetic)",
                    charge_type="RENT",
                    quantity=1,
                    unit_price_ugx=room.rent_ugx,
                    amount_ugx=room.rent_ugx,
                )
                db.session.add(invoice_line)
                db.session.add(LedgerEntry(
                    invoice_id=invoice.id,
                    event="INVOICE_ISSUED",
                    amount_ugx=room.rent_ugx,
                ))
                db.session.flush()
                from app.finance.ledger import post_invoice
                post_invoice(invoice, [(invoice_line.charge_type, invoice_line.amount_ugx)], actor_id=owner.id)

                if paid:
                    settlement_day = min(5, today.day) if month == today.replace(day=1) else 5
                    kampala = timezone(timedelta(hours=3))
                    settled = datetime(
                        month.year, month.month, settlement_day, 11,
                        tzinfo=kampala,
                    ).astimezone(timezone.utc)
                    payment = Payment(
                        invoice_id=invoice.id,
                        amount_ugx=paid,
                        method="BANK_TRANSFER" if index % 2 else "CASH",
                        status="RECONCILED",
                        settled_at=settled,
                        reference=f"MUK-SETTLED-{index:03d}-{month:%Y%m}",
                        idempotency_key=f"mukono-demo-payment-{index:03d}-{month:%Y%m}",
                        created_by=user.id,
                        reviewed_by=accountant.id,
                    )
                    db.session.add(payment)
                    db.session.flush()
                    payment_count += 1
                    db.session.add(LedgerEntry(
                        invoice_id=invoice.id,
                        payment_id=payment.id,
                        event="PAYMENT_RECEIVED",
                        amount_ugx=paid,
                    ))
                    from app.journal import post_receipt_journal
                    from app.finance.ledger import post_payment
                    post_receipt_journal(payment)
                    post_payment(payment, invoice, actor_id=accountant.id)

            if index % 4 == 0:
                maintenance = MaintenanceRequest(
                    room_id=room.id,
                    tenant_id=tenant.id,
                    title=(
                        "Kitchen tap leaking" if index % 3 == 0 else
                        "Bathroom water pressure" if index % 3 == 1 else
                        "External security light"
                    ),
                    description=(
                        f"Synthetic maintenance report for {locality}; "
                        "created only for application acceptance testing."
                    ),
                    priority=("LOW", "MEDIUM", "HIGH")[(index // 4) % 3],
                    status=("OPEN", "ASSIGNED", "IN_PROGRESS")[(index // 4) % 3],
                    idempotency_key=f"MUKONO-MAINT-{index:04d}",
                )
                db.session.add(maintenance)
                maintenance_count += 1

        # Assign the caretaker across the full synthetic portfolio.
        for prop, room, _unit_type, _locality in all_rooms:
            db.session.add(CaretakerAssignment(
                caretaker_user_id=caretaker.id,
                room_id=room.id,
            ))

        for index in range(1, 21):
            prop = property_rows[(index * 3) % len(property_rows)]
            approved = index % 5 != 0
            amount = 45_000 + ((index * 13_721) % 280_000)
            expense = Expense(
                property_id=prop.id,
                category=("Water", "Repairs", "Security", "Waste collection")[(index - 1) % 4],
                description=(
                    f"Synthetic {('water', 'repair', 'security', 'waste')[((index - 1) % 4)]} "
                    f"cost for {prop.name}; demo record {index:02d}"
                ),
                amount_ugx=amount,
                incurred_on=today - timedelta(days=(index * 3) % 75),
                created_by=accountant.id,
                idempotency_key=f"MUKONO-DEMO-EXP-{index:03d}",
                status="APPROVED" if approved else "PENDING_APPROVAL",
                reviewed_by=owner.id if approved else None,
                reviewed_at=datetime.now(timezone.utc) if approved else None,
            )
            db.session.add(expense)
            db.session.flush()
            if approved:
                db.session.add(ExpenseEvent(
                    expense_id=expense.id,
                    event="APPROVED",
                    amount_ugx=amount,
                    actor_id=owner.id,
                    reason="Approved synthetic demo expense",
                ))
                from app.finance.ledger import post_expense
                post_expense(expense, actor_id=owner.id)

        for index in range(0, 100, 10):
            user, tenant, lease, room, _prop = tenant_rows[index]
            db.session.add(Inspection(
                lease_id=lease.id,
                room_id=room.id,
                inspector_id=manager.id,
                kind="ROUTINE",
                condition_notes=(
                    "Synthetic routine inspection. Fixtures, locks and water points "
                    "recorded for workflow demonstration."
                ),
                damage_estimate_ugx=0,
                observed_on=today - timedelta(days=10 + index),
            ))

        db.session.add(AuditLog(
            actor_id=owner.id,
            action="mukono.demo.seed",
            target_type="demo_dataset",
            target_id=owner.id,
            details={
                "synthetic": True,
                "district": "Mukono",
                "tenants": 100,
                "tenant_login_accounts": ACTIVE_TENANT_LOGINS,
                "disabled_tenant_login_accounts": OCCUPIED_TENANTS - ACTIVE_TENANT_LOGINS,
                "staff_accounts": 5,
                "properties": 10,
                "rooms": 120,
                "occupied_rooms": 100,
                "vacant_rooms": 20,
                "leases": 100,
                "invoices": invoice_count,
                "payments": payment_count,
                "maintenance_requests": maintenance_count,
                "expenses": 20,
                "inspections": 10,
            },
        ))

        credential_file = write_credentials(credentials)
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            credential_file.unlink(missing_ok=True)
            raise

        print("[MUKONO] Synthetic Mukono dataset committed.")
        print(
            f"[MUKONO] Enabled logins: {EXPECTED_ACTIVE_USERS} "
            f"(5 staff + {ACTIVE_TENANT_LOGINS} tenants)"
        )
        print(
            f"[MUKONO] Tenant profiles: {OCCUPIED_TENANTS} "
            f"({OCCUPIED_TENANTS - ACTIVE_TENANT_LOGINS} linked logins disabled)"
        )
        print("[MUKONO] Properties: 10 | Rooms: 120 (100 occupied, 20 vacant)")
        print("[MUKONO] Leases: 100 | Invoices: 200")
        print(
            f"[MUKONO] Payments: {payment_count} | Maintenance requests: "
            f"{maintenance_count} | Expenses: 20 | Inspections: 10"
        )
        print(f"[MUKONO] New route permissions created: {permissions_created}")
        print(f"[MUKONO] Private login sheet: {credential_file}")
        print("[MUKONO] All names, emails, phones, buildings, invoices and payments are fictitious.")


if __name__ == "__main__":
    seed()
