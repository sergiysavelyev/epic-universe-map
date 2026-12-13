// Unit tests for src/core/share.js. Run: node --test tests/test_share.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const S = require('../src/core/share.js');

test('dayText lists the stops with times and the estimate note', () => {
  const t = S.dayText({ park: 'Test Park', date: 'Saturday, Dec 19', hours: '8:00 AM to 9:00 PM',
    stops: [{ time: '7:30 AM', name: 'Arrive by car', kind: 'start' }, { time: '8:10 AM', name: 'Big Coaster', kind: 'ride', done: true },
      { time: '12:00 PM', name: 'Lunch\nat Cafe', kind: 'food' }, { time: '3:00 PM', name: 'Stage Show', kind: 'show' }, { name: '' }],
    mode: 'Smart standby plan', credit: 'Planned with Parkloop.' });
  const lines = t.split('\n');
  assert.equal(lines[0], 'Test Park: Saturday, Dec 19');
  assert.equal(lines[1], '8:00 AM to 9:00 PM');
  assert.ok(t.includes('8:10 AM  🎢 Big Coaster ✓'));
  assert.ok(t.includes('12:00 PM  🍴 Lunch at Cafe'), 'newlines inside names are flattened');
  assert.ok(t.includes('Smart standby plan. Times are estimates'));
  assert.ok(t.endsWith('Planned with Parkloop.'));
  assert.ok(!/\n{3}/.test(t));
});

/* ---------- plan files ---------- */
const PLAN = { park: 'test-park', date: '2026-12-19', mode: 'standby',
  setup: { rides: ['coaster', 'show', 'lunch', 'spin'], arrival: 'drive', arriveAt: 480,
    food: { place: 'cafe', slot: 'lunch', at: 750, ahead: false }, extra: { early: true, late: false },
    adds: [{ id: 'again:coaster:2', again: 'coaster', after: 'place:coffee-shop@120,-45' },
      { id: 'place:coffee-shop@120,-45', name: 'Coffee Shop', kind: 'Coffee', xy: [120.04, -45.26], min: 15, dining: 'coffee', after: 'spin' }],
    keep: ['spin', 'place:coffee-shop@120,-45'] },
  stops: [{ ref: 'start', t: 470 }, { ref: 'spin', t: 485 }, { ref: 'place:coffee-shop@120,-45', t: 520 }, { ref: 'again:coaster:2', t: 560 }, { ref: 'lunch', t: 750 }] };

test('a plan survives the round trip through a file', () => {
  const p = S.readPlanFile(S.planFile(PLAN));
  assert.equal(p.park, 'test-park'); assert.equal(p.date, '2026-12-19'); assert.equal(p.mode, 'standby');
  assert.deepEqual(p.setup.rides, PLAN.setup.rides);
  assert.equal(p.setup.arrival, 'drive'); assert.equal(p.setup.arriveAt, 480);
  assert.deepEqual(p.setup.food, { place: 'cafe', slot: 'lunch', at: 750, ahead: false });
  assert.deepEqual(p.setup.extra, { early: true });
  assert.deepEqual(p.setup.adds, [{ id: 'again:coaster:2', again: 'coaster', after: 'place:coffee-shop@120,-45' },
    { id: 'place:coffee-shop@120,-45', name: 'Coffee Shop', kind: 'Coffee', xy: [120, -45.3], min: 15, dining: 'coffee', after: 'spin' }]);
  assert.deepEqual(p.setup.keep, PLAN.setup.keep);
  assert.deepEqual(p.stops, PLAN.stops);
  assert.equal(S.fileName(PLAN), 'parkloop-test-park-2026-12-19.json');
});

test('the file carries nothing personal', () => {
  const big = JSON.parse(JSON.stringify(PLAN));
  big.setup.needs = ['wheelchair']; big.setup.riderIn = 40; big.done = { spin: 500 }; big.car = [1, 2]; big.setup.adds[1].secret = 'x';
  const f = S.planFile(big);
  assert.ok(!/wheelchair|riderIn|needs|done|car|secret/.test(f), f);
  assert.ok(f.length < 4000);
});

test('names with any characters round-trip', () => {
  const p = JSON.parse(JSON.stringify(PLAN)); p.setup.adds[1].name = 'Café “Étoile” 🍦 <b>&';
  assert.equal(S.readPlanFile(S.planFile(p)).setup.adds[1].name, 'Café “Étoile” 🍦 <b>&');
  assert.ok(S.readPlanFile('﻿' + S.planFile(PLAN)), 'a byte-order mark is fine');
});

test('broken, foreign or hostile files are refused or cleaned', () => {
  const wrap = plan => JSON.stringify({ parkloopDay: 1, plan });
  for (const bad of [null, '', 'not json', '{}', '[1]', JSON.stringify({ parkloopDay: 2, plan: PLAN }), JSON.stringify({ other: 1, plan: PLAN }),
    wrap({ park: '../x', date: '2026-12-19' }), wrap({ park: 'x', date: '2026-13-45' }), 'x'.repeat(S.MAX_FILE + 1)]) assert.equal(S.readPlanFile(bad), null, String(bad).slice(0, 30));
  const p = S.readPlanFile(wrap({ park: 'x', date: '2026-12-19', setup: { rides: ['a', 'a', 5, { x: 1 }], arriveAt: 99999, food: { place: 5, slot: 'lunch', at: -3 },
    adds: [{ id: 'nope', name: 'X', xy: [1, 2] }, { id: 'place:ok', name: ' ', xy: [1, 2] }, { id: 'place:ok2', name: 'Ok', xy: ['a', 2] }, { id: 'place:ok3', name: 'Ok', kind: 'k', xy: [1, 2], min: 9999, after: 'nope', evil: '<script>' },
      'junk', { id: 'again:a:2', again: 'b' }], keep: ['place:ok3', 7], extra: { early: 'yes', late: true } },
    stops: [{ ref: 'place:ok3', t: 1e9 }, 'x', { t: 5 }] }));
  assert.deepEqual(p.setup.rides, ['a']);
  assert.equal(p.setup.arriveAt, 1439);
  assert.deepEqual(p.setup.food, { place: null, slot: 'lunch', at: 0, ahead: true });
  assert.deepEqual(p.setup.adds, [{ id: 'place:ok3', name: 'Ok', kind: 'k', xy: [1, 2], min: 180, after: 'nope' }]);
  assert.deepEqual(p.setup.keep, ['place:ok3']);
  assert.deepEqual(p.setup.extra, { late: true });
  assert.deepEqual(p.stops, [{ ref: 'place:ok3', t: 2879 }]);
});

test('dayText mentions the attached plan file when there is one', () => {
  const t = S.dayText({ park: 'P', date: 'D', stops: [], file: 'Open the attached file in Parkloop.', credit: 'C' });
  assert.ok(t.includes('\n\nOpen the attached file in Parkloop.\nC'));
  assert.ok(!S.dayText({ park: 'P', date: 'D', stops: [] }).includes('attached'));
});
