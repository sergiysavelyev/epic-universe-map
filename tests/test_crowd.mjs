// Unit tests for src/core/crowd.js. Run: node --test tests/test_crowd.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
const require = createRequire(import.meta.url);
const C = require('../src/core/crowd.js');
const PACK = JSON.parse(readFileSync(new URL('../parks/epic-universe/park.json', import.meta.url)));
const M = PACK.crowdModel;

test('holidays are computed with no network', () => {
  const h = Object.fromEntries(C.usHolidays(2027).map(x => [x.name, x.date]));
  assert.equal(h['Martin Luther King Jr. Day'], '2027-01-18');
  assert.equal(h["Presidents' Day"], '2027-02-15');
  assert.equal(h['Memorial Day'], '2027-05-31');
  assert.equal(h['Thanksgiving'], '2027-11-25');
  assert.equal(h['Independence Day'], '2027-07-05', 'a Sunday holiday is observed on Monday');
  assert.equal(C.easter(2027), '2027-03-28');
  assert.equal(C.easter(2026), '2026-04-05');
});

test('estimate: holidays and weekdays move the level, with reasons', () => {
  const xmas = C.estimate(M, '2026-12-28', {});
  const quiet = C.estimate(M, '2027-09-12', {});   // a September Sunday
  assert.ok(xmas.level >= 8, `Christmas week is busy (${xmas.level})`);
  assert.ok(quiet.level <= 3, `a September Sunday is quiet (${quiet.level})`);
  assert.ok(xmas.reasons.includes('Christmas and New Year holidays'));
  assert.equal(C.estimate(M, '2027-01-16', {}).reasons.some(r => /Martin Luther King/.test(r)), true, 'the Saturday before MLK Day is a long weekend');
  assert.ok(C.estimate(M, '2026-11-24', {}).reasons.includes('Thanksgiving week'));
  const mon = C.estimate(M, '2027-02-01', {}), sun = C.estimate(M, '2027-01-31', {});
  assert.ok(mon.score > sun.score, 'Monday is busier than Sunday');
});

test('estimate: hours and weather signals', () => {
  const base = C.estimate(M, '2027-02-03', {});
  assert.ok(C.estimate(M, '2027-02-03', { hoursMin: 840 }).score > base.score, 'longer hours, more people');
  assert.ok(C.estimate(M, '2027-02-03', { hoursMin: 600 }).score < base.score, 'shorter hours, fewer people');
  assert.ok(C.estimate(M, '2027-02-03', { rain: { pop: 80, thunder: false } }).score < base.score, 'rain keeps some away');
  assert.equal(C.estimate(M, '2027-02-03', { hoursMin: 5000 }).score - base.score, M.hours.max, 'capped');
  const e = C.estimate(M, '2027-02-03', {});
  assert.ok(e.level >= 1 && e.level <= 10 && typeof e.word === 'string');
});

test('live level and daytime rain', () => {
  assert.equal(C.live([{ posted: 60, typical: 60 }, { posted: 30, typical: 30 }]), 5);
  assert.equal(C.live([{ posted: 120, typical: 60 }]), 10);
  assert.equal(C.live([]), null);
  const ps = [600, 660, 720, 780, 840].map(min => ({ date: '2027-02-03', min, pop: 70, thunder: false }));
  assert.deepEqual(C.rainFor(ps, '2027-02-03', 540, 1260), { pop: 70, thunder: false });
  assert.equal(C.rainFor(ps, '2027-02-04', 540, 1260), null, 'no forecast for that date');
});

test('before a park is picked: the average of the parks, whatever their order', () => {
  const m = ['epic-universe', 'animal-kingdom', 'hollywood-studios', 'epcot', 'universal-studios-florida', 'islands-of-adventure'].map(p => JSON.parse(readFileSync(new URL(`../parks/${p}/park.json`, import.meta.url))).crowdModel);
  const d = '2027-01-19', l = m.map(x => C.estimate(x, d).level), o = C.overall(m, d);
  assert.equal(o.level, Math.round(l.reduce((a, b) => a + b) / l.length)); assert.ok(o.word);
  assert.deepEqual(C.overall(m.slice().reverse(), d), o);
  assert.deepEqual(C.overall([m[1]], d).level, l[1]); assert.equal(C.overall([], d), null);
});
