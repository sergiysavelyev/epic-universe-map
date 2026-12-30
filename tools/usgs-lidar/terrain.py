#!/usr/bin/env python3
"""Make a park's hill (parks/<park-id>/terrain.json) from the ground scan (see fetch.py).

  python3 tools/usgs-lidar/terrain.py parks/<park-id> points.npy

osm.json `terrain`: base = height above sea level that counts as 0 (the park's normal ground); within = the part of the map that may
have hills (it fades to flat ground over 12 m at its edge); keep = how many separate hills to keep, largest first (1); tol = how far the drawn surface may lie from the scan (0.35 m); tunnels = [{line: [[x, y], …] or osm:
[way ids], half: metres either side}]: mapped tunnels under the hill, kept open below. Everything within about a metre of the
base is flat ground. For a park on a real mountainside: fade = metres over which the ground runs down to 0 at the edges of the box; coarse = tol away from the
park (more than 60 m from its lands and walks); levelMax = the largest building levelled (1500 m²); front = a building stands at the height of the ground guests walk past, not at its middle; tolWalk = a closer fit on walks and under the buildings beside them; level = {OSM id: height} for buildings cut into a slope;
decks = raised walks (bridges, covered escalators) as [{p: [[x, y, height], …], half: metres either side, roof: [[from, to], …] point numbers}], heights read
from the scan; they are copied to terrain.json, the app draws them and lets the walks run on top (src/core/terrain.js). The surface is level under mapped pools, squares and buildings, and stays below the slides in slides.json,
except where the survey maps a tunnel that the hill really covers.
Writes triangles: v = [x, y, height in decimetres] flat, t = three point numbers per triangle, lids = the hill's own surface over the
tunnels, as cross-sections. Run it after extract.py and slides.py. Needs numpy, scipy, shapely.
"""
import json, math, os, sys
import numpy as np
from scipy.interpolate import LinearNDInterpolator
from scipy.ndimage import distance_transform_edt, gaussian_filter, label
from scipy.spatial import Delaunay
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union
from shapely import contains_xy
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'src'))
from load import load
PK = sys.argv[1]; J = lambda f: json.load(open(os.path.join(PK, f), encoding='utf-8')); T = J('osm.json')['terrain']
P = np.load(sys.argv[2]); P = P[P[:, 3] == 2]; x0, y0, x1, y1 = T['box']; C = 1.0
cell = np.round((P[:, 1] - y0) / .5) * 10000 + np.round((P[:, 0] - x0) / .5); _, first = np.unique(cell[np.argsort(P[:, 2])], return_index=True); P = P[np.argsort(P[:, 2])][first]   # the lowest ground point of every half metre
xs, ys = np.arange(x0, x1 + .1, C), np.arange(y0, y1 + .1, C); X, Y = np.meshgrid(xs, ys)
Z = LinearNDInterpolator(P[:, :2], P[:, 2] - T['base'], fill_value=0)(X, Y); Z = gaussian_filter(Z, 1.0)
if T.get('within'): Z *= np.clip(distance_transform_edt(contains_xy(Polygon(T['within']), X, Y)) * C / 12, 0, 1)
if T.get('fade'): q = np.clip(np.minimum.reduce([X - x0, x1 - X, Y - y0, y1 - Y]) / T['fade'], 0, 1); Z *= q * q * (3 - 2 * q)
u = np.clip((Z - .7) / 2.3, 0, 1); Z = np.where(Z <= .7, 0, Z * u * u * (3 - 2 * u))
lab, n = label(Z > .25); size = np.bincount(lab.ravel()); size[0] = 0; Z[~np.isin(lab, np.argsort(size)[::-1][:T.get('keep', 1)])] = 0
RAW = Z.copy(); at = lambda A, x, y: A[int(round((y - y0) / C)), int(round((x - x0) / C))]
F, _ = load(os.path.join(PK, 'map.txt'))
def level(g, pad):
    m = contains_xy(g.buffer(pad), X, Y); i = contains_xy(g, X, Y)
    if m.any() and Z[m].max() > .6: Z[m] = np.median(Z[i] if i.any() else Z[m])
WALKS = unary_union([LineString(f['p']) for f in F if f['k'] in ('F', 'ST') and f['ly'] != '1' and len(f['p']) > 1] + [Polygon(f['p']).buffer(0) for f in F if f['k'] == 'FA' and len(f['p']) > 2])
def front(g):   # the ground in front of the walls that guests walk past, for a building cut into a slope
    if g.geom_type != 'Polygon': return None
    n = max(8, int(g.length / 2)); q = [g.buffer(2).exterior.interpolate(k / n, normalized=True) for k in range(n)]; z = [at(RAW, p.x, p.y) for p in q if x0 < p.x < x1 and y0 < p.y < y1 and WALKS.distance(p) < 5]
    return float(np.median(z)) if len(z) > 2 else None
SET = {tuple(b['first']): T['level'][b['osm']] for b in J('footprints.json')['buildings'] if b['osm'] in T.get('level', {})}; BIG = T.get('levelMax', 1500)
for f in F:
    if f['k'] in ('W', 'FA', 'B', 'R') and len(f['p']) > 2:
        g = Polygon(f['p']).buffer(0)
        if f['k'] == 'B' and tuple(f['p'][0]) in SET: Z[contains_xy(g.buffer(.8), X, Y)] = SET[tuple(f['p'][0])]
        elif f['k'] == 'B' and T.get('front') and g.area < BIG and front(g) is not None: Z[contains_xy(g.buffer(.8), X, Y)] = front(g)
        elif g.area < (BIG if f['k'] == 'B' else 1500): level(g, {'W': 1.2, 'FA': .5, 'B': .8, 'R': .8}[f['k']])
