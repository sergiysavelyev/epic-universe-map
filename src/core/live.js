/* Live-data helpers for the day planner: pure functions, no DOM, no network.
 * - a short history of posted waits per ride (kept in memory / on this phone only)
 * - the "ride now, the line just dropped" pick
 * - which stop to skip when the day no longer fits before closing
 * - a trimmed copy of the live feed for short-term offline use
 * Park specifics (typical waits, walking minutes) are passed in by the caller.
 * Unit tests: tests/test_live.mjs. Inlined into the app by build.py (/*__LIVE_CORE__*\/).
 */
const PARKLIVE = (function () {
  const KEEP_MIN = 90;      // history kept per ride (minutes)
  const LOOKBACK = 45;      // a drop is measured against the highest wait in this window
  const COOLDOWN = 45;      // one nudge per ride in this many minutes
  const MAX_WALK = 15;      // only rides within this walk (minutes) are worth a detour

  // Add one reading. hist = { id: [[minute, wait], ...] }. Returns a new object; old readings are pruned.
  function track(hist, id, t, wait) {
    const out = Object.assign({}, hist || {});
    if (typeof wait !== 'number' || !Number.isFinite(wait) || !Number.isFinite(t)) return out;
    const list = (out[id] || []).filter(r => t - r[0] <= KEEP_MIN && r[0] <= t);
    const last = list[list.length - 1];
    if (last && last[0] === t) list[list.length - 1] = [t, wait]; else list.push([t, wait]);
    out[id] = list;
    return out;
  }

  // Highest posted wait for a ride in the last LOOKBACK minutes before t (not counting t itself).
  function recentHigh(hist, id, t) {
    const list = (hist && hist[id]) || [];
    let hi = null;
    for (const [m, w] of list) if (m < t && t - m <= LOOKBACK && (hi === null || w > hi)) hi = w;
    return hi;
  }

  /* The ride most worth doing right now because its line is short.
   * o = { t: minute now, rides: [{ id, name, wait, typical, walk, open }], hist, seen: { id: minute nudged }, skip: [ids] }
   * A ride qualifies when it is open, within MAX_WALK, not nudged in COOLDOWN, and either
   *   dropped: wait fell at least max(15 min, 35 %) below its recent high, and is not above its typical wait, or
   *   low: (no recent history) wait is at most half its typical wait and at least 20 min shorter.
   * Returns { id, name, wait, from, kind: 'dropped'|'low', walk, save } or null. save = minutes saved vs the reference. */
  function dropPick(o) {
    const t = o.t, seen = o.seen || {}, skip = new Set(o.skip || []);
    let best = null;
    for (const r of o.rides || []) {
      if (!r || r.open === false || typeof r.wait !== 'number' || skip.has(r.id)) continue;
      if (Number.isFinite(r.walk) && r.walk > MAX_WALK) continue;
      if (seen[r.id] !== undefined && t - seen[r.id] < COOLDOWN) continue;
      const hi = recentHigh(o.hist, r.id, t), typ = Number.isFinite(r.typical) ? r.typical : null;
      let kind = null, from = null;
      if (hi !== null && hi - r.wait >= Math.max(15, 0.35 * hi) && (typ === null || r.wait <= typ)) { kind = 'dropped'; from = hi; }
      else if (hi === null && typ !== null && r.wait <= typ / 2 && typ - r.wait >= 20) { kind = 'low'; from = typ; }
      if (!kind) continue;
      const save = from - r.wait - (Number.isFinite(r.walk) ? r.walk : 0) / 2;
      if (!best || save > best.save) best = { id: r.id, name: r.name, wait: r.wait, from, kind, walk: Number.isFinite(r.walk) ? Math.round(r.walk) : null, save: Math.round(save) };
    }
    return best;
  }

  /* The day runs past closing by `over` minutes. Which one stop to skip?
   * stops: [{ id, name, cost (minutes it takes incl. its wait), fixed (reservation/show the visitor chose; never suggested) }]
   * Picks the smallest stop that alone wins back the time, else the biggest one. Returns { id, name, cost, enough } or null. */
  function skipToFit(stops, over) {
    if (!(over > 0)) return null;
    const ok = (stops || []).filter(s => s && !s.fixed && Number.isFinite(s.cost) && s.cost > 0);
    if (!ok.length) return null;
    const enough = ok.filter(s => s.cost >= over).sort((a, b) => a.cost - b.cost);
    const s = enough.length ? enough[0] : ok.slice().sort((a, b) => b.cost - a.cost)[0];
    return { id: s.id, name: s.name, cost: Math.round(s.cost), enough: !!enough.length };
  }

  /* Short-term operational copy of the live feed so the plan still works when the park's signal drops.
   * Keeps only what the app uses. list = feed liveData entries. */
  function trim(list) {
    return (list || []).filter(x => x && x.name).map(x => {
      const o = { name: String(x.name), status: x.status || null, entityType: x.entityType || null };
      if (x.queue && x.queue.STANDBY && typeof x.queue.STANDBY.waitTime === 'number') o.queue = { STANDBY: { waitTime: x.queue.STANDBY.waitTime } };
      if (Array.isArray(x.showtimes)) o.showtimes = x.showtimes.filter(s => s && s.startTime).map(s => ({ startTime: s.startTime }));
      if (Array.isArray(x.forecast)) o.forecast = x.forecast.filter(f => f && f.time && typeof f.waitTime === 'number').map(f => ({ time: f.time, waitTime: f.waitTime }));
      return o;
    });
  }

  // Can a saved copy still stand in for live data? saved = { t: ms, date }, maxMin = age limit.
  function usable(saved, nowMs, date, maxMin) {
    if (!saved || !Number.isFinite(saved.t) || saved.date !== date || !Array.isArray(saved.list)) return false;
    const age = (nowMs - saved.t) / 60000;
    return age >= 0 && age <= (maxMin || 60);
  }

  return { KEEP_MIN, LOOKBACK, COOLDOWN, MAX_WALK, track, recentHigh, dropPick, skipToFit, trim, usable };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKLIVE;
