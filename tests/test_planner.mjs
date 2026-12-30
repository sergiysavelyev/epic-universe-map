// Unit tests for src/core/planner.js. Run: node --test tests/test_planner.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const P = require('../src/core/planner.js');
const CURVE = [[540, 0.5], [780, 1], [1320, 0.5]];
const base = { T0: 600, crowd: null, walkF: 1, close: 1320, lunch: [690, 870], curve: CURVE, beam: 50 };
// stops on a line, 650 m (10 min) apart: a at 0, b at 650, c at 1300; start at 0
const X = { a: 0, b: 650, c: 1300 };
const dist = (p, q) => Math.abs(X[p] - X[q]);

test('crowd curve interpolates and clamps', () => {
  assert.equal(P.crowdM(CURVE, 500), 0.5); assert.equal(P.crowdM(CURVE, 660), 0.75); assert.equal(P.crowdM(CURVE, 2000), 0.5);
  assert.equal(P.crowdM([], 600), 1);
});

test('waitAt scales a live posted wait along the curve', () => {
  assert.equal(P.waitAt({ base: { w: 40, at: 660 } }, 780, null, CURVE), 40 / 0.75);
  assert.equal(P.waitAt({ typ: 30 }, 780, null, CURVE), 30);
  assert.equal(P.waitAt({}, 780, null, CURVE), 0);
});

test('only the chosen stops are planned, nearest first when waits are equal', () => {
  const st = { a: { typ: 0, dur: 5 }, b: { typ: 0, dur: 5 }, c: { typ: 0, dur: 5 } };
  const r = P.plan({ ...base, todo: ['c', 'a', 'b'], st, from: k => X[k], walk: dist });
  assert.deepEqual(r.seq, ['a', 'b', 'c']);
  const r2 = P.plan({ ...base, todo: ['c', 'a'], st, from: k => X[k], walk: dist });
  assert.deepEqual(r2.seq, ['a', 'c']);
  assert.equal(r2.det.length, 2); assert.equal(r2.det[0].arr, 600);
});

test('re-plans from where you are: starting at c reverses the order', () => {
  const st = { a: { typ: 0, dur: 5 }, b: { typ: 0, dur: 5 }, c: { typ: 0, dur: 5 } };
  const r = P.plan({ ...base, todo: ['a', 'b', 'c'], st, from: k => dist('c', k), walk: dist });
  assert.deepEqual(r.seq, ['c', 'b', 'a']);
});

test('a show waits for its start time; lunch lands in the window', () => {
  const st = { a: { typ: 0, dur: 5 }, s: { show: { list: [700] }, dur: 25 }, l: { food: true, dur: 40 } };
  const pos = { a: 0, s: 0, l: 0 };
  const r = P.plan({ ...base, todo: ['l', 's', 'a'], st, from: () => 0, walk: () => 0 });
  const at = Object.fromEntries(r.seq.map((k, i) => [k, r.det[i]]));
  assert.equal(at.s.start, 700);
  assert.ok(at.l.arr >= 690 && at.l.arr <= 870, 'lunch at ' + at.l.arr);
});

test('empty plan', () => {
  assert.deepEqual(P.plan({ ...base, todo: [], st: {}, from: () => 0, walk: () => 0 }).seq, []);
});

test('a meal can have its own window and a line to order', () => {
  const st = { a: { typ: 0, dur: 30 }, l: { food: true, dur: 30, win: [1020, 1110], typ: 10 } };
  const r = P.plan({ ...base, curve: [[0, 1]], todo: ['l', 'a'], st, from: () => 0, walk: () => 0 });
  const at = Object.fromEntries(r.seq.map((k, i) => [k, r.det[i]]));
  assert.deepEqual(r.seq, ['a', 'l'], 'dinner goes after the ride');
  assert.equal(at.l.wait, 10, 'line at a flat crowd curve');
  assert.equal(at.l.end, at.l.arr + 10 + 30);
});

test('a reservation is a fixed time: rides fill the time before it', () => {
  const st = { a: { typ: 0, dur: 20 }, b: { typ: 0, dur: 20 }, l: { food: true, dur: 60, at: 700 } };
  const r = P.plan({ ...base, todo: ['l', 'a', 'b'], st, from: () => 0, walk: () => 0 });
  const at = Object.fromEntries(r.seq.map((k, i) => [k, r.det[i]]));
  assert.equal(at.l.start, 700); assert.equal(at.l.end, 760);
  assert.ok(at.l.arr <= 700 + P.RES_GRACE, 'on time for the table');
  assert.ok(at.a.end <= 700 && at.b.end <= 700, 'both rides fit before the reservation');
});

