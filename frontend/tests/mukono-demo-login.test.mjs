import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8');

test('public Mukono demo picker exposes synthetic staff and ten enabled tenants', () => {
  const app = read('src/App.jsx');
  const seed = read('../ops/seed_mukono_demo.py');
  assert.ok(app.includes('owner@demo.mukono.kats.invalid'));
  assert.ok(app.includes('superadmin@demo.mukono.kats.invalid'));
  assert.ok(app.includes('manager@demo.mukono.kats.invalid'));
  assert.ok(app.includes('accountant@demo.mukono.kats.invalid'));
  assert.ok(app.includes('caretaker@demo.mukono.kats.invalid'));
  assert.ok(app.includes('Array.from({ length: 10 }'));
  assert.ok(app.includes('PUBLIC_DEMO_ACCOUNTS.length'));
  assert.ok(app.includes('PUBLIC_DEMO_PASSWORD.length >= 12'));
  assert.ok(app.includes('VITE_KATS_DEMO_PASSWORD'));
  assert.equal(app.includes('PUBLIC_DEMO_PASSWORDS'), false);
  assert.equal(app.includes('katslandlord@2026xx'), false);
  assert.equal(app.includes('katstenant@2026xx'), false);
  assert.ok(seed.includes('ACTIVE_TENANT_LOGINS = 10'));
  assert.ok(app.includes("api('auth/login'"), 'selected account uses the ordinary authenticated login route');
  assert.ok(!app.includes('tenant011@demo.mukono.kats.invalid'));
});

test('account picker pre-fills the injected synthetic password and searches email, name or role', () => {
  const app = read('src/App.jsx');
  assert.ok(app.includes('Find a demo account'));
  assert.ok(app.includes("account.name + ' ' + account.email + ' ' + account.role"));
  assert.ok(app.includes('setEmail(account.email)'));
  assert.ok(app.includes('setPassword(import.meta.env.VITE_KATS_DEMO_PASSWORD)'));
  assert.ok(app.includes('MUKONO DISTRICT DEMO'));
});
