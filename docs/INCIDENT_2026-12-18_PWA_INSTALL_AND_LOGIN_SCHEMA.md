# Incident: stale PWA installation state and failed sign-in

**Reported:** 18 December 2026  
**Affected areas:** desktop PWA install control; password sign-in and authenticated API access  
**Code branch:** `fix/pwa-install-state-listener-verification`  
**Status:** PWA source correction committed; full Alembic chain applied to `mukono-demo`; schema, RLS and restricted runtime ACLs verified; frontend/backend CI and Vercel preview checks passed; deployed runtime target and live authentication acceptance remain outstanding.

## 1. PWA installation state

### Observed failure

The desktop control could continue to display an installed state after the user had removed the installed app. The previous component promoted its in-memory `installed` state when the browser emitted `appinstalled`. That event confirms that an installation flow completed at that moment; it does not provide a durable query of whether the user still has the app installed later. Browsers do not expose a reliable cross-browser installed-app query to an ordinary web page.

A browser can also withhold `beforeinstallprompt` when the app is already installed, when the browser does not support the event, or when installability criteria are not met. The absence of that event must not be interpreted as proof of installation or used to hide the install action.

### Correction

`frontend/src/PwaInstallButton.jsx` now follows these rules:

- The UI reports **running as installed** only when the current page is actually running in standalone/minimal-ui display mode (or the iOS standalone signal).
- The `appinstalled` event is treated as a transient completion notification. It does not set a persistent installed flag.
- The component rechecks display mode when the window regains focus, when the document becomes visible, and when the display-mode media query changes.
- The install/reinstall action remains available whether the page is in a browser tab or an installed app context.
- If the browser supplies `beforeinstallprompt`, the action invokes it from the user's click.
- If the browser does not supply a native prompt, the same action opens explicit manual install/reinstall instructions for Chrome, Edge and macOS Safari.
- When opened as the standalone app, the panel provides a reinstall path: uninstall the existing copy through the browser's app manager, return to the browser page, and install again.
- No localStorage or sessionStorage installed flag is used.

### Browser limitation

A regular browser tab cannot reliably determine whether a separate installed PWA exists on the device. Therefore the browser-tab UI intentionally offers **Install KATS** and manual instructions rather than making an unsupported claim that KATS is already installed. When the app is actually opened in standalone mode, the UI identifies that current runtime and still exposes **Reinstall KATS** guidance.

## 2. Sign-in failure diagnosis

### Original database state before repair

The last direct inspection of the Neon `mukono-demo` branch found:

- Database: `katsproperty`
- Alembic revision: `0040_remove_mfa_columns`
- Required application migration head: `0049_merge_client_revision_heads`
- The live `users.profile_photo_document_id` column was absent.

The application ORM model `backend/app/models.py` maps `User.profile_photo_document_id`. The column is introduced by migration `0044_profile_photos`.

### Migration execution update — 18 December 2026

After the original diagnosis, the repository operator applied the complete Alembic migration chain from the same direct Neon endpoint used for the preflight check.

The connection identity was independently mapped to:
- Neon project: `little-mountain-04838983`
- Branch: `mukono-demo` (`br-aged-art-bc5duvy4`)
- Database: `katsproperty`
- Endpoint host: `ep-lucky-wildflower-bc3vozmv.c-16.us-east-1.aws.neon.tech`
- Migration connection role reported by the operator: `katsproperty_owner`

The command output confirmed the ordered upgrade from `0040_remove_mfa_columns` through both migration branches to `0049_merge_client_revision_heads`. A subsequent read-only inspection of the exact Neon branch independently confirmed:
- `alembic_version = 0049_merge_client_revision_heads`
- `users.profile_photo_document_id` exists
- Every table and column called out in the original migration gap (communications, QuickBooks, utility charges, property type, work-order quotation fields, lease termination link, payment charge type and EFRIS payment link) exists
- Row-level security is both enabled and forced on `documents`, tenants, leases, invoices, payments, maintenance requests, notifications, the new QuickBooks tables and tenant communications tables; policies are present on all inspected relations
- The restricted `kats_runtime` role can log in, is not superuser, cannot create databases or roles, does not inherit roles, does not bypass RLS, has no role memberships, and has `USAGE` (not `CREATE`) on schema `public`
- The `kats_runtime` role has SELECT/INSERT/UPDATE/DELETE on all 66 public tables; no current public sequences exist
- Default table and sequence privileges created by `katsproperty_owner` grant the corresponding runtime rights to `kats_runtime`

These are read-only catalog checks through the Neon inspection connection. They verify the role flags and ACL metadata but are not a separate authenticated database session using the deployed API's secret.

**Conclusion:** the confirmed schema-version mismatch has been repaired on `mukono-demo`. This removes the specific undefined-column failure caused by the missing profile-photo field. It does **not yet prove** that the deployed app is pointing at this branch, that its runtime database role has correct least-privilege grants, or that login, refresh, logout and tenant isolation work end-to-end. Keep the application authentication incident open until those checks pass.

