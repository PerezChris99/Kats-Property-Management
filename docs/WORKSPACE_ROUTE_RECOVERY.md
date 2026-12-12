# Workspace route and recovery behaviour

## Incident

Two related recovery paths could strand a user on a platform-level `404 NOT_FOUND` page:

- The global update notice applied a release by calling `window.location.reload()`. When the user was on a nested client-side route, this forced a document request for that nested URL. The SPA router and the deployment's static rewrite therefore had to agree perfectly for the route to reopen.
- Workspace read failures offered the same hard reload. A transient failed private-data request could consequently turn into a hard navigation on a deep route rather than returning the user to a known application entry point.
- The React route error boundary and unknown-route page exposed manual recovery links only; they did not replace the broken history entry.

## Changes

1. **Update activation starts from the canonical entry point.** After asking the service worker to check for the latest worker, the update action uses `window.location.replace('/')` instead of reloading the current nested URL. This preserves the server-side session and lets the application bootstrap authentication on the canonical route.
2. **Unknown routes recover automatically.** The not-found route replaces the current route with `/`, preventing Back from returning to the same missing route.
3. **Route-level render/import failures recover automatically.** The error boundary gives a short readable explanation, then replaces the failed route with `/`. A manual homepage link remains available during the delay.
4. **Workspace read failures use a safe recovery path.** The error state records a one-time, non-sensitive session-storage marker. If the user refreshes, the app consumes that marker and replaces the failed nested route with `/`. Browser Back while the workspace error is visible also replaces the current route with the homepage. The alert provides a direct homepage action instead of reloading the failing nested URL.

## Security and data handling

- The recovery marker contains only the literal value `home`; it contains no account, tenant, financial, or session data.
- Authentication remains cookie-based and is rehydrated through the existing `auth/me` request.
- No API write, payment, or other mutation is retried or replayed by recovery.
- The service worker remains responsible for its existing offline-shell behaviour; this change does not cache private workspace records.

## Verification checklist

- Apply an available update while on the dashboard and on a nested workspace page. The browser should load the canonical homepage, not a Vercel 404.
- Open an unknown client route. It should be replaced by the homepage; Back must not return to the same unknown route.
- Trigger a failed workspace GET. The recovery alert should appear. Clicking its homepage action should return to `/`.
- With the workspace recovery marker set, refresh a nested route. The app should consume the marker and replace the route with `/` once, without a redirect loop.
- While the workspace alert is visible, browser Back should return to `/`.
- Confirm an authenticated user remains authenticated after recovery when the server session is still valid.

## Scope and remaining operational check

These changes correct the client-side recovery paths. They do not make a failed API or unavailable database healthy. If the workspace read alert continues to appear after recovery, inspect the failing `/api/v1/*` response and backend logs; the specific failed endpoint and HTTP status determine whether the underlying issue is connectivity, readiness, authorization, or a backend query failure. Verify the newly deployed build in the actual Vercel deployment after merge.
