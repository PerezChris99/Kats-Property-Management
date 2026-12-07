import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8');

test('Mukono provisioning runs only by explicit remote GitHub Actions dispatch on perez', () => {
  const workflow = read('../.github/workflows/provision-mukono-demo.yml');
  const script = read('../ops/setup_mukono_neon_demo.py');
  const seed = read('../ops/seed_mukono_demo.py');
  assert.ok(workflow.includes('workflow_dispatch:'));
  assert.ok(workflow.includes('push:'));
  assert.ok(workflow.includes('push-guard:'));
  assert.ok(workflow.includes('dispatch-guard:'));
  assert.ok(workflow.includes('Non-provisioning validation only. No Neon credentials are loaded'));
  assert.equal(/push-guard:\\s+if:/.test(workflow), false);
  assert.ok(workflow.includes("github.event_name == 'workflow_dispatch' && inputs.confirm_target"));
  assert.ok(workflow.includes('MUKONO-DEMO-BRANCH'));
  assert.ok(workflow.includes('environment: mukono-demo'));
  assert.ok(workflow.includes('PUBLIC_APP_URL: https://mukono-login-check.kats.invalid'));
  assert.ok(workflow.includes('CORS_ORIGINS: https://mukono-login-check.kats.invalid'));
  assert.ok(workflow.includes('COOKIE_SECURE: "true"'));
  assert.ok(workflow.includes('secrets.KATS_MUKONO_DATABASE_URL'));
  assert.ok(workflow.includes('secrets.KATS_MUKONO_RUNTIME_DATABASE_URL'));
  assert.ok(workflow.includes('secrets.KATS_MUKONO_DEMO_PASSWORD'));
  assert.ok(workflow.includes('ref: ${{ github.ref }}'));
  assert.ok(workflow.includes('ops/setup_mukono_neon_demo.py'));
  assert.ok(workflow.includes('ops/verify_mukono_demo.py'));
  assert.equal(workflow.includes('ref: main'), false);
  assert.equal(workflow.includes('KATS_MUKONO_DATABASE_URL=postgresql'), false);
  assert.ok(script.includes('GITHUB_ACTIONS'));
  assert.ok(script.includes('GITHUB_REF'));
  assert.ok(script.includes('refs/heads/perez'));
  assert.ok(script.includes('KATS_MUKONO_RUNTIME_DATABASE_URL'));
  assert.ok(script.includes('NOBYPASSRLS'));
  assert.ok(script.includes('GRANT kats_runtime TO katsproperty_owner'));
  assert.ok(script.includes('WITH ADMIN OPTION, INHERIT FALSE, SET FALSE'));
  assert.ok(script.includes('membership.admin_option'));
  assert.ok(seed.includes('BRANCH_ID = "br-aged-art-bc5duvy4"'));
  assert.ok(seed.includes('KATS_MUKONO_DEMO_SEED'));
  assert.ok(seed.includes('parsed.username != "katsproperty_owner"'));
});

test('runtime role must be least-privilege and authenticate on the dedicated pooled endpoint', () => {
  const script = read('../ops/setup_mukono_neon_demo.py');
  assert.ok(script.includes('ep-lucky-wildflower-bc3vozmv-pooler.c-16.us-east-1.aws.neon.tech'));
  for (const flag of ['NOSUPERUSER','NOCREATEDB','NOCREATEROLE','NOINHERIT','NOREPLICATION','NOBYPASSRLS']) {
    assert.ok(script.includes(flag), 'missing runtime restriction: ' + flag);
  }
  assert.ok(script.includes('SELECT current_user, current_database(),'));
  assert.ok(script.includes('Restricted pooled runtime role authenticated over verified TLS'));
});

test('database verifier checks tenant links, reconciled invoices and double-entry control totals', () => {
  const verifier = read('../ops/verify_mukono_demo.py');
  for (const token of [
    'len(users) == 105', 'len(properties) == 10', 'len(rooms) == 120',
    'len(tenants) == 100', 'len(leases) == 100', 'len(invoices) == 200',
    'invoice_paid_total', 'journal_events == len(payments)',
    'sum(line.debit_ugx', 'sum(line.credit_ugx'
  ]) assert.ok(verifier.includes(token), 'missing verifier control: ' + token);
});
