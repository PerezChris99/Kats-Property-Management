# Client revision — tenancy and property operations

**Status:** implementation scope for the December 2026 client review. This document is not a declaration that every integration is live.

## Product direction

KATS is an operations-first property and tenancy workspace. Property records are the parent of rooms and tenancies. The customer-facing terms are **Properties**, **Tenancy Agreements**, **Payments**, **Utilities**, **Notices**, **Maintenance**, and **Work Orders**. Legacy database identifiers such as `leases`, `floors`, and deposit ledgers remain until a separately reviewed data migration is justified; hiding an unused workflow is safer than deleting production records.

Properties are classified as `RESIDENTIAL` or `COMMERCIAL`. The landlord and property manager manage tenants, notices, maintenance, supplier work, billing, payments, and owner-paid expenses.

## Client acceptance requirements

### Property and tenancy operations
- Classify each property as residential or commercial.
- Keep rooms directly discoverable under properties. Floor/building hierarchy is optional metadata, not a required workflow.
- Present existing lease records as Tenancy Agreements. Renewals amend the tenancy agreement; uploaded signed agreements remain private documents.
- Activate/deactivate tenant accounts. Termination must update the tenancy, preserve records, notify the tenant, and revoke active sessions. Restoration is an explicit owner action.
- Create tenant login accounts from the verified tenant record through the secure invitation flow, not by storing a starter password.

### Bills, payments, utilities, and expenses
- One tenant bill view shows every invoice line, due date, payment and outstanding amount. Bill lines include rent, water, electricity, garbage, internet, security deposits, maintenance, and other approved charges.
- Water/electricity meter readings are timestamped, monotonic, auditable, and independently reviewed before they are billed.
- Recurring service charges are set by the property manager and included in the tenant's bill.
- Payment entry records tenant, invoice, amount, method, reason, and reference. A payment is not treated as received until verified and posted to the ledger.
- Internal receipts and URA EFRIS fiscal documents are different records. EFRIS must only show an issued number/QR after authenticated URA acceptance; a queued request is not a tax receipt.
- Property operating expenses belong to the landlord/owner accounting workflow and must not appear as tenant debts unless a separately lawful, approved charge is invoiced.

### Notices and communications
- Staff can address a communication to one tenant, all active residential tenancies, or all active commercial tenancies (optionally limited to one property).
- Notice delivery is recorded per recipient. Email relay acceptance and tenant acknowledgement are different states; an email being sent does not prove that a tenant read it.
- Tenants can read notices and landlord communications in their portal and explicitly acknowledge receipt.
- Renewal, inspection, access, maintenance, and termination communications should be recorded against the relevant tenancy.

### Maintenance and service providers
- Tenants raise operational issues as tickets and can follow their status.
- Service providers receive assigned work orders and can update the statuses of their own assigned work.
- Quotations are uploaded privately, submitted for approval, and approved/rejected by an authorized manager before financial commitment.
- Remove the equipment register from the primary workflow unless the client later requires it.
- Assignments should be visible in the property manager's own portal.

### Tenant experience and navigation
- Tenant home is operational, not a finance dashboard. Bills, due dates, payments, and utility debts remain accessible in dedicated pages.
- Tenant statements are not exposed in the tenant portal; statements remain an administrator workflow.
- Group related links into a small number of clear navigation sections. Avoid duplicate links and deep dropdown nesting.
- Support/helpdesk must have a visible WhatsApp contact configured by the business; do not hard-code a private number in source.
- A profile image must use private, access-controlled storage and safe upload validation.

### QuickBooks Online
- Use Intuit's OAuth 2.0 authorization-code flow and the Accounting API scope `com.intuit.quickbooks.accounting`.
- Store connection tokens encrypted server-side; never expose client secrets or refresh tokens to the browser.
- Bind one connected QuickBooks company (`realmId`) to the owner/business. Store source-to-QBO identifiers and idempotency keys so retries cannot create duplicate customers, invoices, payments, or expenses.
- Start with an auditable one-way sync from KATS to QuickBooks for customers, invoices, verified payments, and owner expenses. Reconciliation/void/reversal mapping must be explicitly designed before enabling writes.
- Production sync requires a registered Intuit app, production redirect URI, sandbox test company, credentials, encryption key, company authorization, and verified account/tax mappings. These have not been provided as part of the client notes.

