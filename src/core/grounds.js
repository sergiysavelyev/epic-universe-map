/* The ground round a park's hotels (pack grounds.json, made by tools/osm-extract/extract.py): planting, parking lots, squares, pools, roads, walks and
 * small buildings that the 3D model leaves out. Pure geometry in map metres, no UI and no three.js: the page turns it into meshes.
 * A line is a string "x,y dx,dy dx,dy ..." in decimetres. */
const PARKGROUNDS = (() => {
  function line(s) {
    const p = s.split(' ').map(v => v.split(',').map(Number));
    for (let i = 1; i < p.length; i++) { p[i][0] += p[i - 1][0]; p[i][1] += p[i - 1][1]; }
    return p.map(v => [v[0] / 10, v[1] / 10]);
  }
  // One flat strip per line, all in one list of triangles: rows = [[width, line, ends], ...]. Corners are mitred, a sharp bend is cut at twice the width.
  // ends: 1 = the start runs off the drawn area, 2 = the end does, 3 = both; the strip fades out there over the last FADE metres. alpha = how solid each point is.
  const FADE = 70;
  function faded(p, ends) {   // the line with a point more where the fade begins, and how solid each point is
    const at = [0]; for (let i = 1; i < p.length; i++) at.push(at[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]));
    const L = at[at.length - 1], f = Math.min(FADE, ends === 3 ? L / 2 : L), a = d => Math.min(1, ends & 1 ? d / f : 1, ends & 2 ? (L - d) / f : 1), out = [p[0]], al = [a(0)];
    for (let i = 1; i < p.length; i++) {
      for (const d of new Set([ends & 1 ? f : -1, ends & 2 ? L - f : -1])) if (d > at[i - 1] + 0.1 && d < at[i] - 0.1) {
        const k = (d - at[i - 1]) / (at[i] - at[i - 1]); out.push([p[i - 1][0] + (p[i][0] - p[i - 1][0]) * k, p[i - 1][1] + (p[i][1] - p[i - 1][1]) * k]); al.push(1);
      }
      out.push(p[i]); al.push(a(at[i]));
    }
    return [out, al];
  }
  function strips(rows, more) {
    const pos = [], idx = [], alpha = [];
    for (const [w, s, ends] of rows) {
      const raw = typeof s === 'string' ? line(s) : s, [p, al] = ends && raw.length > 1 ? faded(raw, ends) : [raw, null], h = (w + (more || 0)) / 2, n = p.length, o = pos.length / 2;
      if (n < 2) continue;
      const dir = i => { const a = p[i], b = p[i + 1], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [(b[0] - a[0]) / l, (b[1] - a[1]) / l]; };
      for (let i = 0; i < n; i++) {
        const a = dir(Math.max(0, i - 1)), b = dir(Math.min(n - 2, i)); let x = -(a[1] + b[1]), y = a[0] + b[0]; const l = Math.hypot(x, y);
        if (l < 0.05) { x = -b[1]; y = b[0]; } else { x /= l; y /= l; }
        const k = h / Math.max(0.5, x * -b[1] + y * b[0]);
        pos.push(p[i][0] + x * k, p[i][1] + y * k, p[i][0] - x * k, p[i][1] - y * k); alpha.push(al ? al[i] : 1, al ? al[i] : 1);
        if (i) { const q = o + i * 2; idx.push(q - 2, q - 1, q, q - 1, q + 1, q); }
      }
    }
    return { pos, idx, alpha };
  }
  function rim(p) {   // convex outline, same direction as a ring of positive area
    const q = p.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]), half = l => {
      const h = [];
      for (const v of l) {
        while (h.length > 1 && (h[h.length - 1][0] - h[h.length - 2][0]) * (v[1] - h[h.length - 2][1]) - (h[h.length - 1][1] - h[h.length - 2][1]) * (v[0] - h[h.length - 2][0]) <= 0) h.pop();
        h.push(v);
      }
      return h.slice(0, -1);
    };
    return [...half(q), ...half(q.reverse())];
  }
  /* Small buildings: a plain wall round the outline and a roof that rises to its middle. Returns triangles as x, height, y with a colour number
   * per corner (0 wall, 1 roof, 2 shaded roof). open = a roof on posts (its walls are left out and posts stand on the corners).
   * fill(points) cuts an outline into triangles: long or bent outlines, such as a covered walk, get a flat roof with it. */
  function huts(list, wall, rise, open, fill) {
    const pos = [], col = [];
    const tri = (a, b, c, k) => { pos.push(...a, ...b, ...c); col.push(k, k, k); };
    for (const s of list) {
      let p = line(s), A = 0, cx = 0, cy = 0; const n = p.length;
      if (n < 3) continue;
      for (let i = 0; i < n; i++) { const a = p[i], b = p[(i + 1) % n], c = a[0] * b[1] - b[0] * a[1]; A += c / 2; cx += (a[0] + b[0]) * c; cy += (a[1] + b[1]) * c; }
      if (Math.abs(A) < 1) continue;
      cx /= 6 * A; cy /= 6 * A; if (A < 0) p = p.reverse();
      let near = Infinity, far = 0, bent = false, roof = p;
      const hull = rim(p); let H = 0;
      hull.forEach((a, i) => { const b = hull[(i + 1) % hull.length]; H += (a[0] * b[1] - b[0] * a[1]) / 2; });
      if (H < Math.abs(A) * 1.35) roof = hull;   // small notches in the walls stay under one simple roof
      for (let i = 0; i < roof.length; i++) {
        const a = roof[i], b = roof[(i + 1) % roof.length], c = (a[0] - cx) * (b[1] - cy) - (b[0] - cx) * (a[1] - cy), l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
        if (c < 0) bent = true;
        near = Math.min(near, Math.abs(c) / l); far = Math.max(far, Math.hypot(a[0] - cx, a[1] - cy));
      }
      const level = !!fill && (bent || far > 5 * near);
      const top = wall + Math.min(rise, Math.sqrt(Math.abs(A)) * 0.28), e = 1 + 1.2 / Math.sqrt(Math.abs(A)), out = q => [cx + (q[0] - cx) * e, wall, cy + (q[1] - cy) * e];
      for (let i = 0; i < n; i++) {
        const a = p[i], b = p[(i + 1) % n];
        if (!open) { tri([a[0], 0, a[1]], [a[0], wall, a[1]], [b[0], wall, b[1]], 0); tri([a[0], 0, a[1]], [b[0], wall, b[1]], [b[0], 0, b[1]], 0); }
        else if (Math.hypot(a[0] - b[0], a[1] - b[1]) > 1.5) for (const [x, y] of [[0.12, 0], [0, 0.12]]) { const u = [a[0] - x, 0, a[1] - y], v = [a[0] + x, 0, a[1] + y], u1 = [u[0], wall, u[2]], v1 = [v[0], wall, v[2]]; tri(u, u1, v1, 0); tri(u, v1, v, 0); }
        if (level) { const h = wall + 0.5; tri([a[0], wall, a[1]], [a[0], h, a[1]], [b[0], h, b[1]], 2); tri([a[0], wall, a[1]], [b[0], h, b[1]], [b[0], wall, b[1]], 2); }
      }
      if (!level) roof.forEach((a, i) => { const b = roof[(i + 1) % roof.length]; tri(out(a), [cx, top, cy], out(b), b[0] - a[0] > 0 ? 2 : 1); });
      if (level) for (const f of fill(p)) {
        const [a, b, c] = f.map(i => p[i]), up = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0, at = q => [q[0], wall + 0.5, q[1]];
        tri(at(a), at(up ? b : c), at(up ? c : b), 1);
      }
    }
    return { pos, col };
  }
  // The look of a small building: the first of styles = [{ box: [x0, y0, x1, y1], wall, roof, shade }] whose box holds its first corner
  const styleAt = (styles, s) => { const [x, y] = line(s)[0]; return Math.max(-1, (styles || []).findIndex(q => !q.box || (x >= q.box[0] && x <= q.box[2] && y >= q.box[1] && y <= q.box[3]))); };
  return { line, strips, huts, styleAt };
})();
if (typeof module !== 'undefined' && module.exports) module.exports = PARKGROUNDS;
