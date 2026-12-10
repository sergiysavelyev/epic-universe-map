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
