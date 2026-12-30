// Unit tests for src/core/passes.js. Run: node --test tests/test_passes.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
const require = createRequire(import.meta.url);
const L = require('../src/core/passes.js');
const pack = {
  attractions: [{ id: 'fly', kind: 'ride' }, { id: 'boat', kind: 'ride' }, { id: 'truck', kind: 'ride' }, { id: 'raft', kind: 'ride' }, { id: 'coaster', kind: 'ride' }, { id: 'sing', kind: 'show' }, { id: 'trail', kind: 'ride' }],
  stays: { default: 'else', options: [{ id: 'hotel', bookDays: 7 }, { id: 'else', bookDays: 3 }] },
  lineSkip: { windowMin: 60, lineMin: 10, bookAt: '7:00 AM', bookDays: 3, products: [
    { id: 'multi', kind: 'booked', ahead: 3, rides: ['boat', 'truck', 'raft', 'coaster', 'sing'] },
    { id: 'single', kind: 'booked', ahead: 1, rides: ['fly'] },
    { id: 'all', kind: 'anytime', alone: true, rides: ['fly', 'boat', 'truck', 'raft', 'coaster', 'sing'] }] }
};

test('a pack without products has no passes', () => {
  assert.equal(L.has({ lineSkip: { name: 'Express' } }), false); assert.equal(L.has({}), false); assert.equal(L.has(pack), true);
  assert.deepEqual(L.normalize({}, { on: ['x'] }), { on: [], at: {} });
});

test('normalize drops unknown products, uncovered rides and bad times', () => {
  const p = L.normalize(pack, { on: ['multi', 'gone', 'multi'], at: { boat: 600, fly: 700, trail: 800, truck: 'x', raft: 9999 } });
  assert.deepEqual(p, { on: ['multi'], at: { boat: 600 } });
});

test('a pass used on its own switches the others off and keeps no return times', () => {
  let p = L.toggle(pack, L.normalize(pack, null), 'multi', true); p = L.toggle(pack, p, 'single', true); p = L.setAt(pack, p, 'fly', 545);
  assert.deepEqual(p, { on: ['multi', 'single'], at: { fly: 545 } });
  p = L.toggle(pack, p, 'all', true); assert.deepEqual(p, { on: ['all'], at: {} });
  p = L.toggle(pack, p, 'multi', true); assert.deepEqual(p.on, ['multi']);
  p = L.setAt(pack, p, 'boat', 600); p = L.setAt(pack, p, 'boat', null); assert.deepEqual(p.at, {});
});

test('state: anytime entry, a booked window, none', () => {
  assert.equal(L.state(pack, { on: ['all'], at: {} }, 'fly').kind, 'anytime');
  const b = L.state(pack, { on: ['multi'], at: { boat: 600 } }, 'boat'); assert.equal(b.kind, 'booked'); assert.deepEqual(b.win, [600, 660]); assert.equal(b.line, 10);
  assert.equal(L.state(pack, { on: ['multi'], at: {} }, 'boat'), null);
  assert.equal(L.state(pack, { on: ['multi'], at: {} }, 'fly'), null);
});

test('suggest: the biggest savings first, no more than can be booked ahead, done and booked rides free or take a slot', () => {
  const list = [{ id: 'fly', save: 70 }, { id: 'boat', save: 40 }, { id: 'truck', save: 30 }, { id: 'raft', save: 5 }, { id: 'coaster', save: 25 }];
  let s = L.suggest(pack, { on: ['multi'], at: {} }, list); assert.deepEqual(s.now, ['boat', 'truck', 'coaster']); assert.deepEqual(s.later, ['raft']);
  s = L.suggest(pack, { on: ['multi', 'single'], at: {} }, list); assert.deepEqual(s.now, ['fly', 'boat', 'truck', 'coaster']);
  s = L.suggest(pack, { on: ['multi'], at: { raft: 700 } }, list); assert.deepEqual(s.now, ['boat', 'truck']); assert.deepEqual(s.later, ['coaster']);
  // boat already ridden with its booking: it is not in the list any more, so its slot is free again
  s = L.suggest(pack, { on: ['multi'], at: { boat: 600 } }, list.filter(x => x.id !== 'boat')); assert.deepEqual(s.now, ['truck', 'coaster', 'raft']);
  assert.deepEqual(L.suggest(pack, { on: ['all'], at: {} }, list), { now: [], later: [] });
});

