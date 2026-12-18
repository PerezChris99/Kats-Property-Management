import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8');

test('Mukono provisioning requires an explicit operator and the exact isolated Neon target', () => {
  const script = read('../ops/setup_mukono_neon_demo.py');
  const seed = read('../ops/seed_mukono_demo.py');
  const verifier = read('../ops/verify_mukono_demo.py');

  assert.ok(script.includes('KATS_MUKONO_OPERATOR_RUN'));
  assert.ok(script.includes('KATS_MUKONO_NEON_SETUP'));
  assert.ok(script.includes('GITHUB_REPOSITORY'));
  assert.ok(script.includes('PerezChris99/Kats-Property-Management'));
  assert.ok(script.includes('refs/heads/perez'));
  assert.ok(script.includes('validate_target_environment'));
  assert.ok(script.includes('KATS_MUKONO_RUNTIME_DATABASE_URL'));
  assert.ok(script.includes('KATS_TASK_MODE'));
  assert.ok(script.includes('MTN_MOMO_ENABLED'));
  assert.ok(script.includes('AIRTEL_MONEY_ENABLED'));
  assert.ok(script.includes('EFRIS_ENABLED'));
  assert.ok(seed.includes('PROJECT_ID = "little-mountain-04838983"'));
  assert.ok(seed.includes('BRANCH_ID = "br-aged-art-bc5duvy4"'));
  assert.ok(seed.includes('KATS_MUKONO_DEMO_SEED'));
  assert.ok(seed.includes('parsed.username != "katsproperty_owner"'));
  assert.ok(verifier.includes('validate_target_environment'));
  assert.ok(verifier.includes('len(users) == 105'));
  assert.ok(verifier.includes('len(properties) == 10'));
  assert.ok(verifier.includes('len(rooms) == 120'));
  assert.ok(verifier.includes('len(tenants) == 100'));
  assert.ok(verifier.includes('len(leases) == 100'));
  assert.ok(verifier.includes('len(invoices) == 200'));
  assert.ok(verifier.includes('journal_events == len(payments)'));
  assert.ok(verifier.includes('sum(line.debit_ugx'));
  assert.ok(verifier.includes('sum(line.credit_ugx'));
});

test('runtime database login is least privilege and proves the separate pooled TLS connection', () => {
  const script = read('../ops/setup_mukono_neon_demo.py');
  assert.ok(script.includes('ep-lucky-wildflower-bc3vozmv-pooler.c-16.us-east-1.aws.neon.tech'));
  assert.ok(script.includes('parsed.username != "kats_runtime"'));
  assert.ok(script.includes('sslmode=verify-full'));
  assert.ok(script.includes('validate_runtime_database_url'));
  assert.ok(script.includes('configure_runtime_role'));
  for (const flag of [
    'NOSUPERUSER', 'NOCREATEDB', 'NOCREATEROLE',
    'NOINHERIT', 'NOREPLICATION', 'NOBYPASSRLS',
  ]) assert.ok(script.includes(flag), 'missing runtime restriction: ' + flag);
  const normalized = script.replace(/\s+/g, ' ');
  assert.ok(normalized.includes('SELECT current_user, current_database()'));
  assert.ok(script.includes('Restricted pooled runtime role authenticated over verified TLS'));
  assert.ok(script.includes('FORCE-RLS tables expose no rows without an authenticated actor context'));
});
