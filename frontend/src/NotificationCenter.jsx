import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bell, Volume2, VolumeX } from 'lucide-react';
import { api } from './lib/api';
import { isNewUnread } from './notificationLogic.mjs';

const POLL_MS = 30000;
// Ephemeral per-account cursor and one shared Web Audio context survive SPA
// navigation, but are never written to disk or sent to another account.
const lastCursorByAccount = new Map();
let sharedAudioContext = null;
const preferenceKey = (accountId) => 'kats:notification-sound:' + accountId;
function savedPreference(accountId) {
  try { return window.localStorage.getItem(preferenceKey(accountId)) === 'on'; }
  catch { return false; }
}
function storePreference(accountId, on) {
  try { window.localStorage.setItem(preferenceKey(accountId), on ? 'on' : 'off'); }
  catch { /* Optional preference persistence; never cache notification content. */ }
}
/** Two original, quiet chime tones. No external audio files or permissions. */
function chime(context) {
  const start = context.currentTime + 0.01;
  [[659.25, 0], [880, 0.15]].forEach(([frequency, offset]) => {
    const oscillator = context.createOscillator();
    const volume = context.createGain();
    oscillator.type = 'sine';
    oscillator.frequency.setValueAtTime(frequency, start + offset);
    volume.gain.setValueAtTime(0.0001, start + offset);
    volume.gain.exponentialRampToValueAtTime(0.055, start + offset + 0.022);
    volume.gain.exponentialRampToValueAtTime(0.0001, start + offset + 0.26);
    oscillator.connect(volume);
    volume.connect(context.destination);
    oscillator.start(start + offset);
    oscillator.stop(start + offset + 0.28);
  });
}

/** A private, account-scoped notification badge for every authorized workspace. */
export function NotificationCenter({ accountId }) {
  const [count, setCount] = useState(0);
  const [enabled, setEnabled] = useState(() => savedPreference(accountId));
  const [hint, setHint] = useState('');
  const audio = useRef(null);
  const soundAllowed = useRef(enabled);
  const baseline = useRef(undefined);
  const inFlight = useRef(false);

  useEffect(() => { soundAllowed.current = enabled; }, [enabled]);

  const unlockAudio = useCallback(async () => {
    const Audio = window.AudioContext || window.webkitAudioContext;
    if (!Audio) throw new Error('Audio alerts are not supported by this browser.');
    if (!sharedAudioContext || sharedAudioContext.state === 'closed')
      sharedAudioContext = new Audio();
    audio.current = sharedAudioContext;
    await audio.current.resume();
    if (audio.current.state !== 'running') throw new Error('Tap to allow notification sound.');
    return audio.current;
  }, []);

  useEffect(() => {
    // Persist only the choice, never notifications or private message bodies.
    if (!enabled) return undefined;
    const unlock = () => { void unlockAudio().catch(() => {}); };
    window.addEventListener('pointerdown', unlock, { once: true });
    window.addEventListener('keydown', unlock, { once: true });
    return () => {
      window.removeEventListener('pointerdown', unlock);
      window.removeEventListener('keydown', unlock);
    };
  }, [enabled, unlockAudio]);

  useEffect(() => {
    let active = true;
    baseline.current = lastCursorByAccount.get(accountId);
    audio.current = sharedAudioContext;
    inFlight.current = false;
    setCount(0);
    async function poll() {
      if (!active || inFlight.current || document.hidden || !navigator.onLine) return;
      inFlight.current = true;
      try {
        const result = await api('notifications/summary');
        if (!active) return;
        const unread = Number(result.unread_count);
        if (!Number.isSafeInteger(unread) || unread < 0) return;
        setCount(unread);
        const latest = result.latest || null;
        if (baseline.current === undefined) {
          // Existing unread history is never mistaken for a new arrival.
          baseline.current = latest;
          lastCursorByAccount.set(accountId, latest);
          return;
        }
        if (isNewUnread(latest, baseline.current)) {
          baseline.current = latest;
          lastCursorByAccount.set(accountId, latest);
          setHint('A new notification has arrived.');
          if (soundAllowed.current && document.visibilityState === 'visible' &&
              audio.current?.state === 'running') {
            try { chime(audio.current); }
            catch { /* Browser audio may be suspended; visual alert remains. */ }
          }
        }
      } catch {
        // Do not print private API errors or use stale cached data after logout.
      } finally {
        inFlight.current = false;
      }
    }
    const wake = () => { if (!document.hidden && navigator.onLine) void poll(); };
    void poll();
    const interval = window.setInterval(wake, POLL_MS);
    window.addEventListener('online', wake);
    window.addEventListener('focus', wake);
    document.addEventListener('visibilitychange', wake);
    window.addEventListener('kats:notifications-updated', wake);
    return () => {
      active = false;
      window.clearInterval(interval);
      window.removeEventListener('online', wake);
      window.removeEventListener('focus', wake);
      document.removeEventListener('visibilitychange', wake);
      window.removeEventListener('kats:notifications-updated', wake);
    };
  }, [accountId]);

  useEffect(() => {
    if (!hint) return undefined;
    const timer = window.setTimeout(() => setHint(''), 4800);
    return () => window.clearTimeout(timer);
  }, [hint]);

  async function toggleSound() {
    setHint('');
    if (enabled) {
      setEnabled(false);
      soundAllowed.current = false;
      storePreference(accountId, false);
      setHint('Notification sound muted.');
      return;
    }
    try {
      const context = await unlockAudio(); // A real click unlocks Web Audio.
      chime(context); // Preview once; not on page load.
      soundAllowed.current = true;
      setEnabled(true);
      storePreference(accountId, true);
      setHint('Sound alerts enabled while this workspace is open.');
    } catch {
      soundAllowed.current = false;
      setEnabled(false);
      storePreference(accountId, false);
      setHint('Audio was blocked. Try enabling it after interacting with the page.');
    }
  }

  return <div className="kats-notification-center" aria-label="Workspace notifications">
    <Link to="/notifications" className="kats-notification-link"
      aria-label={count ? `Notifications: ${count} unread` : 'Notifications'}>
      <Bell size={18} aria-hidden="true"/>
      {count > 0 && <span className="kats-notification-count" aria-hidden="true">
        {count > 99 ? '99+' : count}
      </span>}
    </Link>
    <button type="button" onClick={() => void toggleSound()}
      className="kats-notification-sound" aria-pressed={enabled}
      aria-label={enabled ? 'Mute notification sound' : 'Enable notification sound'}
      title={enabled ? 'Notification sound on — mute' : 'Enable notification sound'}>
      {enabled ? <Volume2 size={18} aria-hidden="true"/> : <VolumeX size={18} aria-hidden="true"/>}
    </button>
    {hint && <span className="kats-notification-hint" role="status">{hint}</span>}
  </div>;
}