for l in (J('parking.json')['lots'] if T.get('levelMax') else []):   # garages
    if l.get('p'): level(Polygon(l['p']).buffer(0), 1.5)
for s in J('slides.json')['slides'] if os.path.exists(os.path.join(PK, 'slides.json')) else []:   # the hill never pokes through a slide
    for t in s['tracks']:
        r = t['flume']['r'] + .9; d = 0.0
        for a, b in zip(t['line'], t['line'][1:]):
            L = math.dist(a, b)
            for k in range(max(1, int(L))):
                q = (k + .5) / max(1, int(L)); x, y = a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q; z = np.interp(d + L * q, *zip(*t['z'])) - .3
                j, i = int((y - y0) / C), int((x - x0) / C); w = slice(j - 4, j + 5), slice(i - 4, i + 5)
                deep = any(a <= d + L * q <= b for a, b in t.get('tunnels', []))   # mapped tunnel: the hill stays where it covers the slide
                Z[w] = np.where((np.hypot(X[w] - x, Y[w] - y) < r) & ~(deep & (RAW[w] > z + 2 * t['flume']['r'] + .3)), np.minimum(Z[w], max(0, z)), Z[w])
            d += L
lids = []
for t in T.get('tunnels', []):
    L = LineString(t['line']); h = t['half']; Z[contains_xy(L.buffer(h + .4, cap_style=2), X, Y)] = 0; n = max(2, round(L.length / 3)); rows = []
    for k in range(n + 1):
        a, b = L.interpolate(max(0, L.length * k / n - .5)), L.interpolate(min(L.length, L.length * k / n + .5)); l = a.distance(b); ux, uy = (b.x - a.x) / l, (b.y - a.y) / l; m = ((a.x + b.x) / 2, (a.y + b.y) / 2)
        rows.append([[round(m[0] - uy * o, 1), round(m[1] + ux * o, 1), round(float(at(RAW, m[0] - uy * o, m[1] + ux * o)), 1)] for o in (-h - 2, -h * .5, 0, h * .5, h + 2)])
    lids.append({'half': h, 'rows': rows})
# the fewest points whose triangles stay within `tol` of the surface: start coarse, add the worst point of every triangle, repeat
tol = T.get('tol', .35); TOL = np.full(Z.shape, tol)
if T.get('coarse'):
    near = unary_union([Polygon(f['p']).buffer(0) if len(f['p']) > 3 and f['k'] == 'LAND' else LineString(f['p']) for f in F if f['k'] in ('LAND', 'F', 'ST', 'C') and len(f['p']) > 1]).buffer(T.get('coarseFrom', 25)); far = ~contains_xy(near, X, Y); TOL[far] = T['coarse']
if T.get('tolWalk'): TOL[contains_xy(unary_union([WALKS.buffer(3)] + [Polygon(f['p']).buffer(.8) for f in F if f['k'] == 'B' and len(f['p']) > 2 and Polygon(f['p']).buffer(0).distance(WALKS) < 12]), X, Y)] = T['tolWalk']
ny, nx = Z.shape; on = Z > 0; on = on | np.roll(on, 1, 0) | np.roll(on, -1, 0) | np.roll(on, 1, 1) | np.roll(on, -1, 1)
j, i = np.nonzero(on); bx = (max(0, i.min() - 2), min(nx - 1, i.max() + 2), max(0, j.min() - 2), min(ny - 1, j.max() + 2)); G = np.zeros_like(on); G[bx[2]:bx[3] + 1, bx[0]:bx[1] + 1] = True
pick = {(b, a) for a in (bx[0], bx[1]) for b in (bx[2], bx[3])}; jj, ii = np.nonzero(G); pts = np.column_stack([ii, jj]).astype(float); zz = Z[jj, ii]
while True:
    V = np.array(sorted(pick)); D = Delaunay(V[:, ::-1].astype(float)); tri = D.find_simplex(pts, tol=1e-9); m = tri >= 0; b = np.einsum('nij,nj->ni', D.transform[tri, :2], pts - D.transform[tri, 2]); w = np.column_stack([b, 1 - b.sum(1)])
    e = np.where(m, np.abs((w * Z[V[:, 0], V[:, 1]][D.simplices[tri]]).sum(1) - zz) * tol / TOL[jj, ii], 0); o = np.lexsort((-e, tri)); f = o[np.unique(tri[o], return_index=True)[1]]; f = f[e[f] > tol]
    if not len(f): break
    pick |= {(int(jj[q]), int(ii[q])) for q in f}
S = list(D.simplices); use = sorted({int(i) for t in S for i in t}); num = {i: k for k, i in enumerate(use)}
out = {'_about': 'The hill as triangles, made by tools/usgs-lidar/terrain.py. v: x, y (map metres), height in decimetres above the park\'s normal ground; t: point numbers. Heights: U.S. Geological Survey, National Geospatial Program, 3D Elevation Program (%s), public domain; levelled by us under pools, squares and buildings.' % T['source'],
       'v': [round(float(q)) if k < 2 else round(float(q) * 10) for i in use for k, q in enumerate((xs[V[i, 1]], ys[V[i, 0]], Z[V[i, 0], V[i, 1]]))], 't': [num[int(i)] for t in S for i in t], 'lids': lids}
if T.get('decks'): out['decks'] = T['decks']
json.dump(out, open(os.path.join(PK, 'terrain.json'), 'w', encoding='utf-8'), separators=(',', ':')); print(len(use), 'points', len(S), 'triangles, highest', round(Z.max(), 1), 'm,', os.path.getsize(os.path.join(PK, 'terrain.json')), 'bytes')
