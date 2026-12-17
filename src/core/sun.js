/* Where the sun is over a park at a given moment, and how much daylight that gives the map.
 * Pure functions, no DOM, no network. The park's latitude, longitude and time zone come from its pack.
 * Sun position: the NOAA / Astronomical Almanac low-precision formulas (about 0.1 degree, plenty for lighting).
 * Unit tests: tests/test_sun.mjs. Inlined into the app by build.py.
 */
const PARKSUN = (function () {
  const RAD = Math.PI / 180;

  // ms since 1970 -> { alt, az } in degrees. az counts clockwise from north (90 = east).
  function position(ms, lat, lon) {
    const d = ms / 86400000 + 2440587.5 - 2451545.0;         // days since J2000.0
    const g = (357.529 + 0.98560028 * d) * RAD;              // mean anomaly
    const q = 280.459 + 0.98564736 * d;                      // mean longitude
    const L = (q + 1.915 * Math.sin(g) + 0.020 * Math.sin(2 * g)) * RAD;  // ecliptic longitude
    const e = (23.439 - 0.00000036 * d) * RAD;               // obliquity
    const ra = Math.atan2(Math.cos(e) * Math.sin(L), Math.cos(L));
    const dec = Math.asin(Math.sin(e) * Math.sin(L));
    const gmst = ((18.697374558 + 24.06570982441908 * d) % 24 + 24) % 24;  // hours
    const H = (gmst * 15 + lon) * RAD - ra;                  // local hour angle
    const la = lat * RAD;
    const alt = Math.asin(Math.sin(la) * Math.sin(dec) + Math.cos(la) * Math.cos(dec) * Math.cos(H));
    const az = Math.atan2(-Math.sin(H), Math.tan(dec) * Math.cos(la) - Math.sin(la) * Math.cos(H));
    return { alt: alt / RAD, az: ((az / RAD) % 360 + 360) % 360 };
  }

  // Offset of a time zone from UTC at a moment, in minutes (e.g. -300 for New York in winter).
  function tzOffset(ms, timeZone) {
    const f = new Intl.DateTimeFormat('en-US', { timeZone, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit' });
    const p = {}; for (const x of f.formatToParts(new Date(ms))) p[x.type] = +x.value;
    return Math.round((Date.UTC(p.year, p.month - 1, p.day, p.hour % 24, p.minute, p.second) - Math.floor(ms / 1000) * 1000) / 60000);
  }

  // "2026-12-19" + minutes after local midnight in the park's time zone -> ms since 1970.
  function epochAt(date, min, timeZone) {
    const [y, m, d] = date.split('-').map(Number);
    const guess = Date.UTC(y, m - 1, d) + min * 60000;
    let ms = guess - tzOffset(guess, timeZone) * 60000;
    ms = guess - tzOffset(ms, timeZone) * 60000;             // second pass settles a DST change
    return ms;
  }

  // How the light looks for a sun altitude (degrees): smooth weights the renderer blends.
  //   day   0..1  full daylight (1 from about 20 degrees up)
  //   warm  0..1  golden / orange low sun around sunrise and sunset
  //   night 0..1  1 once the sky is dark (12 degrees below the horizon)
  //   lit   0..1  windows and street lights switched on (from just before sunset)
  const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
  function light(alt) {
    const day = ss(-2, 15, alt);
    const night = 1 - ss(-12, -1, alt);
    const warm = Math.max(0, 1 - Math.abs(alt - 2) / 10) * (1 - night * 0.6);
    const lit = 1 - ss(-4, 4, alt);
    return { day, warm, night, lit };
  }

  // Name of the part of the day: 'morning' | 'day' | 'evening' | 'night'.
  function phase(alt, az) {
    if (alt < -6) return 'night';
    if (alt < 12) return az < 180 ? 'morning' : 'evening';
    return 'day';
  }

  // Sunrise and sunset for a date at the park, in minutes after local midnight (null at polar day / night).
  function times(date, lat, lon, timeZone) {
    const altAt = m => position(epochAt(date, m, timeZone), lat, lon).alt + 0.833;  // refraction + disc
    let noon = 0, best = -99;
    for (let m = 0; m < 1440; m += 20) { const a = altAt(m); if (a > best) { best = a; noon = m; } }
    const cross = (a, b) => {
      if (Math.sign(altAt(a)) === Math.sign(altAt(b))) return null;
      for (let i = 0; i < 20; i++) { const c = (a + b) / 2; if (Math.sign(altAt(c)) === Math.sign(altAt(a))) a = c; else b = c; }
      return Math.round((a + b) / 2);
    };
    return { sunrise: cross(Math.max(0, noon - 720), noon), sunset: cross(noon, Math.min(1439, noon + 720)), noon };
  }

  return { position, tzOffset, epochAt, light, phase, times };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKSUN;