test('a suggested return time starts on a quarter hour, not before the park opens', () => {
  assert.equal(L.windowFor(pack, 612, 480), 600); assert.equal(L.windowFor(pack, 482, 480), 480); assert.equal(L.windowFor(pack, 470, 480), 480);
});

test('booking day: hotel guests count from check-in, others from the visit', () => {
  assert.deepEqual(L.bookFrom(pack, 'hotel', '2027-01-20'), { days: 7, stay: true, at: '7:00 AM', date: null });
  assert.deepEqual(L.bookFrom(pack, 'else', '2027-01-02'), { days: 3, stay: false, at: '7:00 AM', date: '2026-12-30' });
  const note = 'Inside the park only.'; assert.equal(L.bookFrom({ ...pack, lineSkip: { ...pack.lineSkip, bookNote: note } }, 'else', '2027-01-02').note, note);
});

test('every park pack: products name real attractions', () => {
  for (const [id, single] of [['animal-kingdom', 'fop'], ['hollywood-studios', 'rise'], ['epcot', 'cosmic']]) {
    const pk = JSON.parse(readFileSync(new URL(`../parks/${id}/park.json`, import.meta.url))), at = JSON.parse(readFileSync(new URL(`../parks/${id}/attractions.json`, import.meta.url))).attractions;
    const ids = new Set(at.map(a => a.id));
    for (const p of pk.lineSkip.products) { for (const r of p.rides) assert.ok(ids.has(r), r); for (const g of p.groups || []) for (const r of g.rides) assert.ok(p.rides.includes(r), r); }
    assert.ok(!pk.lineSkip.products.find(p => p.id === 'multi').rides.includes(single));
  }
});

test('a booked stop that is not in the list still takes a slot', () => {
  const l = [{ id: 'truck', save: 40 }, { id: 'raft', save: 30 }, { id: 'coaster', save: 20 }], p = { on: ['multi'], at: { boat: 660 } };
  assert.deepEqual(L.suggest(pack, p, l, ['boat']), { now: ['truck', 'raft'], later: ['coaster'] });
  assert.equal(L.suggest(pack, p, l).now.length, 3);
});

test('sold out on a date comes from the published schedule', () => {
  const p = { scheduleName: 'Pass A' }, s = [{ date: '2026-12-25', buy: [{ name: 'Pass A', on: true }, { name: 'Pass B', on: false }] }, { date: '2026-12-26', buy: [{ name: 'Pass B', on: true }] }];
  assert.equal(L.soldOut(p, s, '2026-12-25'), false); assert.equal(L.soldOut({ scheduleName: 'Pass B' }, s, '2026-12-25'), true);
  assert.equal(L.soldOut(p, s, '2026-12-26'), true); assert.equal(L.soldOut(p, s, '2026-12-27'), false); assert.equal(L.soldOut({}, s, '2026-12-25'), false);
});

test('a pass holds only so many return times at once; a used one frees its place', () => {
  const four = { lineSkip: { products: [{ id: 'multi', kind: 'booked', ahead: 3, rides: ['a', 'b', 'c', 'd'] }, { id: 'single', kind: 'booked', ahead: 1, rides: ['x'] }] } }, H = { open: 480, close: 1200 };
  let p = { on: ['multi', 'single'], at: {} };
  for (const id of ['a', 'b', 'c', 'x']) { const r = L.book(four, p, id, 600, H); assert.equal(r.why, null, id); p = r.pass; }   // the single pass has a place of its own
  const no = L.book(four, p, 'd', 900, H); assert.equal(no.why, 'full'); assert.deepEqual(no.pass, p);
  assert.equal(L.slots(four, p, 'd').full, true);
  assert.equal(L.book(four, p, 'b', 700, H).pass.at.b, 700);   // changing one that is booked is fine
  assert.equal(L.book(four, p, 'd', 900, Object.assign({ used: id => id === 'a' }, H)).pass.at.d, 900);
});

