// Unit tests for src/core/follow.js. Run: node --test tests/test_follow.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const F = require('../src/core/follow.js');
// an L-shaped walk: 100 m east, then 100 m south
const L = [[0, 0], [100, 0], [100, 100]];

test('the part already walked is cut off; the line starts where you are', () => {
  let st = F.start(L), r = F.step(st, 40, 3, 8);
  assert.equal(r.reroute, false); assert.deepEqual(r.path[0], [40, 0]); assert.deepEqual(r.path.slice(1), [[100, 0], [100, 100]]);
  assert.equal(Math.round(r.left), 160); assert.equal(Math.round(r.off), 3); assert.ok(r.moved);
  r = F.step(r.st, 100, 30, 8); assert.deepEqual(r.path, [[100, 30], [100, 100]]); assert.equal(Math.round(r.left), 70);
});

test('jitter never brings back a piece already walked', () => {
  let r = F.step(F.start(L), 60, 0, 5); r = F.step(r.st, 55, 2, 5);
  assert.deepEqual(r.path[0], [60, 0]); assert.equal(r.moved, false);
});

test('leaving the line asks for a new route; a poor fix widens the tolerance', () => {
  const r = F.step(F.start(L), 50, 30, 8); assert.equal(r.reroute, true); assert.equal(r.moved, false);
  assert.equal(F.step(F.start(L), 50, 30, 35).reroute, false);
  assert.equal(F.step(F.start(L), 50, 60, 200).reroute, true, 'never more than 40 m');
});

test('at the end the line is gone', () => {
  const r = F.step(F.start(L), 100, 98.5, 5); assert.deepEqual(r.path, []); assert.ok(r.moved);
  assert.deepEqual(F.step(F.start([]), 0, 0, 5).path, []);
});

test('a path that passes near itself is matched from the part reached so far', () => {
  // out 100 m east and back on a parallel path 4 m south
  const P = [[0, 0], [100, 0], [100, 4], [0, 4]];
  let r = F.step(F.start(P), 30, 1, 5); assert.equal(r.st.j, 0);
  r = F.step(r.st, 90, 1, 5); r = F.step(r.st, 100, 2, 5); r = F.step(r.st, 70, 3, 5);
  assert.equal(r.st.j, 2, 'on the way back'); assert.deepEqual(r.path, [[70, 4], [0, 4]]);
});
