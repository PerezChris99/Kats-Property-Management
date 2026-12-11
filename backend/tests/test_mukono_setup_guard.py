"""Fail-closed checks for the one-shot Mukono Neon migration + seed runner."""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "ops" / "setup_mukono_neon_demo.py"
SPEC = importlib.util.spec_from_file_location("setup_mukono_neon_demo", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def valid_environment():
    from importlib.util import spec_from_file_location, module_from_spec

    path = Path(__file__).resolve().parents[2] / "ops" / "seed_mukono_demo.py"
    spec = spec_from_file_location("seed_mukono_demo_for_setup_test", path)
    seed = module_from_spec(spec)
    spec.loader.exec_module(seed)
    return {
        "APP_ENV": "staging",
        "GITHUB_ACTIONS": "true",
        "GITHUB_REPOSITORY": "PerezChris99/Kats-Property-Management",
        "GITHUB_REF": "refs/heads/perez",
        "KATS_MUKONO_NEON_SETUP": "1",
        "KATS_MUKONO_DEMO_SEED": "1",
        "KATS_MUKONO_NEON_PROJECT_ID": seed.PROJECT_ID,
        "KATS_MUKONO_NEON_BRANCH_ID": seed.BRANCH_ID,
        "KATS_TASK_MODE": "inline",
        "KATS_MUKONO_LANDLORD_PASSWORD": "Mukono-Landlord-Demo-2026!",
        "KATS_MUKONO_STAFF_PASSWORD": "Mukono-Staff-Demo-2026!!",
        "KATS_MUKONO_TENANT_PASSWORD": "Mukono-Tenant-Demo-2026!",
        "DATABASE_URL": (
            "postgresql+psycopg://katsproperty_owner:local-only@"
            "ep-lucky-wildflower-bc3vozmv.c-16.us-east-1.aws.neon.tech/"
            "katsproperty?sslmode=verify-full"
        ),
        "KATS_MUKONO_RUNTIME_DATABASE_URL": (
            "postgresql+psycopg://kats_runtime:local-only@"
            "ep-lucky-wildflower-bc3vozmv-pooler.c-16.us-east-1.aws.neon.tech/"
            "katsproperty?sslmode=verify-full"
        ),
        "MTN_MOMO_ENABLED": "false",
        "AIRTEL_MONEY_ENABLED": "false",
        "EFRIS_ENABLED": "false",
    }


def test_exact_mukono_child_branch_and_explicit_setup_switch_are_required():
    parsed = MODULE.validate_environment(valid_environment())
    assert parsed.hostname == "ep-lucky-wildflower-bc3vozmv.c-16.us-east-1.aws.neon.tech"
    assert parsed.path == "/katsproperty"


def test_refuses_missing_setup_switch_or_non_inline_task_mode():
    env = valid_environment()
    env.pop("KATS_MUKONO_NEON_SETUP")
    try:
        MODULE.validate_environment(env)
    except RuntimeError as error:
        assert "KATS_MUKONO_NEON_SETUP=1" in str(error)
    else:
        raise AssertionError("missing setup opt-in was accepted")

    env = valid_environment()
    env["KATS_TASK_MODE"] = "celery"
    try:
        MODULE.validate_environment(env)
    except RuntimeError as error:
        assert "KATS_TASK_MODE=inline" in str(error)
    else:
        raise AssertionError("non-inline task mode was accepted")


def test_refuses_pooled_database_url_for_migrations():
    env = valid_environment()
    env["DATABASE_URL"] = env["DATABASE_URL"].replace(
        "ep-lucky-wildflower-bc3vozmv.", "ep-lucky-wildflower-bc3vozmv-pooler."
    )
    try:
        MODULE.validate_environment(env)
    except RuntimeError as error:
        assert "direct connection" in str(error) or "Pooled connections" in str(error)
    else:
        raise AssertionError("pooled migration connection was accepted")


def test_refuses_wrong_branch_and_any_enabled_financial_provider():
    env = valid_environment()
    env["KATS_MUKONO_NEON_BRANCH_ID"] = "br-broad-bar-bckbkm2d"
    try:
        MODULE.validate_environment(env)
    except RuntimeError as error:
        assert "KATS_MUKONO_NEON_BRANCH_ID" in str(error)
    else:
        raise AssertionError("default branch was accepted")

    env = valid_environment()
    env["AIRTEL_MONEY_ENABLED"] = "true"
    try:
        MODULE.validate_environment(env)
    except RuntimeError as error:
        assert "AIRTEL_MONEY_ENABLED=false" in str(error)
    else:
        raise AssertionError("live financial provider was accepted")




def test_provisioner_requires_explicit_operator_opt_in_and_non_perez_refs():
    env = valid_environment()
    env["GITHUB_ACTIONS"] = "false"
    env.pop("KATS_MUKONO_OPERATOR_RUN", None)
    try:
        MODULE.validate_environment(env)
    except RuntimeError as error:
        assert "KATS_MUKONO_OPERATOR_RUN=1" in str(error)
    else:
        raise AssertionError("unapproved local execution was accepted")

    env = valid_environment()
    env["GITHUB_ACTIONS"] = "false"
    env.pop("GITHUB_REPOSITORY", None)
    env.pop("GITHUB_REF", None)
    env["KATS_MUKONO_OPERATOR_RUN"] = "1"
    MODULE.validate_environment(env)

    env = valid_environment()
    env["GITHUB_REF"] = "refs/heads/main"
    try:
        MODULE.validate_environment(env)
    except RuntimeError as error:
        assert "perez branch" in str(error)
    else:
        raise AssertionError("non-perez provisioning branch was accepted")



def test_refuses_wrong_runtime_database_url():
    env = valid_environment()
    env["KATS_MUKONO_RUNTIME_DATABASE_URL"] = env["KATS_MUKONO_RUNTIME_DATABASE_URL"].replace(
        "kats_runtime", "katsproperty_owner"
    )
    try:
        MODULE.validate_environment(env)
    except RuntimeError as error:
        assert "KATS_MUKONO_RUNTIME_DATABASE_URL" in str(error)
    else:
        raise AssertionError("migration owner was accepted as application runtime")


def test_refuses_non_pooled_or_unverified_runtime_endpoint():
    env = valid_environment()
    env["KATS_MUKONO_RUNTIME_DATABASE_URL"] = env["KATS_MUKONO_RUNTIME_DATABASE_URL"].replace(
        "-pooler", ""
    )
    try:
        MODULE.validate_environment(env)
    except RuntimeError as error:
        assert "KATS_MUKONO_RUNTIME_DATABASE_URL" in str(error)
    else:
        raise AssertionError("direct owner endpoint accepted as runtime")

    env = valid_environment()
    env["KATS_MUKONO_RUNTIME_DATABASE_URL"] = env["KATS_MUKONO_RUNTIME_DATABASE_URL"].replace(
        "sslmode=verify-full", "sslmode=require"
    )
    try:
        MODULE.validate_environment(env)
    except RuntimeError as error:
        assert "KATS_MUKONO_RUNTIME_DATABASE_URL" in str(error)
    else:
        raise AssertionError("unverified runtime TLS was accepted")



def test_migration_connection_must_use_dedicated_owner_role():
    env = valid_environment()
    env["DATABASE_URL"] = env["DATABASE_URL"].replace(
        "katsproperty_owner", "owner"
    )
    try:
        MODULE.validate_environment(env)
    except RuntimeError as error:
        assert "katsproperty_owner" in str(error)
    else:
        raise AssertionError("generic owner role was accepted for migrations")


def test_runtime_setup_verifies_owner_default_privileges_and_finance_rls():
    source = SCRIPT.read_text(encoding="utf-8")
    for token in (
        "ALTER DEFAULT PRIVILEGES FOR ROLE katsproperty_owner",
        "pg_default_acl",
        "aclexplode(d.defaclacl)",
        '"bank_statements"',
        '"bank_statement_lines"',
        '"bank_reconciliation_matches"',
    ):
        assert token in source


def test_login_acceptance_covers_ten_enabled_tenant_accounts():
    login_source = (
        SCRIPT.parent / "verify_mukono_logins.py"
    ).read_text(encoding="utf-8")
    assert "for index in range(1, 11)" in login_source
    assert "len(tenant_ids) == 10" in login_source
    assert "active_login_accounts_checked" in login_source
    assert "tenant100@demo.mukono.kats.invalid" in login_source
    assert 'all(item.get("tenant_id") == tenant_id' in login_source
