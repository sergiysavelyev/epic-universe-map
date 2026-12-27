/* Phone alerts for the visit day (lock screen / status bar): pure functions, no DOM, no network.
 * - which alerts the visitor turned on (all off until they opt in)
 * - the stops the phone watches, in plan order (the first one not done is "your stop now")
 * - the "you have been at your stop for a while" rule (dwell), so the alert can offer Mark done
 * - "time to go" reminders before a table booking or a show
 * - the lock-screen live card for your next stop (when to leave, when you reach the line)
 * - folding stops marked done from a notification back into the day's progress
 * The native shell (Android service, later iOS) runs the same dwell rule on its own, because the
 * web view may be asleep when the app is in the background. Keep the two in step:
 * apps/mobile/android/app/src/main/java/.../AlertService.java (inside()).
 * Park specifics (coordinates, names, hours) are passed in by the caller; a park pack may tune
 * the defaults with an "alerts" object. Location never leaves the phone.
 * Unit tests: tests/test_alerts.mjs. Inlined into the app by build.py (/*__ALERTS_CORE__*\/).
 */
const PARKALERTS = (function () {
  const DEFAULTS = {
    dwellMin: 5,          // minutes at your stop before the Mark done alert
    radiusM: 40,          // how close to the stop's entrance counts as "at it"
    maxAccM: 80,          // fixes less accurate than this are ignored
    accSlackM: 30,        // a fuzzy fix may count up to this much of its accuracy toward "at it"
    graceSec: 90,         // stepping out of range for less than this keeps the dwell going
    leaveBufferMin: 5,    // time-to-go reminders leave this much spare time
    afterCloseMin: 60,    // alerts stop this long after closing
    maxStops: 40,
  };
  const KINDS = ['done', 'tips', 'go', 'live'];

  const opts = pack => Object.assign({}, DEFAULTS, (pack && pack.alerts) || {});

  // Saved choice -> { v, done, tips, go }; anything unknown is off.
  function normalize(saved) {
    const s = saved && typeof saved === 'object' ? saved : {};
    const out = { v: 1 };
    for (const k of KINDS) out[k] = s[k] === true;
    return out;
  }
  const any = s => KINDS.some(k => s && s[k]);
  // What each choice needs from the phone. Location ("while using the app" is enough: the phone keeps
  // an ongoing notice while it watches) only for the ones that watch where you are.
  function needs(s) {
    const watch = !!(s && (s.done || s.tips));
    return { notify: any(s), location: watch, watch };
  }

  // Straight-line distance in metres (short distances; equirectangular is plenty inside a park).
  function distM(lat1, lon1, lat2, lon2) {
    const k = Math.PI / 180, x = (lon2 - lon1) * k * Math.cos((lat1 + lat2) / 2 * k), y = (lat2 - lat1) * k;
    return Math.sqrt(x * x + y * y) * 6371000;
  }

  /* Stops for the phone to watch, in plan order, from the first one not done.
   * stops: [{ id, name, lat, lon, walk }] (walk = minutes from the stop before), done: { id: minute } */
  function watchList(stops, done, o) {
    o = Object.assign({}, DEFAULTS, o || {});
    const d = done || {};
    return (stops || []).filter(s => s && s.id && d[s.id] === undefined && Number.isFinite(s.lat) && Number.isFinite(s.lon))
      .slice(0, o.maxStops)
      .map(s => {
        const r = { id: String(s.id), name: String(s.name || s.id), lat: +s.lat.toFixed(6), lon: +s.lon.toFixed(6), walk: Number.isFinite(s.walk) ? Math.max(1, Math.round(s.walk)) : null };
        // the live card's times (ms) and texts, when the caller worked them out (liveCard)
        if (Number.isFinite(s.join)) { r.join = Math.round(s.join); r.go = Math.round(Number.isFinite(s.go) ? Math.min(s.go, s.join) : s.join); }
        for (const k of ['t0', 't1', 't2', 't1f']) if (typeof s[k] === 'string') r[k] = s[k];
        // the card's time at the stop (planned end, ms) and when you got there (ms), if known
        if (Number.isFinite(s.end) && Number.isFinite(r.join) && s.end > r.join) r.end = Math.round(s.end);
        if (Number.isFinite(s.here) && s.here > 0) r.here = Math.round(s.here);
        return r;
      });
  }

  /* The lock-screen live card for one stop: when to leave, when you reach it, and the texts the phone
   * shows before you leave (t0), while walking (t1) and once there (t2). Times are minutes of the day.
   * s = { at (minute you reach the line or the door), walk (min), wait (min, rides), kind: 'ride'|'show'|'arrive'|other,
   *       start (show minute), open (doors minute, for 'arrive') } */
  function liveCard(s, fmt) {
    if (!s || !Number.isFinite(s.at)) return null;
    const walk = Number.isFinite(s.walk) ? Math.max(1, Math.round(s.walk)) : 0, go = s.at - walk;
    // the arrival stop (security, the gate): be there by the plan's start; nothing to leave for inside the park yet
    if (s.kind === 'arrive') {
      const t = `Be there ~${fmt(s.at)}${Number.isFinite(s.open) && s.open > s.at ? ` · doors open ${fmt(s.open)}` : ''}`;
      return { go: s.at, at: s.at, t0: t, t1: t, t2: "Mark done once you're through." };
    }
    const ride = s.kind === 'ride', reach = ride ? 'in line' : 'there';
    const w = Number.isFinite(s.wait) ? Math.round(s.wait) : null;
    const t2 = ride ? (w >= 1 ? `In line, about ${w} min. Mark done after the ride.` : 'Mark done after the ride.')
      : s.kind === 'hop' ? "Mark done when you're on your way." : s.kind === 'show' && Number.isFinite(s.start) ? `Show at ${fmt(s.start)}. Mark done after.` : "Mark done when you're finished here.";
    // t1f: the walking text with %s for the arrival time, for when the phone re-times the walk itself (Mark done on the card)
    return { go, at: s.at, t0: `Leave ~${fmt(go)} · ${reach} ~${fmt(s.at)}`, t1: `Walk ~${walk} min · ${reach} ~${fmt(s.at)}`, t2,
      t1f: `Walk ~${walk} min · ${reach} ~%s` };
  }

  // Is this fix "at" the target? fix = { lat, lon, acc }, target = { lat, lon }
  function inside(fix, target, o) {
    o = Object.assign({}, DEFAULTS, o || {});
    if (!fix || !target || !Number.isFinite(fix.lat) || !Number.isFinite(fix.lon)) return false;
    const acc = Number.isFinite(fix.acc) ? fix.acc : o.maxAccM;
    if (acc > o.maxAccM) return false;
    return distM(fix.lat, fix.lon, target.lat, target.lon) <= o.radiusM + Math.min(acc, o.accSlackM);
  }

  /* One location fix for the dwell rule. state = { id, since, lastIn, fired: [ids] } (ms times; since = null when not at the stop).
   * Returns { state, fire } where fire = the target id when the Mark done alert should show now. */
  function dwellStep(state, fix, target, nowMs, o) {
    o = Object.assign({}, DEFAULTS, o || {});
    let s = state && typeof state === 'object' ? Object.assign({}, state) : {};
    s.fired = Array.isArray(s.fired) ? s.fired.slice() : [];
    if (!target) return { state: Object.assign(s, { id: null, since: null, lastIn: null }), fire: null };
    if (s.id !== target.id) s = Object.assign(s, { id: target.id, since: null, lastIn: null });
    const ok = fix && Number.isFinite(fix.acc) && fix.acc > o.maxAccM ? null : inside(fix, target, o);
    if (ok === null) return { state: s, fire: null };   // too fuzzy to say either way
    if (ok) {
      if (!Number.isFinite(s.since)) s.since = nowMs;
      s.lastIn = nowMs;
      if (nowMs - s.since >= o.dwellMin * 60000 && !s.fired.includes(target.id)) {
        s.fired.push(target.id);
        return { state: s, fire: target.id };
      }
    } else if (Number.isFinite(s.since) && nowMs - s.lastIn > o.graceSec * 1000) {
      s.since = null; s.lastIn = null;
    }
    return { state: s, fire: null };
  }

  /* Time-to-go reminders. items: [{ id, name, start (minute), walk (minutes), kind: 'table'|'show'|'order'|'hop', by? (how, for a hop), lead?, title?, body? }]
   * Returns [{ id, at (minute), title, body }] for the ones still ahead of `now`, soonest first. */
  function reminders(items, now, o, fmt) {
    o = Object.assign({}, DEFAULTS, o || {});
    const f = fmt || (m => { const h = Math.floor(m / 60) % 24, mm = Math.round(m % 60); return (h % 12 || 12) + ':' + String(mm).padStart(2, '0') + (h < 12 ? ' AM' : ' PM'); });
    const out = [];
    for (const it of items || []) {
      if (!it || !Number.isFinite(it.start)) continue;
      // kind 'order': a reminder to order a meal ahead in the park's app, `lead` minutes before you get there
      if (it.kind === 'order') {
        const at = it.start - (Number.isFinite(it.lead) ? it.lead : 30);
        if (at <= now) continue;
        out.push({ id: String(it.id) + ':order', at: Math.round(at * 10) / 10, title: it.title || `Order ahead: ${it.name}`, body: it.body || `You'll get to ${it.name} ~${f(it.start)}. Order now and pick that pickup time.` });
        continue;
      }
      const walk = Number.isFinite(it.walk) ? Math.max(1, Math.round(it.walk)) : 5;
      const at = it.start - walk - o.leaveBufferMin;
      if (at <= now) continue;
      const what = it.kind === 'hop' ? `${it.by} at ${f(it.start)}` : it.kind === 'table' ? `Your table at ${it.name} is at ${f(it.start)}` : `${it.name} starts at ${f(it.start)}`;
      out.push({ id: String(it.id), at: Math.round(at * 10) / 10, title: `Time to go: ${it.name}`, body: `${what}. About ${walk} min walk.` });
    }
    return out.sort((a, b) => a.at - b.at);
  }

  // Should the phone keep watching right now? Only on the visit day, until a while after closing.
  function active(c, o) {
    o = Object.assign({}, DEFAULTS, o || {});
    if (!c || !c.today || c.stopped) return false;
    if (!Number.isFinite(c.now) || !Number.isFinite(c.close)) return false;
    return c.now <= c.close + o.afterCloseMin && (c.left || 0) > 0;
  }
  const untilMin = (close, o) => close + Object.assign({}, DEFAULTS, o || {}).afterCloseMin;

  /* Stops marked done from a notification -> the day's progress.
   * events: [{ id, park, date, t (ms) }], done: { id: minute } for `date`, toMin(ms) -> minute of the day.
   * Returns { done, added: [ids] } (a new object; stops already done keep their first time). */
  function mergeDone(done, events, park, date, toMin) {
    const out = Object.assign({}, done || {}), added = [];
    for (const e of events || []) {
      if (!e || !e.id || e.park !== park || e.date !== date || !Number.isFinite(e.t)) continue;
      if (out[e.id] !== undefined) continue;
      out[e.id] = Math.round(toMin(e.t) * 100) / 100; added.push(e.id);
    }
    return { done: out, added };
  }

  return { DEFAULTS, KINDS, opts, normalize, any, needs, distM, watchList, liveCard, inside, dwellStep, reminders, active, untilMin, mergeDone };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKALERTS;
