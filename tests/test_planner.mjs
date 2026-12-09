// Unit tests for src/core/planner.js. Run: node --test tests/test_planner.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const P = require('../src/core/planner.js');
const CURVE = [[540, 0.5], [780, 1], [1320, 0.5]];
const base = { T0: 600, crowd: null, walkF: 1, close: 1320, lunch: [690, 870], curve: CURVE, beam: 50 };
// stops on a line, 650 m (10 min) apart: a at 0, b at 650, c at 1300; start at 0
const X = { a: 0, b: 650, c: 1300 };
const dist = (p, q) => Math.abs(X[p] - X[q]);

test('crowd curve interpolates and clamps', () => {
  assert.equal(P.crowdM(CURVE, 500), 0.5); assert.equal(P.crowdM(CURVE, 660), 0.75); assert.equal(P.crowdM(CURVE, 2000), 0.5);
  assert.equal(P.crowdM([], 600), 1);
});

test('waitAt scales a live posted wait along the curve', () => {
  assert.equal(P.waitAt({ base: { w: 40, at: 660 } }, 780, null, CURVE), 40 / 0.75);
  assert.equal(P.waitAt({ typ: 30 }, 780, null, CURVE), 30);
  assert.equal(P.waitAt({}, 780, null, CURVE), 0);
});

test('only the chosen stops are planned, nearest first when waits are equal', () => {
  const st = { a: { typ: 0, dur: 5 }, b: { typ: 0, dur: 5 }, c: { typ: 0, dur: 5 } };
  const r = P.plan({ ...base, todo: ['c', 'a', 'b'], st, from: k => X[k], walk: dist });
  assert.deepEqual(r.seq, ['a', 'b', 'c']);
  const r2 = P.plan({ ...base, todo: ['c', 'a'], st, from: k => X[k], walk: dist });
  assert.deepEqual(r2.seq, ['a', 'c']);
  assert.equal(r2.det.length, 2); assert.equal(r2.det[0].arr, 600);
});

test('re-plans from where you are: starting at c reverses the order', () => {
  const st = { a: { typ: 0, dur: 5 }, b: { typ: 0, dur: 5 }, c: { typ: 0, dur: 5 } };
  const r = P.plan({ ...base, todo: ['a', 'b', 'c'], st, from: k => dist('c', k), walk: dist });
  assert.deepEqual(r.seq, ['c', 'b', 'a']);
});

test('a show waits for its start time; lunch lands in the window', () => {
  const st = { a: { typ: 0, dur: 5 }, s: { show: { list: [700] }, dur: 25 }, l: { food: true, dur: 40 } };
  const pos = { a: 0, s: 0, l: 0 };
  const r = P.plan({ ...base, todo: ['l', 's', 'a'], st, from: () => 0, walk: () => 0 });
  const at = Object.fromEntries(r.seq.map((k, i) => [k, r.det[i]]));
  assert.equal(at.s.start, 700);
  assert.ok(at.l.arr >= 690 && at.l.arr <= 870, 'lunch at ' + at.l.arr);
});

test('empty plan', () => {
  assert.deepEqual(P.plan({ ...base, todo: [], st: {}, from: () => 0, walk: () => 0 }).seq, []);
});

test('a meal can have its own window and a line to order', () => {
  const st = { a: { typ: 0, dur: 30 }, l: { food: true, dur: 30, win: [1020, 1110], typ: 10 } };
  const r = P.plan({ ...base, curve: [[0, 1]], todo: ['l', 'a'], st, from: () => 0, walk: () => 0 });
  const at = Object.fromEntries(r.seq.map((k, i) => [k, r.det[i]]));
  assert.deepEqual(r.seq, ['a', 'l'], 'dinner goes after the ride');
  assert.equal(at.l.wait, 10, 'line at a flat crowd curve');
  assert.equal(at.l.end, at.l.arr + 10 + 30);
});

test('a reservation is a fixed time: rides fill the time before it', () => {
  const st = { a: { typ: 0, dur: 20 }, b: { typ: 0, dur: 20 }, l: { food: true, dur: 60, at: 700 } };
  const r = P.plan({ ...base, todo: ['l', 'a', 'b'], st, from: () => 0, walk: () => 0 });
  const at = Object.fromEntries(r.seq.map((k, i) => [k, r.det[i]]));
  assert.equal(at.l.start, 700); assert.equal(at.l.end, 760);
  assert.ok(at.l.arr <= 700 + P.RES_GRACE, 'on time for the table');
  assert.ok(at.a.end <= 700 && at.b.end <= 700, 'both rides fit before the reservation');
});

test('a reservation that cannot be reached in time is flagged by its penalty', () => {
  const st = { l: { food: true, dur: 60, at: 560 } };
  const r = P.plan({ ...base, todo: ['l'], st, from: () => 0, walk: () => 0 });
  assert.ok(r.det[0].pen >= 300);
});
