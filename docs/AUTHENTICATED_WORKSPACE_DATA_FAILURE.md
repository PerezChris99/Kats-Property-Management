# Authenticated workspace data-load failure

## Incident

After successful sign-in, all account roles could see the generic message "Some workspace records could not be loaded". In the previous implementation this message was emitted by the shared API transport, not by one specific dashboard data source.

## Confirmed frontend cause

The shared `api()` helper wrapped nearly every non-authenticated GET request in `reportWorkspaceReadError()`. Any failed GET — including optional widgets, notifications, analytics, or an individual page's secondary data — broadcast the same global `kats:workspace-read-error` event.

The workspace shell treated that event as a workspace-wide failure, displayed a generic alert, and wrote a recovery marker into session storage. The app bootstrap later consumed that marker and navigated to the public homepage. This made a local/optional request failure look like a complete authentication or workspace failure and could hide the original failing endpoint.

This was an error-handling design defect. It did not prove that the database or every role's authorization was broken.

## Changes

1. Removed the global GET-failure broadcast. A failed read is now handled by the component that owns it; dashboard, tenant dashboard, and individual modules retain their own loading/error states.
2. Removed the workspace-wide session recovery marker and its bootstrap redirect. A transient data request can no longer send every authenticated user to the homepage on the next app boot.
3. Removed the global `popstate` handler from the workspace shell. Normal browser Back navigation is no longer hijacked by a failed optional data request.
4. Added safe diagnostic metadata to API errors: relative API endpoint, HTTP status, failure category, and server request ID when provided. No credentials, cookies, query strings, or private record values are attached.
5. Preserved GET retry behaviour and the rule that mutations are never automatically replayed.

## What this fixes and what it does not

This fixes the false global error and unwanted homepage recovery caused by any unrelated GET failure. It does not make an actual failing endpoint succeed. The owning page will now show its own error rather than masking the failure with a generic workspace alert.

If the primary dashboard request still fails, use the endpoint and HTTP status shown by the owning component or correlate the request ID with backend logs. For staff, the primary summary is `GET /api/v1/dashboard`; for tenants it is `GET /api/v1/tenant/dashboard` plus `GET /api/v1/tenant/lease`. A 401/403 indicates session or authorization; 5xx indicates backend/database/runtime; network/timeout indicates reachability or cold-start/connectivity.

## Verification

- Simulate a failed optional GET and verify it does not broadcast a workspace-wide failure or redirect the user.
- Simulate a failed staff dashboard request and verify the dashboard remains mounted with its local error state.
- Simulate a failed tenant dashboard/lease request and verify the tenant portal remains mounted with its local error state.
- Confirm browser Back is handled by normal router history.
- Confirm API errors expose endpoint/status/request ID but never tokens, cookies, query strings, or response bodies.
- Run the frontend Node test suite and verify the production Vercel deployment with one staff and one tenant account.

## Operational limitation

The Vercel runtime logs for the production project are not accessible through the currently linked integration. Therefore the exact backend endpoint failure, if one remains after removing the global false-positive path, must be established from the next observed endpoint/status/request ID and corresponding server log. Do not describe a successful frontend build as proof that all production data endpoints work.
