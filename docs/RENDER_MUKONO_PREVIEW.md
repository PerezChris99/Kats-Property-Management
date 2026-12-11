# Mukono client preview on Render

**Purpose:** private operational acceptance for Kats Properties using a fictional Mukono dataset. This is a preview, not production go-live and not a reason to enter real tenant, bank, payment or identity data.

## Hosting layout

One Docker web service builds the React/Vite frontend and runs it beside Flask/Gunicorn behind Nginx. The service uses a single HTTPS origin so JWT cookies remain first-party and CORS is exact-origin. PostgreSQL remains on the isolated Neon child branch:

- Neon project: `little-mountain-04838983`
- Database: `katsproperty`
- Branch: `mukono-demo` (`br-aged-art-bc5duvy4`)
- Migration head: `0040_remove_mfa_columns`
- App database login: `kats_runtime` on the Neon pooled endpoint with `sslmode=verify-full`

The Dockerfile is `deploy/render/Dockerfile`. Connect the private GitHub repository to Render, select the `perez` branch, choose Docker, set the Dockerfile path to `deploy/render/Dockerfile`, Docker context to `.`, and deploy to an approved workspace. The container listens on Render's `PORT` and serves the SPA plus `/api/v1/*`, `/healthz` and `/readyz` through one origin.

## One-time guarded provisioning

The first container start can run the guarded migration/seed/acceptance sequence when `KATS_RUN_MUKONO_PROVISION=1`. Before doing so, supply these encrypted environment values:

- `KATS_MUKONO_OWNER_DATABASE_URL`: dedicated `katsproperty_owner` direct Neon URL, verified TLS.
- `KATS_MUKONO_RUNTIME_DATABASE_URL`: `kats_runtime` pooled Neon URL, verified TLS.
- `KATS_MUKONO_OPERATOR_RUN=1`, `KATS_MUKONO_NEON_SETUP=1`, `KATS_MUKONO_DEMO_SEED=1`.
- `KATS_MUKONO_NEON_PROJECT_ID=little-mountain-04838983` and `KATS_MUKONO_NEON_BRANCH_ID=br-aged-art-bc5duvy4`.
- `KATS_MUKONO_LANDLORD_PASSWORD`, `KATS_MUKONO_STAFF_PASSWORD` and `KATS_MUKONO_TENANT_PASSWORD`, each meeting the 16-character seed requirement. Use the public synthetic landlord and tenant passwords shown in the login picker; keep the staff password private.
- `KATS_TASK_MODE=inline`, `MTN_MOMO_ENABLED=false`, `AIRTEL_MONEY_ENABLED=false`, and `EFRIS_ENABLED=false`.

Set the exact public URL once Render returns the service hostname: `PUBLIC_APP_URL=https://<service>.onrender.com`, `CORS_ORIGINS` to that same HTTPS origin, and `TRUSTED_HOSTS` to the hostname only. Set `COOKIE_SECURE=true`, independent random `SECRET_KEY` and `JWT_SECRET_KEY`, and secure password-only sign-in controls. Use `RATELIMIT_STORAGE_URI=katsdb://`, `KATS_TASK_MODE=inline`, `PUBLIC_REGISTRATION_ENABLED=false`, `DB_POOL_SIZE=1`, `DB_MAX_OVERFLOW=0`, `API_WORKERS=1`, and `DB_CONNECTION_BUDGET=20`.

That startup executes the repository's real Alembic migrations, idempotently seeds only the guarded synthetic dataset, verifies the ledger and row counts, configures the restricted login as the actual application table owner, proves pooled TLS, verifies that unscoped FORCE-RLS reads return no private records, and runs `ops/verify_mukono_logins.py` through Flask's normal password-login endpoint. The latter signs in as the five staff roles and ten enabled tenant accounts; verifies secure cookies; confirms staff can see the seeded portfolio; and confirms each tenant sees only their own lease and invoices while staff routes remain forbidden.

After that deployment succeeds, immediately replace the service environment with a clean runtime-only set: `DATABASE_URL` must contain only the `kats_runtime` pooled URL; remove the owner URL, runtime setup URL, all one-time provisioning switches, branch/project IDs and demo seed password variables. Remove `KATS_RUN_MUKONO_PROVISION` as well. Redeploy and confirm the running app still reports `/readyz` as ready. Do not leave migration-owner credentials in the web-service runtime.

## Seed sign-in

The production login screen contains a searchable selector of 11 public Mukono demo choices (one landlord and ten enabled tenant accounts). Selecting an account fills the email and public test password; submission still uses the regular Flask password-login route.

- Staff: `owner@demo.mukono.kats.invalid`, `superadmin@demo.mukono.kats.invalid`, `manager@demo.mukono.kats.invalid`, `accountant@demo.mukono.kats.invalid`, `caretaker@demo.mukono.kats.invalid`.
- Enabled tenant logins: `tenant001@demo.mukono.kats.invalid` through `tenant010@demo.mukono.kats.invalid`.
- `tenant011` through `tenant100` remain disabled login identities so their linked tenant, lease and financial history is preserved.
- Landlord preview password: `katslandlord@2026xx`.
- Tenant preview password: `katstenant@2026xx`.
- Staff acceptance password is separately configured and must remain private.

All identities and records are fictional. The landlord and tenant passwords are intentionally public for synthetic preview testing and must never be reused for real accounts. The staff password is not public. Do not enable public registration or connect live payments / EFRIS.

## Verified database fixture

The canonical branch has been independently verified after genuine Alembic execution: 59 public tables, 225 indexes, 25 non-internal triggers, 12 RLS policies, 11 FORCE-RLS tables, and the Alembic head `0040_remove_mfa_columns`. The synthetic data verifier previously passed with 105 user identities (15 enabled logins), 10 properties, 10 buildings, 30 floors, 120 rooms, 100 tenants, 100 active leases, 200 invoices, 143 reconciled payments, 25 maintenance requests, 20 expenses and 10 inspections. Canonical GL debit and credit totals balance at UGX 106,348,494.

## Preview limitations

Render's free web-service plan is suitable only for intermittent client review: free services spin down after 15 minutes without traffic and take roughly a minute to wake on the next request. Local filesystem changes are ephemeral. The Neon branch is the persistent data store; no files or uploads should be treated as durable in this preview. See the provider's current [first-deploy guide](https://render.com/docs/your-first-deploy) and [FAQ](https://render.com/docs/faq).

This preview does not prove production availability, backups/restore, email delivery, device push, real financial provider readiness or physical Android/iOS acceptance. Payment rails and URA EFRIS remain disabled.
