"""Safety checks for the one-time Mukono demo login reset."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest


def load_reset_script():
    path = Path(__file__).resolve().parents[2] / "ops" / "reset_mukono_demo_logins.py"
    spec = spec_from_file_location("kats_mukono_demo_login_reset_test", path)
    module = module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def approved_environment():
    return {
        "KATS_MUKONO_OPERATOR_RUN": "1",
        "APP_ENV": "staging",
        "KATS_MUKONO_NEON_PROJECT_ID": "little-mountain-04838983",
        "KATS_MUKONO_NEON_BRANCH_ID": "br-aged-art-bc5duvy4",
        "DATABASE_URL": (
            "postgresql+psycopg://katsproperty_owner:secret@"
            "ep-lucky-wildflower-bc3vozmv.c-16.us-east-1.aws.neon.tech/"
            "katsproperty?sslmode=verify-full"
        ),
        "MTN_MOMO_ENABLED": "false",
        "AIRTEL_MONEY_ENABLED": "false",
        "EFRIS_ENABLED": "false",
    }


def test_reset_requires_explicit_exact_neon_owner_target():
    reset = load_reset_script()
    env = approved_environment()
    assert reset.validate_environment(env) == env["DATABASE_URL"]


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("KATS_MUKONO_OPERATOR_RUN", "0"),
        ("APP_ENV", "production"),
        ("KATS_MUKONO_NEON_PROJECT_ID", "another-project"),
        ("KATS_MUKONO_NEON_BRANCH_ID", "br-another-branch"),
        ("DATABASE_URL", "postgresql://owner:secret@localhost:5432/katsproperty"),
        (
            "DATABASE_URL",
            "postgresql://katsproperty_owner:secret@"
            "ep-lucky-wildflower-bc3vozmv-pooler.c-16.us-east-1.aws.neon.tech/"
            "katsproperty?sslmode=verify-full",
        ),
        (
            "DATABASE_URL",
            "postgresql://owner:secret@"
            "ep-lucky-wildflower-bc3vozmv.c-16.us-east-1.aws.neon.tech/"
            "katsproperty?sslmode=verify-full",
        ),
        ("EFRIS_ENABLED", "true"),
    ],
)
def test_reset_rejects_wrong_target_and_enabled_providers(key, value):
    reset = load_reset_script()
    env = approved_environment()
    env[key] = value
    with pytest.raises(RuntimeError):
        reset.validate_environment(env)


def test_public_review_passwords_are_distinct_and_long_enough():
    reset = load_reset_script()
    assert reset.LANDLORD_PASSWORD == "katslandlord@2026xx"
    assert reset.TENANT_PASSWORD == "katstenant@2026xx"
    assert len(reset.LANDLORD_PASSWORD) >= 16
    assert len(reset.TENANT_PASSWORD) >= 16
    assert reset.LANDLORD_PASSWORD != reset.TENANT_PASSWORD
