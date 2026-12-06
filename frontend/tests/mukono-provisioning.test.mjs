import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8');

test('Mukono seed workflow is manual, confirmation-gated and keeps database credentials in GitHub environment secrets', () => {
  const workflow = read('../.github/workflows/provision-mukono-demo.yml');
  const script = read('../ops/seed_mukono_demo.py');
  assert.ok(workflow.includes('workflow_dispatch:'));
  assert.ok(workflow.includes('MUKONO-DEMO-BRANCH'));
  assert.ok(workflow.includes('secrets.KATS_MUKONO_DATABASE_URL'));
  assert.ok(workflow.includes('ref: main'));
  assert.ok(workflow.includes('db upgrade'));
  assert.ok(workflow.includes('ops/seed_mukono_demo.py'));
  assert.ok(workflow.includes('ops/verify_mukono_demo.py'));
  assert.ok(script.includes('BRANCH_ID = "br-fancy-field-bcowfi2x"'));
  assert.ok(script.includes('KATS_MUKONO_DEMO_SEED'));
});

import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8');

test('database verifier checks tenant links, reconciled invoices and double-entry control totals', () => {
  const verifier = read('../ops/verify_mukono_demo.py');
  for (const token of [
    'len(users) == 105', 'len(properties) == 10', 'len(rooms) == 120',
    'len(tenants) == 100', 'len(leases) == 100', 'len(invoices) == 200',
    'invoice_paid_total', 'journal_events == len(payments)',
    'sum(line.debit_ugx', 'sum(line.credit_ugx'
  ]) assert.ok(verifier.includes(token), 'missing verifier control: ' + token);
});
