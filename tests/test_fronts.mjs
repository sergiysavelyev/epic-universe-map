// Unit tests for src/core/fronts.js: room fronts of hotels, from the short lists in a park's 3D model. Run: node --test tests/test_fronts.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const F = require('../src/core/fronts.js');
const ST = { depth: 1.5, slab: 0.3, railH: 1, posts: [{ every: 1, w: 0.3, d0: 0, d1: 1.5 }] };
const at = [100, 50], base = 4, fl = 3;
const box = q => [0, 1, 2].map(k => { const v = q.pos.filter((_, i) => i % 3 === k); return [Math.min(...v), Math.max(...v)]; });

test('a front of windows is flat, stands on the wall and has the height of its storeys', () => {
  const q = F.build({ at, fl, base, fr: [0, 0, 2000, 0, 60, 3, 5, 12], gb: [] }, ST), [x, y, z] = box(q);
  assert.deepEqual(x, [100, 120]); assert.ok(Math.abs(y[0] - 0.6) < 1e-9 && Math.abs(y[1] - (0.6 + base + 3 * fl)) < 1e-9); assert.deepEqual(z, [-50, -50]);
  assert.equal(q.idx.length, 4 * 6);   // the ground storey and three more
});
test('balconies stay on the outside, no deeper than the look says', () => {
  const q = F.build({ at, fl, base, fr: [0, 0, 2000, 0, 60, 3, 5, 11], gb: [] }, ST), z = box(q)[2];   // the outside is south: the app's z grows
  assert.ok(z[0] >= -50 - 1e-9 && z[1] <= -50 + ST.depth + 0.03);
});
test('triangles face the way of their normals and all numbers are real', () => {
  const q = F.build({ at, fl, base, fr: [0, 0, 1000, 0, 60, 2, 3, 11, 1000, 0, 1000, 900, 60, 2, 2, 11], gb: [500, 0, -90, 80, 100, 130, 30, 60, 2, 200, 0, -90, 23, 100, 115, 10, 30, 0] }, ST);
  assert.ok([...q.pos, ...q.nor, ...q.uv].every(Number.isFinite)); assert.equal(q.pos.length, q.nor.length); assert.equal(q.uv.length * 3, q.pos.length * 2);
  const p = i => q.pos.slice(i * 3, i * 3 + 3);
  for (let i = 0; i < q.idx.length; i += 3) { const [a, b, c] = q.idx.slice(i, i + 3).map(p), u = b.map((v, k) => v - a[k]), w = c.map((v, k) => v - a[k]), n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]], m = q.nor.slice(q.idx[i] * 3, q.idx[i] * 3 + 3);
    assert.ok(n[0] * m[0] + n[1] * m[1] + n[2] * m[2] > -1e-9); }
});
test('neighbouring balconies meet at the corner', () => {
  const q = F.build({ at, fl, base, fr: [0, 0, 1000, 0, 60, 1, 3, 11, 1000, 0, 1000, 900, 60, 1, 2, 11], gb: [] }, { depth: 1.5, slab: 0.3 });
  let n = 0; for (let i = 0; i < q.pos.length; i += 3) if (Math.abs(q.pos[i] - 111.5) < 1e-6 && Math.abs(q.pos[i + 2] + 48.5) < 1e-6) n++;
  assert.ok(n >= 4);
});
test('every look a park names is in its pack, and the fronts of a park stay within the phone budget', () => {
  for (const id of fs.readdirSync(new URL('../parks', import.meta.url))) {
    const file = new URL('../' + (id === 'epic-universe' ? 'park' : id) + '.json', import.meta.url), pack = new URL(`../parks/${id}/model.json`, import.meta.url); if (!fs.existsSync(file) || !fs.existsSync(pack)) continue;
    const looks = JSON.parse(fs.readFileSync(pack)).fronts || {}; let tris = 0;
    for (const n of JSON.parse(fs.readFileSync(file)).nodes) { const d = n.extras && n.extras.front; if (!d) continue; assert.ok(looks[d.k], `${id}: look ${d.k}`); assert.equal(d.fr.length % 8, 0); assert.equal(d.gb.length % 9, 0); tris += F.build(d, looks[d.k]).idx.length / 3; }
    if (tris) console.log(`${id}: ${tris} triangles of room fronts`);
    assert.ok(tris <= 90000, `${id}: ${tris} triangles of room fronts`);
  }
});
