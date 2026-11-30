/** Pure notification cursor logic; no API, browser storage or private message data. */
export function isNewUnread(latest, previous) {
  if (!latest || typeof latest.id !== 'string') return false;
  if (!previous) return true;
  const first = Date.parse(latest.created_at);
  const last = Date.parse(previous.created_at);
  if (!Number.isFinite(first) || !Number.isFinite(last)) return false;
  // The API orders by (created_at DESC, id DESC), so a shift to an older
  // unread item (e.g. after marking the newest read) must not play a sound.
  return first > last || (first === last && latest.id > previous.id);
}
