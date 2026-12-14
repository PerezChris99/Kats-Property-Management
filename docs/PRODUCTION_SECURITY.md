# Kats Properties — security and capacity acceptance

**Proprietary software, copyright © 2026 Kats Properties.** All rights reserved. The application is not open source. No automatic infringement fee is created by a notice; remedies require a lawful basis. See LICENSE.

## Protections implemented
- API request type and body-size validation; wildcard CORS (`Access-Control-Allow-Origin: *`) on every Flask response, including API, health and readiness routes, without credentialed cross-origin cookies; same-origin secure JWT cookies with CSRF protection for authenticated mutations; shared rate-limit storage (Redis or PostgreSQL-backed `katsdb://` for the Vercel client-review deployment); no-store JSON API headers for private data, with short conditional caching only for approved public pages.
- Bounded database pools, statement and idle-transaction timeouts, limited pagination offsets, workload composite indexes and append-only finance/audit guards.
- PostgreSQL FORCE RLS covers private documents and six additional core tables: tenants, leases, invoices, payments, maintenance requests and notifications (migrations 0017 and 0026). Verified actor context is transaction-local; API RBAC and object checks remain essential. Other tables are not universally RLS-protected.
- Nginx size, rate, concurrency and upstream limits; hashed asset caching; no-store API; CSP; minimal diagnostic logging; non-root backend; gunicorn worker recycling.
- React escaping, stale-request cancellation, in-flight GET coalescing, transient GET-only retries and no automatic mutation replay; no persistent caching of tenant data; bounded static-only PWA caching.
- Container ignore rules exclude local databases, secrets and test artifacts. CI scans current tracked text for high-confidence credentials.

## CORS policy and operator configuration

The active Flask CORS policy is global and non-credentialed: every Flask response can be read by browser code from any origin. The application does not emit `Access-Control-Allow-Credentials: true`. This does not bypass JWT authentication, role permissions, CSRF validation, request validation, or rate limits. Vercel also applies `X-Frame-Options: DENY` and a CSP `frame-ancestors 'none'` policy to web and API responses; the CSP additionally disables objects and restricts the base URL. The literal homepage path `/` has its own explicit header rule, in addition to the catch-all rule.

The frontend and API are deployed on one KATS hostname. The frontend uses relative `/api/v1/` paths and same-origin cookies. Wildcard CORS does not make the private cookie session available to an unrelated third-party website, nor does it make the React app iframe-embeddable. The app retains `X-Frame-Options: DENY` and `frame-ancestors 'none'`.

**Important naming detail:** `CORS_ORIGINS` is a historical environment-variable name. It is retained as an explicit HTTPS host-trust input used to build/validate Flask `TRUSTED_HOSTS`; it is not the browser CORS allowlist. The browser CORS allowlist is the separate `cors_origins()` policy, currently `["*"]`. Never set `CORS_ORIGINS=*`. See [the 14 December 2026 CORS incident and audit](INCIDENT_2026-12-14_CORS_GLOBAL_ACCESS.md) for the full behaviour, security boundary, and verification checklist.

## Production operator requirements
1. **Keep the GitHub repository private.** A license cannot make publicly published source confidential. Audit collaborators/forks and rotate keys exposed in any past commit.
2. Use a trusted HTTPS-terminating reverse proxy. Only enable TRUST_PROXY_HEADERS when an audited proxy overwrites forwarded headers. Validate the actual client IP through HostWares/CDN, or per-IP rate limits may throttle an entire shared proxy.
3. Configure strong unique application/JWT secrets, COOKIE_SECURE=true, the explicit HTTPS `CORS_ORIGINS`/`TRUSTED_HOSTS` values required for host validation, PostgreSQL, Redis, application URL and controlled provider feature flags. Despite its historical name, `CORS_ORIGINS` is a host-trust setting, not a browser CORS allowlist. Authenticated browser sessions remain same-origin. Do not turn on real payment/fiscal integrations without acceptance.
4. Database capacity: maximum API DB connections equal Gunicorn worker count times (DB_POOL_SIZE + DB_MAX_OVERFLOW), plus separate Celery, migration and admin sessions. Default 2 x (5+2) gives at most 14 API connections. Monitor real workloads before raising limits.
5. Apply new indexes to staging first, inspect query plans and consider CONCURRENTLY for large live tables. Indexes cost write throughput and storage; tune based on actual query profiles.
6. Use a separate least-privilege PostgreSQL runtime role without SUPERUSER/BYPASSRLS or schema ownership, with only necessary table grants. Seven core tables must have FORCE RLS and the correct policies before launch; execute the documented security and read-only release preflights. Other tables still depend on API object checks and database grants. Migrations require a distinct privileged role.
7. Keep secrets out of Git and images; configure request-log scrubbing, encrypted off-host backups and tested restores. HSTS and real TLS redirects belong at the PUBLIC edge, not the internal HTTP container.
8. Complete authenticated security, accessibility and performance tests, including IDOR, SQLi/XSS/CSRF/SSRF, brute-force, provider callbacks, queue backlog, worker recovery, load and resource limits, on real staging.
9. Keep rate limit, database, error, rollback and backup monitoring. Measure p95/p99 response times and query CPU before making 'instant' or high-scale performance claims.

## Explicit remaining work
Provider-specific fiscal integration, bank disbursements/refunds, external file-malware scanning, complete document signatures, SMS provider delivery, infrastructure TLS/monitoring, load and penetration tests and real customer UAT remain acceptance blockers. No finite code change can guarantee 100% security or performance.

## 2026-11 release hardening: trusted Hostwares edge

The Hostwares-only nginx template accepts forwarded IP and scheme only after
the originating proxy matches an explicitly configured `HOSTWARES_TRUSTED_PROXY_CIDR`.
Its public listener binds to loopback by default, and nginx emits HSTS.
An operator must test the live Hostwares topology and real client-IP
distribution before changing any bind address. The default Caddy-based
production configuration is unchanged.

Provisioning a privileged backup role is separate from the restricted
application PostgreSQL role; see
[Managed PostgreSQL recovery](MANAGED_POSTGRES_RECOVERY.md).