### Root cause of the login failure (before migration)

The password login endpoint in `backend/app/api.py` loads the SQLAlchemy `User` model by email before it can verify the password. SQLAlchemy selects the mapped User columns, including `profile_photo_document_id`. On the inspected live database that column does not exist. PostgreSQL therefore rejects the query with an undefined-column error before password verification and before a JWT session can be issued.

This is a database schema/application version mismatch, not evidence that the user's password is wrong. It also explains why multiple roles can be affected: all password logins query the same User table.

Other missing schema objects were also found on that branch, including tenant communications and QuickBooks workflow tables, utility charges, and additional columns added by migrations 0041–0049. Updating only the profile-photo column manually would leave the database inconsistent and is not an acceptable repair.

### Repair procedure (completed on 18 December 2026)

The operator completed this procedure against `mukono-demo` on 18 December 2026. The database is now at `0049_merge_client_revision_heads`; **do not rerun the upgrade just for this incident**. The commands below are retained as the auditable procedure used for the repair.


The completed repair applied the full ordered Alembic migration chain to the exact Neon `mukono-demo` branch using its authorized database-owner role. The previous Neon SQL connector connection was pinned to a role that did not own the application tables and was rejected when attempting DDL. Do not weaken ownership, grant broad privileges to the runtime role, or hand-add individual columns.

From PowerShell, with the repository virtual environment active and the migration-owner `DATABASE_URL` configured in the same session:

```powershell
Set-Location .\backend

# Confirm the connection identity without printing the password.
python -c "import os; from urllib.parse import urlsplit; u=urlsplit(os.environ['DATABASE_URL']); print('Host:',u.hostname,'Database:',u.path.lstrip('/'),'Role:',u.username,'Direct:',bool(u.hostname and '-pooler' not in u.hostname))"

# Confirm the current revision before changing the schema.
python -m flask --app wsgi:app db current

# Apply the repository's complete, ordered migration chain.
python -m flask --app wsgi:app db upgrade

# Confirm the resulting revision.
python -m flask --app wsgi:app db current
```

The target identity must be the direct (non-pooler) endpoint for Neon branch `mukono-demo`, database `katsproperty`, role `katsproperty_owner`. Do not paste the connection URL or password into logs, chat, commits, screenshots or documentation. Confirm a Neon restore point before applying production data changes. If the migration command reports an ownership, lock, duplicate-object, or data-integrity error, stop and investigate that exact error; do not continue with manual SQL.

### Post-migration acceptance

A successful `db upgrade` command alone is not acceptance. Verify all of the following against the same branch:

1. Alembic current revision is exactly `0049_merge_client_revision_heads`.
2. `users.profile_photo_document_id` and the other columns/tables from migrations 0041–0049 exist.
3. The deployed application runtime role can connect and has the intended least-privilege CRUD/sequence grants; it must not be a superuser, table owner or RLS-bypass role.
4. `/readyz` returns HTTP 200 with `{"status":"ready"}`.
5. Password login returns HTTP 200, sets the access and refresh cookies, and `/api/v1/auth/me` returns the same account.
6. Refresh rotates the refresh token, and logout revokes the session.
7. Repeat login and workspace reads with one approved staff account and one approved tenant account. Confirm tenant isolation and PostgreSQL RLS remain active.

Do not mark login fixed until these live checks pass. The schema migration, runtime-role flags, table grants, default privileges and inspected RLS settings are now verified on `mukono-demo`; the remaining acceptance items are deployment-target and application/runtime checks, not another Alembic upgrade. If login still fails after the schema reaches 0049, capture the HTTP status, response body with personal data redacted, `X-Request-ID`, and matching server log entry. Never record passwords, cookie values, JWTs or full database URLs.

## 3. Regression coverage and verification boundary

The PWA source-contract tests in `frontend/tests/pwa-install.test.mjs` now assert that the install action remains available, the installed state is based on standalone display mode, the page rechecks state after focus/visibility changes, and no persistent installed flag is used.

The original login failure was not a frontend credential problem. Its confirmed schema-version cause has been corrected on `mukono-demo`; the restricted runtime role grants and inspected RLS policies have also been independently checked. GitHub Actions run #48 passed the frontend checks/production build and backend tests for the functional code revision. The Vercel preview status check passed for that revision. The deployment's live database target/role and end-to-end application login, refresh, logout and tenant isolation remain unverified. This follow-up also corrects the PWA component's display-mode event subscriptions so its focus, visibility and media-query rechecks actually run. The incident status is **diagnosed; PWA state correction and listener repair committed; Neon schema and runtime ACL/RLS metadata verified; code CI passed for the preceding functional revision; deployment authentication acceptance outstanding**.
