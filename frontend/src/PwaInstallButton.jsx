import { useEffect, useState } from 'react';
import { Check, Download, Monitor, X } from 'lucide-react';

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
    window.dispatchEvent(new Event('kats:pwa-install-complete'));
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
    window.addEventListener('kats:pwa-install-complete', complete);
    window.addEventListener('appinstalled', complete);
    media.addEventListener?.('change', updateDisplayMode);
    return () => {
      window.removeEventListener('kats:pwa-install-available', available);
      window.removeEventListener('kats:pwa-install-complete', complete);
      window.removeEventListener('appinstalled', complete);
      media.removeEventListener?.('change', updateDisplayMode);
    };
  }, []);

  return { installEvent, setInstallEvent, installed, setInstalled };
}

async function requestInstall(installEvent, setInstallEvent, setInstalled, setHelpOpen) {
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
      setInstalled(true);
      setHelpOpen(false);
    } else {
      setHelpOpen(true);
    }
  } catch {
    setHelpOpen(true);
  }
}

/**
 * Desktop install control. The compact launcher is intentionally persistent:
 * collapsing the panel or completing installation never removes the control.
 */
export function PwaInstallNotice() {
  const { installEvent, setInstallEvent, installed, setInstalled } = usePwaInstallState();
  const [expanded, setExpanded] = useState(() => !isStandalone());
  const [helpOpen, setHelpOpen] = useState(false);

  if (!isDesktopBrowser()) return null;

  return <div className="kats-pwa-install-widget">
    {expanded && <aside className="kats-pwa-install-notice" aria-label="KATS desktop app installation" role="region" aria-live="polite">
      <div className="kats-pwa-install-heading">
        <span className="kats-pwa-install-icon">
          {installed ? <Check size={18} aria-hidden="true"/> : <Monitor size={18} aria-hidden="true"/>}
        </span>
        <div>
          <strong>{installed ? 'KATS is installed on this desktop' : 'Install KATS on your desktop'}</strong>
          <small>{installed ? 'Your desktop app is ready to use.' : 'Open your property workspace in its own app window.'}</small>
        </div>
        <button type="button" className="kats-pwa-install-close" onClick={() => setExpanded(false)} aria-label="Collapse install panel"><X size={17}/></button>
      </div>
      <div className="kats-pwa-install-actions">
        {installed
          ? <button type="button" className="kats-pwa-install-action is-installed" onClick={() => setHelpOpen(value => !value)}>
              <Check size={16} aria-hidden="true"/> Already installed on desktop
            </button>
          : <button type="button" className="kats-pwa-install-action" onClick={() => requestInstall(installEvent, setInstallEvent, setInstalled, setHelpOpen)}>
              <Download size={16} aria-hidden="true"/> Install app
            </button>}
        <span>{installed ? 'Click to see how to open it' : 'You can collapse this panel; the install icon stays available.'}</span>
      </div>
      {helpOpen && <div className="kats-pwa-install-help">
        {installed
          ? 'KATS is already installed. Open it from your desktop Start menu, Applications list, taskbar, or the browser’s installed-apps menu.'
          : 'In Chrome or Edge, select the install icon at the right of the address bar, or open the browser menu and choose Install page as app. On macOS Safari, choose File → Add to Dock. Firefox desktop does not currently offer the same native PWA installation flow.'}
      </div>}
    </aside>}
    <button
      type="button"
      className="kats-pwa-install-launcher"
      aria-expanded={expanded}
      aria-label={expanded ? 'Collapse KATS install panel' : installed ? 'Show installed KATS desktop app status' : 'Show KATS desktop installation options'}
      onClick={() => setExpanded(value => !value)}
    >
      {installed ? <Check size={17} aria-hidden="true"/> : <Monitor size={17} aria-hidden="true"/>}
      <span>{installed ? 'KATS installed' : 'Install KATS'}</span>
    </button>
  </div>;
}
