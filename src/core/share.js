/* The day plan as plain text to send to the group (via the phone's share sheet).
 * Pure function, no DOM, no network. Nothing is uploaded: the visitor picks the app it goes to.
 * Live posted waits are left out on purpose (the live-data provider's terms don't allow passing the data on).
 * Unit tests: tests/test_share.mjs. Inlined into the app by build.py.
 *
 * d = { park, date (label), hours, stops: [{ time, name, kind, done, note }], mode, link, credit }
 *
 * Plan links: the whole plan travels inside the link itself (no account, no server, nothing stored online).
 *   planToken(plan) -> short text token;  readToken(token) -> plan or null (untrusted input: checked and capped)
 *   planLink(base, token) -> base + '#p=' + token;  tokenFrom(url) -> token from '#p=', '?p=' or '&p='
 * plan = { park, date: 'YYYY-MM-DD', mode,
 *          setup: { rides, arrival, arriveAt, food: { place, slot, at, ahead }, extra: { id: bool }, adds, keep },
 *          stops: [{ ref, t }] }   (stops = the sender's order and planned minutes, for showing the day; optional)
 * The sender's access needs, rider height, finished stops and car spot are never put in the link, and nor are
 * live posted waits. Ids are checked against the park pack by the app (PLANSETUP.normalize), not here.
 */
