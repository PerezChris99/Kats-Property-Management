# KATS client review on Vercel — pre-Hostwares sandbox

**Scope:** one private Kats Properties business. This is client user-acceptance testing,
**not** SaaS launch, not a production release, and never a reason to import real
tenant, payment, identity, bank or financial data. Hostwares remains the later
production target. A GitHub build passing is not proof a Vercel URL is working.

## 1. Account and release boundary

As verified on 6 December 2026, GitHub's Vercel bot confirms the project
`kats_property_management` exists (project ID
`prj_sOExykqP2NXg2kRrHCoLNjH9LY6v`) and posts a PR preview at
`https://katspropertymanagement-git-perez-blossomingmoons-projects.vercel.app`.
The connected Vercel API session cannot inspect this project or list its environment variables (the available connected Hobby team has no linked project for this repo). Treat the GitHub preview comment as proof of a
build being created, **not** proof that Flask has a working Neon connection or
that demo login succeeds. Verify the actual deployment and encrypted settings
through the Vercel project owner.

The connected Vercel team is on the **Hobby** plan. Vercel's Hobby terms restrict use to personal/non-commercial projects, so it cannot host this business review. Use an approved commercial Vercel team or another hosting workspace whose owner has authorized the project before exposing the preview to Kats Properties users.

In Vercel, connect the private GitHub repository
`PerezChris99/Kats-Property-Management` under the approved account:

- Intended stable client-review hostname: `https://katspropertymanagement.vercel.app`.
  Attach this exact alias to the existing full-stack Vercel project under
  **Settings → Domains**; do not create a second frontend-only project. Keep
  the actual project name already linked to the repository.
- **Root Directory: repo root** (`.`), NOT `frontend`; the repo-root
  `vercel.json` declares `services.web` at `frontend/` and `services.api`
  at `backend/` with `entrypoint: wsgi:app`. In the Vercel project settings, set
  Framework Preset to **Services**. The root `vercel.json` pins the web service
  to `vite` and the API service to `flask`; keep both pins because the backend
  also contains a Dockerfile for the separate Hostwares deployment.
- Git production branch: `main`. Treat Vercel's `production` *target* as
  a **fictional-data review site** in business terms, not the actual business
  launch. `perez` PRs can produce protected preview builds before merging.
- Retain Vercel's deployment protection for private previews and configure
  approved reviewers using Vercel project controls. Verify reviewer access,
  don't paste bypass cookies or tokens into files or chat. Hostwares rollout
  must use its own release approval.
- Avoid installing a second standalone frontend-only Vercel project: it would
  show a website while silently losing Flask, auth, rent and DB functionality.

Root rewrites route `/api/*`, `/healthz`, `/readyz` to Flask and all other
paths to Vite React. Changes to `main` build the next Vercel release when
Git deployment is enabled; the existing browser/PWA version checker then
detects the new *deployed* build.

## 2. External services required for real-time functional testing

**PostgreSQL**: prepare a NEW, dedicated managed PostgreSQL database, such
as isolated Neon `katsproperty`, with independent backups and TLS
`sslmode=verify-full`. Do not use the live Hostwares database, existing
business records, or the developer's local DB. The backend **must** use a
restricted runtime DB role (not owner/superuser/BYPASSRLS). Run migrations
separately with a migration role before enabling web traffic. For elastic
serverless connections, use the provider's connection pooler and keep
`DB_POOL_SIZE=1`, `DB_MAX_OVERFLOW=0`; set provider connection limits.

**Redis is NOT required for client review.** Use `RATELIMIT_STORAGE_URI=katsdb://`
with migration `0036_postgres_rate_limits`. This registers a shared,
PostgreSQL-backed, atomic fixed-window limiter across Vercel instances.
It fails closed if PostgreSQL/table access fails and hashes keys so no raw
client-IP identifier is stored. Never substitute `memory://` on a public,
multi-instance site. Periodically prune expired counters with an authorized
database maintenance job.

**Background work**: set `KATS_TASK_MODE=inline` for the isolated demo.
Request-triggered operations dispatch synchronously without a Redis broker.
**Timed tasks are NOT automatic** on Vercel Functions: monthly rent generation,
lease reminders, retention pruning and preventive maintenance still need a
separate explicitly scheduled execution using protected CLI commands. Unless
such a scheduler is configured and verified, exclude these scheduled flows
from client acceptance; never claim an always-on Celery worker exists.
Payment/fiscal integrations must stay disabled in inline mode.

