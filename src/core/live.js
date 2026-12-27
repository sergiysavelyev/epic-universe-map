/* Live-data helpers for the day planner: pure functions, no DOM, no network.
 * - a short history of posted waits per ride (kept in memory / on this phone only)
 * - the "ride now, the line just dropped" pick
 * - which stop to skip when the day no longer fits before closing
 * - a ride's posted opening time, and what changed for a ride between two feeds (went down, back up)
 * - a trimmed copy of the live feed for short-term offline use
 * - lines moving slower than usual: a posted wait that keeps climbing, or the visitor's own time in line
 *   (timed on the phone from location) running well past the posted wait; and the day's pace from those timings
 * Park specifics (typical waits, walking minutes) are passed in by the caller.
 * Unit tests: tests/test_live.mjs. Inlined into the app by build.py (/*__LIVE_CORE__*\/).
 */
const PARKLIVE = (function () {
  const KEEP_MIN = 90;      // history kept per ride (minutes)
  const LOOKBACK = 45;      // a drop is measured against the highest wait in this window
  const COOLDOWN = 45;      // one nudge per ride in this many minutes
  const MAX_WALK = 15;      // only rides within this walk (minutes) are worth a detour
  const RISE_MIN = 15, RISE_PCT = 0.4;     // a climb: at least 15 min and 40 % above the recent low
  const SLOW_RATIO = 1.3, SLOW_EXTRA = 10; // slow line: in line longer than 1.3 x posted + 10 min
  const PACE_MIN = 0.5, PACE_MAX = 2;      // the day's pace is kept in this range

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

  // Lowest posted wait for a ride in the last LOOKBACK minutes before t (not counting t itself).
  function recentLow(hist, id, t) {
    const list = (hist && hist[id]) || [];
    let lo = null;
    for (const [m, w] of list) if (m < t && t - m <= LOOKBACK && (lo === null || w < lo)) lo = w;
    return lo;
  }

  /* Is the posted wait for this ride climbing fast? (fewer riders an hour than usual, or a crowd arriving)
   * Returns { from, to, up } when the wait now is at least max(RISE_MIN, RISE_PCT x low) above its recent low, else null. */
  function rising(hist, id, t, wait) {
    if (typeof wait !== 'number' || !Number.isFinite(wait)) return null;
    const lo = recentLow(hist, id, t);
    if (lo === null || wait - lo < Math.max(RISE_MIN, RISE_PCT * lo)) return null;
    return { from: lo, to: wait, up: wait - lo };
  }

  const clampPace = x => Math.round(Math.min(PACE_MAX, Math.max(PACE_MIN, x)) * 10) / 10;

  /* The visitor reached the ride's line at minute `joined` (from location on the phone) when the posted wait was `posted`,
   * and it is not marked done yet. o = { joined, posted, now }.
   * Returns { waited, posted, over, pace } when the line is moving clearly slower than posted, else null.
   * pace = waited / posted so far (a lower bound: they are still in line). An estimate. */
  function slowLine(o) {
    if (!o || !Number.isFinite(o.joined) || !Number.isFinite(o.now) || typeof o.posted !== 'number' || !Number.isFinite(o.posted)) return null;
    const waited = o.now - o.joined, posted = Math.max(5, o.posted);
    if (waited < 20 || waited < posted * SLOW_RATIO + SLOW_EXTRA) return null;
    return { waited: Math.round(waited), posted: o.posted, over: Math.round(waited - o.posted), pace: clampPace(waited / posted) };
  }

  /* How the day's real lines compare with the posted waits, from the visitor's own timed rides.
   * samples = [{ posted, waited }] (minutes). Rides posted under 10 min say little and are left out.
   * Returns the median ratio waited / posted, rounded to 0.1 and kept in [PACE_MIN, PACE_MAX], or null. */
  function pace(samples) {
    const r = (samples || []).filter(s => s && typeof s.posted === 'number' && s.posted >= 10 && Number.isFinite(s.waited) && s.waited >= 0)
      .map(s => s.waited / s.posted).sort((a, b) => a - b);
    if (!r.length) return null;
    const m = r.length % 2 ? r[(r.length - 1) / 2] : (r[r.length / 2 - 1] + r[r.length / 2]) / 2;
    return clampPace(m);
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
  /* A ride's posted opening time in the feed, as ms, when it is still ahead (within maxMin, default 12 h), else null.
   * ThemeParks.wiki gives it in operatingHours [{ type: 'OPERATING', startTime }]: for Universal parks a ride that is
   * closed for now with "opens at" in the park's app shows as CLOSED with that time. */
  function opensAt(x, nowMs, maxMin) {
    const hs = x && Array.isArray(x.operatingHours) ? x.operatingHours : [];
    let best = null;
    for (const h of hs) {
      if (!h || (h.type && h.type !== 'OPERATING')) continue;
      const ms = Date.parse(h.startTime);
      if (!Number.isFinite(ms) || ms <= nowMs || ms - nowMs > (maxMin || 720) * 60000) continue;
      if (best === null || ms < best) best = ms;
    }
    return best;
  }

  // Closed because a part of its listed day is over (ended within the last hour) and it runs again later: a film shown early and in the evening.
  function between(x, nowMs) {
    return !!x && x.status === 'CLOSED' && opensAt(x, nowMs) !== null && (x.operatingHours || []).some(h => { const e = Date.parse(h && h.endTime); return e <= nowMs && nowMs - e < 3600000; });
  }

  /* What happened to a ride between two feeds (prev, next: its live entries):
   *   'down'   it was running and stopped (DOWN, or CLOSED with a posted opening time)
   *   'closed' it was running and is now CLOSED with no time (the caller decides whether that can be the day's end)
   *   'up'     it was DOWN and runs again;  'reopen' it was CLOSED and runs again (the caller knows if it was out for now)
   *   null     nothing worth telling */
  function change(prev, next, nowMs) {
    if (!prev || !next) return null;
    const runs = x => x.status === 'OPERATING';
    if (runs(prev) && between(next, nowMs)) return null;
    if (runs(prev) && (next.status === 'DOWN' || (next.status === 'CLOSED' && opensAt(next, nowMs) !== null))) return 'down';
    if (runs(prev) && next.status === 'CLOSED') return 'closed';
    if (runs(next) && prev.status === 'DOWN') return 'up';
    if (runs(next) && prev.status === 'CLOSED') return 'reopen';
    return null;
  }

  function trim(list) {
    return (list || []).filter(x => x && x.name).map(x => {
      const o = { name: String(x.name), status: x.status || null, entityType: x.entityType || null };
      if (x.queue && x.queue.STANDBY && typeof x.queue.STANDBY.waitTime === 'number') o.queue = { STANDBY: { waitTime: x.queue.STANDBY.waitTime } };
      if (Array.isArray(x.showtimes)) o.showtimes = x.showtimes.filter(s => s && s.startTime).map(s => ({ startTime: s.startTime }));
      if (Array.isArray(x.operatingHours)) o.operatingHours = x.operatingHours.filter(h => h && h.startTime).map(h => ({ type: h.type || null, startTime: h.startTime, ...(h.endTime ? { endTime: h.endTime } : {}) }));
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

  return { KEEP_MIN, LOOKBACK, COOLDOWN, MAX_WALK, track, recentHigh, recentLow, rising, slowLine, pace, dropPick, skipToFit, opensAt, between, change, trim, usable };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKLIVE;
