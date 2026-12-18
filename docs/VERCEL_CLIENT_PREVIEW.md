# KATS deployment — Vercel + Neon

This is the one deployment path for the Kats client-review application.

## How updates go live

- GitHub repository: `PerezChris99/Kats-Property-Management`
- Vercel project root: repository root (`.`)
- Production branch: `main`
- Development branch: `perez`
- `perez` pushes create previews. Merging to `main` triggers the live deployment automatically.
- The root `vercel.json` serves React/Vite and Flask from one Vercel project and one hostname. Do not create a separate frontend-only project.
- GitHub Actions runs frontend and backend quality checks on pull requests. Vercel's Git integration handles preview and production deployment; there is no separate deployment workflow.

## Domain

Use this exact hostname:

`https://katspropertymanagement.vercel.app`

In the existing Vercel project, open **Settings → Domains** and add
`katspropertymanagement.vercel.app`. Set it as the production domain.
All Flask responses (API endpoints, `/healthz` and `/readyz`) return wildcard
CORS access for any browser origin, without credentialed cross-origin cookies.
The React application itself remains directly accessible at the public HTTPS
hostname from any network; normal page navigation does not require CORS.
Authenticated browser sessions remain cookie-based, same-origin and CSRF-protected.
An external website can make unauthenticated cross-origin requests, but cannot
reuse a KATS login session through wildcard CORS. Do not switch on
`Access-Control-Allow-Credentials` for arbitrary origins. `CORS_ORIGINS` and
`TRUSTED_HOSTS` remain explicit host-validation settings, not CORS allowlists.

The frontend transport intentionally calls relative `/api/v1/` paths with
`credentials: "same-origin"`. This keeps the shipped UI and API on the canonical
KATS hostname. CORS does not make a separately hosted copy of the frontend
automatically call the KATS API, does not provide third-party cookie sessions,
and does not permit iframe embedding (`X-Frame-Options: DENY` and
`frame-ancestors 'none'` remain enabled). The Vercel response configuration applies `X-Frame-Options: DENY` and
`Content-Security-Policy: frame-ancestors 'none'; object-src 'none'; base-uri 'self'`
to prevent untrusted framing while allowing ordinary top-level navigation.
The root URL `/` has a separate exact header rule because the catch-all matcher
did not cover the literal homepage response in production.
A separately hosted authenticated client needs a designed token-based
integration, not credentialed wildcard CORS.
See [the incident record and audit](INCIDENT_2026-12-14_CORS_GLOBAL_ACCESS.md).

## Database

The app uses the isolated Neon database `katsproperty` on the
`mukono-demo` branch (Neon branch ID `br-aged-art-bc5duvy4`). The database
includes the query/index work from migration `0039_query_path_indexes`
and must be provisioned through the current Alembic migration head.

- Vercel `DATABASE_URL`: pooled connection as the restricted `kats_runtime` role, with `sslmode=verify-full`.
- The direct owner/migration connection is never installed in the Vercel app.
- Deployment does not recreate, reseed or reset database records.
- The existing demo data is fictional and must stay separate from real client data.

## Vercel environment variables

Set these in the Vercel project's **Production** environment. Use encrypted
values for secrets.

| Variable | Value |
| --- | --- |
| `APP_ENV` | `production` |
| `DATABASE_URL` | Neon pooled `kats_runtime` URL; TLS verification enabled |
| `SECRET_KEY` | New random secret, at least 32 characters |
| `JWT_SECRET_KEY` | Different random secret, at least 32 characters |
| `COOKIE_SECURE` | `true` |
| `CORS_ORIGINS` | `https://katspropertymanagement.vercel.app` |
| `TRUSTED_HOSTS` | `katspropertymanagement.vercel.app` |
| `PUBLIC_APP_URL` | `https://katspropertymanagement.vercel.app` |
| `RATELIMIT_STORAGE_URI` | `katsdb://` |
| `KATS_TASK_MODE` | `inline` |
| `MTN_MOMO_ENABLED` | `false` |
| `AIRTEL_MONEY_ENABLED` | `false` |
| `EFRIS_ENABLED` | `false` |
| `VITE_KATS_PUBLIC_DEMO` | `true` only while the fictional public demo is enabled |
| `VITE_KATS_DEMO_PASSWORD` | Shared synthetic-only password, at least 12 characters; remove before official launch |

