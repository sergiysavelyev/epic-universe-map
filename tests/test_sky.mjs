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
