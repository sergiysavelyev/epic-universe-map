// Unit tests for src/core/units.js. Run: node --test tests/test_units.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const U = require('../src/core/units.js');

test('the phone region picks the units', () => {
  assert.equal(U.system('en-US'), 'us');
  assert.equal(U.system(['en-GB', 'en-US']), 'uk');
  assert.equal(U.system('de-DE'), 'metric');
  assert.equal(U.system('uk-UA'), 'metric');
  assert.equal(U.system('en_US'), 'us');
  assert.equal(U.system('es-MX'), 'metric');
  assert.equal(U.system('en'), 'us');
  assert.equal(U.system([]), 'us');
});

test('short and long distances', () => {
  assert.equal(U.fmt(100, 'us'), '330 ft');
  assert.equal(U.fmt(1609.344 * 0.42, 'us'), '0.4 mi');
  assert.equal(U.fmt(1609.344 * 12.4, 'us'), '12 mi');
  assert.equal(U.fmt(100, 'uk'), '110 yd');
  assert.equal(U.fmt(2, 'us'), '10 ft');
  assert.equal(U.fmt(0, 'us'), '0 ft');
  assert.equal(U.fmt(120.4, 'metric'), '120 m');
  assert.equal(U.fmt(1250, 'metric'), '1.3 km');
  assert.deepEqual(U.big(3700, 'metric'), { v: '3.7', u: 'km' });
  assert.deepEqual(U.big(3700, 'us'), { v: '2.3', u: 'mi' });
});

test('walking inside a ride is an estimate from its building size, within bounds', () => {
  assert.equal(U.rideWalk(10000), 250);
  assert.equal(U.rideWalk(100), 60);
  assert.equal(U.rideWalk(1e6), 500);
  assert.equal(U.rideWalk(0), 150);
  assert.equal(U.rideWalk(null, { outdoor: 90 }), 90);
  assert.equal(U.rideWalk(10000, { k: 3 }), 300);
});
