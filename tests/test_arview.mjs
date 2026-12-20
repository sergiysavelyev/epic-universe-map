// Unit tests for src/core/arview.js. Run: node --test tests/test_arview.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const A = require('../src/core/arview.js');
const near = (a, b, e = 1e-6) => assert.ok(Math.abs(a - b) < e, `${a} != ${b}`);
const nearV = (a, b, e = 1e-6) => a.forEach((x, i) => near(x, b[i], e));

test('phone flat, face up: back camera looks down', () => {
  nearV(A.cameraAxes(0, 0, 0, 0).fwd, [0, 0, -1]);
});
test('phone upright in portrait, top up, alpha 0: camera looks north, screen right is east', () => {
  const ax = A.cameraAxes(0, 90, 0, 0);
  nearV(ax.fwd, [0, 1, 0]); nearV(ax.right, [1, 0, 0]); nearV(ax.up, [0, 0, 1]);
});
test('alpha 90 (turned left): camera looks west', () => {
  nearV(A.cameraAxes(90, 90, 0, 0).fwd, [-1, 0, 0]);
});
test('landscape (screen angle 90): screen up is device +x, screen right is device -y', () => {
  const R = A.deviceToWorld(20, 70, 10), ax = A.cameraAxes(20, 70, 10, 90);
  nearV(ax.up, [R[0][0], R[1][0], R[2][0]]);
  nearV(ax.right, [-R[0][1], -R[1][1], -R[2][1]]);
});
test('projection: a point straight ahead lands at the centre, ground ahead lands below it', () => {
  const ax = A.cameraAxes(0, 90, 0, 0), f = 500;
  const c = A.project([0, 10, 0], ax, f, 400, 800);
  near(c[0], 200); near(c[1], 400);
  const g = A.project([0, 10, -1.5], ax, f, 400, 800);
  assert.ok(g[1] > 400);
  const r = A.project([2, 10, 0], ax, f, 400, 800);
  assert.ok(r[0] > 200, 'east is to the right when facing north');
  assert.equal(A.project([0, -10, 0], ax, f, 400, 800), null, 'behind the camera');
});
test('map coordinates: y south becomes negative north', () => {
  nearV(A.mapToENU(3, 4, -1.5), [3, -4, -1.5]);
});
test('routeAhead starts at the nearest point and walks forward', () => {
  const path = [[0, 0], [100, 0], [100, 100]];
  const r = A.routeAhead(path, 50, 3, 80, 10);
  near(r.off, 3); near(r.left, 150);
  nearV(r.pts[0], [50, 0, 0]);
  const last = r.pts[r.pts.length - 1];
  nearV(last, [100, 30, 80]);
});
test('turnAngle and turnWord', () => {
  const ax = A.cameraAxes(0, 90, 0, 0); // facing north
  near(A.turnAngle(ax, [1, 0, 0]), 90);
  near(A.turnAngle(ax, [-1, 0, 0]), -90);
  near(A.turnAngle(ax, [0, 1, 0]), 0);
  assert.equal(A.turnWord(5), 'Straight ahead');
  assert.equal(A.turnWord(-90), 'Turn left');
  assert.equal(A.turnWord(170), 'Turn around');
  assert.equal(A.turnWord(40), 'Bear right');
});
test('focalPx accounts for the cover crop', () => {
  const f1 = A.focalPx(1080, 1920, 412, 915, 68);
  near(f1, (1920 / 2) / Math.tan(34 * Math.PI / 180) * Math.max(412 / 1080, 915 / 1920), 1e-9);
});
test('smoothAxes stays orthonormal', () => {
  const a = A.cameraAxes(0, 90, 0, 0), b = A.cameraAxes(30, 80, 5, 0);
  const s = A.smoothAxes(a, b, 0.3);
  near(Math.hypot(...s.fwd), 1); near(Math.hypot(...s.up), 1);
  near(s.fwd[0] * s.up[0] + s.fwd[1] * s.up[1] + s.fwd[2] * s.up[2], 0);
});
test('headingDeg: facing north is 0, facing west is 270', () => {
  near(A.headingDeg(A.cameraAxes(0, 90, 0, 0)), 0);
  near(A.headingDeg(A.cameraAxes(90, 90, 0, 0)), 270);
});
test('miniMapPoint is heading-up', () => {
  // facing east (heading 90): a point 10 m east is straight up from the viewer
  const p = A.miniMapPoint(10, 0, 90, 2, 50, 50); near(p[0], 50); near(p[1], 30);
  // facing north: a point 10 m south (map y +10) is straight down
  const q = A.miniMapPoint(0, 10, 0, 2, 50, 50); near(q[0], 50); near(q[1], 70);
  // facing north: east is to the right
  const r = A.miniMapPoint(10, 0, 0, 2, 50, 50); near(r[0], 70); near(r[1], 50);
});
test('pathOpacity fades with GPS accuracy and hides a loose fix', () => {
  assert.equal(A.pathOpacity(5), 1); assert.equal(A.pathOpacity(40), 0); assert.equal(A.pathOpacity(undefined), 0);
  const m = A.pathOpacity(20); assert.ok(m > 0.3 && m < 1);
});

