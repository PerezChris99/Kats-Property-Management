import { useEffect, useState } from 'react';
import { Check, Download, Monitor, X } from 'lucide-react';

// The browser controls eligibility and only permits prompting from a user gesture.
// Do not persist an "installed" flag: uninstalling a PWA does not notify this page,
// and browsers do not expose a reliable cross-browser installed-app query.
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
  // The appinstalled event is a completion signal, not proof that the app remains
  // installed after the user later removes it from the browser's app manager.
  const [installed, setInstalled] = useState(isStandalone);
  const [justInstalled, setJustInstalled] = useState(false);

  useEffect(() => {
    const standaloneMedia = window.matchMedia('(display-mode: standalone)');
    const minimalMedia = window.matchMedia('(display-mode: minimal-ui)');
    const updateDisplayMode = () => {
      const runningStandalone = isStandalone();
      setInstalled(runningStandalone);
      if (!runningStandalone) setJustInstalled(false);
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
    window.addEventListener('focus', updateDisplayMode);
    document.addEventListener('visibilitychange', updateDisplayMode);
    standaloneMedia.addEventListener?.('change', updateDisplayMode);
    minimalMedia.addEventListener?.('change', updateDisplayMode);
    return () => {
      window.removeEventListener('kats:pwa-install-available', available);
      window.removeEventListener('kats:pwa-install-complete', complete);
      window.removeEventListener('focus', updateDisplayMode);
      document.removeEventListener('visibilitychange', updateDisplayMode);
      standaloneMedia.removeEventListener?.('change', updateDisplayMode);
      minimalMedia.removeEventListener?.('change', updateDisplayMode);
    };
  }, []);

  return { installEvent, setInstallEvent, installed, justInstalled };
}

async function requestInstall(installEvent, setInstallEvent, setHelpOpen) {
  // The browser may withhold beforeinstallprompt when installation is unavailable,
  // already present, or not yet eligible. Always retain a manual install/reinstall
  // path instead of hiding the action or inferring an installed state.
  if (!installEvent) {
    setHelpOpen(true);
    return;
  }
  pendingInstallEvent = null;
  setInstallEvent(null);
  try {
    await installEvent.prompt();
    const choice = await installEvent.userChoice;
    // Acceptance is not the same as a durable installed-state query. The
    // appinstalled event and standalone display mode are handled independently.
    setHelpOpen(true);
    if (choice?.outcome !== 'accepted') setHelpOpen(true);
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
    : 'If the browser offers installation, choose Install KATS. If no native prompt appears, use Chrome or Edge: select the install icon in the address bar, or open the browser menu → Save and share / Apps → Install page as app (wording varies by browser version). On macOS Safari, choose File → Add to Dock. If KATS is already installed, launch it from your apps list or uninstall that copy first, then return here to install it again. Firefox desktop does not currently provide the same native Chromium PWA install prompt.';

  return <div className="kats-pwa-install-widget">
    {expanded && <aside className="kats-pwa-install-notice" aria-label="KATS desktop app installation" role="region" aria-live="polite">
      <div className="kats-pwa-install-heading">
        <span className="kats-pwa-install-icon">
          {installed ? <Check size={18} aria-hidden="true"/> : <Monitor size={18} aria-hidden="true"/>}
        </span>
        <div>
          <strong>{installed ? 'KATS is running as an installed desktop app' : 'Install KATS on your desktop'}</strong>
          <small>{installed ? 'You can reinstall it or open the existing app.' : 'Install or reinstall the property workspace as a desktop app.'}</small>
        </div>
        <button type="button" className="kats-pwa-install-close" onClick={() => setExpanded(false)} aria-label="Collapse install panel"><X size={17}/></button>
      </div>
      <div className="kats-pwa-install-actions">
        <button type="button" className="kats-pwa-install-action" onClick={() => requestInstall(installEvent, setInstallEvent, setHelpOpen)}>
          <Download size={16} aria-hidden="true"/> {installed ? 'Reinstall KATS' : 'Install KATS'}
        </button>
        {installed && <button type="button" className="kats-pwa-install-action is-installed" onClick={() => setHelpOpen(value => !value)}>
          <Check size={16} aria-hidden="true"/> Running as app
        </button>}
        <span>{installed ? 'Installation options remain available.' : 'If the browser does not show an install prompt, use the instructions below.'}</span>
      </div>
      {justInstalled && <p className="kats-pwa-install-help" role="status">The browser accepted the installation. Open KATS from your desktop apps list. This tab will continue to show install options until opened as the standalone app.</p>}
      {helpOpen && <div className="kats-pwa-install-help">{helpText}</div>}
    </aside>}
    <button
      type="button"
      className="kats-pwa-install-launcher"
      aria-expanded={expanded}
      aria-label={expanded ? 'Collapse KATS install panel' : installed ? 'Show KATS reinstall options' : 'Show KATS installation options'}
      onClick={() => setExpanded(value => !value)}
    >
      {installed ? <Check size={17} aria-hidden="true"/> : <Monitor size={17} aria-hidden="true"/>}
      <span>{installed ? 'KATS app options' : 'Install KATS'}</span>
    </button>
  </div>;
}
