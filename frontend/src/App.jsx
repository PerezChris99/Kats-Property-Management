import { api } from './lib/api';
import { WorkspaceNavigation, WorkspaceSectionTabs } from './WorkspaceNavigation';
import { QuickActionsPalette } from './QuickActionsPalette';
import { VictoryLink } from './VictoryLink';
import { PwaInstallNotice } from './PwaInstallButton';
import { NotificationCenter } from './NotificationCenter';
import { AppUpdateNotice, CheckAppUpdatesButton } from './AppUpdateNotice';
import { Suspense, lazy, useCallback, useEffect, useRef, useState } from 'react';
const LandlordAnalytics = lazy(() => import('./charts/WorkspaceAnalytics').then(m => ({default:m.LandlordAnalytics})));

const MaintenanceAgingPage = lazy(() => import('./MaintenanceAgingPage'));
const AssetsPage = lazy(() => import('./AssetsPage'));
const WorkspaceSearchPage = lazy(() => import('./WorkspaceSearchPage'));
const FinanceHealthPage = lazy(() => import('./FinanceHealthPage'));
const ArrearsPage = lazy(() => import('./ArrearsPage'));
const JournalControlPage = lazy(() => import('./JournalControlPage'));
const GeneralLedgerPage = lazy(() => import('./GeneralLedgerPage'));
const BankReconciliationPage = lazy(() => import('./BankReconciliationPage'));
const ProrationPage = lazy(() => import('./ProrationPage').then(m => ({ default: m.ProrationPage })));
const UtilitiesPage = lazy(() => import('./UtilitiesPage'));
const PrivacyRequestsPage = lazy(() => import('./PrivacyRequestsPage'));
const DisputesPage = lazy(() => import('./DisputesPage'));
const PreventiveMaintenancePage = lazy(() => import('./PreventiveMaintenancePage'));
const AnnualTrendsPage = lazy(() => import('./AnnualTrendsPage').then(m => ({ default: m.AnnualTrendsPage })));
const PortfolioEditPage = lazy(() => import('./PortfolioEditPage').then(m => ({ default: m.PortfolioEditPage })));
const ExpenseApprovalsPage = lazy(() => import('./ExpenseApprovalsPage').then(m => ({ default: m.ExpenseApprovalsPage })));
const ForgotPasswordPage = lazy(() => import('./AccountScreens').then(m => ({ default: m.ForgotPasswordPage })));
const CompleteAccountLinkPage = lazy(() => import('./AccountScreens').then(m => ({ default: m.CompleteAccountLinkPage })));
const InvitationsPage = lazy(() => import('./AccountScreens').then(m => ({ default: m.InvitationsPage })));
const PermissionMatrixPage = lazy(() => import('./AccountScreens').then(m => ({ default: m.PermissionMatrixPage })));
const RoomPlacementPage = lazy(() => import('./AccountScreens').then(m => ({ default: m.RoomPlacementPage })));
const NotificationsPage = lazy(() => import('./Modules').then(m => ({ default: m.NotificationsPage })));
const CommunicationsPage = lazy(() => import('./Modules').then(m => ({ default: m.CommunicationsPage })));
const InvoicesPage = lazy(() => import('./Modules').then(m => ({ default: m.InvoicesPage })));
const QuickBooksPage = lazy(() => import('./Modules').then(m => ({ default: m.QuickBooksPage })));
const ProfilePage = lazy(() => import('./Modules').then(m => ({ default: m.ProfilePage })));
const InspectionsPage = lazy(() => import('./Modules').then(m => ({ default: m.InspectionsPage })));
const MobileMoneyPage = lazy(() => import('./Modules').then(m => ({ default: m.MobileMoneyPage })));
const FiscalPage = lazy(() => import('./Modules').then(m => ({ default: m.FiscalPage })));
const LegalAdminPage = lazy(() => import('./Modules').then(m => ({ default: m.LegalAdminPage })));
const DocumentsPage = lazy(() => import('./Modules').then(m => ({ default: m.DocumentsPage })));
const SecurityPage = lazy(() => import('./Modules').then(m => ({ default: m.SecurityPage })));
const AuditPage = lazy(() => import('./Modules').then(m => ({ default: m.AuditPage })));
const RenewalsPage = lazy(() => import('./Modules').then(m => ({ default: m.RenewalsPage })));
const DepositsPage = lazy(() => import('./Modules').then(m => ({ default: m.DepositsPage })));
const WorkOrdersPage = lazy(() => import('./Modules').then(m => ({ default: m.WorkOrdersPage })));
const SettingsAdminPage = lazy(() => import('./Modules').then(m => ({ default: m.SettingsAdminPage })));
const RentAdvances = lazy(() => import('./RentAdvances'));
const ReceiptsPage = lazy(() => import('./Modules').then(m => ({ default: m.ReceiptsPage })));
const TenantStatementsPage = lazy(() => import('./Modules').then(m => ({ default: m.TenantStatementsPage })));
const TenantStatementSelfPage = lazy(() => import('./Modules').then(m => ({ default: m.TenantStatementSelfPage })));
const ContactInboxPage = lazy(() => import('./Modules').then(m => ({ default: m.ContactInboxPage })));
import { Link, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import { ArrowRight, Building2, CheckCircle2, Eye, EyeOff, ShieldCheck } from 'lucide-react';
import { PublicShell, LandingPage, RequestAccessPage, LegalPage, ImageAttributionsPage } from './site/Marketing';
import { PHOTOS } from './site/media';
import { NotFoundPage } from './RouteFailure';
const RESOURCES = {
    properties: { title: 'Properties', path: 'properties', columns: ['name', 'property_type', 'address', 'district'], writable: ['OWNER', 'MANAGER', 'SUPER_ADMIN'],
        fields: [{ name: 'name', label: 'Property name', required: true }, { name: 'property_type', label: 'Property type', options: ['RESIDENTIAL', 'COMMERCIAL'], required: true }, { name: 'address', label: 'Address', required: true }, { name: 'district', label: 'District', required: true }] },
    buildings: { title: 'Buildings', path: 'buildings', columns: ['name', 'property_id', 'description'], writable: ['OWNER', 'MANAGER', 'SUPER_ADMIN'],
        fields: [{ name: 'property_id', label: 'Property', required: true }, { name: 'name', label: 'Building name', required: true }, { name: 'description', label: 'Notes' }] },
    floors: { title: 'Floors', path: 'floors', columns: ['building_id', 'level', 'label'], writable: ['OWNER', 'MANAGER', 'SUPER_ADMIN'],
        fields: [{ name: 'building_id', label: 'Building', required: true }, { name: 'level', label: 'Floor level (0 is ground, negative for basements)', type: 'number', required: true }, { name: 'label', label: 'Floor label', required: true }] },
    rooms: { title: 'Rooms', path: 'rooms', columns: ['number', 'property_id', 'status', 'rent_ugx', 'deposit_ugx'], writable: ['OWNER', 'MANAGER', 'SUPER_ADMIN'],
        fields: [{ name: 'property_id', label: 'Property', required: true }, { name: 'number', label: 'Room / unit number', required: true }, { name: 'rent_ugx', label: 'Monthly rent (UGX)', type: 'number', required: true }, { name: 'deposit_ugx', label: 'Security deposit reference (UGX)', type: 'number' }] },
    tenants: { title: 'Tenants', path: 'tenants', columns: ['full_name', 'phone', 'email', 'account_active'], writable: ['OWNER', 'MANAGER', 'SUPER_ADMIN'],
        fields: [{ name: 'full_name', label: 'Full name', required: true }, { name: 'phone', label: 'Phone', required: true }, { name: 'email', label: 'Email', type: 'email' }, ] },
    leases: { title: 'Tenancy Agreements', path: 'leases', columns: ['room_id', 'tenant_id', 'start_date', 'end_date', 'rent_ugx', 'status'], writable: ['OWNER', 'MANAGER', 'SUPER_ADMIN'],
        fields: [{ name: 'room_id', label: 'Room ID', required: true }, { name: 'tenant_id', label: 'Tenant ID', required: true }, { name: 'start_date', label: 'Start date', type: 'date', required: true }, { name: 'end_date', label: 'End date', type: 'date', required: true }, { name: 'rent_ugx', label: 'Rent (UGX)', type: 'number', required: true }, { name: 'deposit_ugx', label: 'Deposit (UGX)', type: 'number' }] },
    invoices: { title: 'Bills & invoices', path: 'invoices', columns: ['invoice_number', 'due_date', 'total_ugx', 'paid_ugx', 'status'], writable: ['OWNER', 'MANAGER', 'ACCOUNTANT', 'SUPER_ADMIN'],
        fields: [{ name: 'lease_id', label: 'Lease ID', required: true }, { name: 'period_start', label: 'Period starts', type: 'date', required: true }, { name: 'period_end', label: 'Period ends', type: 'date', required: true }, { name: 'due_date', label: 'Payment due', type: 'date', required: true }, { name: 'total_ugx', label: 'Amount (UGX)', type: 'number', required: true }] },
    payments: { title: 'Payments', path: 'payments', columns: ['invoice_id', 'charge_type', 'method', 'amount_ugx', 'status'], writable: ['OWNER', 'MANAGER', 'ACCOUNTANT', 'SUPER_ADMIN'],
        fields: [{ name: 'invoice_id', label: 'Invoice ID', required: true }, { name: 'charge_type', label: 'Payment reason', required: true, options: ['UNALLOCATED','RENT','WATER','ELECTRICITY','GARBAGE','INTERNET','SECURITY_DEPOSIT','MAINTENANCE','PARKING','CLEANING','DAMAGE','LATE_FEE','MISCELLANEOUS'] }, { name: 'method', label: 'Method', required: true, options: ['CASH', 'BANK_TRANSFER'] }, { name: 'amount_ugx', label: 'Amount (UGX)', type: 'number', required: true }, { name: 'reference', label: 'Bank transaction reference' }, { name: 'idempotency_key', label: 'Unique command reference', required: true }] },
    maintenance: { title: 'Maintenance', path: 'maintenance', columns: ['title', 'room_id', 'priority', 'status'], writable: ['OWNER', 'MANAGER', 'ACCOUNTANT', 'SUPER_ADMIN', 'TENANT'],
        fields: [{ name: 'room_id', label: 'Room ID', required: true }, { name: 'title', label: 'Issue', required: true }, { name: 'description', label: 'Description', required: true }, { name: 'priority', label: 'Priority', options: ['LOW', 'MEDIUM', 'HIGH', 'URGENT'] }] },
    receipts: { title: 'Non-fiscal receipts', path: 'receipts', columns: ['receipt_number', 'amount_ugx', 'valid', 'fiscal_status'], writable: [], fields: [] },
    expenses: { title: 'Expenses', path: 'expenses', columns: ['property_id', 'category', 'amount_ugx', 'incurred_on', 'status'], writable: ['OWNER', 'MANAGER', 'ACCOUNTANT', 'SUPER_ADMIN'],
        fields: [{ name: 'property_id', label: 'Property ID', required: true }, { name: 'category', label: 'Category', required: true }, { name: 'description', label: 'Description', required: true }, { name: 'amount_ugx', label: 'Amount (UGX)', type: 'number', required: true }, { name: 'incurred_on', label: 'Date', type: 'date', required: true }, { name: 'idempotency_key', label: 'Unique command reference', required: true }] }
};
const CARETAKER_RESOURCES = {
    rooms: { ...RESOURCES.rooms, path: 'caretaker/rooms', columns: ['number', 'status'], fields: [], writable: [] },
    payments: { ...RESOURCES.payments, path: 'caretaker/payments',
        fields: [{ name: 'invoice_id', label: 'Invoice', required: true }, { name: 'charge_type', label: 'Payment reason', required: true, options: ['UNALLOCATED','RENT','WATER','ELECTRICITY','GARBAGE','INTERNET','SECURITY_DEPOSIT','MAINTENANCE','PARKING','CLEANING','DAMAGE','LATE_FEE','MISCELLANEOUS'] }, { name: 'amount_ugx', label: 'Cash collected (UGX)', type: 'number', required: true }, { name: 'idempotency_key', label: 'Unique cash reference', required: true }],
        writable: ['CARETAKER'] },
    maintenance: { ...RESOURCES.maintenance, path: 'caretaker/maintenance', writable: ['CARETAKER'] }
};
RESOURCES.users = { title: 'User accounts', path: 'admin/users', columns: ['full_name', 'email', 'role', 'is_active'],
    writable: [], fields: [] };
RESOURCES.assignments = { title: 'Caretaker assignments', path: 'caretaker/assignments',
    columns: ['caretaker_user_id', 'room_id', 'assigned_at'], writable: ['OWNER', 'MANAGER', 'SUPER_ADMIN'],
    fields: [{ name: 'caretaker_user_id', label: 'Caretaker user ID', required: true },
        { name: 'room_id', label: 'Room ID', required: true }] };
const roles = ['OWNER', 'MANAGER', 'ACCOUNTANT', 'SUPER_ADMIN'];
const formats = (key, value) => key.endsWith('_ugx') && typeof value === 'number'
    ? 'UGX ' + value.toLocaleString('en-UG')
    : String(value ?? '—');
function apiErrorDetails(error) {
    const details = [error?.message || 'Unable to load workspace data'];
    if (error?.apiPath) details.push('Endpoint: /api/v1/' + error.apiPath);
    if (Number.isInteger(error?.httpStatus)) details.push('HTTP ' + error.httpStatus);
    if (error?.requestId) details.push('Request ID: ' + error.requestId);
    if (error?.failureKind) details.push('Failure: ' + error.failureKind);
    return details.join(' · ');
}
function DataCell({ column, value }) {
    if (column === 'status' || column === 'is_active') {
        const state = column === 'is_active' ? (value ? 'ACTIVE' : 'DISABLED') : String(value ?? 'UNKNOWN').toUpperCase();
        const ok = new Set(['ACTIVE', 'APPROVED', 'ACCEPTED', 'PAID', 'RECONCILED', 'COMPLETED', 'UPLOADED', 'OCCUPIED', 'VERIFIED']);
        const pending = new Set(['PENDING', 'PENDING_REVIEW', 'PENDING_APPROVAL', 'REVIEW_REQUIRED', 'OPEN', 'ASSIGNED', 'IN_PROGRESS', 'CLEANING', 'INITIATED', 'RETRYING', 'PARTIALLY_PAID']);
        const danger = new Set(['VOID', 'REJECTED', 'REVERSED', 'FAILED', 'TERMINATED', 'DISABLED', 'OVERDUE', 'UNRECONCILED']);
        const tone = ok.has(state) ? 'ok' : pending.has(state) ? 'warn' : danger.has(state) ? 'danger' : 'neutral';
        return <span className="status-pill" data-tone={tone}>{state.replaceAll('_', ' ')}</span>;
    }
    return <>{formats(column, value)}</>;
}
// Public demos use only synthetic records. Role-specific passwords are
// intentionally public TEST credentials, never production account secrets.
// Public review accounts are fictional .invalid identities. The single shared
// password is injected at build time and must never be reused on real accounts.
const PUBLIC_DEMO_PASSWORD = String(import.meta.env.VITE_KATS_DEMO_PASSWORD || '').trim();
const PUBLIC_DEMO_ENABLED = import.meta.env.VITE_KATS_PUBLIC_DEMO === 'true' &&
    PUBLIC_DEMO_PASSWORD.length >= 12;
const PUBLIC_DEMO_ACCOUNTS = [
  { email: 'owner@demo.mukono.kats.invalid', name: 'Demo Landlord — Grace Namatovu', role: 'OWNER' },
  { email: 'superadmin@demo.mukono.kats.invalid', name: 'Demo Super Admin — Peter Waiswa', role: 'SUPER_ADMIN' },
  { email: 'manager@demo.mukono.kats.invalid', name: 'Demo Property Manager — Brian Ssemakula', role: 'MANAGER' },
  { email: 'accountant@demo.mukono.kats.invalid', name: 'Demo Accountant — Esther Nakato', role: 'ACCOUNTANT' },
  { email: 'caretaker@demo.mukono.kats.invalid', name: 'Demo Caretaker — Isaac Mugisha', role: 'CARETAKER' },
  // Only the ten enabled Mukono tenant login accounts are exposed here.
  ...Array.from({ length: 10 }, (_, i) => {
    const number = i + 1;
    const givenNames = ['Sarah', 'Brian', 'Esther', 'Isaac', 'Ruth', 'Daniel', 'Mariam', 'Paul', 'Grace', 'Peter'];
    const familyNames = ['Namusoke', 'Ssemakula', 'Nakato', 'Mugisha', 'Nanyonjo', 'Kato', 'Nankya', 'Ssewankambo', 'Achieng', 'Waiswa'];
    const fullName = givenNames[Math.floor(i / 10)] + ' ' + familyNames[i % 10];
    return {
      email: 'tenant' + String(number).padStart(3, '0') + '@demo.mukono.kats.invalid',
      name: 'Demo Tenant ' + String(number).padStart(3, '0') + ' — ' + fullName,
      role: 'TENANT'
    };
  })
];

function Login({ onSuccess }) {
    const navigate = useNavigate();
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [showPassword, setShowPassword] = useState(false);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');
    const [demoAccounts, setDemoAccounts] = useState([]);
    const [demoStatus, setDemoStatus] = useState('connecting');
    const [demoRetry, setDemoRetry] = useState(0);
    const [demoSearch, setDemoSearch] = useState('');
    const [demoExpanded, setDemoExpanded] = useState(() =>
        typeof window === 'undefined' || window.matchMedia('(min-width: 761px)').matches);
    useEffect(() => {
        const media = window.matchMedia('(min-width: 761px)');
        const onResize = event => setDemoExpanded(event.matches);
        media.addEventListener('change', onResize);
        return () => media.removeEventListener('change', onResize);
    }, []);
    useEffect(() => {
        // The selector is local-only. While Flask boots, retry rather than
        // silently hiding the already-seeded logins until a manual refresh.
        if (!import.meta.env.DEV || PUBLIC_DEMO_ENABLED) return undefined;
        let active = true;
        let timer;
        let attempts = 0;
        const query = async () => {
            try {
                const payload = await api('auth/demo-accounts');
                if (!active) return;
                if (payload.enabled && Array.isArray(payload.accounts) &&
                    payload.accounts.length > 0) {
                    setDemoAccounts(payload.accounts);
                    setDemoStatus('ready');
                    return;
                }
                setDemoStatus('unavailable');
            } catch {
                if (!active) return;
                setDemoStatus('offline');
            }
            attempts += 1;
            // Only the local Vite dev build polls; never on the deployed site.
            timer = setTimeout(query, Math.min(20000, 2500 + attempts * 1000));
        };
        setDemoStatus('connecting');
        void query();
        return () => { active = false; clearTimeout(timer); };
    }, [demoRetry]);
    async function signInDemo(key) {
        if (busy) return;
        setBusy(true);
        setError('');
        try {
            const payload = await api('auth/demo-sign-in', {
                method: 'POST', body: JSON.stringify({ account: key })
            });
            onSuccess(payload.user);
            navigate('/dashboard');
        } catch (err) {
            setError(err instanceof Error ? err.message : 'Demo sign-in unavailable');
        } finally {
            setBusy(false);
        }
    }
    async function submit(event) {
        event.preventDefault();
        setBusy(true);
        setError('');
        try {
            const payload = await api('auth/login', {
                method: 'POST',
                body: JSON.stringify({ email, password })
            });
            onSuccess(payload.user);
            navigate('/dashboard');
        } catch (err) {
            setError(err instanceof Error ? err.message : 'Unable to sign in');
        } finally {
            setBusy(false);
        }
    }
    return <main className="auth-layout"><div className="pm-login-layout">
      <div className="pm-login-aside" style={{ '--pm-auth-photo': 'url("' + PHOTOS[2].url + '")' }}><div><span className="pm-kicker pm-kicker-light">WELCOME BACK</span><h2>Property work,<br/><span>simplified.</span></h2><p>Your properties, tenants, rent records and maintenance in one carefully organized workspace.</p><div className="pm-login-benefits"><div><Building2 size={23}/> See your property portfolio</div><div><CheckCircle2 size={23}/> Keep rental activity accountable</div><div><ShieldCheck size={23}/> Work with role-scoped access</div></div></div></div>
      <section className="auth-card pm-login-card" aria-labelledby="pm-signin-title"><Link to="/" className="pm-brand" aria-label="KATS Property Management home"><img src="/brand-mark.svg" width="56" height="56" alt=""/><span><strong>KATS</strong><small>Property Management</small></span></Link><h1 id="pm-signin-title">Sign in to your account</h1><p className="pm-login-caption">Use the email address and password issued by your property administrator.</p>
      <form onSubmit={submit}><label>Email address<input type="email" autoComplete="username" value={email} onChange={e => setEmail(e.target.value)} maxLength={254} required placeholder="you@company.com"/></label>
      <label>Password<div className="pm-password-field"><input type={showPassword ? 'text' : 'password'} autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} required placeholder="Enter your password"/><button type="button" className="pm-reveal-password" onClick={() => setShowPassword(v => !v)} aria-label={showPassword ? 'Hide password' : 'Show password'} aria-pressed={showPassword}>{showPassword ? <EyeOff size={19}/> : <Eye size={19}/>}</button></div></label>
      {error && <p role="alert" className="error">{error}</p>}
      <button className="pm-cta pm-cta-yellow" disabled={busy}>{busy ? 'Signing in…' : 'Sign in securely'} <ArrowRight size={18}/></button></form>
      <div className="pm-login-links"><Link to="/forgot-password">Forgot your password?</Link><Link to="/request-access">Request access</Link></div><div className="pm-login-security"><ShieldCheck size={23}/><span>Session protection and role-based authorization help keep private property records in the right hands. No third-party social login is claimed.</span></div></section>
      {!PUBLIC_DEMO_ENABLED && import.meta.env.DEV && demoStatus !== 'ready' && <aside
        className="pm-local-demo-pane pm-demo-status-pane" role="status"
        aria-label="Local demo status">
        <span className="pm-demo-kicker">LOCAL DEMO</span>
        <h2>{demoStatus === 'offline' ? 'Waiting for Flask' :
             demoStatus === 'unavailable' ? 'Demo accounts not available' : 'Connecting to local demo'}</h2>
        <p>{demoStatus === 'offline'
          ? 'The React interface is running, but the Flask API on port 8000 is not ready. The demo logins will appear automatically when it starts.'
          : demoStatus === 'unavailable'
            ? 'No active demo accounts were returned by the local backend. Check the PostgreSQL demo initialization.'
            : 'Checking your locally seeded demo accounts…'}</p>
        <button type="button" className="pm-demo-retry"
          onClick={() => setDemoRetry(value => value + 1)}>Retry local connection</button>
      </aside>}
      {!PUBLIC_DEMO_ENABLED && import.meta.env.DEV && demoAccounts.length > 0 && <aside className="pm-local-demo-pane" aria-label="Local demo accounts">
        <details className="pm-demo-disclosure" open={demoExpanded}
          onToggle={event => setDemoExpanded(event.currentTarget.open)}>
          <summary>Explore {demoAccounts.length} demo accounts</summary>
        <section className="pm-demo-signins" aria-label="Demo accounts for local preview">
        <div className="pm-demo-header"><div><span className="pm-demo-kicker">LOCAL DEMO</span><h2>Explore the live workspace</h2><p>Fictional rental records. Click an account to sign in instantly.</p></div><span className="pm-demo-count">{demoAccounts.length} accounts</span></div>
        {demoAccounts.some(account => account.key === 'landlord') && <button type="button" className="pm-demo-owner" disabled={busy}
          onClick={() => signInDemo('landlord')}>
          <span className="pm-demo-avatar" aria-hidden="true">L</span>
          <span><strong>Landlord workspace</strong><small>{demoAccounts[0]?.name}</small></span>
          <ArrowRight size={18} aria-hidden="true"/>
        </button>}
        <div className="pm-demo-tenant-head"><label htmlFor="pm-demo-search">Tenant workspaces</label><span>{demoAccounts.filter(account => account.role === 'TENANT').length} tenant profiles</span></div>
        <input id="pm-demo-search" className="pm-demo-search" type="search" value={demoSearch}
          onChange={event => setDemoSearch(event.target.value)} placeholder="Find a demo tenant…" autoComplete="off"/>
        <div className="pm-demo-tenant-list" role="group" aria-label="Sign in as a demo tenant">
          {demoAccounts.filter(account => account.role === 'TENANT' &&
            account.name.toLowerCase().includes(demoSearch.trim().toLowerCase())).map(account =>
            <button type="button" key={account.key} disabled={busy}
              onClick={() => signInDemo(account.key)}>
              <span>{account.name}</span><ArrowRight size={15} aria-hidden="true"/>
            </button>)}
        </div>
      </section>
        </details>
      </aside>}
      {PUBLIC_DEMO_ENABLED && <aside className="pm-public-demo-pane" aria-label="Demo Accounts — for testing only">
        <details className="pm-public-demo-disclosure" open={demoExpanded}
          onToggle={event => setDemoExpanded(event.currentTarget.open)}>
          <summary>Demo logins · {PUBLIC_DEMO_ACCOUNTS.length} synthetic accounts</summary>
        <span className="pm-public-demo-label">MUKONO DISTRICT DEMO · SYNTHETIC RECORDS</span>
        <h2>Choose a workspace</h2>
        <p className="pm-demo-context">Choose a staff or tenant identity. A temporary synthetic review password fills automatically; sign-in still uses the normal secure login endpoint.</p>
        <div className="pm-demo-shared-password">
          <div><span>Review password</span><code>Filled automatically after account selection</code></div>
        </div>
        <label className="pm-demo-search-label" htmlFor="pm-public-demo-search">Find a demo account</label>
        <input id="pm-public-demo-search" className="pm-demo-search" type="search" value={demoSearch}
          onChange={event => setDemoSearch(event.target.value)} placeholder="Search by name, email or role…" autoComplete="off"/>
        <div className="pm-public-demo-scroll" role="group" aria-label="Mukono demo sign-in accounts">
          {PUBLIC_DEMO_ACCOUNTS.filter(account =>
            (account.name + ' ' + account.email + ' ' + account.role)
              .toLowerCase().includes(demoSearch.trim().toLowerCase())
          ).map(account => <button key={account.email} type="button" className="pm-public-demo-choice"
            onClick={() => {
              setEmail(account.email);
              setPassword(import.meta.env.VITE_KATS_DEMO_PASSWORD);
              
              setError('');
            }}>
            <span><strong>{account.name}</strong><small>{account.email}</small></span>
            <span className="pm-demo-choice-meta"><b>{account.role}</b><span className="pm-demo-action">Use account <ArrowRight size={13} aria-hidden="true"/></span></span>
          </button>)}
        </div>
        <p className="pm-demo-disclaimer">Temporary review access only. These public credentials work with fictional demo records, not real Kats Properties tenants or payments. Remove the demo switch and this panel before official launch.</p>
        </details>
      </aside>}</div></main>;
}
function ResourcePage({ resource, user }) {
    const [rows, setRows] = useState([]);
    const [page, setPage] = useState(1);
    const [pageSize, setPageSize] = useState(25);
    const [total, setTotal] = useState(null);
    const location = useLocation();
    const [filter, setFilter] = useState(() => new URLSearchParams(location.search).get('q') || '');
    const [serverFilter, setServerFilter] = useState('');
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');
    const [actionNotice, setActionNotice] = useState('');
    const [editing, setEditing] = useState(false);
    const [values, setValues] = useState({});
    const [idempotencyKey, setIdempotencyKey] = useState(() => crypto.randomUUID());
    const [busy, setBusy] = useState(false);
    const [references, setReferences] = useState({});
    const latestLoad = useRef(0);
    const canWrite = resource.writable?.includes(user.role) ?? false;
    const searchable = new Set(['properties', 'buildings', 'floors', 'rooms', 'tenants',
        'invoices', 'payments', 'maintenance', 'expenses']).has(resource.path);
    const search = filter.trim().toLowerCase();
    const visibleRows = searchable ? rows : search
        ? rows.filter(row => Object.values(row).some(value => String(value ?? '').toLowerCase().includes(search))) : rows;
    useEffect(() => {
        const timer = setTimeout(() => {
            setPage(1);
            setServerFilter(filter.trim().length >= 2 ? filter.trim() : '');
        }, 300);
        return () => clearTimeout(timer);
    }, [filter]);
    const load = useCallback(async (signal) => {
        const requestNumber = ++latestLoad.current;
        setLoading(true);
        setError('');
        try {
            const join = resource.path.includes('?') ? '&' : '?';
            const q = searchable && serverFilter ? '&q=' + encodeURIComponent(serverFilter) : '';
            const payload = await api(resource.path + join + 'page=' + page + '&page_size=' + pageSize + '&include_total=0' + q,
                signal ? { signal } : {});
            if (requestNumber !== latestLoad.current || signal?.aborted) return;
            setRows(payload.items || []);
            setTotal(typeof payload.total === 'number' ? payload.total : null);
        } catch (err) {
            if (requestNumber !== latestLoad.current || signal?.aborted ||
                (err instanceof DOMException && err.name === 'AbortError')) return;
            setError(err instanceof Error ? err.message : 'Could not load');
        } finally {
            if (requestNumber === latestLoad.current && !signal?.aborted) setLoading(false);
        }
    }, [resource.path, page, pageSize, searchable, serverFilter]);
    useEffect(() => {
        const controller = new AbortController();
        void load(controller.signal);
        return () => { controller.abort(); };
    }, [load]);
    useEffect(() => { setPage(1); setFilter(new URLSearchParams(location.search).get('q') || ''); setServerFilter(''); }, [resource.path, location.search]);
    useEffect(() => {
        if (!editing)
            return;
        const entities = { property_id: 'properties', building_id: 'buildings', floor_id: 'floors', room_id: 'rooms', tenant_id: 'tenants', lease_id: 'leases', invoice_id: 'invoices', caretaker_user_id: 'caretaker/roster', user_id: 'tenants/accounts' };
        const related = resource.fields.filter(field => entities[field.name]);
        Promise.all(related.map(async (field) => {
            try {
                const endpoint = user.role === 'CARETAKER' && field.name === 'room_id' ? 'caretaker/rooms' : user.role === 'TENANT' && field.name === 'room_id' ? 'tenant/rooms' : user.role === 'CARETAKER' && field.name === 'invoice_id' ? 'caretaker/invoices' : entities[field.name];
                const payload = await api(endpoint);
                const items = field.name === 'caretaker_user_id' ? (payload.items || []).filter((item) => item.role === 'CARETAKER') : (payload.items || []);
                return [field.name, items];
            }
            catch {
                return [field.name, []];
            }
        })).then(result => setReferences(Object.fromEntries(result)));
    }, [editing, resource.fields, user.role]);
    async function submit(event) {
        event.preventDefault();
        setBusy(true);
        setError('');
        const body = {};
        for (const field of resource.fields) {
            const value = field.name === 'idempotency_key' ? idempotencyKey : (values[field.name] || '').trim();
            if (field.type === 'number' && value && !/^-?\d+$/.test(value)) {
                setError(field.label + ' must be a whole number.');
                setBusy(false);
                return;
            }
            if (value || field.required)
                body[field.name] = field.type === 'number' ? Number(value) : value;
        }
        // An interrupted mobile response must not create a second work order
        // when the operator presses Save again: reuse the same key until success.
        if (resource.path === 'maintenance') body.idempotency_key = idempotencyKey;
        try {
            await api(resource.path === 'payments' ? 'payments/manual' : resource.path, { method: 'POST', body: JSON.stringify(body) });
            setEditing(false);
            setValues({});
            setIdempotencyKey(crypto.randomUUID());
            await load();
        }
        catch (err) {
            setError(err instanceof Error ? err.message : 'Could not save');
        }
        finally {
            setBusy(false);
        }
    }
    async function financeAction(endpoint) {
        const reason = window.prompt('Reason for this accounting correction (required)');
        if (!reason?.trim())
            return;
        setBusy(true);
        setError('');
        try {
            await api(endpoint, { method: 'POST', body: JSON.stringify({ reason }) });
            await load();
        }
        catch (err) {
            setError(err instanceof Error ? err.message : 'Correction failed');
        }
        finally {
            setBusy(false);
        }
    }
    async function unassign(id) {
        if (!window.confirm('Remove this caretaker assignment?'))
            return;
        setBusy(true);
        setError('');
        try {
            await api('caretaker/assignments/' + id, { method: 'DELETE' });
            await load();
        }
        catch (err) {
            setError(err instanceof Error ? err.message : 'Could not remove assignment');
        }
        finally {
            setBusy(false);
        }
    }
    async function caretakerRoomStatus(id, status) {
        const reason = window.prompt('Reason for this room status change');
        if (!reason?.trim())
            return;
        setBusy(true);
        setError('');
        try {
            await api('caretaker/rooms/' + id + '/status', { method: 'POST', body: JSON.stringify({ status, reason }) });
            await load();
        }
        catch (err) {
            setError(err instanceof Error ? err.message : 'Could not change status');
        }
        finally {
            setBusy(false);
        }
    }
    async function toggleAccess(id, current) {
        if (!window.confirm(current ? 'Disable this account?' : 'Re-enable this account?'))
            return;
        setBusy(true);
        setError('');
        try {
            await api('admin/users/' + id + '/status', { method: 'POST', body: JSON.stringify({ is_active: !current }) });
            await load();
        }
        catch (err) {
            setError(err instanceof Error ? err.message : 'Could not change access');
        }
        finally {
            setBusy(false);
        }
    }

    async function createTenantAccount(id) {
        if (!window.confirm('Create a tenant login from the name and email on this tenant record and send an activation link?'))
            return;
        setBusy(true);
        setError('');
        setActionNotice('');
        try {
            const result = await api('tenants/' + encodeURIComponent(id) + '/account', {
                method: 'POST', body: JSON.stringify({})
            });
            setActionNotice(result.message || 'Tenant account invitation recorded.');
            await load();
        }
        catch (err) {
            setError(err instanceof Error ? err.message : 'Could not create tenant account');
        }
        finally {
            setBusy(false);
        }
    }


    async function toggleTenantAccount(id, current) {
        const action = current ? 'suspend' : 'restore';
        const reason = window.prompt('Reason to ' + action + ' this tenant account');
        if (!reason?.trim()) return;
        if (!window.confirm('Confirm ' + action + 'ing this tenant portal account? A notice will be recorded and active sessions revoked when access is suspended.')) return;
        setBusy(true);
        setError('');
        setActionNotice('');
        try {
            const result = await api('tenants/' + encodeURIComponent(id) + '/account/status', {
                method: 'POST',
                body: JSON.stringify({ is_active: !current, reason: reason.trim() }),
            });
            setActionNotice(result.message || 'Tenant account status updated.');
            await load();
        } catch (err) {
            setError(err instanceof Error ? err.message : 'Could not change tenant account access');
        } finally {
            setBusy(false);
        }
    }
    async function approve(id) {
        setBusy(true);
        setError('');
        try {
            await api('payments/' + id + '/approve', { method: 'POST' });
            await load();
        }
        catch (err) {
            setError(err instanceof Error ? err.message : 'Could not approve');
        }
        finally {
            setBusy(false);
        }
    }
    return <section className="page"><div className="page-head"><div><span className="eyebrow">OPERATIONS</span><h1>{resource.title}</h1></div>{canWrite && <button className="button" onClick={() => setEditing(!editing)}>{editing ? 'Cancel' : 'Add ' + resource.title.toLowerCase()}</button>}</div>
    {error && <div role="alert" className="error">{error} <button type="button" className="outline-button" onClick={() => { void load(); }}>Retry</button></div>}
    {actionNotice && <p role="status" className="note">{actionNotice}</p>}
    {resource.path === 'payments' && <RentAdvances user={user}/>}
    {editing && canWrite && <form className="resource-form" onSubmit={submit}><h2>New record</h2><div className="fields">{resource.fields.filter(field => field.name !== 'idempotency_key').map(field => <label key={field.name}>{field.label}{field.options ? <select value={values[field.name] || ''} onChange={e => setValues({ ...values, [field.name]: e.target.value })} required={field.required}><option value="">Select</option>{field.options.map(option => <option key={option}>{option}</option>)}</select> : references[field.name]?.length ? <select value={values[field.name] || ''} onChange={e => setValues({ ...values, [field.name]: e.target.value })} required={field.required}><option value="">Select a record</option>{references[field.name].map(row => <option key={String(row.id)} value={String(row.id)}>{String(row.name || row.number || row.full_name || row.invoice_number || row.email || row.title || row.id)}</option>)}</select> : <input required={field.required} type={field.type || 'text'} min={field.type === 'number' ? (field.name === 'level' ? '-10' : '0') : undefined} value={values[field.name] || ''} onChange={e => setValues({ ...values, [field.name]: e.target.value })}/>}</label>)}</div><button className="button" disabled={busy}>{busy ? 'Saving…' : 'Save record'}</button></form>}
    <div className="record-toolbar">
      <label className="record-filter">{searchable ? 'Search all authorized records' : 'Filter loaded records'}
        <input type="search" placeholder={searchable ? 'Search all records (2+ characters)' : 'Filter this page'} value={filter} onChange={event => setFilter(event.target.value)}/></label>
      <span aria-live="polite">{searchable && serverFilter ? 'Database search' : 'Loaded records'}: {visibleRows.length} shown</span>
    </div>
    {loading ? <p role="status" className="data-loading">Loading records…</p> : rows.length === 0 ? <div className="empty"><h2>{serverFilter || search ? 'No matching records' : 'No records yet'}</h2><p>{serverFilter || search ? 'Try another search or clear the filter.' : 'Authorized records will appear here after they are created.'}</p>{(serverFilter || search) && <button type="button" className="outline-button" onClick={() => setFilter('')}>Clear search</button>}</div> : visibleRows.length === 0 ? <div className="empty"><h2>No matching records</h2><p>Clear the filter to see the loaded records.</p><button type="button" className="outline-button" onClick={() => setFilter('')}>Clear filter</button></div> : <div className="data-table-wrap"><table><thead><tr>{resource.columns.map(col => <th key={col}>{col.replaceAll('_', ' ')}</th>)}{resource.path === 'payments' && <th>Cash receipt</th>}{resource.path === 'payments' && canWrite && <th>Review</th>}{(resource.path === 'payments' && ['OWNER', 'ACCOUNTANT', 'SUPER_ADMIN'].includes(user.role) || resource.path === 'invoices' && ['OWNER', 'ACCOUNTANT', 'SUPER_ADMIN'].includes(user.role) || resource.path === 'caretaker/rooms' || resource.path === 'caretaker/assignments' || resource.path === 'admin/users' || resource.path === 'tenants' && ['OWNER','MANAGER','SUPER_ADMIN'].includes(user.role)) && <th>Actions</th>}</tr></thead><tbody>{visibleRows.map((item, i) => <tr key={String(item.id || i)}>{resource.columns.map(col => <td key={col}><DataCell column={col} value={item[col]}/></td>)}{resource.path === 'payments' && <td>{item.method === 'CASH' && ['PENDING_REVIEW','RECONCILED','REVERSED'].includes(item.status) ?
        <a className="outline-button" href={'/api/v1/payments/' + encodeURIComponent(String(item.id)) + '/cash-acknowledgement.pdf'}>Written cash receipt</a> : '—'}</td>}{resource.path === 'payments' && canWrite && <td>{item.status === 'PENDING_REVIEW' ? <button className="outline-button" disabled={busy} onClick={() => approve(String(item.id))}>Approve*</button> : <span>—</span>}</td>}
    {resource.path === 'payments' && ['OWNER', 'ACCOUNTANT', 'SUPER_ADMIN'].includes(user.role) && <td>{item.status === 'RECONCILED' ? <button className="outline-button" disabled={busy} onClick={() => financeAction('payments/' + String(item.id) + '/reverse')}>Reverse</button> : '—'}</td>}
    {resource.path === 'invoices' && ['OWNER', 'ACCOUNTANT', 'SUPER_ADMIN'].includes(user.role) && <td>{item.status === 'ISSUED' && Number(item.paid_ugx) === 0 ? <button className="outline-button" disabled={busy} onClick={() => financeAction('invoices/' + String(item.id) + '/void')}>Void</button> : '—'}</td>}
    {resource.path === 'caretaker/rooms' && <td><button className="outline-button" disabled={busy} onClick={() => caretakerRoomStatus(String(item.id), 'MAINTENANCE')}>Needs repair</button> <button className="outline-button" disabled={busy} onClick={() => caretakerRoomStatus(String(item.id), 'CLEANING')}>Cleaning</button></td>}
    {resource.path === 'caretaker/assignments' && <td><button className="outline-button" disabled={busy} onClick={() => unassign(String(item.id))}>Unassign</button></td>}
    {resource.path === 'admin/users' && <td><button className="outline-button" disabled={busy} onClick={() => toggleAccess(String(item.id), Boolean(item.is_active))}>{item.is_active ? 'Disable' : 'Enable'}</button></td>}
    {resource.path === 'tenants' && <td>{item.user_id
        ? <div className="actions">
            <span>{item.account_active ? 'Account active' : item.account_activated ? 'Account suspended' : 'Invitation not accepted'}</span>
            {['OWNER','MANAGER','SUPER_ADMIN'].includes(user.role) && (item.account_active || item.account_activated)
                && <button className="outline-button" disabled={busy}
                    onClick={() => toggleTenantAccount(String(item.id), Boolean(item.account_active))}>
                    {item.account_active ? 'Suspend' : 'Restore'}
                </button>}
          </div>
        : <button className="outline-button" disabled={busy || !item.email}
            onClick={() => createTenantAccount(String(item.id))}>Create login & invite</button>}</td>}</tr>)}</tbody></table></div>}
    {!loading && rows.length > 0 && <div className="pagination-controls" aria-label="Record pages">
      <div className="page-size"><label>Rows per page
        <select value={pageSize} onChange={event => { setPageSize(Number(event.target.value)); setPage(1); }}>
          <option value={10}>10</option><option value={25}>25</option><option value={50}>50</option>
        </select></label></div>
      <span aria-live="polite">Page {page}{total !== null ? ' of ' + Math.max(1, Math.ceil(total / pageSize)) : ''}</span>
      <div className="actions">
        <button className="outline-button" type="button" disabled={page <= 1 || loading} onClick={() => setPage(p => Math.max(1, p - 1))}>Previous</button>
        <button className="outline-button" type="button" disabled={loading || page >= 200 || (total !== null ? page * pageSize >= total : rows.length < pageSize)} onClick={() => setPage(p => p + 1)}>Next</button>
      </div>
    </div>}
    {resource.path === 'payments' && <p className="note">*Cash collections have a written custody receipt immediately, even before independent verification. The official URA EFRIS fiscal document is separate. Approval requires another staff member to verify source evidence. Approval credits the invoice; authorized owners or accountants can post an auditable accounting reversal. Reversal never automatically refunds cash.</p>}
    <p className="note">Access is enforced by the server. Search filters this page only; use Previous / Next to browse more records.</p></section>;
}
function Dashboard({ user }) {
    const [summary, setSummary] = useState(null);
    const [error, setError] = useState('');
    const [revision, setRevision] = useState(0);
    useEffect(() => {
        const controller = new AbortController();
        setError('');
        api('dashboard', { signal: controller.signal })
            .then(data => {if (!controller.signal.aborted) setSummary(data);})
            .catch(err => {if (!controller.signal.aborted)
                setError(apiErrorDetails(err));});
        return () => controller.abort();
    }, [revision]);
    useEffect(() => {
        const updated = () => setRevision(value => value + 1);
        window.addEventListener('kats:data-updated', updated);
        return () => window.removeEventListener('kats:data-updated', updated);
    }, []);
    const money = value => 'UGX ' + Number(value || 0).toLocaleString('en-UG');
    const occupied = Number(summary?.occupied_rooms || 0);
    const vacant = Number(summary?.vacant_rooms || 0);
    const occupancy = (occupied + vacant) > 0
        ? Math.round(100 * occupied / (occupied + vacant)) : null;
    const collected = Number(summary?.collected_ugx || 0);
    const expected = Number(summary?.expected_ugx || 0);
    const collection = expected > 0
        ? Math.min(100, Math.max(0, Math.round(100 * collected / expected))) : null;
    return <section className="page kats-overview kats-dashboard-flow">
      <header className="kats-overview-head kats-dash-hero">
        <div>
          <span className="eyebrow">PROPERTIES / DAILY OPERATIONS</span>
          <h1>Welcome back, {user.full_name.split(' ')[0]}.</h1>
          <p>Clear decisions first. Every figure is recorded; unverified payments are excluded from collected rent.</p>
        </div>
        <VictoryLink to="/reports" label="View reports"
          winText="See the progress"/>
      </header>
      <div className="kats-flow-label"><span>01 / KNOW YOUR POSITION</span>
        <p>Start with collections and the exceptions needing attention.</p></div>
      {error && <p role="alert" className="error">{error}
        <button type="button" className="outline-button small"
          onClick={() => setRevision(v => v + 1)}>Retry</button>
      </p>}
      {!summary && !error ? <p role="status" className="data-loading">Loading your properties overview…</p>
        : summary && <>
          <div className="kats-overview-spotlight">
            <div className="kats-overview-primary kats-spotlight-feature">
              <span className="kats-overview-label">VERIFIED RENT PERFORMANCE</span>
              <span className="kats-overview-desc">Rent collected</span>
              <strong>{money(summary.collected_ugx)}</strong>
              <div className="kats-meter" role="img" aria-label={collection === null
                ? 'No expected rent recorded' : collection + '% of expected rent collected'}>
                <span style={{width: (collection ?? 0) + '%'}}/>
              </div>
              <div className="kats-meter-notes">
                <span>{collection === null ? 'No expected rent recorded' : collection + '% of expected'}</span>
                <span>Expected: {money(summary.expected_ugx)}</span>
              </div>
              <p className="kats-dash-context">Only independently reconciled transactions count as verified collections.</p>
            </div>
            <div className="kats-overview-secondary kats-attention-panel">
              <span className="kats-overview-label">ATTENTION REQUIRED</span>
              <div><small>Outstanding rent</small>
                <strong>{money(summary.outstanding_ugx)}</strong></div>
              <div><small>Maintenance to resolve</small>
                <strong>{Number(summary.open_maintenance || 0).toLocaleString('en-UG')}</strong></div>
              <Link to="/maintenance">Review maintenance <ArrowRight size={16} aria-hidden="true"/></Link>
            </div>
          </div>
          <details className="kats-workflow-disclosure kats-summary-disclosure">
            <summary>Property overview <span>Occupancy, occupied and vacant units</span></summary>
            <div className="stat-grid">
              <div className="stat"><small>Occupied rooms</small>
                <strong>{occupied.toLocaleString('en-UG')}</strong></div>
              <div className="stat"><small>Vacant / other rooms</small>
                <strong>{vacant.toLocaleString('en-UG')}</strong></div>
              <div className="stat"><small>Recorded occupancy</small>
                <strong>{occupancy === null ? '—' : occupancy + '%'}</strong></div>
            </div>
          </details>
        </>}
      <section className="kats-dash-steps" aria-labelledby="kats-owner-next">
        <div className="kats-flow-label"><span>02 / TAKE ACTION</span>
          <p>Follow the normal operational path from billing to verified money and care.</p></div>
        <h2 id="kats-owner-next">Your next moves</h2>
        <div className="kats-action-grid">
          <Link to="/invoices" className="kats-action-card">
            <span className="kats-action-number">01 · BILLING</span>
            <strong>Review invoices</strong><span>Check rent due and outstanding balances.</span>
            <ArrowRight size={18} aria-hidden="true"/></Link>
          <Link to="/payments" className="kats-action-card">
            <span className="kats-action-number">02 · COLLECTIONS</span>
            <strong>Verify payments</strong><span>Follow independent review and settlement status.</span>
            <ArrowRight size={18} aria-hidden="true"/></Link>
          <Link to="/maintenance" className="kats-action-card">
            <span className="kats-action-number">03 · OPERATIONS</span>
            <strong>Resolve maintenance</strong><span>Keep open requests moving to completion.</span>
            <ArrowRight size={18} aria-hidden="true"/></Link>
        </div>
      </section>
      <div className="kats-flow-label"><span>03 / REVIEW THE EVIDENCE</span>
        <p>Live charts, period comparisons and exact underlying records.</p></div>
      <Suspense fallback={<p className="data-loading" role="status">Loading portfolio charts…</p>}>
        <LandlordAnalytics />
      </Suspense>
      <details className="kats-workflow-disclosure kats-dash-more">
        <summary>More workspace destinations <span>Properties, rooms and financial records</span></summary>
        <nav className="kats-quiet-links" aria-label="Additional landlord destinations">
          <Link to="/properties">Properties <ArrowRight size={15}/></Link>
          <Link to="/rooms">Rooms <ArrowRight size={15}/></Link>
          <Link to="/tenants">Tenancies <ArrowRight size={15}/></Link>
          <Link to="/trends">Annual trends <ArrowRight size={15}/></Link>
        </nav>
      </details>
    </section>;
}
function ReportsPage() {
    const [month, setMonth] = useState('');
    const [summary, setSummary] = useState(null);
    const [arrears, setArrears] = useState(null);
    const [summaryError, setSummaryError] = useState('');
    const [arrearsError, setArrearsError] = useState('');
    const [summaryLoading, setSummaryLoading] = useState(true);
    const [arrearsLoading, setArrearsLoading] = useState(true);
    const [revision, setRevision] = useState(0);
    useEffect(() => {
        const controller = new AbortController();
        setSummaryLoading(true);
        setArrearsLoading(true);
        setSummaryError('');
        setArrearsError('');
        setSummary(null);
        setArrears(null);
        api('reports/summary' + (month ? '?month=' + encodeURIComponent(month) : ''), {signal: controller.signal})
            .then(result => { if (!controller.signal.aborted) setSummary(result); })
            .catch(err => { if (!controller.signal.aborted) setSummaryError(err.message || 'Financial summary unavailable'); })
            .finally(() => { if (!controller.signal.aborted) setSummaryLoading(false); });
        api('reports/arrears', {signal: controller.signal})
            .then(result => { if (!controller.signal.aborted) setArrears(result); })
            .catch(err => { if (!controller.signal.aborted) setArrearsError(err.message || 'Arrears report unavailable'); })
            .finally(() => { if (!controller.signal.aborted) setArrearsLoading(false); });
        return () => controller.abort();
    }, [month, revision]);
    return <section className="page"><span className="eyebrow">FINANCIAL OVERSIGHT</span><h1>Reports</h1>
    <p>Invoice-period reporting. Payments applied to an invoice are not necessarily cash received in the selected month.</p>
    <div className="kats-report-toolbar"><label className="kats-report-year">Invoice period
      <input type="month" value={month} onChange={e => setMonth(e.target.value)}/></label>
      <button type="button" className="outline-button" onClick={() => setRevision(n => n + 1)}>Refresh reports</button></div>
    {summaryError && <div className="error" role="alert">Financial summary: {summaryError}
      <button type="button" className="outline-button small" onClick={() => setRevision(n => n + 1)}>Retry</button></div>}
    {summaryLoading && <p role="status" className="data-loading">Loading financial report…</p>}
    {summary && <><div className="stat-grid">
      {[['Invoiced UGX', summary.billed_ugx], ['Applied to invoices UGX', summary.applied_to_invoices_ugx],
                ['Outstanding UGX', summary.outstanding_on_invoices_ugx], ['Period expenses UGX', summary.expenses_in_period_ugx],
                ['Occupied units', summary.occupied_units], ['Occupancy %', summary.occupancy_percent]].map(([label, value]) => <div key={label} className="stat"><small>{label}</small><strong>{typeof value === 'number' ? value.toLocaleString('en-UG') : value}</strong></div>)}
    </div><p className="note">{String(summary.methodology)}</p></>}
    {!summaryLoading && !summaryError && !summary && <p role="status" className="empty">No financial summary for the selected period.</p>}
    <section aria-labelledby="kats-arrears-report-title" className="quick">
      <h2 id="kats-arrears-report-title">Overdue rent</h2>
      {arrearsLoading && <p role="status">Loading overdue rent…</p>}
      {arrearsError && <div role="alert" className="error">{arrearsError}
        <button type="button" className="outline-button small" onClick={() => setRevision(n => n + 1)}>Retry</button></div>}
      {arrears && <><p>{arrears.overdue_invoices} overdue invoice(s) · UGX {Number(arrears.total_ugx || 0).toLocaleString('en-UG')}</p>
        <div className="stat-grid">{Object.entries(arrears.ageing_ugx || {}).map(([label, value]) =>
          <div className="stat" key={label}><small>{label.replaceAll('_', ' ')}</small>
            <strong>UGX {Number(value || 0).toLocaleString('en-UG')}</strong></div>)}</div></>}
      {!arrearsLoading && !arrearsError && !arrears && <p role="status">No overdue rent data available.</p>}
    </section>
    <div className="quick"><h2>Exports</h2><a className="button" href="/api/v1/reports/export/invoices.csv">Download invoice CSV</a> <a className="button" href="/api/v1/reports/export/invoices.xlsx">Download invoice Excel</a> <Link to="/statements" className="button">Tenant statements</Link></div>
  </section>;
}

