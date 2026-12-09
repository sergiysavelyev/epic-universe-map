// Unit tests for src/core/setup.js. Run: node --test tests/test_setup.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
const require = createRequire(import.meta.url);
const P = require('../src/core/setup.js');
const dir = new URL('../parks/epic-universe/', import.meta.url);
const PACK = JSON.parse(readFileSync(new URL('park.json', dir)));
PACK.attractions = JSON.parse(readFileSync(new URL('attractions.json', dir))).attractions;
const STOPS = JSON.parse(readFileSync(new URL('../src/stops.json', import.meta.url))).map(s => s.id);

test('pack: every attraction is a stop, every stop after the arrival is an attraction', () => {
  const ids = PACK.attractions.map(a => a.id);
  assert.deepEqual([...ids].sort(), STOPS.slice(1).sort());
  for (const a of PACK.attractions) {
    assert.ok(['ride', 'show', 'meal'].includes(a.kind), a.id);
    if (a.land !== null) assert.ok(PACK.lands.some(l => l.id === a.land), a.id + ' land');
    if (a.kind === 'ride') assert.ok(a.rideMin > 0 && a.typicalWait >= 0 && a.intensity, a.id);
  }
  assert.ok(PACK.arrival.modes.some(m => m.id === PACK.arrival.default));
  for (const m of PACK.arrival.modes) for (const k of ['label', 'hint', 'title', 'short', 'desc', 'meta', 'cue']) assert.ok(m[k], m.id + ' ' + k);
});

test('toMin', () => {
  assert.equal(P.toMin('10:00 AM'), 600); assert.equal(P.toMin('12:15 PM'), 735); assert.equal(P.toMin('12:05 AM'), 5); assert.equal(P.toMin('10:00 PM'), 1320);
});

test('height filter', () => {
  const by = Object.fromEntries(PACK.attractions.map(a => [a.id, a]));
  assert.ok(P.fits(by.stardust, null)); assert.ok(!P.fits(by.stardust, 40)); assert.ok(P.fits(by.mario, 40));
  assert.ok(!P.fits(by.yoshi, 0)); assert.ok(P.fits(by.carousel, 0)); assert.ok(P.fits(by.show1, 0));
});

test('presets', () => {
  assert.equal(P.presetIds(PACK, 'all', null).length, PACK.attractions.length);
  assert.deepEqual(P.presetIds(PACK, 'none', null), []);
  const thr = P.presetIds(PACK, 'thrills', null);
  assert.ok(thr.includes('stardust') && thr.includes('mario') && !thr.includes('carousel') && !thr.includes('show1') && thr.includes('lunch'));
  const fam = P.presetIds(PACK, 'family', 40);
  assert.ok(fam.includes('yoshi') && fam.includes('mario') && !fam.includes('stardust') && !fam.includes('werewolf') && fam.includes('show1'));
  const little = P.presetIds(PACK, 'all', 0);
  assert.ok(little.includes('carousel') && little.includes('fyre') && !little.includes('yoshi'));
  assert.equal(P.matchPreset(PACK, thr, null), 'thrills');
  assert.equal(P.matchPreset(PACK, ['stardust'], null), null);
});

test('normalize: first run, bad data and a good save', () => {
  assert.equal(P.normalize(PACK, null).fresh, true);
  assert.equal(P.normalize(PACK, { v: 99 }).fresh, true);
  const r = P.normalize(PACK, { v: 1, rides: ['stardust', 'nope', 'stardust', 'yoshi'], arrival: 'teleport', riderIn: 41 });
  assert.equal(r.fresh, false);
  assert.deepEqual(r.setup.rides, ['stardust', 'yoshi']);
  assert.equal(r.setup.arrival, PACK.arrival.default);
  assert.equal(r.setup.riderIn, null);
  const ok = P.normalize(PACK, { v: 1, rides: ['mine'], arrival: 'helios', riderIn: 40 }).setup;
  assert.deepEqual(ok, { v: 1, rides: ['mine'], arrival: 'helios', riderIn: 40 });
  assert.equal(P.normalize(PACK, { v: 1, rides: null }).setup.rides.length, PACK.attractions.length);
});

