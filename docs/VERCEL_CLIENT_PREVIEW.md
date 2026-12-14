# KATS deployment — Vercel + Neon

This is the one deployment path for the Kats client-review application.

## How updates go live

- GitHub repository: `PerezChris99/Kats-Property-Management`
- Vercel project root: repository root (`.`)
- Production branch: `main`
- Development branch: `perez`
- `perez` pushes create previews. Merging to `main` triggers the live deployment automatically.
- The root `vercel.json` serves React/Vite and Flask from one Vercel project and one hostname. Do not create a separate frontend-only project.
- There are no GitHub Actions CI or deploy workflows. Vercel's Git integration handles deployment.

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
`mukono-demo` branch.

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
| `VITE_KATS_PUBLIC_DEMO` | `true` only for the fictional demo |
| `VITE_KATS_DEMO_PASSWORD` | Same public demo password already assigned to the synthetic users |

Use `ops/vercel.env.sample` as a reference. Do not copy placeholders as
secret values. Vercel supplies `VERCEL`, `VERCEL_ENV` and `VERCEL_URL`;
do not set them yourself. Optional SMTP settings are only needed to test
email invitations and recovery.

After changing environment variables, redeploy the project.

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
