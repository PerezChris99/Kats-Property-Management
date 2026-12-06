import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8');

test('the carousel leads with a real Ugandan house and retains five sourced photographs', () => {
  const media = read('src/site/media.js');
  const photos = [...media.matchAll(/url: '([^']+)'/g)].map(match => match[1]);
  assert.equal(photos.length, 5);
  assert.equal(photos[0], 'https://upload.wikimedia.org/wikipedia/commons/thumb/7/7a/A_rich_man%27s_home_in_Uganda.jpg/1280px-A_rich_man%27s_home_in_Uganda.jpg');
  assert.ok(media.includes("author: 'Alvinategyeka'"));
  assert.ok(media.includes("location: 'Entebbe, Uganda'"));
  assert.ok(media.includes("File:A_rich_man%27s_home_in_Uganda.jpg"));
  assert.equal((media.match(/credit:/g) || []).length, 5);
  assert.ok(photos.every(url => url.startsWith('https://')));
  assert.ok(!media.includes('generated-banner'));
  assert.ok(!media.includes('kats-property-management-hero.avif'));
});

test('the real house photograph uses the normal accessible marketing hero and photo controls', () => {
  const marketing = read('src/site/Marketing.jsx');
  const hero = marketing.slice(marketing.indexOf('function HeroCarousel'), marketing.indexOf('function TrustBand'));
  const css = read('src/site/site.css');
  assert.ok(hero.includes('className="pm-hero"'));
  assert.ok(hero.includes('aria-hidden="true"'));
  assert.ok(hero.includes('<h1>From rent due to repairs done.'));
  assert.ok(hero.includes('className="pm-hero-copy"'));
  assert.ok(hero.includes('function tick()'));
  assert.ok(!hero.includes('generated-banner'));
  assert.ok(!css.includes('pm-hero-brand-banner'));
  assert.ok(!css.includes('pm-hero-brand-accessible'));
});

test('secondary page headers use the first real house image by default', () => {
  const marketing = read('src/site/Marketing.jsx');
  assert.ok(marketing.includes('photo = PHOTOS[0]'));
});

test('social previews and the high-priority preload use the first real house photograph', () => {
  const html = read('index.html');
  assert.ok(html.includes('property="og:image"'));
  assert.ok(html.includes('https://upload.wikimedia.org/wikipedia/commons/thumb/7/7a/A_rich_man%27s_home_in_Uganda.jpg/1280px-A_rich_man%27s_home_in_Uganda.jpg'));
  assert.ok(html.includes('type="image/jpeg" href="https://upload.wikimedia.org/wikipedia/commons/thumb/7/7a/A_rich_man%27s_home_in_Uganda.jpg/1280px-A_rich_man%27s_home_in_Uganda.jpg"'));
  assert.ok(html.includes('content="image/jpeg"'));
  assert.ok(!html.includes('kats-property-management-hero.avif'));
});

test('the attribution page credits all five real house and property photographs', () => {
  const marketing = read('src/site/Marketing.jsx');
  const page = marketing.slice(marketing.indexOf('export function ImageAttributionsPage'));
  assert.ok(page.includes('All five hero-carousel photographs show real homes'));
  assert.ok(page.includes('Creative Commons Attribution-ShareAlike 4.0'));
  assert.ok(page.includes('photo.credit'));
  assert.ok(!page.includes('Original AI-generated artwork'));
});
