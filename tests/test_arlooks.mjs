// Unit tests for src/core/arlooks.js. Run: node --test tests/test_arlooks.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const L = require('../src/core/arlooks.js');
const M = require('../src/core/markers.js');

// a canvas context that records every colour it is given (fills, strokes, gradients, glows)
function fakeCtx() {
  const cols = [];
  const grad = () => ({ addColorStop: (_, c) => cols.push(c) });
  return new Proxy({}, {
    get: (o, k) => k === 'cols' ? cols : k === 'createRadialGradient' || k === 'createLinearGradient' ? grad : k in o ? o[k] : () => {},
    set: (o, k, v) => { if ((k === 'fillStyle' || k === 'strokeStyle' || k === 'shadowColor') && typeof v === 'string') cols.push(v); o[k] = v; return true; },
  });
}
function rgb(c) {
  let m = c.match(/^#([0-9a-f]{6})$/i);
  if (m) return [0, 2, 4].map(i => parseInt(m[1].slice(i, i + 2), 16));
  m = c.match(/rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)/);
  return m ? m.slice(1, 4).map(Number) : null;
}
function isRed([r, g, b]) {
  r /= 255; g /= 255; b /= 255; const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, d = mx - mn;
  if (d < 0.25) return false; const s = d / (1 - Math.abs(2 * l - 1));
  let h = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; h = (h * 60 + 360) % 360;
  return s > 0.5 && (h < 18 || h > 340);
}
// a straight walk north seen from eye height: enough to make every look draw its decorations
const pts = Array.from({ length: 41 }, (_, i) => [0, -i, i]);
const pr = (x, y, h) => { const z = -y + 1; if (z < 0.5) return null; return [200 + x / z * 400, 300 - (h - 1.5) / z * 400, z]; };

test('12 looks: 6 everyday, 6 seasonal, classic is the default', () => {
  assert.equal(L.LIST.length, 12);
  assert.equal(L.LIST.filter(m => !m.seasonal).length, 6);
  assert.equal(L.DEFAULT, 'classic');
});
test('red only for the route body: no look draws its edges or decorations in red', () => {
  for (const m of L.LIST) for (const night of [false, true]) for (const t of [0, 1.7]) {
    const c = fakeCtx();
    L.draw(c, m.id, { pts, at: 3.2, pr, t, night, alpha: 1 });
    L.overlay(c, m.id, { w: 400, h: 800, t });
    const reds = c.cols.filter(x => x !== L.ROUTE).map(x => [x, rgb(x)]).filter(([, v]) => v && isRed(v));
    assert.deepEqual(reds.map(r => r[0]), [], `${m.id}${night ? ' at night' : ''} uses red`);
    assert.ok(c.cols.includes(L.ROUTE), `${m.id} draws the red route`);
  }
  for (const m of L.LIST) { const ch = L.chrome(m.id); for (const v of [ch.chip, ch.ring, ch.label]) assert.ok(!isRed(rgb(v)), `${m.id} chrome ${v}`); }
});
test('no route or a hidden path (weak GPS) draws nothing', () => {
  const c = fakeCtx(); L.draw(c, 'snow', { pts: [], pr, alpha: 1 }); L.draw(c, 'snow', { pts, pr, alpha: 0 });
  assert.equal(c.cols.length, 0);
});
test('Seasonal picks the same season as the location marker', () => {
  const on = { id: 'neon', seasonal: true };
  assert.equal(L.pick(on, null), 'neon');
  assert.equal(L.pick(on, { id: 'universal-holidays-2026', style: 'winter' }), 'snow');
  assert.equal(L.pick(on, { id: 'christmas-day', style: 'winter' }), 'lights');
  assert.equal(L.pick(on, { id: 'independence-day', style: 'patriotic' }), 'stars');
  assert.equal(L.pick(on, { id: 'veterans-day', style: 'civic' }), 'stars');
  assert.equal(L.pick(on, { id: 'thanksgiving', style: 'autumn' }), 'leaves');
  assert.equal(L.pick(on, { id: 'halloween', style: 'halloween' }), 'pumpkins');
  assert.equal(L.pick({ id: 'neon', seasonal: false }, { style: 'winter' }), 'neon');
  assert.equal(L.pick({ id: 'pumpkins', seasonal: false }, null), 'pumpkins', 'a seasonal look picked by hand shows any day');
  assert.equal(L.pick({ id: 'lights', seasonal: true }, { id: 'universal-holidays-2026', style: 'winter' }), 'lights', 'a winter pick stays in winter');
  assert.equal(L.pick({ id: 'nope' }, null), 'classic');
  // marker and AR look move together: snowman with snowfall, sleigh with lights, star with stars, leaf with leaves, pumpkin with pumpkins
  const pairs = { snow: 'snowman', lights: 'sleigh', stars: 'star', leaves: 'leaf', pumpkins: 'pumpkin' };
  for (const s of [{ id: 'universal-holidays-2026', style: 'winter' }, { id: 'christmas-eve', style: 'winter' }, { id: 'july-4', style: 'patriotic' }, { id: 'thanksgiving', style: 'autumn' }, { id: 'halloween', style: 'halloween' }])
    assert.equal(M.pick({ id: 'halo', seasonal: true }, s), pairs[L.pick({ id: 'classic', seasonal: true }, s)], s.id);
});
test('decorations stay put on the ground as you walk (anchored to the whole path)', () => {
  // a straight walkway north; the viewer stands `at` metres along it and the route ahead is resampled from there
  const seen = at => { const out = new Set(), c = fakeCtx(), ahead = Array.from({ length: 41 }, (_, i) => [0, -(at + i), i]);
    L.draw(c, 'leaves', { pts: ahead, at, pr: (x, y, h) => { if (-y > at + 2 && Math.abs(Math.abs(x) - L.HALF) > 1e-6) out.add(x.toFixed(2) + ',' + y.toFixed(2)); return pr(x, y + at, h); }, t: 0, alpha: 1 }); return out; };
  const a = seen(10), b = [...seen(12.6)].filter(k => -Number(k.split(',')[1]) < 45);
  assert.ok(b.length > 20 && b.every(k => a.has(k)), 'the same leaves and arrows at the same spots after walking 2.6 m (the ribbon edge itself is excluded)');
});
test('preview draws a tile without throwing', () => {
  for (const m of L.LIST) { const c = fakeCtx(); L.preview(c, m.id, 200, 200, 1.3, false); assert.ok(c.cols.includes(L.ROUTE)); }
});
test('the AR line is slim: under 40 cm wide on the ground', () => {
  assert.ok(L.HALF * 2 <= 0.4, `ribbon is ${L.HALF * 2} m wide`);
});
