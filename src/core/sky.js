/* What the sky is doing over a park at a given hour, from an hourly forecast, and how strongly the map should show it.
 * Pure functions, no DOM, no network. Input periods are the app's parsed hourly forecast:
 *   { date: 'YYYY-MM-DD', min: minutes after local midnight at the park, pop: 0-100 chance of rain, text: short forecast }
 * For the US parks the text is the National Weather Service hourly "shortForecast" ("Mostly Cloudy",
 * "Chance Rain Showers", "Showers And Thunderstorms Likely", ...). Another provider only needs to give similar words.
 * Everything here is an estimate from a forecast; the app labels it so.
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

  return { classify, hourAt, at, words };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKSKY;
