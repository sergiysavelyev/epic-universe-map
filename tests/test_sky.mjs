// Unit tests for src/core/sky.js. Run: node --test tests/test_sky.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const K = require('../src/core/sky.js');
const D = '2026-12-19';
const hr = (h, text, pop) => ({ date: D, min: h * 60, text, pop });

test('NWS words map to the sky look', () => {
  assert.equal(K.classify({ text: 'Sunny', pop: 2 }).kind, 'clear');
  assert.equal(K.classify({ text: 'Mostly Cloudy', pop: 10 }).kind, 'cloudy');
  const ch = K.classify({ text: 'Chance Rain Showers', pop: 40 });
  assert.equal(ch.kind, 'cloudy'); assert.equal(ch.rain, 0); assert.ok(ch.damp > 0 && ch.cloud >= 0.7, 'a chance of rain: clouds and damp ground, no falling rain');
  const lk = K.classify({ text: 'Rain Showers Likely', pop: 70 });
  assert.equal(lk.kind, 'rain'); assert.ok(lk.rain > 0.6 && lk.cloud >= 0.9);
  assert.ok(K.classify({ text: 'Light Rain', pop: 85 }).rain < K.classify({ text: 'Heavy Rain', pop: 85 }).rain);
  const st = K.classify({ text: 'Showers And Thunderstorms Likely', pop: 70 });
  assert.equal(st.kind, 'storm'); assert.equal(st.storm, 1); assert.ok(st.rain >= 0.85);
  assert.equal(K.classify({ text: 'Chance Showers And Thunderstorms', pop: 35 }).storm, 0, 'a 35% chance of storms is not a storm look');
  assert.ok(K.classify({ text: 'Patchy Fog', pop: 0 }).fog > 0);
  assert.equal(K.classify(null).kind, 'clear');
});

test('the hour that holds a moment, and nothing outside the forecast', () => {
  const ps = [hr(13, 'Mostly Sunny', 5), hr(14, 'Showers And Thunderstorms Likely', 80), hr(15, 'Partly Cloudy', 20)];
  assert.equal(K.at(ps, D, 14 * 60 + 30).kind, 'storm');
  assert.equal(K.at(ps, D, 13 * 60 + 59).kind, 'clear');
  assert.equal(K.at(ps, D, 16 * 60 + 1), null, 'past the last forecast hour: no look at all');
  assert.equal(K.at(ps, '2026-12-20', 14 * 60), null, 'another day without a forecast');
  assert.equal(K.at([], D, 600), null);
});

test('ground stays wet for a while after rain', () => {
  const ps = [hr(14, 'Rain Showers', 90), hr(15, 'Mostly Cloudy', 10)];
  const a = K.at(ps, D, 15 * 60 + 5), b = K.at(ps, D, 15 * 60 + 55);
  assert.equal(a.rain, 0); assert.ok(a.wet > 0.4, String(a.wet)); assert.ok(b.wet < a.wet && b.wet >= 0);
  assert.equal(K.at(ps, D, 14 * 60 + 10).wet, 1);
});

test('short words for notices', () => {
  assert.equal(K.words(K.classify({ text: 'Showers And Thunderstorms Likely', pop: 70 })), 'Thunderstorms likely, 70% chance');
  assert.equal(K.words(K.classify({ text: 'Rain Showers Likely', pop: 70 }), 'at 2:00 PM'), 'Rain likely at 2:00 PM, 70% chance');
  assert.equal(K.words(K.classify({ text: 'Rain', pop: 90 })), 'Rain likely, 90% chance');
  assert.equal(K.words(null), '');
});

test('radar colours map to rain levels (NOAA MRMS palette)', () => {
  const L = (c) => K.radarLevel(...c);
  assert.equal(L([0, 0, 0, 0]), 0);
  assert.equal(L([88, 194, 185, 255]), 1, 'teal: very light');
  assert.equal(L([13, 175, 18, 255]), 2, 'green: light');
  assert.equal(L([9, 94, 9, 255]), 2, 'dark green: moderate');
  assert.equal(L([157, 173, 4, 255]), 3, 'olive');
  assert.equal(L([255, 226, 0, 255]), 3, 'yellow');
  assert.equal(L([253, 149, 0, 255]), 4, 'orange');
  assert.equal(L([212, 0, 0, 255]), 4, 'red');
  assert.equal(L([248, 0, 253, 255]), 5, 'magenta');
});

test('radar scan: rain at the park vs showers nearby', () => {
  const w = 21, h = 21, px = new Uint8ClampedArray(w * h * 4);
  const put = (i, j, c) => px.set([...c, 255], (j * w + i) * 4);
  put(3, 10, [13, 175, 18]);                       // 7 px west of the centre at 0.5 km/px = 3.5 km
  let s = K.radarScan(px, w, h, 0.5);
  assert.deepEqual(s, { here: 0, near: 2 });
  put(10, 11, [255, 226, 0]);                      // 0.5 km from the centre
  s = K.radarScan(px, w, h, 0.5);
  assert.deepEqual(s, { here: 3, near: 3 });
});

test('blend: radar decides if rain falls now; the forecast fills in', () => {
  const fc = Object.assign(K.classify({ text: 'Showers And Thunderstorms Likely', pop: 73 }), { start: 840, text: 'Showers And Thunderstorms Likely' });
  // Sergiy, Dec 14 2:11 PM: forecast 73% storms, radar showers a few km away, none at the park -> no rain falling
  const dry = K.blend(fc, { here: 0, near: 2, ago: null });
  assert.equal(dry.rain, 0); assert.equal(dry.storm, 0); assert.equal(dry.kind, 'cloudy'); assert.equal(dry.src, 'radar');
  assert.ok(dry.wet < 0.5, 'ground only a little damp');
  const wet = K.blend(fc, { here: 2, near: 3, ago: 0 });
  assert.equal(wet.kind, 'rain'); assert.equal(wet.wet, 1);
  assert.equal(K.blend(fc, { here: 4, near: 4, ago: 0 }).kind, 'storm', 'heavy echo + thunder in the forecast');
  const clearFc = K.classify({ text: 'Sunny', pop: 0 });
  assert.equal(K.blend(clearFc, { here: 3, near: 3, ago: 0 }).kind, 'rain', 'radar rain beats a sunny forecast');
  assert.equal(K.blend(clearFc, { here: 1, near: 1, ago: 0 }).rain, 0, 'a faint echo with a dry forecast is not rain');
  const after = K.blend(clearFc, { here: 0, near: 0, ago: 15 });
  assert.ok(after.wet > 0.4 && after.rain === 0, 'wet for a while after rain stops');
  assert.equal(K.blend(fc, null).src, 'forecast', 'no radar: forecast as before');
  assert.equal(K.blend(null, null), null);
});
