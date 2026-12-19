/* Following your walking route: pure functions, no DOM, no park data.
 * While you walk to your next stop the map line starts where you are: the part you have already walked is cut off,
 * and when you leave the line (another path, a wrong turn) it asks for a new route from where you are.
 * Paths are [[x, y], ...] in map metres. Sergiy 2026-12-19: "the navigation line behind me needs to vanish, also
 * route must readjust based on my location".
 */
const PARKFOLLOW = (function () {
  const TOL = 18;      // metres off the line before it counts as left (GPS in a park is often 5-15 m off)
  const TOL_MAX = 40;  // a poor fix widens the tolerance, up to this
  const DONE_M = 3;    // less than this left: you are there

  // a new route to follow (the full path from the last re-route); j = the segment reached so far
  function start(path) { return { path: (path || []).map(p => [p[0], p[1]]), j: 0, last: null }; }

  // nearest point on segment i of the path
  function onSeg(path, i, x, y) {
    const a = path[i], b = path[i + 1], dx = b[0] - a[0], dy = b[1] - a[1], L2 = dx * dx + dy * dy;
    const t = L2 ? Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / L2)) : 0;
    const px = a[0] + dx * t, py = a[1] + dy * t;
    return { i, t, d: Math.hypot(x - px, y - py), x: px, y: py };
  }

  const lengthOf = p => { let m = 0; for (let i = 1; i < p.length; i++) m += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]); return m; };

  /* One GPS fix (x, y, accuracy in metres). Returns { st, path, left, off, reroute, moved }:
   *   path     the line still ahead, starting at the point of the route nearest to you ([] once you are there)
   *   left     metres still to walk along it; off = metres you are from the line
   *   reroute  true when you are off the line by more than the tolerance (ask for a route from where you are)
   *   moved    true when the line ahead changed since the last fix (redraw it)
   * The cut only moves forward, so GPS jitter near a corner never brings back a piece already walked; a path that
   * passes near itself is matched from the part reached so far on. */
  function step(st, x, y, acc, o) {
    o = o || {};
    const path = st.path, tol = Math.max(o.tol || TOL, Math.min(o.tolMax || TOL_MAX, acc || 0));
    if (!path || path.length < 2) return { st, path: [], left: 0, off: Infinity, reroute: true, moved: false };
    let best = null;
    // from one segment back (jitter) to the end
    for (let i = Math.max(0, st.j - 1); i < path.length - 1; i++) { const n = onSeg(path, i, x, y); if (!best || n.d < best.d - 1e-9) best = n; }
    if (best.d > tol) return { st, path: cut(path, st), left: lengthOf(cut(path, st)), off: best.d, reroute: true, moved: false };
    // never move the cut back
    if (best.i < st.j || (best.i === st.j && st.last && st.last.i === st.j && best.t < st.last.t)) best = st.last || onSeg(path, st.j, path[st.j][0], path[st.j][1]);
    const ns = { path, j: best.i, last: { i: best.i, t: best.t, x: best.x, y: best.y } };
    const ahead = cut(path, ns), left = lengthOf(ahead);
    const out = left < DONE_M ? [] : ahead;
    const moved = !st.last || Math.hypot(st.last.x - best.x, st.last.y - best.y) > 0.5 || (out.length === 0) !== (st.done === true);
    ns.done = out.length === 0;
    return { st: ns, path: out, left, off: best.d, reroute: false, moved };
  }

  // the path from the cut point on
  function cut(path, st) {
    if (!st.last) return path.slice();
    const p = [[st.last.x, st.last.y]].concat(path.slice(st.last.i + 1));
    // drop a first piece shorter than 1 cm (the cut sits on a corner)
    if (p.length > 2 && Math.hypot(p[1][0] - p[0][0], p[1][1] - p[0][1]) < 0.01) p.splice(1, 1);
    return p;
  }

  return { TOL, TOL_MAX, DONE_M, start, step, lengthOf };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKFOLLOW;
