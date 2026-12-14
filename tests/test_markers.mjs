// Unit tests for src/core/markers.js. Run: node --test tests/test_markers.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const M = require('../src/core/markers.js');

// a canvas context that records every colour it is given
function fakeCtx() {
  const cols = [];
  const grad = () => ({ addColorStop: (_, c) => cols.push(c) });
  const ctx = new Proxy({}, {
    get: (o, k) => k === 'cols' ? cols : k === 'createRadialGradient' || k === 'createLinearGradient' ? grad : k in o ? o[k] : () => {},
    set: (o, k, v) => { if ((k === 'fillStyle' || k === 'strokeStyle' || k === 'shadowColor') && typeof v === 'string') cols.push(v); o[k] = v; return true; },
  });
  return ctx;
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

test('fourteen markers: seven everyday, seven seasonal, unique ids', () => {
  assert.equal(M.LIST.length, 14);
  assert.equal(M.LIST.filter(m => m.seasonal).length, 7);
  assert.equal(new Set(M.LIST.map(m => m.id)).size, 14);
  assert.ok(M.has(M.DEFAULT) && !M.has('orbit'));
});

test('no marker uses red (red is the route), by day or night, still or moving', () => {
  for (const m of M.LIST) for (const night of [false, true]) for (const t of [0, 0.7, 1.9]) {
    const ctx = fakeCtx();
    M.draw(ctx, m.id, { x: 100, y: 100, dir: [0.6, -0.8], ring: () => {}, acc: () => {}, t, night });
    const bad = ctx.cols.filter(c => { const v = rgb(c); return v && isRed(v); });
    assert.deepEqual(bad, [], `${m.id} night=${night} t=${t}`);
  }
});

test('Seasonal swaps in the season marker; the own pick wins when Seasonal is off', () => {
  const xmas = { id: 'christmas-2026', style: 'winter', holiday: true }, hol = { id: 'uo-holidays-2026', style: 'winter' };
  assert.equal(M.pick({ id: 'comet', seasonal: true }, xmas), 'sleigh');
  assert.equal(M.pick({ id: 'comet', seasonal: true }, hol), 'snowman');
  assert.equal(M.pick({ id: 'flake', seasonal: true }, hol), 'flake', 'a winter pick stays in winter');
  assert.equal(M.pick({ id: 'comet', seasonal: true }, { style: 'patriotic' }), 'star');
  assert.equal(M.pick({ id: 'comet', seasonal: true }, { style: 'civic' }), 'star');
  assert.equal(M.pick({ id: 'comet', seasonal: true }, { style: 'autumn' }), 'leaf');
  assert.equal(M.pick({ id: 'comet', seasonal: true }, { style: 'halloween' }), 'pumpkin');
  assert.equal(M.pick({ id: 'ghost', seasonal: true }, { style: 'halloween' }), 'ghost');
  assert.equal(M.pick({ id: 'comet', seasonal: false }, xmas), 'comet');
  assert.equal(M.pick({ id: 'comet', seasonal: true }, null), 'comet');
  assert.equal(M.pick({ id: 'snowman', seasonal: true }, null), 'snowman', 'a seasonal marker picked by hand shows any day');
  assert.equal(M.pick(null, null), M.DEFAULT);
  assert.equal(M.pick({ id: 'gone' }, null), M.DEFAULT);
});

test('label box sits around the spot and grows for floating markers', () => {
  const a = M.box('halo', 50, 50), b = M.box('balloon', 50, 50);
  assert.ok(a[0] < 50 && a[2] > 50 && a[1] < 50 && a[3] > 50);
  assert.ok(b[1] < a[1]);
});
