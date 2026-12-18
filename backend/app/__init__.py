import logging
import os
import secrets
import time
from urllib.parse import urlparse
from werkzeug.middleware.proxy_fix import ProxyFix
from flask import Flask, jsonify, request, abort, g
from flask_cors import CORS
from sqlalchemy import text
from werkzeug.exceptions import HTTPException
from .config import Config, configured_origins, cors_origins, validate_production_config
from .extensions import db, migrate, jwt, limiter
from . import postgres_rate_limit  # noqa: F401 - registers shared katsdb:// with limits

def _postgres_readiness_error_details(error):
    """Return bounded, credential-free PostgreSQL diagnostics for server logs."""
    original = getattr(error, "orig", error)
    diagnostic = getattr(original, "diag", None)
    sqlstate = (
        getattr(original, "sqlstate", None)
        or getattr(original, "pgcode", None)
        or "unknown"
    )
    message = getattr(diagnostic, "message_primary", None)
    # Driver primary messages identify the failed database operation without
    # logging SQL text, bind values, connection strings or exception reprs.
    safe_message = " ".join(str(message).split())[:240] if message else "unavailable"
    return type(original).__name__, str(sqlstate), safe_message


def _postgres_readiness_row_is_valid(row):
    """Require a migrated schema and a least-privilege runtime DB login.

    This deliberately checks every public table and sequence: SELECT 1 alone
    can succeed while authentication or workspace queries still fail because
    the application role has no table grants.
    """
    if row is None:
        return False
    return (
        bool(row["can_login"])
        and not bool(row["is_superuser"])
        and not bool(row["can_create_databases"])
        and not bool(row["can_create_roles"])
        and not bool(row["inherits_role_privileges"])
        and not bool(row["bypasses_rls"])
        and bool(row["schema_revision"])
        and int(row["table_count"]) > 0
        and int(row["tables_missing_crud"]) == 0
        and int(row["sequences_missing_privileges"]) == 0
    )


