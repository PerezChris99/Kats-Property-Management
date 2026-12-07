# KATS — client presentation and operational readiness audit

**Scope:** Single private Kats Properties operational system, **not SaaS**.
**Review date:** 2026-12-07. **Review branch:** `perez`; migration and synthetic fixture are verified on the canonical Neon child branch. Runtime grant/TLS and hosted-app acceptance remain in progress.
**Important:** Automated checks and synthetic fixture verification are not live HTTPS acceptance evidence. The client-review target is the single-origin Render Mukono preview; a Vercel pull-request build alone is not proof of a live Flask/Neon login. The Render service has not yet been created. Do not use real people, bank details, tenant documents or funds.


## Live Neon audit — 7 December 2026

- GitHub `perez` carries the corrected runtime-role provisioning path; the next release merge will synchronize it to `main`.
- Neon project `little-mountain-04838983`; database `katsproperty`; isolated branch `mukono-demo` (`br-aged-art-bc5duvy4`); the old manually stamped branch is archived as `mukono-demo-manual-stamp-archive` (`br-fancy-field-bcowfi2x`).
- The old manually stamped schema is preserved in `mukono-demo-manual-stamp-archive` (`br-fancy-field-bcowfi2x`). The canonical `mukono-demo` is the fresh child branch `br-aged-art-bc5duvy4`.
- The real Flask-Migrate/Alembic runner executed revisions `0001_initial` through `0039_query_path_indexes` against the clean branch and reported `0039_query_path_indexes (head)`.
- Independent structural read confirmed 59 public tables, 225 indexes, 25 non-internal triggers, 7 application functions, 11 FORCE-RLS tables and 12 policies. The canonical branch contains the verified synthetic Mukono fixture; only fictional `.invalid` accounts exist.
- `flask seed-permissions` completed on the rebuilt branch and created 136 route permission grants (407 role-permission rows total). The verifier reports 105 users, 10 properties, 30 floors, 120 rooms, 100 tenants, 100 active leases, 200 invoices, 143 reconciled payments, 25 maintenance requests, 20 expenses and 10 inspections; double-entry GL totals balance. `kats_runtime` exists with restricted flags; its table grants and real pooled TLS login remain pending.
- No GitHub Actions workflow was used for this direct migration run.

## GitHub Actions release gates

- `.github/workflows/verify.yml` runs the frontend, backend/PostgreSQL and Windows regression suites on pull requests to `main`; the Windows matrix is intentionally PR-only to control runner minutes.
- `.github/workflows/provision-mukono-demo.yml` is an operator-only workflow with no push or pull-request trigger. Actual migration and demo seeding remain restricted to an explicitly confirmed `workflow_dispatch` in the protected `mukono-demo` environment against the dedicated Neon child branch.
- A green build does not imply the restricted Neon runtime login or hosted preview is deployed; those remain separate acceptance gates.

## Cross-check summary

| Area | Source and executable proof | What is still outside the code |
| --- | --- | --- |
| Owner, manager, accountant and tenant sessions | Flask role decorators, JWT cookie/CSRF/session revocation, `backend/tests/test_workflows.py`, `backend/tests/test_api_authorization_surface.py` | Client-approved accounts, privileged MFA enrollment and actual-device signoff |
| Portfolio and tenancy lifecycle | Properties/buildings/floors/rooms, leases, deposits, rent proration, inspections and room history; transactional PostgreSQL tests | Approved actual property inventory, opening balances and client review |
| Rent and finance | Invoices, manual cash/bank proof, maker-checker approval, credit/reversal, receipt journaling, bank reconciliation, GL and analytics; PostgreSQL CI | Actual bank mandates/statement reconciliation, authorized MTN/Airtel rails, URA applicability/EFRIS |
| Tenant and caretaker services | Restricted dashboards, work-order assignments, tenant-linked maintenance, disputes and privacy requests; browser and API tests | Client/operator hands-on workflow walkthrough, private file storage/scanner if testing attachments |
| Invitations and recovery | Owner-only invitations, expiring one-use tokens, SMTP validation, password reset with session revocation | Verified SMTP sender and live delivery tests |
| Notifications | Per-account inbox/read state; authenticated lightweight unread count; role-scoped event fanout for incoming access, maintenance, assigned repairs, invoices, payments, expenses, privacy and disputes; no cross-tenant payload | Browser/OS background push, SMS/email alerts and device permissions need external integrations and platform acceptance |
| Notification sounds | Original Web Audio chime in workspace header for all authenticated roles; opt-in enable/mute; visual badge; new unread only and never on history load | Browsers can prevent autoplay; users must interact to enable sound. No sound if browser tab/app closed without push |
| PWA | Manifest, install icons, production SW, offline shell, no private API cache, release update control, Chromium built-worker/installability/offline reconnect test | Physical Android and iOS device installation/test record; HTTPS deployment |
| First paint | Removed the full-screen static marketing page that flashed over every route; a thin accessible progress strip is removed in React's first layout commit. Frontend build and browser/API CI pass on `perez` | Verify the deployed URL on cold cache and a slow mobile connection after an approved hosting deployment |
| PostgreSQL | Complete repository Alembic chain `0001`–`0039` executed on a clean Neon child branch; route permissions seeded | **Verified 2026-12-07:** canonical `mukono-demo` is `br-aged-art-bc5duvy4`; the manually stamped original is archived under `mukono-demo-manual-stamp-archive`. The actual migration runner executed and reached head `0039_query_path_indexes`. Independent inspection confirmed 59 tables, 225 indexes, 25 triggers, 7 application functions, 11 FORCE-RLS tables and 12 policies. Route permission seeding created 136 grants. Mukono synthetic business data is seeded and verified. Runtime grants and authenticated app login still require operator acceptance. |
| Redis-free deployment | `katsdb://` shared database rate limits, `KATS_TASK_MODE=inline`, protected `run-scheduled` CLI, `compose.hostwares.pg.yml` | Schedule recurring jobs using approved host cron; monitor job failures and clean expired rate-limit buckets |
| External web presentation | Repo-root Vercel full-stack service config; read-only `ops/verify_vercel_preview.py` | Vercel project/account with permitted commercial use, secure settings, actual HTTPS URL and live acceptance evidence |
| Hostwares future production | Existing audited legacy Compose plus Redis-free PostgreSQL Compose, proxy trust, backups and preflight docs | TLS/ingress details, DB recovery, restored backups, monitoring and signed client acceptance |