## Delivery and verification rules

1. Preserve legacy financial and tenancy records; use additive migrations and compatibility labels.
2. Keep money in integer UGX minor units and keep every financial state transition auditable and idempotent.
3. Enforce server-side role checks and tenant-level record ownership on every endpoint.
4. Never report email, payment, EFRIS, or QuickBooks completion without acknowledgement from the relevant provider.
5. Add focused tests for tenant isolation, role boundaries, duplicate requests, retries, notification acknowledgement, and accounting invariants.
6. A successful Vercel frontend build is not proof that backend migrations, Python tests, scheduled workers, SMTP, URA, or QuickBooks are operational.

## Existing capabilities found during review

The current code already contains monthly rent invoicing, invoice line items, verified payment posting, internal receipt generation, water/electricity meters, rent/lease-expiry reminder task definitions, renewal amendments, private document uploads/scanning, tenant account disable/restore, maintenance tickets, work orders, an EFRIS outbox, and role-aware navigation. The implementation should extend these rather than create duplicate stores.

## External integration references

- [Intuit OAuth 2.0 setup](https://developer.intuit.com/app/developer/qbo/docs/develop/authentication-and-authorization/oauth-2.0)
- [Intuit authorization and scope guidance](https://static.developer.intuit.com/output_html/qbo/docs/learn/scopes.html)
- [QuickBooks Online Accounting API invoice workflow](https://static.developer.intuit.com/output_html/qbo/docs/workflows/create-an-invoice.html)


## Implementation status — feature branch

The client revision is implemented on `feat/client-operations-revision` as an additive change set. The current branch includes:
- Property classification, property-first tenancy navigation, per-recipient landlord communications and tenant acknowledgement.
- Secure tenant invitation from a tenant record and tenancy termination notices with session revocation when the tenant has no other active tenancy.
- Itemized invoices, tenant bill visibility, recurring Garbage/Internet charges, existing water/electricity meter workflow, and monthly billing integration for fully covered recurring charges.
- Private maintenance quotation uploads, independent approval, caretaker assignment and work-status updates.
- Encrypted QuickBooks OAuth connection, accounting sync outbox and audit register.
- Profile photos stored privately, scanned and access-controlled.
- An operations-first tenant portal and grouped navigation.

## External services and deployment prerequisites

These must be configured and verified before promising a live operational rollout:
- Run Alembic migrations through revision `0049_merge_client_revision_heads` against a production-like Neon clone after a verified backup and migration rehearsal. The production database has not been upgraded by this PR.
- Run the existing Celery worker and Celery Beat on a trusted external worker platform. Vercel web hosting alone does not run scheduled jobs.
- Configure SMTP for tenant invitations, notices and rent/tenancy reminders. The UI distinguishes SMTP acceptance from tenant acknowledgement.
- Supply a business-controlled WhatsApp helpdesk number as `VITE_SUPPORT_WHATSAPP` at build time.
- Register and configure the Intuit application, encrypted token key, company, currency and account/item mappings as documented in `docs/QUICKBOOKS_INTEGRATION.md`.
- Install and authorize the taxpayer-specific URA EFRIS adapter. Automatic invoice intents are queued, but a fiscal document is shown only after authenticated URA acceptance.
- Confirm bank/mobile-money provider credentials, callbacks and reconciliation settings for actual payment settlement.
- Complete role-based browser UAT, migration rehearsal, Python tests, frontend checks and provider sandbox tests before merging to production.

The code change set does **not** claim these external services have been activated. Invoice fiscalization intents are automatically queued, and a payment-receipt intent is queued only after the payment is reconciled and has a settlement timestamp. The installed branch still lacks a taxpayer-authorized URA adapter with a working payment-receipt method; those intents must remain pending/retryable until URA accepts them.
