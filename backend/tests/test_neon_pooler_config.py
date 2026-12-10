from app import create_app


def _postgres_test_app(host):
    return create_app({
        "SQLALCHEMY_DATABASE_URI": (
            f"postgresql+psycopg://kats_runtime:placeholder@{host}/katsproperty"
            "?sslmode=verify-full"
        ),
        "TESTING": True,
    })


def test_neon_transaction_pooler_omits_unsupported_startup_options():
    app = _postgres_test_app(
        "ep-example-pooler.c-16.us-east-1.aws.neon.tech"
    )

    options = app.config["SQLALCHEMY_ENGINE_OPTIONS"]
    assert options["pool_size"] >= 1
    assert options["max_overflow"] >= 0
    assert "options" not in options.get("connect_args", {})


def test_direct_postgres_keeps_session_timeout_startup_options():
    app = _postgres_test_app(
        "ep-example.c-16.us-east-1.aws.neon.tech"
    )

    options = app.config["SQLALCHEMY_ENGINE_OPTIONS"]
    startup_options = options["connect_args"]["options"]
    assert "statement_timeout=15000" in startup_options
    assert "lock_timeout=3500" in startup_options
    assert "idle_in_transaction_session_timeout=30000" in startup_options
    assert "application_name=kats-api" in startup_options
