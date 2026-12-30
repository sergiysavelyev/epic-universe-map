// Park hopping core (src/core/hops.js) with the real links in parks/links.json.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const H = require('../src/core/hops.js'), I = require('../src/core/icons.js');
const read = f => JSON.parse(readFileSync(new URL('../parks/' + f, import.meta.url), 'utf8'));
const data = Object.assign(read('links.json'), read('links-lines.json'));
const parks = readdirSync(new URL('../parks/', import.meta.url)).filter(p => existsSync(new URL(`../parks/${p}/park.json`, import.meta.url)));
const EP = 'epcot', HS = 'hollywood-studios', AK = 'animal-kingdom', EU = 'epic-universe', US = 'universal-studios-florida', MK = 'magic-kingdom', IOA = 'islands-of-adventure', VB = 'volcano-bay', D = '2026-12-30';
const hours = p => ({ [EP]: { open: 540, close: 1260 }, [HS]: { open: 540, close: 1260 }, [AK]: { open: 480, close: 1080 }, [MK]: { open: 540, close: 1380 }, [EU]: { open: 600, close: 1320 }, [US]: { open: 540, close: 1320 }, [IOA]: { open: 540, close: 1260 }, [VB]: { open: 600, close: 1080 } }[p]);
const day = (ps, saved, x) => H.day(Object.assign({ data, saved, date: D, parks: ps, hours, names: { [EP]: 'EPCOT', [HS]: 'Hollywood Studios' } }, x));

