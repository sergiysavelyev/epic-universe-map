/* Visits core: the calendar of planned park days on the home screen.
 * Pure functions, no DOM, no park specifics. Unit-tested in tests/test_visits.mjs.
 *
 * Saved state is { v: 1, visits: [{ id, date: 'YYYY-MM-DD', park: parkId }] }, kept on this device only.
 * One visit per park per date; a date can hold visits to several parks (park hopping).
 * Each function returns a new state and never changes the one passed in.
 */
const PARKVISITS = (function () {
  const VERSION = 1;
  const ISO = /^\d{4}-\d{2}-\d{2}$/;
  const isDate = s => typeof s === 'string' && ISO.test(s) && !isNaN(Date.parse(s + 'T12:00:00Z'));
  const byDate = (a, b) => a.date < b.date ? -1 : a.date > b.date ? 1 : a.park < b.park ? -1 : a.park > b.park ? 1 : 0;
  const mkId = (date, park) => date + '/' + park;

  // Validate a saved state; parks: known park ids (visits to unknown parks are kept, so a newer
  // app version's parks survive, but flagged by the UI). Duplicates (same park, same date) collapse.
  function normalize(saved) {
    const out = [], seen = new Set();
    const list = saved && saved.v === VERSION && Array.isArray(saved.visits) ? saved.visits : [];
    for (const x of list) {
      if (!x || !isDate(x.date) || typeof x.park !== 'string' || !x.park) continue;
      const id = mkId(x.date, x.park); if (seen.has(id)) continue; seen.add(id);
      out.push({ id, date: x.date, park: x.park });
    }
    return { v: VERSION, visits: out.sort(byDate) };
  }

  function add(state, date, park) {
    const s = normalize(state);
    if (!isDate(date) || !park || s.visits.some(x => x.date === date && x.park === park)) return s;
    return normalize({ v: VERSION, visits: s.visits.concat({ date, park }) });
  }

  // Change a visit's date and/or park. If that would duplicate another visit, the two merge.
  function update(state, id, ch) {
    const s = normalize(state);
    const visits = s.visits.map(x => x.id !== id ? x : { date: isDate(ch && ch.date) ? ch.date : x.date, park: (ch && ch.park) || x.park });
    return normalize({ v: VERSION, visits });
  }

  function remove(state, id) {
    const s = normalize(state);
    return { v: VERSION, visits: s.visits.filter(x => x.id !== id) };
  }

  function find(state, id) { return normalize(state).visits.find(x => x.id === id) || null; }
  function on(state, date) { return normalize(state).visits.filter(x => x.date === date); }
  function upcoming(state, today) { return normalize(state).visits.filter(x => x.date >= today); }
  function past(state, today) { return normalize(state).visits.filter(x => x.date < today).reverse(); }

  /* What "today" is when parks lie in several time zones: base (the open park's date) unless its zone has no visit today and
   * a park elsewhere has one on its own date. dayOf = parkId => the date there now. */
  function today(state, base, dayOf) {
    const l = normalize(state).visits.filter(x => x.date === dayOf(x.park));
    return !l.length || l.some(x => x.date === base) ? base : l[0].date;
  }

  // The days with visits from a date on, by month: [{ month: 'YYYY-MM', days: ['YYYY-MM-DD'] }]
  function byMonth(state, from) {
    const out = [];
    for (const { date } of upcoming(state, from)) {
      const month = date.slice(0, 7), last = out[out.length - 1];
      if (!last || last.month !== month) out.push({ month, days: [date] });
      else if (last.days[last.days.length - 1] !== date) last.days.push(date);
    }
    return out;
  }

  // The visit to open when the app starts on the map: today's, else the next one, else the latest past one.
  function current(state, today, park) {
    const v = normalize(state).visits.filter(x => !park || x.park === park);
    return v.find(x => x.date === today) || v.find(x => x.date > today) || v[v.length - 1] || null;
  }

  /* Calendar month grid: 6 weeks x 7 days, starting on weekStart (0 = Sunday).
   * Returns [{ date, day, inMonth }] (42 cells). month is 1-12. */
  function monthGrid(year, month, weekStart) {
    const ws = weekStart || 0;
    const first = new Date(Date.UTC(year, month - 1, 1));
    const lead = (first.getUTCDay() - ws + 7) % 7;
    const cells = [];
    for (let i = 0; i < 42; i++) {
      const d = new Date(Date.UTC(year, month - 1, 1 - lead + i));
      cells.push({ date: d.toISOString().slice(0, 10), day: d.getUTCDate(), inMonth: d.getUTCMonth() === month - 1 });
    }
    return cells;
  }

  // Move a month: (2026, 12, +1) -> { year: 2027, month: 1 }
  function addMonths(year, month, n) {
    const k = year * 12 + (month - 1) + n;
    return { year: Math.floor(k / 12), month: (k % 12) + 1 };
  }

  // Whole days from a to b (dates), e.g. ('2026-12-10', '2026-12-19') -> 9
  function daysBetween(a, b) {
    if (!isDate(a) || !isDate(b)) return null;
    return Math.round((Date.parse(b + 'T12:00:00Z') - Date.parse(a + 'T12:00:00Z')) / 86400000);
  }

  /* First run after the calendar arrived: turn the day an earlier version saved for a park into a
   * visit, when it is today or later, or has progress saved for it. legacy: { date } or null. */
  function seed(state, park, legacy, today, hasProgress) {
    const s = normalize(state);
    if (s.visits.length || !legacy || !isDate(legacy.date)) return s;
    if (legacy.date >= today || hasProgress) return add(s, legacy.date, park);
    return s;
  }

  /* A day's line as Home last drew it, kept so that Home can show it while another park's page is open.
   * rows = [{ k, id, time, short, col, kind, done, meta, walk, free, min, nofit, ended, locked }], head = { hrs, close, sum }. */
  function saveLine(rows, head) {
    return Object.assign({ v: 2 }, head, { l: (rows || []).map(x => Object.assign(
      { t: x.time, n: x.short, c: x.col, k: x.kind, d: x.done ? 1 : 0, m: x.meta, w: x.walk || 0, f: x.free || 0, min: x.min || 0, s: x.k, id: x.id },
      x.nofit ? { x: 1 } : x.ended ? { x: 2 } : {}, x.locked ? { lk: 1 } : {})) });
  }
  // The rows back again. done = { stopId: minute } as saved for that visit: a stop marked done since then shows as done.
  function readLine(line, done, fmt) {
    const dn = done || {};
    return ((line && line.l) || []).map(o => {
      const at = o.id !== undefined ? dn[o.id] : undefined, now = Number.isFinite(at) && !o.x;
      return { k: o.s, id: o.id, time: now && !o.d && fmt ? fmt(at) : String(o.t), short: String(o.n), col: o.c, kind: o.k, done: !!o.d || now, meta: String(o.m || ''),
        walk: o.w || 0, free: o.f || 0, min: o.min || 30, nofit: o.x === 1, ended: o.x === 2, locked: !!o.lk && !now };
    });
  }

  // Everything the app keeps for one visit besides the visit itself: picks, progress, stops left out, car spot, last drawn day line.
  const savedKeys = v => ['parkSetup:', 'parkDone:', 'parkFit:', 'parkCar:', 'parkDayView:'].map(k => k + v.park + ':' + v.date);

  return { savedKeys, saveLine, readLine, VERSION, isDate, normalize, add, update, remove, find, on, today, upcoming, byMonth, past, current, monthGrid, addMonths, daysBetween, seed };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKVISITS;
