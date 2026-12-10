// Unit tests for src/core/visits.js. Run: node --test tests/test_visits.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const V = require('../src/core/visits.js');

test('add, find, on, remove; one visit per park per date', () => {
  let s = V.normalize(null);
  s = V.add(s, '2026-12-19', 'epic-universe');
  s = V.add(s, '2026-12-19', 'epic-universe');
  s = V.add(s, '2026-12-12', 'epic-universe');
  s = V.add(s, '2026-12-19', 'other-park');
  s = V.add(s, 'not a date', 'epic-universe');
  assert.deepEqual(s.visits.map(x => x.id), ['2026-12-12/epic-universe', '2026-12-19/epic-universe', '2026-12-19/other-park']);
  assert.equal(V.on(s, '2026-12-19').length, 2);
  assert.equal(V.find(s, '2026-12-12/epic-universe').date, '2026-12-12');
  const r = V.remove(s, '2026-12-12/epic-universe');
  assert.equal(r.visits.length, 2); assert.equal(s.visits.length, 3, 'the old state is not changed');
});

test('update moves a visit; moving onto an existing one merges', () => {
  let s = V.add(V.add(V.normalize(null), '2026-12-19', 'a'), '2026-12-20', 'a');
  s = V.update(s, '2026-12-19/a', { date: '2026-12-21' });
  assert.deepEqual(s.visits.map(x => x.date), ['2026-12-20', '2026-12-21']);
  s = V.update(s, '2026-12-21/a', { date: '2026-12-20' });
  assert.deepEqual(s.visits.map(x => x.id), ['2026-12-20/a']);
});

test('upcoming, past and the visit to open on start', () => {
  let s = V.normalize({ v: 1, visits: [{ date: '2026-11-01', park: 'a' }, { date: '2026-12-19', park: 'a' }, { date: '2026-12-25', park: 'a' }, { bad: 1 }] });
  assert.deepEqual(V.upcoming(s, '2026-12-10').map(x => x.date), ['2026-12-19', '2026-12-25']);
  assert.deepEqual(V.past(s, '2026-12-10').map(x => x.date), ['2026-11-01']);
  assert.equal(V.current(s, '2026-12-10', 'a').date, '2026-12-19');
  assert.equal(V.current(s, '2026-12-25', 'a').date, '2026-12-25');
  assert.equal(V.current(s, '2027-01-05', 'a').date, '2026-12-25');
  assert.equal(V.current(V.normalize(null), '2026-12-10', 'a'), null);
});

test('month grid: six weeks from the right weekday', () => {
  const g = V.monthGrid(2026, 12, 0);
  assert.equal(g.length, 42);
  assert.deepEqual(g[0], { date: '2026-11-29', day: 29, inMonth: false }, 'Dec 1 2026 is a Tuesday');
  assert.equal(g.find(c => c.inMonth).date, '2026-12-01');
  assert.equal(g.filter(c => c.inMonth).length, 31);
  assert.equal(V.monthGrid(2026, 12, 1)[0].date, '2026-11-30', 'Monday start');
  assert.deepEqual(V.addMonths(2026, 12, 1), { year: 2027, month: 1 });
  assert.deepEqual(V.addMonths(2026, 1, -1), { year: 2025, month: 12 });
  assert.equal(V.daysBetween('2026-12-10', '2026-12-19'), 9);
  assert.equal(V.daysBetween('2027-03-01', '2027-03-15'), 14, 'across a daylight-saving change');
});

test('seed: an earlier version\'s planned day becomes a visit once', () => {
  const e = V.normalize(null);
  assert.deepEqual(V.seed(e, 'a', { date: '2026-12-19' }, '2026-12-10', false).visits.map(x => x.id), ['2026-12-19/a'], 'future day');
  assert.equal(V.seed(e, 'a', { date: '2026-12-01' }, '2026-12-10', false).visits.length, 0, 'empty past day is dropped');
  assert.equal(V.seed(e, 'a', { date: '2026-12-01' }, '2026-12-10', true).visits.length, 1, 'past day with progress is kept');
  const has = V.add(e, '2026-12-25', 'a');
  assert.equal(V.seed(has, 'a', { date: '2026-12-19' }, '2026-12-10', false).visits.length, 1, 'never over existing visits');
});
