import { useEffect, useState } from 'react';
import { Download, Monitor, X } from 'lucide-react';

// Capture beforeinstallprompt as soon as the app module loads. The browser
// controls eligibility and only permits prompting from a user gesture.
const INSTALL_FLAG = 'kats.pwa-installed.v1';
let pendingInstallEvent = null;
if (typeof window !== 'undefined') {
  window.addEventListener('beforeinstallprompt', event => {
    event.preventDefault();
    pendingInstallEvent = event;
    window.dispatchEvent(new Event('kats:pwa-install-available'));
  });
  window.addEventListener('appinstalled', () => {
    pendingInstallEvent = null;
    try { window.localStorage.setItem(INSTALL_FLAG, '1'); } catch { /* Browser storage may be disabled. */ }
  });
}

function isStandalone() {
  if (typeof window === 'undefined') return false;
  const displayMode = window.matchMedia('(display-mode: standalone)').matches ||
    window.matchMedia('(display-mode: minimal-ui)').matches ||
    window.navigator.standalone === true;
  let installRecorded = false;
  try { installRecorded = window.localStorage.getItem(INSTALL_FLAG) === '1'; } catch { /* Ignore unavailable storage. */ }
  return displayMode || installRecorded;
}

function isDesktopBrowser() {
  if (typeof navigator === 'undefined') return false;
  const mobile = /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent) ||
    (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  return !mobile;
}

function usePwaInstallState() {
  const [installEvent, setInstallEvent] = useState(pendingInstallEvent);
  const [installed, setInstalled] = useState(isStandalone);

  useEffect(() => {
    const media = window.matchMedia('(display-mode: standalone)');
    const updateDisplayMode = () => setInstalled(isStandalone());
    const available = () => setInstallEvent(pendingInstallEvent);
    const complete = () => {
      pendingInstallEvent = null;
      setInstallEvent(null);
      setInstalled(true);
    };
    window.addEventListener('kats:pwa-install-available', available);
    window.addEventListener('appinstalled', complete);
    media.addEventListener?.('change', updateDisplayMode);
    return () => {
      window.removeEventListener('kats:pwa-install-available', available);
      window.removeEventListener('appinstalled', complete);
      media.removeEventListener?.('change', updateDisplayMode);
    };
  }, []);

  return { installEvent, setInstallEvent, installed };
}

async function requestInstall(installEvent, setInstallEvent, setHelpOpen) {
  if (!installEvent) {
    setHelpOpen(true);
    return;
  }
  pendingInstallEvent = null;
  setInstallEvent(null);
  try {
    await installEvent.prompt();
    const choice = await installEvent.userChoice;
    if (choice?.outcome === 'accepted') {
      try { window.localStorage.setItem(INSTALL_FLAG, '1'); } catch { /* Browser storage may be disabled. */ }
    } else {
      setHelpOpen(true);
    }
  } catch {
    setHelpOpen(true);
  }
}

/**
 * A small in-app desktop install notice. It reappears on every fresh visit
 * until the browser reports the app is installed. Closing it only dismisses
 * the current visit; no persistent preference or privileged browser API is used.
 */
export function PwaInstallNotice() {
  const { installEvent, setInstallEvent, installed } = usePwaInstallState();
  const [visible, setVisible] = useState(() => isDesktopBrowser() && !isStandalone());
  const [helpOpen, setHelpOpen] = useState(false);

  useEffect(() => {
    if (installed) setVisible(false);
  }, [installed]);

  if (!visible || installed || !isDesktopBrowser()) return null;

  return <aside className="kats-pwa-install-notice" aria-label="Install KATS desktop app" role="region" aria-live="polite">
    <div className="kats-pwa-install-heading">
      <span className="kats-pwa-install-icon"><Monitor size={18} aria-hidden="true"/></span>
      <div><strong>Install KATS on your desktop</strong><small>Open your property workspace in its own app window.</small></div>
      <button type="button" className="kats-pwa-install-close" onClick={() => setVisible(false)} aria-label="Dismiss install notice"><X size={17}/></button>
    </div>
    <div className="kats-pwa-install-actions">
      <button type="button" className="kats-pwa-install-action" onClick={() => requestInstall(installEvent, setInstallEvent, setHelpOpen)}>
        <Download size={16} aria-hidden="true"/> Install app
      </button>
      <span>Shown again next visit until installed</span>
    </div>
    {helpOpen && <div className="kats-pwa-install-help">
      {installEvent
        ? 'Your browser did not complete the installation. Use its Install app option to try again.'
        : 'In Chrome or Edge, select the install icon at the right of the address bar, or open the browser menu and choose Install page as app. On macOS Safari, choose File → Add to Dock. Firefox desktop does not currently offer the same native PWA installation flow.'}
    </div>}
  </aside>;
}
