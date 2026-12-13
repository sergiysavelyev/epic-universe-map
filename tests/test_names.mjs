// Unit tests for src/core/names.js. Run: node --test tests/test_names.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const N = require('../src/core/names.js');

test('shared names get the nearest landmark that is theirs alone', () => {
  const items = [{ n: 'Starbucks', xy: [100, 100] }, { n: 'Starbucks', xy: [400, 100] }, { n: 'Mead Hall', xy: [800, 800] }];
  const anchors = [{ n: 'Oak Tavern', xy: [110, 100] }, { n: 'Chronos', xy: [420, 110] }, { n: 'Mead Hall', xy: [800, 800] }];
  assert.deepEqual(N.distinct(items, anchors), ['Starbucks by Oak Tavern', 'Starbucks by Chronos', 'Mead Hall']);
});

test('a landmark between two namesakes is not used; the compass side is the fallback', () => {
  const items = [{ n: 'Restroom', xy: [100, 100] }, { n: 'Restroom', xy: [300, 100] }];
  assert.deepEqual(N.distinct(items, [{ n: 'Fountain', xy: [200, 100] }]), ['Restroom (west)', 'Restroom (east)']);
  assert.deepEqual(N.distinct(items, [], {}), ['Restroom (west)', 'Restroom (east)']);
  const ns = [{ n: 'Shop', xy: [0, 0] }, { n: 'Shop', xy: [0, 500] }];
  assert.deepEqual(N.distinct(ns, []), ['Shop (north)', 'Shop (south)'], 'map y grows south');
});

test('pack labels win; far landmarks and namesake landmarks are skipped', () => {
  const items = [{ n: 'Starbucks', xy: [100, 100] }, { n: 'Starbucks', xy: [400, 100] }];
  const out = N.distinct(items, [{ n: 'Starbucks', xy: [101, 100] }, { n: 'Far Ride', xy: [100, 600] }], { overrides: { 'starbucks@400,100': 'Starbucks main store' } });
  assert.deepEqual(out, ['Starbucks', 'Starbucks main store'], 'one labelled is already enough');
});

test('three in a row still end up different', () => {
  const items = [0, 1, 2].map(i => ({ n: 'Kiosk', xy: [i * 100, 0] }));
  const out = N.distinct(items, []);
  assert.equal(new Set(out).size, 3, out.join(' | '));
});
