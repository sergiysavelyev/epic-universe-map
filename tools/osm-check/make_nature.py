#!/usr/bin/env python3
"""Add OpenStreetMap water, planting and trees that the map does not have yet to src/data.txt.
Input: pois.json from the osm-check release (task=pois; map metres, same projection as the app).
Usage (repo root): python3 tools/osm-check/make_nature.py pois.json [--write]
Only adds: a feature whose outline is already in data.txt, or a tree within 2.5 m of one already there, is skipped, so it is
safe to run again. Nothing is invented or moved; points are rounded to whole metres like the rest of the file.
© OpenStreetMap contributors, ODbL."""
import json, math, sys
sys.path.insert(0, 'src')
from load import load
els = json.load(open(sys.argv[1], encoding='utf-8'))['elements']
F, PTS = load('src/data.txt')
have = [q for f in F for q in f['p']]
trees = [(x, y) for k, n, x, y in PTS if k == 't']
def kind(t):
    if t.get('natural') == 'water' or t.get('leisure') == 'swimming_pool': return 'W'
    if t.get('landuse') in ('grass', 'forest') or t.get('leisure') == 'garden': return 'G'
def area(p): return abs(sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p))) / 2)
new = []; seen = 0
for e in els:
    k, p = kind(e['tags']), e.get('p')
    if not k or not p or p[0] != p[-1] or area(p) < 12: continue
    if sum(any(abs(x - a) < 1.6 and abs(y - b) < 1.6 for a, b in have) for x, y in p) / len(p) >= 0.5: seen += 1; continue
    r = []
    for x, y in p[:-1]:
        q = (round(x), round(y))
        if not r or q != r[-1]: r.append(q)
    if len(r) > 1 and r[0] == r[-1]: r.pop()
    if len(r) < 3: continue
    c = ['%d,%d' % r[0]] + ['%d,%d' % (r[i][0] - r[i - 1][0], r[i][1] - r[i - 1][1]) for i in range(1, len(r))]
    new.append((k, area(p), e['id'], '%s||||%s' % (k, ' '.join(c))))
tadd = []
for e in els:
    if e['tags'].get('natural') == 'tree' and 'xy' in e:
        x, y = e['xy']
        if all(math.hypot(x - a, y - b) >= 2.5 for a, b in trees): tadd.append((round(x), round(y)))
tadd = list(dict.fromkeys(tadd))
print('already there: %d; new water %d, new planting %d (%d m2), new trees %d' % (seen, sum(n[0] == 'W' for n in new), sum(n[0] == 'G' for n in new), sum(n[1] for n in new if n[0] == 'G'), len(tadd)))
for n in sorted(new, key=lambda n: -n[1])[:12]: print('  ', n[0], n[2], round(n[1]), 'm2')
if '--write' in sys.argv:
    L = open('src/data.txt', encoding='utf-8').read().split('\n')
    i = next(i for i, l in enumerate(L) if l.startswith('.t*'))
    L[i] += ''.join(' %d,%d' % t for t in tadd)
    j = next((i for i, l in enumerate(L) if l.startswith('.')), i)   # areas go before the point lines
    L[j:j] = [n[3] for n in new]
    open('src/data.txt', 'w', encoding='utf-8').write('\n'.join(L))