Optional operator-controlled cron (not a Vercel HTTP route) can call
`python -m flask --app wsgi run-scheduled rent-reminders`,
`run-scheduled rent-invoices`, `lease-expiries`,
`preventive-maintenance` or `prune-credentials`, with
`APP_ENV=production` and `KATS_TASK_MODE=inline` under protected
review-only credentials. A PostgreSQL advisory lock prevents concurrent
executions of the same named task; failures must be monitored by the operator.
Also periodically run `python -m flask --app wsgi prune-rate-limits` to remove
expired counter buckets. **Neither command is automatically scheduled by
Vercel.**

**Email & files**: for invitation, recovery and MFA user journeys, configure a
verified **test** SMTP sender. A private document store plus malware scanning
is required to exercise real attachments. If not provisioned, exclude those
operations from acceptance. Disable **MTN MoMo, Airtel Money and EFRIS** and
do not use real funds or tax submissions.

## 3. Database lifecycle (operator controlled)

The current synthetic web-review dataset is the **105-account Mukono fixture**,
not the older 31-account starter fixture. It must live on the dedicated Neon
child branch below. On 7 December 2026, the original manually stamped branch was preserved as `mukono-demo-manual-stamp-archive`. The canonical `mukono-demo` was rebuilt from the empty Neon `main` branch and the actual Alembic chain executed to head `0039_query_path_indexes`. Route permissions were seeded. The 105-account fixture has been committed and independently verified. It contains 105 accounts (five staff and 100 tenants), 10 properties, 30 floors, 120 rooms (100 occupied and 20 vacant), 100 leases, 200 invoices, 143 reconciled payments, 25 maintenance requests, 20 expenses, 10 inspections, and balanced double-entry ledger totals. The `kats_runtime` login now exists with restricted role flags; table/sequence grants and actual TLS authentication remain to be completed by the dedicated migration-owner bootstrap.

| Target | Exact value |
| --- | --- |
| Neon project | `katsproperty-demo` · `little-mountain-04838983` |
| Branch | `mukono-demo` · `br-aged-art-bc5duvy4` (archive: `br-fancy-field-bcowfi2x`) |
| Database | `katsproperty` |
| Migration role | `katsproperty_owner` |
| Direct migration host | `ep-lucky-wildflower-bc3vozmv.c-16.us-east-1.aws.neon.tech` |
| Runtime pooler host | `ep-lucky-wildflower-bc3vozmv-pooler.c-16.us-east-1.aws.neon.tech` |
| Alembic target | `0039_query_path_indexes` (current repository head) |

The helper `ops/setup_mukono_neon_demo.py` applies the complete Alembic
chain, seeds route permissions, runs the guarded Mukono seeder and verifies
the schema head, expected record counts, high-traffic B-tree indexes, `pg_trgm`
substring-search indexes, shared rate-limit storage and forced row-level security.
Migration `0039_query_path_indexes` adds deterministic list-order indexes and
GIN trigram indexes for the application's bounded `ILIKE` search fields. It is pinned to the exact project, branch ID, database, direct owner endpoint and runtime pooler. It supports either the protected GitHub Actions path or a secured one-off operator runner with `KATS_MUKONO_OPERATOR_RUN=1`. Never run it on the public web host, against Neon `main`, or with real/customer data.

### Provision through the isolated operator runner

The 7 December migration rebuild was executed on a temporary operator runner using the repository's own Python dependencies. No GitHub Actions workflow was required. The remaining seed/setup pass uses the same guarded script. The seeder is idempotent for the complete fixture and must not be rerun as a reset.

1. Supply `DATABASE_URL` from the direct `katsproperty_owner` connection on the exact migration host, with `sslmode=verify-full` and a trusted CA certificate. Supply `KATS_MUKONO_RUNTIME_DATABASE_URL` from the exact `kats_runtime` pooled endpoint, also with `sslmode=verify-full`.
2. Supply `APP_ENV=staging`, `KATS_MUKONO_OPERATOR_RUN=1`, `KATS_MUKONO_NEON_SETUP=1`, `KATS_MUKONO_DEMO_SEED=1`, the exact project/branch IDs, a 16+ character `KATS_MUKONO_DEMO_PASSWORD`, `KATS_TASK_MODE=inline`, and all payment/fiscal provider flags set to `false`.
3. From the repository root run `python ops/setup_mukono_neon_demo.py`, then `python ops/verify_mukono_demo.py`. The script refuses any wrong host, branch, database, runtime role, unverified TLS, real-user data or enabled provider.
4. Install only the restricted pooled runtime URL in the Vercel Preview environment after the actual login and RLS tests pass. Never place the owner DSN in Vercel runtime settings.

