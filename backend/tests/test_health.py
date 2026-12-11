from app import _postgres_readiness_row_is_valid, _postgres_readiness_error_details


def test_health(client):
    assert client.get("/healthz").json == {"status": "ok"}
    assert client.get("/readyz").json == {"status": "ready"}
    missing = client.get("/not-real")
    assert missing.status_code == 404
    assert missing.json["error"]["code"] == "NOT_FOUND"

def test_registration_disabled(client):
    response = client.post("/api/v1/auth/register", json={
        "full_name": "Anonymous", "email": "a@example.test", "password": "Verylongpassword!"
    })
    assert response.status_code == 403


def test_postgres_readiness_rejects_missing_runtime_grants_and_unsafe_roles():
    valid = {
        "can_login": True,
        "is_superuser": False,
        "can_create_databases": False,
        "can_create_roles": False,
        "inherits_role_privileges": False,
        "bypasses_rls": False,
        "schema_revision": "0039_query_path_indexes",
        "table_count": 59,
        "tables_missing_crud": 0,
        "sequences_missing_privileges": 0,
    }
    assert _postgres_readiness_row_is_valid(valid)

    for key, value in (
        ("can_login", False),
        ("is_superuser", True),
        ("can_create_databases", True),
        ("can_create_roles", True),
        ("inherits_role_privileges", True),
        ("bypasses_rls", True),
        ("schema_revision", None),
        ("table_count", 0),
        ("tables_missing_crud", 1),
        ("sequences_missing_privileges", 1),
    ):
        invalid = {**valid, key: value}
        assert not _postgres_readiness_row_is_valid(invalid), key

    assert not _postgres_readiness_row_is_valid(None)


def test_postgres_readiness_excludes_only_the_read_only_local_demo_marker():
    from pathlib import Path
    source = (Path(__file__).resolve().parents[1] / "app" / "__init__.py").read_text(encoding="utf-8")
    assert source.count("c.relname <> 'kats_demo_marker'") == 2
    assert "has_table_privilege(current_user, c.oid, 'SELECT')" in source
    assert "has_table_privilege(current_user, c.oid, 'DELETE')" in source

def test_postgres_readiness_error_details_are_bounded_and_do_not_use_exception_repr():
    from types import SimpleNamespace

    driver_error = RuntimeError("driver exception text must not be logged")
    driver_error.sqlstate = "42P01"
    driver_error.diag = SimpleNamespace(
        message_primary='relation "public.alembic_version" does not exist\nignored detail'
    )
    wrapped_error = SimpleNamespace(orig=driver_error)

    assert _postgres_readiness_error_details(wrapped_error) == (
        "RuntimeError",
        "42P01",
        'relation "public.alembic_version" does not exist ignored detail',
    )

    no_diagnostic = SimpleNamespace(orig=RuntimeError("do not log this repr"))
    assert _postgres_readiness_error_details(no_diagnostic) == (
        "RuntimeError",
        "unknown",
        "unavailable",
    )

