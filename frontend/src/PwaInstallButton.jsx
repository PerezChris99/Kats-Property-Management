import { useEffect, useRef, useState } from 'react';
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

function clampInstallPosition(x, y) {
  if (typeof window === 'undefined') return { x, y };
  const maxX = Math.max(12, window.innerWidth - 60);
  const maxY = Math.max(12, window.innerHeight - 60);
  return {
    x: Math.min(Math.max(12, x), maxX),
    y: Math.min(Math.max(12, y), maxY),
  };
}

function initialInstallPosition() {
  if (typeof window === 'undefined') return { x: 12, y: 12 };
  return clampInstallPosition(window.innerWidth - 60, window.innerHeight - 60);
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
  // Browsers may withhold beforeinstallprompt when installation is unavailable,
  // already present, or not yet eligible. Keep manual install/reinstall guidance.
  if (!installEvent) {
    setHelpOpen(true);
    return;
  }
  pendingInstallEvent = null;
  setInstallEvent(null);
  try {
    await installEvent.prompt();
    await installEvent.userChoice;
    // Acceptance is not a durable installed-state query. appinstalled and
    // standalone display mode are handled independently.
    setHelpOpen(true);
  } catch {
    setHelpOpen(true);
  }
}

/** A compact, draggable desktop PWA install/reinstall control. */
export function PwaInstallNotice() {
  const { installEvent, setInstallEvent, installed, justInstalled } = usePwaInstallState();
  // Start collapsed on every account and in both browser/standalone contexts.
  const [expanded, setExpanded] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [position, setPosition] = useState(initialInstallPosition);
  const [dragging, setDragging] = useState(false);
  const dragRef = useRef(null);
  const suppressClickRef = useRef(false);

  useEffect(() => {
    const onResize = () => setPosition(current => clampInstallPosition(current.x, current.y));
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);

  if (!isDesktopBrowser()) return null;

  const beginDrag = event => {
    if (event.pointerType === 'mouse' && event.button !== 0) return;
    dragRef.current = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      originX: position.x,
      originY: position.y,
      moved: false,
    };
    try {
      event.currentTarget.setPointerCapture(event.pointerId);
    } catch {
      // Pointer capture is an enhancement; pointer events still work without it.
    }
  };

  const moveDrag = event => {
    const drag = dragRef.current;
    if (!drag || drag.pointerId !== event.pointerId) return;
    const dx = event.clientX - drag.startX;
    const dy = event.clientY - drag.startY;
    if (!drag.moved && Math.hypot(dx, dy) < 6) return;
    drag.moved = true;
    suppressClickRef.current = true;
    setDragging(true);
    event.preventDefault();
    setPosition(clampInstallPosition(drag.originX + dx, drag.originY + dy));
  };

  const finishDrag = event => {
    const drag = dragRef.current;
    if (!drag || drag.pointerId !== event.pointerId) return;
    if (drag.moved) suppressClickRef.current = true;
    try {
      if (event.currentTarget.hasPointerCapture?.(event.pointerId)) {
        event.currentTarget.releasePointerCapture(event.pointerId);
      }
    } catch {
      // The pointer may already have been released by the browser.
    }
    dragRef.current = null;
    setDragging(false);
  };

  const cancelDrag = () => {
    dragRef.current = null;
    suppressClickRef.current = false;
    setDragging(false);
  };

  const togglePanel = () => {
    if (suppressClickRef.current) {
      suppressClickRef.current = false;
      return;
    }
    setExpanded(value => !value);
  };

  const moveWithKeyboard = event => {
    if (!event.altKey) return;
    const step = event.shiftKey ? 32 : 12;
    const offsets = {
      ArrowLeft: [-step, 0],
      ArrowRight: [step, 0],
      ArrowUp: [0, -step],
      ArrowDown: [0, step],
    };
    const offset = offsets[event.key];
    if (!offset) return;
    event.preventDefault();
    setPosition(current => clampInstallPosition(current.x + offset[0], current.y + offset[1]));
  };

  const anchorOnRight = position.x > window.innerWidth / 2;
  const panelWidth = Math.min(380, Math.max(0, window.innerWidth - 24));
  const maxPanelLeft = Math.max(12, window.innerWidth - 12 - panelWidth);
  const preferredPanelLeft = anchorOnRight ? position.x + 48 - panelWidth : position.x;
  const panelLeft = Math.min(maxPanelLeft, Math.max(12, preferredPanelLeft));
  const availableAbove = Math.max(0, position.y - 12);
  const availableBelow = Math.max(0, window.innerHeight - position.y - 60);
  const panelOpensDown = availableBelow >= availableAbove;
  const panelSpace = panelOpensDown ? availableBelow : availableAbove;
  const panelPlacement = {
    left: panelLeft - position.x,
    ...(panelOpensDown ? { top: 'calc(100% + 10px)' } : { bottom: 'calc(100% + 10px)' }),
    maxHeight: Math.max(120, Math.min(560, panelSpace - 10)),
  };

  const helpText = installed
    ? 'To reinstall KATS, open the browser version of this site, then uninstall the existing app from your browser’s installed-app management (Chrome or Edge: menu → Apps → Manage apps → KATS → Uninstall). Return to this page and choose Install KATS. To launch the current installation, use the Windows Start menu, taskbar, macOS Applications, or your browser’s installed-apps list.'
    : 'If the browser offers installation, choose Install KATS. If no native prompt appears, use Chrome or Edge: select the install icon in the address bar, or open the browser menu → Apps → Install page as app (wording varies by browser version). On macOS Safari, choose File → Add to Dock. If KATS is already installed, launch it from your apps list or uninstall that copy first, then return here to install it again. Firefox desktop does not currently provide the same native Chromium PWA install prompt.';

  return <div
    className="kats-pwa-install-widget"
    style={{ left: position.x, top: position.y }}
  >
    {expanded && <aside
      className="kats-pwa-install-notice"
      style={panelPlacement}
      aria-label="KATS desktop app installation"
      role="region"
      aria-live="polite"
    >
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
      className={`kats-pwa-install-launcher${dragging ? ' is-dragging' : ''}`}
      aria-expanded={expanded}
      aria-label={expanded ? 'Collapse KATS install options' : 'Open KATS install and reinstall options'}
      title="Drag to move • Click to open install options • Alt + arrow keys to move by keyboard"
      aria-keyshortcuts="Alt+ArrowUp Alt+ArrowDown Alt+ArrowLeft Alt+ArrowRight"
      onPointerDown={beginDrag}
      onPointerMove={moveDrag}
      onPointerUp={finishDrag}
      onPointerCancel={cancelDrag}
      onKeyDown={moveWithKeyboard}
      onClick={togglePanel}
    >
      <Download size={20} aria-hidden="true"/>
    </button>
  </div>;
}
