// Unit tests for src/core/sun.js. Run: node --test tests/test_sun.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const S = require('../src/core/sun.js');
const LAT = 28.4435, LON = -81.4477, TZ = 'America/New_York';
const hm = m => `${Math.floor(m / 60)}:${String(m % 60).padStart(2, '0')}`;

test('epochAt honours the park time zone and daylight saving', () => {
  assert.equal(new Date(S.epochAt('2026-12-19', 9 * 60, TZ)).toISOString(), '2026-12-19T14:00:00.000Z');
  assert.equal(new Date(S.epochAt('2027-07-04', 21 * 60, TZ)).toISOString(), '2027-07-05T01:00:00.000Z');
  assert.equal(new Date(S.epochAt('2027-01-10', 12 * 60, 'America/Los_Angeles')).toISOString(), '2027-01-10T20:00:00.000Z');
});

test('Orlando sunrise and sunset match published tables within 3 minutes', () => {
  // sunrisesunset.io/us/florida/orlando (checked 2026-12-12): 2026-12-19 sunrise 7:11 AM, sunset 5:33 PM; 2027-06-21 sunrise 6:27 AM, sunset 8:27 PM
  const w = S.times('2026-12-19', LAT, LON, TZ), s = S.times('2027-06-21', LAT, LON, TZ);
  for (const [got, want] of [[w.sunrise, 7 * 60 + 11], [w.sunset, 17 * 60 + 33], [s.sunrise, 6 * 60 + 27], [s.sunset, 20 * 60 + 27]])
    assert.ok(Math.abs(got - want) <= 3, `${hm(got)} vs ${hm(want)}`);
});

test('noon sun is high in the south; evening sun sits in the west', () => {
  const noon = S.position(S.epochAt('2026-12-19', 12 * 60 + 25, TZ), LAT, LON);
  assert.ok(noon.alt > 36 && noon.alt < 40, String(noon.alt));
  assert.ok(Math.abs(noon.az - 180) < 5, String(noon.az));
  const eve = S.position(S.epochAt('2026-12-19', 17 * 60, TZ), LAT, LON);
  assert.ok(eve.az > 230 && eve.az < 250 && eve.alt > 0 && eve.alt < 8);
});

test('light weights and phases move from day to night', () => {
  const d = S.light(45), g = S.light(3), n = S.light(-20), b = S.light(-5);
  assert.equal(d.day, 1); assert.equal(d.night, 0); assert.equal(d.lit, 0); assert.ok(d.warm === 0);
  assert.ok(g.warm > 0.8 && g.day > 0 && g.day < 0.5);
  assert.equal(n.night, 1); assert.equal(n.lit, 1); assert.equal(n.day, 0);
  assert.ok(b.night > 0.2 && b.night < 0.9 && b.lit > 0.5);
  assert.equal(S.phase(30, 180), 'day'); assert.equal(S.phase(5, 110), 'morning'); assert.equal(S.phase(5, 250), 'evening'); assert.equal(S.phase(-10, 250), 'night');
});

test('sunrise, sunset and the night switch line up with the day (Dec 13 2026)', () => {
  // sunrisesunset.io/us/florida/orlando/2026 (checked 2026-12-13): sunrise 7:08 AM, sunset 5:31 PM, dawn 6:42 AM, dusk 5:57 PM
  const t = S.times('2026-12-13', LAT, LON, TZ);
  assert.ok(Math.abs(t.sunrise - (7 * 60 + 8)) <= 3 && Math.abs(t.sunset - (17 * 60 + 31)) <= 3, `${hm(t.sunrise)} ${hm(t.sunset)}`);
  // the map turns to its night look when the sun is 6 degrees down: civil dusk
  const alt = m => S.position(S.epochAt('2026-12-13', m, TZ), LAT, LON).alt;
  assert.ok(alt(17 * 60 + 54) > -6 && alt(18 * 60) < -6, 'night look starts at dusk, about 5:57 PM');
  assert.ok(alt(6 * 60 + 40) < -6 && alt(6 * 60 + 46) > -6, 'and ends at dawn, about 6:42 AM');
});