test('a reservation that cannot be reached in time is flagged by its penalty', () => {
  const st = { l: { food: true, dur: 60, at: 560 } };
  const r = P.plan({ ...base, todo: ['l'], st, from: () => 0, walk: () => 0 });
  assert.ok(r.det[0].pen >= 300);
});

test('park forecast: used when present, nudged by the posted wait now', () => {
  const fc = [[600, 20], [720, 60], [900, 30]];
  assert.equal(P.waitAt({ fc }, 660, null, CURVE), 40);
  assert.equal(P.waitAt({ fc, base: { w: 30, at: 600 } }, 600, null, CURVE), 30); // posted beats forecast now
  assert.equal(P.waitAt({ fc, base: { w: 30, at: 600 } }, 780, null, CURVE), 50); // 3 h later: forecast only
});

test('storm risk: thunder matters most, rain somewhat', () => {
  const r = P.stormRisk([{ start: 900, end: 960, pop: 60, thunder: true }, { start: 960, end: 1020, pop: 80, thunder: false }]);
  assert.equal(r(800), 0); assert.ok(r(930) > 0.6); assert.ok(r(990) > 0.2 && r(990) < 0.3);
});

test('outdoor rides are done before a storm, indoor ones during it', () => {
  // T0 = 600; storm 10:10 to 11:30. Both rides 5 min walk apart, 0 wait, 15 min each.
  const risk = P.stormRisk([{ start: 610, end: 690, pop: 90, thunder: true }]);
  const st = { out: { typ: 0, dur: 15, outdoor: true }, inn: { typ: 0, dur: 15 } };
  const base2 = { ...base, todo: ['inn', 'out'], st, from: () => 0, walk: () => 0, risk };
  assert.deepEqual(P.plan(base2).seq, ['out', 'inn']);
  // without the storm the tie keeps input order
  assert.deepEqual(P.plan({ ...base2, risk: null }).seq, ['inn', 'out']);
});

test('a ride that is down is planned after it is expected back', () => {
  const st = { a: { typ: 0, dur: 5 }, b: { typ: 0, dur: 5, availFrom: 700 }, c: { typ: 0, dur: 5 } };
  const r = P.plan({ ...base, todo: ['b', 'a', 'c'], st, from: k => X[k], walk: dist });
  assert.equal(r.seq[r.seq.length - 1], 'b');
  assert.ok(r.det[2].start >= 700);
});

test('expectBack: weather closures wait out the storm, breakdowns a typical time', () => {
  const risk = P.stormRisk([{ start: 600, end: 720, pop: 80, thunder: true }]);
  assert.equal(P.expectBack({ now: 630, outdoor: true, risk, typicalDownMin: 30, close: 1320 }), 735);
  assert.equal(P.expectBack({ now: 630, outdoor: false, risk, typicalDownMin: 30, close: 1320 }), 660);
  assert.equal(P.expectBack({ now: 1300, outdoor: false, typicalDownMin: 30, close: 1320 }), null);
});

test('plan: a pinned stop comes straight after its anchor, or first after startKey', () => {
  const st = { a: { dur: 6, typ: 5 }, b: { dur: 6, typ: 5 }, c: { dur: 6, typ: 5 }, x: { dur: 20, typ: 0, own: true, after: 'b' } };
  const pos = { a: 0, b: 1000, c: 100, x: 2000 };
  const walk = (p, q) => Math.abs(pos[p] - pos[q]);
  const base = { st, from: k => pos[k], walk, T0: 600, crowd: null, close: 1320, lunch: [690, 810], curve: null, beam: 50 };
  const r = P.plan({ ...base, todo: ['a', 'b', 'c', 'x'] });
  assert.equal(r.seq.length, 4);
  assert.equal(r.seq[r.seq.indexOf('b') + 1], 'x');
  const st2 = { ...st, x: { ...st.x, after: 'start' } };
  const r2 = P.plan({ ...base, st: st2, todo: ['a', 'b', 'c', 'x'], startKey: 'start' });
  assert.equal(r2.seq[0], 'x');
  const st3 = { ...st, x: { ...st.x, after: 'gone' } };
  assert.equal(P.plan({ ...base, st: st3, todo: ['a', 'b', 'c', 'x'] }).seq.length, 4);
  const st4 = { ...st, a: { ...st.a, after: 'x' }, x: { ...st.x, after: 'a' } };
  assert.equal(P.plan({ ...base, st: st4, todo: ['a', 'b', 'c', 'x'] }).seq.length, 4);
});

