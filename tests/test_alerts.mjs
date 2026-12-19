// Unit tests for src/core/alerts.js. Run: node --test tests/test_alerts.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const A = require('../src/core/alerts.js');

const T = { id: 'stardust', lat: 28.4721, lon: -81.4468 };
const near = (m, acc = 8) => ({ lat: T.lat + m / 111000, lon: T.lon, acc });   // m metres north of the stop
const MIN = 60000;

test('everything is off until the visitor opts in', () => {
  assert.deepEqual(A.normalize(null), { v: 1, done: false, tips: false, go: false, live: false });
  assert.deepEqual(A.normalize({ done: true, go: 'yes', junk: 1 }), { v: 1, done: true, tips: false, go: false, live: false });
  assert.equal(A.any(A.normalize({})), false);
});

test('needs: only the watching alerts ask for location', () => {
  assert.deepEqual(A.needs({ go: true }), { notify: true, location: false, watch: false });
  assert.deepEqual(A.needs({ done: true }), { notify: true, location: true, watch: true });
  assert.deepEqual(A.needs({ tips: true }).watch, true);
  assert.deepEqual(A.needs({}), { notify: false, location: false, watch: false });
  assert.deepEqual(A.needs({ live: true }), { notify: true, location: false, watch: false });
});

test('distM is right to a metre or two at park scale', () => {
  const d = A.distM(T.lat, T.lon, T.lat + 100 / 111000, T.lon);
  assert.ok(Math.abs(d - 100) < 2, String(d));
});

test('watchList keeps plan order, drops done stops and bad points', () => {
  const l = A.watchList([
    { id: 'drr', name: "Dragon Racer's Rally", lat: 1, lon: 2, walk: 4.2 },
    { id: 'wing', name: 'Wing Gliders', lat: 1.0001, lon: 2, walk: 0.3 },
    { id: 'x', name: 'No point', lat: NaN, lon: 2 },
    { id: 'fyre', name: 'Fyre Drill', lat: 1.0002, lon: 2 },
  ], { drr: 600 });
  assert.deepEqual(l.map(s => s.id), ['wing', 'fyre']);
  assert.equal(l[0].walk, 1, 'walk rounds up to at least a minute');
  assert.equal(l[1].walk, null);
});

test('inside: radius plus part of the accuracy, fuzzy fixes ignored', () => {
  assert.equal(A.inside(near(30), T), true);
  assert.equal(A.inside(near(60, 10), T), false);
  assert.equal(A.inside(near(60, 30), T), true, '40 m + up to 30 m slack');
  assert.equal(A.inside(near(5, 120), T), false, 'accuracy worse than 80 m is not trusted');
  assert.equal(A.inside(near(30), T, { radiusM: 20, accSlackM: 0 }), false, 'pack can tune the radius');
});

test('dwellStep fires once after 5 minutes at the stop', () => {
  let s = {}, fires = [];
  for (let k = 0; k <= 7; k++) { const r = A.dwellStep(s, near(15), T, k * MIN); s = r.state; if (r.fire) fires.push([k, r.fire]); }
  assert.deepEqual(fires, [[5, 'stardust']]);
});

test('dwellStep: a short GPS jump keeps the dwell, walking away resets it', () => {
  let s = {}, r;
  r = A.dwellStep(s, near(10), T, 0); s = r.state;
  r = A.dwellStep(s, near(10), T, MIN); s = r.state;
  r = A.dwellStep(s, near(200), T, MIN + 40000); s = r.state;             // one stray fix
  r = A.dwellStep(s, near(10), T, MIN + 80000); s = r.state;              // back within the 90 s grace
  r = A.dwellStep(s, near(10), T, 5 * MIN); assert.equal(r.fire, 'stardust', 'stray fix did not reset');
  s = {};
  r = A.dwellStep(s, near(10), T, 0); s = r.state;
  r = A.dwellStep(s, near(300), T, 2 * MIN); s = r.state;
  r = A.dwellStep(s, near(300), T, 4 * MIN); s = r.state;                 // out for 2 min: reset
  r = A.dwellStep(s, near(10), T, 5 * MIN); s = r.state;
  assert.equal(r.fire, null);
  r = A.dwellStep(s, near(10), T, 10 * MIN); assert.equal(r.fire, 'stardust', 'fires 5 min after coming back');
});

test('dwellStep: a fuzzy fix neither counts nor resets; a new target starts over', () => {
  let s = {}, r;
  r = A.dwellStep(s, near(10), T, 0); s = r.state;
  r = A.dwellStep(s, near(10, 200), T, 3 * MIN); s = r.state;
  assert.equal(s.since, 0, 'still counting from the first fix');
  r = A.dwellStep(s, near(10), T, 5 * MIN); assert.equal(r.fire, 'stardust');
  const U = { id: 'carousel', lat: T.lat, lon: T.lon };
  r = A.dwellStep(r.state, near(10), U, 6 * MIN);
  assert.equal(r.state.id, 'carousel'); assert.equal(r.state.since, 6 * MIN);
  assert.equal(A.dwellStep({}, near(10), null, 0).fire, null);
});

test('reminders: leave time = start - walk - 5 min buffer, only ahead of now', () => {
  const r = A.reminders([
    { id: 'lunch', name: 'Pizza Moon', start: 13 * 60, walk: 7, kind: 'table' },
    { id: 'cirque', name: 'Le Cirque Arcanus', start: 11 * 60, walk: 3, kind: 'show' },
    { id: 'old', name: 'Gone', start: 10 * 60 + 5, walk: 3, kind: 'show' },
  ], 10 * 60);
  assert.deepEqual(r.map(x => [x.id, x.at]), [['cirque', 652], ['lunch', 768]]);
  assert.equal(r[1].title, 'Time to go: Pizza Moon');
  assert.equal(r[1].body, 'Your table at Pizza Moon is at 1:00 PM. About 7 min walk.');
  assert.equal(r[0].body, 'Le Cirque Arcanus starts at 11:00 AM. About 3 min walk.');
});

