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

test('a saved day line comes back as it was, with stops marked done since', () => {
  const row = { k: 1, id: 'a', time: '9:00 AM', short: 'Ride A', col: '#ff9500', kind: 'ride', done: false, meta: 'x', walk: 4, free: 6, min: 20, nofit: false, ended: false, locked: true };
  const rows = [row, { ...row, k: 2, id: 'b', done: true, locked: false }, { ...row, k: 3, id: 'c', locked: false, nofit: true }, { ...row, k: 4, id: 'd', locked: false, ended: true }];
  const saved = JSON.parse(JSON.stringify(V.saveLine(rows, { hrs: 'h', close: '9 PM', sum: '4 rides' })));
  assert.deepEqual([saved.hrs, saved.close, saved.sum], ['h', '9 PM', '4 rides']);
  assert.deepEqual(V.readLine(saved, {}, String), rows);
  const r = V.readLine(saved, { a: 600, b: 500, c: 610 }, m => 't' + m);
  assert.deepEqual([r[0].done, r[0].time, r[0].locked], [true, 't600', false]);
  assert.equal(r[1].time, '9:00 AM', 'a stop saved as done keeps its time');
  assert.equal(r[2].done, false, 'a stop that does not fit is never shown as done');
  // lines saved by build 215 and earlier: no ids, free time or marks
  assert.deepEqual(V.readLine({ l: [{ t: '8 AM', n: 'S', c: '#1', k: 'start', d: 0, m: '', w: 0, min: 0, s: 0 }] }, { a: 1 }, String)[0],
    { k: 0, id: undefined, time: '8 AM', short: 'S', col: '#1', kind: 'start', done: false, meta: '', walk: 0, free: 0, min: 30, nofit: false, ended: false, locked: false });
  assert.deepEqual(V.readLine(null), []);
});

test('byMonth: the days with visits from a date on, grouped by month', () => {
  let s = V.normalize(null);
  for (const [d, p] of [['2026-12-20', 'a'], ['2026-12-28', 'a'], ['2026-12-28', 'b'], ['2026-12-29', 'b'], ['2027-03-03', 'a'], ['2027-12-02', 'a']]) s = V.add(s, d, p);
  assert.deepEqual(V.byMonth(s, '2026-12-26'), [{ month: '2026-12', days: ['2026-12-28', '2026-12-29'] }, { month: '2027-03', days: ['2027-03-03'] }, { month: '2027-12', days: ['2027-12-02'] }]);
  assert.deepEqual(V.byMonth(s, '2026-12-28')[0].days, ['2026-12-28', '2026-12-29'], 'today counts');
  assert.deepEqual(V.byMonth(null, '2026-12-26'), []);
});

test('savedKeys: everything kept for one visit, and nothing of another park or day', () => {
  const k = V.savedKeys({ date: '2026-12-05', park: 'a' });
  assert.deepEqual(k, ['parkSetup:a:2026-12-05', 'parkDone:a:2026-12-05', 'parkFit:a:2026-12-05', 'parkCar:a:2026-12-05', 'parkDayView:a:2026-12-05']);
  assert.ok(!k.some(x => V.savedKeys({ date: '2026-12-05', park: 'b' }).includes(x) || V.savedKeys({ date: '2026-12-06', park: 'a' }).includes(x)));
});

test('today with parks in several time zones', () => {
  const s = V.normalize({ v: 1, visits: [{ date: '2027-01-05', park: 'west' }, { date: '2027-01-07', park: 'east' }] });
  const at = (w, e) => p => p === 'west' ? w : e;
  assert.equal(V.today(s, '2027-01-06', at('2027-01-05', '2027-01-06')), '2027-01-05', 'late evening in the west, past midnight in the east: the visit in the west is still today');
  assert.equal(V.today(s, '2027-01-07', at('2027-01-06', '2027-01-07')), '2027-01-07');
  assert.equal(V.today(V.add(s, '2027-01-06', 'east'), '2027-01-06', at('2027-01-05', '2027-01-06')), '2027-01-06', "the open park's own visit goes first");
  assert.equal(V.today(s, '2027-01-02', at('2027-01-02', '2027-01-02')), '2027-01-02');
});
