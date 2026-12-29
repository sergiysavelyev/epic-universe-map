// Unit tests for src/core/pathlight.js: light on the walks after dark. Run: node --test tests/test_pathlight.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const L = createRequire(import.meta.url)('../src/core/pathlight.js');
test('spots lie at even steps along a walk, also round its corners', () => {
  assert.deepEqual(L.spots([[[0, 0], [10, 0], [10, 30]]], { step: 10, gap: 5 }), [[5, 0], [10, 5], [10, 15], [10, 25]]);
});
test('two walks side by side share their light', () => {
  assert.equal(L.spots([[[0, 0], [100, 0]], [[0, 2], [100, 2]]], { step: 10 }).length, 10);
});
test('no spot by a mapped lamp or where the park says no', () => {
  const s = L.spots([[[0, 0], [100, 0]]], { step: 10, lamps: [{ x: 50, y: 3 }], lampR: 12, ok: x => x < 80 });
  assert.deepEqual(s.map(q => q[0]), [5, 15, 25, 35, 65, 75]);
});
