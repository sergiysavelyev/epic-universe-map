/* Crowd estimate for a park day, from free signals that need no account or key:
 *   - the day of the week and the month (park pack weights, from published wait-time analyses)
 *   - US public holidays and long weekends, Thanksgiving week and Easter week (computed here, no network)
 *   - holiday periods and local school breaks listed in the park pack
 *   - the park's published hours for the date (longer hours usually mean the park expects more people)
 *   - the weather forecast for the date, when one exists (rain keeps some people away)
 * On the day itself the app uses live posted waits instead (see live()).
 * Plain JavaScript, no DOM: the same code runs in the web app, the mobile apps and the unit tests.
 * The result is an estimate on a 1-10 scale where 5 means the park's typical waits. */
const PARKCROWD = (function () {
  const VERSION = 1;
  const pad = n => String(n).padStart(2, '0');
  const iso = (y, m, d) => { const t = new Date(Date.UTC(y, m - 1, d)); return t.toISOString().slice(0, 10); };
  const addDays = (date, n) => new Date(Date.parse(date + 'T12:00:00Z') + n * 86400000).toISOString().slice(0, 10);
  const dow = date => new Date(date + 'T12:00:00Z').getUTCDay();

  // nth weekday (0=Sun) of a month; n = -1 for the last one
  function nthDow(y, m, wd, n) {
    if (n > 0) { const first = new Date(Date.UTC(y, m - 1, 1)).getUTCDay(); return iso(y, m, 1 + ((wd - first + 7) % 7) + (n - 1) * 7); }
    const lastDay = new Date(Date.UTC(y, m, 0)).getUTCDate(), last = new Date(Date.UTC(y, m - 1, lastDay)).getUTCDay();
    return iso(y, m, lastDay - ((last - wd + 7) % 7));
  }
  // Western Easter Sunday (anonymous Gregorian algorithm)
  function easter(y) {
    const a = y % 19, b = Math.floor(y / 100), c = y % 100, d = Math.floor(b / 4), e = b % 4, f = Math.floor((b + 8) / 25), g = Math.floor((b - f + 1) / 3);
    const h = (19 * a + b - d - g + 15) % 30, i = Math.floor(c / 4), k = c % 4, l = (32 + 2 * e + 2 * i - h - k) % 7, m = Math.floor((a + 11 * h + 22 * l) / 451);
    const month = Math.floor((h + l - 7 * m + 114) / 31), day = ((h + l - 7 * m + 114) % 31) + 1;
    return iso(y, month, day);
  }
  // US federal holidays for a year, as observed (a Saturday holiday is observed Friday, a Sunday one Monday)
  function usHolidays(y) {
    const obs = d => { const w = dow(d); return w === 6 ? addDays(d, -1) : w === 0 ? addDays(d, 1) : d; };
    return [
      { date: obs(iso(y, 1, 1)), name: "New Year's Day" },
      { date: nthDow(y, 1, 1, 3), name: 'Martin Luther King Jr. Day' },
      { date: nthDow(y, 2, 1, 3), name: "Presidents' Day" },
      { date: nthDow(y, 5, 1, -1), name: 'Memorial Day' },
      { date: obs(iso(y, 6, 19)), name: 'Juneteenth' },
      { date: obs(iso(y, 7, 4)), name: 'Independence Day' },
      { date: nthDow(y, 9, 1, 1), name: 'Labor Day' },
      { date: nthDow(y, 10, 1, 2), name: 'Columbus Day' },
      { date: obs(iso(y, 11, 11)), name: 'Veterans Day' },
      { date: nthDow(y, 11, 4, 4), name: 'Thanksgiving' },
      { date: obs(iso(y, 12, 25)), name: 'Christmas Day' },
    ];
  }
  const inMD = (date, from, to) => { const md = date.slice(5); return from <= to ? md >= from && md <= to : md >= from || md <= to; };

  /* Estimate a date's crowd.
   * model: the park pack's crowdModel; sig: { hoursMin?, rain?: { pop, thunder } } (both optional)
   * Returns { level 1-10, score, word, reasons: [text] } (reasons: the biggest effects, largest first) */
  // Before a park is picked: the average of the parks' own estimates for the date, the same whichever park is open.
  function overall(models, date) {
    const l = (models || []).map(m => estimate(m, date).level); if (!l.length) return null;
    const level = Math.round(l.reduce((a, b) => a + b, 0) / l.length); return { level, word: word(level) };
  }
  function estimate(model, date, sig) {
    const M = model || {}, y = +date.slice(0, 4), w = dow(date), parts = [];
    const add = (v, text) => { if (v) parts.push({ v, text }); };
    const DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
    const dv = (M.dow || [])[w] || 0; add(dv, `${DAYS[w]}s are usually ${dv < 0 ? 'lighter' : 'busier'}`);
    const mv = (M.month || [])[+date.slice(5, 7) - 1] || 0; add(mv, mv < 0 ? 'a quieter time of year' : 'a busier time of year');
    // holidays: the stronger of the holiday effects counts, not all of them
    const H = M.holidays || {}, hol = [];
    const tg = usHolidays(y).find(h => h.name === 'Thanksgiving').date;
    if (H.thanksgivingWeek && date >= addDays(tg, -5) && date <= addDays(tg, 3)) hol.push({ v: H.thanksgivingWeek, text: 'Thanksgiving week' });
    const ea = easter(y);
    if (H.easterWeek && date >= addDays(ea, -7) && date <= addDays(ea, 1)) hol.push({ v: H.easterWeek, text: 'Easter week' });
    for (const h of usHolidays(y).concat(usHolidays(y + 1))) {
      const hw = dow(h.date);
      if (h.date === date && H.holiday) hol.push({ v: H.holiday, text: h.name });
      // a Monday or Friday holiday makes a long weekend; the days before a Monday holiday are the busy ones
      if (H.longWeekend && (hw === 1 && (date === addDays(h.date, -2) || date === addDays(h.date, -1)) || hw === 5 && (date === addDays(h.date, 1) || date === addDays(h.date, 2))))
        hol.push({ v: H.longWeekend, text: `${h.name} weekend` });
    }
    for (const p of M.periods || []) if (inMD(date, p.from, p.to)) hol.push({ v: p.add, text: p.name });
    if (hol.length) { const top = hol.reduce((a, b) => b.v > a.v ? b : a); add(top.v, top.text); }
    for (const s of M.schoolBreaks || []) if ((s.ranges || []).some(r => date >= r[0] && date <= r[1])) { add(s.add, s.name); break; }
    // hours: a longer day than usual, or a shorter one
    if (sig && Number.isFinite(sig.hoursMin) && M.hours && M.hours.typicalMin) {
      const dh = (sig.hoursMin - M.hours.typicalMin) / 60, v = Math.max(-M.hours.max, Math.min(M.hours.max, dh * M.hours.perHour));
      if (Math.abs(v) >= 0.25) add(v, v > 0 ? 'longer park hours than usual' : 'shorter park hours than usual');
    }
    if (sig && sig.rain && M.weather) {
      if (sig.rain.thunder && M.weather.thunderAdd) add(M.weather.thunderAdd, 'storms in the forecast');
      else if (sig.rain.pop >= (M.weather.rainPop || 60) && M.weather.rainAdd) add(M.weather.rainAdd, 'rain in the forecast');
    }
    const score = (Number.isFinite(M.base) ? M.base : 5) + parts.reduce((s, p) => s + p.v, 0);
    const level = Math.max(1, Math.min(10, Math.round(score)));
    const reasons = parts.filter(p => Math.abs(p.v) >= 0.5).sort((a, b) => Math.abs(b.v) - Math.abs(a.v)).slice(0, 3).map(p => p.text);
    return { level, score: Math.round(score * 10) / 10, word: word(level), reasons };
  }
  function word(level) { return level <= 3 ? 'Quiet' : level <= 6 ? 'Moderate' : level <= 8 ? 'Busy' : 'Very busy'; }

  /* Live crowd from posted waits: 5 means waits match the park's typical waits at this time of day.
   * pairs: [{ posted, typical }] for rides that are operating now */
  function live(pairs) {
    let s = 0, t = 0;
    for (const p of pairs || []) if (Number.isFinite(p.posted) && Number.isFinite(p.typical) && p.typical > 0) { s += p.posted; t += p.typical; }
    return t ? Math.max(1, Math.min(10, Math.round(5 * s / t))) : null;
  }

  // Daytime rain for one date from hourly forecast periods [{ date, min, pop, thunder }] between open and close minutes
  function rainFor(periods, date, open, close) {
    const ps = (periods || []).filter(p => p.date === date && p.min >= open && p.min < close);
    if (ps.length < 4) return null;
    return { pop: Math.round(ps.reduce((s, p) => s + (p.pop || 0), 0) / ps.length), thunder: ps.filter(p => p.thunder && p.pop >= 40).length >= 2 };
  }

  return { overall, VERSION, usHolidays, easter, nthDow, estimate, word, live, rainFor };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKCROWD;