test('plan: a prefix the visitor arranged comes first, pinned stops still follow their anchors', () => {
  const st = { a: { dur: 6, typ: 5 }, b: { dur: 6, typ: 5 }, c: { dur: 6, typ: 5 }, x: { dur: 20, typ: 0, own: true, after: 'c' } };
  const pos = { a: 0, b: 1000, c: 100, x: 2000 };
  const r = P.plan({ st, todo: ['a', 'b', 'c', 'x'], prefix: ['b', 'c', 'x', 'gone'], from: k => pos[k], walk: (p, q) => Math.abs(pos[p] - pos[q]), T0: 600, crowd: null, close: 1320, lunch: [690, 810], curve: null, beam: 50 });
  assert.deepEqual(r.seq, ['b', 'c', 'x', 'a']);
});

test('waitAt: the day\'s pace scales expected waits', () => {
  const st = { base: { w: 40, at: 600 }, typ: 30 };
  const plain = P.waitAt(st, 600, null, null);
  assert.equal(P.waitAt({ ...st, pace: 1.5 }, 600, null, null), plain * 1.5);
  assert.equal(P.waitAt({ ...st, pace: 1 }, 600, null, null), plain);
});

test('fit: a day that fits keeps every stop', () => {
  const st = { a: { typ: 0, dur: 30 }, b: { typ: 0, dur: 30 }, c: { typ: 0, dur: 30 } };
  const r = P.fit({ ...base, todo: ['a', 'b', 'c'], st, from: k => X[k], walk: dist });
  assert.deepEqual(r.drop, []); assert.equal(r.over, 0); assert.equal(r.seq.length, 3);
});

test('fit: a late start leaves out as few stops as possible, and never a meal or a pinned stop', () => {
  // from 20:00 with a 22:00 close: 120 minutes for a 90 min ride, a 60 min ride, two 20 min rides and a 40 min meal
  const st = { a: { typ: 0, dur: 90 }, b: { typ: 0, dur: 60 }, c: { typ: 0, dur: 20 }, d: { typ: 0, dur: 20, after: 'c' }, l: { food: true, dur: 40 } };
  const Y = { a: 0, b: 0, c: 0, d: 0, l: 0 };
  const r = P.fit({ ...base, T0: 1200, todo: ['a', 'b', 'c', 'd', 'l'], st, from: k => Y[k], walk: () => 0 });
  const end = r.det[r.det.length - 1].end;
  assert.ok(end <= 1320, 'the kept stops end by close: ' + end);
  assert.equal(r.drop.length, 2, 'two stops left out, not more'); assert.ok(r.drop.includes('a'), 'the longest ride goes first');
  assert.ok(r.seq.includes('l') && r.seq.includes('d'), 'meal and pinned stop stay');
  assert.ok(r.det.every(d => d.arr >= 1200), 'nothing before the start');
});

test('fit: when even the stops it may not leave out run past close, it says by how much', () => {
  const st = { l: { food: true, dur: 200, at: 1200 } };
  const r = P.fit({ ...base, T0: 1200, todo: ['l'], st, from: () => 0, walk: () => 0 });
  assert.deepEqual(r.drop, []); assert.equal(r.over, 80);
});

test('plan: a stop that follows another comes later, not necessarily next', () => {
  const st = { a: { typ: 0, dur: 5 }, b: { typ: 0, dur: 5 }, c: { typ: 0, dur: 5, follows: 'b' } };
  // c is nearest, but it is the second go on b, so b comes first
  const r = P.plan({ ...base, todo: ['a', 'b', 'c'], st, from: k => ({ a: 650, b: 1300, c: 0 })[k], walk: (p, q) => Math.abs(({ a: 650, b: 1300, c: 0 })[p] - ({ a: 650, b: 1300, c: 0 })[q]) });
  assert.ok(r.seq.indexOf('b') < r.seq.indexOf('c'), r.seq.join());
  const r2 = P.plan({ ...base, todo: ['a', 'c'], st, from: k => X[k], walk: dist });
  assert.equal(r2.seq.length, 2, 'b done already: c is free');
});

