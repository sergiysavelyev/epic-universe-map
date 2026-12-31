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
PACK.dining = JSON.parse(readFileSync(new URL('dining.json', dir)));
const MAPDATA = readFileSync(new URL('../src/data.txt', import.meta.url), 'utf8');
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

// Sergiy 2026-12-22: parents swap, or one person rides while the others wait, so height only suggests
test('changing the shortest rider leaves out rides that stop fitting and brings them back', () => {
  const all = P.presetIds(PACK, 'all', null);
  const a = P.heightPicks(PACK, all, [], null, 0);
  assert.ok(!a.rides.includes('stardust') && !a.rides.includes('yoshi') && a.rides.includes('carousel') && a.rides.includes('lunch'));
  const b = P.heightPicks(PACK, a.rides, a.off, 0, 34);
  assert.ok(b.rides.includes('yoshi') && !b.rides.includes('mario'));
  const c = P.heightPicks(PACK, b.rides, b.off, 34, null);
  assert.deepEqual([...c.rides].sort(), [...all].sort()); assert.deepEqual(c.off, []);
});

test('a ride picked in spite of the height stays picked when the height changes', () => {
  const a = P.heightPicks(PACK, ['carousel', 'stardust'], [], 0, 34);
  assert.deepEqual(a.rides, ['carousel', 'stardust']);
  assert.deepEqual(P.heightPicks(PACK, a.rides, a.off, 34, 0).rides, ['carousel', 'stardust']);
});

