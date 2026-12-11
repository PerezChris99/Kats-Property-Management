import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8');

test('public Mukono demo picker exposes one landlord and ten enabled tenants', () => {
  const app = read('src/App.jsx');
  const seed = read('../ops/seed_mukono_demo.py');
  assert.ok(app.includes('owner@demo.mukono.kats.invalid'));
  assert.ok(app.includes('Array.from({ length: 10 }'));
  assert.ok(app.includes('PUBLIC_DEMO_ACCOUNTS.length'));
  assert.ok(app.includes('PUBLIC_DEMO_PASSWORDS'));
  assert.ok(seed.includes('ACTIVE_TENANT_LOGINS = 10'));
  assert.ok(app.includes("api('auth/login'"), 'selected account uses the ordinary authenticated login route');
  assert.ok(!app.includes('tenant011@demo.mukono.kats.invalid'));
});

test('account picker pre-fills the shared test password and can search by email, name or role', () => {
  const app = read('src/App.jsx');
  assert.ok(app.includes('Find a demo account'));
  assert.ok(app.includes("account.name + ' ' + account.email + ' ' + account.role"));
  assert.ok(app.includes('setEmail(account.email)'));
  assert.ok(app.includes("setPassword(account.role === 'OWNER' ? PUBLIC_DEMO_PASSWORDS.landlord : PUBLIC_DEMO_PASSWORDS.tenant)"));
  assert.ok(app.includes('MUKONO DISTRICT DEMO'));
});
