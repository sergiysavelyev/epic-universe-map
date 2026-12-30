/* Park hop core: several parks on one day, and how to get from one to the next.
 * Pure functions, no DOM, no park specifics. Unit-tested in tests/test_hops.mjs.
 *
 * data = parks/links.json (which parks are linked, and the ways between them) with the map lines from links-lines.json:
 *   { groups: { name: { ticket, car } }, links: [{ parks: [a, b], ticket?, options: [...] }], lines: { 'a|b|id': { m, line } }, water: [...] }
 * Saved state is { v: 1, days: { 'YYYY-MM-DD': { order: [parkId], go: { 'a>b': { by, leave } } } } }, kept on this device only.
 *   order = the parks in the order they are visited, go = the way there (option id) and the minute to be at its stop.
 * Whatever is not saved gets a sensible default, so every page of the app works out the same day.
 * Minutes are after midnight in the park's time zone.
 */
const PARKHOP = (function () {
  const VERSION = 1, STEP = 15, STAY = 45; // leave times move in steps; at least STAY minutes are left in a park
  const key = (a, b) => a + '>' + b;
  const toMin = s => { const m = String(s || '').match(/(\d+):(\d+)\s*(AM|PM)/i); return m ? (+m[1] % 12 + (/PM/i.test(m[3]) ? 12 : 0)) * 60 + +m[2] : null; };
  const up = (v, n) => Math.ceil(v / n) * n, near = (v, n) => Math.round(v / n) * n;

  function linkOf(data, a, b) { return ((data && data.links) || []).find(l => l.parks.includes(a) && l.parks.includes(b) && a !== b) || null; }

  /* Parks of different areas (Orlando, California) can't share a day: the park of `parks` that keeps `park` off it, or null.
   * areaOf = parkId => area name. */
  function apart(areaOf, parks, park) { return (parks || []).find(q => (areaOf(q) || '') !== (areaOf(park) || '')) || null; }

  // What the ticket has to include for the parks of a day, in order: a link with its own words (a water park) says it, the others the group's
  function tickets(data, group, order) {
    const G = ((data && data.groups) || {})[group] || {}, out = [];
    for (let i = 1; i < (order || []).length; i++) { const l = linkOf(data, order[i - 1], order[i]), t = (l && l.ticket) || G.ticket; if (t && !out.includes(t)) out.push(t); }
    return out;
  }

  /* The ways from park a to park b on a date, best first. names = { parkId: short name } fills {a} and {b}.
   * from/to = the arrival mode that stands for the stop in each park, mins = minutes to plan with,
   * shut = { why, to } when it doesn't run that day, opens = first minute it runs (null: before the parks open). */
  function options(data, a, b, date, names) {
    const l = linkOf(data, a, b); if (!l) return [];
    const back = l.parks[0] !== a, nm = names || {}, fill = s => String(s).split('{a}').join(nm[a] || a).split('{b}').join(nm[b] || b);
    return l.options.map(o => {
      const shut = (o.closed || []).find(c => c.from <= date && date <= c.to) || null, md = back ? o.modes.slice().reverse() : o.modes;
      const L = ((data.lines || {})[l.parks.join('|') + '|' + o.id]) || null, pick = v => Array.isArray(v) && v.length > 1 ? v[back ? 1 : 0] : null;
      const min = (back && o.minBack) || o.min; let line = null, m = null;
      if (L) { line = pick(L.line) || (back ? L.line[0].slice().reverse() : L.line[0]); m = pick(L.m) || [].concat(L.m)[0]; }
      return { id: o.id, label: o.label, icon: o.icon, from: md[0], to: md[1], min: min.slice(), mins: up((min[0] + min[1]) / 2, 5), hint: fill(o.hint || ''),
        steps: ((back && o.stepsBack) || o.steps || []).map(fill), storm: !!o.storm, car: !!o.car, opens: toMin(o.from), shut: shut ? { why: shut.why || '', to: shut.to } : null,
        line, m, stops: ((o.osm && o.osm.stops) || []).map(s => ({ name: s[0], at: [s[1], s[2]] })) };
    });
  }

  function normalize(saved) {
    const out = { v: VERSION, days: {} }, D = saved && saved.v === VERSION && saved.days && typeof saved.days === 'object' ? saved.days : {};
    for (const d of Object.keys(D)) {
      const x = D[d]; if (!/^\d{4}-\d{2}-\d{2}$/.test(d) || !x || typeof x !== 'object') continue;
      const go = {}; for (const k of Object.keys(x.go || {})) { const g = x.go[k]; if (g && typeof g === 'object') go[k] = Object.assign({}, typeof g.by === 'string' ? { by: g.by } : {}, Number.isFinite(g.leave) ? { leave: Math.round(g.leave) } : {}); }
      out.days[d] = { order: Array.isArray(x.order) ? x.order.filter((p, i, a) => typeof p === 'string' && a.indexOf(p) === i) : [], go };
    }
    return out;
  }

  /* The day's parks in visiting order: the saved order first, parks added since after them, and linked parks kept next to
   * each other (a hop only goes between linked parks). */
  function orderOf(data, saved, date, parks) {
    const s = (normalize(saved).days[date] || {}).order || [], all = s.filter(p => parks.includes(p)).concat(parks.filter(p => !s.includes(p))), out = [];
    for (const p of all) { let i = -1; out.forEach((q, k) => { if (linkOf(data, p, q)) i = k; }); out.splice(i < 0 ? out.length : i + 1, 0, p); }
    return out;
  }

  /* The whole day: { order, hops: [{ from, to, options, opt, by, leave, arrive, mins, min, max, set, left }] }.
   * o = { data, saved, date, parks: [ids visited that day], hours: parkId => { open, close }, names, left: { parkId: minute the hop out of it was marked done } }
   * leave defaults to an even split of the time between the first park's opening and the last one's close.
   * min/max = the earliest and latest sensible leave time; arrive = when you are at the next park's entrance. */
  function day(o) {
    const D = normalize(o.saved).days[o.date] || { go: {} }, order = orderOf(o.data, o.saved, o.date, o.parks), hops = [];
    let start = null;
    for (let i = 0; i < order.length - 1; i++) {
      const a = order[i], b = order[i + 1]; if (!linkOf(o.data, a, b)) { start = null; continue; }
      const A = o.hours(a), B = o.hours(b), t0 = start === null ? A.open : Math.max(start, A.open);
      let n = i + 1; while (n < order.length - 1 && linkOf(o.data, order[n], order[n + 1])) n++;
      const g = D.go[key(a, b)] || {}, opts = options(o.data, a, b, o.date, o.names), run = opts.filter(x => !x.shut);
      const split = near(t0 + (o.hours(order[n]).close - t0) / (n - i + 1), STEP);
      const lim = x => { const lo = up(Math.max(t0 + STAY, B.open - x.mins, x.opens || 0), STEP), hi = Math.floor(Math.min(A.close, B.close - x.mins - STAY) / STEP) * STEP; return [lo, Math.max(lo, hi)]; };
      const opt = run.find(x => x.id === g.by) || run[0] || opts[0], [min, max] = lim(opt);
      const leave = Math.max(min, Math.min(max, Number.isFinite(g.leave) ? g.leave : split)), left = o.left && Number.isFinite(o.left[a]) ? o.left[a] : null;
      const arrive = (left === null ? leave : left) + opt.mins;
      hops.push({ from: a, to: b, options: opts, opt, by: opt.id, leave, arrive, mins: opt.mins, min, max, left, set: Number.isFinite(g.leave) || typeof g.by === 'string' });
      start = arrive;
    }
    return { order, hops };
  }
  const outOf = (d, park) => d.hops.find(h => h.from === park) || null, into = (d, park) => d.hops.find(h => h.to === park) || null;

  /* The park the visitor is in now (today only). last = { parkId: minute of the last stop done there }.
   * On to the next park once the way there is marked done, a stop is done there, or its planned arrival has passed with
   * nothing done in the old park since it was time to leave. */
  function active(d, now, last) {
    const L = last || {}; let at = 0;
    for (let i = 0; i < d.order.length; i++) if (Number.isFinite(L[d.order[i]])) at = i;
    for (;;) {
      const p = d.order[at], h = p && outOf(d, p); if (!h) break;
      const late = now >= h.arrive && !(Number.isFinite(L[p]) && L[p] > h.leave);
      if (h.left === null && !late) break;
      at = d.order.indexOf(h.to);
    }
    return d.order[at] || null;
  }

  // What a park's own day line depends on: when this changes, a line saved earlier is out of date.
  function sig(d, park) {
    const i = into(d, park), o = outOf(d, park);
    return (i ? i.from + ',' + i.by + ',' + i.arrive : '') + '|' + (o ? o.to + ',' + o.by + ',' + o.leave : '');
  }

  function patch(saved, date, fn) { const s = normalize(saved), d = s.days[date] || { order: [], go: {} }; s.days[date] = fn(d); return s; }
  const setGo = (saved, date, a, b, ch) => patch(saved, date, d => ({ order: d.order, go: Object.assign({}, d.go, { [key(a, b)]: Object.assign({}, d.go[key(a, b)], ch) }) }));
  const setOrder = (saved, date, order) => patch(saved, date, d => ({ order: order.slice(), go: d.go }));
  // the visits of a day moved to another date: the plan for getting around goes with them
  function moveDay(saved, from, to) { const s = normalize(saved); if (s.days[from] && !s.days[to]) s.days[to] = s.days[from]; return s; }

  /* A small picture of the way: map lines as SVG paths in a w x h box (north up). Returns { line, water: [d], from, to, stops: [{ name, x, y }] } or null. */
  function sketch(data, opt, w, h, pad) {
    if (!opt || !opt.line || opt.line.length < 2) return null;
    const P = pad === undefined ? 14 : pad, la = opt.line.map(p => p[0]), lo = opt.line.map(p => p[1]), k = Math.cos((Math.min(...la) + Math.max(...la)) / 2 * Math.PI / 180);
    const x0 = Math.min(...lo) * k, x1 = Math.max(...lo) * k, y0 = Math.min(...la), y1 = Math.max(...la), s = Math.min((w - 2 * P) / ((x1 - x0) || 1e-9), (h - 2 * P) / ((y1 - y0) || 1e-9));
    const ox = (w - (x1 - x0) * s) / 2, oy = (h - (y1 - y0) * s) / 2, r = v => Math.round(v * 10) / 10;
    const XY = p => [r(ox + (p[1] * k - x0) * s), r(oy + (y1 - p[0]) * s)], path = l => 'M' + l.map(p => XY(p).join(' ')).join('L');
    const inBox = l => { const q = l.map(XY); return Math.max(...q.map(p => p[0])) > 0 && Math.min(...q.map(p => p[0])) < w && Math.max(...q.map(p => p[1])) > 0 && Math.min(...q.map(p => p[1])) < h; };
    return { line: path(opt.line), water: (data.water || []).filter(inBox).map(l => path(l) + 'Z'), from: XY(opt.line[0]), to: XY(opt.line[opt.line.length - 1]), stops: opt.stops.map(q => { const c = XY(q.at); return { name: q.name, x: c[0], y: c[1] }; }) };
  }

  return { apart, tickets, VERSION, STEP, linkOf, options, normalize, orderOf, day, outOf, into, active, sig, setGo, setOrder, moveDay, sketch };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKHOP;
