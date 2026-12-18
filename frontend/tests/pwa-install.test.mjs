import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8');

test('desktop install control remains available when the panel is collapsed or the app is running standalone', () => {
  const app = read('src/App.jsx');
  const component = read('src/PwaInstallButton.jsx');
  assert.ok(app.includes("import { PwaInstallNotice } from './PwaInstallButton';"));
  assert.ok(app.includes('<PwaInstallNotice/>'));
  assert.ok(component.includes('className="kats-pwa-install-widget"'));
  assert.ok(component.includes('kats-pwa-install-launcher${dragging ?'));
  assert.ok(component.includes('aria-expanded={expanded}'));
  assert.ok(component.includes('Running as app'));
  assert.ok(component.includes('Reinstall KATS'));
  assert.ok(component.includes('KATS is running as an installed desktop app'));
  assert.ok(component.includes('if (!isDesktopBrowser()) return null;'));
  assert.equal(component.includes('if (!visible || installed'), false);
  assert.ok(component.includes("window.addEventListener('beforeinstallprompt'"));
  assert.ok(component.includes("window.addEventListener('appinstalled'"));
  assert.ok(component.includes("window.matchMedia('(display-mode: standalone)')"));
});

test('an old local installed flag cannot falsely mark an uninstalled PWA as installed', () => {
  const component = read('src/PwaInstallButton.jsx');
  assert.ok(component.includes('Do not persist an "installed" flag'));
  assert.ok(component.includes('const [installed, setInstalled] = useState(isStandalone)'));
  assert.ok(component.includes('Acceptance is not a durable installed-state query.'));
  assert.ok(component.includes('const updateDisplayMode = () => setInstalled(isStandalone())'));
  assert.ok(component.includes('const onFocus = () => {'));
  assert.ok(component.includes("window.addEventListener('focus', onFocus)"));
  assert.ok(component.includes("document.addEventListener('visibilitychange', onVisibilityChange)"));
  assert.ok(component.includes('if (!document.hidden) onFocus()'));
  assert.ok(component.includes("standaloneMedia.addEventListener?.('change', updateDisplayMode)"));
  assert.ok(component.includes("minimalMedia.addEventListener?.('change', updateDisplayMode)"));
  assert.ok(component.includes('return { installEvent, setInstallEvent, installed, justInstalled }'));
  assert.ok(component.includes('justInstalled && <p className="kats-pwa-install-help" role="status">'));
  assert.equal(component.includes('window.localStorage.getItem'), false);
  assert.equal(component.includes('window.localStorage.setItem'), false);
  assert.equal(component.includes('INSTALL_FLAG'), false);
});

test('native install is initiated by the user action, with install and reinstall guidance', () => {
  const component = read('src/PwaInstallButton.jsx');
  assert.ok(component.includes('await installEvent.prompt()'));
  assert.ok(component.includes('onClick={() => requestInstall('));
  assert.ok(component.includes('Install KATS'));
  assert.ok(component.includes('Reinstall KATS'));
  assert.ok(component.includes('Apps → Manage apps → KATS → Uninstall'));
  assert.ok(component.includes('Install page as app'));
  assert.ok(component.includes('File → Add to Dock'));
  assert.ok(component.includes('Firefox desktop does not currently provide'));
  assert.ok(component.includes('If no native prompt appears'));
});

test('PWA remains a standalone app with privacy-safe offline shell', () => {
  const manifest = JSON.parse(read('public/manifest.webmanifest'));
  const worker = read('public/sw.js');
  assert.equal(manifest.display, 'standalone');
  assert.ok(manifest.icons.some(icon => icon.sizes === '192x192'));
  assert.ok(manifest.icons.some(icon => icon.sizes === '512x512'));
  assert.ok(worker.includes("url.pathname.startsWith('/api/')"));
  assert.ok(worker.includes("url.pathname === '/app-version.json'"));
  assert.ok(worker.includes('fetch(request).catch'));
});

test('install control starts as a small floating download button and can be dragged or keyboard-moved', () => {
  const component = read('src/PwaInstallButton.jsx');
  const css = read('src/site/public-elevated.css');
  assert.ok(component.includes('const [expanded, setExpanded] = useState(false)'));
  assert.ok(component.includes('<Download size={20} aria-hidden="true"/>'));
  assert.ok(component.includes('onPointerDown={beginDrag}'));
  assert.ok(component.includes('onPointerMove={moveDrag}'));
  assert.ok(component.includes('onPointerUp={finishDrag}'));
  assert.ok(component.includes('onPointerCancel={cancelDrag}'));
  assert.ok(component.includes('onKeyDown={moveWithKeyboard}'));
  assert.ok(component.includes('Alt + arrow keys to move by keyboard'));
  assert.ok(component.includes('function clampInstallPosition(x, y)'));
  assert.ok(component.includes('const panelLeft = Math.min(maxPanelLeft, Math.max(12, preferredPanelLeft))'));
  assert.ok(component.includes('const panelSpace = panelOpensDown ? availableBelow : availableAbove'));
  assert.ok(component.includes('maxHeight: Math.max(120, Math.min(560, panelSpace - 10))'));
  assert.ok(component.includes('suppressClickRef.current = true'));
  assert.ok(css.includes('width:48px;height:48px'));
  assert.ok(css.includes('pointer-events:none'));
  assert.ok(css.includes('pointer-events:auto'));
  assert.equal(css.includes('width:min(408px,calc(100vw - 28px))'), false);
  assert.equal(css.includes('.kats-pwa-install-widget {left:12px;bottom:12px;width:calc(100vw - 24px);}'), false);
});
