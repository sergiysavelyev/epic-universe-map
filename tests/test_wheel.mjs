import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const W = createRequire(import.meta.url)('../src/core/wheel.js');
const shown = l => W.read(Object.fromEntries(l.map(w => [w.id, w.items[w.at].v])));

test('clock: the phone setting wins over the language', () => {
  assert.equal(W.h24(['en-US']), false);
  assert.equal(W.h24(['en-GB']), true);
  assert.equal(W.h24(['uk-UA', 'en-US']), true);
  assert.equal(W.h24(['de-DE']), true);
  assert.equal(W.h24(['en-US'], true), true);
  assert.equal(W.h24(['de-DE'], false), false);
  assert.equal(W.h24([]), false);
  assert.equal(W.h24(['not a tag!']), false);
});
test('labels and stored values', () => {
  assert.equal(W.label(570, false), '9:30 AM');
  assert.equal(W.label(570, true), '09:30');
  assert.equal(W.label(0, false), '12:00 AM');
  assert.equal(W.label(720, false), '12:00 PM');
  assert.equal(W.label(1435, true), '23:55');
  assert.equal(W.parse('09:30'), 570);
  assert.equal(W.parse(''), null);
  assert.equal(W.parse('24:10'), null);
  for (let m = 0; m < 1440; m++) assert.equal(W.parse(W.value(m)), m);
});
test('the wheels show every time exactly, on both clocks', () => {
  for (const c of [false, true]) for (let m = 0; m < 1440; m++) assert.equal(shown(W.wheels(m, c, 5)), m);
  assert.deepEqual(W.wheels(570, false, 5).map(w => w.id), ['h', 'm', 'p']);
  assert.deepEqual(W.wheels(570, true, 5).map(w => w.id), ['h', 'm']);
  assert.equal(W.wheels(570, true, 5)[0].items.length, 24);
  assert.equal(W.wheels(570, false, 5)[1].items.length, 12);
  assert.equal(W.wheels(572, false, 5)[1].items.length, 13);
  assert.equal(W.wheels(0, false, 5)[0].items[0].t, '12');
});
test('times outside the allowed hours roll to one that works', () => {
  assert.equal(W.fit(600, 540, 1260, false), 600);
  assert.equal(W.fit(210, 540, 1260, false), 930);     // 3:30 AM -> 3:30 PM
  assert.equal(W.fit(210, 540, 1260, true), 540);      // 03:30 on a 24-hour clock -> opening
  assert.equal(W.fit(1320, 540, 1260, false), 600);    // 10 PM -> 10 AM
  assert.equal(W.fit(1320, 540, 1260, true), 1260);
  assert.equal(W.fit(480, 547, 1260, true), 550);      // up to the next step
  assert.equal(W.fit(1300, 547, 1258, true), 1255);
  assert.equal(W.fit(600, null, null, false), 600);
  assert.equal(W.fit(1430, 540, 1500, true), 1430);    // closing after midnight
});
