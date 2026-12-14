# Incident: global cross-origin access for KATS

**Reported:** 14 December 2026  
**Status:** Resolved in production; the operator confirmed that the application became usable after the CORS change.  
**Production commit:** `a7409522ec7ecdf85413d10743aeb188d690e102`  
**Change:** [PR #113](https://github.com/PerezChris99/Kats-Property-Management/pull/113)

## Summary

The previous browser-origin policy rejected requests from origins outside the configured origin set. The CORS policy was changed to allow browser cross-origin access from any origin. The change is global to the Flask application, rather than limited to one API blueprint.

The production setting is deliberately **wildcard and non-credentialed**:

```python
CORS(
    app,
    origins=["*"],
    supports_credentials=False,
    send_wildcard=True,
)
```

Every Flask response can therefore be read by browser code from any origin when the request is otherwise permitted. The response does not grant the calling site a user's authenticated KATS session.

## What is now allowed

- `Access-Control-Allow-Origin: *` is applied to Flask responses, including `/api/v1/*`, `/healthz` and `/readyz`.
- Browser preflight requests are handled by Flask-CORS.
- Requests from an origin are no longer rejected by the previous API `Origin` allowlist check.
- Existing request validation still applies: API mutations require JSON when a body is supplied, JSON body size remains bounded, and the total request size remains bounded.
- Public endpoints remain publicly callable only to the extent their own route logic allows.

CORS is a browser response-reading policy. It is not authentication, authorization, a firewall, or an API access token. Non-browser clients are not governed by browser CORS enforcement.

## What remains intentionally blocked

### Cross-origin authenticated sessions

KATS currently uses cookie-based JWT authentication:

- JWTs are accepted from cookies (`JWT_TOKEN_LOCATION = ["cookies"]`).
- Access tokens expire after 15 minutes and refresh tokens after 7 days.
- Cookie SameSite policy is `Lax`; production requires secure cookies.
- JWT cookie CSRF protection remains enabled.
- Unsafe authenticated requests still require the CSRF header.
- The backend checks that the account is active and that the token's session version is current.
- Refresh sessions are rotated and revoked on logout.

The React API transport in `frontend/src/lib/api.js` calls relative `/api/v1/...` paths and uses `credentials: "same-origin"`. This is the supported production model: the UI and API share the KATS hostname.

Because wildcard CORS cannot be combined with credentialed browser CORS, the server does not emit `Access-Control-Allow-Credentials: true`. A third-party website therefore cannot use a visitor's KATS cookie session to read or mutate private records through this policy. Do not enable credentialed wildcard CORS to try to bypass this browser rule.

If a future product requirement calls for a separately hosted third-party frontend or partner integration to perform authenticated operations, implement a distinct, scoped token-based integration flow (short-lived tokens, explicit scopes, revocation, audit logging, and rate limits). Do not loosen the browser cookie policy.

### Embedding the application

The application is not intended for cross-origin iframe embedding. The live audit found that Flask API responses already returned `X-Frame-Options: DENY` and a CSP with `frame-ancestors 'none'`, but the Vercel-served frontend document did not return either header. The follow-up change adds page-wide Vercel response headers for `X-Frame-Options: DENY` and `Content-Security-Policy: frame-ancestors 'none'; object-src 'none'; base-uri 'self'`. A production recheck then showed that Vercel's catch-all header matcher covered `/index.html` and static resources but not the literal root path `/`. The correction adds a separate exact `/` header rule. This closes the homepage exception while preserving normal top-level navigation. Verify the deployed `/` response after rollout.

## Configuration distinction

`CORS_ORIGINS` is a historical environment-variable name. It is **not** the browser CORS allowlist after this change.

The actual browser CORS policy is `cors_origins()`, which returns `["*"]`. The explicit HTTPS values in `CORS_ORIGINS`, together with the canonical KATS hostname and the exact Vercel deployment hostname, are still used for host validation and the Flask `TRUSTED_HOSTS` configuration. Production validation intentionally rejects wildcards in `CORS_ORIGINS`. Keep this variable explicit; do not set it to `*`.

The Vercel routing configuration sends `/api/*`, `/healthz` and `/readyz` to Flask and serves the React/Vite application from the same project and public hostname. Static frontend assets are delivered by the Vercel web service; they do not need cross-origin CORS headers for ordinary top-level page navigation.

## Related audit

The source review confirmed the following:

1. **CORS scope:** the Flask-CORS extension is registered at application level, after the Flask application is created. It therefore covers all registered API blueprints, not only the original `api` blueprint.
2. **Authentication:** the main API's `roles()` decorator applies `@jwt_required()`, checks active-account/session-version state, and enforces role and database permission grants. Other API blueprints are included in the route-map authorization tests.
3. **Route-coverage tests:** `backend/tests/test_security_hardening.py` iterates registered `/api/v1/` routes and checks unauthenticated GET and mutation access, with explicit exceptions for intended public endpoints. It also checks wildcard CORS, absence of credentialed CORS headers, API mutation CSRF behaviour, and CORS on health/readiness routes.
4. **Frontend transport:** `frontend/src/lib/api.js` remains same-origin and does not accept caller-controlled absolute API URLs. This is correct for the current single-host Vercel deployment but does not provide an external-hosted frontend integration.
5. **Response isolation:** private API responses remain `no-store`; the service worker bypasses API paths. Vercel applies frame-denial and document hardening headers to static web files and has an explicit `/` rule because the catch-all matcher did not cover the root response in production. Verify this after deployment.
6. **Operational visibility:** `/healthz` and `/readyz` are now cross-origin readable. They expose status only, not database credentials or query diagnostics. Keep their response bodies free of sensitive information.



## Additional security observation outside the CORS change

The repository metadata reported `private: false` during this audit, while the production security guidance says the source repository must remain private and the product is described as proprietary. This means the full source and its Git history are publicly readable. It does not prove that a live secret is present, but it materially increases exposure if any credential was ever committed. No repository-visibility change was made as part of this incident work. Confirm whether public visibility is intentional; otherwise make the repository private and audit/rotate any credentials that may have appeared in its history.

## Verification boundary

- The GitHub merge and Vercel deployment status for the production commit were confirmed. Post-deploy HTTP checks showed `/index.html`, `/app-version.json` and `/offline.html` had the expected frame/CSP headers, but the literal `/` response did not; a separate exact-root header rule was added in the follow-up.
- The operator subsequently confirmed that the application was working.
- The repository contains regression tests for CORS and route authorization.
- A successful Vercel build is not proof that Python tests ran. No independent `pytest` result or live browser preflight with a controlled external `Origin` header is recorded in this incident.
- The operator's successful use of the app is useful production evidence, but a repeatable cross-origin preflight and authenticated owner/tenant acceptance run should still be captured in the next verification pass.

## Next functional checks

1. From a browser page served on a different HTTPS origin, send a preflight to a representative `/api/v1/` endpoint with `Content-Type` and `X-CSRF-TOKEN` in `Access-Control-Request-Headers`. Confirm `Access-Control-Allow-Origin: *`, the requested method/headers are allowed, and `Access-Control-Allow-Credentials` is absent.
2. Confirm a public endpoint returns only intended public data to that external origin.
3. Confirm `/api/v1/auth/me` and representative private GET/mutation endpoints do not expose authenticated data without a valid KATS session; missing/invalid CSRF must continue to reject unsafe cookie-authenticated operations.
4. In the normal KATS hostname, verify owner, staff and tenant login, dashboard reads, refresh, logout, and role-isolated data.
5. Verify `/login` and a nested SPA route load through Vercel's HTML rewrite, and that static chunks and the service worker are served successfully.
6. Run backend `pytest` and frontend `npm run check` in the project environment and retain the results. The Vercel deployment status alone does not replace these test suites.

## Decision

Keep wildcard non-credentialed CORS for the present requirement. Do not add credentialed wildcard CORS. Treat separately hosted authenticated clients and iframe embedding as explicit future architecture work, not as more CORS headers.
