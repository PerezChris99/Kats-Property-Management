"""Prepare and verify the isolated Mukono Neon preview from an explicit operator run.

The target project, child branch, TLS URLs, role flags and disabled payment
providers are checked before any migration or seed operation. This is a
one-time provisioning entrypoint; do not leave the owner URL in the app runtime.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from urllib.parse import unquote

from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(ROOT / "ops"))


def validate_environment(environ=None):
    """Require a separate setup opt-in and the seed script's exact target."""
    env = os.environ if environ is None else environ
    github_actions = env.get("GITHUB_ACTIONS") == "true"
    operator_run = env.get("KATS_MUKONO_OPERATOR_RUN") == "1"
    if not github_actions and not operator_run:
        raise RuntimeError(
            "Set KATS_MUKONO_OPERATOR_RUN=1 for an explicitly authorized direct run, "
            "or use the protected Mukono GitHub Environment"
        )
    if github_actions:
        if env.get("GITHUB_REPOSITORY") != "PerezChris99/Kats-Property-Management":
            raise RuntimeError("Mukono provisioning must run from the official KATS repository")
        if env.get("GITHUB_REF") != "refs/heads/perez":
            raise RuntimeError("Mukono preview provisioning must run from the perez branch")
    if env.get("KATS_MUKONO_NEON_SETUP") != "1":
        raise RuntimeError("KATS_MUKONO_NEON_SETUP=1 is required")
    if env.get("KATS_TASK_MODE") != "inline":
        raise RuntimeError("KATS_TASK_MODE=inline is required for the isolated demo")
    validate_runtime_database_url(env.get("KATS_MUKONO_RUNTIME_DATABASE_URL", ""))
    for key in ("MTN_MOMO_ENABLED", "AIRTEL_MONEY_ENABLED", "EFRIS_ENABLED"):
        if env.get(key, "false").lower() != "false":
            raise RuntimeError(f"{key}=false is required for synthetic data setup")

    from seed_mukono_demo import validate_target_environment
    parsed = validate_target_environment(env)
    if parsed.hostname != "ep-lucky-wildflower-bc3vozmv.c-16.us-east-1.aws.neon.tech":
        raise RuntimeError("A direct connection to the approved Mukono branch is required")
    if parsed.hostname and "-pooler." in parsed.hostname:
        raise RuntimeError("Pooled connections are not permitted for Alembic migrations")
    return parsed


def validate_runtime_database_url(raw_url):
    """Validate the restricted pooled runtime login separately from the owner URL."""
    from urllib.parse import parse_qs, urlparse

    parsed = urlparse(raw_url or "")
    ssl_mode = parse_qs(parsed.query).get("sslmode", [""])[0]
    if (
        parsed.scheme not in ("postgresql", "postgresql+psycopg")
        or parsed.hostname != "ep-lucky-wildflower-bc3vozmv-pooler.c-16.us-east-1.aws.neon.tech"
        or parsed.username != "kats_runtime"
        or parsed.path != "/katsproperty"
        or not parsed.password
        or ssl_mode != "verify-full"
    ):
        raise RuntimeError(
            "KATS_MUKONO_RUNTIME_DATABASE_URL must use kats_runtime on the approved "
            "pooled endpoint/database with sslmode=verify-full"
        )
    return parsed


