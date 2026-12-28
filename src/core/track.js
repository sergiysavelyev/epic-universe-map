/* The up-and-down shape of a coaster track. Pure functions, no DOM, no 3D library.
 * A survey map gives where a track runs but not how high it is, so a park pack can add a height profile:
 *   z:    [[d, metres above ground], ...]  d = distance along the mapped line, from its first point
 *   roll: [[d, degrees], ...]              extra twist along the way (a spin), on top of the banking in turns
 *   inside: [[from, to], ...]          metres of the line that run in a tunnel or a building: nothing is drawn there
 *   switch: d                          a switch where the train changes direction: the line keeps its sharp corner there and
 *                                      is drawn as two tracks that meet, so a side track can start at exactly that point
 * Profiles are estimates (published peak height, ride descriptions, photos); the map line itself never moves.
 * Unit tests: tests/test_track.mjs. Inlined into the app by build.py.
 */
const PARKTRACK = (function () {
  // Smooth height at distance d: a cubic through the points that never overshoots them, so a listed peak is the peak.
  // closed: length of a closed circuit; the end then runs smoothly into the start.
  function heightAt(z, d, closed) {
    let p = z;
    if (closed) {
      d = ((d % closed) + closed) % closed;
      const n = z.length, k = Math.min(2, n);
      p = z.slice(n - k).map(q => [q[0] - closed, q[1]]).concat(z, z.slice(0, k).map(q => [q[0] + closed, q[1]]));
    }
    const n = p.length;
    if (n === 1 || d <= p[0][0]) return p[0][1];
    if (d >= p[n - 1][0]) return p[n - 1][1];
    let i = 0; while (p[i + 1][0] < d) i++;
    const slope = j => (p[j + 1][1] - p[j][1]) / Math.max(1e-6, p[j + 1][0] - p[j][0]);
    const tan = j => {
      if (j <= 0 || j >= n - 1) return 0;
      const a = slope(j - 1), b = slope(j);
      return a * b <= 0 ? 0 : 2 * a * b / (a + b);
    };
    const h = p[i + 1][0] - p[i][0], t = (d - p[i][0]) / h, t2 = t * t, t3 = t2 * t;
    return (2 * t3 - 3 * t2 + 1) * p[i][1] + (t3 - 2 * t2 + t) * h * tan(i) + (3 * t2 - 2 * t3) * p[i + 1][1] + (t3 - t2) * h * tan(i + 1);
  }
  // Extra twist in degrees at distance d (straight lines between points, 0 outside them).
  function rollAt(roll, d) {
    if (!roll || !roll.length || d <= roll[0][0] || d >= roll[roll.length - 1][0]) return 0;
    let i = 0; while (roll[i + 1][0] < d) i++;
    const a = roll[i], b = roll[i + 1];
    return a[1] + (b[1] - a[1]) * (d - a[0]) / Math.max(1e-6, b[0] - a[0]);
  }
  // The pack's settings for a mapped track line, found by its first point; null when the pack has none.
  function specFor(coasters, line) {
    for (const c of coasters || []) for (const t of c.tracks || [])
      if (t.first[0] === line[0][0] && t.first[1] === line[0][1]) return { coaster: c, track: t };
    return null;
  }
  // Places where two tracks cross on the map with less than `gap` metres between them.
  // Each track: { pts: [[x, y, z], ...] }. Used by the tests to keep a profile believable.
  function clashes(a, b, gap, same) {
    const out = [];
    for (let i = 1; i < a.length; i++) for (let j = same ? i + 2 : 1; j < b.length; j++) {
      const p = a[i - 1], q = a[i], r = b[j - 1], s = b[j];
      const dx = q[0] - p[0], dy = q[1] - p[1], ex = s[0] - r[0], ey = s[1] - r[1], den = dx * ey - dy * ex;
      if (Math.abs(den) < 1e-9) continue;
      const t = ((r[0] - p[0]) * ey - (r[1] - p[1]) * ex) / den, u = ((r[0] - p[0]) * dy - (r[1] - p[1]) * dx) / den;
      if (t < 0 || t >= 1 || u < 0 || u >= 1) continue;
      if (same && (i === 1 && j === b.length - 1)) continue;
      const za = p[2] + t * (q[2] - p[2]), zb = r[2] + u * (s[2] - r[2]);
      if (Math.abs(za - zb) < gap) out.push({ x: p[0] + t * dx, y: p[1] + t * dy, za, zb, i, j });
    }
    return out;
  }
  /* A track ready to draw: points every ~step metres, each with its height, the sideways and up directions of the rails,
   * and the speed. x, y are map metres, z is height. The line is only smoothed enough to lose the corners of the
   * whole-metre map points. Rails bank into turns by the speed and the bend; roll adds the pack's extra twist.
   * opt.open: a line with two ends instead of a circuit; opt.bank: the steepest banking, in radians. */
  function layout(line, z, roll, step, opt) {
    const open = !!(opt && opt.open), most = (opt && opt.bank) || 1.2;
    const cum = [0], ring = line.slice(), a0 = ring[0], b0 = ring[ring.length - 1];
    if (!open && (a0[0] !== b0[0] || a0[1] !== b0[1])) ring.push(a0);
    for (let i = 1; i < ring.length; i++) cum.push(cum[i - 1] + Math.hypot(ring[i][0] - ring[i - 1][0], ring[i][1] - ring[i - 1][1]));
    const L = cum[cum.length - 1], n = Math.max(open ? 1 : 8, Math.round(L / (step || 4))), N = open ? n + 1 : n, P = [];
    const at = k => open ? Math.max(0, Math.min(N - 1, k)) : ((k % n) + n) % n;
    for (let k = 0, i = 0; k < N; k++) {
      const d = L * k / n; while (i < ring.length - 2 && cum[i + 1] <= d) i++;
      const u = Math.min(1, (d - cum[i]) / Math.max(1e-9, cum[i + 1] - cum[i]));
      P.push({ d, x: ring[i][0] + u * (ring[i + 1][0] - ring[i][0]), y: ring[i][1] + u * (ring[i + 1][1] - ring[i][1]), z: heightAt(z, d, open ? 0 : L) });
    }
    let sw = -1;   // the sample that stands on the switch
    if (opt && opt.switch !== undefined && !open) {
      const c = ring.reduce((b, q, i) => Math.abs(cum[i] - opt.switch) < Math.abs(cum[b] - opt.switch) ? i : b, 0);
      sw = Math.round(cum[c] / L * n) % n; P[sw].x = ring[c][0]; P[sw].y = ring[c][1];
    }
    for (let pass = 0; pass < 2; pass++) {
      const Q = P.map((q, k) => { if (k === sw || open && (!k || k === N - 1)) return [q.x, q.y]; const a = P[at(k - 1)], b = P[at(k + 1)]; return [(a.x + 2 * q.x + b.x) / 4, (a.y + 2 * q.y + b.y) / 4]; });
      P.forEach((q, k) => { q.x = Q[k][0]; q.y = Q[k][1]; });
    }
    const top = Math.max(...P.map(q => q.z)) + 3, w = Math.max(1, Math.round(8 / (L / n)));
    const bank = P.map((q, k) => {
      const a = P[at(k - w)], b = P[at(k + w)]; if (a === q || b === q || sw >= 0 && Math.min(Math.abs(k - sw), n - Math.abs(k - sw)) <= w + 2) return 0;
      const h1 = Math.atan2(q.y - a.y, q.x - a.x), h2 = Math.atan2(b.y - q.y, b.x - q.x);
      const turn = Math.atan2(Math.sin(h2 - h1), Math.cos(h2 - h1)) / Math.max(1, Math.hypot(b.x - a.x, b.y - a.y) / 2);
      return Math.max(-most, Math.min(most, Math.atan(2 * (top - q.z) * turn)));
    });
    P.forEach((q, k) => {
      const a = P[at(k - 1)], b = P[at(k + 1)]; let t = [b.x - a.x, b.y - a.y, b.z - a.z]; const m = Math.hypot(...t) || 1; t = t.map(v => v / m);
      const f = Math.hypot(t[0], t[1]) || 1, s = [-t[1] / f, t[0] / f, 0];   // sideways, level: towards larger turn angles
      const up = [-t[2] * t[0] / f, -t[2] * t[1] / f, f];                     // square to the track, pointing up
      let lean = 0; for (let j = -2; j <= 2; j++) lean += bank[at(k + j)] / 5;   // ease in and out of turns
      const r = lean + rollAt(roll, q.d) * Math.PI / 180, c = Math.cos(r), e = Math.sin(r);
      q.side = s.map((v, i) => v * c - up[i] * e); q.up = up.map((v, i) => v * c + s[i] * e); q.dir = t;
      q.v = Math.max(6, Math.sqrt(2 * 9.8 * Math.max(0, top - q.z)));
    });
    return { L, n, open, pts: P, sw };
  }
  /* A survey map cuts one track into many short lines, each on its own level. chains() puts them back together: lines
   * whose ends meet within `gap` metres (and only two of them) become one long line, with a height knot in the middle of
   * each piece, so the track rises and falls smoothly instead of stepping at every joint. The map lines do not move.
   * pieces: [{ p: [[x, y], ...], z }]; returns [{ line, z: [[d, height], ...], open, from: [piece index, ...] }]. */
  function chains(pieces, gap) {
    const ends = []; pieces.forEach((t, i) => { const p = t.p; ends.push({ i, e: 0, q: p[0] }, { i, e: 1, q: p[p.length - 1] }); });
    const grp = ends.map((_, k) => k), root = k => { while (grp[k] !== k) k = grp[k] = grp[grp[k]]; return k; };
    for (let a = 0; a < ends.length; a++) for (let b = a + 1; b < ends.length; b++)
      if (ends[a].i !== ends[b].i && Math.hypot(ends[a].q[0] - ends[b].q[0], ends[a].q[1] - ends[b].q[1]) < gap) grp[root(a)] = root(b);
    const J = {}; ends.forEach((e, k) => { (J[root(k)] = J[root(k)] || []).push(k); });
    const mean = (ks, f) => ks.reduce((s, k) => s + f(ends[k]), 0) / ks.length;
    const node = ends.map((e, k) => { const g = J[root(k)]; return { x: mean(g, q => q.q[0]), y: mean(g, q => q.q[1]), z: mean(g, q => pieces[q.i].z), next: g.length === 2 && ends[g[0]].i !== ends[g[1]].i ? g[g[0] === k ? 1 : 0] : -1 }; });
    const used = pieces.map(() => false), out = [];
    const walk = start => {   // start = the end we enter the first piece by
      const seq = []; let k = start;
      while (k >= 0 && !used[ends[k].i]) { used[ends[k].i] = true; seq.push(k); k = node[k ^ 1].next; }
      const closed = k === start && seq.length > 1, line = [], z = []; let d = 0;
      const add = q => { const l = line[line.length - 1]; if (l) { const s = Math.hypot(q[0] - l[0], q[1] - l[1]); if (s < 0.01) return; d += s; } line.push(q); };
      seq.forEach((s, n) => {
        const t = pieces[ends[s].i], p = ends[s].e ? t.p.slice().reverse() : t.p.slice(); p[0] = [node[s].x, node[s].y]; p[p.length - 1] = [node[s ^ 1].x, node[s ^ 1].y];
        const d0 = d; if (!n && !closed) z.push([0, node[s].z]);
        p.forEach(add); if (d - d0 > 0.5) z.push([(d0 + d) / 2, t.z]);
      });
      const last = seq[seq.length - 1] ^ 1; if (!closed) z.push([d, node[last].z]);
      const zz = z.filter((q, n) => !n || q[0] - z[n - 1][0] > 0.05);
      if (line.length > 1) out.push({ line, z: zz, open: !closed, from: seq.map(s => ends[s].i) });
    };
    ends.forEach((e, k) => { if (!used[e.i] && node[k].next < 0) walk(k); });
    ends.forEach((e, k) => { if (!used[e.i]) walk(k); });
    return out;
  }
  // Is distance d (metres) in one of the pack's `inside` stretches? A stretch may run over the start of a circuit: [from, to] with from > to.
  const isInside = (inside, d) => (inside || []).some(r => r[0] <= r[1] ? d > r[0] && d < r[1] : d > r[0] || d < r[1]);
  // The point at distance d along a layout, between its two neighbours.
  function pointAt(lay, d) {
    const N = lay.pts.length, f = (lay.open ? Math.max(0, Math.min(lay.L, d)) : ((d % lay.L) + lay.L) % lay.L) / lay.L * lay.n, i = Math.min(Math.floor(f), lay.open ? N - 2 : N - 1), u = f - i;
    const a = lay.pts[i], b = lay.pts[(i + 1) % N], m = (p, q) => p + (q - p) * u, v = k => a[k].map((p, j) => m(p, b[k][j]));
    return { d, x: m(a.x, b.x), y: m(a.y, b.y), z: m(a.z, b.z), side: v('side'), up: v('up'), dir: v('dir') };
  }
  /* The stretches of a layout that show: everything but `inside`. Each is a list of points from one mouth to the next (the
   * layout's own points, plus one exactly at each mouth). A circuit's stretch may run over the start: then its d goes past L. */
  function showing(lay, inside) {
    const L = lay.L, cut = (inside || []).filter(r => r[0] !== r[1]), sw = lay.sw >= 0 ? lay.pts[lay.sw].d : -1;
    if (!cut.length && sw < 0) return null;
    const ends = [...new Set(cut.flat().map(d => lay.open ? Math.max(0, Math.min(L, d)) : ((d % L) + L) % L).concat(lay.open ? [0, L] : [], sw < 0 ? [] : [sw]))].sort((a, b) => a - b), out = [];
    const face = (q, r) => Object.assign(q, { side: r.side, up: r.up, dir: r.dir });   // at a switch each track keeps its own direction
    const spans = ends.map((a, i) => i + 1 < ends.length ? [a, ends[i + 1]] : lay.open ? null : [a, ends[0] + L]).filter(Boolean);
    for (const [a, b] of spans) {
      if (b - a < 1 || isInside(cut, ((a + b) / 2) % L)) continue;
      const P = [pointAt(lay, a)], s = L / lay.n;
      for (let k = Math.ceil((a + 0.8) / s); k * s < b - 0.8; k++) P.push(Object.assign({}, lay.pts[k % lay.pts.length], { d: k * s }));
      P.push(lay.open ? pointAt(lay, b) : Object.assign(pointAt(lay, b), { d: b }));
      if (sw >= 0 && P.length > 2) { if (a === sw) face(P[0], P[1]); if (b % L === sw) face(P[P.length - 1], P[P.length - 2]); }
      out.push(P);
    }
    return out;
  }
  // Seconds from the start of the lap to each point of a layout. slow: [from, to] metres run at walking pace (station).
  function clock(lay, slow) {
    const t = [0], ds = lay.L / lay.n;
    const crawl = d => slow && (slow[0] <= slow[1] ? d >= slow[0] && d <= slow[1] : d >= slow[0] || d <= slow[1]);
    for (let k = 0; k < lay.n; k++) t.push(t[k] + ds / (crawl(lay.pts[k].d) ? 3 : lay.pts[k].v));
    return t;
  }
  // Distance along the lap, 0..1, at a time in seconds (laps repeat).
  function lapAt(times, sec) {
    const T = times[times.length - 1], s = ((sec % T) + T) % T; let a = 0, b = times.length - 1;
    while (b - a > 1) { const m = (a + b) >> 1; if (times[m] <= s) a = m; else b = m; }
    return (a + (s - times[a]) / Math.max(1e-6, times[b] - times[a])) / (times.length - 1);
  }
  // Where the front of a train of `len` metres stands when the ride is not running, 0..1 along the lap: in the middle of the station.
  function rest(lay, slow, len) {
    if (!slow) return 0;
    const span = slow[1] - slow[0] + (slow[0] <= slow[1] ? 0 : lay.L), d = slow[0] + span / 2 + len / 2;
    return (d % lay.L) / lay.L;
  }
  return { heightAt, rollAt, specFor, clashes, layout, isInside, pointAt, showing, chains, clock, lapAt, rest };
})();
if (typeof module !== 'undefined' && module.exports) module.exports = PARKTRACK;