test('reminders: order ahead fires lead minutes before you get there, once that is still ahead', () => {
  const r = A.reminders([{ id: 'lunch', name: 'Mead Hall', start: 12 * 60 + 40, kind: 'order', lead: 30, title: 'Order lunch ahead', body: 'b' }], 11 * 60);
  assert.deepEqual(r.map(x => [x.id, x.at, x.title, x.body]), [['lunch:order', 730, 'Order lunch ahead', 'b']]);
  assert.equal(A.reminders([{ id: 'lunch', name: 'Mead Hall', start: 12 * 60 + 40, kind: 'order', lead: 30 }], 12 * 60 + 15).length, 0);
  assert.match(A.reminders([{ id: 'l', name: 'Mead Hall', start: 760, kind: 'order' }], 600)[0].body, /Mead Hall ~12:40 PM/);
});

test('watchList passes the time at the stop (end) and when you got there (here) to the card', () => {
  const w = A.watchList([{ id: 'a', name: 'A', lat: 28.1, lon: -81.1, join: 1000, go: 500, end: 5000, here: 900 }, { id: 'b', name: 'B', lat: 28.1, lon: -81.1, join: 1000, end: 800 }], {});
  assert.equal(w[0].end, 5000); assert.equal(w[0].here, 900); assert.equal(w[1].end, undefined); assert.equal(w[1].here, undefined);
});

test('active: visit day only, until an hour after closing, not after Stop', () => {
  const c = { today: true, now: 21 * 60, close: 22 * 60, left: 3 };
  assert.equal(A.active(c), true);
  assert.equal(A.active(Object.assign({}, c, { now: 23 * 60 + 1 })), false);
  assert.equal(A.active(Object.assign({}, c, { today: false })), false);
  assert.equal(A.active(Object.assign({}, c, { stopped: true })), false);
  assert.equal(A.active(Object.assign({}, c, { left: 0 })), false);
  assert.equal(A.untilMin(22 * 60), 23 * 60);
});

test('mergeDone folds notification taps into the right day and park', () => {
  const toMin = ms => new Date(ms).getUTCHours() * 60 + new Date(ms).getUTCMinutes();
  const t = Date.UTC(2026, 11, 19, 14, 30);
  const r = A.mergeDone({ drr: 600 }, [
    { id: 'wing', park: 'p', date: '2026-12-19', t },
    { id: 'drr', park: 'p', date: '2026-12-19', t },          // already done: first time stays
    { id: 'fyre', park: 'other', date: '2026-12-19', t },
    { id: 'mine', park: 'p', date: '2026-12-20', t },
    { id: 'bad', park: 'p', date: '2026-12-19' },
  ], 'p', '2026-12-19', toMin);
  assert.deepEqual(r.added, ['wing']);
  assert.deepEqual(r.done, { drr: 600, wing: 870 });
});

test('liveCard: leave time, line time and the three texts', () => {
  const f = m => `${Math.floor(m / 60)}:${String(m % 60).padStart(2, '0')}`;
  const r = A.liveCard({ at: 580, walk: 8, wait: 27, kind: 'ride' }, f);
  assert.equal(r.go, 572);
  assert.equal(r.t0, 'Leave ~9:32 · in line ~9:40');
  assert.equal(r.t1, 'Walk ~8 min · in line ~9:40');
  assert.match(r.t2, /about 27 min/);
  const sh = A.liveCard({ at: 620, walk: 5, kind: 'show', start: 630 }, f);
  assert.match(sh.t0, /there ~10:20/);
  assert.match(sh.t2, /Show at 10:30/);
  assert.equal(A.liveCard({ walk: 3 }, f), null);
  // before security: the arrival stop is the card (Sergiy 2026-12-19: it showed the first ride)
  const ar = A.liveCard({ at: 540, kind: 'arrive', open: 600 }, f);
  assert.equal(ar.go, 540); assert.equal(ar.at, 540);
  assert.equal(ar.t0, 'Be there ~9:00 · doors open 10:00');
  assert.match(ar.t2, /Mark done/);
  assert.equal(A.liveCard({ at: 620, kind: 'arrive', open: 600 }, f).t0, 'Be there ~10:20', 'no doors note once open');
});

test('watchList passes the live card through', () => {
  const l = A.watchList([{ id: 'a', name: 'A', lat: 1, lon: 2, walk: 4, join: 2000, go: 1000, t0: 'x', t1: 'y', t2: 'z' }, { id: 'b', name: 'B', lat: 1, lon: 2, join: 5 }], {});
  assert.deepEqual([l[0].go, l[0].join, l[0].t0, l[0].t2], [1000, 2000, 'x', 'z']);
  assert.deepEqual([l[1].go, l[1].join], [5, 5]);
});

test('liveCard gives the walking text with a slot for a re-timed arrival (t1f)', () => {
  const c = A.liveCard({ at: 600, walk: 10, wait: 30, kind: 'ride' }, m => `${Math.floor(m / 60)}:${String(m % 60).padStart(2, '0')}`);
  assert.equal(c.t1f, 'Walk ~10 min · in line ~%s');
  const w = A.watchList([{ id: 'x', name: 'X', lat: 1, lon: 1, go: 1, join: 2, t1f: c.t1f }], {});
  assert.equal(w[0].t1f, c.t1f);
});
