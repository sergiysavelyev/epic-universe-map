// Unit tests for src/core/share.js. Run: node --test tests/test_share.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const S = require('../src/core/share.js');

test('dayText lists the stops with times and the estimate note', () => {
  const t = S.dayText({ park: 'Test Park', date: 'Saturday, Dec 19', hours: '8:00 AM to 9:00 PM',
    stops: [{ time: '7:30 AM', name: 'Arrive by car', kind: 'start' }, { time: '8:10 AM', name: 'Big Coaster', kind: 'ride', done: true },
      { time: '12:00 PM', name: 'Lunch\nat Cafe', kind: 'food' }, { time: '3:00 PM', name: 'Stage Show', kind: 'show' }, { name: '' }],
    mode: 'Smart standby plan', credit: 'Planned with Park Day Map.' });
  const lines = t.split('\n');
  assert.equal(lines[0], 'Test Park: Saturday, Dec 19');
  assert.equal(lines[1], '8:00 AM to 9:00 PM');
  assert.ok(t.includes('8:10 AM  🎢 Big Coaster ✓'));
  assert.ok(t.includes('12:00 PM  🍴 Lunch at Cafe'), 'newlines inside names are flattened');
  assert.ok(t.includes('Smart standby plan. Times are estimates'));
  assert.ok(t.endsWith('Planned with Park Day Map.'));
  assert.ok(!/\n{3}/.test(t));
});
