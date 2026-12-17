/* Telling places with the same name apart (two Starbucks, several restrooms): pure functions, no DOM.
 * Each place that shares its name gets "<name> by <nearest landmark>", using the nearest landmark that is closer to
 * it than to any of its namesakes; if none works, "<name> (<compass side>)". A park pack may set its own labels.
 * Unit tests: tests/test_names.mjs. Inlined into the app by build.py (/*__NAMES_CORE__*\/).
 */
const PARKNAMES = (function () {
  const norm = s => String(s || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
  const dist = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]);
  const SIDES = ['east', 'north-east', 'north', 'north-west', 'west', 'south-west', 'south', 'south-east'];
  // map y grows to the south
  const side = (dx, dy) => SIDES[((Math.round(Math.atan2(-dy, dx) / (Math.PI / 4)) % 8) + 8) % 8];
  const keyOf = (n, xy) => norm(n) + '@' + Math.round(xy[0]) + ',' + Math.round(xy[1]);

  /* items: [{ n, xy }] places to label; anchors: [{ n, xy }] landmarks (rides, restaurants, statues...).
   * o = { maxM: furthest landmark to use (map metres, default 150), overrides: { 'name@x,y' (rounded): label } }
   * Returns labels in item order; names that are not shared come back unchanged. */
  function distinct(items, anchors, o) {
    o = o || {};
    const maxM = o.maxM || 150, ov = o.overrides || {};
    const out = (items || []).map(it => it.n);
    const groups = {};
    (items || []).forEach((it, i) => { const k = norm(it.n); if (k && Array.isArray(it.xy)) (groups[k] = groups[k] || []).push(i); });
    const dup = new Set(Object.keys(groups).filter(k => groups[k].length > 1));
    const ok = (anchors || []).filter(a => a && a.n && Array.isArray(a.xy) && !dup.has(norm(a.n)));
    for (const k of dup) {
      const g = groups[k];
      for (const i of g) {
        const it = items[i], own = ov[keyOf(it.n, it.xy)];
        if (own) { out[i] = own; continue; }
        const c = ok.filter(a => norm(a.n) !== k).map(a => ({ a, m: dist(a.xy, it.xy) })).filter(x => x.m <= maxM)
          .sort((x, y) => x.m - y.m).find(x => g.every(j => j === i || dist(x.a.xy, items[j].xy) > x.m));
        if (c) out[i] = `${it.n} by ${c.a.n}`;
      }
      // still the same label twice (or no landmark): the compass side from the middle of the group
      const seen = {};
      g.forEach(i => { const l = norm(out[i]); (seen[l] = seen[l] || []).push(i); });
      for (const l in seen) {
        const s = seen[l];
        if (s.length < 2) continue;
        const cx = s.reduce((a, i) => a + items[i].xy[0], 0) / s.length, cy = s.reduce((a, i) => a + items[i].xy[1], 0) / s.length;
        const lab = s.map(i => `${out[i]} (${side(items[i].xy[0] - cx, items[i].xy[1] - cy)})`);
        s.forEach((i, j) => { out[i] = new Set(lab.map(norm)).size === lab.length ? lab[j] : `${out[i]} (${j + 1})`; });
      }
    }
    return out;
  }
  return { norm, keyOf, distinct };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKNAMES;
