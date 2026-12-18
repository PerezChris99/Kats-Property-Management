# QuickBooks Online integration

KATS exports accounting events one-way to one or more connected QuickBooks Online company files. KATS remains the operational source of truth. The integration does not import edits back from QuickBooks.

## Environment configuration

Set these on the Flask API and trusted Celery worker. Never put Intuit client secrets, Fernet keys, or OAuth tokens in Vite variables or browser code.

| Variable | Purpose |
|---|---|
| `QUICKBOOKS_CLIENT_ID` | Intuit app client ID |
| `QUICKBOOKS_CLIENT_SECRET` | Intuit app client secret |
| `QUICKBOOKS_REDIRECT_URI` | Exact registered HTTPS callback, `/api/v1/quickbooks/callback` |
| `QUICKBOOKS_TOKEN_ENCRYPTION_KEY` | Fernet key generated with Python `Fernet.generate_key()` |
| `QUICKBOOKS_ENV` | `sandbox` or `production` |
| `QUICKBOOKS_CURRENCY_CODE` | Three-letter QBO home currency; sync verifies it with QBO Preferences |
| `QUICKBOOKS_DEPOSIT_ACCOUNT_ID` | QBO bank/clearing account used for tenant payments |
| `QUICKBOOKS_EXPENSE_BANK_ACCOUNT_ID` | QBO payment account used for landlord expenses |
| `QUICKBOOKS_EXPENSE_ACCOUNT_ID_DEFAULT` | Fallback QBO expense account |
| `QUICKBOOKS_ITEM_ID_RENT`, `..._WATER`, etc. | QBO Product/Service Item IDs for each invoice charge type |

Each enabled invoice charge type requires a matching `QUICKBOOKS_ITEM_ID_<CHARGE_TYPE>`. Approved expenses can use a category-specific `QUICKBOOKS_EXPENSE_ACCOUNT_ID_<CATEGORY>` mapping, falling back to the default expense account.

## Workflow

1. An owner authorizes an Intuit app using OAuth 2.0 with the Accounting scope. OAuth state is single-use and expires after ten minutes.
2. Access and refresh tokens are encrypted with Fernet at rest. Refresh responses replace both stored tokens; Intuit periodically rotates refresh tokens.
3. New issued invoices, reconciled payments and approved landlord expenses are added to a transactional outbox. Pending or failed payment submissions and unapproved expenses are excluded.
4. The scheduled Celery worker uses stable QBO request IDs and a source-to-QBO object map to make retries idempotent.
5. Missing chart/item mappings, currency mismatches, and revoked access are marked as blocked or requiring reauthorization. A queue record is never represented as a completed sync until QBO returns an object ID.

## Required external setup and limitations

- Register the production and sandbox redirect URIs with Intuit.
- Create a sandbox company and map every product/service item, deposit account, expense payment account, and expense account.
- Ensure the QBO company home currency matches the configured KATS currency. This is explicitly verified before writes; the system does not assume a Uganda Shilling setup.
- Configure an external Redis-backed Celery worker and scheduler. Vercel's web runtime does not run Celery Beat by itself.
- Test customer, invoice, payment, and Purchase creation against an Intuit sandbox company and reconcile all totals before enabling production credentials.
- No Intuit app credentials, company authorization, QBO item IDs, bank account IDs, or approved currency mapping were supplied with the client revision. Therefore the integration code can be deployed in an unconfigured state, but a live company sync cannot be claimed until those are supplied and verified.

## Accounting boundary

KATS exports source invoices and owner expenses only after their internal creation/review rules. Security deposits remain liability transactions in the KATS ledger. This integration does not make a tax determination, issue a URA EFRIS document, prove external bank settlement, or execute a tenant refund.