// distance from point q to polyline p
const distTo = (p, q) => A.nearestOnPath(p, q[0], q[1]).d;
const maxTurnDeg = p => { let m = 0; for (let i = 1; i < p.length - 1; i++) { const a = Math.atan2(p[i][1] - p[i - 1][1], p[i][0] - p[i - 1][0]), b = Math.atan2(p[i + 1][1] - p[i][1], p[i + 1][0] - p[i][0]); let d = Math.abs(b - a) * 180 / Math.PI; if (d > 180) d = 360 - d; m = Math.max(m, d); } return m; };
test('smoothPath: a right-angle corner becomes a curve that stays within 1.5 m of the surveyed corner', () => {
  const p = [[0, 0], [0, -6], [0, -12], [0, -20], [20, -20]];
  const s = A.smoothPath(p);
  assert.ok(maxTurnDeg(s) < 20, `no sharp kink left (${maxTurnDeg(s).toFixed(1)} deg)`);
  for (const q of s) assert.ok(distTo(p, q) <= 1.5 + 1e-6, `point ${q} is ${distTo(p, q)} m off the walkway line`);
  nearV(s[0], [0, 0]); nearV(s[s.length - 1], [20, -20]);
  assert.ok(distTo(s, [0, -20]) > 1, 'the curve cuts the corner a little');
  assert.ok(Math.abs(A.pathLength(s) - A.pathLength(p)) < 3, 'length stays about the same');
});
test('smoothPath: straight walkways stay straight, densified points on them are dropped', () => {
  const p = [[0, 0], [0, 6], [0, 12], [0, 18], [0, 24]];
  const s = A.smoothPath(p);
  assert.equal(s.length, 2); nearV(s[1], [0, 24]);
});
test('smoothPath: gentle survey curves keep their shape, and short legs limit the curve', () => {
  const arc = []; for (let a = 0; a <= 90; a += 5) arc.push([30 * Math.cos(a * Math.PI / 180), 30 * Math.sin(a * Math.PI / 180)]);
  const s = A.smoothPath(arc);
  for (const q of s) assert.ok(Math.abs(Math.hypot(q[0], q[1]) - 30) < 0.5, 'stays on the 30 m arc');
  const zig = [[0, 0], [0, 10], [3, 10], [3, 20]];                 // a 3 m jog between two parallel walkways
  const z = A.smoothPath(zig);
  for (const q of z) assert.ok(distTo(zig, q) <= 1.5 + 1e-6);
  assert.ok(maxTurnDeg(z) < 30, `the jog is an S-curve (${maxTurnDeg(z).toFixed(1)} deg)`);
});
test('smoothPath: short or empty input is passed through', () => {
  assert.deepEqual(A.smoothPath([]), []);
  assert.deepEqual(A.smoothPath([[1, 2], [3, 4]]), [[1, 2], [3, 4]]);
});
test('routeAhead reports how far along the path the viewer is', () => {
  const r = A.routeAhead([[0, 0], [0, -50]], 0.5, -10, 20, 1);
  near(r.at, 10, 1e-9);
});

test('markerSpot: an entrance straight ahead is in view at the centre, its base below the pin', () => {
  const ax = A.cameraAxes(0, 90, 0, 0), m = A.markerSpot([0, 50, 2.5], [0, 50, -1.5], ax, 500, 400, 800, 20);
  near(m.x, 200); assert.ok(m.y < 400 && m.base[1] > 400 && m.inView);
  const side = A.markerSpot([60, 20, 2.5], [60, 20, -1.5], ax, 500, 400, 800, 20);
  assert.ok(side && !side.inView, 'far to the right is off screen');
  assert.equal(A.markerSpot([0, -30, 2.5], [0, -30, -1.5], ax, 500, 400, 800, 20), null, 'behind you');
});
test('markerSize: bigger when close, never under 18 px', () => {
  assert.equal(A.markerSize(10), 30); assert.equal(A.markerSize(900), 18);
  assert.ok(A.markerSize(100) < 30 && A.markerSize(100) > 18);
});
test('sightBlocked: a building between you and the entrance hides it; its own building and one you stand in do not', () => {
  const box = (x0, y0, x1, y1) => [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
  assert.equal(A.sightBlocked([0, 0], [100, 0], [box(40, -10, 60, 10)], 4), true);
  assert.equal(A.sightBlocked([0, 0], [100, 0], [box(40, 20, 60, 30)], 4), false, 'off to the side');
  assert.equal(A.sightBlocked([0, 0], [100, 0], [box(98, -10, 120, 10)], 4), false, 'the entrance on its own wall');
  assert.equal(A.sightBlocked([0, 0], [100, 0], [box(-5, -5, 5, 5)], 4), false, 'standing inside a roofed queue');
});
