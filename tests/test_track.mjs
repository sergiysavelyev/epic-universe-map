// Unit tests for src/core/track.js and the park pack's coaster height profiles. Run: node --test tests/test_track.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const T = require('../src/core/track.js');
const PACK = JSON.parse(fs.readFileSync(new URL('../parks/epic-universe/park.json', import.meta.url)));
const LINES = fs.readFileSync(new URL('../src/data.txt', import.meta.url), 'utf8').split('\n').filter(l => l.startsWith('C|')).map(l => {
  let x = 0, y = 0; return l.split('|')[4].split(' ').map(s => { const [a, b] = s.split(',').map(Number); x += a; y += b; return [x, y]; });
});

test('heights pass through the points and never overshoot them', () => {
  const z = [[0, 5], [50, 30], [100, 8], [180, 20], [200, 5]];
  for (const [d, h] of z) assert.ok(Math.abs(T.heightAt(z, d, 200) - h) < 1e-9);
  for (let d = 0; d < 200; d++) { const h = T.heightAt(z, d, 200); assert.ok(h >= 5 - 1e-9 && h <= 30 + 1e-9); }
  assert.ok(Math.abs(T.heightAt(z, 0.01, 200) - T.heightAt(z, 199.99, 200)) < 0.05);
});
test('roll is zero outside its stretch', () => {
  assert.equal(T.rollAt([[10, 0], [20, 360]], 5), 0); assert.equal(T.rollAt([[10, 0], [20, 360]], 15), 180); assert.equal(T.rollAt(null, 5), 0);
});
test('rails bank into a turn and stay square to the track', () => {
  const ring = []; for (let i = 0; i <= 40; i++) ring.push([50 * Math.cos(i / 40 * 2 * Math.PI), 50 * Math.sin(i / 40 * 2 * Math.PI)]);
  ring[40] = ring[0].slice();
  for (const line of [ring, ring.slice().reverse()]) for (const q of T.layout(line, [[0, 3], [150, 12]], null, 4).pts) {
    const dot = (a, b) => a.reduce((s, v, i) => s + v * b[i], 0);
    assert.ok(Math.abs(dot(q.up, q.dir)) < 1e-6 && Math.abs(dot(q.side, q.dir)) < 1e-6 && Math.abs(dot(q.up, q.side)) < 1e-6);
    assert.ok(q.up[0] * -q.x + q.up[1] * -q.y > 0, 'leans to the inside');
  }
});
test('a lap repeats and moves forward', () => {
  const lay = T.layout([[0, 0], [100, 0], [100, 100], [0, 100], [0, 0]], [[0, 5], [200, 20]], null, 4), c = T.clock(lay, [0, 30]);
  let last = -1; for (let s = 0; s < c.at(-1); s += 0.5) { const u = T.lapAt(c, s); assert.ok(u > last && u < 1); last = u; }
  assert.ok(Math.abs(T.lapAt(c, 3) - T.lapAt(c, 3 + c.at(-1))) < 1e-9);
});
test('every pack profile belongs to a mapped circuit, tops out at the published peak and clears the other tracks', () => {
  for (const co of PACK.coasters) {
    const lays = co.tracks.map(t => {
      const line = LINES.find(l => l[0][0] === t.first[0] && l[0][1] === t.first[1]); assert.ok(line, 'no mapped line at ' + t.first);
      const lay = T.layout(line, t.z, t.roll, 3); assert.ok(Math.abs(t.z.at(-1)[0] - lay.L) < 3 && t.z[0][1] === t.z.at(-1)[1], 'profile closes');
      return lay.pts.concat(lay.pts[0]).map(q => [q.x, q.y, q.z]);
    });
    assert.ok(Math.abs(Math.max(...co.tracks.flatMap(t => t.z.map(q => q[1]))) - 40.5) < 0.6);
    for (let i = 0; i < lays.length; i++) for (let j = i; j < lays.length; j++) assert.deepEqual(T.clashes(lays[i], lays[j], 2.8, i === j).map(c => [Math.round(c.x), Math.round(c.y), c.za, c.zb]), []);
  }
});
