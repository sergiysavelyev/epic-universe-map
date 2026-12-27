/* The day plan as plain text to send to the group (via the phone's share sheet).
 * Pure function, no DOM, no network. Nothing is uploaded: the visitor picks the app it goes to.
 * Live posted waits are left out on purpose (the live-data provider's terms don't allow passing the data on).
 * Unit tests: tests/test_share.mjs. Inlined into the app by build.py.
 *
 * d = { park, date (label), hours, stops: [{ time, name, kind, icon?, done, note }], mode, file (a line about the attached plan file), credit }
 *
 * Plan files: the whole plan goes in a small file sent along with the text (no account, no server).
 *   planFile(plan) -> file text (JSON);  readPlanFile(text) -> plan or null (untrusted input: checked and capped)
 *   fileName(plan) -> e.g. 'parkloop-test-park-2026-12-19.json'
 * plan = { park, date: 'YYYY-MM-DD', mode,
 *          setup: { rides, arrival, arriveAt, food: { place, slot, at, ahead }, extra: { id: bool }, stay, adds, keep },
 *          stops: [{ ref, t }] }   (stops = the sender's order and planned minutes; optional)
 * The sender's access needs, rider height, finished stops and car spot are never put in the file, and nor are
 * live posted waits. Ids are checked against the park pack by the app (PLANSETUP.normalize), not here.
 */
const PARKSHARE = (function () {
  const ICON = { ride: '🎢', show: '🎭', food: '🍴', own: '📍', start: '🚩' };
  // a ride's own icon (src/core/icons.js) where an emoji fits; the rest use the ride emoji
  const RIDE = { boat: '🚤', waterboat: '🚤', carousel: '🎠', kart: '🏎️', safari: '🚙', train: '🚂', trail: '🐾', meet: '👋', mountain: '🏔️', saucer: '🛸', cockpit: '🚀', rover: '🚀', engine: '🚂', shooter: '🎯', pencil: '✏️', exhibit: '🖼️', film: '🎬', cablecar: '🚠', bus: '🚌', walk: '🚶', car: '🚗' };
  const clean = s => String(s == null ? '' : s).replace(/[\r\n\t]+/g, ' ').replace(/\s+/g, ' ').trim();

  function dayText(d) {
    const out = [];
    out.push(clean(`${d.park || 'Park day'}: ${d.date || ''}`).replace(/:\s*$/, ''));
    if (d.hours) out.push(clean(d.hours));
    out.push('');
    for (const s of d.stops || []) {
      if (!s || !s.name) continue;
      const t = clean(s.time), ic = (s.kind === 'ride' && RIDE[s.icon]) || ICON[s.kind] || '•';
      out.push(`${t ? t + '  ' : ''}${ic} ${clean(s.name)}${s.done ? ' ✓' : ''}${s.note ? ' (' + clean(s.note) + ')' : ''}`);
    }
    out.push('');
    out.push((d.mode ? clean(d.mode) + '. ' : '') + 'Times are estimates and shift with live waits.');
    if (d.file) { out.push(''); out.push(clean(d.file)); }
    if (d.credit) out.push(clean(d.credit));
    return out.join('\n').replace(/\n{3,}/g, '\n\n').trim();
  }

  /* ---------- plan files ---------- */
  const MARK = 'parkloopDay', MAX_FILE = 65536;
  const str = (v, n) => typeof v === 'string' ? v.slice(0, n || 120) : '';
  const int = (v, lo, hi) => Number.isFinite(v) ? Math.max(lo, Math.min(hi, Math.round(v))) : null;
  const isDate = d => typeof d === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(d) && !isNaN(Date.parse(d + 'T12:00:00Z'));
  const idList = (a, n) => Array.isArray(a) ? [...new Set(a.filter(x => typeof x === 'string' && x).map(x => x.slice(0, 120)))].slice(0, n) : [];

  // Only the fields listed here are written, so nothing else in the visitor's setup can slip in.
  function cleanAdd(x) {
    if (!x || typeof x !== 'object' || typeof x.id !== 'string') return null;
    const af = typeof x.after === 'string' && x.after && x.after !== x.id ? x.after.slice(0, 120) : null;
    if (x.again) {
      const m = x.id.match(/^again:(.+):(\d+)$/); if (!m || m[1] !== x.again) return null;
      const e = { id: x.id.slice(0, 140), again: str(x.again) }; if (af) e.after = af; return e;
    }
    const xy = Array.isArray(x.xy) ? [Number(x.xy[0]), Number(x.xy[1])] : [];
    if (!/^place:/.test(x.id) || !str(x.name, 80).trim() || xy.length !== 2 || !xy.every(Number.isFinite)) return null;
    const e = { id: x.id.slice(0, 140), name: str(x.name, 80).trim(), kind: str(x.kind, 20), xy: xy.map(v => Math.round(v * 10) / 10), min: int(x.min, 5, 180) || 10 };
    if (typeof x.dining === 'string' && x.dining) e.dining = str(x.dining);
    if (af) e.after = af;
    return e;
  }
  function cleanPlan(p) {
    if (!p || typeof p !== 'object' || typeof p.park !== 'string' || !/^[a-z0-9-]{1,40}$/.test(p.park) || !isDate(p.date)) return null;
    const st = p.setup && typeof p.setup === 'object' ? p.setup : {}, f = st.food && typeof st.food === 'object' ? st.food : {};
    const setup = { rides: idList(st.rides, 200), arrival: str(st.arrival, 40), arriveAt: int(st.arriveAt, 0, 1439),
      food: { place: typeof f.place === 'string' && f.place ? str(f.place) : null, slot: typeof f.slot === 'string' && f.slot ? str(f.slot, 40) : null, at: int(f.at, 0, 1439), ahead: f.ahead !== false },
      extra: {}, stay: typeof st.stay === 'string' && st.stay ? str(st.stay, 40) : null, adds: (Array.isArray(st.adds) ? st.adds.slice(0, 30) : []).map(cleanAdd).filter(Boolean), keep: idList(st.keep, 60) };
    if (st.extra && typeof st.extra === 'object') for (const k of Object.keys(st.extra).slice(0, 10)) if (st.extra[k] === true) setup.extra[str(k, 40)] = true;
    const stops = (Array.isArray(p.stops) ? p.stops.slice(0, 120) : []).filter(x => x && typeof x.ref === 'string' && x.ref).map(x => ({ ref: x.ref.slice(0, 140), t: int(x.t, 0, 2879) }));
    return { park: p.park, date: p.date, mode: str(p.mode, 20), setup, stops };
  }

  function planFile(plan) { const p = cleanPlan(plan); return p ? JSON.stringify({ [MARK]: 1, app: 'Parkloop', plan: p }, null, 1) : null; }
  function fileName(plan) { return 'parkloop-' + String(plan && plan.park || 'park').replace(/[^a-z0-9-]/gi, '') + '-' + (plan && isDate(plan.date) ? plan.date : 'day') + '.json'; }
  function readPlanFile(text) {
    if (typeof text !== 'string' || text.length > MAX_FILE) return null;
    let o; try { o = JSON.parse(text.replace(/^﻿/, '')) } catch (e) { return null }
    return o && typeof o === 'object' && o[MARK] === 1 ? cleanPlan(o.plan) : null;
  }

  return { dayText, planFile, readPlanFile, fileName, MAX_FILE };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKSHARE;
