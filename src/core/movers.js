/* Vehicles that run along a mapped line: ride trucks, a railway, rafts. Pure functions, no DOM, no 3D library.
 * A park pack lists them in parks/<park>/movers.json:
 *   line   [[x, y], ...] map metres, from OpenStreetMap (tools/osm-extract/movers.py); loop: the end joins the start
 *   shuttle: true = one vehicle or train that goes to the end of an open line and straight back without turning round,
 *          like a double-ended ferry; wait = seconds at each end
 *   speed  metres a second between stops; stops: [{ at: [x, y], wait: seconds }] = where the front stands still
 *   units  how many run; first: metres along the line where the first one starts (the others follow at even gaps)
 *   heights { at: [x, y], z: [[metres from it, height], ...] } for a line that climbs, such as a cable car (z when it is level)
 *   fade   [x, y] = where the line leaves the map: vehicles shrink away over the last metres and grow back on the way in
 *          a third number is how far from that point they are gone (6 m when not given); 'ends' = at both ends of an open line
 *   ground true = z counts from the hill under the vehicle (parks with a terrain.json)
 *   cars   [[shape, length], ...] front to back; the shapes are plain blocks and cylinders (movers.json `shapes`)
 *   ride   id of the attraction they belong to (attractions.json): they stop while it is closed; null = follows the park's hours
 * Speeds and waits are illustrative: this shows how the ride moves, not where a real vehicle is.
 * Unit tests: tests/test_movers.mjs. Inlined into the app by build.py.
 */
