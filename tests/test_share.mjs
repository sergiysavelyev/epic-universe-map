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

/* ---------- plan links ---------- */
const PLAN = { park: 'test-park', date: '2026-12-19', mode: 'standby',
  setup: { rides: ['coaster', 'show', 'lunch', 'spin'], arrival: 'drive', arriveAt: 480,
    food: { place: 'cafe', slot: 'lunch', at: 750, ahead: false }, extra: { early: true, late: false },
    adds: [{ id: 'again:coaster:2', again: 'coaster', after: 'place:coffee-shop@120,-45' },
      { id: 'place:coffee-shop@120,-45', name: 'Coffee Shop', kind: 'Coffee', xy: [120.04, -45.26], min: 15, dining: 'coffee', after: 'spin' }],
    keep: ['spin', 'place:coffee-shop@120,-45'] },
  stops: [{ ref: 'start', t: 470 }, { ref: 'spin', t: 485 }, { ref: 'place:coffee-shop@120,-45', t: 520 }, { ref: 'again:coaster:2', t: 560 }, { ref: 'lunch', t: 750 }] };

test('a plan survives the round trip through a link', () => {
  const tok = S.planToken(PLAN), link = S.planLink('https://example.org/app/day.html', tok);
  assert.match(tok, /^1[A-Za-z0-9_-]+$/, 'only URL-safe characters');
  assert.equal(link, 'https://example.org/app/day.html#p=' + tok);
  const p = S.readToken(S.tokenFrom(link));
  assert.equal(p.park, 'test-park'); assert.equal(p.date, '2026-12-19'); assert.equal(p.mode, 'standby');
  assert.deepEqual(p.setup.rides, PLAN.setup.rides);
  assert.equal(p.setup.arrival, 'drive'); assert.equal(p.setup.arriveAt, 480);
  assert.deepEqual(p.setup.food, { place: 'cafe', slot: 'lunch', at: 750, ahead: false });
  assert.deepEqual(p.setup.extra, { early: true });
  assert.deepEqual(p.setup.adds, [{ id: 'again:coaster:2', again: 'coaster', after: 'place:coffee-shop@120,-45' },
    { id: 'place:coffee-shop@120,-45', name: 'Coffee Shop', kind: 'Coffee', xy: [120, -45.3], min: 15, dining: 'coffee', after: 'spin' }]);
  assert.deepEqual(p.setup.keep, PLAN.setup.keep);
  assert.deepEqual(p.stops.map(x => x.ref), PLAN.stops.map(x => x.ref));
  assert.equal(p.stops[4].t, 750);
});

test('the link stays short and carries nothing personal', () => {
  const big = JSON.parse(JSON.stringify(PLAN));
  big.setup.needs = ['wheelchair']; big.setup.riderIn = 40; big.done = { spin: 500 }; big.car = [1, 2];
  for (let i = 0; i < 12; i++) big.setup.rides.push('ride-number-' + i);
  for (let i = 0; i < 20; i++) big.stops.push({ ref: 'ride-number-' + (i % 12), t: 600 + i * 20 });
  const tok = S.planToken(big);
  assert.ok(tok.length < 1500, 'token is ' + tok.length + ' characters');
  const p = S.readToken(tok);
  assert.equal(p.setup.needs, undefined); assert.equal(p.setup.riderIn, undefined); assert.equal(p.done, undefined); assert.equal(p.car, undefined);
  assert.ok(!/wheelchair/.test(JSON.stringify(p)));
});

test('names with any characters round-trip', () => {
  const p = JSON.parse(JSON.stringify(PLAN)); p.setup.adds[1].name = 'Café “Étoile” 🍦 <b>&';
  assert.equal(S.readToken(S.planToken(p)).setup.adds[1].name, 'Café “Étoile” 🍦 <b>&');
});

test('tokenFrom finds the plan in app and web links', () => {
  assert.equal(S.tokenFrom('parkloop://day?p=1abc_-9'), '1abc_-9');
  assert.equal(S.tokenFrom('https://x.org/day.html#p=1xyz&noapp=1'), '1xyz');
  assert.equal(S.tokenFrom('https://x.org/day.html?a=1&p=1q'), '1q');
  assert.equal(S.tokenFrom('https://x.org/day.html'), null);
  assert.equal(S.tokenFrom(null), null);
});

test('broken or hostile tokens are refused or cleaned', () => {
  for (const bad of [null, '', '1', '2abcd', '1@@@@', '1' + 'A'.repeat(S.MAX_TOKEN), '1' + btoa('not json'), '1' + btoa('{"v":2,"p":"x","d":"2026-12-19"}'),
    '1' + btoa('{"v":1,"p":"../x","d":"2026-12-19"}'), '1' + btoa('{"v":1,"p":"x","d":"2026-13-45"}')]) assert.equal(S.readToken(bad), null, String(bad).slice(0, 30));
  const enc = o => '1' + btoa(JSON.stringify(o)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  const p = S.readToken(enc({ v: 1, p: 'x', d: '2026-12-19', r: ['a', 'a', 5, { x: 1 }], t: 99999, f: [5, 'lunch', -3],
    o: [[0, 'nope', 'X', '', 1, 2], [0, 'place:ok', ' ', '', 1, 2], [0, 'place:ok2', 'Ok', '', 'NaN', 2], [0, 'place:ok3', 'Ok', 'k', 1, 2, 9999, 0, '@0'], 'junk', [1, '', 2]],
    k: ['@3', '@99', 7], s: [['@3', 1e9], 'x', [5]] }));
  assert.deepEqual(p.setup.rides, ['a']);
  assert.equal(p.setup.arriveAt, 1439);
  assert.deepEqual(p.setup.food, { place: null, slot: 'lunch', at: 0, ahead: true });
  assert.deepEqual(p.setup.adds, [{ id: 'place:ok3', name: 'Ok', kind: 'k', xy: [1, 2], min: 180, after: 'nope' }]);
  assert.deepEqual(p.setup.keep, ['place:ok3']);
  assert.deepEqual(p.stops, [{ ref: 'place:ok3', t: 2879 }]);
});

test('dayText adds the plan link when there is one', () => {
  const t = S.dayText({ park: 'P', date: 'D', stops: [], link: 'https://x.org/day.html#p=1abc', credit: 'C' });
  assert.ok(t.includes('Open this day in Parkloop:\nhttps://x.org/day.html#p=1abc\nC'));
  assert.ok(!S.dayText({ park: 'P', date: 'D', stops: [] }).includes('Open this day'));
});
