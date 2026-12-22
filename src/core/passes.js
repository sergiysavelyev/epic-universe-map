/* Line-skip passes core: which passes the visitor has, which rides they cover and when they can be used.
 * Pure functions, no DOM, no park names. Inlined into the app by build.py; unit-tested in tests/test_passes.mjs.
 *
 * pack.lineSkip.products = [{ id, name, kind, rides: [attraction ids], ahead?, alone?, price?: [low, high], hint? }]
 *   kind 'booked'   you pick a return window for each ride (windowMin long); `ahead` = how many can be booked at a time
 *   kind 'anytime'  one entry to each covered ride whenever you like
 *   alone           this pass replaces the others
 * lineSkip.lineMin = minutes in the pass line (an estimate), windowMin = length of a return window.
 *
 * A visitor's passes are { on: [product ids], at: { attractionId: minute } }: at = the start of a booked return window
 * (for a show, the show time). Minutes are park time after midnight.
 */
const PARKPASS = (function () {
  const products = pack => (pack && pack.lineSkip && Array.isArray(pack.lineSkip.products) && pack.lineSkip.products) || [];
  const has = pack => products(pack).length > 0;
  const okMin = v => Number.isFinite(v) && v >= 0 && v < 1440;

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
      const open = Object.keys(pass.at || {}).filter(id => p.rides.includes(id) && (left.has(id) || (held || []).includes(id))).length;
      const c = (list || []).filter(x => p.rides.includes(x.id) && !okMin((pass.at || {})[x.id]) && x.save > 0).sort((a, b) => b.save - a.save);
      const n = Math.max(0, (p.ahead || 1) - open);
      now.push(...c.slice(0, n)); later.push(...c.slice(n));
    }
    const by = l => l.sort((a, b) => b.save - a.save).map(x => x.id);
    return { now: by(now), later: by(later) };
  }

  // the start of the return window to look for when the plan reaches the ride at minute t
  function windowFor(pack, t, open) { return Math.max(open || 0, Math.floor(t / 15) * 15); }

  /* What each pass costs on one date, from the park's published schedule: schedule = [{ date, buy: [{ name, price, on }] }],
   * product.scheduleName = its name there. Returns { price, on } (on false = sold out), { price: null, on: false } when the
   * day lists other passes but not this one, or null when the schedule has no passes for that date. */
  function offer(product, schedule, date) {
    const l = [].concat(...(schedule || []).filter(e => e && e.date === date && Array.isArray(e.buy)).map(e => e.buy));
    if (!l.length || !product.scheduleName) return null;
    const x = l.find(b => b.name === product.scheduleName);
    return x ? { price: Number.isFinite(x.price) ? x.price : null, on: x.on !== false } : { price: null, on: false };
  }

  /* When booking opens: { days, stay, at, date }. stay = the days count from check-in (then date is null), else date is
   * the day itself. */
  function bookFrom(pack, stayId, visit) {
    const L = pack.lineSkip || {}, opts = (pack.stays && pack.stays.options) || [], o = opts.find(x => x.id === stayId);
    const days = o && Number.isFinite(o.bookDays) ? o.bookDays : L.bookDays || 0, stay = days > (L.bookDays || 0);
    const d = new Date(visit + 'T12:00:00Z'); d.setUTCDate(d.getUTCDate() - days);
    return { days, stay, at: L.bookAt || '', date: stay || isNaN(d) ? null : d.toISOString().slice(0, 10) };
  }

  return { has, products, covers, normalize, toggle, setAt, state, suggest, windowFor, offer, bookFrom };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKPASS;
