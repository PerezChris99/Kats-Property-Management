import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { isNewUnread } from '../src/notificationLogic.mjs';

const read = p => readFileSync(new URL('../' + p, import.meta.url), 'utf8');

test('fresh unread notifications ring only after initial baseline and only for later arrivals', () => {
  const old = { id: 'a', created_at: '2026-11-30T09:00:00.000Z' };
  const later = { id: 'z', created_at: '2026-11-30T09:00:01.000Z' };
  const sameLater = { id: 'z', created_at: old.created_at };
  const sameEarlier = { id: '0', created_at: old.created_at };
  assert.equal(isNewUnread(old, null), true);
  assert.equal(isNewUnread(old, old), false);
  assert.equal(isNewUnread(later, old), true);
  assert.equal(isNewUnread(old, later), false);
  assert.equal(isNewUnread(sameLater, old), true);
  assert.equal(isNewUnread(sameEarlier, old), false);
  assert.equal(isNewUnread(null, old), false);
  assert.equal(isNewUnread({ id: 'broken', created_at: 'bad' }, old), false);
});

test('bell polls only the authenticated account summary without caching message bodies', () => {
  const src = read('src/NotificationCenter.jsx');
  const app = read('src/App.jsx');
  const server = read('../backend/app/extra_api.py');
  assert.ok(app.includes('<NotificationCenter key={user.id} accountId={user.id}/>'));
  assert.ok(src.includes("api('notifications/summary')"));
  assert.ok(src.includes('baseline.current === undefined'), 'first poll must be silent');
  assert.ok(src.includes("document.visibilityState === 'visible'"));
  assert.ok(src.includes('!navigator.onLine'));
  assert.ok(src.includes('soundAllowed.current'));
  assert.ok(src.includes('window.setInterval(wake, POLL_MS)'));
  assert.ok(src.includes("window.addEventListener('kats:notifications-updated', wake)"));
  assert.ok(src.includes('window.localStorage.setItem(preferenceKey(accountId), on'));
  assert.ok(!src.includes('localStorage.setItem(preferenceKey(accountId), JSON.stringify('));
  assert.ok(src.includes('await unlockAudio()'), 'browser gesture must unlock audio');
  assert.ok(src.includes("oscillator.type = 'sine'"));
  assert.ok(src.includes("setHint('A new notification has arrived.')"));
  assert.ok(server.includes('def notifications_summary():'));
  assert.ok(server.includes('user_id=user.id, channel="IN_APP", read_at=None'));
  assert.ok(server.includes('channel="IN_APP"'), 'email outbox is not shown as an in-app notification');
  assert.ok(server.includes('serialize(latest, "id", "created_at", "kind")'));
});

test('staff and tenant notifications are accessible without audible autoplay', () => {
  const src = read('src/NotificationCenter.jsx');
  const modules = read('src/Modules.jsx');
  const styles = read('src/update-notice.css');
  assert.ok(src.includes('Enable notification sound'));
  assert.ok(src.includes('Mute notification sound'));
  assert.ok(src.includes('aria-pressed={enabled}'));
  assert.ok(src.includes('async function toggleSound()'));
  assert.ok(src.includes("new Event('kats:notifications-updated')") === false);
  assert.ok(modules.includes("new Event('kats:notifications-updated')"));
  assert.ok(modules.includes("api('notifications/' + id + '/read'"));
  assert.ok(styles.includes('.kats-notification-count'));
  assert.ok(styles.includes('.kats-notification-unread'));
});
