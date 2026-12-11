"""Fail-closed target checks for the Mukono synthetic demo seeder."""
import importlib.util
from pathlib import Path

SEEDER = Path(__file__).resolve().parents[2] / "ops" / "seed_mukono_demo.py"
SPEC = importlib.util.spec_from_file_location("seed_mukono_demo", SEEDER)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def valid_environment():
    return {
        "APP_ENV": "staging",
        "KATS_MUKONO_DEMO_SEED": "1",
        "KATS_MUKONO_NEON_PROJECT_ID": MODULE.PROJECT_ID,
        "KATS_MUKONO_NEON_BRANCH_ID": MODULE.BRANCH_ID,
        "KATS_MUKONO_LANDLORD_PASSWORD": "Mukono-Landlord-Demo-2026!",
        "KATS_MUKONO_STAFF_PASSWORD": "Mukono-Staff-Demo-2026!!",
        "KATS_MUKONO_TENANT_PASSWORD": "Mukono-Tenant-Demo-2026!",
        "DATABASE_URL": (
            "postgresql+psycopg://katsproperty_owner:local-only@"
            "ep-lucky-wildflower-bc3vozmv.c-16.us-east-1.aws.neon.tech/"
            "katsproperty?sslmode=verify-full"
        ),
    }


def test_exact_dedicated_neon_branch_is_required():
    parsed = MODULE.validate_target_environment(valid_environment())
    assert parsed.hostname == "ep-lucky-wildflower-bc3vozmv.c-16.us-east-1.aws.neon.tech"
    assert parsed.path == "/katsproperty"


def test_refuses_production_or_missing_explicit_seed_switch():
    env = valid_environment()
    env["APP_ENV"] = "production"
    try:
        MODULE.validate_target_environment(env)
    except RuntimeError as error:
        assert "APP_ENV" in str(error)
    else:
        raise AssertionError("production environment was accepted")

    env = valid_environment()
    env["KATS_MUKONO_DEMO_SEED"] = "0"
    try:
        MODULE.validate_target_environment(env)
    except RuntimeError as error:
        assert "KATS_MUKONO_DEMO_SEED" in str(error)
    else:
        raise AssertionError("missing seed opt-in was accepted")


def test_refuses_wrong_neon_branch_or_database_host():
    env = valid_environment()
    env["KATS_MUKONO_NEON_BRANCH_ID"] = "br-broad-bar-bckbkm2d"
    try:
        MODULE.validate_target_environment(env)
    except RuntimeError as error:
        assert "KATS_MUKONO_NEON_BRANCH_ID" in str(error)
    else:
        raise AssertionError("original default branch was accepted")

    env = valid_environment()
    env["DATABASE_URL"] = (
        "postgresql://user:password@other-project.neon.tech/"
        "katsproperty?sslmode=verify-full"
    )
    try:
        MODULE.validate_target_environment(env)
    except RuntimeError as error:
        assert "DATABASE_URL" in str(error)
    else:
        raise AssertionError("unapproved database host was accepted")


def test_requires_certificate_validation_and_blocks_live_providers():
    env = valid_environment()
    env["DATABASE_URL"] = env["DATABASE_URL"].replace("sslmode=verify-full", "sslmode=require")
    try:
        MODULE.validate_target_environment(env)
    except RuntimeError as error:
        assert "sslmode=verify-full" in str(error)
    else:
        raise AssertionError("unverified TLS was accepted")

    env = valid_environment()
    env["EFRIS_ENABLED"] = "true"
    try:
        MODULE.validate_target_environment(env)
    except RuntimeError as error:
        assert "live financial providers" in str(error)
    else:
        raise AssertionError("live fiscal provider was accepted")


def test_role_specific_public_demo_passwords_are_required_and_long_enough():
    env = valid_environment()
    env["KATS_MUKONO_TENANT_PASSWORD"] = "short"
    try:
        MODULE.validate_target_environment(env)
    except RuntimeError as error:
        assert "16+ character" in str(error)
    else:
        raise AssertionError("short public demo password was accepted")


def test_demo_fixture_has_ten_enabled_tenant_logins_and_one_hundred_profiles():
    assert MODULE.OCCUPIED_TENANTS == 100
    assert MODULE.ACTIVE_TENANT_LOGINS == 10
    assert MODULE.EXPECTED_USERS == 105
    assert MODULE.EXPECTED_ACTIVE_USERS == 15