const PARKSHARE = (function () {
  const ICON = { ride: '🎢', show: '🎭', food: '🍴', own: '📍', start: '🚩' };
  const clean = s => String(s == null ? '' : s).replace(/[\r\n\t]+/g, ' ').replace(/\s+/g, ' ').trim();

  function dayText(d) {
    const out = [];
    out.push(clean(`${d.park || 'Park day'}: ${d.date || ''}`).replace(/:\s*$/, ''));
    if (d.hours) out.push(clean(d.hours));
    out.push('');
    for (const s of d.stops || []) {
      if (!s || !s.name) continue;
      const t = clean(s.time), ic = ICON[s.kind] || '•';
      out.push(`${t ? t + '  ' : ''}${ic} ${clean(s.name)}${s.done ? ' ✓' : ''}${s.note ? ' (' + clean(s.note) + ')' : ''}`);
    }
    out.push('');
    out.push((d.mode ? clean(d.mode) + '. ' : '') + 'Times are estimates and shift with live waits.');
    if (d.link) { out.push(''); out.push('Open this day in Parkloop:'); out.push(String(d.link).replace(/\s+/g, '')); }
    if (d.credit) out.push(clean(d.credit));
    return out.join('\n').replace(/\n{3,}/g, '\n\n').trim();
  }

  /* ---------- plan links ---------- */
  const TOKEN_V = '1', MAX_TOKEN = 6000;
  const str = (v, n) => typeof v === 'string' ? v.slice(0, n || 120) : '';
  const int = (v, lo, hi) => Number.isFinite(v) ? Math.max(lo, Math.min(hi, Math.round(v))) : null;
  const ISO = /^\d{4}-\d{2}-\d{2}$/;
  const isDate = d => typeof d === 'string' && ISO.test(d) && !isNaN(Date.parse(d + 'T12:00:00Z'));
  const idList = (a, n) => Array.isArray(a) ? [...new Set(a.filter(x => typeof x === 'string' && x).map(x => x.slice(0, 120)))].slice(0, n) : [];

  function b64urlEncode(text) {
    const bytes = new TextEncoder().encode(text); let bin = '';
    for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }
  function b64urlDecode(t) {
    const bin = atob(t.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((t.length + 3) % 4));
    const bytes = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new TextDecoder('utf-8', { fatal: true }).decode(bytes);
  }

  /* Compact form: short keys; an id that names one of the visitor's own stops is written '@<index>'. */
  function planToken(plan) {
    const st = (plan && plan.setup) || {}, adds = Array.isArray(st.adds) ? st.adds : [];
    const ref = id => { const k = adds.findIndex(x => x && x.id === id); return k >= 0 ? '@' + k : id; };
    const o = adds.map(x => {
      if (x.again) return [1, x.again, +String(x.id).split(':').pop() || 2, x.after ? ref(x.after) : 0];
      return [0, x.id, x.name, x.kind || '', Math.round(x.xy[0] * 10) / 10, Math.round(x.xy[1] * 10) / 10, x.min, x.dining || 0, x.after ? ref(x.after) : 0];
    });
    const f = st.food || {};
    const c = { v: 1, p: plan.park, d: plan.date, m: plan.mode || '', r: st.rides || [], a: st.arrival || '',
      t: Number.isFinite(st.arriveAt) ? st.arriveAt : null, f: [f.place || 0, f.slot || 0, Number.isFinite(f.at) ? f.at : null, f.ahead === false ? 0 : 1],
      x: Object.keys(st.extra || {}).filter(k => st.extra[k] === true), o, k: (st.keep || []).map(ref),
      s: (plan.stops || []).filter(x => x && x.ref).map(x => [ref(x.ref), Number.isFinite(x.t) ? Math.round(x.t) : null]) };
    return TOKEN_V + b64urlEncode(JSON.stringify(c));
  }

  function readToken(token) {
    if (typeof token !== 'string' || token.length < 4 || token.length > MAX_TOKEN || token[0] !== TOKEN_V || !/^[A-Za-z0-9_-]+$/.test(token.slice(1))) return null;
    let c; try { c = JSON.parse(b64urlDecode(token.slice(1))) } catch (e) { return null }
    if (!c || typeof c !== 'object' || c.v !== 1 || typeof c.p !== 'string' || !/^[a-z0-9-]{1,40}$/.test(c.p) || !isDate(c.d)) return null;
    const raw = Array.isArray(c.o) ? c.o.slice(0, 30) : [], ids = [];
    // own stops: ids first, so '@k' references can be turned back into ids
    for (const x of raw) ids.push(!Array.isArray(x) ? null : x[0] === 1 ? 'again:' + str(x[1]) + ':' + (int(x[2], 2, 9) || 2) : str(x[1]));
    const deref = v => { if (typeof v !== 'string') return ''; const m = v.match(/^@(\d+)$/); return m ? (ids[+m[1]] || '') : v.slice(0, 120) };
    const adds = [];
    raw.forEach((x, k) => {
      if (!ids[k]) return; let e;
      if (x[0] === 1) { if (!str(x[1])) return; e = { id: ids[k], again: str(x[1]) } }
      else {
        const xy = [Number(x[4]), Number(x[5])];
        if (!/^place:/.test(ids[k]) || !str(x[2], 80).trim() || !xy.every(Number.isFinite)) return;
        e = { id: ids[k], name: str(x[2], 80).trim(), kind: str(x[3], 20), xy, min: int(x[6], 5, 180) || 10 };
        if (typeof x[7] === 'string' && x[7]) e.dining = str(x[7]);
      }
      const af = deref(x[x[0] === 1 ? 3 : 8]); if (af && af !== e.id) e.after = af;
      adds.push(e);
    });
    const f = Array.isArray(c.f) ? c.f : [];
    const setup = { rides: idList(c.r, 200), arrival: str(c.a, 40), arriveAt: int(c.t, 0, 1439),
      food: { place: typeof f[0] === 'string' && f[0] ? str(f[0]) : null, slot: typeof f[1] === 'string' && f[1] ? str(f[1], 40) : null, at: int(f[2], 0, 1439), ahead: f[3] !== 0 },
      extra: {}, adds, keep: idList(Array.isArray(c.k) ? c.k.map(deref) : [], 60) };
    for (const id of idList(c.x, 10)) setup.extra[id] = true;
    const stops = (Array.isArray(c.s) ? c.s.slice(0, 120) : []).filter(Array.isArray).map(x => ({ ref: deref(x[0]), t: int(x[1], 0, 2879) })).filter(x => x.ref);
    return { park: c.p, date: c.d, mode: str(c.m, 20), setup, stops };
  }

  function planLink(base, token) { return String(base).replace(/#.*$/, '') + '#p=' + token; }
  function tokenFrom(url) { const m = String(url || '').match(/[#?&]p=([A-Za-z0-9_-]+)/); return m ? m[1] : null; }

  return { dayText, planToken, readToken, planLink, tokenFrom, MAX_TOKEN };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKSHARE;
