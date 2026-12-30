// Unit tests for src/core/terrain.js: the hill of a park. Run: node --test tests/test_terrain.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { existsSync, readFileSync } from 'node:fs';
const T = createRequire(import.meta.url)('../src/core/terrain.js');
// a roof-shaped hill, 40 x 20 m, its ridge 10 m high along x = 20
const RIDGE = { v: [0, 0, 0, 20, 0, 100, 40, 0, 0, 0, 20, 0, 20, 20, 100, 40, 20, 0], t: [0, 1, 4, 0, 4, 3, 1, 2, 5, 1, 5, 4] };
const near = (a, b, e = 1e-6) => assert.ok(Math.abs(a - b) < e, a + ' is not ' + b);
test('a park without a hill is flat everywhere', () => {
  const h = T.make(null); assert.equal(h.any, false); assert.equal(h.at(5, 5), 0); assert.equal(h.soft(5, 5), 0);
});
test('height between the points of the hill, and 0 beside it', () => {
  const h = T.make(RIDGE); near(h.at(10, 7), 5); near(h.at(20, 3), 10); near(h.at(35, 19), 2.5); assert.equal(h.at(41, 5), 0); assert.equal(h.at(-1, 5), 0); assert.equal(h.top, 10);
});
test('a flat square laid over the ridge is cut along it and keeps its size', () => {
  const h = T.make(RIDGE), pos = [-10, .1, 5, 50, .1, 5, 50, .1, 15, -10, .1, 15], uv = [0, 0, 6, 0, 6, 1, 0, 1];
  for (const idx of [[0, 1, 2, 0, 2, 3], [0, 2, 1, 0, 3, 2]]) {
    const d = h.drape(pos, idx, [[uv, 2]]); let a = 0;
    for (let i = 0; i < d.idx.length; i += 3) { const [p, q, r] = [0, 1, 2].map(k => d.idx[i + k] * 3); a += ((d.pos[q] - d.pos[p]) * (d.pos[r + 2] - d.pos[p + 2]) - (d.pos[q + 2] - d.pos[p + 2]) * (d.pos[r] - d.pos[p])) / 2; }
    near(Math.abs(a), 600, 1e-3); assert.equal(Math.sign(a), idx[1] === 1 ? 1 : -1);   // same area, facing the same way
    for (let i = 0; i < d.pos.length; i += 3) { near(d.pos[i + 1], .1 + h.at(d.pos[i], d.pos[i + 2]), 1e-4); near(d.more[0][i / 3 * 2], (d.pos[i] + 10) / 10, 1e-6); }
  }
  assert.equal(h.drape([100, 0, 0, 110, 0, 0, 100, 0, 9], [0, 1, 2], []), null);   // nowhere near
});
test('a line gets points where the ground rises', () => {
  const h = T.make(RIDGE), p = [[-10, 10], [30, 10]]; assert.ok(h.dense(p, 2).length >= 20);
});
for (const f of ['blizzard-beach', 'typhoon-lagoon']) if (existsSync(new URL('../parks/' + f + '/terrain.json', import.meta.url))) test(f + ': the hill is whole, and its slides stay above it', () => {
  const R = n => JSON.parse(readFileSync(new URL('../parks/' + f + '/' + n, import.meta.url), 'utf8')), h = T.make(R('terrain.json')); assert.ok(h.top > 5);
  for (const s of R('slides.json').slides) for (const t of s.tracks) { let d = 0;
    for (let i = 1; i < t.line.length; i++) { const a = t.line[i - 1], b = t.line[i], L = Math.hypot(b[0] - a[0], b[1] - a[1]);
      for (let k = 0; k < L; k += 1) { const x = a[0] + (b[0] - a[0]) * k / L, y = a[1] + (b[1] - a[1]) * k / L, e = d + k; let j = 0; while (j < t.z.length - 2 && t.z[j + 1][0] < e) j++; const u = t.z[j], v = t.z[j + 1], z = u[1] + (v[1] - u[1]) * (e - u[0]) / (v[0] - u[0]);
        if ((t.tunnels || []).some(q => e > q[0] - 1 && e < q[1] + 1)) continue;   // there the slide runs inside the hill
        assert.ok(h.at(x, y) < z + .25, s.ride + ' ' + Math.round(e) + ' m: slide ' + z.toFixed(1) + ', ground ' + h.at(x, y).toFixed(1)); } d += L; } }
});
test('a raised walk: its own height on it, the hill beside and under it', () => {
  const h = T.make(Object.assign({ decks: [{ p: [[0, 10, 12], [40, 10, 12]], half: 2 }] }, RIDGE));
  near(h.at(10, 10), 12); near(h.ground(10, 10), 5); near(h.at(10, 15), 5); near(T.make(RIDGE).ground(10, 10), 5);
});