### Optional protected GitHub Actions path

The `Provision Mukono preview database` workflow remains available as an alternative. Configure the protected `mukono-demo` environment secrets, select `perez`, enter `MUKONO-DEMO-BRANCH`, and verify both job success and the full seed report before using the preview.
The workflow uses a protected GitHub Actions Environment and serializes
provisioning so two seed runs cannot overlap. The credential sheet is written
only to the short-lived hosted runner and is not committed or published as an
artifact. The sign-in page already lists the synthetic emails and shared
password for client review.

### Separate application runtime role

The hosted provisioning runner creates `kats_runtime` after migration and
seeding. It takes the password from the separately stored
`KATS_MUKONO_RUNTIME_DATABASE_URL`, applies table/sequence/default privileges,
forces `NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS`, and
opens a real pooled connection to verify authentication as `kats_runtime`.
It fails the provisioning run if the role is missing any restriction.

For database connectivity alone, the **only Vercel environment variable**
needed is `DATABASE_URL`, set to the same complete pooled `kats_runtime`
URL. The direct migration-owner URL belongs only in the protected GitHub
Environment and must never be used by the application.

Optional SQLAlchemy serverless pool tuning (not credentials) is
`DB_POOL_SIZE=1`, `DB_MAX_OVERFLOW=0`, and `DB_POOL_TIMEOUT=5`.
The runtime uses connection health checks and PostgreSQL statement/lock
timeouts in the backend. This section describes database connectivity only;
it does not claim the remaining application startup configuration has been
completed.

Use the exact same pooled URL stored as the GitHub Environment secret for the
Vercel Preview `DATABASE_URL`. Keep `DB_POOL_SIZE=1` and
`DB_MAX_OVERFLOW=0` for serverless.

### Demo login accounts

The seeder creates 5 staff logins and 100 tenant logins under
`@demo.mukono.kats.invalid`. The frontend has a searchable demo account selector that submits through the normal Flask login endpoint. Staff usernames are `owner`, `superadmin`, `manager`, `accountant` and `caretaker` at `@demo.mukono.kats.invalid`; tenant usernames run from `tenant001@demo.mukono.kats.invalid` through `tenant100@demo.mukono.kats.invalid`. The shared public demo password is `Mukono-Synthetic-Demo-2026!`. Enable it only
for an isolated, protected synthetic review build:

- `VITE_KATS_PUBLIC_DEMO=true`
- `VITE_KATS_DEMO_PASSWORD` set to the same value as
  `KATS_MUKONO_DEMO_PASSWORD`.

The shared demo password is intentionally public and embedded in the browser
bundle. It is suitable only for fictional accounts on an isolated demo branch.
It is **not** an owner/staff production credential. Do not connect these
accounts to real tenant data, real funds, SMTP invitations, payment rails or
fiscal services.

After remote provisioning, configure the restricted runtime URL and preview
build variables in the Vercel project, redeploy the `perez` preview, and verify
login/API/DB access through that live URL. No local application run is part of
this client review. The Hobby commercial-use restriction must be resolved
before business users access the system; the preview is only for a decision
whether Kats Properties proceeds or stops.

## 4. Environment variables

Copy names (not literal placeholder values) from `ops/vercel.env.sample`
into Vercel **encrypted Environment Variables** for the designated review
deployment environment, including:

| Group | Required settings |
| --- | --- |
| Runtime | `APP_ENV=production`, `COOKIE_SECURE=true`, `KATS_PREVIEW_MODE=0`, `PUBLIC_REGISTRATION_ENABLED=false` |
| Host restriction | `CORS_ORIGINS` and `TRUSTED_HOSTS` for the **approved exact HTTPS review origin**; `PUBLIC_APP_URL` for links |
| DB | `DATABASE_URL` with restricted pooled Postgres role, `sslmode=verify-full`, and small connection pool |
| Shared limits and tasks | `RATELIMIT_STORAGE_URI=katsdb://`, `KATS_TASK_MODE=inline`; PostgreSQL migration 0036 |
| Secrets | Distinct high-entropy `SECRET_KEY`, `JWT_SECRET_KEY`, plus valid `MFA_ENCRYPTION_KEY` |
| External payments | All `MTN_MOMO_ENABLED`, `AIRTEL_MONEY_ENABLED`, `EFRIS_ENABLED` **false** |
| Frontend | `VITE_KATS_PUBLIC_DEMO=true` and `VITE_KATS_DEMO_PASSWORD` for the .invalid Mukono demo only |

