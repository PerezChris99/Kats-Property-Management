import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8');

test('desktop install control remains available when the panel is collapsed or the app is installed', () => {
  const app = read('src/App.jsx');
  const component = read('src/PwaInstallButton.jsx');
  assert.ok(app.includes("import { PwaInstallNotice } from './PwaInstallButton';"));
  assert.ok(app.includes('<PwaInstallNotice/>'));
  assert.ok(component.includes('className="kats-pwa-install-widget"'));
  assert.ok(component.includes('className="kats-pwa-install-launcher"'));
  assert.ok(component.includes('aria-expanded={expanded}'));
  assert.ok(component.includes('Already installed on desktop'));
  assert.ok(component.includes('KATS is installed on this desktop'));
  assert.ok(component.includes('if (!isDesktopBrowser()) return null;'));
  assert.equal(component.includes('if (!visible || installed'), false);
  assert.ok(component.includes("window.addEventListener('beforeinstallprompt'"));
  assert.ok(component.includes("window.addEventListener('appinstalled'"));
  assert.ok(component.includes("window.matchMedia('(display-mode: standalone)')"));
  assert.ok(component.includes("localStorage.getItem(INSTALL_FLAG) === '1'"));
  assert.ok(component.includes("localStorage.setItem(INSTALL_FLAG, '1')"));
});

test('native install is initiated by the user action, with a browser-specific fallback', () => {
  const component = read('src/PwaInstallButton.jsx');
  assert.ok(component.includes('await installEvent.prompt()'));
  assert.ok(component.includes('onClick={() => requestInstall('));
  assert.ok(component.includes('Install page as app'));
  assert.ok(component.includes('File → Add to Dock'));
  assert.ok(component.includes('Firefox desktop does not currently offer'));
});

test('PWA remains a standalone app with privacy-safe offline shell', () => {
  const manifest = JSON.parse(read('public/manifest.webmanifest'));
  const worker = read('public/sw.js');
  assert.equal(manifest.display, 'standalone');
  assert.ok(manifest.icons.some(icon => icon.sizes === '192x192'));
  assert.ok(manifest.icons.some(icon => icon.sizes === '512x512'));
  assert.ok(worker.includes("url.pathname.startsWith('/api/')"));
  assert.ok(worker.includes("url.pathname === '/app-version.json'"));
  assert.ok(worker.includes("fetch(request).catch"));
});