test('arrival modes: driving has the car, the in-park hotel has its own entrance point', () => {
  assert.ok(P.arrivalMode(PACK, 'drive').car);
  assert.ok(!P.arrivalMode(PACK, 'walk').car && !P.arrivalMode(PACK, 'shuttle').car);
  assert.equal(P.arrivalMode(PACK, 'helios').xy.length, 2);
  assert.equal(P.arrivalMode(PACK, 'unknown').id, PACK.arrival.default);
});

test('keepIds keeps the arrival stop and finished stops', () => {
  assert.deepEqual(P.keepIds(['start', 'a', 'b', 'c'], ['c'], ['a']), ['start', 'a', 'c']);
  assert.deepEqual(P.keepIds(['start', 'a'], [], []), ['start']);
});

test('retimeFixed: unchanged plan keeps its times; removing a stop pulls rides earlier, not shows', () => {
  // start 9:00 (dwell to open), ride 10:00 (40 min there + 5 walk), ride 10:45 (15 + 5), show 11:25
  const items = [{ t: 540, dwell: 55, walkIn: 0 }, { t: 600, dwell: 40, walkIn: 5 }, { t: 645, dwell: 15, walkIn: 5 }, { t: 685, dwell: 25, walkIn: 20, fixed: true }];
  assert.deepEqual(P.retimeFixed(items), [540, 600, 645, 685]);
  // drop the first ride: second ride moves to opening, the show stays
  const cut = [{ t: 540, dwell: 55, walkIn: 0 }, { t: 645, dwell: 15, walkIn: 5 }, { t: 685, dwell: 25, walkIn: 20, fixed: true }];
  assert.deepEqual(P.retimeFixed(cut), [540, 600, 685]);
  // a longer walk pushes later stops, shows included
  const far = [{ t: 540, dwell: 55, walkIn: 0 }, { t: 600, dwell: 70, walkIn: 5 }, { t: 685, dwell: 25, walkIn: 20, fixed: true }];
  assert.deepEqual(P.retimeFixed(far), [540, 600, 690]);
});

test('diff and summary', () => {
  assert.deepEqual(P.diff(['a', 'b'], ['b', 'c']), { added: ['c'], removed: ['a'] });
  assert.equal(P.summary(PACK, ['stardust', 'mine', 'show1', 'lunch']), '2 rides, 1 show, lunch');
  assert.equal(P.summary(PACK, ['yoshi']), '1 ride');
  assert.equal(P.summary(PACK, []), 'nothing chosen yet');
});

test('day: today in the park time zone, labels, and what to do on open', () => {
  // 03:30 UTC on Dec 20 is still Dec 19 in Orlando
  assert.equal(P.todayIn('America/New_York', new Date('2026-12-20T03:30:00Z')), '2026-12-19');
  assert.equal(P.todayIn('America/New_York', new Date('2026-12-20T05:30:00Z')), '2026-12-20');
  assert.equal(P.dayLabel('2026-12-19', '2026-12-09'), 'Sat, Dec 19');
  assert.equal(P.dayLabel('2027-01-02', '2026-12-09'), 'Sat, Jan 2, 2027');
  assert.equal(P.dayLabel('nope'), '');
  assert.equal(P.dayStatus({ date: '2026-12-19' }, '2026-12-09', 3), 'current'); // planned ahead
  assert.equal(P.dayStatus({ date: '2026-12-19' }, '2026-12-19', 3), 'current');
  assert.equal(P.dayStatus({ date: '2026-12-19' }, '2026-12-20', 0), 'roll');
  assert.equal(P.dayStatus({ date: '2026-12-19' }, '2026-12-20', 4), 'ask');
  assert.equal(P.dayStatus({ date: '2026-12-19', askedOn: '2026-12-20' }, '2026-12-20', 4), 'current');
  assert.deepEqual(P.normalizeDay(null, '2026-12-09'), { v: 1, date: '2026-12-09' });
  assert.equal(P.normalizeDay({ v: 1, date: '2026-13-45' }, '2026-12-09').date, '2026-12-09');
  assert.equal(P.normalizeDay({ v: 1, date: '2026-12-19', askedOn: '2026-12-20' }, '2026-12-09').askedOn, '2026-12-20');
});
