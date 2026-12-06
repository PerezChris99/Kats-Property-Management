"""Prepare, migrate and seed the isolated Mukono Neon demo in one guarded run.

Run only from a protected operator machine with a direct (non-pooled) owner
connection to the explicitly approved Neon child branch. Never call on app boot.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(ROOT / "ops"))


def load_private_env_file(environ=None, path=None):
    """Load the ignored operator env file without overriding shell-provided values."""
    env = os.environ if environ is None else environ
    env_file = Path(path) if path is not None else ROOT / "ops" / "mukono-neon.env"
    if not env_file.is_file():
        return 0
    loaded = 0
    for line in env_file.read_text(encoding="utf-8").splitlines():
        item = line.strip()
        if not item or item.startswith("#") or "=" not in item:
            continue
        key, value = item.split("=", 1)
        key, value = key.strip(), value.strip()
        if key and key not in env:
            env[key] = value
            loaded += 1
    return loaded


def validate_environment(environ=None):
    """Require a separate setup opt-in and the seed script's exact target."""
    env = os.environ if environ is None else environ
    if env.get("KATS_MUKONO_NEON_SETUP") != "1":
        raise RuntimeError("KATS_MUKONO_NEON_SETUP=1 is required")
    if env.get("KATS_TASK_MODE") != "inline":
        raise RuntimeError("KATS_TASK_MODE=inline is required for the isolated demo")
    for key in ("MTN_MOMO_ENABLED", "AIRTEL_MONEY_ENABLED", "EFRIS_ENABLED"):
        if env.get(key, "false").lower() != "false":
            raise RuntimeError(f"{key}=false is required for synthetic data setup")

    from seed_mukono_demo import validate_target_environment
    parsed = validate_target_environment(env)
    if parsed.hostname != "ep-shy-violet-bc0wjfcy.c-16.us-east-1.aws.neon.tech":
        raise RuntimeError("A direct connection to the approved Mukono branch is required")
    if parsed.hostname and "-pooler." in parsed.hostname:
        raise RuntimeError("Pooled connections are not permitted for Alembic migrations")
    return parsed


def assert_safe_database(connection):
    """Refuse unknown schemas, real accounts, or operational data without history."""
    database_name = connection.execute(text("SELECT current_database()")).scalar_one()
    if database_name != "katsproperty":
        raise RuntimeError("Unexpected database; refusing migration")

    tables = set(connection.execute(text("""
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
    """)).scalars())

    if tables and "alembic_version" not in tables:
        raise RuntimeError(
            "The public schema is not empty and has no Alembic history; refusing to guess"
        )

    if "users" in tables:
        real_user = connection.execute(text("""
            SELECT EXISTS (
                SELECT 1 FROM users
                WHERE email NOT LIKE '%@demo.mukono.kats.invalid'
            )
        """)).scalar_one()
        if real_user:
            raise RuntimeError("A non-demo user exists; refusing to migrate or seed")

        users_exist = connection.execute(text("SELECT EXISTS (SELECT 1 FROM users)")).scalar_one()
        if not users_exist:
            # Alembic installs a fixed business registry and chart of accounts;
            # seed-permissions may also have inserted static role metadata. They
            # are not tenant or financial activity. Everything else must be empty.
            bootstrap_tables = {
                "organizations", "gl_accounts", "roles", "permissions",
                "role_permissions",
            }
            if "organizations" in tables:
                legacy_org_count = connection.execute(text("""
                    SELECT count(*) FROM organizations WHERE slug = 'kats-legacy'
                """)).scalar_one()
                all_org_count = connection.execute(
                    text("SELECT count(*) FROM organizations")
                ).scalar_one()
                if legacy_org_count != 1 or all_org_count != 1:
                    raise RuntimeError("Unexpected organization registry data")
            for table in sorted(tables - {"alembic_version"} - bootstrap_tables):
                quoted_table = connection.dialect.identifier_preparer.quote(table)
                has_rows = connection.execute(
                    text(f"SELECT EXISTS (SELECT 1 FROM {quoted_table})")
                ).scalar_one()
                if has_rows:
                    raise RuntimeError(
                        f"Application table {table} contains rows without demo users"
                    )


def main():
    load_private_env_file()
    validate_environment()
    from alembic.config import Config as AlembicConfig
    from alembic.script import ScriptDirectory
    from flask_migrate import upgrade

    from app import create_app
    from app.extensions import db

    app = create_app()
    with app.app_context():
        if db.engine.dialect.name != "postgresql":
            raise RuntimeError("A PostgreSQL connection is required")
        with db.engine.connect() as connection:
            assert_safe_database(connection)

        # Apply the repository's full migration chain. Never use create_all().
        upgrade(directory=str(BACKEND / "migrations"))
        permissions = app.test_cli_runner().invoke(args=["seed-permissions"])
        if permissions.exit_code:
            raise RuntimeError("Route permission registry seeding failed")
        db.session.remove()

    # The existing seeder independently validates its exact project, branch,
    # host, database, TLS, shared password and disabled financial providers.
    from seed_mukono_demo import seed
    seed()

    # Verify both Alembic and the complete dataset after the transaction commits.
    from app.models import Invoice, Lease, Property, Room, Tenant, User
    from seed_mukono_demo import EXPECTED_USERS, trusted_worker_scope

    with app.app_context(), trusted_worker_scope():
        cfg = AlembicConfig()
        cfg.set_main_option("script_location", str(BACKEND / "migrations"))
        expected_heads = set(ScriptDirectory.from_config(cfg).get_heads())
        with db.engine.connect() as connection:
            actual_heads = set(connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalars())
        if expected_heads != actual_heads:
            raise RuntimeError("Alembic revision does not match the repository head")

        counts = {
            "users": db.session.query(User.id).count(),
            "properties": db.session.query(Property.id).count(),
            "rooms": db.session.query(Room.id).count(),
            "tenants": db.session.query(Tenant.id).count(),
            "leases": db.session.query(Lease.id).count(),
            "invoices": db.session.query(Invoice.id).count(),
        }
        expected = {
            "users": EXPECTED_USERS,
            "properties": 10,
            "rooms": 120,
            "tenants": 100,
            "leases": 100,
            "invoices": 200,
        }
        if counts != expected:
            raise RuntimeError("Mukono synthetic data counts do not match the acceptance contract")
        db.session.remove()

    print("[PASS] Neon Mukono demo schema is at the current Alembic head.")
    print("[PASS] Mukono demo data verified: 5 staff + 100 tenants, 10 properties, "
          "120 rooms, 100 leases and 200 invoices.")
    credential_sheet = ROOT / ".local" / "mukono-demo-credentials.txt"
    if credential_sheet.is_file():
        print("[PASS] Local demo login sheet exists: .local/mukono-demo-credentials.txt")
    else:
        print("[NOTICE] Existing seed was not reset; no local login sheet was found. "
              "Use the account recovery process rather than resetting demo passwords.")
    print("[NOTICE] These are public synthetic credentials, not real business logins.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # Never emit exception messages: database drivers may embed credentials.
        print(
            "[BLOCKED] Mukono Neon setup stopped (" + type(error).__name__ + "). "
            "Inspect the protected operator session without sharing connection strings.",
            file=sys.stderr,
        )
        raise SystemExit(1)
