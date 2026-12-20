/* AR view geometry: pure functions, no DOM, no park data.
 * Shared by the web app and the mobile apps; unit-tested in tests/test_arview.mjs.
 *
 * Frames
 *   ENU world: x east, y north, z up, in metres, relative to the viewer's feet.
 *   Device (W3C DeviceOrientation): x to the right of the screen, y to the top of the
 *   screen, z out of the screen. The back camera looks along device -z.
 *   Map coordinates used by the park packs: x east, y south (so north = -y).
 */
const ARVIEW = (function () {
  const D2R = Math.PI / 180;

  // W3C rotation matrix R = Rz(alpha) * Rx(beta) * Ry(gamma): device -> earth (ENU).
  function deviceToWorld(alpha, beta, gamma) {
    const a = (alpha || 0) * D2R, b = (beta || 0) * D2R, g = (gamma || 0) * D2R;
    const ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b), cg = Math.cos(g), sg = Math.sin(g);
    return [
      [ca * cg - sa * sb * sg, -sa * cb, ca * sg + sa * sb * cg],
      [sa * cg + ca * sb * sg, ca * cb, sa * sg - ca * sb * cg],
      [-cb * sg, sb, cb * cg],
    ];
  }
  const mul = (M, v) => [M[0][0] * v[0] + M[0][1] * v[1] + M[0][2] * v[2], M[1][0] * v[0] + M[1][1] * v[1] + M[1][2] * v[2], M[2][0] * v[0] + M[2][1] * v[1] + M[2][2] * v[2]];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const norm = v => { const l = Math.hypot(v[0], v[1], v[2]) || 1; return [v[0] / l, v[1] / l, v[2] / l]; };
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

  /* Camera axes in ENU for an absolute orientation reading (alpha measured from north)
   * and the screen rotation angle (screen.orientation.angle, degrees). */
  function cameraAxes(alpha, beta, gamma, screenAngle) {
    const R = deviceToWorld(alpha, beta, gamma);
    const t = (screenAngle || 0) * D2R;
    const right = mul(R, [Math.cos(t), -Math.sin(t), 0]);
    const up = mul(R, [Math.sin(t), Math.cos(t), 0]);
    const fwd = mul(R, [0, 0, -1]);
    return { right, up, fwd };
  }

  /* Low-pass filter for camera axes: blend towards the new reading, then re-orthonormalise.
   * k = share of the new reading (0..1). Avoids the jumps of filtering raw Euler angles. */
  function smoothAxes(prev, next, k) {
    if (!prev) return next;
    const mix = (a, b) => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
    const fwd = norm(mix(prev.fwd, next.fwd));
    let up = mix(prev.up, next.up);
    up = norm(cross(cross(fwd, up), fwd));
    const right = norm(cross(fwd, up));
    return { right, up, fwd };
  }

  /* Focal length in screen pixels for a camera video shown with object-fit: cover.
   * longFovDeg is the camera's field of view across the long side of its frame. */
  function focalPx(videoW, videoH, viewW, viewH, longFovDeg) {
    const vw = videoW || viewW, vh = videoH || viewH;
    const fVideo = (Math.max(vw, vh) / 2) / Math.tan((longFovDeg || 68) * D2R / 2);
    return fVideo * Math.max(viewW / vw, viewH / vh);
  }

  /* Project an ENU point (relative to the eye) to screen pixels. Returns null when the point
   * is behind the camera or closer than `near` metres along the view direction. */
  function project(v, axes, f, W, H, near) {
    const z = dot(v, axes.fwd);
    if (z < (near || 0.6)) return null;
    return [W / 2 + dot(v, axes.right) / z * f, H / 2 - dot(v, axes.up) / z * f, z];
  }

  /* Map metres (x east, y south) relative to the viewer -> ENU at a given height. */
  const mapToENU = (dx, dy, h) => [dx, -dy, h || 0];

  /* Nearest point on a polyline. Returns {i, t, d, along, x, y}: segment index, fraction,
   * distance to the path, and distance along the path from its start. */
  function nearestOnPath(path, x, y) {
    let best = { i: 0, t: 0, d: Infinity, along: 0, x: path[0][0], y: path[0][1] };
    let acc = 0;
    for (let i = 1; i < path.length; i++) {
      const a = path[i - 1], b = path[i];
      const dx = b[0] - a[0], dy = b[1] - a[1], L2 = dx * dx + dy * dy, L = Math.sqrt(L2);
      const t = L2 ? Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / L2)) : 0;
      const px = a[0] + dx * t, py = a[1] + dy * t, d = Math.hypot(x - px, y - py);
      if (d < best.d) best = { i: i - 1, t, d, along: acc + L * t, x: px, y: py };
      acc += L;
    }
    return best;
  }

  /* Douglas-Peucker: drop points within `tol` metres of the line through their neighbours (keeps both ends). */
  function simplify(path, tol) {
    if (!path || path.length < 3) return path ? path.slice() : [];
    const keep = new Uint8Array(path.length); keep[0] = keep[path.length - 1] = 1;
    const st = [[0, path.length - 1]];
    while (st.length) {
      const [a, b] = st.pop(); const A = path[a], B = path[b], dx = B[0] - A[0], dy = B[1] - A[1], L2 = dx * dx + dy * dy;
      let m = -1, md = tol;
      for (let i = a + 1; i < b; i++) {
        const P = path[i]; let d;
        if (!L2) d = Math.hypot(P[0] - A[0], P[1] - A[1]);
        else { const t = Math.max(0, Math.min(1, ((P[0] - A[0]) * dx + (P[1] - A[1]) * dy) / L2)); d = Math.hypot(P[0] - A[0] - dx * t, P[1] - A[1] - dy * t); }
        if (d > md) { md = d; m = i; }
      }
      if (m > 0) { keep[m] = 1; st.push([a, m], [m, b]); }
    }
    return path.filter((_, i) => keep[i]);
  }

  /* A walking line that curves through turns the way people walk them, instead of a polyline with sharp corners.
   * The route comes from surveyed walkway centre lines; each corner is replaced by a curve that stays within
   * `dev` metres of the surveyed corner (default 1.5 m, inside any walkway wide enough to walk side by side) and
   * never uses more than half of a straight piece, so straight walkways stay straight and real junctions still turn.
   * Returns a new polyline sampled about every `step` metres along the curves. */
  function smoothPath(path, o) {
    o = o || {};
    const dev = o.dev || 1.5, maxCut = o.maxCut || 9, step = o.step || 0.5;
    const p = simplify((path || []).filter((q, i, a) => !i || Math.hypot(q[0] - a[i - 1][0], q[1] - a[i - 1][1]) > 0.05), o.tol || 0.35);
    if (p.length < 3) return p;
    const seg = []; for (let i = 1; i < p.length; i++) seg.push(Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]));
    const out = [p[0]];
    for (let i = 1; i < p.length - 1; i++) {
      const V = p[i], L1 = seg[i - 1], L2 = seg[i];
      const u1 = [(V[0] - p[i - 1][0]) / L1, (V[1] - p[i - 1][1]) / L1], u2 = [(p[i + 1][0] - V[0]) / L2, (p[i + 1][1] - V[1]) / L2];
      const turn = Math.acos(Math.max(-1, Math.min(1, u1[0] * u2[0] + u1[1] * u2[1])));
      if (turn < 0.05) { out.push(V); continue; }               // under 3 degrees: nothing to round
      const s = Math.sin(turn / 2);
      const d = Math.min(maxCut, L1 / 2, L2 / 2, dev / (0.5 * s)); // quadratic curve bulges 0.5*d*sin(turn/2) off the corner
      const A = [V[0] - u1[0] * d, V[1] - u1[1] * d], B = [V[0] + u2[0] * d, V[1] + u2[1] * d];
      const n = Math.max(2, Math.ceil(2 * d / step));
      for (let k = 0; k <= n; k++) {
        const t = k / n, a = (1 - t) * (1 - t), b = 2 * (1 - t) * t, c = t * t;
        out.push([a * A[0] + b * V[0] + c * B[0], a * A[1] + b * V[1] + c * B[1]]);
      }
    }
    out.push(p[p.length - 1]);
    return out.filter((q, i, a) => !i || Math.hypot(q[0] - a[i - 1][0], q[1] - a[i - 1][1]) > 0.01);
  }

  const pathLength = p => { let m = 0; for (let i = 1; i < p.length; i++) m += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]); return m; };

  /* The part of a route ahead of the viewer, resampled every `step` metres, up to `ahead` metres.
   * Returns {pts: [[x, y, distAlong]], off: distance from viewer to the route, left: metres to the end,
   * at: how far along the whole path the viewer is (so decorations can stay put on the ground as you walk)}. */
  function routeAhead(path, x, y, ahead, step) {
    if (!path || path.length < 2) return { pts: [], off: Infinity, left: 0 };
    step = step || 1;
    const n = nearestOnPath(path, x, y);
    const total = pathLength(path);
    const pts = [];
    let seg = n.i, segStart = 0;
    for (let i = 0; i < seg; i++) segStart += Math.hypot(path[i + 1][0] - path[i][0], path[i + 1][1] - path[i][1]);
    for (let s = n.along; s <= Math.min(total, n.along + ahead) + 1e-6; s += step) {
      while (seg < path.length - 2) {
        const L = Math.hypot(path[seg + 1][0] - path[seg][0], path[seg + 1][1] - path[seg][1]);
        if (s <= segStart + L) break;
        segStart += L; seg++;
      }
      const a = path[seg], b = path[seg + 1];
      const L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      const t = Math.max(0, Math.min(1, (s - segStart) / L));
      pts.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, s - n.along]);
    }
    return { pts, off: n.d, left: Math.max(0, total - n.along), at: n.along };
  }

  /* Compass bearing (degrees clockwise from north) of where the phone points: the camera's
   * forward vector flattened onto the ground, or its up vector when the phone is held flat. */
  function headingDeg(axes) {
    let f = [axes.fwd[0], axes.fwd[1]];
    if (Math.hypot(f[0], f[1]) < 0.35) f = [axes.up[0], axes.up[1]];
    return ((Math.atan2(f[0], f[1]) / D2R) + 360) % 360;
  }

  /* Signed horizontal angle (degrees) from where the phone points to an ENU direction.
   * Positive = to the right. */
  function turnAngle(axes, v) {
    const ht = Math.atan2(v[0], v[1]) / D2R;     // bearing of the target
    let d = ht - headingDeg(axes);
    d = ((d % 360) + 540) % 360 - 180;
    return d;
  }

  /* Heading-up mini map: map metres relative to the viewer (x east, y south) -> pixels, so that
   * the direction the phone points is up. scale = pixels per metre, (cx, cy) = viewer's pixel. */
  function miniMapPoint(dx, dy, heading, scale, cx, cy) {
    const h = heading * D2R, e = dx, n = -dy;
    const right = e * Math.cos(h) - n * Math.sin(h), up = e * Math.sin(h) + n * Math.cos(h);
    return [cx + right * scale, cy - up * scale];
  }

  /* How strongly to draw the ground path for a GPS accuracy (metres): full when good,
   * faded when so-so, hidden (0) when the fix is too loose to place a path on the ground. */
  function pathOpacity(acc) {
    if (!(acc >= 0)) return 0;
    if (acc <= 12) return 1;
    if (acc >= 35) return 0;
    return 1 - 0.7 * (acc - 12) / (35 - 12);
  }


  /* Destination marker (Sergiy 2026-12-20: the line drawn on the ground drifted off the walkways, because phone compasses
   * are often 10-20 degrees off and GPS a few metres, and a ground line shows every bit of that; a mark on the entrance
   * only needs the direction, so it stays on its target far better). top and base are ENU vectors from the eye to a point
   * above the entrance and to the entrance on the ground. Returns null when the entrance is behind the camera, else
   * {x, y, base: [x, y] or null, z, inView}: inView when the marker falls across the screen width, `margin` px inside. */
  function markerSpot(top, base, axes, f, W, H, margin) {
    const t = project(top, axes, f, W, H, 1);
    if (!t) return null;
    const b = project(base, axes, f, W, H, 1), m = margin || 0;
    return { x: t[0], y: t[1], base: b ? [b[0], b[1]] : null, z: t[2], inView: t[0] >= m && t[0] <= W - m };
  }

  /* Pin radius in pixels for a walking distance in metres: larger when close, never tiny far away. */
  const markerSize = d => d <= 30 ? 30 : d >= 300 ? 18 : 30 - 12 * (d - 30) / 270;

  /* Is the straight line from a to b (map metres) blocked by any of the outlines in polys (arrays of [x, y])?
   * The last `skip` metres before b are not checked, because an entrance sits on the edge of its own building,
   * and an outline you stand inside (a queue under a roof) does not count. Survey outlines only, no heights. */
  function sightBlocked(a, b, polys, skip) {
    const L = Math.hypot(b[0] - a[0], b[1] - a[1]); if (L < 1e-6) return false;
    const k = Math.max(0, L - (skip || 0)) / L, e = [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k];
    const x0 = Math.min(a[0], e[0]), x1 = Math.max(a[0], e[0]), y0 = Math.min(a[1], e[1]), y1 = Math.max(a[1], e[1]);
    const crosses = (p, q, r, s) => { const d = (q[0] - p[0]) * (s[1] - r[1]) - (q[1] - p[1]) * (s[0] - r[0]); if (!d) return false;
      const t = ((r[0] - p[0]) * (s[1] - r[1]) - (r[1] - p[1]) * (s[0] - r[0])) / d, u = ((r[0] - p[0]) * (q[1] - p[1]) - (r[1] - p[1]) * (q[0] - p[0])) / d;
      return t >= 0 && t <= 1 && u >= 0 && u <= 1; };
    const inside = (P, x, y) => { let c = false; for (let i = 0, j = P.length - 1; i < P.length; j = i++) { const A = P[i], B = P[j]; if ((A[1] > y) !== (B[1] > y) && x < (B[0] - A[0]) * (y - A[1]) / (B[1] - A[1]) + A[0]) c = !c; } return c; };
    for (const P of polys || []) {
      if (!P || P.length < 3) continue;
      let a0 = Infinity, b0 = Infinity, a1 = -Infinity, b1 = -Infinity;
      for (const q of P) { if (q[0] < a0) a0 = q[0]; if (q[0] > a1) a1 = q[0]; if (q[1] < b0) b0 = q[1]; if (q[1] > b1) b1 = q[1]; }
      if (a1 < x0 || a0 > x1 || b1 < y0 || b0 > y1) continue;
      if (inside(P, a[0], a[1])) continue;
      for (let i = 0, j = P.length - 1; i < P.length; j = i++) if (crosses(a, e, P[j], P[i])) return true;
    }
    return false;
  }

  const turnWord = a => { const b = Math.abs(a); return b < 20 ? 'Straight ahead' : b > 150 ? 'Turn around' : a > 0 ? (b < 60 ? 'Bear right' : 'Turn right') : (b < 60 ? 'Bear left' : 'Turn left'); };

  return { deviceToWorld, cameraAxes, smoothAxes, focalPx, project, mapToENU, nearestOnPath, pathLength, routeAhead, simplify, smoothPath, headingDeg, turnAngle, turnWord, miniMapPoint, pathOpacity, markerSpot, markerSize, sightBlocked };
})();
if (typeof module === 'object' && module.exports) module.exports = ARVIEW;
