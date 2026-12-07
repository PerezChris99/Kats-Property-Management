# Kats client-review status

This is a small-business client-review deployment, not an enterprise release
pipeline. The active deployment instructions are in
[VERCEL_CLIENT_PREVIEW.md](VERCEL_CLIENT_PREVIEW.md).

## One deployment path

- Vercel serves the React frontend and Flask API from the repository-root
  `vercel.json`.
- `perez` is the development/preview branch; `main` is the live deployment
  branch.
- Pushes to GitHub are deployed by Vercel Git integration. There are no
  GitHub Actions CI or deployment workflows.
- The intended hostname is
  `https://katspropertymanagement.vercel.app`. The code allowlist and
  environment sample use this exact HTTPS origin.

## Database

- Neon project: `little-mountain-04838983`.
- Database: `katsproperty`.
- Branch: `mukono-demo` (`br-aged-art-bc5duvy4`).
- Synthetic fixture: 105 users, 10 properties, 100 tenants, 100 leases,
  200 invoices and 143 payments.
- `kats_runtime` remains a restricted role with `NOBYPASSRLS`. Its
  table-level CRUD grants have **not yet been verified**; the current audit
  still reports 0 of 59 application tables with complete CRUD privileges.
  The application must use a restricted runtime connection, never the
  database-owner connection.

## Demo boundaries

- Keep the existing fictional records; deployment must not reseed or reset
  the database.
- Keep MTN MoMo, Airtel Money and EFRIS disabled.
- Recurring jobs and outbound email require separate services and are not
  included in this simple deployment.
- A successful Vercel build does not by itself prove database login or
  user-level acceptance. Verify `/readyz`, then test staff and tenant
  accounts on the deployed domain before handing it to the client.

## Remaining external setup

The connected Vercel integration cannot currently see the existing Kats
project, so the domain assignment and encrypted environment variables cannot
be inspected or changed through this connection. Add
`katspropertymanagement.vercel.app` to the existing project's **Settings →
Domains**, confirm the Production environment variables, and redeploy.
