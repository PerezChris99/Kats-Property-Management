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
  assert.ok(component.includes('className="kats-pwa-install-launcher"'));
  assert.ok(component.includes('aria-expanded={expanded}'));
  assert.ok(component.includes('Reinstall KATS'));
  assert.ok(component.includes('KATS is running as an installed desktop app'));
  assert.ok(component.includes('if (!isDesktopBrowser()) return null;'));
  assert.equal(component.includes('if (!visible || installed'), false);
  assert.ok(component.includes("window.addEventListener('beforeinstallprompt'"));
  assert.ok(component.includes("window.addEventListener('appinstalled'"));
  assert.ok(component.includes("window.matchMedia('(display-mode: standalone)')"));
});

test('browser tab never treats a historical install event as proof that the PWA is still installed', () => {
  const component = read('src/PwaInstallButton.jsx');
  assert.ok(component.includes('Do not persist an "installed" flag'));
  assert.ok(component.includes('const [installed, setInstalled] = useState(isStandalone)'));
  assert.ok(component.includes('setJustInstalled(true)'));
  assert.ok(component.includes('const updateDisplayMode = () => setInstalled(isStandalone())'));
  assert.ok(component.includes('const onFocus = () => {'));
  assert.ok(component.includes("window.addEventListener('focus', onFocus)"));
  assert.ok(component.includes("document.addEventListener('visibilitychange', onVisibilityChange)"));
  assert.ok(component.includes('if (!document.hidden) onFocus()'));
  assert.ok(component.includes('standaloneMedia.addEventListener?.(\'change\', updateDisplayMode)'));
  assert.ok(component.includes('minimalMedia.addEventListener?.(\'change\', updateDisplayMode)'));
  assert.equal(component.includes('localStorage'), false);
  assert.equal(component.includes('INSTALL_FLAG'), false);
  assert.equal(component.includes('setInstalled(true)'), false);
});

test('install and reinstall actions always remain available with manual browser guidance', () => {
  const component = read('src/PwaInstallButton.jsx');
  assert.ok(component.includes('await installEvent.prompt()'));
  assert.ok(component.includes('onClick={() => requestInstall('));
  assert.ok(component.includes("{installed ? 'Reinstall KATS' : 'Install KATS'}"));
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