test('a ride the visitor left out does not come back with the height', () => {
  const a = P.heightPicks(PACK, ['carousel'], [], null, 0);
  assert.deepEqual(P.heightPicks(PACK, a.rides, a.off, 0, null).rides, ['carousel']);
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
  assert.deepEqual(ok, { v: 1, rides: ['mine'], arrival: 'helios', riderIn: 40, needs: [], food: { place: null, slot: 'lunch', at: null, ahead: true }, arriveAt: null, extra: { early: false, late: false }, stay: 'helios', adds: [], keep: [], locks: {}, sr: [] });
  const SR = PACK.singleRider ? PACK.attractions.filter(a => a.singleRider).map(a => a.id) : [];
  assert.deepEqual(P.normalize(PACK, { v: 1, rides: ['mine'], single: true }).setup.sr, SR, 'old all-rides switch turns single rider on for every ride that has it');
  assert.deepEqual(P.normalize(PACK, { v: 1, rides: ['mine'], single: 'yes' }).setup.sr, []);
  assert.deepEqual(P.normalize(PACK, { v: 1, rides: ['mine'], sr: ['mine', 'drr', 'nope', 'mine'] }).setup.sr, SR.includes('mine') ? ['mine'] : [], 'per-ride single rider keeps only rides with a single rider line');
  assert.equal(P.normalize(PACK, { v: 1, rides: null }).setup.rides.length, PACK.attractions.filter(a => a.pick !== false).length);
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

test('summary: a small show counted with the shows, whatever its kind in the pack', () => {
  const pk = { attractions: [{ id: 'a', kind: 'ride', noun: 'show' }, { id: 'b', kind: 'show' }, { id: 'c', kind: 'ride' }] };
  assert.equal(P.summary(pk, ['a', 'b', 'c']), '1 ride, 2 shows');
});

test('diff and summary', () => {
  assert.deepEqual(P.diff(['a', 'b'], ['b', 'c']), { added: ['c'], removed: ['a'] });
  assert.equal(P.summary(PACK, ['stardust', 'mine', 'show1', 'lunch']), '2 rides, 1 show, lunch');
  assert.equal(P.summary(PACK, ['lunch'], { place: 'mead-hall', slot: 'late' }), 'lunch at Mead Hall');
  assert.equal(P.summary(PACK, ['lunch'], { place: 'atlantic', at: 1080 }), 'dinner at Atlantic 6:00 PM');
  assert.equal(P.summary(PACK, ['mine'], { place: 'atlantic', at: 1080 }), '1 ride');
  assert.equal(P.summary(PACK, ['yoshi']), '1 ride');
  assert.equal(P.summary(PACK, []), 'nothing chosen yet');
});

test('dining pack: every place is on the map, with a known land and service type', () => {
  const ids = new Set(), lands = new Set(PACK.lands.map(l => l.id)), sv = new Set(PACK.dining.services.map(x => x.id));
  const named = new Set(MAPDATA.split('\n').map(l => l.split('|')).filter(f => f[0] === 'B' || f[0][0] === '.').map(f => f[1]));
  for (const p of PACK.dining.places) {
    assert.ok(!ids.has(p.id), 'unique ' + p.id); ids.add(p.id);
    assert.ok(lands.has(p.land), p.id + ' land'); assert.ok(sv.has(p.service), p.id + ' service');
    assert.ok(named.has(p.osm), p.id + ' is named in the map data as ' + p.osm);
    assert.ok(p.mealMin > 0 && p.typicalWait >= 0, p.id + ' estimates');
    assert.equal(typeof p.reservations, 'boolean', p.id);
    assert.ok([true, false, null].includes(p.mobileOrder), p.id);
    if (p.reservations) assert.equal(p.service, 'table', p.id + ' only table service takes reservations here');
  }
  assert.ok(PACK.mealSlots.length && PACK.mealSlots[0].id === 'lunch');
  assert.deepEqual(PACK.mealSlots[0].window, PACK.lunchWindow, 'the default slot is the planner lunch window');
});

test('food choice: normalize keeps good choices and drops bad ones', () => {
  assert.deepEqual(P.normalizeFood(PACK, null), { place: null, slot: 'lunch', at: null, ahead: true });
  assert.deepEqual(P.normalizeFood(PACK, { place: 'nope', slot: 'brunch', at: 700 }), { place: null, slot: 'lunch', at: null, ahead: true });
  // a reservation time needs a place that takes reservations
  assert.equal(P.normalizeFood(PACK, { place: 'pizza-moon', at: 700 }).at, null);
  assert.deepEqual(P.normalizeFood(PACK, { place: 'atlantic', slot: 'dinner', at: 1080.4, ahead: false }), { place: 'atlantic', slot: 'dinner', at: 1080, ahead: false });
  // old saves without food get the default
  assert.deepEqual(P.normalize(PACK, { v: 1, rides: ['lunch'] }).setup.food, P.defaultFood(PACK));
});

test('meal: default, a quick-service pick, ordering ahead and a reservation', () => {
  const base = PACK.attractions.find(a => a.kind === 'meal');
  const d = P.meal(PACK, null, base);
  assert.equal(d.custom, false); assert.equal(d.place, null); assert.equal(d.dur, base.mealMin); assert.equal(d.typ, null);
  assert.deepEqual(d.win, PACK.lunchWindow.map(P.toMin)); assert.equal(d.label, 'Lunch');
  const q = P.meal(PACK, { place: 'pizza-moon' }, base);
  assert.equal(q.custom, true); assert.equal(q.ahead, true); assert.equal(q.typ, q.place.mobileWait);
  const walkup = P.meal(PACK, { place: 'pizza-moon', ahead: false }, base);
  assert.equal(walkup.typ, walkup.place.typicalWait);
  const noApp = P.meal(PACK, { place: 'oak-star' }, base);
  assert.equal(noApp.ahead, false, 'mobile order not confirmed, so no ordering ahead');
  const dn = P.meal(PACK, { slot: 'dinner' }, base);
  assert.equal(dn.custom, true); assert.equal(dn.label, 'Dinner'); assert.deepEqual(dn.win, [1020, 1170]);
  const res = P.meal(PACK, { place: 'atlantic', at: 1110 }, base);
  assert.equal(res.at, 1110); assert.equal(res.typ, null); assert.equal(res.label, 'Dinner'); assert.equal(res.dur, res.place.mealMin);
  const groups = P.placeGroups(PACK);
  assert.deepEqual(groups.map(g => g.service.id), ['quick', 'table', 'snack', 'bar']);
  assert.deepEqual(P.placeGroups(PACK, p => p.reservations).map(g => g.places.map(p => p.id)), [['atlantic', 'blue-dragon']]);
});

test('moveByTime puts a fixed-time meal in time order', () => {
  const t = { start: 540, a: 600, l: 825, b: 870, c: 1000 };
  assert.deepEqual(P.moveByTime(['start', 'a', 'l', 'b', 'c'], t, 'l', 825), ['start', 'a', 'l', 'b', 'c']);
  assert.deepEqual(P.moveByTime(['start', 'a', 'l', 'b', 'c'], t, 'l', 1080), ['start', 'a', 'b', 'c', 'l']);
  assert.deepEqual(P.moveByTime(['start', 'a', 'l', 'b', 'c'], t, 'l', 560), ['start', 'l', 'a', 'b', 'c']);
  assert.deepEqual(P.moveByTime(['start', 'a'], t, 'l', 700), ['start', 'a']);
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

test('hours: the published schedule for the date wins, else the pack hours, labelled', () => {
  const sched = [
    { date: '2026-12-20', type: 'OPERATING', openingTime: '2026-12-20T09:00:00-05:00', closingTime: '2026-12-20T21:00:00-05:00' },
    { date: '2026-12-20', type: 'EXTRA_HOURS', openingTime: '2026-12-20T08:00:00-05:00', closingTime: '2026-12-20T09:00:00-05:00' },
    { date: '2026-12-31', type: 'OPERATING', openingTime: '2026-12-31T09:00:00-05:00', closingTime: '2027-01-01T01:00:00-05:00' },
  ];
  const h20 = P.hoursFor(PACK, '2026-12-20', sched);
  assert.deepEqual([h20.open, h20.close, h20.src, h20.early], [540, 1260, 'schedule', 480]);
  assert.equal(P.hoursFor(PACK, '2026-12-31', sched).close, 1500, 'closing after midnight');
  const posted = P.hoursFor(PACK, PACK.hours.date, null);
  assert.equal(posted.src, 'posted'); assert.equal(posted.open, P.toMin(PACK.hours.open));
  assert.equal(P.hoursFor(PACK, '2027-02-02', sched).src, 'typical', 'another date without a schedule is only an estimate');
  assert.equal(P.hoursFor(PACK, '2027-02-02', [{ date: '2027-02-02', type: 'TICKETED_EVENT', openingTime: '2027-02-02T19:00:00-05:00', closingTime: '2027-02-02T23:00:00-05:00' }]).src, 'typical', 'events are not opening hours');
});

test('extra hours: early entry from the schedule or the pack, late hours only from the schedule', () => {
  const sched = [
    { date: '2026-12-20', type: 'OPERATING', openingTime: '2026-12-20T09:00:00-05:00', closingTime: '2026-12-20T21:00:00-05:00' },
    { date: '2026-12-20', type: 'EXTRA_HOURS', openingTime: '2026-12-20T08:00:00-05:00', closingTime: '2026-12-20T09:00:00-05:00' },
    { date: '2026-12-21', type: 'OPERATING', openingTime: '2026-12-21T10:00:00-05:00', closingTime: '2026-12-21T21:00:00-05:00' },
    { date: '2026-12-21', type: 'TICKETED_EVENT', description: 'Universal Nights', openingTime: '2026-12-21T19:00:00-05:00', closingTime: '2026-12-22T00:00:00-05:00' },
  ];
  const a = P.hoursFor(PACK, '2026-12-20', sched);
  assert.deepEqual(a.extras.map(x => [x.id, x.start, x.end, x.src]), [['early', 480, 540, 'schedule']], 'early entry from the schedule; no late hours that day');
  assert.equal(a.open, 540, 'not used unless chosen');
  const b = P.hoursFor(PACK, '2026-12-20', sched, { early: true });
  assert.deepEqual([b.open, b.regOpen, b.used.length], [480, 540, 1], 'chosen: the plan starts at early entry');
  const c = P.hoursFor(PACK, '2026-12-21', sched, { early: true, late: true });
  assert.deepEqual([c.open, c.close, c.regClose], [540, 1440, 1260], 'usual early hour from the pack; the ticketed event runs to midnight');
  const late = c.extras.find(x => x.id === 'late');
  assert.equal(late.label, 'Universal Nights'); assert.equal(late.ticketed, true); assert.equal(c.extras.find(x => x.id === 'early').src, 'usual');
  const x = P.hoursFor(PACK, '2027-02-02', null, { early: true });
  assert.deepEqual([x.extras.length, x.extras[0].src, x.open, x.regOpen], [1, 'expected', 540, 600], 'after the announced dates, with no schedule yet: the usual hour, labelled not announced');
  const noEarly = [{ date: '2027-02-02', type: 'OPERATING', openingTime: '2027-02-02T09:00:00-05:00', closingTime: '2027-02-02T21:00:00-05:00' }];
  assert.equal(P.hoursFor(PACK, '2027-02-02', noEarly).extras.length, 0, 'a published schedule without early entry means none that day');
  const legacy = P.normalize(PACK, { v: 1, rides: null, arrival: 'drive', extra: { early: true, bogus: true } }).setup;
  assert.deepEqual(legacy.extra, { early: true, late: false }, 'an older save with early entry keeps it');
  assert.ok(PACK.stays.options.find(o => o.id === legacy.stay).extra.includes('early'), 'and gets a stay that has it');
  assert.deepEqual(P.defaults(PACK).extra, { early: false, late: false });
});

test('arrival time: before opening by default, or the visitor\'s own time', () => {
  assert.equal(P.arriveTime(PACK, P.defaults(PACK), 600), 600 - PACK.arrival.beforeOpenMin);
  assert.equal(P.arriveTime(PACK, { arriveAt: 750 }, 600), 750);
  assert.equal(P.normalize(PACK, { v: 1, rides: null, arrival: 'drive', arriveAt: 750 }).setup.arriveAt, 750);
  assert.equal(P.normalize(PACK, { v: 1, rides: null, arrival: 'drive', arriveAt: 'soon' }).setup.arriveAt, null);
  assert.equal(P.normalize(PACK, { v: 1, rides: null, arrival: 'drive' }).setup.arriveAt, null, 'older saves keep working');
});

test('plan start: a future day starts at opening or arrival and never uses the live clock', () => {
  const o = { today: '2026-12-09', now: 20 * 60 + 23, open: 600, close: 1320 };
  assert.deepEqual(P.planStart({ ...o, date: '2026-12-19', arrive: 540 }), { t0: 600, live: false, late: false }, 'the evening clock is ignored for a future day');
  assert.deepEqual(P.planStart({ ...o, date: '2026-12-19', arrive: 750 }), { t0: 750, live: false, late: false }, 'a later arrival starts the plan then');
  assert.deepEqual(P.planStart({ ...o, date: '2026-12-09', now: 700, arrive: 540 }), { t0: 700, live: true, late: true }, 'today: from now');
  assert.deepEqual(P.planStart({ ...o, date: '2026-12-09', now: 1290, arrive: 540 }), { t0: 1290, live: true, late: true }, 'today, late in the evening: still from now, never in the past');
  assert.deepEqual(P.planStart({ ...o, date: '2026-12-09', now: 560, arrive: 750 }), { t0: 750, live: true, late: false }, 'today, before a late arrival: from the arrival');
});

test('own stops: ride again, any mapped place, kept valid', () => {
  let a = P.setRideTimes([], 'stardust', 3);
  assert.deepEqual(a.map(x => x.id), ['again:stardust:2', 'again:stardust:3']);
  assert.equal(P.rideTimes(a, 'stardust'), 3);
  assert.equal(P.rideTimes(a, 'mine'), 1);
  assert.equal(P.setRideTimes(a, 'stardust', 9).length, P.MAX_RIDES - 1, 'capped');
  assert.deepEqual(P.setRideTimes(a, 'stardust', 1), [], 'back to once');
  // rides already done never count against the next ones (Sergiy 2026-12-19)
  assert.deepEqual(P.rideCap({}, 'stardust'), { low: 1, cap: 4 }, 'nothing done: up to 4 rides');
  assert.deepEqual(P.rideCap({ stardust: 600 }, 'stardust'), { low: 1, cap: 4 }, 'first ride done: still 3 more');
  assert.deepEqual(P.rideCap({ stardust: 600, 'again:stardust:2': 650, 'again:stardust:4': 700, 'again:mine:6': 1 }, 'stardust'), { low: 4, cap: 7 }, 'ride 4 done: up to 7, rides up to 4 stay');
  assert.equal(P.rideCap({ 'again:stardust:8': 1 }, 'stardust').cap, P.MAX_RIDES, 'never past MAX_RIDES');
  const sb = P.placeStop(PACK, { n: 'Starbucks', k: 'Food', xy: [379.6, 538.2] });
  assert.equal(sb.dining, 'starbucks');
  assert.equal(sb.min, PACK.dining.places.find(p => p.id === 'starbucks').mealMin);
  assert.match(sb.id, /^place:starbucks@380,538$/);
  const sb2 = P.placeStop(PACK, { n: 'Starbucks by The Oak & Star Tavern', base: 'Starbucks', k: 'Food', xy: [379.6, 538.2] });
  assert.equal(sb2.id, sb.id, 'a told-apart label keeps the same id'); assert.equal(sb2.dining, 'starbucks'); assert.equal(sb2.name, 'Starbucks by The Oak & Star Tavern');
  const shop = P.placeStop(PACK, { n: 'Mario Motors', k: 'Shop', xy: [437, 698] });
  assert.equal(shop.min, 15); assert.equal(shop.dining, undefined);
  a = P.addStop(a, sb); a = P.addStop(a, sb); a = P.addStop(a, shop);
  assert.equal(a.length, 4, 'no duplicates');
  assert.deepEqual(P.removeStop(a, sb.id).map(x => x.id), ['again:stardust:2', 'again:stardust:3', shop.id]);
  // saved lists are checked against the pack
  const bad = [sb, { id: 'again:show1:2', again: 'show1' }, { id: 'again:nope:2', again: 'nope' }, { id: 'again:mine:9', again: 'mine' }, { id: 'place:x', name: '', xy: [1, 2] }, { id: 'place:y', name: 'Y', xy: [1, NaN] }, sb, { id: 'again:mine:2', again: 'mine' }];
  assert.deepEqual(P.normalizeAdds(PACK, bad).map(x => x.id), [sb.id, 'again:mine:2']);
  assert.deepEqual(P.normalize(PACK, { v: 1, rides: ['mine'], adds: [shop] }).setup.adds, [shop]);
  assert.equal(P.summary(PACK, ['stardust', 'lunch'], null, P.addStop(P.setRideTimes([], 'stardust', 2), sb)), '2 rides, lunch, Starbucks');
  assert.equal(P.summary(PACK, ['mine'], null, P.setRideTimes([], 'stardust', 2)), '1 ride', 'a repeat of a ride left out does not count');
});

test('insertCheapest puts a stop where it adds the least walking', () => {
  const pos = { s: 0, a: 10, b: 20, c: 30, x: 21 };
  const d = (p, q) => Math.abs(pos[p] - pos[q]);
  assert.deepEqual(P.insertCheapest(['s', 'a', 'b', 'c'], 'x', d), ['s', 'a', 'b', 'x', 'c']);
  assert.deepEqual(P.insertCheapest(['s', 'a', 'b', 'c'], 'x', d, 4), ['s', 'a', 'b', 'c', 'x'], 'not before min');
  assert.deepEqual(P.insertCheapest(['s'], 'x', d), ['s', 'x']);
});

test('seasonFor: the seasonal event on a date', () => {
  assert.equal(P.seasonFor(PACK, '2026-12-19').style, 'winter');
  assert.equal(P.seasonFor(PACK, '2027-01-03').id, 'holidays-2026', 'last day included');
  assert.equal(P.seasonFor(PACK, '2027-01-04'), null);
  assert.equal(P.seasonFor(PACK, '2026-11-13'), null);
  assert.equal(P.seasonFor(PACK, 'soon'), null);
  assert.equal(P.seasonFor({}, '2026-12-19'), null);
});

test('insertStop: pin a place between two stops, keep the order when adding and removing', () => {
  const sb = { id: 'place:starbucks@1,1', name: 'Starbucks', kind: 'Food', xy: [1, 1], min: 20 };
  const shop = { id: 'place:shop@2,2', name: 'Shop', kind: 'Shop', xy: [2, 2], min: 15 };
  let a = P.insertStop([], sb, 'ride-a');
  assert.deepEqual(a.map(x => [x.id, x.after]), [[sb.id, 'ride-a']]);
  a = P.insertStop(a, shop, 'ride-a');
  assert.deepEqual(a.map(x => [x.id, x.after]), [[sb.id, shop.id], [shop.id, 'ride-a']]);
  const b = P.removeStop(a, shop.id);
  assert.deepEqual(b.map(x => [x.id, x.after]), [[sb.id, 'ride-a']]);
  const c = P.removeStop(b, sb.id);
  assert.equal(c.length, 0);
  const d = P.insertStop(a, sb, 'ride-b');
  assert.deepEqual(d.map(x => [x.id, x.after]), [[shop.id, 'ride-a'], [sb.id, 'ride-b']]);
  const pack = { attractions: [], dining: { places: [] } };
  assert.equal(P.normalizeAdds(pack, d)[1].after, 'ride-b');
});

test('access needs leave out rides that clash, and survive a save', () => {
  const chair = P.presetIds(PACK, 'all', null, ['chair']);
  assert.ok(!chair.includes('stardust'), 'a transfer ride is left out for a wheelchair');
  assert.ok(chair.includes('yoshi') && chair.includes('fyre'), 'rides you can stay in the wheelchair on stay');
  assert.ok(chair.includes('carousel'), 'unclear rides stay in (the app tells you to ask)');
  const calm = P.presetIds(PACK, 'all', null, ['calm']);
  for (const id of ['stardust', 'ministry', 'werewolf', 'mine', 'mario']) assert.ok(!calm.includes(id), id + ' has drops or spins');
  assert.ok(calm.includes('yoshi') && calm.includes('carousel'));
  assert.ok(!P.presetIds(PACK, 'all', null, ['quiet']).includes('cirque'), 'loud shows are left out');
  assert.ok(!P.presetIds(PACK, 'all', null, ['dry']).includes('fyre'));
  assert.equal(P.unmet(PACK, PACK.attractions.find(a => a.id === 'stardust'), ['chair']).id, 'chair');
  assert.equal(P.unmet(PACK, PACK.attractions.find(a => a.id === 'stardust'), []), null);
  assert.equal(P.canDo(PACK, PACK.attractions.find(a => a.id === 'yoshi'), 0, []), false, 'height still counts');
  assert.deepEqual(P.normalize(PACK, { v: 1, rides: null, needs: ['chair', 'bogus', 'chair'] }).setup.needs, ['chair']);
  assert.deepEqual(P.defaults(PACK).needs, []);
  assert.equal(P.matchPreset(PACK, chair, null, ['chair']), 'all');
});

test('a restaurant saved as an extra stop becomes the meal when the meal has no place', () => {
  const meal = PACK.attractions.find(a => a.kind === 'meal').id;
  const adds = [{ id: 'place:pizza-moon@1,2', name: 'Pizza Moon', kind: 'Food', xy: [1, 2], min: 30, dining: 'pizza-moon' },
    { id: 'place:shop@3,4', name: 'Shop', kind: 'Shop', xy: [3, 4], min: 10, after: 'place:pizza-moon@1,2' }];
  const s = P.normalize(PACK, { v: 1, rides: PACK.attractions.map(a => a.id).filter(id => id !== meal), adds }).setup;
  assert.equal(s.food.place, 'pizza-moon');
  assert.ok(s.rides.includes(meal), 'the meal is switched on');
  assert.deepEqual(s.adds.map(x => x.id), ['place:shop@3,4'], 'the restaurant leaves the extra stops');
  assert.equal(s.adds[0].after, undefined, 'a stop pinned after it is not left pointing at it');
  const kept = P.normalize(PACK, { v: 1, rides: null, adds, food: { place: 'comet-dogs', slot: 'lunch' } }).setup;
  assert.equal(kept.food.place, 'comet-dogs', 'a chosen meal place is kept');
  assert.equal(kept.adds.length, 2);
  const coffee = [{ id: 'place:starbucks@1,2', name: 'Starbucks', kind: 'Food', xy: [1, 2], min: 20, dining: 'starbucks' }];
  const c = P.normalize(PACK, { v: 1, rides: null, adds: coffee }).setup;
  assert.equal(c.food.place, null, 'a coffee stop is not a meal');
  assert.equal(c.adds.length, 1);
  assert.equal(P.isMeal(P.place(PACK, 'star-sui-bao')), false, 'snack carts are not meals');
  assert.equal(P.isMeal(P.place(PACK, 'atlantic')), true);
});

test('where you stay decides early entry and suggests how you arrive', () => {
  assert.equal(P.defaults(PACK).stay, PACK.stays.default);
  assert.equal(P.stayOf(PACK, PACK.stays.default).extra, undefined, 'the default stay (somewhere else) gets no early entry');
  for (const o of PACK.stays.options) {
    assert.ok(o.label && o.hint, o.id + ' has a label and hint');
    for (const id of o.extra || []) assert.ok(PACK.extraHours.some(x => x.id === id), o.id + ': ' + id + ' is an extra-hours id');
    if (o.arrival) assert.ok(PACK.arrival.modes.some(m => m.id === o.arrival), o.id + ': arrival mode exists');
  }
  // picking a hotel that has it switches early entry on; leaving it switches it off; late hours stay the visitor's
  assert.deepEqual(P.stayExtra(PACK, 'helios', { early: false, late: true }, true), { early: true, late: true });
  assert.deepEqual(P.stayExtra(PACK, 'elsewhere', { early: true, late: true }, true), { early: false, late: true });
  assert.deepEqual(P.stayExtra(PACK, 'universal', { early: false }, false), { early: false, late: false }, 'a guest may skip early entry');
  assert.deepEqual(P.normalize(PACK, { v: 1, rides: null, arrival: 'drive', stay: 'elsewhere', extra: { early: true } }).setup.extra.early, false, 'not staying at a qualifying hotel: no early entry');
  // arrival goes with the stay
  assert.equal(P.stayArrival(PACK, 'helios', 'drive'), 'helios', 'Helios Grand: the hotel entrance');
  assert.equal(P.stayArrival(PACK, 'elsewhere', 'helios'), PACK.arrival.default, "leaving Helios Grand drops its private entrance");
  assert.equal(P.stayArrival(PACK, 'partner', 'rideshare'), 'rideshare', 'no suggestion keeps the choice');
  assert.equal(P.arrivalStay(PACK, 'helios', 'elsewhere'), 'helios', 'the hotel entrance means a Helios Grand guest');
  assert.equal(P.arrivalStay(PACK, 'drive', 'helios', 'shuttle'), 'helios', 'another arrival keeps the stay');
  assert.equal(P.arrivalStay(PACK, 'drive', 'helios', 'helios'), PACK.stays.default, 'leaving the hotel entrance undoes it');
  assert.equal(P.arrivalStay(PACK, 'walk', 'universal', 'drive'), 'universal');
  assert.equal(P.normalizeStay(PACK, 'bogus', 'helios', null), 'helios');
  assert.equal(P.normalizeStay(PACK, undefined, 'drive', null), PACK.stays.default);
  // the plan window moves with it
  const sched = [{ date: '2026-12-20', type: 'OPERATING', openingTime: '2026-12-20T10:00:00-05:00', closingTime: '2026-12-20T22:00:00-05:00' },
    { date: '2026-12-20', type: 'EXTRA_HOURS', openingTime: '2026-12-20T09:00:00-05:00', closingTime: '2026-12-20T10:00:00-05:00' }];
  assert.equal(P.hoursFor(PACK, '2026-12-20', sched, P.stayExtra(PACK, 'helios', {}, true)).open, 540);
  assert.equal(P.hoursFor(PACK, '2026-12-20', sched, P.stayExtra(PACK, 'elsewhere', {}, true)).open, 600);
});

test('locks: lock where it is, unlock, re-lock after a move by hand, and clean what is saved', () => {
  const order = ['a', 'b', 'c', 'd'];
  let L = P.lockStop({}, 'c', order);
  assert.deepEqual(L, { c: ['a', 'b'] }); assert.ok(P.isLocked(L, 'c')); assert.ok(!P.isLocked(L, 'a'));
  L = P.lockStop(L, 'a', order); assert.deepEqual(L, { c: ['a', 'b'], a: [] });
  // d moved to the front by hand: the locked stops stay where the new order puts them
  assert.deepEqual(P.relock(L, ['d', 'a', 'b', 'c']), { c: ['d', 'a', 'b'], a: ['d'] });
  assert.deepEqual(P.unlockStop(L, 'c'), { a: [] });
  assert.deepEqual(P.normalizeLocks({ x: ['y', 'x', 'y', 3], bad: 'no', '': [] }), { x: ['y'] });
  assert.deepEqual(P.normalizeLocks(null), {}); assert.deepEqual(P.normalizeLocks(['a']), {});
  assert.deepEqual(P.normalize(PACK, { v: 1, rides: ['mine'], locks: { mine: [] } }).setup.locks, { mine: [] });
});

test('a copied visit leaves the old day\'s hand-set order behind', () => {
  const old = { v: 1, rides: ['a', 'b', 'lunch'], keep: ['lunch', 'a', 'b'], locks: { a: ['lunch'] }, food: { place: 'x' }, adds: [{ id: 'again:a:2', again: 'a' }] };
  const c = P.copySetup(old);
  assert.deepEqual(c, { v: 1, rides: ['a', 'b', 'lunch'], food: { place: 'x' }, adds: [{ id: 'again:a:2', again: 'a' }] });
  assert.deepEqual(old.keep, ['lunch', 'a', 'b'], 'the old visit is not changed');
  // the same order as then: only the order the stops were done in, as locks
  const s = P.copySetup(old, ['b', 'a']);
  assert.deepEqual(s.locks, { b: [], a: ['b'] });
  assert.equal(s.keep, undefined);
  assert.equal(P.copySetup(null), null);
});

test('an order an earlier version copied from a past visit is found, the visitor\'s own is not', () => {
  const past = [['x', 'y'], ['lunch', 'a', 'b', 'c']];
  assert.equal(P.copiedOrder(['lunch', 'a', 'b', 'c'], past), true);
  assert.equal(P.copiedOrder(['lunch', 'a', 'c'], past), true, 'a stop taken out since');
  assert.equal(P.copiedOrder(['a', 'lunch', 'b', 'c'], past), false, 'arranged again by hand');
  assert.equal(P.copiedOrder(['lunch', 'a', 'b', 'c', 'd'], past), false);
  assert.equal(P.copiedOrder(['a'], past), false, 'one stop says nothing about an order');
  assert.equal(P.copiedOrder([], past), false);
  assert.equal(P.copiedOrder(['lunch', 'a'], []), false);
});

test('Animal Kingdom pack: default picks, presets, passes, posted hours and extra hours', () => {
  const AK = JSON.parse(readFileSync(new URL('../parks/animal-kingdom/park.json', import.meta.url)));
  AK.attractions = JSON.parse(readFileSync(new URL('../parks/animal-kingdom/attractions.json', import.meta.url))).attractions;
  AK.dining = JSON.parse(readFileSync(new URL('../parks/animal-kingdom/dining.json', import.meta.url)));
  const d = P.defaults(AK); assert.ok(d.rides.includes('fop') && !d.rides.includes('outpost')); assert.deepEqual(d.pass, { on: [], at: {} });
  assert.equal(P.matchPreset(AK, d.rides, null, []), 'top');
  assert.equal(P.presetIds(AK, 'all', null, []).length, AK.attractions.length);
  assert.ok(P.presetIds(AK, 'animals', null, []).every(id => ['safari', 'gorilla', 'maharajah', 'train', 'feathered', 'ditrails', 'lunch'].includes(id)));
  assert.match(P.summary(AK, ['fop', 'gorilla', 'maharajah', 'nemo'], null, []), /^1 ride, 1 show, 2 trails$/);
  const h = P.hoursFor(AK, '2026-12-30', null, { early: true, late: true });
  assert.equal(h.src, 'posted'); assert.equal(h.open, 450); assert.equal(h.regOpen, 480); assert.equal(h.regClose, 1200); assert.equal(h.close, 1320);
  assert.equal(P.hoursFor(AK, '2026-12-31', null, { early: true, late: true }).close, 1200);
  assert.equal(P.hoursFor(AK, '2027-05-05', null, null).src, 'typical');
  const e = h.used.find(x => x.when === 'morning'), by = id => AK.attractions.find(a => a.id === id);
  assert.ok(P.inExtra(e, by('everest'))); assert.ok(!P.inExtra(e, by('safari')));
  const r = P.normalize(AK, { v: 1, rides: ['fop'], arrival: 'bus', pass: { on: ['single'], at: { fop: 600 } } }).setup; assert.deepEqual(r.pass, { on: ['single'], at: { fop: 600 } });
});

test('attractions that do not run all day, and shows after dark', () => {
  assert.deepEqual(P.runs({ hours: { from: '9:00 AM', until: 'sunset+90' } }, 1050), { from: 540, until: 1140 });
  assert.deepEqual(P.runs({}, 1050), { from: null, until: null });
  assert.deepEqual(P.usualTimes({ times: ['10:00 AM', '1:00 PM'] }, {}), [600, 780]); assert.equal(P.usualTimes({}, {}), null);
  const f = { times: ['9:00 PM'], timesOn: [{ to: '2026-12-31', times: ['6:30 PM', 'close'] }, { from: '2027-01-05', to: '2027-01-05', times: ['8:00 PM'] }] };
  assert.deepEqual(P.usualTimes(f, { date: '2026-12-30', close: 1380 }), [1110, 1380]); assert.deepEqual(P.usualTimes(f, { date: '2027-01-05' }), [1200]); assert.deepEqual(P.usualTimes(f, { date: '2027-01-06' }), [1260]);
  assert.deepEqual(P.usualTimes({ dark: { after: 30, every: 10 } }, { sunset: 1052, close: 1120 }), [1090, 1100, 1110]);
});

test('extra hours listed as named events: only their own name counts, another event is left alone', () => {
  const pk = { hours: { open: '8:00 AM', close: '8:00 PM' }, extraHours: [{ id: 'early', match: 'Early Entry', when: 'morning', label: 'Early entry', minutes: 30, until: '2027-12-31' }, { id: 'late', match: 'Extended Evening', when: 'evening', label: 'Evening hours', dates: { '2026-12-22': 120 } }] };
  const e = (type, a, b, description) => ({ date: '2026-12-22', type, openingTime: `2026-12-22T${a}:00-05:00`, closingTime: `2026-12-22T${b}:00-05:00`, description });
  const day = [e('TICKETED_EVENT', '07:30', '08:00', 'Early Entry'), e('OPERATING', '08:00', '20:00'), e('TICKETED_EVENT', '20:30', '23:30', 'Special Ticketed Event')], on = { early: true, late: true };
  let h = P.hoursFor(pk, '2026-12-22', day, on); assert.deepEqual([h.open, h.close, h.extras.length, h.extras[0].src, h.extras[0].ticketed], [450, 1200, 1, 'schedule', false]);
  h = P.hoursFor(pk, '2026-12-22', day.concat(e('TICKETED_EVENT', '20:00', '22:00', 'Extended Evening')), on); assert.deepEqual([h.close, h.used[1].label, h.used[1].ticketed], [1320, 'Evening hours', false]);
  h = P.hoursFor(pk, '2026-12-22', [], on); assert.equal(h.close, 1320);
});

test('the group goes along to a park with other height steps and needs, and nothing is lost', () => {
  const A = { riderHeights: [{ in: null }, { in: 40 }, { in: 34 }, { in: 0 }], needs: [{ id: 'chair' }, { id: 'dry' }] };
  const B = { riderHeights: [{ in: null }, { in: 38 }, { in: 0 }], needs: [{ id: 'dry' }] };
  const g = P.groupNext(A, null, { riderIn: 40, needs: ['chair', 'dry'] });
  assert.deepEqual(g, { riderIn: 40, needs: ['chair', 'dry'] });
  assert.deepEqual(P.groupFor(B, g), { riderIn: 38, needs: ['dry'] }, 'the lower step, never a taller one');
  assert.deepEqual(P.groupFor(A, { riderIn: 38 }), { riderIn: 34, needs: [] });
  assert.deepEqual(P.groupNext(B, g, { riderIn: 38, needs: ['dry'] }), g, 'saving an untouched setup in B keeps the exact answer');
  assert.deepEqual(P.groupNext(B, g, { riderIn: null, needs: [] }), { riderIn: null, needs: ['chair'] }, 'a change in B counts, for what B asks about');
  assert.deepEqual(P.groupFor(A, null), { riderIn: null, needs: [] });
});

test('a ride moves on the map only while its park and the ride itself are open', () => {
  const pk = { extraHours: [{ id: 'early', when: 'morning', label: 'Early entry', minutes: 30, until: '2027-12-31', rides: ['a'] }], hours: { open: '9:00 AM', close: '9:00 PM' } };
  const h = P.hoursFor(pk, '2026-12-26', null), a = { id: 'a' }, b = { id: 'b' }, on = (t, o) => P.running(Object.assign({ days: [{ h, t }] }, o));
  assert.deepEqual([300, 539, 540, 800, 1259, 1260, 1400].map(t => on(t, { ride: b })), [false, false, true, true, true, false, false], 'park hours');
  assert.deepEqual([505, 510, 530].map(t => on(t, { ride: a })), [false, true, true], 'early entry, for the rides it opens');
  assert.equal(on(530, { ride: b }), false); assert.equal(on(530, {}), true, 'a boat or a cable car that is no ride follows the park');
  for (const s of ['DOWN', 'CLOSED', 'REFURBISHMENT']) assert.equal(on(800, { ride: a, status: s }), false, s);
  assert.equal(on(800, { ride: a, status: 'OPERATING' }), true);
  assert.equal(on(1300, { ride: a, status: 'OPERATING' }), false, 'a feed that still says open after the park closed');
  const own = { from: 600, until: 990 }; assert.deepEqual([590, 600, 989, 990].map(t => P.running({ days: [{ h, t, own }], ride: b })), [false, true, true, false], 'a ride with its own hours');
});
test('a park open past midnight keeps its rides moving until it closes', () => {
  const e = { date: '2026-12-31', type: 'OPERATING', openingTime: '2026-12-31T09:00:00-05:00', closingTime: '2027-01-01T01:00:00-05:00' }, pk = { hours: { open: '9:00 AM', close: '9:00 PM' } };
  const days = t => [{ h: P.hoursFor(pk, '2027-01-01', [e]), t }, { h: P.hoursFor(pk, '2026-12-31', [e]), t: t + 1440 }];
  assert.deepEqual([30, 59, 60, 300].map(t => P.running({ days: days(t), ride: { id: 'a' } })), [true, true, false, false]);
});

test('hours in several parts: the part that counts now', () => {
  const a = { hours: [{ from: '9:00 AM', until: '9:30 AM' }, { from: '7:00 PM', until: '8:45 PM' }] }, m = { from: 540, until: 570 }, e = { from: 1140, until: 1245 };
  assert.deepEqual(P.runs(a, null), e, 'planning ahead: the longest');
  assert.deepEqual(P.runs(a, null, 480), e, 'before both: the longest still ahead');
  assert.deepEqual(P.runs(a, null, 545), m, 'inside the first'); assert.deepEqual(P.runs(a, null, 560), e, 'too late for the first');
  assert.deepEqual(P.runs(a, null, 800), e); assert.deepEqual(P.runs(a, null, 1300), e, 'over for today');
  assert.equal(P.openPart([], 600), null);
});

test('an attraction that is closed on known dates', () => {
  const a = { id: 'x', closedDates: [{ from: '2027-01-05', to: '2027-01-07', note: 'Refurbishment' }, { from: '2027-03-01' }] };
  assert.equal(P.shutOn(a, '2027-01-04'), null); assert.equal(P.shutOn(a, '2027-01-05').note, 'Refurbishment'); assert.equal(P.shutOn(a, '2027-01-07').to, '2027-01-07');
  assert.equal(P.shutOn(a, '2027-01-08'), null); assert.ok(P.shutOn(a, '2027-06-01'), 'no end known'); assert.equal(P.shutOn({ id: 'y' }, '2027-01-05'), null); assert.equal(P.shutOn(undefined, '2027-01-05'), null);
});

test('an evening show is off the day when the park closes long before it', () => {
  const a = { id: 'x', kind: 'show', times: ['9:00 PM'], timesOn: [{ from: '2027-02-01', to: '2027-02-02', times: ['6:30 PM', '9:00 PM'] }] }, h = (c, src) => ({ regClose: c, src: src || 'posted' });
  assert.equal(P.shutOn(a, '2027-01-20', h(1260)), null); assert.equal(P.shutOn(a, '2027-01-20', h(1200)), null, 'starts at the end of the day');
  assert.equal(P.shutOn(a, '2027-01-20', h(1140)).hide, true); assert.equal(P.shutOn(a, '2027-01-20', h(1140, 'typical')), null, 'the hours are only a guess');
  assert.equal(P.shutOn(a, '2027-02-01', h(1140)), null, 'an earlier start that day'); assert.equal(P.shutOn({ id: 'r', kind: 'ride' }, '2027-01-20', h(600)), null);
});

test('fireworks and seasonal shows of every park are on the list only on dates they run', () => {
  const root = new URL('../parks/', import.meta.url), read = p => { const k = JSON.parse(readFileSync(new URL(p + '/park.json', root))); k.attractions = JSON.parse(readFileSync(new URL(p + '/attractions.json', root))).attractions; return k; };
  const on = (p, d) => { const k = read(p), h = P.hoursFor(k, d, null); return k.attractions.filter(a => ['firework', 'parade'].includes(a.icon) && !P.shutOn(a, d, h)).map(a => a.id).sort(); };
  const MK = 'magic-kingdom', US = 'universal-studios-florida', EP = 'epcot', HS = 'hollywood-studios';
  assert.deepEqual(on(MK, '2026-12-28'), ['starlight', 'xmasfire', 'xmasparade']);
  assert.deepEqual(on(MK, '2026-12-31'), ['parade', 'skyfire', 'starlight']);
  for (const d of ['2027-01-01', '2027-01-20', '2027-02-20', '2027-06-01']) assert.deepEqual(on(MK, d), ['fireworks', 'parade', 'starlight'], d);
  assert.deepEqual(on(MK, '2027-01-26'), ['parade'], 'the park closes at 4:30 PM');
  assert.deepEqual(on(US, '2027-01-03'), ['cinesational', 'parade']); assert.deepEqual(on(US, '2027-01-04'), []); assert.deepEqual(on(US, '2027-03-15'), []);
  const IOA = read('islands-of-adventure'), some = d => IOA.attractions.filter(a => !P.shutOn(a, d, P.hoursFor(IOA, d, null))).map(a => a.id), season = ['grinch', 'grinchmas', 'castleshow', 'newyear'];
  assert.deepEqual(season.filter(x => some('2026-12-28').includes(x)), ['grinch', 'grinchmas', 'castleshow']); assert.ok(some('2026-12-31').includes('newyear'));
  for (const d of ['2027-01-04', '2027-01-20', '2027-03-15']) assert.deepEqual(season.filter(x => some(d).includes(x)), [], d);
  assert.deepEqual(on(EP, '2026-12-31'), ['luminous', 'newyear']); assert.deepEqual(on(EP, '2026-12-30'), ['luminous']); assert.deepEqual(on(EP, '2027-01-01'), ['luminous']);
  assert.deepEqual(on(HS, '2026-12-31'), ['fantasmic', 'newyear', 'wonderful']); assert.deepEqual(on(HS, '2027-01-02'), ['fantasmic', 'wonderful']); assert.deepEqual(on(HS, '2027-01-03'), ['fantasmic'], 'closes at 7 PM');
  for (const d of ['2026-12-28', '2027-01-20']) assert.deepEqual(on('epic-universe', d), ['goodnight']);
  const USH = 'universal-studios-hollywood', ca = d => { const k = read(USH), h = P.hoursFor(k, d, null); return k.attractions.filter(a => a.kind !== 'meal' && !P.shutOn(a, d, h)).map(a => a.id); }, xmas = ['grinch', 'frogchoir', 'castleshow', 'treelight'];
  assert.deepEqual(xmas.filter(x => ca('2027-01-02').includes(x)), xmas); assert.deepEqual(xmas.filter(x => ca('2027-01-04').includes(x)), []); assert.ok(!ca('2027-01-12').includes('sillyfun') && ca('2027-04-14').includes('sillyfun'));
  const DL = d => { const k = read('disneyland'), h = P.hoursFor(k, d, null); return k.attractions.filter(a => a.kind !== 'meal' && !P.shutOn(a, d, h)).map(a => a.id); }, some2 = ['believe', 'xmasparade', 'treelight', 'remember', 'magicparade', 'fantasmic'], at = d => some2.filter(x => DL(d).includes(x));
  assert.deepEqual(at('2027-01-02'), ['believe', 'xmasparade', 'treelight', 'fantasmic']); assert.deepEqual(at('2027-01-12'), ['fantasmic']); assert.deepEqual(at('2027-02-20'), ['remember', 'fantasmic']); assert.deepEqual(at('2027-06-15'), ['remember', 'magicparade', 'fantasmic']);
  assert.ok(!DL('2027-01-12').includes('mansion') && DL('2027-01-22').includes('mansion') && !DL('2027-02-10').includes('matterhorn') && DL('2027-02-07').includes('matterhorn') && !DL('2027-01-30').includes('smallworld'));
  const CA = d => { const k = read('disney-california-adventure'), h = P.hoursFor(k, d, null); return k.attractions.filter(a => a.kind !== 'meal' && !P.shutOn(a, d, h)).map(a => a.id); }, lagoon = d => ['seasonlight', 'worldofcolor', 'treelight'].filter(x => CA(d).includes(x));
  assert.deepEqual(lagoon('2027-01-02'), ['seasonlight', 'treelight']); assert.deepEqual(lagoon('2027-01-12'), []); assert.deepEqual(lagoon('2027-02-20'), ['worldofcolor']); assert.ok(CA('2027-01-02').includes('grizzly') && !CA('2027-01-12').includes('grizzly'));
});

test('every park: its Starbucks is marked, listed with the brand and found by it', async () => {
  const { readdirSync } = await import('node:fs');
  const parks = readdirSync(new URL('../parks/', import.meta.url), { withFileTypes: true }).filter(d => d.isDirectory()).map(d => d.name);
  for (const id of parks) {
    const pack = { dining: JSON.parse(readFileSync(new URL(`../parks/${id}/dining.json`, import.meta.url), 'utf8')) };
    const p = pack.dining.places.find(x => x.brand === 'Starbucks');
    if (['volcano-bay', 'blizzard-beach', 'typhoon-lagoon'].includes(id)) { assert.equal(p, undefined); continue; }   // the water parks have none
    assert.ok(p, id);
    const f = P.foodInfo(pack, p.osm);
    assert.equal(f.name, p.name, id); assert.match(f.name, /Starbucks/, id); assert.equal(f.brand, 'Starbucks'); assert.match(f.words, /coffee/i, id);
    // the stop is still the same place: saved days keep their ids
    const s = P.placeStop(pack, { n: f.name, base: p.osm, k: 'Food', xy: [1, 2] });
    assert.equal(s.id, P.placeStop(pack, { n: p.osm, k: 'Food', xy: [1, 2] }).id); assert.equal(s.dining, p.id);
  }
  assert.equal(P.foodInfo({ dining: { places: [] } }, 'Nowhere'), null);
});

test('a park that is shut for a while: said for those dates only, and a published schedule wins', () => {
  const VB = JSON.parse(readFileSync(new URL('../parks/volcano-bay/park.json', import.meta.url), 'utf8')), c = VB.hours.closed[0], on = d => P.hoursFor(VB, d, null);
  assert.equal(on(c.from).closed.label, c.label); assert.ok(on(c.to).closed); assert.equal(on('2027-04-01').closed, null); assert.equal(on('2026-10-25').closed, null);
  assert.match(c.note, /April 1, 2027/); assert.deepEqual(on(c.to).extras, []); assert.equal(on(c.to).open, 600);   // usual hours, for a trial plan
  const early = [{ date: '2027-03-20', type: 'OPERATING', openingTime: '2027-03-20T10:00:00-04:00', closingTime: '2027-03-20T17:00:00-04:00' }];
  assert.equal(P.hoursFor(VB, '2027-03-20', early).closed, null); assert.equal(P.parkClosed(VB, '2027-03-21', early), c); assert.equal(P.parkClosed({ hours: {} }, '2027-03-21'), null);
  assert.equal(P.running({ ride: 'maku', days: [{ h: on(c.to), t: 720 }] }), false); assert.equal(P.running({ ride: 'maku', days: [{ h: on('2027-04-01'), t: 720 }] }), true);
});

test('a closure at short notice (firm) beats a schedule that still lists opening hours', () => {
  const pack = { hours: { open: '10:00 AM', close: '5:00 PM', closed: [{ from: '2027-01-01', to: '2027-01-31', label: 'Season' }, { from: '2027-01-05', to: '2027-01-06', label: 'Cold', firm: true }] } };
  const list = ['2027-01-04', '2027-01-05'].map(date => ({ date, type: 'OPERATING', openingTime: date + 'T10:00:00-05:00', closingTime: date + 'T17:00:00-05:00' }));
  assert.equal(P.parkClosed(pack, '2027-01-04', list), null); assert.equal(P.parkClosed(pack, '2027-01-05', list).label, 'Cold');
  assert.equal(P.parkClosed(pack, '2027-01-06').label, 'Cold'); assert.equal(P.parkClosed(pack, '2027-01-07').label, 'Season');
  const BB = JSON.parse(readFileSync(new URL('../parks/blizzard-beach/park.json', import.meta.url), 'utf8'));
  for (const c of BB.hours.closed) { assert.ok(c.label && c.note); assert.equal(P.hoursFor(BB, c.from, null).closed.label, c.label); assert.equal(P.hoursFor(BB, c.to, null).closed.label, c.label); }
  assert.equal(P.hoursFor(BB, '2027-01-12', null).closed, null);
});
