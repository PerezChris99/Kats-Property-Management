import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8');

test('the public hero replaces one Commons photograph with the local KATS banner', () => {
  const media = read('src/site/media.js');
  const urls = [...media.matchAll(/url: '([^']+)'/g)].map(match => match[1]);
  assert.equal(urls.length, 5);
  assert.equal(urls[0], '/images/kats-property-management-hero.avif');
  assert.ok(media.includes("kind: 'generated-banner'"));
  assert.ok(!media.includes('Apartment_block_in_kololo_Kampala.jpg'));
  assert.equal((media.match(/credit:/g) || []).length, 4);
  assert.ok(urls.slice(1).every(url => url.startsWith('https://')));
});

test('the banner keeps its embedded copy intact and exposes accessible image text', () => {
  const marketing = read('src/site/Marketing.jsx');
  const hero = marketing.slice(marketing.indexOf('function HeroCarousel'), marketing.indexOf('function TrustBand'));
  const css = read('src/site/site.css');
  assert.ok(hero.includes("PHOTOS[index]?.kind === 'generated-banner'"));
  assert.ok(hero.includes("role={isBrandBanner ? 'img' : undefined}"));
  assert.ok(hero.includes("{!isBrandBanner &&"));
  assert.ok(hero.includes('key={p.credit || p.url}'));
  assert.ok(css.includes('.pm-hero-brand-banner .pm-slide.is-brand-banner'));
  assert.ok(css.includes('background-size:100% 100%'));
  assert.ok(css.includes('aspect-ratio:16/9'));
  assert.ok(css.includes('grid-template-rows:auto 46px'));
});

test('page headers avoid using the full text banner as a cropped background', () => {
  const marketing = read('src/site/Marketing.jsx');
  assert.ok(marketing.includes("photo = (PHOTOS.find(item => item.kind !== 'generated-banner') || PHOTOS[0])"));
});

test('social previews and the high-priority preload use the local generated banner', () => {
  const html = read('index.html');
  assert.ok(html.includes('https://katspropertymanageent.vercel.app/images/kats-property-management-hero.avif'));
  assert.ok(html.includes('type="image/avif" href="/images/kats-property-management-hero.avif"'));
  assert.ok(html.includes('content="image/avif"'));
  assert.ok(!html.includes('Apartment_block_in_kololo_Kampala.jpg'));
});

test('the attribution page distinguishes original artwork from Commons photography', () => {
  const marketing = read('src/site/Marketing.jsx');
  const page = marketing.slice(marketing.indexOf('export function ImageAttributionsPage'));
  assert.ok(page.toLowerCase().includes('original ai-generated artwork'));
  assert.ok(page.includes('Creative Commons Attribution-ShareAlike 4.0'));
  assert.ok(page.includes('photo.credit || photo.url'));
});