function TenantHome() {
    const [lease, setLease] = useState(null);
    const [error, setError] = useState('');
    const [loading, setLoading] = useState(true);
    useEffect(() => {
        let active = true;
        api('tenant/lease').then(result => {
            if (active) setLease(result.lease || null);
        }).catch(err => {
            if (active) setError(apiErrorDetails(err));
        }).finally(() => {
            if (active) setLoading(false);
        });
        return () => { active = false; };
    }, []);
    const supportNumber = (import.meta.env.VITE_SUPPORT_WHATSAPP || '').replace(/[^0-9]/g, '');
    return <section className="page kats-dashboard-flow kats-tenant-dashboard">
      <header className="kats-overview-head kats-dash-hero">
        <div><span className="eyebrow">TENANT OPERATIONS</span>
          <h1>Welcome home.</h1>
          <p>Notices, property care, tenancy records, and requests to your property team.</p></div>
        <VictoryLink to="/maintenance" label="Raise an issue" winText="Get support"/>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      <section className="kats-dash-steps" aria-labelledby="kats-tenant-next">
        <h2 id="kats-tenant-next">Your workspace</h2>
        <div className="kats-action-grid">
          <Link to="/communications" className="kats-action-card">
            <span className="kats-action-number">01 · STAY INFORMED</span>
            <strong>Notices & messages</strong>
            <span>Read and acknowledge communications from your landlord.</span>
            <ArrowRight size={18}/></Link>
          <Link to="/maintenance" className="kats-action-card">
            <span className="kats-action-number">02 · PROPERTY CARE</span>
            <strong>Raise or track an issue</strong>
            <span>Report a fault and follow maintenance progress.</span>
            <ArrowRight size={18}/></Link>
          <Link to="/invoices" className="kats-action-card">
            <span className="kats-action-number">03 · BILLS</span>
            <strong>My bills and due dates</strong>
            <span>See rent, utilities, other charges, and outstanding balances.</span>
            <ArrowRight size={18}/></Link>
          <Link to="/utilities" className="kats-action-card">
            <span className="kats-action-number">04 · UTILITIES</span>
            <strong>Utility records</strong>
            <span>Review meter readings and utility charges linked to your tenancy.</span>
            <ArrowRight size={18}/></Link>
        </div>
      </section>
      <details className="kats-workflow-disclosure kats-lease-disclosure">
        <summary>My tenancy and home details <span>Property, unit, rent and agreement dates</span></summary>
        {loading ? <p role="status">Loading tenancy…</p> : lease
          ? <div className="kats-lease-summary">
              <div><small>PROPERTY</small><strong>{lease.property_name || 'Your property'}</strong></div>
              <div><small>UNIT</small><strong>{lease.room_number || lease.room_id}</strong></div>
              <div><small>MONTHLY RENT</small><strong>UGX {Number(lease.rent_ugx || 0).toLocaleString('en-UG')}</strong></div>
              <div><small>AGREEMENT ENDS</small><strong>{lease.end_date}</strong></div>
            </div> : <p>No active tenancy agreement is linked to your account.</p>}
        <Link to="/documents">View tenancy agreement and records <ArrowRight size={15}/></Link>
      </details>
      {supportNumber && <p className="note">Need help? <a href={'https://wa.me/' + supportNumber}
        target="_blank" rel="noopener noreferrer">Contact the help desk on WhatsApp</a>.</p>}
    </section>;
}
function CaretakerHome() {
    const [summary, setSummary] = useState(null);
    const [error, setError] = useState('');
    useEffect(() => { api('caretaker/dashboard').then(setSummary).catch(err => setError(String(err))); }, []);
    return <section className="page"><span className="eyebrow">CARETAKER PORTAL</span><h1>My assigned rooms</h1><p>Only assigned rooms and their tasks are visible.</p>
    {error && <p role="alert" className="error">{error}</p>}
    {summary ? <div className="stat-grid">
      <div className="stat"><small>Assigned rooms</small><strong>{summary.assigned_rooms}</strong></div>
      <div className="stat"><small>Open maintenance</small><strong>{summary.open_maintenance}</strong></div>
      <div className="stat"><small>Cash awaiting approval</small><strong>{summary.pending_cash}</strong></div>
    </div> : <p>Loading assigned work…</p>}
    <div className="quick"><Link to="/rooms">Rooms</Link><Link to="/maintenance">Maintenance</Link><Link to="/payments">Cash records</Link></div>
  </section>;
}
function Portal({ user, logout, systemReady }) {
    const location = useLocation();
    const page = location.pathname.slice(1);
    const canOperate = roles.includes(user.role);
    const nav = canOperate
        ? ['dashboard', 'properties', 'rooms', 'tenants', 'leases', 'renewals',
           ...(user.role === 'OWNER' || user.role === 'MANAGER' || user.role === 'SUPER_ADMIN'
             ? ['communications'] : []),
           'invoices', 'payments', 'utilities', 'maintenance', 'maintenance-aging',
           'preventive-maintenance', 'disputes', 'expenses', 'expense-approvals',
           'reports', 'trends', 'arrears',
           ...(user.role === 'OWNER' || user.role === 'SUPER_ADMIN'
             ? ['quickbooks'] : []),
           ...(user.role === 'OWNER' || user.role === 'SUPER_ADMIN' || user.role === 'ACCOUNTANT'
             ? ['finance-health', 'journal-control', 'general-ledger', 'bank-reconciliation',
                'statements', 'receipts', 'mobile-money', 'efris'] : []),
           'work-orders', 'documents', 'notifications', 'profile', 'privacy-requests', 'security',
           ...(user.role === 'OWNER' || user.role === 'SUPER_ADMIN'
             ? ['settings', 'users', 'invitations', 'permissions', 'legal', 'audit', 'inquiries'] : []),
           ...(user.role === 'OWNER' || user.role === 'SUPER_ADMIN' || user.role === 'MANAGER'
             ? ['assignments'] : [])]
        : user.role === 'CARETAKER'
          ? ['dashboard', 'rooms', 'utilities', 'maintenance', 'work-orders',
             'documents', 'notifications', 'profile', 'privacy-requests', 'security']
          : ['dashboard', 'invoices', 'payments', 'utilities', 'maintenance', 'disputes',
             'communications', 'documents', 'mobile-money', 'receipts', 'notifications', 'profile',
             'privacy-requests', 'security'];
    const viewResource = user.role === 'CARETAKER' ? CARETAKER_RESOURCES[page] : RESOURCES[page];
    const pageTitle = page.replaceAll('-', ' ').replace(/^./, c => c.toUpperCase());
    return <div className="portal">
    <WorkspaceNavigation pages={nav} active={page} user={user} onLogout={logout}/>
    <div className="portal-main">
      <header className="portal-bar">
        <div className="portal-location">
          <span>Workspace <span aria-hidden="true">/</span> {pageTitle}</span>
          <strong>{pageTitle}</strong>
        </div>
        <div className="portal-header-tools"><QuickActionsPalette pages={nav}/><NotificationCenter key={user.id} accountId={user.id}/><CheckAppUpdatesButton/><span className={'portal-system-state ' + (systemReady === true ? 'is-connected' : systemReady === false ? 'is-disconnected' : '')} role="status"><span className="portal-status-dot" aria-hidden="true"/>{systemReady === null ? 'Checking API' : systemReady ? 'System connected' : 'API unavailable'}</span><div className="portal-identity" title={user.full_name}>
          <span className="identity-avatar" aria-hidden="true">{user.full_name.trim().charAt(0).toUpperCase()}</span>
          <span><strong>{user.full_name}</strong><small>{user.role.replaceAll('_', ' ')}</small></span>
        </div></div>
      </header>
      <main className="portal-content" data-view={page} key={page}>
        {page !== "dashboard" && page !== "more" && <WorkspaceSectionTabs pages={nav} active={page} role={user.role}/>}
        <Suspense fallback={<p className="data-loading" role="status">Opening workspace…</p>}>{page === 'more' ? <section className="page"><span className="eyebrow">YOUR WORKSPACE</span><h1>More</h1><div className="quick">{nav.map(key => <Link key={key} to={'/' + key}>{key[0].toUpperCase() + key.slice(1)}</Link>)}</div><button className="button" onClick={logout}>Sign out</button></section> : page === 'statements' && nav.includes(page) ? (user.role === 'TENANT' ? <TenantStatementSelfPage /> : <TenantStatementsPage />) :
            page === 'receipts' && nav.includes(page) ? <><ReceiptsPage />{user.role === 'TENANT' && <RentAdvances user={user}/>}</> :
                page === 'utilities' && nav.includes(page) ? <UtilitiesPage role={user.role}/> :
                page === 'privacy-requests' && nav.includes(page) ? <PrivacyRequestsPage role={user.role}/> :
                page === 'disputes' && nav.includes(page) ? <DisputesPage role={user.role}/> :
                page === 'preventive-maintenance' && nav.includes(page) ? <PreventiveMaintenancePage role={user.role}/> :
                page === 'notifications' && nav.includes(page) ? <NotificationsPage /> :
                page === 'communications' && nav.includes(page) ? <CommunicationsPage user={user}/> :
                page === 'invoices' && nav.includes(page) ? <InvoicesPage user={user}/> :
                page === 'quickbooks' && nav.includes(page) ? <QuickBooksPage user={user}/> :
                page === 'profile' && nav.includes(page) ? <ProfilePage user={user}/> :
                page === 'inspections' && nav.includes(page) ? <InspectionsPage user={user}/> :
                    page === 'mobile-money' && nav.includes(page) ? <MobileMoneyPage /> : page === 'efris' && nav.includes(page) ? <FiscalPage /> :
                        page === 'documents' && nav.includes(page) ? <DocumentsPage /> : page === 'legal' && nav.includes(page) ? <LegalAdminPage /> :
                            page === 'audit' && nav.includes(page) ? <AuditPage /> : page === 'inquiries' && nav.includes(page) ? <ContactInboxPage /> :
                                page === 'invitations' && nav.includes(page) ? <InvitationsPage /> :
                                    page === 'proration' && nav.includes(page) ? <ProrationPage role={user.role}/> :
                                        page === 'expense-approvals' && nav.includes(page) ? <ExpenseApprovalsPage role={user.role}/> :
                                            page === 'trends' && nav.includes(page) ? <AnnualTrendsPage /> :
                                                page === 'permissions' && nav.includes(page) ? <PermissionMatrixPage user={user}/> :
                                                    page === 'room-placement' && nav.includes(page) ? <RoomPlacementPage /> :
                                                        page === 'portfolio-editor' && nav.includes(page) ? <PortfolioEditPage /> :
                                                            page === 'renewals' && nav.includes(page) ? <RenewalsPage role={user.role}/> : page === 'deposits' && nav.includes(page) ? <DepositsPage user={user}/> :
                                                                page === 'work-orders' && nav.includes(page) ? <WorkOrdersPage user={user}/> :
                                                                    page === 'settings' && nav.includes(page) ? <SettingsAdminPage /> : page === 'security' && nav.includes(page) ? <SecurityPage onSignedOut={logout}/> :
                                                                        page === 'search' ? <WorkspaceSearchPage /> : page === 'maintenance-aging' && nav.includes(page) ? <MaintenanceAgingPage /> : page === 'assets' && nav.includes(page) ? <AssetsPage user={user} /> : page === 'arrears' && nav.includes(page) ? <ArrearsPage /> : page === 'finance-health' && nav.includes(page) ? <FinanceHealthPage /> : page === 'journal-control' && nav.includes(page) ? <JournalControlPage /> : page === 'general-ledger' && nav.includes(page) ? <GeneralLedgerPage user={user}/> : page === 'bank-reconciliation' && nav.includes(page) ? <BankReconciliationPage user={user}/> : page === 'reports' && canOperate ? <ReportsPage /> : page === 'dashboard' ? (canOperate ? <Dashboard user={user}/> : user.role === 'TENANT' ? <TenantHome /> : user.role === 'CARETAKER' ? <CaretakerHome /> : <div className="page"><h1>Workspace</h1><p>Your role does not yet have an assigned operational portal.</p></div>) : viewResource && nav.includes(page) ? <ResourcePage resource={viewResource} user={user}/> : <div className="page"><h1>Access restricted</h1><p>This area is not available to your account.</p></div>}</Suspense></main>
      <div className="portal-footnote"><span>© {new Date().getFullYear()} KATS Property Management</span><nav aria-label="Workspace legal and support"><Link to="/privacy">Privacy</Link><Link to="/terms">Terms</Link><Link to="/data-protection">Data protection</Link><Link to="/request-access">Request access</Link></nav></div>
    </div>
  </div>;
}
export default function App() {
    const [user, setUser] = useState(null);
    const [ready, setReady] = useState(false);
    const [online, setOnline] = useState(navigator.onLine);
    // A successful Vite HTML fallback must never count as backend readiness.
    // Only Flask's JSON response plus request ID confirms API ↔ DB availability.
    const [systemReady, setSystemReady] = useState(null);
    useEffect(() => {
        // Public pages do not need a database readiness probe. Keep the API
        // warm only once a verified user opens the private workspace.
        if (!user) {
            setSystemReady(null);
            return undefined;
        }
        let active = true;
        const check = async () => {
            try {
                const response = await fetch('/readyz', { cache: 'no-store', signal: AbortSignal.timeout(5000) });
                const result = await response.json();
                if (active) setSystemReady(response.ok && result.status === 'ready'
                    && Boolean(response.headers.get('X-Request-ID')));
            } catch {
                if (active) setSystemReady(false);
            }
        };
        void check();
        const wake = () => { if (!document.hidden && navigator.onLine) void check(); };
        const id = window.setInterval(wake, 90000);
        window.addEventListener('online', wake);
        document.addEventListener('visibilitychange', wake);
        return () => {
            active = false;
            window.clearInterval(id);
            window.removeEventListener('online', wake);
            document.removeEventListener('visibilitychange', wake);
        };
    }, [user]);

    const navigate = useNavigate();
    const location = useLocation();
    useEffect(() => {
        document.getElementById('kats-boot-shell')?.remove();
    }, []);
    useEffect(() => {
        let active = true;
        api('auth/me').then(payload => {
            if (active) setUser(payload.user);
        }).catch(() => {
            // Public pages remain usable when the API or database is cold.
        }).finally(() => {
            if (active) setReady(true);
        });
        return () => { active = false; };
    }, []);
    useEffect(() => {
        const expired = () => setUser(null);
        window.addEventListener('kats:session-expired', expired);
        return () => window.removeEventListener('kats:session-expired', expired);
    }, []);
    useEffect(() => { const update = () => setOnline(navigator.onLine); window.addEventListener('online', update); window.addEventListener('offline', update); return () => { window.removeEventListener('online', update); window.removeEventListener('offline', update); }; }, []);
    function logout() { api('auth/logout', { method: 'POST' }).catch(() => { }).finally(() => { setUser(null); navigate('/'); }); }
    const protectedRoots = new Set([
      'dashboard','properties','buildings','floors','rooms','room-placement','portfolio-editor',
      'tenants','leases','proration','invoices','payments','utilities','maintenance',
      'maintenance-aging','assets','expenses','expense-approvals','reports','trends','arrears',
      'finance-health','journal-control','general-ledger','bank-reconciliation','search','statements',
      'receipts','users','invitations','permissions','assignments','notifications','inspections',
      'renewals','deposits','work-orders','settings','mobile-money','efris','quickbooks','profile','documents','legal',
      'audit','inquiries','privacy-requests','disputes','preventive-maintenance','security','more'
    ]);
    const firstSegment = location.pathname.split('/').filter(Boolean)[0] || '';
    const protectedPath = protectedRoots.has(firstSegment) ||
      ['tenant','caretaker','admin'].includes(firstSegment);
    const overlays = <><AppUpdateNotice/><PwaInstallNotice/>{!online && <div className="offline" role="status">Offline. Reconnect to view private records.</div>}</>;
    if (!ready && protectedPath) {
        return <>{overlays}<div className="loading" role="status">Checking your secure session…</div></>;
    }
    return <>{overlays}<Suspense fallback={<div className="loading" role="status">Opening page…</div>}><Routes>
    <Route element={<PublicShell user={user} logout={logout}/>}>
      <Route path="/" element={<LandingPage user={user}/>}/>
      <Route path="/features" element={<Navigate to="/#capabilities" replace/>}/>
      <Route path="/how-it-works" element={<Navigate to="/#workflow" replace/>}/>
      <Route path="/about" element={<Navigate to="/#about" replace/>}/>
      <Route path="/request-access" element={<RequestAccessPage/>}/>
      <Route path="/image-attributions" element={<ImageAttributionsPage/>}/>
      <Route path="/contact" element={<Navigate to="/request-access" replace/>}/>
      <Route path="/pricing" element={<Navigate to="/request-access" replace/>}/>
      <Route path="/login" element={user ? <Navigate to="/dashboard" replace/> : <Login onSuccess={setUser}/>}/>
      <Route path="/forgot-password" element={<ForgotPasswordPage/>}/>
      <Route path="/reset-password" element={<CompleteAccountLinkPage kind="reset"/>}/>
      <Route path="/account/activate" element={<CompleteAccountLinkPage kind="invitation"/>}/>
      {['privacy','terms','cookies','refund','data-protection','acceptable-use','disclaimer','accessibility'].map(slug=>
        <Route key={slug} path={'/'+slug} element={<LegalPage slug={slug}/>}/>
      )}
    </Route>
    {['dashboard', 'properties', 'buildings', 'floors', 'rooms', 'room-placement', 'portfolio-editor', 'tenants', 'leases', 'proration', 'invoices', 'payments', 'utilities', 'maintenance', 'maintenance-aging', 'assets', 'expenses', 'expense-approvals', 'reports', 'trends', 'arrears', 'finance-health', 'journal-control', 'general-ledger', 'bank-reconciliation', 'search', 'statements', 'receipts', 'users', 'invitations', 'permissions', 'assignments', 'notifications', 'inspections', 'renewals', 'deposits', 'work-orders', 'settings', 'mobile-money', 'efris', 'documents', 'legal', 'audit', 'inquiries', 'privacy-requests', 'disputes', 'preventive-maintenance', 'communications', 'quickbooks', 'profile', 'security', 'more'].map(path => <Route key={path} path={'/' + path} element={user ? <Portal user={user} logout={logout} systemReady={systemReady}/> : <Navigate to="/login" replace/>}/>)}
    {['dashboard', 'payments', 'invoices', 'receipts', 'maintenance', 'lease', 'profile'].map(path => <Route key={'tenant-' + path} path={'/tenant/' + path} element={<Navigate to={path === 'lease' ? '/dashboard' : path === 'profile' ? '/profile' : '/' + path} replace/>}/>)}
    {['dashboard', 'rooms', 'maintenance', 'inspections', 'payments', 'profile'].map(path => <Route key={'caretaker-' + path} path={'/caretaker/' + path} element={<Navigate to={path === 'profile' ? '/profile' : '/' + path} replace/>}/>)}
    {['users', 'roles', 'permissions', 'integrations', 'efris', 'payments', 'audit-logs', 'legal-pages', 'system-settings'].map(path => <Route key={'admin-' + path} path={'/admin/' + path} element={<Navigate to={path === 'audit-logs' ? '/audit' : path === 'legal-pages' ? '/legal' : path === 'system-settings' ? '/security' :
                    path === 'integrations' ? '/efris' : path === 'roles' || path === 'permissions' ? '/permissions' : '/' + path} replace/>}/>)}
    <Route path="*" element={<NotFoundPage/>}/>
  </Routes></Suspense></>;
}
