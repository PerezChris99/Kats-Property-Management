import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8');

test('home hero is stable by default and only changes slides through explicit controls', () => {
  const marketing = read('src/site/Marketing.jsx');
  const hero = marketing.slice(marketing.indexOf('function HeroCarousel'), marketing.indexOf('function TrustBand'));
  assert.ok(!hero.includes('setInterval('));
  assert.ok(!hero.includes('pointermove'));
  assert.ok(!hero.includes('pointerleave'));
  assert.ok(hero.includes('function move(by)'));
  assert.ok(hero.includes('setIndex(n =>'));
});

test('hero parallax is eased, scroll-only and vertically constrained', () => {
  const marketing = read('src/site/Marketing.jsx');
  const css = read('src/site/redesign.css');
  assert.ok(marketing.includes('Math.min(38, -bounds.top * 0.09)'));
  assert.ok(marketing.includes("hero.style.setProperty('--pm-parallax-y'"));
  assert.ok(!marketing.includes("hero.style.setProperty('--pm-parallax-x'"));
  assert.ok(css.includes('transform:translate3d(0,var(--pm-parallax-y,0px),0)'));
  assert.ok(!css.includes('--pm-parallax-x'));
});
