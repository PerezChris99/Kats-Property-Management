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
  assert.ok(root.includes('if (!ready)\n        return <div className="loading">Loading Kats…</div>') === false);
  assert.ok(index.includes('id="kats-boot-progress"'), 'first document paint uses a lightweight progress strip');
  assert.ok(index.includes('role="status" aria-label="Loading KATS"'), 'progress indicator is announced accessibly');
  assert.ok(index.includes('id="root"'), 'React renders into the same document shell');
  assert.equal(index.includes('One accountable workspace for Kats Properties.'), false,
    'the static document must not render a second marketing page before React');
  assert.equal(index.includes('id="kats-boot-shell"'), false,
    'the previous full-screen duplicate landing page must not return');
  assert.equal(index.includes('href="/login"'), false,
    'route-specific links belong to React Router, not a global preloader');
  const entry = read('src/main.jsx');
  assert.ok(entry.includes('useLayoutEffect'));
  assert.ok(entry.includes("document.getElementById('kats-boot-progress')?.remove()"),
    'dismiss the progress strip in the first React commit before browser paint');
});

test('public entry page advertises a branded Open Graph preview, not a loader', () => {
  const index = read('index.html');
  assert.ok(index.includes('property="og:image"'));
  assert.ok(index.includes('https://upload.wikimedia.org/wikipedia/commons/thumb/7/7a/A_rich_man%27s_home_in_Uganda.jpg/1280px-A_rich_man%27s_home_in_Uganda.jpg'));
  assert.ok(index.includes('name="twitter:card" content="summary_large_image"'));
  assert.ok(index.includes('rel="canonical"'));
  assert.ok(index.includes('media="print" onload="this.media=\'all\'"'), 'remote fonts are non-blocking');
});
