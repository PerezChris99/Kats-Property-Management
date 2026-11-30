# KATS — client presentation and operational readiness audit

**Scope:** Single private Kats Properties operational system, **not SaaS**.
**Review date:** 2026-11-30. **Review branch:** `perez` PR #71.
**Important:** Code verification and a local synthetic presentation are not a live
Vercel/Hostwares acceptance test or a completed business launch. Do not use
real people, bank details, tenant documents or funds for client demo.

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
| PostgreSQL | Alembic migrations `0001...` through current head `0038_rent_advances`, FORCE RLS policies, restricted runtime role design; synthetic 31-account seed and CI PostgreSQL setup | **Neon `katsproperty` still has zero `public` tables at last live read.** Run protected migration and seed with DB-owner credentials and grant a restricted runtime DB role |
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

- **Local**: use the existing documented Docker-free PostgreSQL demo setup.
  It carries 31 *fictional* accounts and realistic buildings, leases, invoices,
  payments and repairs. The published CI harness checks login, scoped charts,
  API readiness and real browser responsiveness.
- **Web**: first provision the approved Vercel account, run the guarded
  `ops/setup_neon_demo.py` migration/seed from an owner-controlled environment,
  assign non-owner runtime credentials, configure encrypted app secrets and
  verify `/readyz`, login/roles, PWA and notifications on the HTTPS URL.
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