test('links name real parks of one group and area, real arrival modes and drawn icons', () => {
  for (const l of data.links) {
    const pk = l.parks.map(p => read(p + '/park.json')); assert.equal(pk[0].group, pk[1].group); assert.ok(data.groups[pk[0].group].ticket);
    for (const o of l.options) { assert.ok(I.NAMES.includes(o.icon), o.icon); o.modes.forEach((m, i) => assert.ok(pk[i].arrival.modes.some(x => x.id === m), `${pk[i].id} ${m}`)); assert.ok(o.min[0] < o.min[1]); }
  }
  const by = {}; for (const p of parks) { const { group, area } = read(p + '/park.json'); (by[group + area] = by[group + area] || []).push(p); }
  for (const g of Object.values(by)) for (const a of g) for (const b of g) if (a !== b) assert.ok(H.linkOf(data, a, b), a + ' ' + b);
  assert.equal(H.linkOf(data, EP, EU), null);
});
test('options turn around for the way back', () => {
  const o = H.options(data, EP, HS, D, { [EP]: 'EPCOT', [HS]: 'Studios' }), b = H.options(data, HS, EP, D, { [EP]: 'EPCOT', [HS]: 'Studios' });
  assert.equal(o[0].id, 'skyliner'); assert.equal(o[0].steps[0], 'Board at EPCOT'); assert.equal(b[0].steps[0], 'Board at Studios');
  assert.deepEqual(o[0].line[0], b[0].line[b[0].line.length - 1]); assert.equal(o[0].mins, 25);
  const u = H.options(data, US, EU, D)[0]; assert.match(u.steps[0], /CityWalk/);
  for (const x of o.concat(b)) assert.doesNotMatch(x.steps.join() + x.hint, /\{[ab]\}/);
});
test('Magic Kingdom: monorail to EPCOT on its own track each way, bus to the others, longer by car on the way in', () => {
  const nm = { [EP]: 'EPCOT', [MK]: 'Magic Kingdom' }, a = H.options(data, EP, MK, D, nm), b = H.options(data, MK, EP, D, nm);
  assert.deepEqual(a.map(o => o.id), ['monorail', 'bus', 'drive']); assert.notDeepEqual(a[0].line, b[0].line.slice().reverse()); assert.ok(a[0].m > 5000 && b[0].m > 5000);
  assert.match(b[0].steps[0], /Ticket Center/); assert.match(a[0].steps[2], /Magic Kingdom/); assert.equal(a[2].mins, 55); assert.equal(b[2].mins, 40); assert.deepEqual(b[2].min, [30, 45]);
  for (const p of [HS, AK]) assert.deepEqual(H.options(data, MK, p, D, {}).map(o => o.id), ['bus', 'drive']);
  const d = day([MK, AK, EP]); assert.equal(d.hops.length, 2); assert.ok(d.hops.every(h => h.leave < h.arrive));
});
test('Islands of Adventure: the train or a walk to the park next door, bus or car to the other one', () => {
  const nm = { [IOA]: 'Islands of Adventure', [US]: 'Universal Studios Florida' }, a = H.options(data, IOA, US, D, nm), b = H.options(data, US, IOA, D, nm);
  assert.deepEqual(a.map(o => o.id), ['train', 'walk']); assert.match(a[0].hint, /park-to-park ticket/); assert.match(a[0].steps[0], /Hogsmeade Station/); assert.match(b[0].steps[0], /King's Cross/);
  assert.ok(a[0].m > 600 && a[0].m < 900, a[0].m); assert.ok(a[1].m > 300 && a[1].m < 900, a[1].m); assert.deepEqual(H.options(data, IOA, EU, D, nm).map(o => o.id), ['bus', 'drive']);
  for (const p of [IOA, US]) { const M = read(p + '/park.json').arrival.modes; assert.deepEqual(M.filter(m => m.hop).map(m => m.id), ['train', 'next']); assert.ok(M.find(m => m.id === 'train').xy); }
  const d = day([EU, IOA, US]); assert.equal(d.hops.length, 2); assert.match(data.groups.Universal.ticket, /park-to-park/);
});
test('Volcano Bay: its own shuttle from the parking hub, on its mapped road, and a day that ends when the water park closes', () => {
  const nm = { [VB]: 'Volcano Bay', [IOA]: 'Islands of Adventure' }, a = H.options(data, IOA, VB, D, nm), b = H.options(data, VB, IOA, D, nm);
  assert.deepEqual(a.map(o => o.id), ['shuttle']); assert.ok(a[0].m > 1000 && a[0].m < 2000, a[0].m); assert.match(b[0].steps[0], /in front of Volcano Bay/); assert.match(a[0].hint, /ticket/);
  assert.deepEqual(H.options(data, EU, VB, D, nm).map(o => o.id), ['bus', 'drive']); assert.deepEqual(read(VB + '/park.json').arrival.modes.filter(m => m.hop).map(m => m.id), ['hop']);
  const h = day([VB, US]).hops[0]; assert.ok(h.leave < 1080 && h.arrive > h.leave);
});
test('a way that is closed that day is not picked', () => {
  const d = H.day({ data, date: '2027-01-26', parks: [EP, HS], hours, saved: H.setGo(null, '2027-01-26', EP, HS, { by: 'skyliner' }) });
  assert.equal(d.hops[0].by, 'walk'); assert.equal(d.hops[0].options[0].shut.to, '2027-01-30');
});
test('the day is split between the parks, in quarter hours', () => {
  const h = day([EP, HS]).hops[0];
  assert.equal(h.leave, 900); assert.equal(h.arrive, 925); assert.equal(h.set, false);
  const three = day([AK, EP, HS]); assert.equal(three.hops.length, 2);
  assert.ok(three.hops[0].leave < three.hops[1].leave && three.hops[1].leave < 1260); assert.equal(three.hops[1].leave % 15, 0);
});
test('saved order, way and leave time win, within what is possible', () => {
  let s = H.setOrder(null, D, [HS, EP]); s = H.setGo(s, D, HS, EP, { by: 'boat', leave: 780 }); s = H.setGo(s, D, HS, EP, { leave: 795 });
  const d = day([EP, HS], s); assert.deepEqual(d.order, [HS, EP]); assert.equal(d.hops[0].by, 'boat'); assert.equal(d.hops[0].leave, 795); assert.equal(d.hops[0].arrive, 830);
  assert.equal(day([EP, HS], H.setGo(null, D, EP, HS, { leave: 1300 })).hops[0].leave, 1185);   // time left for the second park
  assert.ok(day([EP, HS], H.setGo(null, D, EP, HS, { leave: 300, by: 'bus' })).hops[0].leave >= 600);   // the bus starts at 10
  assert.ok(day([EP, HS], H.setGo(null, D, EP, HS, { leave: 1185, by: 'boat' })).hops[0].leave <= 1170);
});
test('parks of two companies: a hop only inside each company', () => {
  const d = day([AK, EU, EP, US]); assert.deepEqual(d.order, [AK, EP, EU, US]); assert.deepEqual(d.hops.map(h => h.from + h.to), [AK + EP, EU + US]);
  assert.deepEqual(day([AK, EU]).hops, []); assert.deepEqual(day([EP]).hops, []);
});
test('which park the visitor is in', () => {
  const d = day([EP, HS]);   // leave 3:00 PM, there 3:25
  assert.equal(H.active(d, 700, {}), EP); assert.equal(H.active(d, 930, {}), HS); assert.equal(H.active(d, 915, {}), EP);
  assert.equal(H.active(d, 930, { [EP]: 905 }), EP);           // still doing stops in the first park
  assert.equal(H.active(d, 800, { [EP]: 700, [HS]: 790 }), HS);
  const l = day([EP, HS], null, { left: { [EP]: 840 } }); assert.equal(l.hops[0].arrive, 865); assert.equal(H.active(l, 841, { [EP]: 840 }), HS);
});
test('the signature changes with the way and the times', () => {
  const a = day([EP, HS]), b = day([EP, HS], H.setGo(null, D, EP, HS, { leave: 840 }));
  assert.notEqual(H.sig(a, EP), H.sig(b, EP)); assert.notEqual(H.sig(a, HS), H.sig(b, HS)); assert.equal(H.sig(day([EP]), EP), '|');
});
test('damaged saved data and moved days', () => {
  assert.deepEqual(H.normalize('x'), { v: 1, days: {} }); assert.deepEqual(H.normalize({ v: 1, days: { x: {}, [D]: { order: 'a', go: { q: 3 } } } }).days, { [D]: { order: [], go: {} } });
  const s = H.moveDay(H.setOrder(null, D, [HS, EP]), D, '2027-01-02'); assert.deepEqual(s.days['2027-01-02'].order, [HS, EP]);
});
test('the route picture stays inside its box', () => {
  for (const o of H.options(data, EP, HS, D)) { const s = H.sketch(data, o, 320, 180); if (!o.line) { assert.equal(s, null); continue; }
    const n = s.line.slice(1).split('L').map(p => p.split(' ').map(Number)); assert.ok(n.every(([x, y]) => x >= 13.9 && x <= 306.1 && y >= 13.9 && y <= 166.1), o.id); assert.ok(s.water.length); }
});
test('what the ticket needs: a water park says it in its own words, once, beside the hopper rule of the others', () => {
  const G = data.groups.Disney.ticket, W = H.linkOf(data, AK, 'blizzard-beach').ticket;
  assert.match(W, /Water Park and Sports/); assert.deepEqual(H.tickets(data, 'Disney', [EP, HS]), [G]); assert.deepEqual(H.tickets(data, 'Disney', [AK, 'blizzard-beach']), [W]);
  for (const p of [AK, EP, HS, MK]) { const o = H.options(data, p, 'typhoon-lagoon', '2027-02-10', {}); assert.deepEqual(o.map(x => x.id), ['rideshare', 'drive', 'bus']); assert.ok(o[2].mins > o[0].mins, 'no direct bus: two changes'); }
  assert.deepEqual(H.tickets(data, 'Disney', [EP, AK, 'blizzard-beach']), [G, W]); assert.deepEqual(H.tickets(data, 'Disney', [AK, 'blizzard-beach', HS]), [W]); assert.deepEqual(H.tickets(data, 'Disney', [AK]), []);
});
test('parks of different areas never share a day', () => {
  const area = p => read(p + '/park.json').area, CA = 'universal-studios-hollywood';
  for (const p of parks) assert.ok(area(p), p + ' names its area');
  assert.equal(H.apart(area, [EU], CA), EU); assert.equal(H.apart(area, [CA], MK), CA); assert.equal(H.apart(area, [EU, US], IOA), null); assert.equal(H.apart(area, [], CA), null); assert.equal(H.apart(area, [CA], CA), null);
  for (const l of data.links) assert.equal(area(l.parks[0]), area(l.parks[1]), l.parks.join(' and ') + ' are linked, so in one area');
});