## Notification lifecycle and sound acceptance

1. An authorized backend business transition inserts its **business change and
   per-recipient in-app notification in the same database transaction**. It
   includes a deterministic dedupe key, limited role recipients, an audit event
   and PostgreSQL FORCE RLS restoration after the service-only insert.
2. Every authenticated workspace shows an unread bell; a lightweight
   `GET /api/v1/notifications/summary` request polls every 30 seconds while
   visible/online. It returns only that user's count and latest event metadata
   (not other people's messages). Marking an item read refreshes the badge.
3. Sounds are **off until the person activates them with a click**. That
   click unlocks an original low-volume two-tone chime; later genuinely new
   unread messages can ring while the web app stays open and visible.
   Browser settings/silent mode may prevent audio. History, initial sign-in,
   reload and marking earlier messages read do not trigger extra sound.
4. The notification list remains scoped to the signed-in account. Role-targeted
   messages have generic bodies; sensitive operational data stays in the
   authorized underlying record. No browser cache stores notification bodies.
5. This does **not** claim mobile push notifications while the app is closed.
   That requires tested Web Push/FCM/APNs subscriptions, notification permission,
   a dedicated push delivery adapter and explicit opt-in (plus mobile policies).

## How to run the client presentation safely

- **Client review**: use only the deployed Vercel `perez` preview URL. After
  the remote Neon provisioning job and Vercel Preview environment are configured,
  the owner and client review sign-in, role dashboards, rent, invoices,
  maintenance, notifications and PWA behaviour in a real browser. Do not use
  localhost, Docker or a local database for this acceptance process.
- **Web**: first provision an approved commercial hosting project, run the
  guarded `ops/setup_mukono_neon_demo.py` migration/seed from an owner-controlled
  environment, verify the non-owner/non-BYPASSRLS pooled runtime role and its table grants, configure
  encrypted app secrets and verify `/readyz`, login/roles, PWA and notifications
  on the HTTPS URL. GitHub's Vercel bot confirms the `kats_property_management`
  project and PR preview exist, but the connected Vercel API session cannot
  inspect the project's environment variables. The Hobby commercial-use gate
  remains unresolved.
  `docs/VERCEL_CLIENT_PREVIEW.md` is the exact runbook.
- **Hostwares later, Redis-free option**: select `compose.hostwares.pg.yml`,
  not `compose.hostwares.yml` (legacy Celery/Redis design). Set the approved
  trusted-edge CIDR. Run `flask --app wsgi db upgrade` / `seed-permissions`
  separately and use `flask --app wsgi run-scheduled <allowlisted-job>`
  through a **single protected external scheduler**. Do not pretend a
  Vercel request handler can run persistent cron jobs.
- Show the owner inbox receiving a fictional access request and a tenant-created
  maintenance request. Show tenant maintenance updates, invoice creation and
  record review; test the sound toggle and visibly changing unread count.
  Never submit payment or fiscal provider requests to real rails.

## Release blockers are not all third-party integrations

The following require **human/operator verification, not more fictional code**:
the live database migration/role setup, actual deployed HTTPS behaviour,
physical-device PWA installation, owner/tenant end-to-end acceptance,
real opening balances, test inbox delivery, finance/URA mandate decisions,
backup restore evidence and a signed business go-live checklist.

The source cannot correctly be called `100% production ready` until these
are verified. Treat a fully passing CI suite as **code-level readiness** and
use `docs/GO_LIVE_CHECKLIST.md` for independent deployment signoff.
