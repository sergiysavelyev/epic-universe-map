// The ground round a park's hotels (src/core/grounds.js) and the packs that have it
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import { createRequire } from 'node:module';
const G = createRequire(import.meta.url)('../src/core/grounds.js');

test('a line is a first point and steps in decimetres', () => assert.deepEqual(G.line('100,-50 10,0 0,25'), [[10, -5], [11, -5], [11, -2.5]]));

test('a road keeps its width through a bend', () => {
  const q = G.strips([[4, '0,0 100,0 0,100']]);
  assert.equal(q.pos.length, 12); assert.equal(q.idx.length, 12);
  for (let i = 0; i < 12; i += 4) assert.ok(Math.hypot(q.pos[i] - q.pos[i + 2], q.pos[i + 1] - q.pos[i + 3]) >= 3.99);
  assert.equal(Math.max(...G.strips([[4, '0,0 100,0']], 1).pos), 10);
});

test('a road that runs off the drawn area fades out at that end only', () => {
  const q = G.strips([[4, '0,0 2000,0', 2], [4, '0,0 2000,0']]);
  assert.deepEqual(q.alpha, [1, 1, 1, 1, 0, 0, 1, 1, 1, 1]); assert.equal(q.pos[4], 130); assert.equal(q.alpha.length, q.pos.length / 2);
  assert.deepEqual(G.strips([[4, '0,0 1000,0', 3]]).alpha, [0, 0, 1, 1, 0, 0]);
});

test('a small house gets walls and a roof with a peak, a bent covered walk a level roof', () => {
  const cut = p => p.slice(2).map((_, i) => [0, i + 1, i + 2]);
  const hut = G.huts(['0,0 60,0 0,60 -60,0'], 3, 3, false, cut), hs = [...hut.pos.filter((_, i) => i % 3 === 1)];
  assert.equal(hut.pos.length, hut.col.length * 3); assert.ok(Math.max(...hs) > 4); assert.equal(Math.min(...hs), 0);
  const walk = G.huts(['0,0 400,0 0,30 -370,0 0,300 -30,0'], 3, 3, true, cut); assert.equal(Math.max(...walk.pos.filter((_, i) => i % 3 === 1)), 3.5);
});

test('a notch in a cabin wall keeps its peaked roof', () => {
  const q = G.huts(['0,0 60,0 0,60 -25,0 0,-10 -10,0 0,10 -25,0'], 3, 3, false, () => { throw new Error('level roof'); }); assert.ok(Math.max(...q.pos.filter((_, i) => i % 3 === 1)) > 4);
});

test('colours go by place', () => {
  const s = [{ box: [0, 0, 10, 10] }, { wall: '#fff' }];
  assert.equal(G.styleAt(s, '50,50 1,1'), 0); assert.equal(G.styleAt(s, '500,50 1,1'), 1); assert.equal(G.styleAt([], '0,0'), -1);
});

for (const id of fs.readdirSync(new URL('../parks/', import.meta.url)).filter(d => fs.existsSync(new URL(`../parks/${d}/grounds.json`, import.meta.url)))) test(`${id}: every line can be read and every road has a width`, () => {
  const g = JSON.parse(fs.readFileSync(new URL(`../parks/${id}/grounds.json`, import.meta.url))); assert.match(g._about, /OpenStreetMap contributors, ODbL/);
  for (const k of ['lawn', 'wood', 'sand', 'pool', 'lot', 'square', 'huts', 'sheds']) for (const s of g[k]) assert.ok(G.line(s).length > 2 && G.line(s).flat().every(Number.isFinite), k);
  for (const k of ['roads', 'walks']) for (const [w, s] of g[k]) assert.ok(w > 0.5 && w < 30 && G.line(s).length > 1 && G.line(s).flat().every(Number.isFinite), k);
  for (const k of ['roads', 'walks']) assert.ok(G.strips(g[k]).pos.every(Number.isFinite), k);
});

// walks and roads from a parking lot are drawn on the lot's way in; without a lot there is no such way (the whole resort's footpaths once got in here)
for (const id of fs.readdirSync(new URL('../parks/', import.meta.url)).filter(d => fs.existsSync(new URL(`../parks/${d}/parking.json`, import.meta.url)))) test(`${id}: no parking roads or walks without a parking lot`, () => {
  const p = JSON.parse(fs.readFileSync(new URL(`../parks/${id}/parking.json`, import.meta.url))); if (!p.lots.length) assert.equal(p.walks.length + p.roads.length, 0);
});

test('volcano-bay: the grounds hold no roads or walks far from any building, pond or the park', () => {
  const dir = new URL('../parks/volcano-bay/', import.meta.url), g = JSON.parse(fs.readFileSync(new URL('grounds.json', dir)));
  const near = fs.readFileSync(new URL('map.txt', dir), 'utf8').split('\n').filter(l => /^[BW]\|/.test(l)).flatMap(l => { let x = 0, y = 0; return l.split('|').pop().split(' ').map(q => { const [a, b] = q.split(',').map(Number); x += a; y += b; return [x, y]; }); });
  for (const r of [...g.roads, ...g.walks]) for (const [x, y] of G.line(r[1])) assert.ok(near.some(q => Math.hypot(q[0] - x, q[1] - y) < 130), `${x}, ${y}`);
});
