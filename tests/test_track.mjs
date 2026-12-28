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
test('pieces of one track join into a smooth line and keep their map points', () => {
  const c = T.chains([{ p: [[0, 0], [50, 0]], z: 4 }, { p: [[100, 1], [51, 0]], z: 15 }, { p: [[100, 0], [150, 0]], z: 4 }], 2.5);
  assert.equal(c.length, 1); assert.ok(c[0].open); assert.deepEqual(c[0].from.slice().sort(), [0, 1, 2]);
  assert.deepEqual(c[0].z.map(q => Math.round(q[1] * 10) / 10), [4, 4, 15, 4, 4]);
  const l = T.layout(c[0].line, c[0].z, null, 4, c[0]).pts; let step = 0; for (let i = 1; i < l.length; i++) step = Math.max(step, Math.abs(l[i].z - l[i - 1].z));
  assert.ok(step < 2, 'no steps at the joints'); assert.ok(Math.abs(Math.max(...l.map(q => q.z)) - 15) < 0.3);
});
test('a loop of pieces closes, and a switch where three tracks meet stays separate tracks', () => {
  const loop = T.chains([{ p: [[0, 0], [40, 0]], z: 2 }, { p: [[40, 0], [40, 40]], z: 9 }, { p: [[40, 40], [0, 0]], z: 2 }], 2.5);
  assert.equal(loop.length, 1); assert.equal(loop[0].open, false);
  const y = T.chains([{ p: [[0, 0], [40, 0]], z: 2 }, { p: [[40, 0], [80, 10]], z: 9 }, { p: [[40, 0], [80, -10]], z: 9 }], 2.5);
  assert.equal(y.length, 3);
});

test('a train that is not running waits inside the station, all of its cars', () => {
  const lay = T.layout([[0, 0], [100, 0], [100, 100], [0, 100], [0, 0]], [[0, 5], [200, 20]], null, 4), L = lay.L;
  assert.ok(Math.abs(T.rest(lay, [40, 80], 20) * L - 70) < 1e-6);
  const u = T.rest(lay, [L - 20, 20], 10) * L; assert.ok(Math.abs(u - 5) < 1e-6, String(u));   // the station lies over the start of the line
  assert.equal(T.rest(lay, null, 10), 0);
});

test('a stretch marked inside is hidden: isInside, showing and pointAt', () => {
  const lay = T.layout([[0, 0], [100, 0], [100, 100], [0, 100], [0, 0]], [[0, 5], [200, 20]], null, 4), L = lay.L;
  assert.ok(T.isInside([[10, 30]], 20) && !T.isInside([[10, 30]], 31) && !T.isInside(null, 20));
  assert.ok(T.isInside([[L - 20, 15]], 5) && T.isInside([[L - 20, 15]], L - 5) && !T.isInside([[L - 20, 15]], 50), 'a stretch may run over the start');
  assert.equal(T.showing(lay, null), null);
  for (const ins of [[[50, 90], [200, 260]], [[L - 20, 15], [100, 140]]]) {
    const runs = T.showing(lay, ins), hid = ins.reduce((t, [a, b]) => t + (b > a ? b - a : L - a + b), 0);
    assert.equal(runs.length, 2);
    assert.ok(Math.abs(runs.reduce((t, r) => t + r.at(-1).d - r[0].d, 0) - (L - hid)) < .01, 'all that is outside shows, and no more');
  }
  const p = T.pointAt(lay, 50), q = T.pointAt(lay, 50 + L); assert.ok(Math.hypot(p.x - q.x, p.y - q.y) < .01 && Math.abs(p.z - T.heightAt([[0, 5], [200, 20]], 50)) < .6);
});

test('a switch keeps its corner and splits the drawn track there', () => {
  const line = [[0, 0], [40, 0], [80, 0], [50, 20], [0, 20]], z = [[0, 3]], at = 80;
  const plain = T.layout(line, z, null, 4, {}), lay = T.layout(line, z, null, 4, { switch: at });
  assert.equal(plain.sw, -1); assert.equal(T.showing(plain, null), null);
  const q = lay.pts[lay.sw]; assert.deepEqual([q.x, q.y], [80, 0]);
  const runs = T.showing(lay, null); assert.equal(runs.length, 1);
  const a = runs[0][0], b = runs[0][runs[0].length - 1];
  for (const p of [a, b]) assert.ok(Math.hypot(p.x - 80, p.y) < 1e-6);
  assert.ok(a.dir[0] < -0.7 && b.dir[0] > 0.95);   // out one way, in the other
  assert.equal(T.showing(lay, [[10, 20]]).length, 2);
});
