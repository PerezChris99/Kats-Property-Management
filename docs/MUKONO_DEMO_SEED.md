# KATS — Mukono District demo database

## Purpose and safety boundary

This is a synthetic acceptance dataset for the dedicated Neon branch named
\`mukono-demo\` in project \`katsproperty-demo\`. It is not customer data, not
a live property register, and not a production backup. Names, contact values,
property names, rooms, leases, payments and expenses are generated solely for
testing. Phone fields use a DEMO marker and email addresses use the reserved
.invalid suffix.

The seeder refuses any database other than the exact project, branch, hostname
and database name. It also refuses a non-empty operational database, a
production environment, non-verified TLS, or enabled MTN MoMo, Airtel Money or
EFRIS flags. Re-running it does not reset passwords or overwrite a complete
existing dataset.

## Dataset

The intended seeded counts are:

| Record type | Count |
| --- | ---: |
| Staff demo logins | 5 |
| Enabled tenant demo logins | 10 (tenant001–tenant010) |
| Properties | 10 |
| Rooms | 120 |
| Occupied / vacant rooms | 100 / 20 |
| Linked tenant profiles and active leases | 100 / 100 |
| Monthly rent invoices | 200 |
| Payment records | Deterministic based on invoice state |
| Maintenance requests | 25 |
| Expenses | 20 |
| Routine inspections | 10 |

Properties are located in Mukono District administrative areas:

- Mukono Central Division and Goma Division / Seeta corridor
- Seeta-Namuganga, Nakisunga, Nama and Kyampisi
- Kasawo, Nagojje and Ntunda
- Katosi Town Council

All property addresses end with Mukono District, Uganda. Rent is represented
in whole UGX. The synthetic bands distinguish single rooms, self-contained
units, one-bedroom and two-bedroom rooms, and are illustrative rather than
a statement of the actual rent for any property. Recent Mukono/Jinja Road
guides report indicative monthly rents around UGX 350,000 for studios,
UGX 500,000 for one-bedroom units and UGX 750,000 for two-bedroom units;
a Stanbic Properties market baseline separately reports Mukono Municipality
medians of UGX 500,000 for two-bedroom and UGX 600,000 for three-bedroom
apartments. Local rents vary by building, furnishing, condition and exact
location.

## Verified migration rebuild — 7 December 2026

The original manually stamped database was preserved as `mukono-demo-manual-stamp-archive` (`br-fancy-field-bcowfi2x`). The canonical `mukono-demo` is now a clean child of Neon `main`, branch ID `br-aged-art-bc5duvy4`, with direct endpoint `ep-lucky-wildflower-bc3vozmv.c-16.us-east-1.aws.neon.tech` and pooled endpoint `ep-lucky-wildflower-bc3vozmv-pooler.c-16.us-east-1.aws.neon.tech`.

The repository's actual Flask-Migrate/Alembic runner executed the complete chain from `0001_initial` through `0039_query_path_indexes` against that empty branch using the database owner login and `sslmode=verify-full`. The runner then reported `0039_query_path_indexes (head)`. Independent checks confirmed 59 public tables, 225 indexes, 25 non-internal triggers, 7 application functions, 11 forced-RLS tables and 12 policies. Route permission seeding created 136 route grants. The synthetic Mukono dataset has not yet been seeded; no tenant or financial records are present.

The official setup script now supports a deliberate direct operator run using `KATS_MUKONO_OPERATOR_RUN=1`, while retaining the protected GitHub Actions route. It remains pinned to the exact project, branch ID, database, direct owner endpoint, pooled runtime endpoint, verified TLS and disabled live financial providers.

## Run once on the isolated branch

1. In Neon, select project \`katsproperty-demo\`, branch \`mukono-demo\`,
   database \`katsproperty\`. Do not select the main/default branch.
2. In the Neon console, obtain a connection string for the database owner.
   Use certificate verification: \`sslmode=verify-full\`. Do not paste that
   connection string into source control, this chat, or the public repository.
3. Run the following from a protected local operator shell. Substitute the
   owner connection string locally; never put it in a committed file.

\`\`\`bash
export APP_ENV=staging
export KATS_MUKONO_DEMO_SEED=1
export KATS_MUKONO_NEON_PROJECT_ID=little-mountain-04838983
export KATS_MUKONO_NEON_BRANCH_ID=br-aged-art-bc5duvy4
export KATS_MUKONO_LANDLORD_PASSWORD='katslandlord@2026xx'
export KATS_MUKONO_STAFF_PASSWORD='SET_A_PRIVATE_16_PLUS_CHARACTER_STAFF_PASSWORD'
export KATS_MUKONO_TENANT_PASSWORD='katstenant@2026xx'
export DATABASE_URL='postgresql+psycopg://OWNER:SECRET@APPROVED_NEON_HOST/katsproperty?sslmode=verify-full'
export MTN_MOMO_ENABLED=false
export AIRTEL_MONEY_ENABLED=false
export EFRIS_ENABLED=false

# Migrations must run with the owner/migration credential, not the web role.
cd backend
python -m flask --app wsgi db upgrade
python -m flask --app wsgi seed-permissions
cd ..
python ops/seed_mukono_demo.py
\`\`\`

All 105 synthetic identities are retained: five staff and 100 linked tenant profiles. Only 15 are enabled for sign-in (five staff and tenant001–tenant010); tenant011–tenant100 are disabled so their lease, payment and audit history remains intact. The public picker exposes one landlord and ten enabled tenant logins. Seed using separate landlord, staff and tenant passwords via `KATS_MUKONO_LANDLORD_PASSWORD`, `KATS_MUKONO_STAFF_PASSWORD` and `KATS_MUKONO_TENANT_PASSWORD`. The landlord and tenant passwords shown above are the public synthetic preview passwords; keep the staff password private. The normal `/auth/login` route verifies each Argon2id hash and issues the protected JWT/CSRF session. Never reuse demo passwords for real accounts.

The script writes the 15 enabled sign-in identities to
`.local/mukono-demo-credentials.txt`. The file is excluded by the repository
`.gitignore` and is created with owner-only read/write permissions. It
includes role-specific synthetic passwords for enabled demo identities. Existing
accounts are not reset on rerun; use the recovery process if the credential
sheet is lost.

## Provision through GitHub Actions

For an operator-run provisioning path without putting the Neon URL in a local
file or Git, configure the repository's GitHub Environment:

1. Open **Settings → Environments** and create an environment named
   `mukono-demo`.
2. Add an environment secret named `KATS_MUKONO_DATABASE_URL`. Its value must
   be the connection string for the `katsproperty` database on the exact
   `mukono-demo` branch, using `sslmode=verify-full`. Do not use the archived
   default branch or the eventual Vercel runtime role.
3. After this PR is merged to `main`, open **Actions → Provision Mukono demo
   database → Run workflow** and enter `MUKONO-DEMO-BRANCH` in the confirmation
   field. The workflow runs Alembic migrations, seeds role permissions, writes
   the 105-identity dataset (15 enabled logins), then checks tenant links and ledger balance.
4. Confirm the workflow summary reports `verified: true` before connecting a
   Vercel runtime role.

The workflow intentionally does not run on every push and does not deploy
anything. It is pinned to this dedicated Neon branch and is safe to rerun only
when the existing full Mukono seed is present; it refuses partial or unrelated
datasets.

## Demo account identities

| Role | Login |
| --- | --- |
| OWNER | \`owner@demo.mukono.kats.invalid\` |
| SUPER_ADMIN | \`superadmin@demo.mukono.kats.invalid\` |
| MANAGER | \`manager@demo.mukono.kats.invalid\` |
| ACCOUNTANT | \`accountant@demo.mukono.kats.invalid\` |
| CARETAKER | \`caretaker@demo.mukono.kats.invalid\` |
| TENANT | \`tenant001@demo.mukono.kats.invalid\` through \`tenant010@demo.mukono.kats.invalid\` |

Open `/login`, search for an enabled public demo account, and select it. The email and matching landlord or tenant preview password are filled into the ordinary sign-in form. Every account stores its own Argon2id hash of the explicitly public test
password in PostgreSQL. The public sign-in picker exposes one landlord and ten enabled tenant choices. The five staff identities remain available for role acceptance testing but are not public picker choices. Disabled tenant011–tenant100 cannot sign in, but their tenant profiles and linked business records remain in the demo dataset. The seeded accounts are test-only and must never be used
for real occupants or staff.

The seeder also creates the route Permission and RolePermission registry.
Production remains invitation-only: \`PUBLIC_REGISTRATION_ENABLED=false\`.
Do not enable public registration to create tenants.

## Connect the web app

Vercel project creation is a separate account action. Use a Pro/Enterprise
commercial team with project-creation permission; Hobby is personal and
non-commercial only. Once the account is on an appropriate plan:

- Import \`PerezChris99/Kats-Property-Management\`.
- Set Root Directory to repository root, not \`frontend/\` or \`backend/\`.
- Set Framework Preset to Services.
- Preserve the service roots in root \`vercel.json\`: Vite in \`frontend/\`,
  Flask in \`backend/\`, same-origin \`/api/*\` routing.
- Set production/preview environment variables in the encrypted Vercel
  project settings, not in source files.
- Set \`DATABASE_URL\` to a separate restricted \`kats_runtime\` role on this
  branch. Never run the web app with the database owner. The runtime account
  must not be superuser, must not have BYPASSRLS, and must not own the tables.
- Set `VITE_KATS_PUBLIC_DEMO=true` only when the public synthetic account picker should be visible. It exposes one landlord and ten enabled tenant accounts; demo passwords are intentionally public and must never be reused for real accounts.
- For Vercel runtime use a Neon pooler URL when enabled, with
  \`DB_POOL_SIZE=1\`, \`DB_MAX_OVERFLOW=0\`, and a constrained connection budget.
- Set distinct random \`SECRET_KEY\` and \`JWT_SECRET_KEY\`; \`COOKIE_SECURE=true\`; exact HTTPS
  \`CORS_ORIGINS\` / \`TRUSTED_HOSTS\`; \`PUBLIC_REGISTRATION_ENABLED=false\`;
  \`RATELIMIT_STORAGE_URI=katsdb://\`; \`KATS_TASK_MODE=inline\`.
- Keep payment and fiscal integrations disabled until separately onboarded.
  SMTP, private object storage and scanning are also separate integrations.

The seeded login accounts can be used after the Vercel app is connected to
this branch and the deployment reports ready. A successful migration or
GitHub build alone does not prove that the deployed app can reach PostgreSQL.

## Authentication, authorization and PWA

The app uses Argon2id password hashing, HttpOnly JWT cookies, CSRF protection,
revocable refresh sessions and a database-backed route
Permission/RolePermission registry. The seeder installs the route grants for
the current route decorators without overwriting existing grants. Test each
role separately and confirm tenants cannot read or mutate another tenant's
records.

The PWA manifest, standalone display mode, icon set and service worker already
exist. The desktop install notice now appears on fresh visits unless the app
is detected as installed; closing it only hides it for the current visit.
The native installation prompt is displayed only after the visitor clicks
Install, because browsers require a user gesture. Chrome/Edge use the native
prompt when available; other desktop browsers get installation instructions.
Private API responses are not cached by the service worker.

## Before handing it to the client

- Verify the isolated Neon branch has schema head and the expected row counts.
- Use the app's release preflight against a restricted runtime database role.
- Test one login from every role, logout/session revocation and cross-tenant
  denial.
- Verify rent totals, invoice/payment state and ledger consistency.
- Test the actual desktop install prompt on Chrome or Edge over HTTPS, plus
  standalone launch and update behavior.
- Do not import real tenant details, banking data, URA receipts or mobile-money
  transactions into the synthetic dataset.