test('fit: a walk-up meal whose window is long over can be left out; a reservation cannot', () => {
  const st = { l: { food: true, dur: 200 }, a: { typ: 0, dur: 10 } };
  const r = P.fit({ ...base, T0: 1200, todo: ['l', 'a'], st, from: () => 0, walk: () => 0 });
  assert.deepEqual(r.drop, ['l']); assert.equal(r.over, 0);
  const st2 = { l: { food: true, dur: 200, at: 1210 }, a: { typ: 0, dur: 10 } };
  const r2 = P.fit({ ...base, T0: 1200, todo: ['l', 'a'], st: st2, from: () => 0, walk: () => 0 });
  assert.ok(!r2.drop.includes('l'));
});

test('fit: leaves out the second go on a ride before the first', () => {
  const st = { a: { typ: 0, dur: 60 }, a2: { typ: 0, dur: 60, follows: 'a' }, b: { typ: 0, dur: 20 } };
  const r = P.fit({ ...base, T0: 1220, todo: ['a', 'a2', 'b'], st, from: () => 0, walk: () => 0 });
  assert.ok(r.drop.includes('a2') && r.seq.includes('a'), JSON.stringify(r.drop));
});

test('plan: a pinned or arranged repeat still waits for the first ride', () => {
  const st = { a: { typ: 0, dur: 5 }, b: { typ: 0, dur: 5 }, b2: { typ: 0, dur: 5, follows: 'b', after: 'a' } };
  const r = P.plan({ ...base, todo: ['a', 'b', 'b2'], st, from: k => X[k] || 0, walk: () => 0 });
  assert.equal(r.seq.length, 3, r.seq.join());
  assert.ok(r.seq.indexOf('b') < r.seq.indexOf('b2'), r.seq.join());
  const r2 = P.plan({ ...base, todo: ['a', 'b', 'b2'], st: { ...st, b2: { typ: 0, dur: 5, follows: 'b' } }, prefix: ['b2'], from: () => 0, walk: () => 0 });
  assert.equal(r2.seq.length, 3); assert.ok(r2.seq.indexOf('b') < r2.seq.indexOf('b2'), r2.seq.join());
});

test('shows go where their start times fit, not all at the end of the day (finish fast)', () => {
  const st = {}, todo = [];
  for (let i = 0; i < 8; i++) { st['r' + i] = { typ: 20, dur: 5 }; todo.push('r' + i); }
  const times = [660, 780, 900, 1020, 1140];
  st.s1 = { show: { list: times }, dur: 25 }; st.s2 = { show: { list: times.map(t => t + 20) }, dur: 25 }; todo.push('s1', 's2');
  const r = P.plan({ ...base, curve: [], todo, st, from: () => 0, walk: () => 0 });
  const end = r.det[r.det.length - 1].end;
  assert.ok(end <= 880, 'day ends by ' + end);
  const waits = r.seq.map((k, i) => st[k].show ? r.det[i].wait : 0);
  assert.ok(Math.max(...waits) <= 30, 'no long wait for a show: ' + waits);
});

test('expectBack: a posted opening time wins over the estimate', () => {
  const risk = P.stormRisk([{ start: 600, end: 720, pop: 80, thunder: true }]);
  assert.equal(P.expectBack({ now: 630, outdoor: true, risk, typicalDownMin: 30, close: 1320, posted: 650 }), 650);
  assert.equal(P.expectBack({ now: 630, typicalDownMin: 30, close: 1320, posted: 620 }), 660, 'a posted time already past is ignored');
  assert.equal(P.expectBack({ now: 630, typicalDownMin: 30, close: 1320, posted: 1330 }), null, 'posted after close');
});

