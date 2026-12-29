/* Picking a time on rolling wheels (Sergiy 2026-12-29): hours, minutes and AM/PM, or hours 00 to 23 when the phone runs on a
 * 24-hour clock. Times are minutes after midnight. Pure functions, no DOM; the sheet itself is TIMEPICK in template3d.html.
 * Unit tests: tests/test_wheel.mjs. Inlined into the app by build.py (/*__WHEEL_CORE__*\/).
 */
const PARKWHEEL = (function () {
  const two = n => String(n).padStart(2, '0');
  /* Does this phone show 24-hour times? phone = the phone's own clock setting when the app can read it (true / false), which
   * wins over the language: a phone in US English can still run on a 24-hour clock. Else the locale's usual clock. */
  function h24(tags, phone) {
    if (typeof phone === 'boolean') return phone;
    const tag = (Array.isArray(tags) ? tags : [tags]).filter(Boolean)[0];
    try { return /^h2/.test(new Intl.DateTimeFormat(tag || 'en-US', { hour: 'numeric' }).resolvedOptions().hourCycle || ''); } catch (e) { return false; }
  }
  // 570 -> "9:30 AM" or "09:30"
  function label(min, is24) {
    const m = ((Math.round(min) % 1440) + 1440) % 1440, h = Math.floor(m / 60);
    return is24 ? two(h) + ':' + two(m % 60) : (h % 12 || 12) + ':' + two(m % 60) + (h < 12 ? ' AM' : ' PM');
  }
  // the stored form of a time field: 570 <-> "09:30"; parse gives null for anything else
  const value = min => label(min, true);
  function parse(s) { const m = String(s || '').match(/^(\d{1,2}):(\d{2})$/); return m && +m[1] < 24 && +m[2] < 60 ? +m[1] * 60 + +m[2] : null; }
  /* The wheels for a time: [{ id: 'h' | 'm' | 'p', name, items: [{ v, t }], at, loop }]. Minutes go in steps; a time between two
   * steps keeps its own minute on the wheel, so opening the wheels never changes it. */
  function wheels(min, is24, step) {
    const h = Math.floor(min / 60) % 24, m = Math.round(min) % 60, s = step || 5, hs = [], ms = new Set([m]);
    for (let i = 0; i < (is24 ? 24 : 12); i++) hs.push({ v: i, t: is24 ? two(i) : String(i || 12) });
    for (let i = 0; i < 60; i += s) ms.add(i);
    const mi = [...ms].sort((a, b) => a - b).map(v => ({ v, t: two(v) }));
    const out = [{ id: 'h', name: 'Hour', items: hs, at: is24 ? h : h % 12, loop: true }, { id: 'm', name: 'Minutes', items: mi, at: mi.findIndex(x => x.v === m), loop: true }];
    if (!is24) out.push({ id: 'p', name: 'AM or PM', items: [{ v: 0, t: 'AM' }, { v: 1, t: 'PM' }], at: h < 12 ? 0 : 1, loop: false });
    return out;
  }
  // the time the wheels show: { h, m, p } (p left out on a 24-hour clock)
  const read = o => (o.p === undefined ? o.h : o.h % 12 + 12 * o.p) * 60 + o.m;
  /* The nearest time that can be picked, between lo and hi (either may be null). On a 12-hour clock a time outside is first
   * tried in the other half of the day, so rolling 9 AM to 3 in a park that opens at 9 gives 3 PM. */
  function fit(min, lo, hi, is24, step) {
    const s = step || 5, a = lo === null || lo === undefined ? 0 : lo, b = Math.min(1439, hi === null || hi === undefined ? 1439 : hi);
    const ok = m => m >= a && m <= b; if (ok(min) || b < a) return min;
    if (!is24) { const o = min < 720 ? min + 720 : min - 720; if (ok(o)) return o; }
    const up = Math.ceil(a / s) * s, dn = Math.floor(b / s) * s;
    return min < a ? (ok(up) ? up : a) : ok(dn) ? dn : b;
  }
  return { h24, label, value, parse, wheels, read, fit };
})();
if (typeof module !== 'undefined') module.exports = PARKWHEEL;