def configure_runtime_role(app):
    """Grant and verify the restricted app login as the actual migration/table owner."""
    from app.extensions import db

    runtime_url = os.environ["KATS_MUKONO_RUNTIME_DATABASE_URL"]
    parsed = validate_runtime_database_url(runtime_url)
    role_name = "kats_runtime"

    with app.app_context():
        with db.engine.begin() as connection:
            migration_user = connection.execute(
                text("SELECT current_user")
            ).scalar_one()
            if migration_user != "katsproperty_owner":
                raise RuntimeError(
                    "Runtime-role grants must be applied through the dedicated table-owner connection"
                )

            exists = connection.execute(
                text("SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :name)"),
                {"name": role_name},
            ).scalar_one()
            if not exists:
                ddl = connection.execute(text("""
                    SELECT format(
                        'CREATE ROLE %I WITH LOGIN PASSWORD %L '
                        || 'NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS',
                        CAST(:role_name AS text), CAST(:password AS text)
                    )
                """), {
                    "role_name": role_name,
                    "password": unquote(parsed.password),
                }).scalar_one()
                connection.exec_driver_sql(ddl)

            # Neon may already have granted katsproperty_owner ADMIN OPTION on
            # kats_runtime. Re-granting that same membership to the current user
            # is rejected by PostgreSQL ("ADMIN option cannot be granted back to
            # your own grantor"). Preserve a valid existing membership; create it
            # only when it is absent.
            existing_membership = connection.execute(text("""
                SELECT m.admin_option, m.inherit_option, m.set_option
                FROM pg_auth_members m
                JOIN pg_roles granted_role ON granted_role.oid = m.roleid
                JOIN pg_roles member_role ON member_role.oid = m.member
                WHERE granted_role.rolname = 'kats_runtime'
                  AND member_role.rolname = 'katsproperty_owner'
            """)).one_or_none()
            if existing_membership is None:
                connection.exec_driver_sql("""
                    GRANT kats_runtime TO katsproperty_owner
                    WITH ADMIN OPTION, INHERIT FALSE, SET FALSE
                """)
            elif (
                not existing_membership.admin_option
                or existing_membership.inherit_option
                or existing_membership.set_option
            ):
                raise RuntimeError(
                    "Existing katsproperty_owner membership on kats_runtime "
                    "must have ADMIN OPTION, INHERIT FALSE and SET FALSE"
                )
            update_password = connection.execute(text("""
                SELECT format('ALTER ROLE %I WITH PASSWORD %L', CAST(:role_name AS text), CAST(:password AS text))
            """), {
                "role_name": role_name,
                "password": unquote(parsed.password),
            }).scalar_one()
            connection.exec_driver_sql(update_password)

            membership = connection.execute(text("""
                SELECT m.admin_option, m.inherit_option, m.set_option
                FROM pg_auth_members m
                JOIN pg_roles granted_role ON granted_role.oid = m.roleid
                JOIN pg_roles member_role ON member_role.oid = m.member
                WHERE granted_role.rolname = 'kats_runtime'
                  AND member_role.rolname = 'katsproperty_owner'
            """)).one_or_none()
            if (
                membership is None
                or not membership.admin_option
                or membership.inherit_option
                or membership.set_option
            ):
                raise RuntimeError(
                    "katsproperty_owner must administer kats_runtime without inheriting or switching into it"
                )

            role_state = connection.execute(text("""
                SELECT rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, rolinherit,
                       rolreplication, rolbypassrls
                FROM pg_roles WHERE rolname = :name
            """), {"name": role_name}).one_or_none()
            if role_state is None or (
                not role_state.rolcanlogin
                or role_state.rolsuper
                or role_state.rolcreatedb
                or role_state.rolcreaterole
                or role_state.rolinherit
                or role_state.rolreplication
                or role_state.rolbypassrls
            ):
                raise RuntimeError(
                    "kats_runtime must be LOGIN, NOINHERIT, NOSUPERUSER, "
                    "NOCREATEDB, NOCREATEROLE, NOREPLICATION and NOBYPASSRLS"
                )

            memberships = connection.execute(text("""
                SELECT count(*)
                FROM pg_auth_members m
                JOIN pg_roles member_role ON member_role.oid = m.member
                WHERE member_role.rolname = :name
            """), {"name": role_name}).scalar_one()
            if memberships:
                raise RuntimeError("kats_runtime must not inherit or switch into any other role")

            connection.exec_driver_sql(
                "GRANT CONNECT ON DATABASE katsproperty TO kats_runtime"
            )
            connection.exec_driver_sql(
                "GRANT USAGE ON SCHEMA public TO kats_runtime"
            )
            connection.exec_driver_sql(
                "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO kats_runtime"
            )
            connection.exec_driver_sql(
                "GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO kats_runtime"
            )
            connection.exec_driver_sql("""
                ALTER DEFAULT PRIVILEGES FOR ROLE katsproperty_owner IN SCHEMA public
                GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO kats_runtime
            """)
            connection.exec_driver_sql("""
                ALTER DEFAULT PRIVILEGES FOR ROLE katsproperty_owner IN SCHEMA public
                GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO kats_runtime
            """)

            missing_table_grants = connection.execute(text("""
                SELECT count(*)
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
                  AND (
                    NOT has_table_privilege('kats_runtime', c.oid, 'SELECT')
                    OR NOT has_table_privilege('kats_runtime', c.oid, 'INSERT')
                    OR NOT has_table_privilege('kats_runtime', c.oid, 'UPDATE')
                    OR NOT has_table_privilege('kats_runtime', c.oid, 'DELETE')
                  )
            """)).scalar_one()
            if missing_table_grants:
                raise RuntimeError(
                    f"kats_runtime is missing CRUD access to {missing_table_grants} public table(s)"
                )

            missing_sequence_grants = connection.execute(text("""
                SELECT count(*)
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relkind = 'S'
                  AND (
                    NOT has_sequence_privilege('kats_runtime', c.oid, 'USAGE')
                    OR NOT has_sequence_privilege('kats_runtime', c.oid, 'SELECT')
                    OR NOT has_sequence_privilege('kats_runtime', c.oid, 'UPDATE')
                  )
            """)).scalar_one()
            if missing_sequence_grants:
                raise RuntimeError(
                    f"kats_runtime is missing sequence access to {missing_sequence_grants} sequence(s)"
                )

            # Existing grants are not enough: objects created by Alembic during
            # the next deployment must be usable by the runtime role as well.
            default_privilege_rows = connection.execute(text("""
                SELECT d.defaclobjtype AS object_type, acl.privilege_type
                FROM pg_default_acl d
                CROSS JOIN LATERAL aclexplode(d.defaclacl) AS acl
                WHERE d.defaclrole = (
                    SELECT oid FROM pg_roles WHERE rolname = 'katsproperty_owner'
                )
                  AND d.defaclnamespace = 'public'::regnamespace
                  AND acl.grantee = (
                    SELECT oid FROM pg_roles WHERE rolname = 'kats_runtime'
                )
            """)).all()
            default_privileges = {}
            for row in default_privilege_rows:
                default_privileges.setdefault(row.object_type, set()).add(row.privilege_type)
            required_defaults = {
                "r": {"SELECT", "INSERT", "UPDATE", "DELETE"},
                "S": {"USAGE", "SELECT", "UPDATE"},
            }
            missing_defaults = {
                object_type: sorted(privileges - default_privileges.get(object_type, set()))
                for object_type, privileges in required_defaults.items()
                if privileges - default_privileges.get(object_type, set())
            }
            if missing_defaults:
                raise RuntimeError(
                    "kats_runtime default privileges are incomplete: "
                    + "; ".join(
                        f"{object_type}={','.join(privileges)}"
                        for object_type, privileges in sorted(missing_defaults.items())
                    )
                )

    engine = create_engine(
        runtime_url,
        poolclass=NullPool,
        connect_args={"connect_timeout": 10},
    )
    try:
        with engine.connect() as connection:
            # The URL was validated with sslmode=verify-full and this successful
            # libpq connection therefore completed certificate and hostname
            # verification. pg_stat_ssl can report false behind Neon proxying
            # because it reflects the backend hop, not the client TLS session.
            current = connection.execute(text("""
                SELECT current_user, current_database()
            """)).one()
            if current[0] != role_name or current[1] != "katsproperty":
                raise RuntimeError(
                    "Restricted pooled login did not authenticate as kats_runtime "
                    "on the approved database using the verified TLS URL"
                )

            # FORCE RLS must hide tenant and financial rows without an actor context.
            protected_tables = (
                "documents", "tenants", "leases", "invoices", "payments",
                "maintenance_requests", "notifications", "rent_advances",
                "bank_statements", "bank_statement_lines", "bank_reconciliation_matches",
            )
            for table in protected_tables:
                quoted = connection.dialect.identifier_preparer.quote(table)
                visible = connection.execute(
                    text(f"SELECT count(*) FROM {quoted}")
                ).scalar_one()
                if visible:
                    raise RuntimeError(
                        f"kats_runtime can see {visible} unscoped row(s) in FORCE-RLS table {table}"
                    )
    finally:
        engine.dispose()

    print("[PASS] Restricted pooled runtime role authenticated over verified TLS.")
    print("[PASS] Runtime role: kats_runtime (NOINHERIT, NOSUPERUSER, NOBYPASSRLS).")
    print("[PASS] Runtime table/sequence grants and default privileges verified.")
    print("[PASS] FORCE-RLS tables expose no rows without an authenticated actor context.")
    print("[PASS] Runtime endpoint: " + parsed.hostname)

