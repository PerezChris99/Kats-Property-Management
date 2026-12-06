import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8');

test('public Mukono demo panel covers five staff roles plus 100 tenants', () => {
  const app = read('src/App.jsx');
  const seed = read('../ops/seed_mukono_demo.py');
  for (const account of ['owner','superadmin','manager','accountant','caretaker']) {
    assert.ok(app.includes(account + '@demo.mukono.kats.invalid'));
  }
  assert.ok(app.includes('Array.from({ length: 100 }'));
  assert.ok(app.includes('PUBLIC_DEMO_ACCOUNTS.length'));
  assert.ok(app.includes('VITE_KATS_DEMO_PASSWORD'));
  assert.ok(seed.includes('KATS_MUKONO_DEMO_PASSWORD'));
  assert.ok(app.includes("api('auth/login'"), 'selected account uses the ordinary authenticated login route');
});

test('account picker pre-fills the shared test password and can search by email, name or role', () => {
  const app = read('src/App.jsx');
  assert.ok(app.includes('Find a demo account'));
  assert.ok(app.includes("account.name + ' ' + account.email + ' ' + account.role"));
  assert.ok(app.includes('setEmail(account.email)'));
  assert.ok(app.includes('setPassword(import.meta.env.VITE_KATS_DEMO_PASSWORD)'));
  assert.ok(app.includes('MUKONO DISTRICT DEMO'));
});
