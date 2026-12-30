/* The hill of a park (pack terrain.json, made by tools/usgs-lidar from the US Geological Survey's ground scan). Pure functions,
 * no DOM, no 3D library. Everything in the pack is drawn on flat ground; this says how far the ground lies above it.
 *   v: [x, y, height in decimetres, ...]   points in map metres
 *   t: [a, b, c, ...]                      three point numbers per triangle
 *   lids: [{ rows: [[[x, y, z], ...], ...] }]  the hill's own surface over a tunnel, as cross-sections
 *   decks: [{ p: [[x, y, height], ...], half, roof: [[from, to], ...] }]  walks that stand above the hill (bridges, covered escalators):
 *          `at` gives their height, `ground` the hill below them, and the drawn ground (drape) stays on the hill
 * Unit tests: tests/test_terrain.mjs. Inlined into the app by build.py.
 */
const PARKTERRAIN = (function () {
  const FLAT = { any: false, at: () => 0, ground: () => 0, decks: [], soft: () => 0, top: 0, drape: null, dense: p => p, near: () => false };
  function make(T) {
    if (!T || !T.t || !T.t.length) return FLAT;
    const V = T.v, I = T.t, n = I.length / 3, C = 6;
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9, top = 0;
    for (let i = 0; i < V.length; i += 3) { x0 = Math.min(x0, V[i]); x1 = Math.max(x1, V[i]); y0 = Math.min(y0, V[i + 1]); y1 = Math.max(y1, V[i + 1]); top = Math.max(top, V[i + 2] / 10); }
    const nx = Math.ceil((x1 - x0) / C) + 1, ny = Math.ceil((y1 - y0) / C) + 1, bins = Array.from({ length: nx * ny }, () => []);
    const N = new Float64Array(V.length), tri = [];   // smooth normals: x, y (map), up
    for (let k = 0; k < n; k++) {
      const [a, b, c] = [I[k * 3] * 3, I[k * 3 + 1] * 3, I[k * 3 + 2] * 3], ax = V[a], ay = V[a + 1], az = V[a + 2] / 10;
      const ux = V[b] - ax, uy = V[b + 1] - ay, uz = V[b + 2] / 10 - az, wx = V[c] - ax, wy = V[c + 1] - ay, wz = V[c + 2] / 10 - az, d = ux * wy - uy * wx;
      const gx = (uz * wy - wz * uy) / d, gy = (wz * ux - uz * wx) / d, s = d < 0 ? -1 : 1, A = Math.abs(d);   // height = az + gx (x - ax) + gy (y - ay)
      for (const p of [a, b, c]) { N[p] -= gx * A; N[p + 1] -= gy * A; N[p + 2] += A; }
      const P = s > 0 ? [a, b, c] : [a, c, b], bx = P.map(p => V[p]), by = P.map(p => V[p + 1]), flat = !(V[a + 2] || V[b + 2] || V[c + 2]);
      const q = { ax, ay, az, gx, gy, flat, P, d: A, x: bx, y: by, x0: Math.min(...bx), x1: Math.max(...bx), y0: Math.min(...by), y1: Math.max(...by) }; tri.push(q);
      for (let j = Math.floor((q.y0 - y0) / C); j <= Math.floor((q.y1 - y0) / C); j++) for (let i = Math.floor((q.x0 - x0) / C); i <= Math.floor((q.x1 - x0) / C); i++) bins[j * nx + i].push(k);
    }
    for (let i = 0; i < N.length; i += 3) { const l = Math.hypot(N[i], N[i + 1], N[i + 2]) || 1; N[i] /= l; N[i + 1] /= l; N[i + 2] /= l; }
    const side = (q, e, x, y) => { const f = (e + 1) % 3; return (q.x[f] - q.x[e]) * (y - q.y[e]) - (q.y[f] - q.y[e]) * (x - q.x[e]); };
    const find = (x, y) => {
      if (!(x >= x0 && x <= x1 && y >= y0 && y <= y1)) return null;
      for (const k of bins[Math.floor((y - y0) / C) * nx + Math.floor((x - x0) / C)]) { const q = tri[k]; if (side(q, 0, x, y) >= -1e-6 && side(q, 1, x, y) >= -1e-6 && side(q, 2, x, y) >= -1e-6) return q; }
      return null;
    };
    const on = (q, x, y) => Math.max(0, q.az + q.gx * (x - q.ax) + q.gy * (y - q.ay));
    const ground = (x, y) => { const q = find(x, y); return q && !q.flat ? on(q, x, y) : 0; };
    // raised walks: the height of the nearest point of a deck's line, within its width
    const decks = (T.decks || []).map(d => ({ id: d.id, p: d.p, half: d.half, roof: d.roof || [], b: [0, 1].map(k => Math.min(...d.p.map(q => q[k])) - d.half - 1).concat([0, 1].map(k => Math.max(...d.p.map(q => q[k])) + d.half + 1)) }));
    const raised = (x, y) => {
      let best = null;
      for (const d of decks) {
        if (x < d.b[0] || y < d.b[1] || x > d.b[2] || y > d.b[3]) continue;
        for (let i = 1; i < d.p.length; i++) {
          const a = d.p[i - 1], b = d.p[i], dx = b[0] - a[0], dy = b[1] - a[1], l = dx * dx + dy * dy || 1, t = ((x - a[0]) * dx + (y - a[1]) * dy) / l, u = Math.max(0, Math.min(1, t));
          const e = Math.hypot(x - a[0] - dx * u, y - a[1] - dy * u), end = t < 0 && i === 1 || t > 1 && i === d.p.length - 1 ? 0.6 : d.half;   // nothing beyond its two ends
          if (e <= end && (!best || e < best[0])) best = [e, a[2] + (b[2] - a[2]) * u];
        }
      }
      return best && best[1];
    };
    const at = decks.length ? (x, y) => { const z = raised(x, y); return z === null ? ground(x, y) : z; } : ground;
    // the same, evened out over about 40 m: what the camera looks at, so that the view doesn't jump over every step of the hill
    const G = 10, gx_ = Math.ceil((x1 - x0) / G) + 9, gy_ = Math.ceil((y1 - y0) / G) + 9, S = new Float32Array(gx_ * gy_), raw = new Float32Array(gx_ * gy_);
    for (let j = 0; j < gy_; j++) for (let i = 0; i < gx_; i++) raw[j * gx_ + i] = ground(x0 + (i - 4) * G, y0 + (j - 4) * G);
    for (let j = 0; j < gy_; j++) for (let i = 0; i < gx_; i++) { let s = 0, w = 0; for (let b = -3; b <= 3; b++) for (let a = -3; a <= 3; a++) { const u = i + a, v = j + b, k = Math.exp(-(a * a + b * b) / 4); w += k; if (u >= 0 && v >= 0 && u < gx_ && v < gy_) s += k * raw[v * gx_ + u]; } S[j * gx_ + i] = s / w; }
    const soft = (x, y) => {
      const u = (x - x0) / G + 4, v = (y - y0) / G + 4, i = Math.floor(u), j = Math.floor(v); if (i < 0 || j < 0 || i >= gx_ - 1 || j >= gy_ - 1) return 0;
      const a = u - i, b = v - j, k = j * gx_ + i; return (S[k] * (1 - a) + S[k + 1] * a) * (1 - b) + (S[k + gx_] * (1 - a) + S[k + gx_ + 1] * a) * b;
    };
    const near = (a, b, c, d) => c > x0 && a < x1 && d > y0 && b < y1;
    /* Lay a flat mesh over the hill: its triangles are cut along the hill's, so that every piece lies exactly on the ground, however
     * large it was. pos: x, height, y of the corners; idx: triangles; more: [[values, count per corner], ...], carried along.
     * Returns { pos, idx, more, nor, z } (nor: x, up, y; z: the ground under each corner) or null when none of it is on the hill. */
    function drape(pos, idx, more) {
      const P = [], Q = [], M = more.map(() => []), H = [], X = []; let hit = false;
      const put = (x, h, y, m, z, nr) => { P.push(x, h + z, y); Q.push(nr[0], nr[2], nr[1]); H.push(z); m.forEach((v, k) => { for (const w of v) M[k].push(w); }); return P.length / 3 - 1; };
      const corner = i => ({ x: pos[i * 3], h: pos[i * 3 + 1], y: pos[i * 3 + 2], m: more.map(([a, c]) => { const o = []; for (let k = 0; k < c; k++) o.push(a[i * c + k]); return o; }) });
      const mid = (p, q, t) => ({ x: p.x + (q.x - p.x) * t, h: p.h + (q.h - p.h) * t, y: p.y + (q.y - p.y) * t, m: p.m.map((v, k) => v.map((a, j) => a + (q.m[k][j] - a) * t)) });
      const clip = (poly, f) => { const out = []; for (let i = 0; i < poly.length; i++) { const p = poly[i], q = poly[(i + 1) % poly.length], a = f(p), b = f(q); if (a >= 0) out.push(p); if (a > 0 && b < 0 || a < 0 && b > 0) out.push(mid(p, q, a / (a - b))); } return out; };
      const fan = (poly, zf, nf) => { const r = poly.map(p => put(p.x, p.h, p.y, p.m, zf(p), nf(p))); for (let i = 2; i < r.length; i++) X.push(r[0], r[i - 1], r[i]); };
      const seen = new Int32Array(n).fill(-1), UP = [0, 0, 1];
      for (let f = 0; f < idx.length; f += 3) {
        const T3 = [corner(idx[f]), corner(idx[f + 1]), corner(idx[f + 2])], xs = T3.map(p => p.x), ys = T3.map(p => p.y), a = Math.min(...xs), c = Math.max(...xs), b = Math.min(...ys), d = Math.max(...ys);
        const area = (xs[1] - xs[0]) * (ys[2] - ys[0]) - (ys[1] - ys[0]) * (xs[2] - xs[0]);
        if (!near(a, b, c, d)) { fan(T3, () => 0, () => UP); continue; }
        if (Math.abs(area) < 0.02) { hit = true; fan(T3, p => ground(p.x, p.y), () => UP); continue; }   // an upright edge
        const ks = [];
        for (let j = Math.max(0, Math.floor((b - y0) / C)); j <= Math.min(ny - 1, Math.floor((d - y0) / C)); j++) for (let i = Math.max(0, Math.floor((a - x0) / C)); i <= Math.min(nx - 1, Math.floor((c - x0) / C)); i++)
          for (const k of bins[j * nx + i]) if (seen[k] !== f) { seen[k] = f; const q = tri[k]; if (q.x1 > a && q.x0 < c && q.y1 > b && q.y0 < d) ks.push(q); }
        if (ks.every(q => q.flat)) { fan(T3, () => 0, () => UP); continue; }
        hit = true;
        // what sticks out over the edge of the scanned area stays flat
        let rest = T3; for (const e of [p => p.x - x0, p => x1 - p.x, p => p.y - y0, p => y1 - p.y]) { const o = clip(rest, p => -e(p)); if (o.length > 2) fan(o, () => 0, () => UP); rest = clip(rest, e); if (rest.length < 3) break; }
        if (rest.length < 3) continue;
        for (const q of ks) {
          let o = rest; for (let e = 0; e < 3 && o.length > 2; e++) o = clip(o, p => side(q, e, p.x, p.y)); if (o.length < 3) continue;
          fan(o, p => on(q, p.x, p.y), p => { const w = [side(q, 1, p.x, p.y) / q.d, side(q, 2, p.x, p.y) / q.d, side(q, 0, p.x, p.y) / q.d], r = [0, 1, 2].map(k => w[0] * N[q.P[0] + k] + w[1] * N[q.P[1] + k] + w[2] * N[q.P[2] + k]), l = Math.hypot(...r) || 1; return r.map(v => v / l); });
        }
      }
      return hit ? { pos: P, idx: X, more: M, nor: Q, z: H } : null;
    }
    // a line with extra points, so that it follows the hill: at most `step` metres apart where the ground isn't flat
    function dense(p, step) {
      const out = [p[0]];
      for (let i = 1; i < p.length; i++) {
        const a = p[i - 1], b = p[i], L = Math.hypot(b[0] - a[0], b[1] - a[1]), m = near(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[0], b[0]), Math.max(a[1], b[1])) ? Math.ceil(L / step) : 1;
        for (let k = 1; k < m; k++) out.push([a[0] + (b[0] - a[0]) * k / m, a[1] + (b[1] - a[1]) * k / m]); out.push(b);
      }
      return out;
    }
    return { any: true, at, ground, decks, soft, top, near, drape, dense, lids: T.lids || [], box: [x0, y0, x1, y1] };
  }
  // a line cut into pieces of at most `step` metres
  function split(p, step) {
    const out = [p[0]];
    for (let i = 1; i < p.length; i++) { const a = p[i - 1], b = p[i], m = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / step)); for (let k = 1; k <= m; k++) out.push(k < m ? [a[0] + (b[0] - a[0]) * k / m, a[1] + (b[1] - a[1]) * k / m] : b); }
    return out;
  }
  return { make, split };
})();
if (typeof module !== 'undefined') module.exports = PARKTERRAIN;
