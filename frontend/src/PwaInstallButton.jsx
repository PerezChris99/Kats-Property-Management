import { useEffect, useState } from 'react';
import { Check, Download, Monitor, X } from 'lucide-react';

// The browser controls eligibility and only permits prompting from a user gesture.
// Do not persist an "installed" flag: uninstalling a PWA does not notify this page,
// so a saved flag can leave a stale installed state indefinitely.
let pendingInstallEvent = null;
if (typeof window !== 'undefined') {
  window.addEventListener('beforeinstallprompt', event => {
    event.preventDefault();
    pendingInstallEvent = event;
    window.dispatchEvent(new Event('kats:pwa-install-available'));
  });
  window.addEventListener('appinstalled', () => {
    pendingInstallEvent = null;
    window.dispatchEvent(new Event('kats:pwa-install-complete'));
  });
}

function isStandalone() {
  if (typeof window === 'undefined') return false;
  return window.matchMedia('(display-mode: standalone)').matches ||
    window.matchMedia('(display-mode: minimal-ui)').matches ||
    window.navigator.standalone === true;
}

function isDesktopBrowser() {
  if (typeof navigator === 'undefined') return false;
  const mobile = /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent) ||
    (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  return !mobile;
}

function usePwaInstallState() {
  const [installEvent, setInstallEvent] = useState(pendingInstallEvent);
  // Only report installed while this page is actually running in standalone mode.
  // appinstalled confirms a completed prompt, not that the app remains installed
  // after the user later removes it from the browser's app manager.
  const [installed, setInstalled] = useState(isStandalone);
  const [justInstalled, setJustInstalled] = useState(false);

  useEffect(() => {
    const standaloneMedia = window.matchMedia('(display-mode: standalone)');
    const minimalMedia = window.matchMedia('(display-mode: minimal-ui)');
    const updateDisplayMode = () => setInstalled(isStandalone());
    const onFocus = () => {
      updateDisplayMode();
      setJustInstalled(false);
    };
    const onVisibilityChange = () => {
      if (!document.hidden) onFocus();
    };
    const available = () => setInstallEvent(pendingInstallEvent);
    const complete = () => {
      pendingInstallEvent = null;
      setInstallEvent(null);
      setJustInstalled(true);
      updateDisplayMode();
    };
    window.addEventListener('kats:pwa-install-available', available);
    window.addEventListener('kats:pwa-install-complete', complete);
    window.addEventListener('focus', onFocus);
    document.addEventListener('visibilitychange', onVisibilityChange);
    standaloneMedia.addEventListener?.('change', updateDisplayMode);
    minimalMedia.addEventListener?.('change', updateDisplayMode);
    return () => {
      window.removeEventListener('kats:pwa-install-available', available);
      window.removeEventListener('kats:pwa-install-complete', complete);
      window.removeEventListener('focus', onFocus);
      document.removeEventListener('visibilitychange', onVisibilityChange);
      standaloneMedia.removeEventListener?.('change', updateDisplayMode);
      minimalMedia.removeEventListener?.('change', updateDisplayMode);
    };
  }, []);

  return { installEvent, setInstallEvent, installed, justInstalled };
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
      // Wait for appinstalled/display-mode confirmation before showing "installed".
      setHelpOpen(false);
    } else {
      setHelpOpen(true);
    }
  } catch {
    setHelpOpen(true);
  }
}

/**
 * Desktop install control. The launcher remains visible while the panel is
 * collapsed. Install/reinstall instructions remain available in both modes.
 */