test('plan: a ride that went down slides later in the visitor\'s own order, the rest keep it', () => {
  const st = { a: { typ: 0, dur: 5, availFrom: 650 }, b: { typ: 0, dur: 5 }, c: { typ: 0, dur: 5 } };
  const o = { ...base, todo: ['a', 'b', 'c'], st, from: () => 0, walk: () => 0 };
  const r = P.plan({ ...o, prefix: ['a', 'b', 'c'] });
  assert.equal(r.seq[0], 'b', 'no waiting at the closed ride: ' + r.seq);
  assert.ok(r.seq.indexOf('b') < r.seq.indexOf('c'), 'b before c as arranged');
  assert.ok(r.det[r.seq.indexOf('a')].start >= 650);
  // Go next on a ride that is down: the other stops may go first
  const r2 = P.plan({ ...o, prefix: ['a'] });
  assert.notEqual(r2.seq[0], 'a');
  // once it is back, the arranged order holds again
  const r3 = P.plan({ ...o, st: { ...st, a: { typ: 0, dur: 5 } }, prefix: ['a', 'b', 'c'] });
  assert.deepEqual(r3.seq, ['a', 'b', 'c']);
});

test('locks: a locked stop keeps its place whatever the waits say; the others plan around it', () => {
  const st = { a: { typ: 0, dur: 5 }, b: { typ: 0, dur: 5 }, c: { typ: 0, dur: 5 } };
  const o = { ...base, todo: ['a', 'b', 'c'], st, from: k => X[k], walk: dist };
  assert.deepEqual(P.plan(o).seq, ['a', 'b', 'c']);
  // c locked first (nothing was ahead of it): it goes first even though it is farthest
  assert.deepEqual(P.plan({ ...o, locks: [{ k: 'c', before: [] }] }).seq, ['c', 'b', 'a']);
  // a locked after b and c: last
  assert.deepEqual(P.plan({ ...o, locks: [{ k: 'a', before: ['b', 'c'] }] }).seq, ['b', 'c', 'a']);
  // once a stop ahead of it is done (not to do any more) it moves up one place
  assert.deepEqual(P.plan({ ...o, todo: ['a', 'b'], locks: [{ k: 'a', before: ['b', 'c'] }] }).seq, ['b', 'a']);
  // a lock wins over the visitor's prefix, a Go next and a ride that is down for now
  assert.deepEqual(P.plan({ ...o, prefix: ['b'], locks: [{ k: 'a', before: [] }] }).seq.slice(0, 2), ['a', 'b']);
  const down = { ...st, a: { typ: 0, dur: 5, availFrom: 700 } };
  const r = P.plan({ ...o, st: down, locks: [{ k: 'a', before: [] }] });
  assert.equal(r.seq[0], 'a'); assert.equal(r.det[0].start, 700);
  // two locks never share a slot, and no slot is past the end
  const s2 = P.lockSlots([{ k: 'a', before: [] }, { k: 'b', before: [] }, { k: 'c', before: ['x', 'y', 'z', 'a', 'b'] }], ['a', 'b', 'c']);
  assert.deepEqual([...s2.at.entries()], [[0, 'a'], [1, 'b'], [2, 'c']]);
});

test('locks: fit never leaves a locked stop out', () => {
  const st = { a: { typ: 0, dur: 60 }, b: { typ: 0, dur: 200 }, c: { typ: 0, dur: 60 } };
  const o = { ...base, T0: 1100, todo: ['a', 'b', 'c'], st, from: () => 0, walk: () => 0 };
  assert.ok(P.fit(o).drop.includes('b'));
  const r = P.fit({ ...o, locks: [{ k: 'b', before: [] }] });
  assert.ok(!r.drop.includes('b')); assert.equal(r.seq[0], 'b');
});

test('lockGain: says how much sooner the day ends with a lock off, or null when the lock costs little', () => {
  const st = { a: { typ: 0, dur: 5 }, b: { typ: 0, dur: 5 }, c: { typ: 0, dur: 5 } };
  const o = { ...base, todo: ['a', 'b', 'c'], st, from: k => X[k], walk: dist };
  // c first means walking 1300 m out and all the way back: 20 min more than a, b, c
  const g = P.lockGain({ ...o, locks: [{ k: 'c', before: [] }] });
  assert.equal(g.k, 'c'); assert.equal(g.save, 20); assert.equal(g.fits, 0); assert.deepEqual(g.seq, ['a', 'b', 'c']);
  // the lock is already where the plan would put it: no tip
  assert.equal(P.lockGain({ ...o, locks: [{ k: 'a', before: [] }] }), null);
  assert.equal(P.lockGain(o), null);
});

