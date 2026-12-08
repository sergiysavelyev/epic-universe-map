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

  const pathLength = p => { let m = 0; for (let i = 1; i < p.length; i++) m += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]); return m; };

  /* The part of a route ahead of the viewer, resampled every `step` metres, up to `ahead` metres.
   * Returns {pts: [[x, y, distAlong]], off: distance from viewer to the route, left: metres to the end}. */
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
    return { pts, off: n.d, left: Math.max(0, total - n.along) };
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

  const turnWord = a => { const b = Math.abs(a); return b < 20 ? 'Straight ahead' : b > 150 ? 'Turn around' : a > 0 ? (b < 60 ? 'Bear right' : 'Turn right') : (b < 60 ? 'Bear left' : 'Turn left'); };

  return { deviceToWorld, cameraAxes, smoothAxes, focalPx, project, mapToENU, nearestOnPath, pathLength, routeAhead, headingDeg, turnAngle, turnWord, miniMapPoint, pathOpacity };
})();
if (typeof module === 'object' && module.exports) module.exports = ARVIEW;