Vercel automatically injects `VERCEL=1`, `VERCEL_ENV` and `VERCEL_URL`.
Do **not** set those yourself. KATS validates the exact
`*.vercel.app` deployment hostname and adds its HTTPS origin to the existing
explicit allowlist. This permits ephemeral PR URLs without wildcard CORS or
opening Hostwares to arbitrary origin headers. A fake hostname, port, path,
protocol or unrelated host is rejected.

**Important:** A deployment may have its own immutable hostname different
from the project's stable review alias. Only the current Vercel-assigned host
is admitted dynamically. For invitations and links use a stable, approved
review hostname. All API traffic and cookies remain same-origin.

## 5. End-to-end acceptance before handing the link to the client

Wait for Vercel to report **READY** and use the actual preview URL reported
by the Vercel GitHub integration. Keep deployment protection enabled and make
sure the approved reviewer can open the preview. Client acceptance is performed
directly in that deployed HTTPS browser session; do not start the application
or run the acceptance flow on localhost.

The repository includes `ops/verify_vercel_preview.py` as a read-only
deployment verifier for a future protected hosted-runner check. Its existence
does not mean the deployed app has passed. Do not run it from a local developer
machine as part of this client review.

Once the remote Neon provisioning action succeeds and the Vercel Preview
environment has the restricted pooled `DATABASE_URL`, application secrets,
and demo build variables, check the following against the live preview:

- `/readyz` returns a real Flask + PostgreSQL response rather than SPA HTML.
- `/login` deep-link and reload work on desktop and mobile.
- Owner, manager, accountant, caretaker and tenant demo accounts authenticate
  through the normal Flask login endpoint.
- Each role sees only its authorized records; tenant-to-tenant isolation holds.
- Rent/invoice/payment workflows use synthetic data only; payment/fiscal rails
  remain disabled.
- PWA installation, offline shell, reconnection and update handling work in
  the deployed HTTPS origin.

Do not declare the preview ready for client sign-off until the hosted database
provisioning succeeds and these checks have been completed on the live URL.

## 6. Transition to Hostwares

Use `compose.hostwares.yml`, `docs/HOSTWARES_DEPLOYMENT.md` and the
normal Hostwares production preflight. Hostwares gets a **separate**
database, keys, mail configuration, backups and approvals. Hostwares may
retain separately managed Redis/Celery if that deployment later needs it; the
Vercel client review does not.
Never copy a fictional Vercel snapshot into the real Kats Properties ledger.
After Hostwares cutover, retire/restrict the client-review stack, revoke
reviewer accounts and keep an auditable acceptance record. The Vercel site
is a convenience for testing, not evidence of completed live finance,
security, backup or compliance signoff.

## 7. Invitations, recovery and PWA acceptance

The backend already has approved `POST /api/v1/admin/invitations`, resend,
`POST /api/v1/auth/recover` and one-use `POST /api/v1/auth/complete-token`
flows. Owner UI exposes **Invitations** and login exposes **Forgot password**;
links contain bearer tokens in the URL **fragment** and never return them in
admin API responses. `GET /api/v1/admin/invitations/status` now reports
configured/unconfigured SMTP **only to authorized owners**, without credentials.

Set a verified test `SMTP_HOST`, `SMTP_PORT` (465 or 587),
`SMTP_USERNAME`, `SMTP_PASSWORD` and `MAIL_FROM` in encrypted Vercel env
settings; send an invite to an approved *fictional test mailbox*, activate,
reset, resend and prove old tokens/session credentials are invalidated.
An HTTP test proves workflow behavior, **not** that SMTP delivered a message.

The PWA has `manifest.webmanifest` with standalone mode, 192x192 PNG and
512x512 padded maskable PNG icons, production-only service-worker
registration, separate offline fallback, **no private API caching**, and
release-update discovery. Test installation from HTTPS using a real current
Android Chrome / desktop Chromium browser and validate offline screen,
login when reconnected and user-initiated version upgrade. Source-level PWA
checks are not proof of actual installation or push notification support.
