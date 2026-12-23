import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import fs from 'node:fs';
const M = createRequire(import.meta.url)('../src/core/movers.js');
const ring = Array.from({ length: 40 }, (_, i) => [100 * Math.cos(i / 40 * 2 * Math.PI), 100 * Math.sin(i / 40 * 2 * Math.PI)]);
const base = { line: ring, loop: true, speed: 5, cars: [['a', 6], ['b', 8]] };

test('a unit laps at its speed and comes back to where it began', () => {
  const p = M.plan(base); assert.ok(Math.abs(p.T - p.path.L / 5) < 1e-6);
  assert.ok(Math.abs(M.front(p, base, 0, 0) - M.front(p, base, 0, p.T)) < 1e-6);
  assert.ok(Math.abs(M.front(p, base, 0, 10) - 50) < 1e-6);
});
test('it stands still at a stop, and never jumps or runs backwards', () => {
  const m = { ...base, stops: [{ at: [0, 100], wait: 15 }] }, p = M.plan(m), s = M.nearest(p.path, [0, 100]); let still = 0, prev = M.front(p, m, 0, 0);
  for (let t = 0.5; t < p.T; t += 0.5) { const d = M.front(p, m, 0, t); assert.ok(d >= prev - 1e-9 && d - prev < 4, `${t}: ${prev} -> ${d}`); if (Math.abs(d - s) < 0.01) still++; prev = d; }
  assert.ok(still >= 28 && still <= 32, String(still));
});
test('units keep even gaps in time and first sets where unit 0 starts', () => {
  const m = { ...base, units: 4, first: 60 }, p = M.plan(m); assert.ok(Math.abs(M.front(p, m, 0, 0) - 60) < 1e-6);
  const d = [0, 1, 2, 3].map(n => M.front(p, m, n, 0)).sort((a, b) => a - b); for (let i = 1; i < 4; i++) assert.ok(Math.abs(d[i] - d[i - 1] - p.path.L / 4) < 1e-6);
});
test('cars follow each other along the line and point the way they go', () => {
  const p = M.plan({ ...base, first: 100 }), [a, b] = M.cars(p, { ...base, first: 100 }, 0, 0); assert.equal(a.shape, 'a'); assert.ok(Math.abs(Math.hypot(a.x - b.x, a.y - b.y) - 7) < 0.2);
  assert.ok(Math.abs(Math.hypot(a.dx, a.dy) - 1) < 1e-9); assert.ok(a.dx * (a.x - b.x) + a.dy * (a.y - b.y) > 6);
});
for (const park of fs.readdirSync(new URL('../parks/', import.meta.url))) {
  const f = new URL(`../parks/${park}/movers.json`, import.meta.url); if (!fs.existsSync(f)) continue; const d = JSON.parse(fs.readFileSync(f));
  test(`${park}: every mover has a mapped line, known shapes and stops on its line`, () => {
    for (const m of d.movers) {
      assert.ok(m.osm.length && m.line.length > 10, m.id); for (const [s] of m.cars) assert.ok(d.shapes[s], s);
      const p = M.plan(m); for (const s of m.stops || []) { const q = M.at(p.path, M.nearest(p.path, s.at)); assert.ok(Math.hypot(q[0] - s.at[0], q[1] - s.at[1]) < 4, `${m.id} stop ${s.at}`); }
      const L = m.cars.reduce((a, c) => a + c[1], 0); assert.ok(L * (m.units || 1) < p.path.L / 2, m.id);
      for (let i = 1; i < m.line.length; i++) assert.ok(Math.hypot(m.line[i][0] - m.line[i - 1][0], m.line[i][1] - m.line[i - 1][1]) < 320, m.id);
    }
  });
}

test('a cable car climbs from its station and shrinks away where the line leaves the map', () => {
  const m = { line: [[0, 0], [50, 0], [100, 0], [150, 0]], units: 1, speed: 5, heights: { at: [0, 0], z: [[0, 1], [40, 11]] }, fade: [150, 0], cars: [['a', 2]] }, p = M.plan(m);
  const at = t => M.cars(p, m, 0, t)[0];
  assert.ok(Math.abs(at(4.2).z - 6) < 0.6, 'half way up'); assert.equal(at(20).z, 11); assert.equal(at(20).k, 1); assert.ok(at(29.5).k < 0.05, 'gone at the edge');
  assert.equal(M.cars(M.plan({ ...m, heights: null, z: 0.2 }), { ...m, heights: null, z: 0.2 }, 0, 4)[0].z, 0.2);
});
