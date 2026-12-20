/* Distances in the units the phone's region uses: miles and feet in the US (also Liberia and Myanmar), miles and yards
 * in the UK, kilometres and metres everywhere else (Sergiy 2026-12-20). Pure functions, no DOM.
 * Unit tests: tests/test_units.mjs. Inlined into the app by build.py (/*__UNITS_CORE__*\/).
 */
const PARKUNITS = (function () {
  const BY = { US: 'us', LR: 'us', MM: 'us', GB: 'uk' };
  const FT = 0.3048, YD = 0.9144, MI = 1609.344;
  // the region of a locale tag ("en-US", "de_DE", "en" -> its likely region)
  function region(tag) {
    tag = String(tag || '').replace(/_/g, '-');
    try {
      if (typeof Intl !== 'undefined' && Intl.Locale) {
        const l = new Intl.Locale(tag);
        if (l.region) return l.region.toUpperCase();
        const x = l.maximize ? l.maximize() : null;
        if (x && x.region) return x.region.toUpperCase();
      }
    } catch (e) { /* not a valid tag */ }
    const m = tag.match(/-([A-Za-z]{2})(?:-|$)/);
    return m ? m[1].toUpperCase() : '';
  }
  /* 'us' | 'uk' | 'metric' for a locale tag or a list of them (navigator.languages); the first tag decides. */
  function system(tags) {
    const list = (Array.isArray(tags) ? tags : [tags]).filter(Boolean);
    return BY[region(list[0] || 'en-US')] || 'metric';
  }
  const one = v => (v < 9.95 ? (Math.round(v * 10) / 10).toFixed(1) : String(Math.round(v)));
  /* A short distance label: "350 ft", "0.4 mi", "120 yd", "80 m", "1.2 km". Short spans round to 10 ft / 10 yd / 1 m. */
  function fmt(m, sys) {
    m = Math.max(0, +m || 0);
    if (sys === 'us' || sys === 'uk') {
      if (m < 0.1 * MI) {
        if (sys === 'us') return Math.max(m > 0 ? 10 : 0, Math.round(m / FT / 10) * 10) + ' ft';
        return Math.max(m > 0 ? 10 : 0, Math.round(m / YD / 10) * 10) + ' yd';
      }
      return one(m / MI) + ' mi';
    }
    return m < 1000 ? Math.round(m) + ' m' : one(m / 1000) + ' km';
  }
  /* A day total in the big unit, for a stat tile: { v: '2.3', u: 'mi' } or { v: '3.7', u: 'km' }. */
  function big(m, sys) {
    m = Math.max(0, +m || 0);
    const imp = sys === 'us' || sys === 'uk';
    return { v: one(imp ? m / MI : m / 1000), u: imp ? 'mi' : 'km' };
  }
  /* Walking inside a ride: the line, the walk to the ride vehicle and the exit, not the ride itself. Surveys don't map
   * queue paths, so this is an estimate from the size of the ride's building: about k x the square root of its floor area
   * (a line that winds through the building), kept between min and max. A ride without a building (outdoor queue) gets
   * `outdoor`. o comes from the park pack (rideWalk); every value has a default. */
  function rideWalk(area, o) {
    o = o || {};
    const k = o.k || 2.5, lo = o.min || 60, hi = o.max || 500;
    if (!(area > 0)) return o.outdoor || 150;
    return Math.round(Math.max(lo, Math.min(hi, k * Math.sqrt(area))));
  }
  return { region, system, fmt, big, rideWalk, MI };
})();
if (typeof module !== 'undefined') module.exports = PARKUNITS;
