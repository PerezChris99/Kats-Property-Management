# Incident: post-login dashboard session race

**Reported:** 12 December 2026  
**Affected roles:** property administrators/staff and tenants  
**Affected flow:** password login → `/dashboard` → authenticated workspace  
**Status:** source fix and regression coverage committed to `perez`; live deployment acceptance remains outstanding.

## Report

Signing in succeeds, but the dashboard does not remain open. The same behaviour was reported with an administrator account and a tenant account. Because both roles enter the same React application shell and use the same API transport/session events, the investigation focused first on their shared authentication and route bootstrap.

## Root cause found in source

The application starts `GET /api/v1/auth/me` as soon as the React app mounts, including when the visitor is signed out and looking at the login page (`frontend/src/App.jsx`).

The shared API transport previously treated every eligible HTTP 401 as an expired authenticated session (`frontend/src/lib/api.js`). It attempted a refresh and, when refresh was unavailable, broadcast `kats:session-expired`. The application listens for that event and clears its in-memory user.

An anonymous `auth/me` response is normal on a signed-out visit; it is not evidence that an authenticated session has expired. On a slow/cold API response, that initial anonymous request can still be in flight while the user submits a valid login. If the old 401 is processed after the login response has set the new cookies and the UI has navigated, the old request can incorrectly invalidate the new session. This shared race affects staff and tenants in the same way.

The login handler uses React Router's `navigate('/dashboard')`. It does not intentionally change the hostname or perform a full-page navigation. Staff and tenant dashboard data then loads through their respective authenticated API routes.

## Code correction

The API transport now snapshots the readable access-CSRF cookie when a request starts:

1. An anonymous `auth/me` 401 is returned as an ordinary unauthenticated result. It does not make a refresh request or emit a global session-expired event.
2. If the access-CSRF cookie changes while a request is in flight (login, refresh or logout), its stale 401 cannot invalidate the newer session. When a new access cookie exists, the safe GET is retried once using the current browser session.
3. A 401 from a request that started with an authenticated session still follows the refresh path. If refresh fails and the same session cookie remains, the app emits the normal session-expired event.
4. If logout removes the cookie while a request is in flight, that old response does not undo the logout or clear any later session.

Mutations remain single-shot; no payment, account or other write is automatically replayed.

## Regression coverage added

`frontend/tests/api-resilience.test.mjs` now covers:

- anonymous `auth/me` returns 401 without calling `auth/refresh` or emitting a session-expired event;
- a delayed anonymous auth probe completing after a successful `OWNER` login retries against the new session and preserves the owner;
- the same race for a `TENANT` login;
- existing authenticated-session refresh and expiry behaviour remains covered by the existing tests.

The repo's earlier PostgreSQL rate-limit response-header pool-starvation correction is also present in `main` (merge commit `0212b4b8494c5c51163a21923b4f5d4829ee187b`). It keeps database-backed rate-limit enforcement but suppresses optional response-header reads that were exhausting a small request pool.

## Important deployment distinction

A literal browser/Chrome page reading **“This site can't be reached”** is a host, DNS, TLS, browser-connectivity, or platform deployment failure—not a React component error. The SPA router and the session race above cannot themselves make an unresolvable hostname reachable. A prior Vercel platform-level 404/domain mismatch is documented separately in [INCIDENT_2026-12-07_PWA_UPDATE_LOGIN_404.md](INCIDENT_2026-12-07_PWA_UPDATE_LOGIN_404.md).

The Vercel project/deployment could not be inspected through the connected account in this investigation, and external network access to the configured hostname was unavailable from this execution environment. Therefore this source fix must not be described as proof that the live domain or latest deployment is healthy.

## Live acceptance required after deployment

1. Confirm the Vercel deployment is READY and was built from the merge commit containing this fix.
2. On the exact domain users access, check `/healthz` (Flask process), `/readyz` (database readiness), and `/login` (frontend SPA).
3. In a fresh browser session, sign in with an approved synthetic administrator account. Confirm the address remains on the same hostname, `auth/login` returns 200, and `auth/me` returns that administrator.
4. Repeat with an approved synthetic tenant account. Confirm the tenant dashboard and lease/invoice reads load, and that tenant records remain isolated.
5. Confirm the browser console has no failed dynamic imports and the Network panel has no platform 404, 502, 503 or 504 responses. Test an intentionally expired session separately and confirm it returns to the login screen.
6. If Chrome still shows its own **“This site can't be reached”** page, capture the full address-bar URL and exact Chrome error code. Check the domain assignment and deployment URL in Vercel; do not change application routes or weaken cookie/session controls to work around DNS or deployment configuration.

## Verification boundary

The patch and regression tests are committed to the development branch. Automated test execution and live browser sign-in for the new commit have not yet been confirmed in this environment. Treat the incident as **code-corrected, awaiting deployed acceptance**, not fully production-verified.