def create_app(test_config=None):
    if test_config is None:
        validate_production_config()
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config is not None:
        app.config.update(test_config)
    database_url = str(app.config.get("SQLALCHEMY_DATABASE_URI", ""))
    if database_url.startswith("postgresql"):
        parsed_database_url = urlparse(database_url)
        is_transaction_pooler = bool(
            parsed_database_url.hostname
            and "-pooler." in parsed_database_url.hostname
        )
        engine_options = {
            **app.config.get("SQLALCHEMY_ENGINE_OPTIONS", {}),
            "pool_size": int(os.getenv("DB_POOL_SIZE", "5")),
            "max_overflow": int(os.getenv("DB_MAX_OVERFLOW", "2")),
            "pool_timeout": int(os.getenv("DB_POOL_TIMEOUT", "10")),
            "pool_recycle": int(os.getenv("DB_POOL_RECYCLE", "1800")),
            "pool_use_lifo": True,
        }
        connect_args = dict(engine_options.get("connect_args", {}))
        if is_transaction_pooler:
            # Neon transaction-pooler endpoints reject libpq's startup
            # "options" parameter (including statement_timeout/lock_timeout).
            # Keep other explicit driver arguments, but never send that option.
            connect_args.pop("options", None)
        else:
            connect_args["options"] = (
                "-c statement_timeout=15000 -c lock_timeout=3500 "
                "-c idle_in_transaction_session_timeout=30000 "
                "-c application_name=kats-api"
            )
        if connect_args:
            engine_options["connect_args"] = connect_args
        else:
            engine_options.pop("connect_args", None)
        app.config["SQLALCHEMY_ENGINE_OPTIONS"] = engine_options
    if os.getenv("TRUST_PROXY_HEADERS", "false").lower() == "true":
        # Trust exactly one hop; the frontend proxy MUST overwrite, not append,
        # externally supplied X-Forwarded-For and X-Forwarded-Proto values.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=0)
    if os.getenv("APP_ENV") == "production":
        # Always permit exactly this deployment's generated hostname, in
        # addition to operator-approved canonical hosts. No *.vercel.app wildcard.
        hosts = ([h.strip() for h in os.environ["TRUSTED_HOSTS"].split(",") if h.strip()]
                 if os.getenv("TRUSTED_HOSTS") else
                 [urlparse(origin).hostname for origin in configured_origins()])
        for origin in configured_origins():
            host = urlparse(origin).hostname
            if host not in hosts:
                hosts.append(host)
        app.config["TRUSTED_HOSTS"] = hosts
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    # Flask-Limiter computes optional response headers after the view returns.
    # With the PostgreSQL-backed store this calls storage.get()/get_expiry(),
    # while Flask-SQLAlchemy may still hold the request's only pooled connection
    # until teardown. On small serverless pools (including pool_size=1), that
    # second checkout deadlocks until pool_timeout and turns a successful
    # request into HTTP 500 during response finalization. Rate-limit enforcement
    # itself uses the durable atomic incr() before the view and remains enabled;
    # only the optional introspection headers are disabled for katsdb storage.
    if app.config.get("RATELIMIT_STORAGE_URI") == "katsdb://":
        app.config["RATELIMIT_HEADERS_ENABLED"] = False
    limiter.init_app(app)
    # Every Flask response (API, health and readiness) is CORS-readable
    # from any origin. Never enable cross-origin cookie credentials here:
    # authenticated sessions remain same-origin and unsafe mutations still
    # require the JWT CSRF token. The wildcard is for public cross-origin
    # browser access, not a grant of authenticated user privileges.
    allowed_cors_origins = cors_origins()
    CORS(
        app,
        origins=allowed_cors_origins,
        supports_credentials=False,
        send_wildcard=True,
    )

    @app.before_request
    def validate_request():
        g.kats_request_started = time.perf_counter()
        if not request.path.startswith("/api/"):
            return None
        if request.content_length and request.content_length > app.config["MAX_CONTENT_LENGTH"]:
            abort(413)
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if request.is_json and request.content_length and request.content_length > app.config["JSON_MAX_BYTES"]:
                abort(413, description="JSON request exceeds configured limit")
            # Cross-origin requests are permitted by the API CORS policy.
            # Cookie-authenticated mutations still require the JWT CSRF token.
            if request.content_length and request.content_length > 0 and not request.is_json:
                abort(415, description="Mutations require application/json")
        return None

    @app.after_request
    def security_headers(response):
        # Log only slow or failed API requests, with route templates instead
        # of personal identifiers, authorization headers or query strings.
        started = getattr(g, "kats_request_started", None)
        if started is not None and request.path.startswith("/api/"):
            duration_ms = round((time.perf_counter() - started) * 1000)
            try:
                threshold_ms = max(100, min(60000, int(os.getenv("SLOW_API_MS", "1200"))))
            except ValueError:
                threshold_ms = 1200
            if duration_ms >= threshold_ms or response.status_code >= 500:
                app.logger.warning(
                    "api_observation route=%s method=%s status=%d elapsed_ms=%d",
                    request.url_rule.rule if request.url_rule else "unmatched",
                    request.method, response.status_code, duration_ms,
                )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
        response.headers["X-Request-ID"] = secrets.token_hex(12)
        if request.path.startswith("/api/"):
            # Private records are never browser/proxy cached. Only genuinely
            # public, identity-independent GET endpoints get short HTTP caching.
            public_read = (request.method == "GET" and response.status_code == 200
                           and (request.path == "/api/v1/public/landing-content"
                                or request.path.startswith("/api/v1/public/legal/")))
            if public_read:
                response.headers["Cache-Control"] = "public, max-age=60, stale-while-revalidate=120"
                response.add_etag()
                response.make_conditional(request)
            else:
                response.headers["Cache-Control"] = "no-store"
                response.headers["Pragma"] = "no-cache"
            response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        if request.is_secure and os.getenv("APP_ENV") == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error={"code": error.name.upper().replace(" ", "_"), "message": error.description}), error.code

    @app.errorhandler(Exception)
    def unexpected_error(error):
        # Production must not log request bodies, query strings, credentials,
        # exception messages or SQL bind values.
        if os.getenv("APP_ENV") == "production":
            app.logger.error("Internal error type=%s endpoint=%s", type(error).__name__, request.endpoint or "unknown")
        else:
            app.logger.exception("Unhandled exception")
        return jsonify(error={"code": "INTERNAL_ERROR", "message": "Unexpected server error"}), 500

    @app.get("/healthz")
    @limiter.exempt
    def health():
        return jsonify(status="ok")

    # Health probes and the frontend are high-fanout. Avoid one SELECT 1
    # per browser per poll; the readiness cache is worker-local and bounded.
    readiness = {"last_ok_until": 0.0}

    @app.get("/readyz")
    @limiter.exempt
    def ready():
        now = time.monotonic()
        if now >= readiness["last_ok_until"]:
            try:
                if db.engine.dialect.name == "postgresql":
                    state = db.session.execute(text("""
                        SELECT
                            r.rolcanlogin AS can_login,
                            r.rolsuper AS is_superuser,
                            r.rolcreatedb AS can_create_databases,
                            r.rolcreaterole AS can_create_roles,
                            r.rolinherit AS inherits_role_privileges,
                            r.rolbypassrls AS bypasses_rls,
                            (SELECT version_num FROM public.alembic_version LIMIT 1) AS schema_revision,
                            (
                                SELECT count(*)
                                FROM pg_class c
                                JOIN pg_namespace n ON n.oid = c.relnamespace
                                WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
                                  AND c.relname <> 'kats_demo_marker'
                            ) AS table_count,
                            (
                                SELECT count(*)
                                FROM pg_class c
                                JOIN pg_namespace n ON n.oid = c.relnamespace
                                WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
                                  AND c.relname <> 'kats_demo_marker'
                                  AND (
                                    NOT has_table_privilege(current_user, c.oid, 'SELECT')
                                    OR NOT has_table_privilege(current_user, c.oid, 'INSERT')
                                    OR NOT has_table_privilege(current_user, c.oid, 'UPDATE')
                                    OR NOT has_table_privilege(current_user, c.oid, 'DELETE')
                                  )
                            ) AS tables_missing_crud,
                            (
                                SELECT count(*)
                                FROM pg_class c
                                JOIN pg_namespace n ON n.oid = c.relnamespace
                                WHERE n.nspname = 'public' AND c.relkind = 'S'
                                  AND (
                                    NOT has_sequence_privilege(current_user, c.oid, 'USAGE')
                                    OR NOT has_sequence_privilege(current_user, c.oid, 'SELECT')
                                    OR NOT has_sequence_privilege(current_user, c.oid, 'UPDATE')
                                  )
                            ) AS sequences_missing_privileges
                        FROM pg_roles r
                        WHERE r.rolname = current_user
                    """)).mappings().one_or_none()
                    if not _postgres_readiness_row_is_valid(state):
                        app.logger.warning("database_readiness_check_failed")
                        return jsonify(status="not_ready"), 503
                else:
                    db.session.execute(text("SELECT 1"))
            except Exception as error:
                # Keep provider, SQL and credential details out of public probes.
                # Runtime logs include only SQLSTATE, PostgreSQL's bounded primary
                # error message, and non-secret connection identity fields.
                error_type, sqlstate, postgres_message = _postgres_readiness_error_details(error)
                parsed_database_url = urlparse(database_url)
                app.logger.warning(
                    "database_readiness_check_failed error_type=%s sqlstate=%s "
                    "postgres_message=%s db_host=%s db_user=%s db_name=%s",
                    error_type,
                    sqlstate,
                    postgres_message,
                    parsed_database_url.hostname or "unknown",
                    parsed_database_url.username or "unknown",
                    parsed_database_url.path.lstrip("/") or "unknown",
                )
                return jsonify(status="not_ready"), 503
            readiness["last_ok_until"] = now + 3.0
        return jsonify(status="ready")

    from . import models  # noqa: F401
    from . import extra_models  # noqa: F401
    from . import communication_models  # noqa: F401
    from . import quickbooks_models  # noqa: F401
    from . import utility_models  # noqa: F401
    from . import privacy_models  # noqa: F401
    from . import dispute_models  # noqa: F401
    from . import maintenance_plan_models  # noqa: F401
    from . import account_models  # noqa: F401
    from . import rate_limit_models  # noqa: F401
    from . import organization_models  # noqa: F401
    from . import journal_models  # noqa: F401
    from .finance import gl_models  # noqa: F401
    from .finance import bank_models  # noqa: F401
    from . import asset_models  # noqa: F401
    from .api import api
    app.register_blueprint(api, url_prefix="/api/v1")
    from .extra_api import extra_api
    app.register_blueprint(extra_api, url_prefix="/api/v1")
    from .communications import communications_api
    app.register_blueprint(communications_api, url_prefix="/api/v1")
    from .quickbooks import quickbooks_api
    app.register_blueprint(quickbooks_api, url_prefix="/api/v1")
    from .documents import documents_api
    app.register_blueprint(documents_api, url_prefix="/api/v1")
    from .mobile_payments import mobile_api
    app.register_blueprint(mobile_api, url_prefix="/api/v1")
    from .leases_deposits import lifecycle_api
    app.register_blueprint(lifecycle_api, url_prefix="/api/v1")
    from .property_hierarchy import hierarchy_api
    app.register_blueprint(hierarchy_api, url_prefix="/api/v1")
    from .account_recovery import recovery_api
    app.register_blueprint(recovery_api, url_prefix="/api/v1")
    from .proration import proration_api
    app.register_blueprint(proration_api, url_prefix="/api/v1")
    from .analytics import analytics_api
    app.register_blueprint(analytics_api, url_prefix="/api/v1")
    from .workspace_analytics import workspace_analytics_api
    app.register_blueprint(workspace_analytics_api, url_prefix="/api/v1")
    from .presentation_analytics import presentation_api
    app.register_blueprint(presentation_api, url_prefix="/api/v1")
    from .finance_health import finance_health_api
    app.register_blueprint(finance_health_api, url_prefix="/api/v1")
    from .arrears import arrears_api
    app.register_blueprint(arrears_api, url_prefix="/api/v1")
    from .journal_api import journal_api
    app.register_blueprint(journal_api, url_prefix="/api/v1")
    from .finance.routes import gl_api
    app.register_blueprint(gl_api, url_prefix="/api/v1")
    from .finance.bank_routes import bank_api
    from .advances import advances
    app.register_blueprint(advances, url_prefix="/api/v1")
    app.register_blueprint(bank_api, url_prefix="/api/v1")
    from .workspace_search import workspace_search_api
    app.register_blueprint(workspace_search_api, url_prefix="/api/v1")
    from .maintenance_insights import maintenance_insights_api
    app.register_blueprint(maintenance_insights_api, url_prefix="/api/v1")
    from .assets import asset_api
    app.register_blueprint(asset_api, url_prefix="/api/v1")
    from .portfolio_edit import portfolio_api
    app.register_blueprint(portfolio_api, url_prefix="/api/v1")
    from .report_exports import report_api
    app.register_blueprint(report_api, url_prefix="/api/v1")
    from .utilities import utility_api
    app.register_blueprint(utility_api, url_prefix="/api/v1")
    from .privacy import privacy_api
    app.register_blueprint(privacy_api, url_prefix="/api/v1")
    from .disputes import dispute_api
    app.register_blueprint(dispute_api, url_prefix="/api/v1")
    from .maintenance_plans import maintenance_plan_api
    app.register_blueprint(maintenance_plan_api, url_prefix="/api/v1")
    from .document_rls import begin_document_scope, clear_document_scope

    @app.before_request
    def establish_database_actor_scope():
        # JWT claims are verified against server-side session_version, and
        # PostgreSQL SET LOCAL is transaction-bound. Public routes are excluded
        # so stale browser cookies never block a fresh sign-in.
        if not request.path.startswith("/api/"):
            return
        if request.path.startswith("/api/v1/public/") or request.path in (
            "/api/v1/auth/login", "/api/v1/auth/register",
            "/api/v1/auth/refresh",  # refresh-only JWT cookie, not access JWT
            "/api/v1/auth/recover", "/api/v1/auth/complete-token",
            "/api/v1/auth/demo-accounts", "/api/v1/auth/demo-sign-in",
        ):
            return
        begin_document_scope()

    app.teardown_request(clear_document_scope)
    from .cli import register_commands
    register_commands(app)
    return app
