// Unit tests for src/core/holds.js (the morning holding area) and the packs' `holds`. Run: node --test tests/test_holds.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const H = require('../src/core/holds.js');
// a line across a walk that goes north (y down), 10 m wide
const A = { id: 'a', xy: [0, 0], dir: [0, -1], width: 10, lands: ['one'] }, B = { id: 'b', xy: [100, 0], dir: [0, -1], width: 10, lands: ['two'], rides: ['x'] };

test('the line your walk goes through wins; else the ride, then its land', () => {
  assert.equal(H.pick([A, B], { land: 'two', ride: 'x', path: [[0, 50], [0, -50]] }).id, 'a');
  assert.equal(H.pick([A, B], { land: 'one', ride: 'x', path: [[50, 50], [50, -50]] }).id, 'b');
  assert.equal(H.pick([A, B], { land: 'one', ride: 'y', path: [] }).id, 'a');
  assert.equal(H.pick([A, B], { land: 'three', ride: 'y', path: [] }), null);
  assert.equal(H.onPath(A, [[0, -50], [0, 50]]), false, 'the other way round is not through it');
});
test('early and regular areas, and ways in with their own entrance', () => {
  const E = { ...A, id: 'e', who: 'early' }, R = { ...A, id: 'r', who: 'regular' }, G = { ...A, id: 'g', arrive: ['boat'] };
  assert.equal(H.pick([E, R], { land: 'one', early: true }).id, 'e'); assert.equal(H.pick([E, R], { land: 'one' }).id, 'r');
  assert.equal(H.pick([A, G], { land: 'one', arrive: 'boat', ownDoor: true }).id, 'g');
  assert.equal(H.pick([A], { land: 'one', arrive: 'boat', ownDoor: true }), null);
  assert.equal(H.pick([{ ...A, lands: undefined }], { land: 'nine' }).id, 'a', 'one for the whole park');
});
test('crossed: well past the line on its walk, not while you wait at it or with a poor fix', () => {
  assert.equal(H.crossed(A, 0, -20, 8), true); assert.equal(H.crossed(A, 2, -8, 8), false); assert.equal(H.crossed(A, 0, 15, 8), false);
  assert.equal(H.crossed(A, 0, -20, 30), false); assert.equal(H.crossed(A, 60, -20, 8), false); assert.equal(H.crossed(A, 0, -50, 80), false);
});
test('shown before opening only, until the first ride is done', () => {
  const d = { day: 0, now: 500, start: 480, regOpen: 540 };
  assert.equal(H.ahead(A, d), true); assert.equal(H.ahead(A, { ...d, now: 569 }), true); assert.equal(H.ahead(A, { ...d, now: 570 }), false);
  for (const k of [{ rideDone: true }, { crossed: true }, { day: -1 }, { start: 540 }]) assert.equal(H.ahead(A, { ...d, ...k }), false, JSON.stringify(k));
  assert.equal(H.ahead(A, { ...d, day: 1, now: 1300 }), true, 'a later visit shows it at any hour');
});
test('the packs: valid lines, known lands and rides, a main way in called Gate', () => {
  for (const id of fs.readdirSync(new URL('../parks/', import.meta.url))) {
    const f = new URL(`../parks/${id}/park.json`, import.meta.url); if (!fs.existsSync(f)) continue;
    const P = JSON.parse(fs.readFileSync(f, 'utf8')), T = JSON.parse(fs.readFileSync(new URL(`../parks/${id}/attractions.json`, import.meta.url), 'utf8')).attractions;
    const lands = P.lands.map(l => l.id), rides = T.map(a => a.id), ways = P.arrival.modes.map(m => m.id);
    for (const h of P.holds || []) {
      assert.ok(Math.abs(Math.hypot(...h.dir) - 1) < 0.03 && h.width >= 6 && h.width <= 24 && h._note, `${id} ${h.id}`);
      assert.ok(h.xy[0] > P.bounds.x[0] && h.xy[0] < P.bounds.x[1] && h.xy[1] > P.bounds.y[0] && h.xy[1] < P.bounds.y[1], `${id} ${h.id} inside the map`);
      for (const [v, all] of [[h.lands, lands], [h.rides, rides], [h.arrive, ways]]) for (const x of v || []) assert.ok(all.includes(x), `${id} ${h.id}: ${x}`);
    }
    for (const m of P.arrival.modes) if (!m.xy) assert.equal(m.short, 'Gate', `${id} ${m.id}`);
  }
});
