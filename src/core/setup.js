/* Visit setup core: which stops the visitor wants and how they arrive.
 * Pure functions, no DOM. Park specifics (attractions, presets, arrival modes) come from the
 * park pack passed in. Unit-tested in tests/test_setup.mjs.
 *
 * A setup is { v: 1, rides: [id], arrival: modeId, riderIn: number|null }.
 * "rides" holds every chosen stop id: rides, shows and the meal break.
 */
const PLANSETUP = (function () {
  const VERSION = 1;

  // "10:00 AM" -> 600
  function toMin(s) {
    const m = String(s).match(/(\d+):(\d+)\s*(AM|PM)/i); if (!m) return null;
    let h = +m[1] % 12; if (/PM/i.test(m[3])) h += 12; return h * 60 + +m[2];
  }

  // Can a rider of this height (inches; null = no limit) ride this attraction?
  function fits(a, riderIn) {
    if (riderIn === null || riderIn === undefined) return true;
    return !a.minHeightIn || riderIn >= a.minHeightIn;
  }

  // Ids a preset picks. rule: { none, intensity: [..], shows: bool, meal: bool }.
  function presetIds(pack, presetId, riderIn) {
    const p = (pack.presets || []).find(x => x.id === presetId); const rule = (p && p.rule) || {};
    if (rule.none) return [];
    return pack.attractions.filter(a => {
      if (a.kind === 'show') return rule.shows !== false;
      if (a.kind === 'meal') return rule.meal !== false;
      if (!fits(a, riderIn)) return false;
      return !rule.intensity || rule.intensity.includes(a.intensity);
    }).map(a => a.id);
  }

  // Which preset (if any) exactly matches a selection.
  function matchPreset(pack, ids, riderIn) {
    const want = new Set(ids);
    for (const p of pack.presets || []) {
      const got = presetIds(pack, p.id, riderIn);
      if (got.length === want.size && got.every(id => want.has(id))) return p.id;
    }
    return null;
  }

  function defaults(pack) {
    return { v: VERSION, rides: pack.attractions.map(a => a.id), arrival: pack.arrival.default, riderIn: null };
  }

  // Validate a saved setup against the pack: drop unknown ids, fall back to defaults.
  // Returns { setup, fresh } where fresh means nothing usable was saved (show the picker).
  function normalize(pack, saved) {
    const d = defaults(pack);
    if (!saved || typeof saved !== 'object' || saved.v !== VERSION) return { setup: d, fresh: true };
    const known = new Set(pack.attractions.map(a => a.id));
    const rides = Array.isArray(saved.rides) ? saved.rides.filter((id, i, a) => known.has(id) && a.indexOf(id) === i) : d.rides;
    const arrival = pack.arrival.modes.some(m => m.id === saved.arrival) ? saved.arrival : d.arrival;
    const heights = (pack.riderHeights || []).map(h => h.in);
    const riderIn = heights.includes(saved.riderIn) ? saved.riderIn : null;
    return { setup: { v: VERSION, rides, arrival, riderIn }, fresh: false };
  }

  function arrivalMode(pack, id) {
    return pack.arrival.modes.find(m => m.id === id) || pack.arrival.modes.find(m => m.id === pack.arrival.default);
  }

  // Keep the plan's stops that are chosen, plus any already done (history is never dropped).
  // ids: stop ids in plan order, the first being the arrival stop, which is always kept.
  function keepIds(ids, chosen, doneIds) {
    const c = new Set(chosen), d = new Set(doneIds || []);
    return ids.filter((id, i) => i === 0 || c.has(id) || d.has(id));
  }

  /* Re-time a fixed (hand-made) plan after stops were removed or the first walk changed.
   * items, in plan order, each { t, dwell, walkIn, fixed }:
   *   t      planned minute in the original plan
   *   dwell  minutes spent at the stop before walking on (original gap minus the original walk out)
   *   walkIn minutes of walking from the previous kept item
   *   fixed  true for shows and meals: never earlier than planned
   * With nothing removed and the original walks, every time comes back unchanged.
   */
  function retimeFixed(items) {
    const out = []; let prevEnd = null;
    items.forEach((it, k) => {
      let t;
      if (k === 0) t = it.t;
      else { const reach = prevEnd + it.walkIn; t = it.fixed ? Math.max(it.t, reach) : reach; }
      out.push(t); prevEnd = t + Math.max(0, it.dwell || 0);
    });
    return out;
  }

  function diff(before, after) {
    const a = new Set(before), b = new Set(after);
    return { added: after.filter(id => !a.has(id)), removed: before.filter(id => !b.has(id)) };
  }

  // Short line for the plan card, e.g. "8 rides, 2 shows, lunch".
  function summary(pack, ids) {
    const by = {}; for (const a of pack.attractions) by[a.id] = a;
    let r = 0, s = 0, m = false;
    for (const id of ids) { const a = by[id]; if (!a) continue; if (a.kind === 'ride') r++; else if (a.kind === 'show') s++; else if (a.kind === 'meal') m = true; }
    const parts = [];
    if (r) parts.push(r + (r === 1 ? ' ride' : ' rides'));
    if (s) parts.push(s + (s === 1 ? ' show' : ' shows'));
    if (m) parts.push('lunch');
    return parts.length ? parts.join(', ') : 'nothing chosen yet';
  }

  return { VERSION, toMin, fits, presetIds, matchPreset, defaults, normalize, arrivalMode, keepIds, retimeFixed, diff, summary };
})();
if (typeof module === 'object' && module.exports) module.exports = PLANSETUP;
