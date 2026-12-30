// Ride icons: every icon a park pack names exists, is plain line art the map canvas can draw, and each ride shows its own kind.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const I = require('../src/core/icons.js'), S = require('../src/core/share.js');
const parks = readdirSync(new URL('../parks/', import.meta.url)).filter(p => existsSync(new URL(`../parks/${p}/attractions.json`, import.meta.url)));
const pack = p => JSON.parse(readFileSync(new URL(`../parks/${p}/attractions.json`, import.meta.url), 'utf8')).attractions;

test('every icon and noun in the park packs has a drawing', () => {
  assert.ok(parks.length >= 2);
  for (const p of parks) for (const a of pack(p)) for (const n of [a.icon, a.noun]) if (n) assert.ok(I.NAMES.includes(n), `${p} ${a.id}: ${n}`);
});
test('icons use only shapes the map canvas draws', () => {
  for (const n of I.NAMES) assert.ok(!/<(polygon|polyline|ellipse|line|text|image)\b/.test(I.art(n)), n);
});
test('rides of a different kind do not share the roller coaster icon', () => {
  const ic = (p, id) => pack(p).find(a => a.id === id).icon;
  assert.equal(ic('epic-universe', 'fyre'), 'waterboat');
  assert.equal(ic('epic-universe', 'carousel'), 'carousel');
  const plain = parks.flatMap(p => pack(p).filter(a => a.kind === 'ride' && !a.icon && !a.noun).map(a => a.id));
  assert.deepEqual(plain, ['stardust', 'hippogriff', 'trolls', 'hippogriff']);   // the plain roller coasters
});
test('the shared day text uses the ride kind too', () => {
  const t = S.dayText({ park: 'P', stops: [{ name: 'A', kind: 'ride', icon: 'waterboat' }, { name: 'B', kind: 'ride', icon: 'ride' }, { name: 'C', kind: 'show', icon: 'show' }] });
  assert.match(t, /🚤 A/); assert.match(t, /🎢 B/); assert.match(t, /🎭 C/);
});
