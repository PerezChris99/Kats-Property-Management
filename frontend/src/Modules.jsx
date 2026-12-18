import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from './lib/api';
const err = (e) => e instanceof Error ? e.message : 'An unexpected error occurred';
const txt = (v) => String(v ?? '—');
const money = (v) => 'UGX ' + Number(v || 0).toLocaleString('en-UG');
function Notice({ error }) { return error ? <p role="alert" className="error">{error}</p> : null; }
function Empty({ children }) { return <p className="empty">{children}</p>; }
async function getRows(path) { const res = await api(path); return (res.items || []); }
export function NotificationsPage() {
    const [rows, setRows] = useState([]);
    const [error, setError] = useState('');
    const [loading, setLoading] = useState(true);
    const load = useCallback(async () => {
        try {
            const result = await api('notifications');
            setRows(result.items || []);
            setError('');
            window.dispatchEvent(new Event('kats:notifications-updated'));
        } catch (e) { setError(err(e)); }
        finally { setLoading(false); }
    }, []);
    useEffect(() => { void load(); }, [load]);
    async function read(id) {
        try {
            await api('notifications/' + id + '/read', { method: 'POST' });
            setRows(current => current.map(item =>
                item.id === id ? { ...item, read_at: new Date().toISOString() } : item));
            window.dispatchEvent(new Event('kats:notifications-updated'));
        } catch (e) { setError(err(e)); }
    }
    const unread = rows.filter(item => !item.read_at).length;
    return <section className="page">
        <span className="eyebrow">IN-APP UPDATES</span>
        <h1>Notifications</h1>
        <p>Incoming maintenance, rent, account and review updates appear here. Enable
            the speaker in the workspace header for a gentle sound while the app is open.</p>
        <div className="kats-notification-page-tools">
            <span role="status">{unread ? `${unread} unread in this page` : 'All visible notifications read'}</span>
            <button type="button" className="outline-button" onClick={() => void load()}>Refresh</button>
        </div>
        <Notice error={error}/>
        {loading ? <p role="status">Loading notifications…</p> :
        !rows.length ? <Empty>No notifications yet.</Empty> :
        <div className="module-list">{rows.map(row =>
            <article key={txt(row.id)}
                className={'module-card ' + (!row.read_at ? 'kats-notification-unread' : '')}>
                <h2>{txt(row.title)}</h2>
                <p>{txt(row.body)}</p>
                <small>{row.created_at ? new Date(row.created_at).toLocaleString('en-UG') : ''}</small>
                {!row.read_at && <button type="button" className="outline-button"
                    onClick={() => void read(txt(row.id))}>Mark as read</button>}
            </article>)}
        </div>}
    </section>;
}
export function InspectionsPage({ user }) {
    const [rows, setRows] = useState([]), [leases, setLeases] = useState([]);
    const [values, setValues] = useState({ lease_id: '', kind: 'MOVE_IN', observed_on: '', condition_notes: '', damage_estimate_ugx: '0' });
    const [error, setError] = useState(''), [notice, setNotice] = useState(''), [busy, setBusy] = useState(false);
    const load = useCallback(() => getRows('inspections').then(setRows).catch(e => setError(err(e))), []);
    useEffect(() => { void load(); if (user.role !== 'TENANT')
        getRows(user.role === 'CARETAKER' ? 'caretaker/leases' : 'leases').then(setLeases).catch(() => { }); }, [load, user.role]);
    async function submit(e) {
        e.preventDefault();
        setBusy(true);
        setError('');
        setNotice('');
        try {
            await api('inspections', { method: 'POST', body: JSON.stringify({ ...values, damage_estimate_ugx: Number(values.damage_estimate_ugx) }) });
            setNotice('Inspection recorded');
            await load();
        }
        catch (e) {
            setError(err(e));
        }
        finally {
            setBusy(false);
        }
    }
    return <section className="page"><span className="eyebrow">PROPERTY LIFECYCLE</span><h1>Inspections</h1><p>Move-out inspections must be recorded before closing a lease. Photos require configured private storage.</p><Notice error={error}/>{notice && <p role="status">{notice}</p>}
    {user.role !== 'TENANT' && <form className="resource-form" onSubmit={submit}><h2>Record inspection</h2><div className="fields"><label>Lease<select required value={values.lease_id} onChange={e => setValues({ ...values, lease_id: e.target.value })}><option value="">Choose lease</option>{leases.map(l => <option key={txt(l.id)} value={txt(l.id)}>{txt(l.room_id)} · {txt(l.tenant_id)}</option>)}</select></label>
      <label>Inspection type<select value={values.kind} onChange={e => setValues({ ...values, kind: e.target.value })}><option>MOVE_IN</option><option>MOVE_OUT</option><option>ROUTINE</option></select></label>
      <label>Observed on<input required type="date" value={values.observed_on} onChange={e => setValues({ ...values, observed_on: e.target.value })}/></label>
      <label>Estimated damages (UGX)<input type="number" min="0" value={values.damage_estimate_ugx} onChange={e => setValues({ ...values, damage_estimate_ugx: e.target.value })}/></label></div>
      <label>Condition / checklist<textarea required rows={4} value={values.condition_notes} onChange={e => setValues({ ...values, condition_notes: e.target.value })}/></label><button className="button" disabled={busy}>{busy ? 'Saving…' : 'Record inspection'}</button></form>}
    <h2>History</h2>{!rows.length ? <Empty>No inspections recorded.</Empty> : <div className="module-list">{rows.map(i => <article className="module-card" key={txt(i.id)}><strong>{txt(i.kind)} · {txt(i.observed_on)}</strong><p>{txt(i.condition_notes)}</p><small>Damage estimate: {money(i.damage_estimate_ugx)}</small></article>)}</div>}</section>;
}
export function MobileMoneyPage() {
    const [invoices, setInvoices] = useState([]), [payment, setPayment] = useState(null);
    const [reference, setReference] = useState(''), [busy, setBusy] = useState(false), [error, setError] = useState(''), [message, setMessage] = useState('');
    const [form, setForm] = useState({ invoice_id: '', charge_type: 'UNALLOCATED', amount_ugx: '', msisdn: '', provider: 'MTN_MOMO' });
    const [chargeOptions, setChargeOptions] = useState([{ value: 'UNALLOCATED', label: 'Unallocated legacy balance' }]);
    const [command, setCommand] = useState(() => crypto.randomUUID());
    useEffect(() => { getRows('invoices').then(setInvoices).catch(e => setError(err(e))); }, []);
    async function selectInvoice(invoiceId) {
        setForm(current => ({ ...current, invoice_id: invoiceId, charge_type: 'UNALLOCATED' }));
        setChargeOptions([{ value: 'UNALLOCATED', label: 'Unallocated legacy balance' }]);
        if (!invoiceId) return;
        try {
            const response = await api('invoices/' + encodeURIComponent(invoiceId) + '/lines');
            const values = [...new Set((response.items || [])
                .map(line => txt(line.charge_type)).filter(Boolean))];
            const options = values.map(value => ({
                value, label: value.replaceAll('_', ' ').toLowerCase()
                    .replace(/\b\w/g, char => char.toUpperCase()),
            }));
            if (!options.length) options.push({
                value: 'UNALLOCATED', label: 'Unallocated legacy balance',
            });
            setChargeOptions(options);
            setForm(current => ({ ...current, charge_type: options[0].value }));
        } catch (e) {
            setError(err(e));
        }
    }
    async function submit(e) {
        e.preventDefault();
        setBusy(true);
        setError('');
        setMessage('');
        try {
            const res = await api('payments/mobile/initiate', { method: 'POST', body: JSON.stringify({ ...form, amount_ugx: Number(form.amount_ugx), idempotency_key: command }) });
            setPayment(res.payment);
            setReference(txt(res.provider_reference));
            setMessage(txt(res.notice) || 'Pending provider response');
        }
        catch (e) {
            setError(err(e));
        }
        finally {
            setBusy(false);
        }
    }
    async function verify() {
        if (!payment)
            return;
        setBusy(true);
        setError('');
        try {
            const res = await api('payments/mobile/' + payment.id + '/verify', { method: 'POST' });
            setMessage('Verification: ' + txt(res.result.state) + '. ' + (res.result.credited ? 'Invoice credited.' : 'No funds applied to invoice.'));
            const update = await api('payments/mobile/' + payment.id);
            setPayment(update.payment);
        }
        catch (e) {
            setError(err(e));
        }
        finally {
            setBusy(false);
        }
    }
    return <section className="page"><span className="eyebrow">RENT COLLECTION</span><h1>Mobile money</h1><p>MTN MoMo and Airtel Money are enabled only after provider onboarding. A payment prompt is never proof of settlement.</p><Notice error={error}/>{message && <p role="status" className="module-card">{message}</p>}
  <form className="resource-form" onSubmit={submit}><h2>Request payment</h2><div className="fields">
  <label>Invoice<select required value={form.invoice_id} onChange={e => void selectInvoice(e.target.value)}><option value="">Select invoice</option>{invoices.filter(i => !['PAID', 'VOID', 'CREDITED'].includes(txt(i.status))).map(i => <option key={txt(i.id)} value={txt(i.id)}>{txt(i.invoice_number)} · {money(Number(i.total_ugx) - Number(i.paid_ugx) - Number(i.credit_ugx || 0))} outstanding</option>)}</select></label>
  <label>Payment reason<select required value={form.charge_type}
    onChange={e => setForm({ ...form, charge_type: e.target.value })}>
    {chargeOptions.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
  </select></label>
  <label>Network<select value={form.provider} onChange={e => setForm({ ...form, provider: e.target.value })}><option value="MTN_MOMO">MTN MoMo</option><option value="AIRTEL_MONEY">Airtel Money</option></select></label>
  <label>Amount UGX<input required type="number" min="1" value={form.amount_ugx} onChange={e => setForm({ ...form, amount_ugx: e.target.value })}/></label>
  <label>Phone (256...)<input required inputMode="tel" pattern="256[37][0-9]{8}" value={form.msisdn} onChange={e => setForm({ ...form, msisdn: e.target.value })}/></label></div>
  <button className="button" disabled={busy}>{busy ? 'Contacting provider…' : 'Send payment prompt'}</button>
  </form>{payment && <div className="module-card"><h2>Transaction status</h2><p>State: <strong>{txt(payment.status)}</strong></p><p>Payment reason: {txt(payment.charge_type).replaceAll('_', ' ')}</p><p>Provider reference: {reference || '—'}</p>
   <button className="button" disabled={busy} onClick={verify}>{busy ? 'Checking…' : 'Verify with provider'}</button>
   <button className="outline-button" onClick={() => { setPayment(null); setCommand(crypto.randomUUID()); setMessage(''); }}>New payment request</button></div>}</section>;
}
export function FiscalPage() {
    const [rows, setRows] = useState([]), [invoices, setInvoices] = useState([]);
    const [invoiceId, setInvoiceId] = useState(''), [error, setError] = useState(''), [busy, setBusy] = useState(false), [notice, setNotice] = useState('');
    const load = useCallback(() => getRows('efris').then(setRows).catch(e => setError(err(e))), []);
    useEffect(() => { void load(); getRows('invoices').then(setInvoices).catch(() => { }); }, [load]);
    async function submit(e) {
        e.preventDefault();
        setBusy(true);
        setError('');
        try {
            const result = await api('efris/queue', { method: 'POST', body: JSON.stringify({ invoice_id: invoiceId }) });
            setNotice(txt(result.notice || 'Submission already queued'));
            await load();
        }
        catch (e) {
            setError(err(e));
        }
        finally {
            setBusy(false);
        }
    }
    return <section className="page"><span className="eyebrow">UGANDA REVENUE AUTHORITY</span><h1>EFRIS fiscalization</h1><p>Submission records are not fiscal documents until URA accepts them and assigns a fiscal document number.</p>
    <Notice error={error}/>{notice && <p role="status">{notice}</p>}
    <form className="resource-form" onSubmit={submit}><h2>Queue eligible invoice</h2><label>Invoice<select required value={invoiceId} onChange={e => setInvoiceId(e.target.value)}><option value="">Select invoice</option>{invoices.filter(i => i.status !== 'VOID').map(i => <option value={txt(i.id)} key={txt(i.id)}>{txt(i.invoice_number)}</option>)}</select></label><button className="button" disabled={busy}>{busy ? 'Queueing…' : 'Queue fiscalization'}</button></form>
    <h2>Submission history</h2>{!rows.length ? <Empty>No fiscalization records.</Empty> : <div className="module-list">{rows.map(row => <article className="module-card" key={txt(row.id)}><h3>{txt(row.document_type)} · {txt(row.state)}</h3><p>Invoice: {txt(row.invoice_id)}</p>{row.payment_id && <p>Verified payment: {txt(row.payment_id)}</p>}
        <small>URA fiscal document: {txt(row.fiscal_document_number)}</small>
        {row.verification_url && <p><a href={row.verification_url} target="_blank" rel="noopener noreferrer">Verify fiscal document</a></p>}
        {row.last_error_code && <p className="note">Last adapter result: {txt(row.last_error_code)}</p>}</article>)}</div>}
  </section>;
}
export function LegalAdminPage() {
    const [rows, setRows] = useState([]), [error, setError] = useState(''), [message, setMessage] = useState('');
    const [busy, setBusy] = useState(false);
    const [values, setValues] = useState({ slug: 'privacy', title: 'Privacy Policy', content: '' });
    const load = useCallback(() => getRows('admin/legal-pages').then(setRows).catch(e => setError(err(e))), []);
    useEffect(() => { void load(); }, [load]);
    async function create(e) {
        e.preventDefault();
        setBusy(true);
        setError('');
        try {
            await api('admin/legal-pages', { method: 'POST', body: JSON.stringify(values) });
            setMessage('Version saved as draft. Publish after legal review.');
            await load();
        }
        catch (e) {
            setError(err(e));
        }
        finally {
            setBusy(false);
        }
    }
    async function publish(id) {
        if (!window.confirm('Publish this reviewed legal version publicly?'))
            return;
        try {
            await api('admin/legal-pages/' + id + '/publish', { method: 'POST' });
            await load();
        }
        catch (e) {
            setError(err(e));
        }
    }
    return <section className="page"><span className="eyebrow">CONTENT GOVERNANCE</span><h1>Legal pages</h1><p>Drafts are private until explicitly published. All legal copy requires client and legal approval.</p><Notice error={error}/>{message && <p role="status">{message}</p>}
    <form className="resource-form" onSubmit={create}><h2>Create legal version</h2><div className="fields">
      <label>Page<select value={values.slug} onChange={e => setValues({ ...values, slug: e.target.value })}><option value="privacy">Privacy</option><option value="terms">Terms</option><option value="cookies">Cookies</option><option value="refund">Refunds</option></select></label>
      <label>Title<input required value={values.title} onChange={e => setValues({ ...values, title: e.target.value })}/></label></div>
      <label>Full reviewed policy<textarea rows={12} required minLength={20} value={values.content} onChange={e => setValues({ ...values, content: e.target.value })}/></label>
      <button className="button" disabled={busy}>{busy ? 'Saving…' : 'Save new draft'}</button></form>
    <h2>Versions</h2>{!rows.length ? <Empty>No legal drafts yet.</Empty> : <div className="module-list">{rows.map(p => <article key={txt(p.id)} className="module-card"><strong>{txt(p.slug)} · v{txt(p.version)}</strong><p>{txt(p.title)} · {p.published ? 'Published' : 'Draft'}</p>{!p.published && <button className="outline-button" onClick={() => publish(txt(p.id))}>Publish reviewed version</button>}</article>)}</div>}
  </section>;
}
export function DocumentsPage() {
    const [rows, setRows] = useState([]), [error, setError] = useState(''), [message, setMessage] = useState(''), [busy, setBusy] = useState(false);
    const [file, setFile] = useState(null), [category, setCategory] = useState('LEASE'), [lease, setLease] = useState(''), [leases, setLeases] = useState([]);
    const load = useCallback(() => getRows('documents').then(setRows).catch(e => setError(err(e))), []);
    useEffect(() => { void load(); getRows('leases').then(setLeases).catch(() => { }); }, [load]);
    async function upload(e) {
        e.preventDefault();
        if (!file)
            return;
        setBusy(true);
        setError('');
        setMessage('');
        try {
            const p = await api('documents/presign', { method: 'POST', body: JSON.stringify({
                    filename: file.name, mime_type: file.type, size_bytes: file.size, category, lease_id: lease || undefined
                }) });
            const fields = new FormData();
            Object.entries(p.upload.fields).forEach(([key, val]) => fields.append(key, val));
            fields.append('file', file);
            const response = await fetch(p.upload.url, { method: 'POST', body: fields, credentials: 'omit' });
            if (!response.ok)
                throw new Error('Object storage rejected the upload');
            await api('documents/' + p.document.id + '/complete', { method: 'POST' });
            setMessage('Document uploaded and verified privately');
            setFile(null);
            await load();
        }
        catch (e) {
            setError(err(e));
        }
        finally {
            setBusy(false);
        }
    }
    async function download(id) {
        try {
            const r = await api('documents/' + encodeURIComponent(id) + '/download');
            if (typeof r.url !== 'string')
                throw new Error('Document URL unavailable');
            const parsed = new URL(r.url);
            if (parsed.protocol !== 'https:' || !parsed.hostname || parsed.username || parsed.password) {
                throw new Error('Document download URL is not a secure HTTPS URL');
            }
            window.open(parsed.href, '_blank', 'noopener,noreferrer');
        }
        catch (e) {
            setError(err(e));
        }
    }
    return <section className="page"><span className="eyebrow">PRIVATE STORAGE</span><h1>Documents</h1><p>PDF/JPG/PNG/WebP, maximum 8 MB. Signed uploads and downloads require configured private object storage.</p><Notice error={error}/>{message && <p role="status">{message}</p>}
    <form className="resource-form" onSubmit={upload}><h2>Upload secure document</h2><div className="fields">
      <label>Category<select value={category} onChange={e => setCategory(e.target.value)}><option>LEASE</option><option>ID</option><option>RECEIPT</option><option>INSPECTION</option><option>PAYMENT_PROOF</option><option>ROOM_PHOTO</option></select></label>
      <label>Lease (when applicable)<select value={lease} onChange={e => setLease(e.target.value)}><option value="">Not linked</option>{leases.map(l => <option value={txt(l.id)} key={txt(l.id)}>{txt(l.room_id)}</option>)}</select></label>
      <label>Choose file<input required type="file" accept=".pdf,.jpg,.jpeg,.png,.webp" onChange={e => setFile(e.target.files?.[0] || null)}/></label>
      </div><button className="button" disabled={busy || !file}>{busy ? 'Uploading…' : 'Upload privately'}</button></form>
    <h2>Saved documents</h2>{!rows.length ? <Empty>No private files available.</Empty> : <div className="module-list">{rows.map(r => <article className="module-card" key={txt(r.id)}><strong>{txt(r.filename)}</strong><p>{txt(r.category)} · {txt(r.status)}</p>{r.status === 'UPLOADED' && <button className="outline-button" onClick={() => download(txt(r.id))}>Open securely</button>}</article>)}</div>}
  </section>;
}
export function SecurityPage({ onSignedOut }) {
    const [values, setValues] = useState({ current_password: '', new_password: '', confirm: '' });
    const [error, setError] = useState(''), [busy, setBusy] = useState(false);
    async function change(e) {
        e.preventDefault();
        setError('');
        if (values.new_password !== values.confirm) {
            setError('New passwords do not match');
            return;
        }
        setBusy(true);
        try {
            await api('auth/change-password', { method: 'POST', body: JSON.stringify({
                    current_password: values.current_password, new_password: values.new_password
                }) });
            onSignedOut();
        }
        catch (e) {
            setError(err(e));
        }
        finally {
            setBusy(false);
        }
    }
    return <section className="page"><h1>Account security</h1><p>Changing your password signs out every active session, including other devices.</p><Notice error={error}/>
    <form className="resource-form" onSubmit={change}><label>Current password<input type="password" autoComplete="current-password" required value={values.current_password} onChange={e => setValues({ ...values, current_password: e.target.value })}/></label>
      <label>New password<input type="password" autoComplete="new-password" required minLength={12} value={values.new_password} onChange={e => setValues({ ...values, new_password: e.target.value })}/></label>
      <label>Confirm new password<input type="password" autoComplete="new-password" required minLength={12} value={values.confirm} onChange={e => setValues({ ...values, confirm: e.target.value })}/></label>
      <button className="button" disabled={busy}>{busy ? 'Updating…' : 'Update password and sign out'}</button></form></section>;
}
export function AuditPage() {
    const [rows, setRows] = useState([]), [error, setError] = useState('');
    useEffect(() => { getRows('audit').then(setRows).catch(e => setError(err(e))); }, []);
    return <section className="page"><span className="eyebrow">ACCOUNTABILITY</span><h1>Audit history</h1><Notice error={error}/>{!rows.length ? <Empty>No audit events in the first page.</Empty> : <div className="module-list">{rows.map(r => <article key={txt(r.id)} className="module-card"><strong>{txt(r.action)}</strong><p>{txt(r.target_type)} · {txt(r.target_id)}</p><small>{txt(r.created_at)}</small></article>)}</div>}</section>;
}
export function RenewalsPage({role}) {
    const [leases, setLeases] = useState([]), [history, setHistory] = useState([]);
    const [notices, setNotices] = useState([]), [noticeId, setNoticeId] = useState('');
    const [servedOn, setServedOn] = useState(''), [deliveryMethod, setDeliveryMethod] = useState('EMAIL');
    const [deliveryReference, setDeliveryReference] = useState('');
    const [selected, setSelected] = useState(''), [date, setDate] = useState(''), [amount, setAmount] = useState(''), [reason, setReason] = useState('');
    const [error, setError] = useState(''), [message, setMessage] = useState(''), [busy, setBusy] = useState(false);
    const load = useCallback(() => getRows('leases').then(setLeases).catch(e => setError(err(e))), []);
    useEffect(() => { void load(); }, [load]);
    useEffect(() => {
        setHistory([]);setNotices([]);setNoticeId('');
        if (!selected) return;
        getRows('leases/' + selected + '/amendments').then(setHistory).catch(e => setError(err(e)));
        getRows('leases/' + selected + '/notices').then(setNotices).catch(e => setError(err(e)));
    }, [selected]);
    const selectedLease = leases.find(l => l.id === selected);
    const effectiveDate = selectedLease?.end_date ? (() => {
        const d=new Date(selectedLease.end_date + 'T12:00:00Z');
        d.setUTCDate(d.getUTCDate()+1);
        return d.toISOString().slice(0,10);
    })() : '';
    async function recordNotice(e) {
        e.preventDefault();setBusy(true);setError('');setMessage('');
        try {
            const r=await api('leases/' + encodeURIComponent(selected) + '/notices',{
                method:'POST',body:JSON.stringify({
                    notice_type:'RENT_INCREASE',
                    served_on:servedOn,effective_on:effectiveDate,
                    proposed_rent_ugx:Number(amount),
                    delivery_method:deliveryMethod,delivery_reference:deliveryReference,
                    reason:reason || 'Notice of proposed rent increase'
                })
            });
            setNoticeId(r.notice.id);
            setNotices(await getRows('leases/' + selected + '/notices'));
            setMessage('Notice record saved. Keep proof of legal delivery; recording it is not proof of service.');
        }catch(e){setError(err(e))}finally{setBusy(false)}
    }
    async function submit(e) {
        e.preventDefault();
        setBusy(true);
        setError('');
        try {
            const fields = { new_end_date: date, reason };
            if (amount)
                fields.new_rent_ugx = Number(amount);
            if (noticeId)
                fields.rent_notice_id = noticeId;
            const res = await api('leases/' + selected + '/renew', { method: 'POST', body: JSON.stringify(fields) });
            setMessage('Lease renewed until ' + txt(res.lease.end_date) + '. New terms take effect on ' + txt(res.amendment.effective_date) + '.');
            await load();
            setHistory(await getRows('leases/' + selected + '/amendments'));
        }
        catch (e) {
            setError(err(e));
        }
        finally {
            setBusy(false);
        }
    }
    return <section className="page"><span className="eyebrow">LEASE HISTORY</span><h1>Renewals and amendments</h1><p>Future rent changes are effective-dated. Previous invoices and historical rent are preserved.</p><Notice error={error}/>{message && <p role="status">{message}</p>}
    {['OWNER','MANAGER','SUPER_ADMIN'].includes(role) && selected && <form className="resource-form" onSubmit={recordNotice}>
      <h2>Record rent-increase notice</h2><p>Default policy: at most 10% annually and evidence of service at least 60 days before the new rent takes effect. Contract-specific exceptions require independent review.</p>
      <div className="fields">
        <label>Notice served on<input type="date" value={servedOn} onChange={e=>setServedOn(e.target.value)} required/></label>
        <label>Delivery method<select value={deliveryMethod} onChange={e=>setDeliveryMethod(e.target.value)}>
          <option>EMAIL</option><option>IN_PERSON</option><option>REGISTERED_POST</option><option>SMS</option><option>OTHER</option>
        </select></label>
        <label>Delivery evidence reference<input value={deliveryReference} onChange={e=>setDeliveryReference(e.target.value)} required maxLength={300}/></label>
        <label>Proposed rent (UGX)<input type="number" min="1" required value={amount} onChange={e=>setAmount(e.target.value)}/></label>
        <label>Effective on<input type="date" readOnly value={effectiveDate}/></label>
      </div><button className="outline-button" disabled={busy}>{busy?'Saving notice…':'Record notice evidence'}</button>
    </form>}
    {['OWNER','MANAGER','SUPER_ADMIN'].includes(role) && <form className="resource-form" onSubmit={submit}><h2>Renew an active lease</h2><div className="fields">
      <label>Lease<select required value={selected} onChange={e => setSelected(e.target.value)}><option value="">Select active lease</option>{leases.filter(l => l.status === 'ACTIVE').map(l => <option value={txt(l.id)} key={txt(l.id)}>{txt(l.room_id)} · through {txt(l.end_date)}</option>)}</select></label>
      <label>New end date<input required type="date" value={date} onChange={e => setDate(e.target.value)}/></label>
      <label>New rent (UGX, optional)<input type="number" min="1" value={amount} onChange={e => setAmount(e.target.value)}/></label>
      <label>Reason<input required value={reason} onChange={e => setReason(e.target.value)}/></label>
      <label>Rent-increase notice (required if rent rises)<select value={noticeId} onChange={e=>setNoticeId(e.target.value)}>
        <option value="">No rent increase notice</option>{notices.filter(n=>n.notice_type==='RENT_INCREASE').map(n=><option value={txt(n.id)} key={txt(n.id)}>{txt(n.served_on)} · {money(n.proposed_rent_ugx)}</option>)}
      </select></label>
    </div><button className="button" disabled={busy}>{busy ? 'Renewing…' : 'Record renewal'}</button></form>}
    {selected && <><h2>Recorded notices</h2>{!notices.length ? <Empty>No legal notices recorded for this lease.</Empty> :
      <div className="module-list">{notices.map(n=><article key={txt(n.id)} className="module-card"><strong>{txt(n.notice_type)} · {money(n.proposed_rent_ugx)}</strong><p>Served {txt(n.served_on)}; effective {txt(n.effective_on)}</p><small>{txt(n.delivery_method)} · {txt(n.delivery_reference)}</small></article>)}</div>}</>}
    <h2>Rent history</h2>{history.length === 0 ? <Empty>Select a lease to view previous amendments.</Empty> : <div className="module-list">{history.map(h => <article className="module-card" key={txt(h.id)}><strong>{txt(h.effective_date)} · {money(h.new_rent_ugx)}</strong><p>Through {txt(h.new_end_date)}. {txt(h.reason)}</p></article>)}</div>}
  </section>;
}
export function DepositsPage({ user }) {
    const [rows, setRows] = useState([]), [leases, setLeases] = useState([]), [selected, setSelected] = useState('');
    const [balance, setBalance] = useState(null), [error, setError] = useState(''), [notice, setNotice] = useState(''), [busy, setBusy] = useState(false);
    const [key, setKey] = useState(() => crypto.randomUUID());
    const [form, setForm] = useState({ kind: 'HOLD', amount_ugx: '', reason: '', external_reference: '' });
    const isStaff = user.role !== 'TENANT' && user.role !== 'CARETAKER';
    const canReview = ['OWNER', 'ACCOUNTANT', 'SUPER_ADMIN'].includes(user.role);
    const load = useCallback(async () => {
        try {
            if (isStaff) {
                setRows(await getRows('deposits'));
                setLeases(await getRows('leases'));
            }
            else {
                const r = await api('tenant/lease');
                if (r.lease)
                    setLeases([r.lease]);
            }
        }
        catch (e) {
            setError(err(e));
        }
    }, [isStaff]);
    useEffect(() => { void load(); }, [load]);
    useEffect(() => { if (selected)
        api('deposits/leases/' + selected).then(r => setBalance(r.balance)).catch(e => setError(err(e))); }, [selected]);
    async function create(e) {
        e.preventDefault();
        setBusy(true);
        setError('');
        try {
            await api('deposits/movements', { method: 'POST', body: JSON.stringify({
                    lease_id: selected, ...form, amount_ugx: Number(form.amount_ugx), idempotency_key: key
                }) });
            setNotice('Deposit movement recorded for separate verification. No cash transfer was performed.');
            setKey(crypto.randomUUID());
            await load();
            const b = await api('deposits/leases/' + selected);
            setBalance(b.balance);
        }
        catch (e) {
            setError(err(e));
        }
        finally {
            setBusy(false);
        }
    }
    async function review(id, decision) {
        const reason = window.prompt('Evidence/review reason');
        if (!reason?.trim())
            return;
        setError('');
        try {
            await api('deposits/movements/' + id + '/review', { method: 'POST', body: JSON.stringify({ decision, reason }) });
            await load();
            if (selected) {
                const b = await api('deposits/leases/' + selected);
                setBalance(b.balance);
            }
        }
        catch (e) {
            setError(err(e));
        }
    }
    return <section className="page"><span className="eyebrow">SECURITY DEPOSITS</span><h1>Deposit accounting</h1><p>Held, withheld and refunded movements require separate staff approval and verified real-world evidence. Recording a refund does not send money.</p>
    <Notice error={error}/>{notice && <p role="status">{notice}</p>}
    <label style={{ maxWidth: 500 }}>Lease<select value={selected} onChange={e => setSelected(e.target.value)}><option value="">Select lease</option>{leases.map(l => <option key={txt(l.id)} value={txt(l.id)}>{txt(l.room_id)} · {txt(l.id)}</option>)}</select></label>
    {balance && <div className="stat-grid">{Object.entries(balance).map(([label, value]) => <div className="stat" key={label}><small>{label.replaceAll('_', ' ')}</small><strong>{money(value)}</strong></div>)}</div>}
    {isStaff && <form className="resource-form" onSubmit={create}><h2>Record movement for review</h2><div className="fields">
      <label>Movement<select value={form.kind} onChange={e => setForm({ ...form, kind: e.target.value })}><option>HOLD</option><option>REFUND</option><option>WITHHOLD</option></select></label>
      <label>Amount UGX<input required type="number" min="1" value={form.amount_ugx} onChange={e => setForm({ ...form, amount_ugx: e.target.value })}/></label>
      <label>External receipt or transfer reference<input value={form.external_reference} onChange={e => setForm({ ...form, external_reference: e.target.value })}/></label>
      <label>Reason<input required value={form.reason} onChange={e => setForm({ ...form, reason: e.target.value })}/></label>
    </div><button className="button" disabled={busy || !selected}>{busy ? 'Recording…' : 'Submit for separate approval'}</button></form>}
    <h2>Deposit movements</h2>{!rows.length ? <Empty>No deposit movements in this account.</Empty> : <div className="module-list">{rows.map(d => <article className="module-card" key={txt(d.id)}><strong>{txt(d.kind)} · {money(d.amount_ugx)}</strong><p>{txt(d.status)} · {txt(d.lease_id)}</p>{canReview && d.status === 'PENDING_REVIEW' && <div className="actions"><button className="outline-button" onClick={() => review(txt(d.id), 'APPROVE')}>Verify & approve</button><button className="outline-button" onClick={() => review(txt(d.id), 'REJECT')}>Reject</button></div>}</article>)}</div>}
  </section>;
}
export function WorkOrdersPage({ user }) {
    const [maintenance, setMaintenance] = useState([]);
    const [technicians, setTechnicians] = useState([]);
    const [selected, setSelected] = useState('');
    const [orders, setOrders] = useState([]);
    const [scope, setScope] = useState('');
    const [cost, setCost] = useState('0');
    const [assignedUserId, setAssignedUserId] = useState('');
    const [contractor, setContractor] = useState('');
    const [quoteFile, setQuoteFile] = useState(null);
    const [quoteAmount, setQuoteAmount] = useState('');
    const [error, setError] = useState('');
    const [notice, setNotice] = useState('');
    const [busy, setBusy] = useState(false);

    useEffect(() => {
        getRows(user.role === 'CARETAKER' ? 'caretaker/maintenance' : 'maintenance')
            .then(setMaintenance).catch(e => setError(err(e)));
        if (user.role !== 'CARETAKER') {
            getRows('caretaker/roster').then(setTechnicians).catch(() => setTechnicians([]));
        }
    }, [user.role]);

    const load = useCallback(() => selected
        ? getRows('maintenance/' + encodeURIComponent(selected) + '/work-orders')
            .then(setOrders).catch(e => setError(err(e)))
        : Promise.resolve(), [selected]);
    useEffect(() => { void load(); }, [load]);

    async function uploadQuote(roomId) {
        if (!quoteFile) return null;
        const allowed = ['application/pdf', 'image/jpeg', 'image/png', 'image/webp'];
        if (!allowed.includes(quoteFile.type) || quoteFile.size < 1 || quoteFile.size > 8 * 1024 * 1024) {
            throw new Error('Quotation must be a PDF or image and no larger than 8 MB.');
        }
        const p = await api('documents/presign', {
            method: 'POST',
            body: JSON.stringify({
                filename: quoteFile.name, mime_type: quoteFile.type,
                size_bytes: quoteFile.size, category: 'WORK_ORDER_QUOTE',
                room_id: roomId,
            }),
        });
        const fields = new FormData();
        Object.entries(p.upload.fields).forEach(([key, value]) => fields.append(key, value));
        fields.append('file', quoteFile);
        const uploaded = await fetch(p.upload.url, {
            method: 'POST', body: fields, credentials: 'omit',
        });
        if (!uploaded.ok) throw new Error('Private object storage rejected the quotation upload.');
        const completed = await api('documents/' + encodeURIComponent(p.document.id) + '/complete', {
            method: 'POST',
        });
        if (completed.document?.status !== 'UPLOADED') {
            throw new Error('Quotation did not pass the private document security scan.');
        }
        return p.document.id;
    }

    async function submit(event) {
        event.preventDefault();
        const request = maintenance.find(item => txt(item.id) === selected);
        if (!request) return;
        setBusy(true);
        setError('');
        setNotice('');
        try {
            const quotationId = await uploadQuote(request.room_id);
            const result = await api('maintenance/' + encodeURIComponent(selected) + '/work-orders', {
                method: 'POST',
                body: JSON.stringify({
                    scope,
                    estimated_cost_ugx: Number(cost),
                    assigned_user_id: assignedUserId || undefined,
                    contractor_name: contractor.trim() || undefined,
                    quotation_document_id: quotationId || undefined,
                    quotation_amount_ugx: quotationId ? Number(quoteAmount) : undefined,
                }),
            });
            setNotice(quotationId
                ? 'Work order created. The attached quotation is pending independent manager approval.'
                : 'Work order created and assigned.');
            setScope('');
            setQuoteFile(null);
            setQuoteAmount('');
            await load();
        } catch (e) {
            setError(err(e));
        } finally {
            setBusy(false);
        }
    }

    async function change(id, status) {
        setBusy(true);
        setError('');
        try {
            await api('work-orders/' + encodeURIComponent(id) + '/status', {
                method: 'POST', body: JSON.stringify({ status }),
            });
            await load();
        } catch (e) {
            setError(err(e));
        } finally {
            setBusy(false);
        }
    }

    async function submitAssignedQuote(event, order) {
        event.preventDefault();
        const request = maintenance.find(item => txt(item.id) === txt(order.request_id));
        if (!request) {
            setError('The assigned maintenance request is no longer available.');
            return;
        }
        if (!quoteFile || !quoteAmount) {
            setError('Choose a quotation file and enter its amount.');
            return;
        }
        setBusy(true);
        setError('');
        setNotice('');
        try {
            const documentId = await uploadQuote(request.room_id);
            if (!documentId) throw new Error('Quotation upload did not return a document reference.');
            await api('work-orders/' + encodeURIComponent(order.id) + '/quote', {
                method: 'POST',
                body: JSON.stringify({
                    quotation_document_id: documentId,
                    quotation_amount_ugx: Number(quoteAmount),
                }),
            });
            setQuoteFile(null);
            setQuoteAmount('');
            setNotice('Your quotation was submitted. Work cannot start until a manager independently approves it.');
            await load();
        } catch (e) {
            setError(err(e));
        } finally {
            setBusy(false);
        }
    }

    async function reviewQuote(id, decision) {
        const reason = window.prompt(decision === 'APPROVE'
            ? 'Approval reason and budget authorization'
            : 'Reason for rejecting this quotation');
        if (!reason?.trim()) return;
        setBusy(true);
        setError('');
        try {
            await api('work-orders/' + encodeURIComponent(id) + '/quote/review', {
                method: 'POST', body: JSON.stringify({ decision, reason }),
            });
            setNotice(decision === 'APPROVE' ? 'Quotation approved.' : 'Quotation rejected.');
            await load();
        } catch (e) {
            setError(err(e));
        } finally {
            setBusy(false);
        }
    }

    async function downloadQuote(id) {
        try {
            const result = await api('documents/' + encodeURIComponent(id) + '/download');
            const url = new URL(result.url);
            if (url.protocol !== 'https:' || url.username || url.password) {
                throw new Error('Quotation download URL is invalid.');
            }
            window.open(url.href, '_blank', 'noopener,noreferrer');
        } catch (e) {
            setError(err(e));
        }
    }

    const canReview = ['OWNER', 'MANAGER', 'SUPER_ADMIN'].includes(user.role);
    return <section className="page">
        <span className="eyebrow">PROPERTY OPERATIONS</span>
        <h1>Maintenance work orders</h1>
        <p>Assign work, collect private quotations, and require a second person to approve costs before work starts.</p>
        <Notice error={error}/>
        {notice && <p role="status">{notice}</p>}
        <label>Select maintenance request
            <select value={selected} onChange={e => setSelected(e.target.value)}>
                <option value="">Select maintenance request</option>
                {maintenance.map(item => <option key={txt(item.id)} value={txt(item.id)}>
                    {txt(item.title)} · Unit {txt(item.room_id)}
                </option>)}
            </select>
        </label>
        {user.role !== 'CARETAKER' && <form className="resource-form" onSubmit={submit}>
            <h2>Issue work order</h2>
            <label>Work scope<textarea rows={3} required value={scope}
                onChange={e => setScope(e.target.value)}/></label>
            <div className="fields">
                <label>Estimated cost (UGX)
                    <input type="number" min="0" step="1" value={cost}
                        onChange={e => setCost(e.target.value)}/>
                </label>
                <label>Assigned technician / property worker
                    <select value={assignedUserId} onChange={e => setAssignedUserId(e.target.value)}>
                        <option value="">Unassigned</option>
                        {technicians.map(item => <option key={txt(item.id)} value={txt(item.id)}>
                            {txt(item.full_name)} · {txt(item.email)}
                        </option>)}
                    </select>
                </label>
                <label>External service provider (optional)
                    <input maxLength={200} value={contractor}
                        onChange={e => setContractor(e.target.value)}/>
                </label>
                <label>Quotation amount (UGX)
                    <input type="number" min="1" step="1" value={quoteAmount}
                        onChange={e => setQuoteAmount(e.target.value)}
                        required={Boolean(quoteFile)}/>
                </label>
                <label>Quotation file (optional, PDF/JPG/PNG/WebP, max 8 MB)
                    <input type="file" accept=".pdf,.jpg,.jpeg,.png,.webp"
                        onChange={e => setQuoteFile(e.target.files?.[0] || null)}/>
                </label>
            </div>
            <button className="button" disabled={busy || !selected || (Boolean(quoteFile) && !quoteAmount)}>
                {busy ? 'Saving…' : 'Create work order'}
            </button>
        </form>}
        <h2>Work order history</h2>
        {!orders.length ? <Empty>No work orders for this request.</Empty> :
            <div className="module-list">{orders.map(order => {
                const assignedToMe = order.assigned_user_id === user.id;
                const waiting = order.quotation_status === 'PENDING';
                const canUpdate = canReview || (user.role === 'CARETAKER' && assignedToMe);
                return <article className="module-card" key={txt(order.id)}>
                    <h3>{txt(order.status)}</h3>
                    <p>{txt(order.scope)}</p>
                    <p>Estimate: {money(order.estimated_cost_ugx)} · Actual: {money(order.actual_cost_ugx)}</p>
                    {order.quotation_status !== 'NOT_REQUIRED' && <p>
                        Quotation: {txt(order.quotation_status)} · {money(order.quotation_amount_ugx)}
                    </p>}
                    {order.quotation_document_id && <button className="outline-button" type="button"
                        onClick={() => void downloadQuote(txt(order.quotation_document_id))}>Open quotation securely</button>}
                    {user.role === 'CARETAKER' && assignedToMe && !waiting
                        && order.quotation_status !== 'APPROVED'
                        && !['COMPLETED', 'CANCELLED'].includes(order.status) && <form
                            className="resource-form" onSubmit={event => void submitAssignedQuote(event, order)}>
                        <h4>Submit your quotation for approval</h4>
                        <div className="fields">
                            <label>Quotation amount (UGX)
                                <input type="number" min="1" step="1" required
                                    value={quoteAmount}
                                    onChange={event => setQuoteAmount(event.target.value)}/>
                            </label>
                            <label>Quotation file (PDF/JPG/PNG/WebP, max 8 MB)
                                <input type="file" accept=".pdf,.jpg,.jpeg,.png,.webp" required
                                    onChange={event => setQuoteFile(event.target.files?.[0] || null)}/>
                            </label>
                        </div>
                        <button className="button" type="submit"
                            disabled={busy || !quoteFile || !quoteAmount}>
                            {busy ? 'Uploading and submitting…' : 'Submit quotation'}
                        </button>
                    </form>}
                    {canReview && waiting && <div className="actions">
                        <button className="outline-button" disabled={busy}
                            onClick={() => void reviewQuote(txt(order.id), 'APPROVE')}>Approve quotation</button>
                        <button className="outline-button" disabled={busy}
                            onClick={() => void reviewQuote(txt(order.id), 'REJECT')}>Reject quotation</button>
                    </div>}
                    {canUpdate && !waiting && order.status !== 'COMPLETED' && order.status !== 'CANCELLED'
                        && order.status !== 'QUOTE_REJECTED' && <div className="actions">
                        <button className="outline-button" disabled={busy}
                            onClick={() => void change(txt(order.id), 'IN_PROGRESS')}>In progress</button>
                        <button className="outline-button" disabled={busy}
                            onClick={() => void change(txt(order.id), 'COMPLETED')}>Complete</button>
                    </div>}
                </article>;
            })}</div>}
    </section>;
}
export function SettingsAdminPage() {
    const [rows, setRows] = useState([]), [key, setKey] = useState('business_display_name');
    const [value, setValue] = useState(''), [error, setError] = useState(''), [message, setMessage] = useState('');
    const load = useCallback(() => getRows('admin/system-settings').then(setRows).catch(e => setError(err(e))), []);
    useEffect(() => { void load(); }, [load]);
    async function submit(e) {
        e.preventDefault();
        setError('');
        try {
            await api('admin/system-settings/' + key, { method: 'PUT', body: JSON.stringify({
                    value: key.endsWith('_days') ? Number(value) : value
                }) });
            setMessage('Setting saved');
            await load();
        }
        catch (e) {
            setError(err(e));
        }
    }
    return <section className="page"><h1>System configuration</h1><p>Only safe operational settings can be edited here. Provider secrets remain in the server environment, never in this portal.</p><Notice error={error}/>{message && <p role="status">{message}</p>}
    <form className="resource-form" onSubmit={submit}><div className="fields">
      <label>Setting<select value={key} onChange={e => setKey(e.target.value)}><option value="business_display_name">Business display name</option><option value="support_email">Support email</option><option value="rent_reminder_days">Rent reminder days</option><option value="default_late_fee_days">Late fee grace days</option></select></label>
      <label>Value<input required value={value} onChange={e => setValue(e.target.value)}/></label>
    </div><button className="button">Save setting</button></form>
    <h2>Configured values</h2>{!rows.length ? <Empty>Default system settings are being used.</Empty> : <div className="module-list">{rows.map(row => <article className="module-card" key={txt(row.key)}><strong>{txt(row.key)}</strong><p>{txt(row.value)}</p></article>)}</div>}
  </section>;
}
export function ReceiptsPage() {
    const [rows, setRows] = useState([]), [error, setError] = useState('');
    useEffect(() => { getRows('receipts').then(setRows).catch(e => setError(err(e))); }, []);
    return <section className="page"><span className="eyebrow">RECONCILED PAYMENTS</span><h1>Payment acknowledgements</h1>
    <p>These are internal receipts, not URA fiscal tax documents. Reversed payments are clearly marked invalid.</p>
    <Notice error={error}/>{!rows.length ? <Empty>No confirmed payment records are available yet.</Empty> : <div className="module-list">
    {rows.map(row => <article className="module-card" key={txt(row.payment_id)}>
      <h3>{txt(row.receipt_number)}</h3><p>{money(row.amount_ugx)} · {row.valid ? 'Valid' : 'Reversed/invalid'}</p>
      <p>Fiscalization: {txt(row.fiscal_status)}</p>
      <a className="button" href={'/api/v1/receipts/' + txt(row.payment_id) + '.pdf'}>Download internal receipt PDF</a>
    </article>)}</div>}
  </section>;
}
export function TenantStatementsPage() {
    const [leases, setLeases] = useState([]), [tenants, setTenants] = useState([]);
    const [error, setError] = useState('');
    useEffect(() => {
        getRows('tenants').then(setTenants).catch(e => setError(err(e)));
        getRows('leases').then(setLeases).catch(() => { });
    }, []);
    return <section className="page"><span className="eyebrow">FINANCIAL STATEMENTS</span><h1>Tenant statements</h1>
    <p>Statements show billed rent, credits, verified applied payments, and outstanding balances. These do not replace EFRIS fiscal documents.</p>
    <Notice error={error}/>{!tenants.length ? <Empty>No tenants available.</Empty> : <div className="module-list">
    {tenants.map(t => <article className="module-card" key={txt(t.id)}><strong>{txt(t.full_name)}</strong>
      <p>{txt(t.phone)} · {txt(t.email)}</p><a className="button" href={'/api/v1/tenants/' + txt(t.id) + '/statement.pdf'}>Download statement PDF</a>
    </article>)}</div>}
  </section>;
}
export function TenantStatementSelfPage() {
    const [tenant, setTenant] = useState(null), [error, setError] = useState('');
    useEffect(() => { api('tenant/profile').then(r => setTenant(r.tenant)).catch(e => setError(err(e))); }, []);
    return <section className="page"><h1>My rent statement</h1>
    <p>Use this verified statement for your personal records. It is not an EFRIS tax invoice.</p><Notice error={error}/>
    {tenant ? <a className="button" href={'/api/v1/tenants/' + txt(tenant.id) + '/statement.pdf'}>Download my PDF statement</a> :
            <p>No tenant record is currently linked to your account.</p>}
  </section>;
}
export function ContactInboxPage() {
    const [rows, setRows] = useState([]), [error, setError] = useState('');
    const load = useCallback(() => getRows('admin/contact-requests').then(setRows).catch(e => setError(err(e))), []);
    useEffect(() => { void load(); }, [load]);
    async function review(id, status) {
        setError('');
        try {
            await api('admin/contact-requests/' + id + '/resolve', { method: 'POST', body: JSON.stringify({ status }) });
            await load();
        }
        catch (e) {
            setError(err(e));
        }
    }
    return <section className="page"><span className="eyebrow">ACCOUNT REQUESTS</span><h1>Access requests</h1><Notice error={error}/>
    {!rows.length ? <Empty>No access requests yet.</Empty> : <div className="module-list">
      {rows.map(r => <article className="module-card" key={txt(r.id)}>
        <strong>{txt(r.full_name)} · {txt(r.subject)}</strong><p>{txt(r.email)} {txt(r.phone)}</p><p>{txt(r.message)}</p>
        <small>{txt(r.status)} · {txt(r.created_at)}</small>
        <div className="actions"><button className="outline-button" onClick={() => review(txt(r.id), 'IN_PROGRESS')}>In progress</button>
        <button className="outline-button" onClick={() => review(txt(r.id), 'RESOLVED')}>Resolved</button>
        <button className="outline-button" onClick={() => review(txt(r.id), 'SPAM')}>Spam</button></div>
      </article>)}
    </div>}
  </section>;
}

export function CommunicationsPage({ user }) {
    const isTenant = user.role === 'TENANT';
    const [rows, setRows] = useState([]);
    const [tenants, setTenants] = useState([]);
    const [properties, setProperties] = useState([]);
    const [audience, setAudience] = useState('RESIDENTIAL');
    const [propertyId, setPropertyId] = useState('');
    const [tenantIds, setTenantIds] = useState([]);
    const [subject, setSubject] = useState('');
    const [body, setBody] = useState('');
    const [error, setError] = useState('');
    const [message, setMessage] = useState('');
    const [busy, setBusy] = useState(false);
    const [loading, setLoading] = useState(true);

    const load = useCallback(async () => {
        try {
            const result = await api('communications');
            setRows(result.items || []);
            setError('');
        } catch (e) {
            setError(err(e));
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        void load();
        if (!isTenant) {
            getRows('tenants').then(setTenants).catch(e => setError(err(e)));
            getRows('properties').then(setProperties).catch(e => setError(err(e)));
        }
    }, [load, isTenant]);

    async function submit(event) {
        event.preventDefault();
        setBusy(true);
        setError('');
        setMessage('');
        try {
            const payload = { audience, subject: subject.trim(), body: body.trim() };
            if (propertyId) payload.property_id = propertyId;
            if (audience === 'INDIVIDUAL') payload.tenant_ids = tenantIds;
            const result = await api('communications', {
                method: 'POST',
                body: JSON.stringify(payload),
            });
            setMessage(result.notice || (result.recipient_count + ' recipients notified'));
            setSubject('');
            setBody('');
            setTenantIds([]);
            await load();
        } catch (e) {
            setError(err(e));
        } finally {
            setBusy(false);
        }
    }

    async function acknowledge(id) {
        setBusy(true);
        setError('');
        try {
            await api('communications/' + encodeURIComponent(id) + '/acknowledge', {
                method: 'POST',
                body: JSON.stringify({}),
            });
            setRows(current => current.map(row => row.id === id
                ? { ...row, acknowledged_at: new Date().toISOString() } : row));
        } catch (e) {
            setError(err(e));
        } finally {
            setBusy(false);
        }
    }

    return <section className="page">
        <span className="eyebrow">{isTenant ? 'LANDLORD UPDATES' : 'TENANCY OPERATIONS'}</span>
        <h1>{isTenant ? 'Notices & communications' : 'Notices & communications'}</h1>
        <p>{isTenant
            ? 'Read messages and notices from property management. Acknowledge each notice after reviewing it.'
            : 'Send a recorded message to residential tenants, commercial tenants, or selected individuals. Email delivery and tenant acknowledgement are tracked separately.'}</p>
        <Notice error={error}/>
        {message && <p className="module-card" role="status">{message}</p>}
        {!isTenant && <form className="resource-form" onSubmit={submit}>
            <h2>Send a communication</h2>
            <div className="fields">
                <label>Audience
                    <select value={audience} onChange={event => {
                        setAudience(event.target.value);
                        setTenantIds([]);
                    }}>
                        <option value="RESIDENTIAL">All active residential tenants</option>
                        <option value="COMMERCIAL">All active commercial tenants</option>
                        <option value="ALL">All active tenants</option>
                        <option value="INDIVIDUAL">Selected tenants</option>
                    </select>
                </label>
                <label>Limit to property (optional)
                    <select value={propertyId} onChange={event => setPropertyId(event.target.value)}>
                        <option value="">All matching properties</option>
                        {properties.map(item => <option key={txt(item.id)} value={txt(item.id)}>
                            {txt(item.name)} · {txt(item.property_type)}
                        </option>)}
                    </select>
                </label>
                {audience === 'INDIVIDUAL' && <label>Tenants
                    <select multiple size={5} value={tenantIds}
                        onChange={event => setTenantIds(Array.from(
                            event.target.selectedOptions, option => option.value
                        ))}>
                        {tenants.map(item => <option key={txt(item.id)} value={txt(item.id)}>
                            {txt(item.full_name)} · {txt(item.phone)}
                        </option>)}
                    </select>
                </label>}
                <label>Subject
                    <input required maxLength={200} value={subject}
                        onChange={event => setSubject(event.target.value)}/>
                </label>
            </div>
            <label>Message
                <textarea required maxLength={10000} rows={5} value={body}
                    onChange={event => setBody(event.target.value)}/>
            </label>
            <button className="button" disabled={busy || (audience === 'INDIVIDUAL' && !tenantIds.length)}>
                {busy ? 'Sending…' : 'Send communication'}
            </button>
        </form>}
        <div className="page-head">
            <h2>{isTenant ? 'Your notices' : 'Communication history'}</h2>
            <button type="button" className="outline-button" onClick={() => void load()}>Refresh</button>
        </div>
        {loading ? <p role="status" className="data-loading">Loading communications…</p>
            : !rows.length ? <Empty>{isTenant ? 'There are no landlord notices yet.' : 'No communications have been sent yet.'}</Empty>
            : <div className="module-list">{rows.map(row => <article className="module-card" key={txt(row.id)}>
                <h3>{txt(row.subject)}</h3>
                <p>{txt(row.body)}</p>
                <small>{row.created_at ? new Date(row.created_at).toLocaleString('en-UG') : ''}</small>
                {isTenant ? <>
                    <p className="note">Email: {txt(row.email_status === 'SENT' ? 'accepted by mail server' : row.email_status || 'not available')}</p>
                    {row.acknowledged_at
                        ? <p role="status">Acknowledged {new Date(row.acknowledged_at).toLocaleString('en-UG')}</p>
                        : <button className="outline-button" disabled={busy}
                            onClick={() => void acknowledge(txt(row.id))}>Acknowledge notice</button>}
                </> : <p className="note">
                    Audience: {txt(row.audience)} · Recipients: {row.recipient_count || 0} ·
                    Acknowledged: {row.acknowledged_count || 0} ·
                    Email accepted: {row.email_sent_count || 0} ·
                    Email pending: {row.email_pending_count || 0}
                </p>}
            </article>)}</div>}
    </section>;
}

export function InvoicesPage({ user }) {
    const isTenant = user.role === 'TENANT';
    const [rows, setRows] = useState([]);
    const [leases, setLeases] = useState([]);
    const [tenants, setTenants] = useState([]);
    const [rooms, setRooms] = useState([]);
    const [expanded, setExpanded] = useState({});
    const [linesByInvoice, setLinesByInvoice] = useState({});
    const [form, setForm] = useState({
        lease_id: '',
        period_start: new Date().toISOString().slice(0, 7) + '-01',
        period_end: new Date(new Date().getFullYear(), new Date().getMonth() + 1, 0)
            .toISOString().slice(0, 10),
        due_date: new Date().toISOString().slice(0, 7) + '-05',
    });
    const [lines, setLines] = useState([{
        charge_type: 'RENT', description: 'Monthly rent', quantity: '1',
        unit_price_ugx: '',
    }]);
    const [error, setError] = useState('');
    const [notice, setNotice] = useState('');
    const [busy, setBusy] = useState(false);
    const [loading, setLoading] = useState(true);

    const load = useCallback(async () => {
        try {
            const result = await api('invoices');
            setRows(result.items || []);
            setError('');
        } catch (e) {
            setError(err(e));
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        void load();
        if (!isTenant) {
            Promise.all([
                getRows('leases?status=ACTIVE'),
                getRows('tenants'),
                getRows('rooms'),
            ]).then(([leaseRows, tenantRows, roomRows]) => {
                setLeases(leaseRows);
                setTenants(tenantRows);
                setRooms(roomRows);
                if (leaseRows.length) setForm(current => ({
                    ...current, lease_id: current.lease_id || txt(leaseRows[0].id),
                }));
            }).catch(e => setError(err(e)));
        }
    }, [load, isTenant]);

    const tenantNames = Object.fromEntries(tenants.map(item => [txt(item.id), txt(item.full_name)]));
    const roomNumbers = Object.fromEntries(rooms.map(item => [txt(item.id), txt(item.number)]));
    const money = value => 'UGX ' + Number(value || 0).toLocaleString('en-UG');

    function updateLine(index, field, value) {
        setLines(current => current.map((line, i) => i === index
            ? { ...line, [field]: value } : line));
    }
    function addLine() {
        if (lines.length < 30) setLines(current => [...current, {
            charge_type: 'WATER', description: '', quantity: '1', unit_price_ugx: '',
        }]);
    }
    function removeLine(index) {
        setLines(current => current.length > 1 ? current.filter((_, i) => i !== index) : current);
    }
    async function submit(event) {
        event.preventDefault();
        setBusy(true);
        setError('');
        setNotice('');
        try {
            const payloadLines = lines.map(line => ({
                charge_type: line.charge_type,
                description: line.description.trim(),
                quantity: Number(line.quantity),
                unit_price_ugx: Number(line.unit_price_ugx),
            }));
            if (payloadLines.some(line => !line.description || !Number.isSafeInteger(line.quantity)
                || line.quantity < 1 || !Number.isSafeInteger(line.unit_price_ugx)
                || line.unit_price_ugx < 0)) {
                throw new Error('Enter a description, positive whole quantity, and non-negative whole UGX amount for every charge.');
            }
            const result = await api('invoices', {
                method: 'POST',
                body: JSON.stringify({ ...form, lines: payloadLines }),
            });
            setNotice('Invoice ' + result.invoice.invoice_number + ' was issued. Review the invoice ledger and email configuration for tenant notification.');
            setLines([{ charge_type: 'RENT', description: 'Monthly rent', quantity: '1', unit_price_ugx: '' }]);
            await load();
        } catch (e) {
            setError(err(e));
        } finally {
            setBusy(false);
        }
    }
    async function toggleLines(invoiceId) {
        const next = !expanded[invoiceId];
        setExpanded(current => ({ ...current, [invoiceId]: next }));
        if (next && !linesByInvoice[invoiceId]) {
            try {
                const result = await api('invoices/' + encodeURIComponent(invoiceId) + '/lines');
                setLinesByInvoice(current => ({ ...current, [invoiceId]: result.items || [] }));
            } catch (e) {
                setError(err(e));
            }
        }
    }
    const chargeOptions = [
        ['RENT', 'Rent'], ['WATER', 'Water'], ['ELECTRICITY', 'Electricity'],
        ['GARBAGE', 'Garbage'], ['INTERNET', 'Internet'],
        ['SECURITY_DEPOSIT', 'Security deposit'], ['MAINTENANCE', 'Maintenance'],
        ['PARKING', 'Parking'], ['CLEANING', 'Cleaning'],
        ['DAMAGE', 'Damage'], ['LATE_FEE', 'Late fee'], ['MISCELLANEOUS', 'Other approved charge'],
    ];

    return <section className="page">
        <span className="eyebrow">TENANCY BILLING</span>
        <h1>{isTenant ? 'My bills & outstanding charges' : 'Bills & invoices'}</h1>
        <p>{isTenant
            ? 'Every issued charge, due date, verified payment, and remaining balance for your tenancy is shown here.'
            : 'Issue one invoice with clear line items for rent, water, electricity, garbage, internet, deposits, maintenance, and other approved charges.'}</p>
        <Notice error={error}/>
        {notice && <p role="status" className="module-card">{notice}</p>}
        {!isTenant && <form className="resource-form" onSubmit={submit}>
            <h2>Issue a tenant invoice</h2>
            <div className="fields">
                <label>Tenancy agreement
                    <select required value={form.lease_id} onChange={e => setForm({ ...form, lease_id: e.target.value })}>
                        <option value="">Select active tenancy</option>
                        {leases.map(lease => <option key={txt(lease.id)} value={txt(lease.id)}>
                            {tenantNames[txt(lease.tenant_id)] || txt(lease.tenant_id)} ·
                            {roomNumbers[txt(lease.room_id)] ? ' Unit ' + roomNumbers[txt(lease.room_id)] : ''}
                            {' · ' + txt(lease.id).slice(0, 8)}
                        </option>)}
                    </select>
                </label>
                <label>Billing period start
                    <input type="date" required value={form.period_start}
                        onChange={e => setForm({ ...form, period_start: e.target.value })}/>
                </label>
                <label>Billing period end
                    <input type="date" required value={form.period_end}
                        onChange={e => setForm({ ...form, period_end: e.target.value })}/>
                </label>
                <label>Due date
                    <input type="date" required value={form.due_date}
                        onChange={e => setForm({ ...form, due_date: e.target.value })}/>
                </label>
            </div>
            <h3>Invoice charges</h3>
            {lines.map((line, index) => <div className="fields module-card" key={index}>
                <label>Charge type
                    <select value={line.charge_type}
                        onChange={e => updateLine(index, 'charge_type', e.target.value)}>
                        {chargeOptions.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                    </select>
                </label>
                <label>Description
                    <input required maxLength={300} value={line.description}
                        onChange={e => updateLine(index, 'description', e.target.value)}/>
                </label>
                <label>Quantity
                    <input type="number" min="1" max="100000" step="1" required
                        value={line.quantity} onChange={e => updateLine(index, 'quantity', e.target.value)}/>
                </label>
                <label>Unit amount (UGX)
                    <input type="number" min="0" step="1" required
                        value={line.unit_price_ugx} onChange={e => updateLine(index, 'unit_price_ugx', e.target.value)}/>
                </label>
                <button type="button" className="outline-button" disabled={lines.length === 1}
                    onClick={() => removeLine(index)}>Remove charge</button>
            </div>)}
            <div className="actions">
                <button type="button" className="outline-button" disabled={lines.length >= 30}
                    onClick={addLine}>Add another charge</button>
                <button type="submit" className="button" disabled={busy || !form.lease_id}>
                    {busy ? 'Issuing…' : 'Issue invoice'}
                </button>
            </div>
            <p className="note">Invoice number is generated by KATS. Rent overlap, invoice totals, and payment/ledger posting are validated by the server. Sending an invoice email depends on the scheduled email worker and SMTP configuration.</p>
        </form>}
        <div className="page-head">
            <h2>{isTenant ? 'My issued bills' : 'Invoice register'}</h2>
            <button type="button" className="outline-button" onClick={() => void load()}>Refresh</button>
        </div>
        {loading ? <p role="status">Loading invoices…</p>
            : !rows.length ? <Empty>{isTenant ? 'You have no issued bills.' : 'No invoices have been issued yet.'}</Empty>
            : <div className="module-list">{rows.map(invoice => {
                const outstanding = Number(invoice.total_ugx || 0)
                    - Number(invoice.paid_ugx || 0) - Number(invoice.credit_ugx || 0);
                return <article className="module-card" key={txt(invoice.id)}>
                    <div className="page-head">
                        <div><h3>{txt(invoice.invoice_number)}</h3>
                            <p>{isTenant ? 'Your account' : txt(invoice.tenant_name)} · Due {txt(invoice.due_date)}</p></div>
                        <strong>{money(invoice.total_ugx)}</strong>
                    </div>
                    <p>Paid: {money(invoice.paid_ugx)} · Credited: {money(invoice.credit_ugx)}
                        {' · Outstanding: ' + money(outstanding)}</p>
                    <p>Status: {txt(invoice.status)}</p>
                    <button className="outline-button" type="button"
                        onClick={() => void toggleLines(txt(invoice.id))}>
                        {expanded[invoice.id] ? 'Hide charges' : 'View charges'}
                    </button>
                    {expanded[invoice.id] && <div className="module-list">
                        {(linesByInvoice[invoice.id] || []).map(line => <div className="module-card" key={txt(line.id)}>
                            <strong>{txt(line.description)}</strong>
                            <p>{txt(line.charge_type)} · {line.quantity} × {money(line.unit_price_ugx)}
                                {' = ' + money(line.amount_ugx)}</p>
                        </div>)}
                    </div>}
                    {isTenant && <Link className="button" to="/payments">Make or review payment</Link>}
                </article>;
            })}</div>}
    </section>;
}

export function QuickBooksPage({ user }) {
    const [status, setStatus] = useState(null);
    const [events, setEvents] = useState([]);
    const [error, setError] = useState('');
    const [notice, setNotice] = useState('');
    const [busy, setBusy] = useState(false);
    const [loading, setLoading] = useState(true);
    const canManage = ['OWNER', 'SUPER_ADMIN'].includes(user.role);

    const load = useCallback(async () => {
        try {
            const [connection, history] = await Promise.all([
                api('quickbooks/status'),
                api('quickbooks/events'),
            ]);
            setStatus(connection);
            setEvents(history.items || []);
            setError('');
        } catch (e) {
            setError(err(e));
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        const params = new URLSearchParams(window.location.search);
        if (params.get('connected') === '1') setNotice('QuickBooks authorization completed. Confirm the company and account mappings before syncing.');
        if (params.get('connected') === '0') setNotice('QuickBooks authorization was cancelled.');
        void load();
    }, [load]);

    function connect() {
        window.location.assign('/api/v1/quickbooks/connect');
    }
    async function sync() {
        setBusy(true);
        setError('');
        setNotice('');
        try {
            const result = await api('quickbooks/sync', { method: 'POST', body: JSON.stringify({}) });
            setNotice(result.message || 'Financial records queued for sync.');
            await load();
        } catch (e) {
            setError(err(e));
        } finally {
            setBusy(false);
        }
    }
    async function disconnect() {
        if (!window.confirm('Disconnect this QuickBooks company? Existing mappings and audit records will be retained.')) return;
        setBusy(true);
        setError('');
        try {
            const result = await api('quickbooks/disconnect', { method: 'POST', body: JSON.stringify({}) });
            setNotice(result.message);
            await load();
        } catch (e) {
            setError(err(e));
        } finally {
            setBusy(false);
        }
    }

    return <section className="page">
        <span className="eyebrow">ACCOUNTING INTEGRATION</span>
        <h1>QuickBooks Online</h1>
        <p>Sync KATS-issued invoices, independently verified tenant payments, and approved landlord expenses to the connected QuickBooks company.</p>
        <Notice error={error}/>
        {notice && <p className="module-card" role="status">{notice}</p>}
        {loading ? <p role="status">Checking QuickBooks connection…</p> : <>
            <article className="module-card">
                <div className="page-head">
                    <div><h2>Connection</h2>
                        <p>Status: <strong>{txt(status?.status || 'NOT_CONNECTED')}</strong></p>
                        <p>Environment: {txt(status?.environment)} · Company ID: {txt(status?.realm_id)}</p>
                        <p>Last successful sync: {status?.last_sync_at
                            ? new Date(status.last_sync_at).toLocaleString('en-UG') : 'No successful sync yet'}</p>
                    </div>
                    <span className="badge">{status?.connected ? 'Connected' : 'Not connected'}</span>
                </div>
                {status?.configured === false && <p className="note">
                    Server-side Intuit credentials, encryption key, currency, and account/item mappings are not fully configured.
                </p>}
                {canManage && <div className="actions">
                    {!status?.connected && <button type="button" className="button"
                        disabled={!status?.configured} onClick={connect}>Connect QuickBooks</button>}
                    {status?.connected && <button type="button" className="button"
                        disabled={busy} onClick={() => void sync()}>{busy ? 'Queueing…' : 'Queue accounting sync'}</button>}
                    {status?.status !== 'NOT_CONNECTED' && <button type="button" className="outline-button"
                        disabled={busy} onClick={() => void disconnect()}>Disconnect</button>}
                    <button type="button" className="outline-button" onClick={() => void load()}>Refresh</button>
                </div>}
                <div className="stat-grid">
                    <div className="stat"><small>Pending</small><strong>{status?.pending || 0}</strong></div>
                    <div className="stat"><small>Synced</small><strong>{status?.synced || 0}</strong></div>
                    <div className="stat"><small>Blocked</small><strong>{status?.blocked || 0}</strong></div>
                    <div className="stat"><small>Failed</small><strong>{status?.failed || 0}</strong></div>
                </div>
                {status?.last_error_code && <p className="note">Latest integration issue: {txt(status.last_error_code)}</p>}
            </article>
            <div className="page-head"><h2>Sync register</h2>
                <button type="button" className="outline-button" onClick={() => void load()}>Refresh history</button>
            </div>
            {!events.length ? <Empty>No QuickBooks sync events yet.</Empty> :
                <div className="module-list">{events.map(event => <article className="module-card" key={txt(event.id)}>
                    <div className="page-head"><strong>{txt(event.source_type)} · {txt(event.event_type)}</strong>
                        <span>{txt(event.status)}</span></div>
                    <p>Source record: {txt(event.source_id)}</p>
                    <p>Attempts: {event.attempt_count || 0} · Error: {txt(event.last_error_code)}</p>
                    <small>{event.synced_at
                        ? 'Synced ' + new Date(event.synced_at).toLocaleString('en-UG')
                        : 'Queued ' + (event.created_at ? new Date(event.created_at).toLocaleString('en-UG') : '')}</small>
                </article>)}</div>}
        </>}
        <p className="note">A queued event is not a QuickBooks posting. Only a provider response with an external transaction ID changes an event to Synced. Reconcile company currency and account mappings before the first production sync.</p>
    </section>;
}

export function ProfilePage({ user }) {
    const [documentId, setDocumentId] = useState('');
    const [photoUrl, setPhotoUrl] = useState('');
    const [file, setFile] = useState(null);
    const [error, setError] = useState('');
    const [notice, setNotice] = useState('');
    const [busy, setBusy] = useState(false);
    const [loading, setLoading] = useState(true);

    const load = useCallback(async () => {
        try {
            const result = await api('me/profile-photo');
            const id = result.document?.id || '';
            setDocumentId(id);
            if (id) {
                const link = await api('documents/' + encodeURIComponent(id) + '/download');
                setPhotoUrl(link.url || '');
            } else {
                setPhotoUrl('');
            }
            setError('');
        } catch (e) {
            setError(err(e));
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => { void load(); }, [load]);

    async function upload(event) {
        event.preventDefault();
        if (!file) return;
        if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)
            || file.size < 1 || file.size > 2 * 1024 * 1024) {
            setError('Choose a JPG, PNG or WebP image no larger than 2 MB.');
            return;
        }
        setBusy(true);
        setError('');
        setNotice('');
        try {
            const signed = await api('documents/presign', {
                method: 'POST',
                body: JSON.stringify({
                    filename: file.name, mime_type: file.type,
                    size_bytes: file.size, category: 'PROFILE_PHOTO',
                }),
            });
            const data = new FormData();
            Object.entries(signed.upload.fields).forEach(([key, value]) => data.append(key, value));
            data.append('file', file);
            const response = await fetch(signed.upload.url, {
                method: 'POST', body: data, credentials: 'omit',
            });
            if (!response.ok) throw new Error('Private storage rejected the profile image.');
            const completed = await api('documents/' + encodeURIComponent(signed.document.id) + '/complete', {
                method: 'POST',
            });
            if (completed.document?.status !== 'UPLOADED') {
                throw new Error('The profile image did not pass the security scan.');
            }
            await api('me/profile-photo', {
                method: 'POST', body: JSON.stringify({ document_id: signed.document.id }),
            });
            setFile(null);
            setNotice('Profile photo updated. The previous private file remains in the audit record.');
            await load();
        } catch (e) {
            setError(err(e));
        } finally {
            setBusy(false);
        }
    }

    return <section className="page">
        <span className="eyebrow">ACCOUNT SETTINGS</span>
        <h1>My profile</h1>
        <p>Manage your account image. Profile photos are stored privately, scanned, and visible only to the account owner.</p>
        <Notice error={error}/>
        {notice && <p role="status" className="module-card">{notice}</p>}
        <article className="module-card">
            <div className="page-head">
                {photoUrl
                    ? <img src={photoUrl} alt="Your profile" width="112" height="112"
                        style={{ borderRadius: '50%', objectFit: 'cover' }}/>
                    : <span className="identity-avatar" aria-hidden="true">{user.full_name.trim().charAt(0).toUpperCase()}</span>}
                <div><h2>{txt(user.full_name)}</h2><p>{txt(user.email)} · {txt(user.role)}</p></div>
            </div>
            {loading && <p role="status">Loading profile…</p>}
            {documentId && <p className="note">A private profile image is set on this account.</p>}
        </article>
        <form className="resource-form" onSubmit={upload}>
            <h2>{documentId ? 'Change profile photo' : 'Add profile photo'}</h2>
            <label>Choose image (JPG, PNG or WebP, maximum 2 MB)
                <input type="file" accept="image/jpeg,image/png,image/webp"
                    onChange={event => setFile(event.target.files?.[0] || null)} required/>
            </label>
            <button type="submit" className="button" disabled={busy || !file}>
                {busy ? 'Uploading and scanning…' : 'Save profile photo'}
            </button>
        </form>
    </section>;
}
