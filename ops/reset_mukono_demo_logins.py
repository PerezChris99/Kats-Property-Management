"""One-time reset of the synthetic Mukono landlord and tenant demo passwords.

This script changes only password_hash and session_version for the one owner
and the 100 fictional tenant accounts on the dedicated Neon mukono-demo branch.
It requires an explicitly supplied direct connection authenticated as the
actual table owner. It never creates, deletes, or modifies property/financial
records and never runs automatically at application startup or deployment.
"""
from __future__ import annotations

import os
from urllib.parse import parse_qs, urlparse

from argon2 import PasswordHasher
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool


PROJECT_ID = "little-mountain-04838983"
BRANCH_ID = "br-aged-art-bc5duvy4"
DATABASE_NAME = "katsproperty"
DATABASE_HOST = "ep-lucky-wildflower-bc3vozmv.c-16.us-east-1.aws.neon.tech"
DEMO_DOMAIN = "demo.mukono.kats.invalid"

# These are intentionally public, temporary client-review credentials.
LANDLORD_PASSWORD = "katslandlord@2026xx"
TENANT_PASSWORD = "katstenant@2026xx"


def validate_environment(environ=None):
    env = os.environ if environ is None else environ
    required = {
        "KATS_MUKONO_OPERATOR_RUN": "1",
        "APP_ENV": "staging",
        "KATS_MUKONO_NEON_PROJECT_ID": PROJECT_ID,
        "KATS_MUKONO_NEON_BRANCH_ID": BRANCH_ID,
    }
    for key, expected in required.items():
        if env.get(key) != expected:
            raise RuntimeError(f"{key} must match the explicitly approved Mukono reset target")

    parsed = urlparse(env.get("DATABASE_URL", ""))
    ssl_mode = parse_qs(parsed.query).get("sslmode", [""])[0]
    if (
        parsed.scheme not in ("postgresql", "postgresql+psycopg")
        or parsed.hostname != DATABASE_HOST
        or parsed.username != "katsproperty_owner"
        or parsed.path != f"/{DATABASE_NAME}"
        or not parsed.password
        or ssl_mode != "verify-full"
    ):
        raise RuntimeError(
            "DATABASE_URL must be the direct, TLS-verified katsproperty_owner connection "
            "for the approved mukono-demo database"
        )

    for provider in ("MTN_MOMO_ENABLED", "AIRTEL_MONEY_ENABLED", "EFRIS_ENABLED"):
        if env.get(provider, "false").lower() == "true":
            raise RuntimeError("Demo password reset refuses enabled payment or fiscal providers")

    if min(len(LANDLORD_PASSWORD), len(TENANT_PASSWORD)) < 16:
        raise RuntimeError("Temporary demo passwords must be at least 16 characters")
    return env["DATABASE_URL"]


def reset_passwords(database_url: str) -> dict[str, int]:
    engine = create_engine(
        database_url,
        poolclass=NullPool,
        connect_args={"connect_timeout": 10, "application_name": "kats-demo-login-reset"},
    )
    hasher = PasswordHasher()
    try:
        with engine.begin() as connection:
            current_user, current_database = connection.execute(
                text("SELECT current_user, current_database()")
            ).one()
            if current_user != "katsproperty_owner" or current_database != DATABASE_NAME:
                raise RuntimeError("Connected identity or database does not match the approved table owner")

            owners = connection.execute(text("""
                SELECT id, email, is_active
                FROM users
                WHERE role = 'OWNER'
            """)).mappings().all()
            tenants = connection.execute(text("""
                SELECT id, email, is_active
                FROM users
                WHERE role = 'TENANT'
            """)).mappings().all()

            expected_tenants = {
                f"tenant{number:03d}@{DEMO_DOMAIN}" for number in range(1, 101)
            }
            if (
                len(owners) != 1
                or owners[0]["email"] != f"owner@{DEMO_DOMAIN}"
                or not owners[0]["is_active"]
                or len(tenants) != 100
                or {row["email"] for row in tenants} != expected_tenants
                or {row["email"] for row in tenants if row["is_active"]} != {
                    f"tenant{number:03d}@{DEMO_DOMAIN}" for number in range(1, 11)
                }
            ):
                raise RuntimeError(
                    "Expected one active Mukono owner, ten active tenant logins and 90 disabled tenant identities; no changes made"
                )

            non_demo_users = connection.execute(text("""
                SELECT count(*) FROM users
                WHERE email NOT LIKE :domain_pattern
            """), {"domain_pattern": f"%@{DEMO_DOMAIN}"}).scalar_one()
            if non_demo_users:
                raise RuntimeError("Non-demo users exist in this database; refusing password changes")

            owner_result = connection.execute(text("""
                UPDATE users
                SET password_hash = :password_hash,
                    session_version = session_version + 1
                WHERE role = 'OWNER'
                  AND email = :email
            """), {
                "password_hash": hasher.hash(LANDLORD_PASSWORD),
                "email": f"owner@{DEMO_DOMAIN}",
            })
            tenant_result = connection.execute(text("""
                UPDATE users
                SET password_hash = :password_hash,
                    session_version = session_version + 1
                WHERE role = 'TENANT'
                  AND email LIKE :email_pattern
            """), {
                "password_hash": hasher.hash(TENANT_PASSWORD),
                "email_pattern": f"tenant%@{DEMO_DOMAIN}",
            })

            if owner_result.rowcount != 1 or tenant_result.rowcount != 100:
                raise RuntimeError("Unexpected account update counts; transaction rolled back")

            checks = connection.execute(text("""
                SELECT role, email, password_hash
                FROM users
                WHERE role IN ('OWNER', 'TENANT')
            """)).mappings().all()
            for account in checks:
                expected = LANDLORD_PASSWORD if account["role"] == "OWNER" else TENANT_PASSWORD
                if not hasher.verify(account["password_hash"], expected):
                    raise RuntimeError(f"Password verification failed for {account['email']}")

        return {"landlord": 1, "tenants": 10, "tenant_identities": 100}
    finally:
        engine.dispose()


def main() -> None:
    database_url = validate_environment()
    counts = reset_passwords(database_url)
    print("[PASS] Mukono landlord demo password reset and Argon2id verification passed.")
    print(f"[PASS] {counts['tenants']} enabled tenant logins reset; all {counts['tenant_identities']} tenant identity hashes verified.")
    print("[PASS] Existing sessions for these 101 accounts were invalidated.")
    print("[PASS] Properties, tenants, leases, invoices, payments and other business records were not changed.")
    print("Landlord login: owner@demo.mukono.kats.invalid")
    print(f"Landlord password: {LANDLORD_PASSWORD}")
    print("Enabled tenant logins: tenant001@demo.mukono.kats.invalid through tenant010@demo.mukono.kats.invalid")
    print("tenant011 through tenant100 remain disabled.")
    print(f"Tenant password: {TENANT_PASSWORD}")


if __name__ == "__main__":
    main()
