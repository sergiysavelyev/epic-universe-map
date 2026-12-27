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

test('rising: a posted wait climbing well above its recent low', () => {
  let h = {};
  for (const [t, w] of [[600, 40], [605, 45], [610, 50]]) h = L.track(h, 'mine', t, w);
  assert.deepEqual(L.rising(h, 'mine', 615, 60), { from: 40, to: 60, up: 20 });
  assert.equal(L.rising(h, 'mine', 615, 50), null, '10 min up is normal drift');
  assert.equal(L.rising(h, 'yoshi', 615, 60), null, 'no history, no claim');
  assert.equal(L.rising(h, 'mine', 700, 90), null, 'readings older than 45 min do not count');
  h = L.track({}, 'k', 600, 100);
  assert.equal(L.rising(h, 'k', 610, 125), null, 'long lines need 40 % to count');
  assert.equal(L.rising(h, 'k', 610, 140).up, 40);
});

test('slowLine: time in line well past the posted wait', () => {
  assert.equal(L.slowLine({ joined: 600, posted: 30, now: 640 }), null, '40 min for a posted 30 is within the margin');
  assert.deepEqual(L.slowLine({ joined: 600, posted: 30, now: 650 }), { waited: 50, posted: 30, over: 20, pace: 1.7 });
  assert.equal(L.slowLine({ joined: 600, posted: 0, now: 615 }), null, 'under 20 min never counts');
  assert.equal(L.slowLine({ joined: 600, posted: 5, now: 622 }).pace, 2, 'pace is capped');
  assert.equal(L.slowLine({ joined: 600, posted: null, now: 700 }), null, 'no posted wait, no comparison');
});

test('pace: median of the day\'s timed rides', () => {
  assert.equal(L.pace([]), null);
  assert.equal(L.pace([{ posted: 30, waited: 45 }]), 1.5);
  assert.equal(L.pace([{ posted: 30, waited: 45 }, { posted: 40, waited: 40 }, { posted: 20, waited: 30 }]), 1.5);
  assert.equal(L.pace([{ posted: 5, waited: 30 }]), null, 'tiny posted waits are left out');
  assert.equal(L.pace([{ posted: 60, waited: 15 }]), 0.5, 'kept in range');
  assert.equal(L.pace([{ posted: 40, waited: 44 }, { posted: 40, waited: 52 }]), 1.2);
});

test('opensAt: a posted opening time still ahead, from operatingHours', () => {
  const now = Date.parse('2026-12-18T15:00:00Z');
  const x = { status: 'CLOSED', operatingHours: [{ type: 'OPERATING', startTime: '2026-12-18T15:40:00Z', endTime: null }] };
  assert.equal(L.opensAt(x, now), Date.parse('2026-12-18T15:40:00Z'));
  assert.equal(L.opensAt({ operatingHours: [{ type: 'OPERATING', startTime: '2026-12-18T14:00:00Z' }] }, now), null, 'past');
  assert.equal(L.opensAt({ operatingHours: [{ type: 'OPERATING', startTime: '2026-12-19T15:40:00Z' }] }, now), null, 'too far ahead');
  assert.equal(L.opensAt({ status: 'DOWN' }, now), null);
  assert.equal(L.opensAt(L.trim([{ name: 'M', ...x }])[0], now), Date.parse('2026-12-18T15:40:00Z'), 'kept offline');
});

test('change: down, closed, up and reopen between feeds', () => {
  const now = Date.parse('2026-12-18T15:00:00Z');
  const run = { status: 'OPERATING' }, down = { status: 'DOWN' }, closed = { status: 'CLOSED' };
  const later = { status: 'CLOSED', operatingHours: [{ type: 'OPERATING', startTime: '2026-12-18T15:30:00Z' }] };
  assert.equal(L.change(run, down, now), 'down');
  assert.equal(L.change(run, later, now), 'down');
  assert.equal(L.change(run, closed, now), 'closed');
  assert.equal(L.change(down, run, now), 'up');
  assert.equal(L.change(closed, run, now), 'reopen');
  assert.equal(L.change(run, run, now), null);
  assert.equal(L.change(undefined, down, now), null);
});

test('a film shown early and again in the evening is not down in between', () => {
  const now = Date.parse('2026-12-26T14:35:00Z'), h = (a, b) => ({ type: 'OPERATING', startTime: `2026-12-26T${a}:00Z`, endTime: `2026-12-26T${b}:00Z` });
  const x = { name: 'Film', status: 'CLOSED', operatingHours: [h('14:00', '14:30'), h('23:00', '23:59')] };
  assert.equal(L.change({ status: 'OPERATING' }, x, now), null);
  assert.equal(L.change({ status: 'OPERATING' }, L.trim([x])[0], now), null, 'from the saved copy too');
  assert.equal(L.change({ status: 'OPERATING' }, { ...x, operatingHours: [h('14:00', '18:00'), h('23:00', '23:59')] }, now), 'down', 'closed inside its hours');
});
