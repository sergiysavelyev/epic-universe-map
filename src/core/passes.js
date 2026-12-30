/* Line-skip passes core: which passes the visitor has, which rides they cover and when they can be used.
 * Pure functions, no DOM, no park names. Inlined into the app by build.py; unit-tested in tests/test_passes.mjs.
 *
 * pack.lineSkip.products = [{ id, name, kind, rides: [attraction ids], ahead?, alone?, hint? }]
 *   kind 'booked'   you pick a return window for each ride (windowMin long); `ahead` = how many can be booked at a time
 *   kind 'anytime'  one entry to each covered ride whenever you like
 *   alone           this pass replaces the others
 *   groups          [{ name, max, rides, from?, until? }]: no more than max picks from these rides until the first pass has
 *                   been used; from / until = the visit dates (YYYY-MM-DD) it holds for, when the park changes its list
 * lineSkip.lineMin = minutes in the pass line (an estimate), windowMin = length of a return window.
 *
 * A visitor's passes are { on: [product ids], at: { attractionId: minute } }: at = the start of a booked return window
 * (for a show, the show time). Minutes are park time after midnight.
 */
const PARKPASS = (function () {
  const products = pack => (pack && pack.lineSkip && Array.isArray(pack.lineSkip.products) && pack.lineSkip.products) || [];
  const has = pack => products(pack).length > 0;
  const okMin = v => Number.isFinite(v) && v >= 0 && v < 1440;

  /* The pack as it stands on one visit date: only the groups that hold then. The pack itself when none is dated. */
  function onDate(pack, date) {
    const L = products(pack), dated = g => g.from || g.until; if (!L.some(p => (p.groups || []).some(dated))) return pack;
    const on = g => !dated(g) || ((!g.from || g.from <= date) && (!g.until || date <= g.until));
    return Object.assign({}, pack, { lineSkip: Object.assign({}, pack.lineSkip, { products: L.map(p => p.groups ? Object.assign({}, p, { groups: p.groups.filter(on) }) : p) }) });
  }

  // the visitor's pass that covers this attraction, or null
  function covers(pack, pass, id) { return products(pack).find(p => pass && (pass.on || []).includes(p.id) && p.rides.includes(id)) || null; }

  function normalize(pack, saved) {
    const s = saved && typeof saved === 'object' ? saved : {}, all = products(pack);
    let on = Array.isArray(s.on) ? all.filter(p => s.on.includes(p.id)) : [];
    const solo = on.find(p => p.alone); if (solo) on = [solo];
    const out = { on: on.map(p => p.id), at: {} };
    for (const id of Object.keys(s.at || {})) { const p = covers(pack, out, id); if (p && p.kind === 'booked' && okMin(s.at[id])) out.at[id] = Math.round(s.at[id]); }
    return out;
  }

  // switch a pass on or off; one marked alone and the others rule each other out
  function toggle(pack, pass, id, on) {
    const p = products(pack).find(x => x.id === id); if (!p) return normalize(pack, pass);
    let l = (pass.on || []).filter(x => x !== id);
    if (on) l = p.alone ? [id] : l.filter(x => !(products(pack).find(y => y.id === x) || {}).alone).concat(id);
    return normalize(pack, { on: l, at: pass.at });
  }
  // the return time booked for an attraction (null = none)
  function setAt(pack, pass, id, min) {
    const at = Object.assign({}, pass.at); if (min === null || min === undefined) delete at[id]; else at[id] = min;
    return normalize(pack, { on: pass.on, at });
  }

  // the group rule that keeps this ride out: enough of its group is held and no pass has been used yet
  function groupFull(p, id, heldIds, anyUsed) { return (!anyUsed && (p.groups || []).find(g => g.rides.includes(id) && heldIds.filter(x => g.rides.includes(x)).length >= g.max)) || null; }

  /* The return times still to use of the pass that covers this attraction, without its own: { product, ahead, held, group, full }.
   * used(id) = true for a booking that no longer takes a slot (ride done, or its window is over); done(id) = true once the
   * pass was used for it, which ends the group rule. Each booked pass counts only its own rides. group = the group with no
   * pick left. null when no booked pass covers it. */
  function slots(pack, pass, id, used, done) {
    const p = covers(pack, pass, id); if (!p || p.kind !== 'booked') return null;
    const ahead = p.ahead || 1, mine = Object.keys(pass.at || {}).filter(x => x !== id && p.rides.includes(x) && okMin(pass.at[x])), held = mine.filter(x => !(used && used(x)));
    const group = groupFull(p, id, held, !!done && mine.some(x => done(x)));
    return { product: p, ahead, held: held.length, group, full: held.length >= ahead || !!group };
  }
  /* A typed return time as a time the pass can be used: a morning time from before the park opens that fits 12 hours later
   * was meant as PM (a phone's clock starts at AM). null when the park is closed then. */
  function clock(min, open, close) {
    if (!okMin(min)) return null; const inside = m => m >= open && m < close;
    return inside(min) ? min : min < 720 && inside(min + 720) ? min + 720 : null;
  }
  /* Enter a return time. o: { open, close, used, done }. Returns { pass, why }: why = null (entered), 'closed' (the park is
   * not open then), 'full' (as many are booked as the pass holds at once) or 'group' (no pick left from its group); the pass
   * is unchanged in all three. */
  function book(pack, pass, id, min, o) {
    const s = slots(pack, pass, id, o && o.used, o && o.done); if (!s) return { pass, why: null };
    const t = clock(min, o.open, o.close); if (t === null) return { pass, why: 'closed' };
    if (s.full && !okMin((pass.at || {})[id])) return { pass, why: s.held >= s.ahead ? 'full' : 'group' };
    return { pass: setAt(pack, pass, id, t), why: null };
  }
  // return times saved before the park's hours were checked: put right where PM was meant, else left out
  function tidy(pack, pass, open, close) {
    const at = {}; for (const id of Object.keys((pass && pass.at) || {})) { const t = clock(pass.at[id], open, close); if (t !== null) at[id] = t; else if (pass.at[id] >= open) at[id] = pass.at[id]; }
    return normalize(pack, { on: (pass && pass.on) || [], at });
  }

  /* How the visitor's passes change one attraction: { product, kind: 'anytime'|'booked', line, win: [from, to] } or null
   * (the regular line; also for a covered ride with no return time booked yet). */
  function state(pack, pass, id) {
    const p = covers(pack, pass, id); if (!p) return null;
    const line = pack.lineSkip.lineMin || 10;
    if (p.kind === 'anytime') return { product: p, kind: 'anytime', line, win: null };
    const t = (pass.at || {})[id]; if (!okMin(t)) return null;
    return { product: p, kind: 'booked', line, win: [t, t + (pack.lineSkip.windowMin || 60)] };
  }

  /* Which rides to book next. list = [{ id, save }]: the day's rides still to do, save = minutes the pass line is expected to
   * save; held = ids booked and not used yet that are not in the list. Each booked pass has `ahead` slots; a booking still to use takes one. now = book these, later = the next ones
   * when a slot is free, both by the biggest saving. */
  function suggest(pack, pass, list, held) {
    const now = [], later = [], left = new Set((list || []).map(x => x.id));
    for (const p of products(pack)) {
      if (p.kind !== 'booked' || !(pass.on || []).includes(p.id)) continue;
      const mine = Object.keys(pass.at || {}).filter(id => p.rides.includes(id)), open = mine.filter(id => left.has(id) || (held || []).includes(id)), used = open.length < mine.length;
      const c = (list || []).filter(x => p.rides.includes(x.id) && !okMin((pass.at || {})[x.id]) && x.save > 0).sort((a, b) => b.save - a.save);
      const n = Math.max(0, (p.ahead || 1) - open.length), got = [];
      for (const x of c) if (got.length < n && !groupFull(p, x.id, open.concat(got.map(y => y.id)), used)) got.push(x); else later.push(x);
      now.push(...got);
    }
    const by = l => l.sort((a, b) => b.save - a.save).map(x => x.id);
    return { now: by(now), later: by(later) };
  }

  // the start of the return window to look for when the plan reaches the ride at minute t
  function windowFor(pack, t, open) { return Math.max(open || 0, Math.floor(t / 15) * 15); }

  /* Is a pass sold out for one date, from the park's published schedule: schedule = [{ date, buy: [{ name, on }] }],
   * product.scheduleName = its name there. Also true when the day lists other passes but not this one; false when the
   * schedule has no passes for that date (nothing known). */
  function soldOut(product, schedule, date) {
    const l = [].concat(...(schedule || []).filter(e => e && e.date === date && Array.isArray(e.buy)).map(e => e.buy));
    if (!l.length || !product.scheduleName) return false;
    const x = l.find(b => b.name === product.scheduleName);
    return !x || x.on === false;
  }

  /* When booking opens: { days, stay, at, date }. stay = the days count from check-in (then date is null), else date is
   * the day itself. note = the pack's own words instead (lineSkip.bookNote), for a park where times are picked on the day. */
  function bookFrom(pack, stayId, visit) {
    const L = pack.lineSkip || {}, opts = (pack.stays && pack.stays.options) || [], o = opts.find(x => x.id === stayId);
    const days = o && Number.isFinite(o.bookDays) ? o.bookDays : L.bookDays || 0, stay = days > (L.bookDays || 0);
    const d = new Date(visit + 'T12:00:00Z'); d.setUTCDate(d.getUTCDate() - days);
    return { days, stay, at: L.bookAt || '', date: stay || isNaN(d) ? null : d.toISOString().slice(0, 10), ...(L.bookNote ? { note: L.bookNote } : {}) };
  }

  return { has, products, onDate, covers, normalize, toggle, setAt, slots, clock, book, tidy, state, suggest, windowFor, soldOut, bookFrom };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKPASS;
