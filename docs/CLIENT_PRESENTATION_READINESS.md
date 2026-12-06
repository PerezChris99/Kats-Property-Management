# KATS — client presentation and operational readiness audit

**Scope:** Single private Kats Properties operational system, **not SaaS**.
**Review date:** 2026-12-07. **Review branch:** `perez`; latest shared code baseline is `c30a5c6` (PR #79).
**Important:** Automated CI and synthetic fixture checks are not live HTTPS
acceptance evidence. Client review is performed only through the deployed
Vercel preview. Do not use real people, bank details, tenant documents or funds.


## Live Neon audit — 7 December 2026

- GitHub `perez` and `main` both point to `c30a5c6ba32789b2adf7df0fe09544ee8c3e303b`.
- Neon project `little-mountain-04838983`; database `katsproperty`; isolated branch `mukono-demo` (`br-fancy-field-bcowfi2x`).
- `mukono-demo` contains the manually provisioned schema but no business/demo rows in users, properties, rooms, tenants, leases, invoices or payments.
- All 31 index names required by migration `0039_query_path_indexes` are present. This is structural evidence only, not evidence that Alembic executed.
- The runtime role is a non-owner, non-superuser, non-`BYPASSRLS` login with a 10-connection limit. Password-based connection and deployed Flask authentication have not been tested; do not wire real users to it yet.
- The failed attempt to change the owner-to-runtime role membership was rolled back; the final membership has one row and `ADMIN=true`, `INHERIT=false`, `SET=false`.
- No GitHub Actions run was started. No source files or demo records were changed during the live database audit.

**Migration blocker:** do not trust `0039_query_path_indexes` as an applied migration. Because the existing Alembic version row already says `0039`, an ordinary `flask db upgrade` can no-op. Rebuild/migrate a clean isolated database through the repository's actual Alembic chain, or perform a complete independently reviewed schema reconciliation before any seed or deployment. Never stamp the revision again to bypass this gate.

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
| PostgreSQL | Repository Alembic chain contains revisions `0001`–`0039`; automated PostgreSQL migration/RLS tests exist. A guarded Neon runner `ops/setup_mukono_neon_demo.py` now targets the exact `mukono-demo` child branch and the 105-account synthetic fixture | **Live read on 2026-12-07:** Neon `main` has zero public application tables and no Alembic revision. `mukono-demo` has 59 public tables, 225 indexes, `pg_trgm`, 25 non-internal triggers, 7 application functions, 11 FORCE-RLS tables and 12 policies. It reports `0039_query_path_indexes`, but that revision was manually stamped; the Alembic runner did not execute, so migration provenance is unverified. No demo data is present. A restricted `kats_runtime` login has since been created on this branch with `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOINHERIT` and `NOBYPASSRLS`; its 59-table CRUD grants and no-actor RLS denial were checked under `SET ROLE`. Actual password authentication and Flask connectivity are still unverified. The current Neon administration connection is pinned to `owner`, and the setup/seed scripts still expect `katsproperty_owner`. |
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
  environment, create the non-owner/non-BYPASSRLS pooled runtime role, configure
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