export function PwaInstallNotice() {
  const { installEvent, setInstallEvent, installed, justInstalled } = usePwaInstallState();
  const [expanded, setExpanded] = useState(() => !isStandalone());
  const [helpOpen, setHelpOpen] = useState(false);

  if (!isDesktopBrowser()) return null;

  const helpText = installed
    ? 'To reinstall KATS, open the browser version of this site, then uninstall the existing app from your browser’s installed-app management (Chrome or Edge: menu → Apps → Manage apps → KATS → Uninstall). Return to this page and choose Install KATS. To launch the current installation, use the Windows Start menu, taskbar, macOS Applications, or your browser’s installed-apps list.'
    : 'If the browser offers installation, choose Install KATS. If no native prompt appears, use Chrome or Edge: select the install icon in the address bar, or open the browser menu → Apps → Install page as app (wording varies by browser version). On macOS Safari, choose File → Add to Dock. If KATS is already installed, launch it from your apps list or uninstall that copy first, then return here to install it again. Firefox desktop does not currently provide the same native Chromium PWA install prompt.';

  return <div className="kats-pwa-install-widget">
    {expanded && <aside className="kats-pwa-install-notice" aria-label="KATS desktop app installation" role="region" aria-live="polite">
      <div className="kats-pwa-install-heading">
        <span className="kats-pwa-install-icon">
          {installed ? <Check size={18} aria-hidden="true"/> : <Monitor size={18} aria-hidden="true"/>}
        </span>
        <div>
          <strong>{installed ? 'KATS is running as an installed desktop app' : 'Install KATS on your desktop'}</strong>
          <small>{installed ? 'Your desktop app is open and ready to use.' : 'Open your property workspace in its own app window.'}</small>
        </div>
        <button type="button" className="kats-pwa-install-close" onClick={() => setExpanded(false)} aria-label="Collapse install panel"><X size={17}/></button>
      </div>
      <div className="kats-pwa-install-actions">
        {installed
          ? <button type="button" className="kats-pwa-install-action is-installed" onClick={() => setHelpOpen(value => !value)}>
              <Check size={16} aria-hidden="true"/> Already installed
            </button>
          : <button type="button" className="kats-pwa-install-action" onClick={() => requestInstall(installEvent, setInstallEvent, setHelpOpen)}>
              <Download size={16} aria-hidden="true"/> Install KATS
            </button>}
        <button type="button" className="kats-pwa-install-action" onClick={() => setHelpOpen(true)}>
          <Download size={16} aria-hidden="true"/> Reinstall KATS
        </button>
        <span>{installed ? 'Reinstall guidance is available above.' : 'Install or reinstall KATS from this panel.'}</span>
      </div>
      {justInstalled && <p className="kats-pwa-install-help" role="status">The browser accepted the installation. Open KATS from your desktop apps list. This tab will continue to show install options until opened as the standalone app.</p>}
      {helpOpen && <div className="kats-pwa-install-help">
        {installed
          ? 'To reinstall KATS, first uninstall its current copy from your browser’s installed-app management (Chrome or Edge: browser menu → Apps → Manage apps → KATS → Uninstall). Then return to this page and choose Install KATS. If you only need to launch the existing app, open KATS from the Windows Start menu, taskbar, or your browser’s installed-apps list.'
          : 'To install KATS for the first time, use the install icon at the right of the Chrome or Edge address bar, or open the browser menu and choose Install page as app. On macOS Safari, choose File → Add to Dock. To reinstall an existing copy, first uninstall it from browser menu → Apps → Manage apps → KATS → Uninstall, then reload this page and choose Install KATS. Firefox desktop does not currently offer the same native PWA installation flow.'}
      </div>}
    </aside>}
    <button
      type="button"
      className="kats-pwa-install-launcher"
      aria-expanded={expanded}
      aria-label={expanded ? 'Collapse KATS install panel' : installed ? 'Show installed KATS desktop app options' : 'Show KATS desktop installation options'}
      onClick={() => setExpanded(value => !value)}
    >
      {installed ? <Check size={17} aria-hidden="true"/> : <Monitor size={17} aria-hidden="true"/>}
      <span>{installed ? 'KATS app options' : 'Install KATS'}</span>
    </button>
  </div>;
}