test('return times only while the park is open; a morning slip becomes the afternoon', () => {
  assert.equal(L.clock(110, 480, 1200), 830); assert.equal(L.clock(660, 480, 1200), 660);   // 1:50 AM -> 1:50 PM
  assert.equal(L.clock(1230, 480, 1200), null); assert.equal(L.clock(470, 480, 1080), null);
  const pk = { lineSkip: { products: [{ id: 'multi', kind: 'booked', ahead: 3, rides: ['a', 'b'] }] } };
  assert.equal(L.book(pk, { on: ['multi'], at: {} }, 'a', 1300, { open: 480, close: 1200 }).why, 'closed');
  assert.deepEqual(L.tidy(pk, { on: ['multi'], at: { a: 150, b: 660 } }, 480, 1200).at, { a: 870, b: 660 });
});

test('groups: only so many picks from one group until the first pass has been used', () => {
  const pk = { lineSkip: { products: [{ id: 'multi', kind: 'booked', ahead: 3, groups: [{ name: 'top ride', max: 1, rides: ['a', 'b'] }], rides: ['a', 'b', 'c', 'd', 'e'] }] } }, H = { open: 480, close: 1200 };
  let p = L.book(pk, { on: ['multi'], at: {} }, 'a', 600, H).pass;
  const no = L.book(pk, p, 'b', 700, H); assert.equal(no.why, 'group'); assert.deepEqual(no.pass, p);
  const s = L.slots(pk, p, 'b'); assert.equal(s.full, true); assert.equal(s.group.max, 1); assert.equal(L.slots(pk, p, 'c').full, false); assert.equal(L.slots(pk, p, 'c').group, null);
  assert.equal(L.book(pk, p, 'a', 660, H).pass.at.a, 660);   // moving the one you have is fine
  assert.equal(L.book(pk, p, 'c', 700, H).why, null);
  const done = { used: id => id === 'a', done: id => id === 'a' }; assert.equal(L.book(pk, p, 'b', 700, Object.assign({}, H, done)).why, null);
  // a booking whose time ran out frees its place, but the group rule only ends with a used pass
  const two = { on: ['multi'], at: { a: 600, c: 500 } }; assert.equal(L.book(pk, two, 'b', 700, Object.assign({ used: id => id === 'c' }, H)).why, 'group');
});

test('groups in the suggested bookings', () => {
  const pk = { lineSkip: { products: [{ id: 'multi', kind: 'booked', ahead: 3, groups: [{ name: 'top ride', max: 1, rides: ['a', 'b'] }], rides: ['a', 'b', 'c', 'd', 'e'] }] } };
  const l = [{ id: 'a', save: 60 }, { id: 'b', save: 50 }, { id: 'c', save: 30 }, { id: 'd', save: 20 }, { id: 'e', save: 10 }];
  assert.deepEqual(L.suggest(pk, { on: ['multi'], at: {} }, l), { now: ['a', 'c', 'd'], later: ['b', 'e'] });
  assert.deepEqual(L.suggest(pk, { on: ['multi'], at: { b: 600 } }, l).now, ['c', 'd']);
  assert.deepEqual(L.suggest(pk, { on: ['multi'], at: { a: 600 } }, l.slice(1)).now, ['b', 'c', 'd']);   // a was used: the rule is over
});

test('a pass group that only counts on some dates', () => {
  const pk = { lineSkip: { products: [{ id: 'multi', kind: 'booked', ahead: 3, groups: [{ name: 'top ride', max: 1, rides: ['a', 'b'] }, { name: 'top ride', max: 1, rides: ['a', 'b', 'c'], until: '2027-01-10' }], rides: ['a', 'b', 'c', 'd'] }] } };
  const n = d => L.onDate(pk, d).lineSkip.products[0].groups.length;
  assert.equal(n('2027-01-10'), 2); assert.equal(n('2027-01-11'), 1);
  const plain = { lineSkip: { products: [{ id: 'm', groups: [{ rides: ['a'] }] }] } }; assert.equal(L.onDate(plain, '2027-01-01'), plain, 'nothing dated: the pack as it is');
});
