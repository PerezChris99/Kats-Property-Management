"""Live Flask login, role-access and tenant-isolation acceptance for Mukono demo."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from sqlalchemy import text
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, VerifyMismatchError

BACKEND = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app import create_app
from app.extensions import db


STAFF = (
    ("owner@demo.mukono.kats.invalid", "OWNER"),
    ("superadmin@demo.mukono.kats.invalid", "SUPER_ADMIN"),
    ("manager@demo.mukono.kats.invalid", "MANAGER"),
    ("accountant@demo.mukono.kats.invalid", "ACCOUNTANT"),
    ("caretaker@demo.mukono.kats.invalid", "CARETAKER"),
)
TENANTS = tuple(
    (f"tenant{index:03d}@demo.mukono.kats.invalid", "TENANT")
    for index in range(1, 11)
)
PASSWORDS = {
    "OWNER": os.getenv("KATS_MUKONO_LANDLORD_PASSWORD", ""),
    "TENANT": os.getenv("KATS_MUKONO_TENANT_PASSWORD", ""),
    # Existing staff accounts retain the original shared seed password
    # during this landlord/tenant-only reset. A fresh seed uses the new staff
    # password automatically when no separate verification password is set.
    "SUPER_ADMIN": os.getenv(
        "KATS_MUKONO_STAFF_VERIFY_PASSWORD",
        os.getenv("KATS_MUKONO_STAFF_PASSWORD", ""),
    ),
    "MANAGER": os.getenv(
        "KATS_MUKONO_STAFF_VERIFY_PASSWORD",
        os.getenv("KATS_MUKONO_STAFF_PASSWORD", ""),
    ),
    "ACCOUNTANT": os.getenv(
        "KATS_MUKONO_STAFF_VERIFY_PASSWORD",
        os.getenv("KATS_MUKONO_STAFF_PASSWORD", ""),
    ),
    "CARETAKER": os.getenv(
        "KATS_MUKONO_STAFF_VERIFY_PASSWORD",
        os.getenv("KATS_MUKONO_STAFF_PASSWORD", ""),
    ),
}
ORIGIN = os.getenv("PUBLIC_APP_URL", "").rstrip("/")
PROTECTED = (
    "documents", "tenants", "leases", "invoices", "payments",
    "maintenance_requests", "notifications", "rent_advances",
    "bank_statements", "bank_statement_lines", "bank_reconciliation_matches",
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError("Mukono login acceptance failed: " + message)


def verify() -> dict:
    parsed = urlparse(ORIGIN)
    db_url = os.getenv("KATS_MUKONO_RUNTIME_DATABASE_URL", "")
    db_parsed = urlparse(db_url)
    require(parsed.scheme == "https" and bool(parsed.hostname),
            "PUBLIC_APP_URL must be the exact HTTPS preview origin")
    require(
        all(value and len(value) >= 16 for value in PASSWORDS.values()),
        "one or more role-specific synthetic demo passwords are missing",
    )
    require(
        db_parsed.scheme in ("postgresql", "postgresql+psycopg")
        and db_parsed.username == "kats_runtime"
        and db_parsed.hostname == "ep-lucky-wildflower-bc3vozmv-pooler.c-16.us-east-1.aws.neon.tech"
        and db_parsed.path == "/katsproperty"
        and parse_qs(db_parsed.query).get("sslmode") == ["verify-full"],
        "runtime URL is not the restricted pooled TLS endpoint",
    )

    # Build the app against the runtime URL explicitly. This test never uses
    # the migration-owner connection, even while setup is running as owner.
    app = create_app({
        "SQLALCHEMY_DATABASE_URI": db_url,
        "TESTING": True,
        "PROPAGATE_EXCEPTIONS": True,
    })

    with app.app_context():
        with db.engine.connect() as connection:
            # verify() validated sslmode=verify-full above; a successful
            # libpq connection proves certificate and hostname verification.
            # pg_stat_ssl may describe Neon proxy-to-backend transport instead
            # of the client TLS session and is not a reliable client TLS check.
            identity = connection.execute(text("""
                SELECT current_user, current_database()
            """)).one()
            require(identity[0] == "kats_runtime" and identity[1] == "katsproperty",
                    "application DB connection is not kats_runtime on katsproperty")
            for table in PROTECTED:
                visible = connection.execute(text(f'SELECT count(*) FROM "{table}"')).scalar_one()
                require(visible == 0, f"unscoped runtime query exposed {visible} {table} row(s)")

    # Check every seeded password hash, not just the representative accounts
    # used for HTTP login. The public selector must never list an unusable login.
    from app.models import User
    password_hasher = PasswordHasher()
    with app.app_context():
        seeded_users = db.session.query(User).filter(
            User.email.like("%@demo.mukono.kats.invalid")
        ).all()
        require(len(seeded_users) == 105, "the complete synthetic Mukono user fixture is missing")
        expected_emails = {email for email, _role in STAFF}
        expected_emails.update(
            f"tenant{index:03d}@demo.mukono.kats.invalid"
            for index in range(1, 101)
        )
        require({user.email for user in seeded_users} == expected_emails,
                "seeded account identities do not match the five staff + 100 linked tenant profiles")

        expected_active_emails = {email for email, _role in STAFF}
        expected_active_emails.update(
            f"tenant{index:03d}@demo.mukono.kats.invalid"
            for index in range(1, 11)
        )
        actual_active_emails = {user.email for user in seeded_users if user.is_active}
        require(actual_active_emails == expected_active_emails,
                "exactly five staff and ten tenant login accounts must be active")

        for account in seeded_users:
            try:
                valid_hash = password_hasher.verify(
                    account.password_hash, PASSWORDS[account.role]
                )
            except (VerifyMismatchError, VerificationError):
                valid_hash = False
            require(valid_hash, "role-specific public password does not match " + account.email)

        for inactive_email in (
            "tenant011@demo.mukono.kats.invalid",
            "tenant100@demo.mukono.kats.invalid",
        ):
            inactive_response = app.test_client().post(
                "/api/v1/auth/login",
                json={"email": inactive_email, "password": PASSWORDS["TENANT"]},
                headers={"Origin": ORIGIN},
                base_url=ORIGIN,
            )
            require(inactive_response.status_code != 200,
                    f"disabled demo tenant account still authenticated: {inactive_email}")

    report = {
        "verified": True,
        "credential_hashes_checked": 105,
        "active_login_accounts_checked": 15,
        "login_roles": {},
        "staff_data": {},
        "tenant_isolation": {},
    }
    tenant_ids = []

    for email, expected_role in STAFF + TENANTS:
        client = app.test_client()
        response = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": PASSWORDS[expected_role]},
            headers={"Origin": ORIGIN},
            base_url=ORIGIN,
        )
        require(response.status_code == 200, f"password login failed for {email} (HTTP {response.status_code})")
        user = response.get_json().get("user", {})
        require(user.get("role") == expected_role, f"wrong role returned for {email}")
        set_cookie = "; ".join(response.headers.getlist("Set-Cookie"))
        require("access_token_cookie=" in set_cookie and "Secure" in set_cookie,
                f"secure access cookie missing for {email}")

        me = client.get("/api/v1/auth/me", headers={"Origin": ORIGIN}, base_url=ORIGIN)
        require(me.status_code == 200 and me.get_json().get("user", {}).get("role") == expected_role,
                f"authenticated cookie session did not persist for {email}")
        report["login_roles"][expected_role + ":" + email.split("@", 1)[0]] = "PASS"

        if expected_role in ("OWNER", "SUPER_ADMIN", "MANAGER", "ACCOUNTANT"):
            dashboard = client.get("/api/v1/dashboard", base_url=ORIGIN)
            require(dashboard.status_code == 200, f"{expected_role} cannot open staff dashboard")
            data = dashboard.get_json()
            require(
                data.get("rooms") == 120 and data.get("occupied_rooms") == 100
                and data.get("vacant_rooms") == 20,
                f"{expected_role} dashboard does not expose the seeded room data",
            )
            if expected_role == "OWNER":
                expected_routes = {
                    "properties": ("/api/v1/properties", 10),
                    "rooms": ("/api/v1/rooms", 120),
                    "tenants": ("/api/v1/tenants", 100),
                    "leases": ("/api/v1/leases", 100),
                    "invoices": ("/api/v1/invoices", 200),
                    "payments": ("/api/v1/payments", 143),
                }
                for label, (path, expected_total) in expected_routes.items():
                    result = client.get(path, base_url=ORIGIN)
                    require(result.status_code == 200, f"owner cannot open {label} (HTTP {result.status_code})")
                    require(result.get_json().get("total") == expected_total,
                            f"owner sees an unexpected {label} count")
                    report["staff_data"][label] = expected_total
        elif expected_role == "CARETAKER":
            # Caretakers must use their assignment-scoped portal, never the
            # portfolio-wide dashboard intended for financial/management roles.
            dashboard = client.get("/api/v1/caretaker/dashboard", base_url=ORIGIN)
            require(dashboard.status_code == 200,
                    "CARETAKER cannot open the assigned-work dashboard")
            data = dashboard.get_json()
            require(data.get("assigned_rooms") == 120,
                    "CARETAKER dashboard does not expose exactly its 120 assigned rooms")
            require(data.get("open_maintenance") == 25,
                    "CARETAKER dashboard does not expose the 25 assigned maintenance requests")
            rooms = client.get("/api/v1/caretaker/rooms", base_url=ORIGIN)
            require(rooms.status_code == 200 and rooms.get_json().get("total") == 120,
                    "CARETAKER cannot list exactly its 120 assigned rooms")
            maintenance = client.get("/api/v1/caretaker/maintenance", base_url=ORIGIN)
            require(
                maintenance.status_code == 200 and maintenance.get_json().get("total") == 25,
                "CARETAKER cannot list the 25 maintenance requests for assigned rooms",
            )
            denied = client.get("/api/v1/dashboard", base_url=ORIGIN)
            require(denied.status_code == 403,
                    "CARETAKER gained access to the portfolio-wide staff dashboard")
            report["staff_data"]["caretaker_assigned_rooms"] = 120
            report["staff_data"]["caretaker_open_maintenance"] = 25
        else:
            lease = client.get("/api/v1/tenant/lease", base_url=ORIGIN)
            require(lease.status_code == 200 and lease.get_json().get("lease"),
                    f"tenant login has no isolated active lease: {email}")
            tenant_id = lease.get_json()["lease"].get("tenant_id")
            require(bool(tenant_id), f"tenant lease has no tenant identity: {email}")
            tenant_ids.append(tenant_id)

            invoices = client.get("/api/v1/invoices", base_url=ORIGIN)
            require(invoices.status_code == 200, f"tenant invoice page failed: {email}")
            invoice_payload = invoices.get_json()
            require(invoice_payload.get("total") == 2,
                    f"tenant should see only its own two invoices: {email}")
            require(
                all(item.get("tenant_id") == tenant_id for item in invoice_payload.get("items", [])),
                f"tenant invoice list crossed its RLS boundary: {email}",
            )

            # Authenticate every seeded tenant and prove the account resolves
            # to its own tenant profile and invoices. The first/last records
            # also exercise the complete dashboard and explicit staff denials.
            boundary_account = email in (
                "tenant001@demo.mukono.kats.invalid",
                "tenant010@demo.mukono.kats.invalid",
            )
            if boundary_account:
                tenant_dashboard = client.get("/api/v1/tenant/dashboard", base_url=ORIGIN)
                require(
                    tenant_dashboard.status_code == 200
                    and tenant_dashboard.get_json().get("invoices") == 2,
                    f"tenant dashboard did not show the two seeded invoices: {email}",
                )
                for denied_path in ("/api/v1/dashboard", "/api/v1/properties", "/api/v1/tenants"):
                    denied = client.get(denied_path, base_url=ORIGIN)
                    require(denied.status_code == 403,
                            f"tenant role gained staff access to {denied_path}")
            else:
                denied = client.get("/api/v1/dashboard", base_url=ORIGIN)
                require(denied.status_code == 403,
                        f"tenant role gained staff dashboard access: {email}")
            report["tenant_isolation"][email.split("@", 1)[0]] = {
                "active_lease": True,
                "own_invoices": 2,
                "staff_routes_denied": True,
            }

        csrf = client.get_cookie("csrf_access_token", domain=parsed.hostname)
        require(csrf is not None, f"secure CSRF cookie missing for {email}")
        logout = client.post(
            "/api/v1/auth/logout",
            json={},
            headers={"Origin": ORIGIN, "X-CSRF-TOKEN": csrf.value},
            base_url=ORIGIN,
        )
        require(logout.status_code == 200, f"seed demo logout/CSRF flow failed for {email}")

    require(len(tenant_ids) == 10 and len(set(tenant_ids)) == 10,
            "the ten enabled tenant accounts do not resolve to ten distinct tenant records")
    report["tenant_isolation"]["separate_profiles"] = True
    report["summary"] = (
        "All five staff accounts and all ten enabled tenant accounts signed in through "
        "/auth/login; all 90 remaining synthetic tenant identities were disabled; "
        "every secure cookie session persisted; owner retained access to all 100 "
        "tenant profiles, 100 leases, 200 invoices and 143 payments; each of the "
        "ten enabled tenants saw only its own two invoices. Tenant staff-route "
        "denial was checked for both boundary accounts."
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    return report


if __name__ == "__main__":
    verify()