test('stops in one land stay together unless the lines really pay for walking back (splitMin, hubs)', () => {
  // the visitor starts in land a; a2's line is long until 630; b1, b2 are 650 m (10 min) away in land b
  const Y = { s: 0, a1: 0, a2: 0, b1: 650, b2: 650 }, d = (p, q) => Math.abs(Y[p] - Y[q]);
  const area = k => k === 's' ? 'a' : k[0];
  const mk = w => ({ a1: { typ: 0, dur: 5 }, a2: { fc: [[600, w], [628, w], [632, 4], [900, 4]], dur: 5 }, b1: { typ: 0, dur: 5 }, b2: { typ: 0, dur: 5 } });
  const o = w => ({ ...base, todo: ['a1', 'a2', 'b1', 'b2'], st: mk(w), from: k => Y[k], walk: d, startKey: 's' });
  // finishing soonest alone walks to b and back for a 6-minute gain
  assert.deepEqual(P.plan(o(20)).seq, ['b1', 'b2', 'a1', 'a2']);
  // with splitMin the plan finishes land a first; times are still the real ones
  const g = P.plan({ ...o(20), area, splitMin: 15 });
  assert.deepEqual(g.seq, ['a1', 'a2', 'b1', 'b2']); assert.equal(g.det[3].end, 650); assert.ok(g.det.every(x => x.pen === 0));
  // a hub land can be left and come back to for free
  assert.deepEqual(P.plan({ ...o(20), area, splitMin: 15, hubs: ['a'] }).seq, ['b1', 'b2', 'a1', 'a2']);
  // a 26-minute gain is still worth the walk back
  assert.deepEqual(P.plan({ ...o(40), area, splitMin: 15 }).seq.slice(-1), ['a2']);
  assert.notDeepEqual(P.plan({ ...o(40), area, splitMin: 15 }).seq, ['a1', 'a2', 'b1', 'b2']);
});

test('a booked return window: the plan goes elsewhere first, waits for it if early and never misses it', () => {
  const st = { a: { typ: 10, dur: 5, win: [700, 760], line: 5 }, b: { typ: 20, dur: 5 }, c: { typ: 20, dur: 5 } };
  const r = P.plan({ ...base, todo: ['a', 'b', 'c'], st, from: k => X[k], walk: dist });
  const d = r.det[r.seq.indexOf('a')]; assert.ok(d.start >= 700 && d.start <= 760); assert.equal(Math.round(d.end - d.start), 10);
  assert.notEqual(r.seq[0], 'a');
  const only = P.plan({ ...base, todo: ['a'], st, from: k => X[k], walk: dist }).det[0]; assert.equal(only.start, 700); assert.equal(only.wait, 105);
});

test('a stop that closes early goes first, and is left out when it cannot be reached in time', () => {
  const st = { a: { typ: 0, dur: 5 }, b: { typ: 0, dur: 5 }, c: { typ: 0, dur: 20, until: 622 } };
  const r = P.fit({ ...base, todo: ['a', 'b', 'c'], st, from: k => X[k], walk: dist }); assert.equal(r.seq[0], 'c'); assert.deepEqual(r.drop, []);
  const r2 = P.fit({ ...base, T0: 700, todo: ['a', 'b', 'c'], st, from: k => X[k], walk: dist }); assert.deepEqual(r2.drop, ['c']); assert.deepEqual(r2.seq, ['a', 'b']);
});

test('the show at closing time comes last and may end after close; the rest still has to fit', () => {
  const show = { show: { est: true, list: [base.close] }, dur: 17, closing: true };
  const st = { a: { typ: 0, dur: 5 }, b: { typ: 0, dur: 5 }, c: show };
  const r = P.fit({ ...base, todo: ['c', 'a', 'b'], st, from: k => X[k], walk: dist });
  assert.deepEqual(r.seq.slice(-1), ['c']); assert.deepEqual(r.drop, []); assert.equal(r.over, 0); assert.ok(r.det.every(d => d.pen === 0)); assert.equal(r.det[2].start, base.close);
  // too much before it: a ride is left out, the show stays reachable
  const T0 = base.close - 60, st2 = { ...st, a: { typ: 0, dur: 50 }, b: { typ: 0, dur: 30 } };
  const q = P.fit({ ...base, T0, todo: ['a', 'b', 'c'], st: st2, from: k => X[k], walk: dist });
  assert.equal(q.drop.length, 1); assert.deepEqual(q.seq.slice(-1), ['c']); assert.equal(q.det[q.det.length - 1].start, base.close);
});

