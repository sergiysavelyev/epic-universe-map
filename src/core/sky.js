/* What the sky is doing over a park at a given hour, from an hourly forecast, and how strongly the map should show it.
 * Pure functions, no DOM, no network. Input periods are the app's parsed hourly forecast:
 *   { date: 'YYYY-MM-DD', min: minutes after local midnight at the park, pop: 0-100 chance of rain, text: short forecast }
 * For the US parks the text is the National Weather Service hourly "shortForecast" ("Mostly Cloudy",
 * "Chance Rain Showers", "Showers And Thunderstorms Likely", ...). Another provider only needs to give similar words.
 * Rain now comes from radar when the park's pack names a radar service (radarScan, blend); the forecast fills in.
 * Everything here is an estimate; the app labels it so.
 * Unit tests: tests/test_sky.mjs. Inlined into the app by build.py.
 */
const PARKSKY = (function () {
  const WET = /rain|shower|drizzle|thunder|t-storm|storm|sleet/;
  const THUNDER = /thunder|t-storm/;

  // How cloudy the words say it is, 0 (clear) to 1 (overcast).
  function cloudOf(t) {
    if (/mostly (cloudy|overcast)/.test(t)) return 0.75;
    if (/partly (cloudy|sunny)/.test(t)) return 0.45;
    if (/mostly (sunny|clear)/.test(t)) return 0.2;
    if (/cloudy|overcast/.test(t)) return 0.95;
    if (/sunny|clear|fair/.test(t)) return 0;
    return 0.3;
  }

  // One forecast hour -> the look of the sky.
  //   kind  'clear' | 'cloudy' | 'rain' | 'storm'
  //   cloud 0..1 overcast light, rain 0..1 falling rain, storm 0..1 thunderstorm, fog 0..1 haze, pop as given
  // Falling rain is shown only when rain is likely: the NWS says "likely" from 60% and gives plain "Rain" or
  // "Showers" at 80% and up; "Chance" (30-50%) gets clouds and damp ground but no rain.
  function classify(p) {
    const t = String((p && p.text) || '').toLowerCase(), pop = Math.max(0, Math.min(100, +(p && p.pop) || 0));
    let cloud = cloudOf(t), rain = 0, storm = 0, damp = 0;
    const fog = /dense fog/.test(t) ? 0.9 : /patchy fog|areas of fog|haze|mist/.test(t) ? 0.45 : /fog/.test(t) ? 0.7 : 0;
    const wetWords = WET.test(t), chance = /chance/.test(t);
    if (wetWords && (pop >= 55 || (!chance && pop >= 40))) {
      rain = /heavy/.test(t) ? 1 : /light|drizzle|sprinkle/.test(t) ? 0.45 : 0.75;
      rain = Math.min(1, rain * (0.8 + pop / 400));
      if (THUNDER.test(t)) { storm = 1; rain = Math.max(rain, 0.85); }
      cloud = Math.max(cloud, storm ? 1 : 0.9);
    } else if (wetWords || pop >= 40) {
      cloud = Math.max(cloud, 0.7); damp = 0.3;
    }
    const kind = storm ? 'storm' : rain ? 'rain' : cloud >= 0.6 || fog >= 0.6 ? 'cloudy' : 'clear';
    return { kind, cloud, rain, storm, fog, damp, pop };
  }

  // The forecast hour that holds a moment (date + minutes after midnight), or null when the forecast doesn't reach it.
  function hourAt(periods, date, min) {
    let best = null;
    for (const p of periods || []) if (p.date === date && p.min <= min && min < p.min + 60 && (!best || p.min > best.min)) best = p;
    return best;
  }

  // Sky at a moment, plus 'wet': ground still wet from rain in the hour before (it dries over about an hour).
  // Returns null when there is no forecast for that moment (past days, or beyond the forecast range).
  function at(periods, date, min) {
    const p = hourAt(periods, date, min);
    if (!p) return null;
    const c = classify(p);
    let wet = c.rain ? 1 : c.damp;
    if (!c.rain) {
      const prev = min >= 60 ? hourAt(periods, date, min - 60) : null;
      if (prev && classify(prev).rain) wet = Math.max(wet, 0.6 * (1 - (min - p.min) / 90));
    }
    return Object.assign(c, { wet, start: p.min, text: p.text || '' });
  }

  // A short phrase for the look, for notices ("Rain likely now, 70% chance"). when: optional "now" / "at 2:00 PM".
  function words(s, when) {
    if (!s) return '';
    const w = when ? ' ' + when : '', pc = s.pop ? `, ${Math.round(s.pop)}% chance` : '';
    if (s.kind === 'storm') return `Thunderstorms likely${w}${pc}`;
    if (s.kind === 'rain') return `Rain likely${w}${pc}`;
    if (s.kind === 'cloudy') return s.fog >= 0.6 ? 'Foggy' : 'Cloudy';
    return 'Clear';
  }

  // ---- radar: is it raining at the park right now? ----
  // Radar image pixels -> rain level 0-5. Palette of the NOAA/NWS MRMS base reflectivity map service (opengeo.ncep.noaa.gov,
  // the same colours as radar.weather.gov): teal = very light, greens = light to moderate, olive/yellow = moderate to heavy,
  // orange/red = heavy, magenta/purple = very heavy or hail. The service gives colours, not dBZ, so levels are approximate.
  function radarLevel(r, g, b, a) {
    if (!a || a < 40) return 0;
    if (r > 180 && b > 150 && g < 140) return 5;                 // magenta / purple
    if (b > 150 && r > 110 && g < 120) return 5;
    if (r > 200 && g < 190) return 4;                            // orange, red
    if (r >= 95 && g >= 95 && b < 80) return 3;                  // olive, yellow
    if (g > r && g > b && b < 80) return 2;                      // greens
    if (b > 120 && g > 120) return 1;                            // teal / cyan
    return 1;
  }

  // Scan an RGBA image centred on the park (w x h pixels, kmPx kilometres per pixel).
  // here = strongest level within hereKm of the centre, near = within nearKm.
  function radarScan(px, w, h, kmPx, hereKm = 1.5, nearKm = 8) {
    let here = 0, near = 0; const cx = (w - 1) / 2, cy = (h - 1) / 2;
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
      const k = (j * w + i) * 4, lv = radarLevel(px[k], px[k + 1], px[k + 2], px[k + 3]);
      if (!lv) continue;
      const d = Math.hypot(i - cx, j - cy) * kmPx;
      if (d <= hereKm && lv > here) here = lv;
      if (d <= nearKm && lv > near) near = lv;
    }
    return { here, near };
  }

  // The look now from the forecast hour (fc, from at()) and a fresh radar scan (rad {here, near, ago}: minutes since rain
  // was last seen at the park, or null). Radar decides whether rain is falling at the park; the forecast adds clouds and
  // whether storms are expected. Without radar the forecast alone decides, as before.
  function blend(fc, rad) {
    if (!rad) return fc ? Object.assign({}, fc, { src: 'forecast' }) : null;
    const f = fc || classify(null), thunderWords = !!(fc && fc.storm) || (fc && /thunder|t-storm/i.test(fc.text || ''));
    const out = Object.assign({}, f, { src: 'radar', here: rad.here, near: rad.near, pop: f.pop || 0, start: f.start, text: f.text || '' });
    if (rad.here >= 2 || (rad.here === 1 && (f.pop || 0) >= 40)) {
      out.rain = [0, 0.3, 0.5, 0.75, 1, 1][rad.here];
      out.storm = rad.here >= 5 || (rad.here >= 4 && thunderWords) ? 1 : 0;
      out.cloud = Math.max(f.cloud, out.storm ? 1 : 0.9); out.wet = 1; out.damp = 0;
      out.kind = out.storm ? 'storm' : 'rain';
      return out;
    }
    out.rain = 0; out.storm = 0;
    if (rad.near >= 2) out.cloud = Math.max(f.cloud, 0.75);
    const after = rad.ago != null && rad.ago < 60 ? 0.7 * (1 - rad.ago / 60) : 0;   // ground dries over about an hour
    out.wet = Math.max(after, f.rain ? 0.25 : f.damp || 0);
    out.kind = out.cloud >= 0.6 || f.fog >= 0.6 ? 'cloudy' : 'clear';
    return out;
  }

  return { classify, hourAt, at, words, radarLevel, radarScan, blend };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKSKY;
