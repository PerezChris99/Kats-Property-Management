# KATS Mukono database readiness audit

**Audit date:** 7 December 2026  
**Project:** `katsproperty-demo` (`little-mountain-04838983`)  
**Branch:** `mukono-demo` (`br-aged-art-bc5duvy4`)  
**Database:** `katsproperty`  
**Scope:** read-only inspection of the isolated synthetic review database

## Executive result

The database and synthetic fixture are present. The schema is at Alembic revision `0039_query_path_indexes`, the required query indexes are installed, and the general ledger balances.

**The application runtime role is not ready.** `kats_runtime` exists and has the expected restricted role flags, but read-only catalog checks show that it has no SELECT, INSERT, UPDATE or DELETE privilege on any of the 59 public tables. No default privileges are configured for the actual table owner, `katsproperty_owner`. If the hosted application uses this runtime role, sign-in and workspace data access will fail when the API queries application tables.

No data, passwords, database objects, grants or settings were changed during this audit.

## Confirmed database state

| Check | Observed result |
| --- | --- |
| Neon project and branch | Present; branch state `ready` |
| PostgreSQL | 17.12 |
| Alembic migration head | `0039_query_path_indexes` |
| Public base tables | 59 |
| Expected query indexes | 31 of 31 present |
| `pg_trgm` extension | Installed |
| Tables with RLS enabled and forced | 11 |
| Policies in `pg_policies` | 12 |
| Public sequences | 0 |
| Logical branch size | About 37.2 MiB |
| Neon project logical branch limit | 1 GiB |

### Synthetic fixture integrity

| Data | Observed count |
| --- | ---: |
| Synthetic users | 105 |
| Non-demo users | 0 |
| Active users | 105 |
| Organizations | 1 |
| Properties | 10 |
| Buildings | 10 |
| Floors | 30 |
| Rooms | 120 |
| Tenants | 100 |
| Active leases | 100 |
| Invoices / invoice lines | 200 / 200 |
| Reconciled payments | 143 |
| Maintenance requests | 25 |
| Expenses | 20 |
| Inspections | 10 |
| Caretaker assignments | 120 |
| General-ledger events / lines | 359 / 718 |

The inspected general ledger totals were UGX 106,348,494 debit and UGX 106,348,494 credit. The totals balance. These are synthetic Mukono review records, not live customer data.

## Runtime-role findings

The `kats_runtime` role currently has:

- `LOGIN` enabled.
- `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOINHERIT`, `NOREPLICATION` and `NOBYPASSRLS`.
- Database `CONNECT` and `public` schema `USAGE`.
- No memberships that would allow it to inherit another role or switch into one.

However, direct privilege checks against every public base table returned:

| Privilege | Tables with privilege | Tables checked |
| --- | ---: | ---: |
| SELECT | 0 | 59 |
| INSERT | 0 | 59 |
| UPDATE | 0 | 59 |
| DELETE | 0 | 59 |

There are no public sequences in this schema at audit time. The default-privilege catalog contains no entry for grantor `katsproperty_owner` in schema `public`; future tables created by that owner would not automatically receive runtime grants.

The application login verifier cannot be considered passed. The database inspection connection is pinned to Neon role `owner`; it cannot switch to `kats_runtime`, so this audit intentionally does not claim a live runtime-password/TLS login test. A successful database catalog query through the owner connection is not proof that the application runtime credential works.

## Why the app is blocked

The repository's runtime configuration expects the hosted API to use `kats_runtime`. That account can connect to the database and resolve the public schema, but it cannot query `users`, `properties`, `rooms`, `invoices`, or the other application tables. Authentication itself requires access to the `users` table, so the role's missing table grants are sufficient to block normal sign-in when this role is used by the API.

## Approved remediation path

The existing protected workflow, `.github/workflows/provision-mukono-demo.yml`, is manual-only by design. It targets this exact isolated Neon project and branch, and uses the protected GitHub Environment `mukono-demo`.

Before dispatch, the environment must contain:

- `KATS_MUKONO_DATABASE_URL`: direct migration-owner URL for `katsproperty_owner`, on the approved direct endpoint, with `sslmode=verify-full`.
- `KATS_MUKONO_RUNTIME_DATABASE_URL`: pooled `kats_runtime` URL for the approved pooler/database, with `sslmode=verify-full`.
- `KATS_MUKONO_DEMO_PASSWORD`: the synthetic fixture password.

The operator selects branch `perez`, runs **Provision Mukono preview database**, and enters the exact confirmation `MUKONO-DEMO-BRANCH`. The workflow runs `ops/setup_mukono_neon_demo.py` and `ops/verify_mukono_demo.py`. The setup script applies the repository migration chain, validates the dataset, configures table/sequence grants and default privileges as `katsproperty_owner`, authenticates separately as `kats_runtime` over verified TLS, and runs `ops/verify_mukono_logins.py`.

The login acceptance then checks all 105 synthetic password hashes, signs in as the five staff roles plus two separate tenant accounts, confirms the secure cookie session persists, checks owner access to the expected fixture totals, and confirms tenants see only their own invoices and are denied staff routes.

Do not replace the protected setup with ad hoc grants from the Neon MCP `owner` connection. The inspected `owner` login is not the table owner and is not a member of `katsproperty_owner`; the latter owns all 59 application tables. Keep the migration-owner URL out of the web runtime.

## Acceptance criteria before declaring database access ready

- [ ] Protected provisioning workflow succeeds on the intended `perez` branch and target.
- [ ] Runtime table grants exist on all current public tables.
- [ ] Runtime default table and sequence grants are configured for future objects created by `katsproperty_owner`.
- [ ] Runtime connection authenticates as `kats_runtime` over verified TLS.
- [ ] Unscoped runtime reads of every FORCE-RLS table return zero rows.
- [ ] `ops/verify_mukono_logins.py` passes all role, secure-session, owner-data and tenant-isolation checks.
- [ ] The hosted API's actual `DATABASE_URL` is confirmed to be the restricted pooled runtime URL, not the migration-owner URL.

Until these checks pass, do not claim that users can sign in or access all records.


## Follow-up verification after the initial audit

A direct `GRANT` issued through the connected Neon SQL tool returned an empty success result, but a fresh catalog read showed no ACL changes. A second transactional check confirmed that `current_user` remained `owner`, `has_table_privilege('kats_runtime', 'public.users', 'SELECT')` remained false, and the table ACL remained owned only by `katsproperty_owner`. The attempted grants did not persist. Do not treat a successful tool response as a database ACL change without a post-commit catalog verification.

The Neon connection is pinned to the `owner` role and cannot grant or change default privileges for `katsproperty_owner`. The protected provisioning runner is still required because it authenticates with the dedicated migration-owner credential and separately verifies the pooled runtime login.

The connected Vercel integration exposes only the `BlossomingMoon's projects` Hobby team, with no linked projects for this repository. The recorded project ID cannot be resolved in that team, the repository search returns no Vercel project, and deployment listing is forbidden for the recorded project. Therefore the deployed `DATABASE_URL`, frontend demo variables, alias target and current Vercel deployment state are not independently verified in this session. No Vercel deployment was requested or triggered during this audit.

The application readiness probe is being hardened to verify the current PostgreSQL role's safety flags, Alembic schema presence, CRUD access to every public table and sequence privileges. A plain `SELECT 1` is not an adequate readiness test for this app. The protected login verifier is also being expanded to authenticate all 105 seeded accounts, rather than only five staff and two sample tenants.
