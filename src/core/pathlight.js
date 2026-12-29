/* Light on the walks after dark, for parks whose street lamps are (nearly) not mapped. Pure functions, no DOM, no 3D library.
 * It says only "this walk is lit": spots of light on mapped walks, never a lamp post, because nobody surveyed where the posts are.
 *   spots(walks, o)  walks = [[[x, y], ...], ...] map metres
 *     step   metres between spots along a walk
 *     gap    a spot this close to an earlier one is left out (walks that run side by side or cross)
 *     lamps  mapped lamps [{ x, y }]: they light their own surroundings, so no spot within `lampR` metres of one
 *     ok     (x, y) => false where there should be no light (outside the park, inside a building) */
const PARKPATHLIGHT = (() => {
  function spots(walks, o) {
    const step = o.step || 14, gap = o.gap || step * 0.75, lampR = o.lampR || 12, out = [], cell = new Map(), key = (x, y) => Math.floor(x / gap) + ',' + Math.floor(y / gap);
    const near = (x, y) => { for (let i = -1; i < 2; i++) for (let j = -1; j < 2; j++) for (const q of cell.get(key(x + i * gap, y + j * gap)) || []) if (Math.hypot(q[0] - x, q[1] - y) < gap) return true; return false; };
    for (const w of walks) {
      let left = step / 2;
      for (let i = 1; i < w.length; i++) {
        const a = w[i - 1], b = w[i], l = Math.hypot(b[0] - a[0], b[1] - a[1]);
        let d = left;
        for (; d <= l; d += step) {
          const x = a[0] + (b[0] - a[0]) * d / l, y = a[1] + (b[1] - a[1]) * d / l;
          if (near(x, y) || (o.lamps || []).some(q => Math.hypot(q.x - x, q.y - y) < lampR) || (o.ok && !o.ok(x, y))) continue;
          const k = key(x, y); if (!cell.has(k)) cell.set(k, []); cell.get(k).push([x, y]); out.push([x, y]);
        }
        left = d - l;
      }
    }
    return out;
  }
  return { spots };
})();
if (typeof module !== 'undefined' && module.exports) module.exports = PARKPATHLIGHT;