const PARKMOVERS = (() => {
  // The line with its corners rounded the way the model rounds its roads and rails (two rounds of corner cutting).
  function round(p, loop) {
    for (let k = 0; k < 2; k++) {
      const q = loop ? [] : [p[0]], n = p.length;
      for (let i = 0; i < (loop ? n : n - 1); i++) { const a = p[i], b = p[(i + 1) % n]; q.push([a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25], [a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75]); }
      if (!loop) q.push(p[n - 1]);
      p = q;
    }
    return p;
  }
  function path(line, loop) {
    const p = round(line, loop); if (loop) p.push(p[0]);
    const d = [0]; for (let i = 1; i < p.length; i++) d.push(d[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]));
    return { p, d, L: d[d.length - 1], loop: !!loop };
  }
  // The point d metres along the line (laps repeat on a loop; an open line ends at its ends).
  function at(path, d) {
    const { p, d: D, L } = path; d = path.loop ? ((d % L) + L) % L : Math.max(0, Math.min(L, d));
    let a = 0, b = D.length - 1; while (b - a > 1) { const m = (a + b) >> 1; if (D[m] <= d) a = m; else b = m; }
    const t = (d - D[a]) / Math.max(1e-9, D[b] - D[a]);
    return [p[a][0] + (p[b][0] - p[a][0]) * t, p[a][1] + (p[b][1] - p[a][1]) * t];
  }
  function nearest(path, q) {
    let best = [Infinity, 0];
    for (let i = 1; i < path.p.length; i++) {
      const a = path.p[i - 1], b = path.p[i], ux = b[0] - a[0], uy = b[1] - a[1], l = ux * ux + uy * uy || 1e-9, t = Math.max(0, Math.min(1, ((q[0] - a[0]) * ux + (q[1] - a[1]) * uy) / l));
      const s = Math.hypot(a[0] + ux * t - q[0], a[1] + uy * t - q[1]); if (s < best[0]) best = [s, path.d[i - 1] + Math.sqrt(l) * t];
    }
    return best[1];
  }
  /* The part of a line from the spot nearest a to the spot nearest b, as map points in that order (the shorter way round on a
   * loop): what a passenger rides between two stops. */
  function between(line, loop, a, b) {
    const pa = path(line, loop), da = nearest(pa, a), db = nearest(pa, b), r = v => Math.round(v * 10) / 10, out = [];
    let len = db - da; if (pa.loop && Math.abs(len) > pa.L / 2) len -= Math.sign(len) * pa.L;
    const n = Math.max(1, Math.ceil(Math.abs(len) / 6)); for (let i = 0; i <= n; i++) out.push(at(pa, da + len * i / n).map(r));
    return out;
  }
  // A lap as [seconds, metres] knots: it eases off before a stop, stands, and eases away again.
  function plan(m) {
    if (m.shuttle) {   // out and back: metres run from one end stop to the other (run) and back to 2 x run
      const pa = path(m.line, false), half = m.cars.reduce((a, c) => a + c[1], 0) * (m.scale || 1) / 2, run = Math.max(1, pa.L - 2 * half), v = m.speed || 3, brake = Math.min(v * v / 0.2, run / 6), k = [[0, 0]], add = (sec, d) => k.push([k[k.length - 1][0] + sec, d]);
      for (const o of [0, run]) {
        add(m.wait || 0, o); for (let i = 1; i <= 4; i++) add(brake * (2 * i - 1) / 16 / (v * (2 * i - 0.4) / 9), o + brake * i * i / 16);
        add((run - 2 * brake) / v, o + run - brake); for (let i = 3; i >= 0; i--) add(brake * (2 * i + 1) / 16 / (v * (2 * i + 1.6) / 9), o + run - brake * i * i / 16);
      }
      return { path: Object.assign({}, pa, { L: 2 * run }), line: pa, half, run, knots: k, T: k[k.length - 1][0] };
    }
    const pa = path(m.line, m.loop), v = m.speed || 5, brake = Math.min(v * v / 1.2, pa.L / 8), stops = (m.stops || []).map(s => ({ d: nearest(pa, s.at), wait: s.wait || 0 })).sort((a, b) => a.d - b.d), k = [[0, 0]];
    const go = (d, speed) => { const l = k[k.length - 1]; if (d > l[1] + 1e-6) k.push([l[0] + (d - l[1]) / speed, d]); };
    for (const s of stops) {
      go(s.d - brake, v); for (let i = 3; i >= 0; i--) go(s.d - brake * i * i / 16, v * (2 * i + 1.6) / 9);
      const l = k[k.length - 1]; k.push([l[0] + s.wait, l[1]]);
      for (let i = 1; i <= 4; i++) go(Math.min(pa.L, s.d + brake * i * i / 16), v * (2 * i - 0.4) / 9);
    }
    go(pa.L, v);
    return { path: pa, knots: k, T: k[k.length - 1][0] };
  }
  const lerp = (k, x, i, o) => { let a = 0, b = k.length - 1; while (b - a > 1) { const m = (a + b) >> 1; if (k[m][i] <= x) a = m; else b = m; } return k[a][o] + (k[b][o] - k[a][o]) * (x - k[a][i]) / Math.max(1e-9, k[b][i] - k[a][i]); };
  // Metres along the lap of the front of unit n at t seconds. t = null: the ride is not running, so the units stand in
  // a row behind its first stop (with no stop on the line, where they start).
  function front(plan, m, n, t) {
    if (t === null && m.shuttle) return (m.first || 0) < plan.run ? 0 : plan.run;   // tied up at the dock it starts from
    if (t === null) {
      if (m.stops && m.stops.length) { const L = plan.path.L, len = m.cars.reduce((a, c) => a + c[1], 0) * (m.scale || 1), d = nearest(plan.path, m.stops[0].at) - n * (len + 2); return ((d % L) + L) % L; }
      t = 0;
    }
    const T0 = m.first ? lerp(plan.knots, m.first % plan.path.L, 1, 0) : 0, s = T0 + t + n * plan.T / (m.units || 1);
    return lerp(plan.knots, ((s % plan.T) + plan.T) % plan.T, 0, 1);
  }
  // How high a vehicle runs at a point, and how much of it shows near the edge of the map.
  function height(m, x, y) {
    const h = m.heights; if (!h) return m.z || 0;
    const d = Math.hypot(x - h.at[0], y - h.at[1]), k = h.z, n = k.length;
    if (d <= k[0][0]) return k[0][1];
    for (let i = 1; i < n; i++) if (d <= k[i][0]) return k[i - 1][1] + (k[i][1] - k[i - 1][1]) * (d - k[i - 1][0]) / (k[i][0] - k[i - 1][0]);
    return k[n - 1][1];
  }
  const shown = (m, x, y) => m.fade === 'ends' ? Math.max(0.001, Math.min(1, (Math.min(...[m.line[0], m.line[m.line.length - 1]].map(q => Math.hypot(x - q[0], y - q[1]))) - 3) / 14)) : m.fade ? Math.max(0.001, Math.min(1, (Math.hypot(x - m.fade[0], y - m.fade[1]) - (m.fade[2] || 6)) / 14)) : 1;
  // Every car of unit n at t seconds: { shape, x, y, z, k, dx, dy } = its middle, height, size share and the way it points (it stands on the line at two points).
  function cars(plan, m, n, t) {
    let d = front(plan, m, n, t); const out = [];
    if (m.shuttle) {
      const c = plan.half + (d <= plan.run ? d : 2 * plan.run - d); let e = c + plan.half;
      for (const [shape, l0] of m.cars) {
        const len = l0 * (m.scale || 1), a = at(plan.line, e - len * 0.2), b = at(plan.line, e - len * 0.8), l = Math.hypot(a[0] - b[0], a[1] - b[1]) || 1, x = (a[0] + b[0]) / 2, y = (a[1] + b[1]) / 2;
        out.push({ shape, x, y, z: height(m, x, y), k: shown(m, x, y), dx: (a[0] - b[0]) / l, dy: (a[1] - b[1]) / l }); e -= len;
      }
      return out;
    }
    for (const [shape, len] of m.cars) {
      const a = at(plan.path, d - len * 0.2), b = at(plan.path, d - len * 0.8), l = Math.hypot(a[0] - b[0], a[1] - b[1]) || 1;
      const x = (a[0] + b[0]) / 2, y = (a[1] + b[1]) / 2;
      out.push({ shape, x, y, z: height(m, x, y), k: shown(m, x, y), dx: (a[0] - b[0]) / l, dy: (a[1] - b[1]) / l }); d -= len;
    }
    return out;
  }
  return { path, at, nearest, between, plan, front, height, cars };
})();
if (typeof module !== 'undefined' && module.exports) module.exports = PARKMOVERS;