test('with a show at closing time, minutes saved in lines still decide the order', () => {
  // the long line is short early in the day; the show ends at the same minute either way
  const curve = [[600, 0.4], [660, 1], [base.close, 1]], st = { big: { typ: 60, dur: 5 }, s1: { typ: 5, dur: 5 }, s2: { typ: 5, dur: 5 }, end: { show: { est: false, list: [base.close] }, dur: 20, closing: true } };
  const r = P.plan({ ...base, T0: 600, curve, todo: ['s1', 's2', 'end', 'big'], st, from: () => 100, walk: () => 100, walkCost: 0.5 });
  assert.equal(r.seq[0], 'big'); assert.equal(r.seq[3], 'end');
});

test('a parade with one start in the afternoon is reached, not left until after it is over', () => {
  // a day on which the search used to keep only orders that miss it (it charged a missed show less while searching than at the end)
  const st = {}, todo = [], at = {}, add = (k, x, s) => { st[k] = s; at[k] = x; todo.push(k); };
  [[10, 0], [40, 0], [10, 240], [10, 360], [35, 0], [10, 300], [45, 360], [35, 360], [40, 480]].forEach(([typ, x], i) => add('r' + i, x, { typ, dur: 5 }));
  [[750, 60], [825, 240], [750, 300]].forEach(([t, x], i) => add('s' + i, x, { show: { list: [0, 1, 2, 3, 4].map(k => t + k * 75), est: false }, dur: 25 }));
  add('parade', 200, { show: { list: [1050], est: false }, dur: 25 });
  add('end', 400, { show: { list: [1260], est: false }, dur: 20, closing: true });
  const r = P.plan({ ...base, T0: 770, close: 1260, beam: 60, todo, st, from: k => at[k], walk: (p, q) => Math.abs(at[p] - at[q]) });
  assert.equal(r.det[r.seq.indexOf('parade')].start, 1050);
});

test('two shows at closing time: the first one ending after close leaves no ride out', () => {
  const at = (v, dur) => ({ show: { est: true, list: [v] }, dur, closing: true });
  const st = { a: { typ: 20, dur: 10 }, b: { typ: 20, dur: 10 }, film: at(base.close, 12), fire: at(base.close + 30, 30) };
  const o = Object.assign({}, base, { todo: ['a', 'b', 'film', 'fire'], st, from: () => 100, walk: () => 100, T0: base.close - 300, keep: ['film', 'fire'] });
  const r = P.fit(o); assert.deepEqual(r.drop, []); assert.deepEqual(r.seq.slice(-2), ['film', 'fire']); assert.equal(r.over, 0);
  // no way to be at the second one in time
  const l = P.fit(Object.assign({}, o, { st: Object.assign({}, st, { fire: at(base.close + 2, 30) }) })); assert.ok(l.over > 0);
});

test('seasonRisk: storm hours of the season, only for dates in it', () => {
  const q = { from: '06-01', to: '09-30', hours: [840, 1080], risk: 0.35 }, r = P.seasonRisk(q, '2027-07-14');
  assert.equal(r(800), 0); assert.equal(r(900), 0.35); assert.equal(r(1080), 0); assert.equal(P.seasonRisk(q, '2027-04-14'), null); assert.equal(P.seasonRisk(null, '2027-07-14'), null);
});

test('coldDay: a water park that stays shut on cold days, by the forecast high', () => {
  const q = { likely: 65, maybe: 70, months: ['11', '12', '01', '02', '03'], likelyNote: 'Likely closed, {hi}.', maybeNote: 'May be closed, {hi}.', note: 'Can close.' };
  assert.deepEqual(P.coldDay(q, '2027-01-12', 58), { k: 'likely', note: 'Likely closed, 58°F.' });
  assert.deepEqual(P.coldDay(q, '2027-01-12', 68, f => Math.round((f - 32) / 1.8) + '°C'), { k: 'maybe', note: 'May be closed, 20°C.' });
  assert.equal(P.coldDay(q, '2027-01-12', 75), null);                                   // warm enough: nothing to say
  assert.deepEqual(P.coldDay(q, '2027-01-12', null), { k: 'season', note: 'Can close.' });   // no forecast yet
  assert.equal(P.coldDay(q, '2027-07-12', null), null); assert.equal(P.coldDay(null, '2027-01-12', 50), null);
});
