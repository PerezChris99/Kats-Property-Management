# Incident: PWA update leads to Vercel login 404

**Date:** 7 December 2026  
**Application:** KATS Property Management  
**Reported route:** `https://katspropertymanagement-sand.vercel.app/login`  
**Vercel request ID:** `cpt1::x9xzb-1796629662267-11e74bb81571`  
**Severity:** User-facing access interruption; authentication and dataset access not yet acceptance-tested

## Observed behaviour

After selecting **Get new update**, the browser lands on a Vercel-hosted `404 NOT_FOUND` page at `/login`. This is Vercel's platform-level 404, not the application's React `NotFoundPage`.

## Findings

1. The update component does not navigate to `/login`. It checks `/app-version.json`, asks the current service-worker registration to update, then reloads the current document. A normal reload preserves the current pathname, query and fragment; it does not intentionally replace the route with `/login`.
2. The frontend has an explicit React Router route for `/login`. The repository-root `vercel.json` also has an HTML-navigation rewrite to the web service's `/index.html`, with API, readiness and health routes taking precedence. The repository's `frontend/tests/pwa-update.test.mjs` checks this SPA fallback and route ordering.
3. The app's session bootstrap calls `GET /api/v1/auth/me`. Protected routes redirect to `/login` when no authenticated user is available. That can explain why the browser reaches the login route after a reload if the session cookie is absent/expired or the auth API cannot validate it. It cannot, by itself, explain a Vercel platform 404 on that route.
4. The only Vercel preview hostname recorded in the project deployment notes is `katspropertymanagement-git-perez-blossomingmoons-projects.vercel.app`. The reported hostname, `katspropertymanagement-sand.vercel.app`, is different. The connected Vercel API session returned zero visible deployments/projects and could not resolve the project or the reported domain. This is an account-scope limitation, not proof that the deployment is deleted.
5. The project notes record the isolated Mukono synthetic dataset as seeded and verified, but also record that the restricted runtime role's table/sequence grants and live pooled TLS authentication still require completion. A passing GitHub workflow or a seeded database does not prove that the deployed application can authenticate or read all authorized records.

## Root-cause assessment

**Most likely deployment bottleneck:** the browser is using a Vercel hostname that is not confirmed as an active alias of the current full-stack KATS deployment. If that hostname is unassigned, points to another project, or targets an obsolete/deleted deployment, Vercel returns its own 404 before the React SPA router can serve `/login`.

**Secondary risk:** even after the hostname is corrected, a failed `auth/me` request or missing/invalid session cookie will send a protected route to the login screen. The current runtime DB-role grant/TLS-auth gap means successful sign-in and complete data access must not be assumed.

The available evidence does not justify changing the SPA rewrite or adding a client-side redirect workaround. Those changes would mask the deployment/session issue and could make the application less secure.

## Required resolution and acceptance

The Vercel project owner must:

1. Open the Vercel project that owns the current KATS full-stack deployment and verify the exact production/review alias. Confirm that `katspropertymanagement-sand.vercel.app` is assigned to this project and points to a READY deployment built from the intended `main` commit. If it is not, use the current Vercel-assigned hostname or attach the requested alias to the correct project.
2. Verify the deployment's root directory is the repository root and the Services configuration is using the checked-in root `vercel.json` (web service `frontend/`, Flask service `backend/`). Do not create a frontend-only deployment that omits the API.
3. In the same browser origin, verify `/`, `/login`, `/app-version.json`, `/readyz` and `/api/v1/auth/me`. The first two must serve the SPA; the version endpoint must return fresh JSON; readiness must prove Flask/PostgreSQL; the auth endpoint must return the expected unauthenticated response when signed out, not HTML or a platform 404.
4. Complete the dedicated `kats_runtime` role's least-privilege table/sequence grants and verify an actual TLS connection through the pooled `DATABASE_URL`. Never put the migration-owner URL in the web runtime.
5. Test sign-in using an approved synthetic account. Confirm `auth/me` returns that user after login, then exercise every role's allowed list/read screens and verify tenant-to-tenant isolation. Do not use real tenant data or enable payment/fiscal providers for this test.
6. While signed in, open a non-root workspace route, apply an available update, and verify the new build is loaded while the same route and authenticated session remain active. Repeat in an installed PWA and a normal browser tab. Also test an expired session separately; that case should show the app's login screen, not a Vercel 404.

## Evidence and limitations

- Source review confirms a login route, a same-origin API client, a network-first navigation service worker, and an SPA fallback in the checked-in Vercel config.
- The supplied Vercel request ID and error page are evidence of the reported platform 404.
- The connected Vercel account cannot inspect the project/domain/deployment, and this environment cannot perform a live browser sign-in or inspect private production records.
- Therefore sign-in, complete data access, and the update-in-place acceptance scenario remain **unverified**. Do not describe them as passed until the above live checks are recorded.
- Do not change the update button to force `/login`, clear cookies, or delete browser storage as a workaround. Preserve session continuity and private-data isolation.
