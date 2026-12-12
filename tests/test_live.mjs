// Unit tests for src/core/live.js. Run: node --test tests/test_live.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const L = require('../src/core/live.js');

test('track keeps a short history and prunes old readings', () => {
  let h = {};
  h = L.track(h, 'mine', 600, 50); h = L.track(h, 'mine', 610, 45); h = L.track(h, 'mine', 610, 40);
  assert.deepEqual(h.mine, [[600, 50], [610, 40]], 'same minute replaces');
  h = L.track(h, 'mine', 720, 30);
  assert.deepEqual(h.mine, [[720, 30]], 'readings older than 90 min are dropped');
  assert.equal(L.track(h, 'x', 730, null).x, undefined, 'no number, no reading');
});

test('dropPick: a real drop near you wins; small or far drops do not', () => {
  let h = {};
  for (const [t, w] of [[600, 60], [605, 55], [610, 60]]) h = L.track(h, 'mine', t, w);
  for (const [t, w] of [[600, 30], [610, 28]]) h = L.track(h, 'yoshi', t, w);
  const rides = [
    { id: 'mine', name: 'Mine-Cart', wait: 25, typical: 50, walk: 6 },
    { id: 'yoshi', name: 'Yoshi', wait: 20, typical: 25, walk: 3 },
  ];
  const p = L.dropPick({ t: 615, rides, hist: h });
  assert.equal(p.id, 'mine'); assert.equal(p.kind, 'dropped'); assert.equal(p.from, 60); assert.equal(p.walk, 6);
  assert.equal(L.dropPick({ t: 615, rides: [{ ...rides[0], walk: 25 }], hist: h }), null, 'too far to be worth it');
  assert.equal(L.dropPick({ t: 615, rides, hist: h, seen: { mine: 600 } }), null, 'one nudge per ride in 45 min');
  assert.equal(L.dropPick({ t: 615, rides: [{ ...rides[0], wait: 55 }], hist: h }), null, 'still above typical: not a drop worth a nudge');
  assert.equal(L.dropPick({ t: 615, rides: [{ ...rides[0], open: false }], hist: h }), null, 'closed rides are ignored');
});

test('dropPick: with no history, a wait far under typical counts as low', () => {
  const p = L.dropPick({ t: 700, rides: [{ id: 'monsters', name: 'Monsters', wait: 20, typical: 70, walk: 4 }], hist: {} });
  assert.equal(p.kind, 'low'); assert.equal(p.from, 70);
  assert.equal(L.dropPick({ t: 700, rides: [{ id: 'monsters', name: 'Monsters', wait: 40, typical: 70 }], hist: {} }), null);
});

test('skipToFit picks the smallest stop that wins the time back, never a fixed one', () => {
  const stops = [{ id: 'a', name: 'A', cost: 20 }, { id: 'b', name: 'B', cost: 45 }, { id: 'c', name: 'C', cost: 70 }, { id: 'meal', name: 'Lunch', cost: 30, fixed: true }];
  assert.equal(L.skipToFit(stops, 30).id, 'b');
  assert.equal(L.skipToFit(stops, 15).id, 'a');
  const big = L.skipToFit(stops, 120); assert.equal(big.id, 'c'); assert.equal(big.enough, false);
  assert.equal(L.skipToFit(stops, 0), null);
  assert.equal(L.skipToFit([{ id: 'meal', cost: 30, fixed: true }], 10), null);
});

test('trim keeps only what the app uses; usable checks age and date', () => {
  const t = L.trim([{ id: 'x', name: 'Mine', entityType: 'ATTRACTION', status: 'OPERATING', queue: { STANDBY: { waitTime: 30 }, PAID_RETURN_TIME: { price: 1 } }, lastUpdated: 'z' },
    { name: 'Show', entityType: 'SHOW', status: 'OPERATING', showtimes: [{ startTime: '2026-12-12T15:00:00-05:00', endTime: 'q', type: 'Performance' }] }, { status: 'x' }]);
  assert.deepEqual(t[0], { name: 'Mine', status: 'OPERATING', entityType: 'ATTRACTION', queue: { STANDBY: { waitTime: 30 } } });
  assert.deepEqual(t[1].showtimes, [{ startTime: '2026-12-12T15:00:00-05:00' }]);
  assert.equal(t.length, 2);
  const now = Date.UTC(2026, 11, 12, 18);
  assert.equal(L.usable({ t: now - 20 * 60000, date: '2026-12-12', list: [] }, now, '2026-12-12', 60), true);
  assert.equal(L.usable({ t: now - 90 * 60000, date: '2026-12-12', list: [] }, now, '2026-12-12', 60), false, 'too old');
  assert.equal(L.usable({ t: now - 5 * 60000, date: '2026-12-11', list: [] }, now, '2026-12-12', 60), false, 'another day');
  assert.equal(L.usable(null, now, '2026-12-12'), false);
});