def assert_database_performance_ready(connection):
    """Fail provisioning unless core indexes, trigram search and FORCE RLS exist."""
    required_indexes = {
        # Stable order and high-traffic lookup paths from migration 0039.
        "ix_users_created_history",
        "ix_users_role_active_name",
        "ix_properties_name_history",
        "ix_rooms_number_history",
        "ix_tenants_name_history",
        "ix_leases_start_history",
        "ix_invoices_period_start",
        "ix_expenses_incurred_history",
        "ix_assignments_assigned_history",
        "ix_inspections_history_seek",
        # Existing history and shared rate-limit indexes.
        "ix_invoices_history_seek",
        "ix_payments_history_seek",
        "ix_maintenance_history_seek",
        "ix_audit_history_seek",
        "ix_notifications_user_history_seek",
        "ix_rate_limit_counters_expires_at",
        # GIN trigram indexes for bounded substring searches.
        "ix_properties_name_trgm",
        "ix_properties_address_trgm",
        "ix_properties_district_trgm",
        "ix_rooms_number_trgm",
        "ix_tenants_full_name_trgm",
        "ix_tenants_phone_trgm",
        "ix_tenants_email_trgm",
        "ix_invoices_number_trgm",
        "ix_payments_reference_trgm",
        "ix_payments_method_trgm",
        "ix_payments_status_trgm",
        "ix_maintenance_title_trgm",
        "ix_maintenance_description_trgm",
        "ix_expenses_category_trgm",
        "ix_expenses_description_trgm",
    }
    installed_indexes = set(connection.execute(text("""
        SELECT indexname FROM pg_indexes WHERE schemaname = 'public'
    """)).scalars())
    missing = sorted(required_indexes - installed_indexes)
    if missing:
        raise RuntimeError("Required database query indexes are missing: " + ", ".join(missing))

    has_trigram = connection.execute(text("""
        SELECT EXISTS (
            SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm'
        )
    """)).scalar_one()
    if not has_trigram:
        raise RuntimeError("The pg_trgm extension is required for indexed substring search")

    required_rls = (
        "documents", "tenants", "leases", "invoices", "payments",
        "maintenance_requests", "notifications", "rent_advances",
        "bank_statements", "bank_statement_lines", "bank_reconciliation_matches",
    )
    policies = {
        row.relname: (row.relrowsecurity, row.relforcerowsecurity)
        for row in connection.execute(text("""
            SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relname IN (
                'documents', 'tenants', 'leases', 'invoices', 'payments',
                'maintenance_requests', 'notifications', 'rent_advances',
                'bank_statements', 'bank_statement_lines', 'bank_reconciliation_matches'
            )
        """))
    }
    unsafe = [
        name for name in required_rls
        if name not in policies or not all(policies[name])
    ]
    if unsafe:
        raise RuntimeError("FORCE ROW LEVEL SECURITY is missing on: " + ", ".join(unsafe))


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
        with db.engine.connect() as connection:
            assert_database_performance_ready(connection)
        permissions = app.test_cli_runner().invoke(args=["seed-permissions"])
        if permissions.exit_code:
            raise RuntimeError("Route permission registry seeding failed")
        db.session.remove()

    # The existing seeder independently validates its exact project, branch,
    # host, database, TLS, role-specific demo passwords and disabled financial providers.
    from seed_mukono_demo import seed
    seed()

    # Validate the full dataset and accounting invariants before exposing it.
    from verify_mukono_demo import verify as verify_demo
    verify_demo()

    # Create a least-privilege app login, prove pooled TLS/RLS, then exercise
    # normal password sign-in and role-specific data access as kats_runtime.
    configure_runtime_role(app)
    from verify_mukono_logins import verify as verify_login_flows
    verify_login_flows()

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
    print("[PASS] Query indexes, pg_trgm search and FORCE RLS verified.")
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
