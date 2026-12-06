import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8');

test('public landing routes render without waiting for auth/me or database readiness', () => {
  const app = read('src/App.jsx');
  const index = read('index.html');
  const root = app.slice(app.indexOf('export default function App()'));
  assert.ok(root.includes('if (!ready && protectedPath)'), 'only protected routes wait for session validation');
  assert.ok(root.includes('const protectedPath ='));
  assert.ok(root.includes('if (!user)'), 'readiness probe is skipped until authenticated');
  assert.ok(index.includes('id="kats-boot-shell"'), 'static HTML paints a real KATS hero before JavaScript');
  assert.ok(index.includes('role="region" aria-label="KATS Property Management page"'), 'first paint remains accessible');
  assert.equal(index.includes('id="kats-boot-shell" aria-hidden="true"'), false);
  assert.ok(index.includes('One accountable workspace for Kats Properties.'));
  assert.equal(root.includes('if (!ready)\n        return <div className="loading">Loading Kats…</div>'), false);
});

test('public entry page advertises a branded Open Graph preview, not a loader', () => {
  const index = read('index.html');
  assert.ok(index.includes('property="og:image"'));
  assert.ok(index.includes('https://thumb.wikimedia.org/wikipedia/commons/thumb/2/27/Apartments_in_Kampala_City%2C_Uganda.jpg/1280px-Apartments_in_Kampala_City%2C_Uganda.jpg'));
  assert.ok(index.includes('name="twitter:card" content="summary_large_image"'));
  assert.ok(index.includes('rel="canonical"'));
  assert.ok(index.includes('media="print" onload="this.media=\'all\'"'), 'remote fonts are non-blocking');
});