Use `ops/vercel.env.sample` as a reference. Do not copy placeholders as
secret values. Vercel supplies `VERCEL`, `VERCEL_ENV` and `VERCEL_URL`;
do not set them yourself. Optional SMTP settings are only needed to test
email invitations and recovery.

After changing environment variables, redeploy the project.



## Isolated Mukono review database provisioning

The Mukono demonstration data is created only by an explicit operator-run process.
It is not part of a Vercel deployment and it must never run against the live
Kats Properties database.

- The operator workflow is implemented in `ops/setup_mukono_neon_demo.py`.
  It pins the approved Neon project and branch, validates the direct migration
  owner URL separately from the pooled runtime URL, and requires explicit
  operator confirmation flags before it changes the demo branch.
- `ops/seed_mukono_demo.py` creates the fictional records only on the approved
  branch `br-aged-art-bc5duvy4`. `ops/verify_mukono_demo.py` checks the expected
  synthetic tenant/property/invoice counts and double-entry ledger totals.
- Use the dedicated `katsproperty_owner` direct TLS connection only for
  Alembic migrations and one-off seed operations. The deployed app must use
  the restricted `kats_runtime` login over the dedicated Neon pooler with
  `sslmode=verify-full`. The runtime role is NOLOGIN-restricted from role
  inheritance/role switching, is not a superuser, and must not have
  `BYPASSRLS`.
- The verification tool checks database role membership, runtime table/sequence
  grants, default privileges and that FORCE-RLS tables return no rows without
  an authenticated actor context.
- Migrations are applied through the current Alembic head. Migration
  `0039_query_path_indexes` adds bounded-search indexes; the required
  PostgreSQL `pg_trgm` extension and trigram indexes must exist before
  accepting production-like load.
- Never copy Neon connection strings, passwords or operator credentials into
  source control, Vite variables, browser code or this document.

The script is an operator utility, not a customer-facing setup wizard. Protect
the database branch and seed credentials independently of the Vercel preview.

## Verify the deployment

Open these URLs on the assigned domain:

- `/healthz` — application process responds.
- `/readyz` — API and database are ready.
- `/login` — sign-in page loads.
- `/app-version.json` — current deployed frontend version.

Then sign in with the fictional demo accounts and check the owner and tenant
views. Payments and fiscal submissions must remain disabled. Do not enter
real tenant details, documents or financial records into this client-review
instance.

## Future code changes

No workflow needs to be manually run. Push changes to `perez`, review the
Vercel preview, then merge to `main`. Vercel automatically builds and deploys
the updated application. Database migrations are only needed when the schema
changes; ordinary code pushes do not run migrations or reseed data.


## Preview environment safety

This isolated review dataset is **fictional** and this configuration is **not a production release**. Never enter real tenant identities, lease documents, payment references or owner financial data in the review environment. The Neon branch is pinned to `br-aged-art-bc5duvy4`; provisioning refuses a different branch or project.

Set the Vercel **Root Directory: repo root** so the root `vercel.json` can route both services. The application is split between the React/Vite frontend and Flask API without creating two independent public hosts.

Vercel Hobby and Pro plans have different deployment, collaboration and scheduled-function capabilities. Confirm the active plan's current limits before relying on recurring Vercel Cron or team-only protection features. Keep the public demo flag and synthetic password confined to the isolated review project; they are not production login credentials. Keep Hostwares production hosting and all production databases, mail credentials and payment-provider accounts separate from this fictional preview.

The current request path rate limiter uses Neon PostgreSQL through `katsdb://`; Redis is not configured in the review sample. The Celery tasks remain available for a separately operated worker/Beat deployment. The scheduled web-runtime path is configured separately in `vercel.json` and must be authenticated with `CRON_SECRET`.

Run the protected preview verification from an operator shell:

```powershell
$env:KATS_PREVIEW_URL = "https://your-preview-host.vercel.app"
python .\ops\verify_vercel_preview.py
```

The verifier checks HTML navigation, application version, health, readiness and security response headers. A preview protected by Vercel SSO must be tested from an authorized browser session; an anonymous redirect to the SSO screen is not a successful application smoke test.
