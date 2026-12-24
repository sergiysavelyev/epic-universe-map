// Tracks below ground: where a pack has a trench, its coaster really runs in it and clears the bridge. Run: node --test tests/test_trench.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { createRequire } from 'node:module';
const T = createRequire(import.meta.url)('../src/core/track.js');
const root = new URL('../parks/', import.meta.url);
const inside = (x, y, r) => r.reduce((c, a, i) => { const b = r[(i + 1) % r.length]; return (a[1] > y) !== (b[1] > y) && x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0] ? !c : c; }, false);
const near = (x, y, L) => L.slice(1).reduce((m, b, i) => { const a = L[i], dx = b[0] - a[0], dy = b[1] - a[1], t = Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy || 1))), d = Math.hypot(x - a[0] - t * dx, y - a[1] - t * dy); return d < m.d ? { d, f: a[2] + (b[2] - a[2]) * t } : m; }, { d: 1e9 });
for (const id of fs.readdirSync(root)) {
  const mf = new URL(id + '/model.json', root), map = new URL(id + '/map.txt', root);
  if (!fs.existsSync(mf) || !fs.existsSync(map)) continue;
  const M = JSON.parse(fs.readFileSync(mf)), P = JSON.parse(fs.readFileSync(new URL(id + '/park.json', root)));
  const lines = fs.readFileSync(map, 'utf8').split('\n').filter(l => l.startsWith('C|')).map(l => { let x = 0, y = 0; return l.split('|').pop().split(' ').map(s => { const [a, b] = s.split(',').map(Number); x += a; y += b; return [x, y]; }); });
  test(`${id}: tracks go below ground only in a trench, above its floor and clear of its bridge`, () => {
    let low = 0, under = 0;
    for (const line of lines) {
      const sp = T.specFor(P.coasters, line); if (!sp) continue;
      for (const q of T.layout(line, sp.track.z, sp.track.roll, 2, sp.track).pts) {
        if (q.z > 0.3) continue;
        low++; const near1 = (M.trenches || []).map(t => ({ t, ...near(q.x, q.y, t.line) })).sort((a, b) => a.d - b.d)[0];
        assert.ok(near1 && near1.d < 1, `track under the ground at ${q.x.toFixed()},${q.y.toFixed()} without a trench`);
        assert.ok(q.z - near1.f > 0.5, `track in the trench floor at ${q.x.toFixed()},${q.y.toFixed()}`);
        if ((near1.t.cover || []).some(c => inside(q.x, q.y, c))) { under++; assert.ok(q.z < -2.5, `train would hit the bridge (${q.z.toFixed(1)} m)`); }
      }
    }
    if (M.trenches) assert.ok(low > 5 && under > 1, 'the trench holds a track');
  });
}
