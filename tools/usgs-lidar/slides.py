#!/usr/bin/env python3
"""Heights of a park's water slides, read from the ground scan (see fetch.py) along the mapped lines in slides.json.

  python3 tools/usgs-lidar/slides.py parks/<park-id> points.npy

For every track: the points close to the line, seen from the side; the smoothest line through the densest layer that only goes
down (a small rise is allowed) becomes `z`, in metres above osm.json terrain.base. A track with `fixed` keeps its own `z`; `copy` = takes the heights of that
track of the same slide (a twin lane whose own points are hidden).
`rise` = steepest climb in decimetres per metre (2), for a water coaster that is pushed uphill.
`lift` = metres the drawn channel lies above the scanned bottom. Needs numpy.
"""
import json, os, sys
import numpy as np
PK = sys.argv[1]; T = json.load(open(os.path.join(PK, 'osm.json'), encoding='utf-8'))['terrain']; fn = os.path.join(PK, 'slides.json'); D = json.load(open(fn, encoding='utf-8'))
P = np.load(sys.argv[2]); P = P[~np.isin(P[:, 3], [7, 18])]; P[:, 2] -= T['base']
DZ, Z0, NZ = 0.1, -1.5, 460   # height bins
def along(l, r):
    lo, hi = l.min(0) - r, l.max(0) + r; Q = P[(P[:, 0] > lo[0]) & (P[:, 0] < hi[0]) & (P[:, 1] > lo[1]) & (P[:, 1] < hi[1])]
    best = np.full(len(Q), 99.0); at = np.zeros(len(Q)); d = 0
    for p, q in zip(l, l[1:]):
        v = q - p; L = np.hypot(*v)
        if L < 1e-6: continue
        u = np.clip((Q[:, :2] - p) @ v / L / L, 0, 1); e = np.hypot(*(Q[:, :2] - p - u[:, None] * v).T); m = e < best; best[m] = e[m]; at[m] = d + u[m] * L; d += L
    m = best < r; return at[m], Q[m, 2], d
for s in D['slides']:
    for t in s['tracks']:
        if 'copy' in t: continue
        at, z, L = along(np.array(t['line'], float), max(.45, t['flume']['r'] * .55)); n = int(round(L)); step = L / n
        if t.get('fixed'): print('%-10s kept' % s['ride']); continue
        H = np.zeros((n + 1, NZ)); i = np.clip(np.round(at / step).astype(int), 0, n); j = np.round((z - Z0) / DZ).astype(int); ok = (j >= 0) & (j < NZ); np.add.at(H, (i[ok], j[ok]), 1)
        H = np.stack([sum(np.roll(h, k) * w for k, w in ((-2, .3), (-1, .8), (0, 1), (1, .8), (2, .3))) for h in H]); H = np.log1p(H)
        SL = np.arange(-24, t.get('rise', 2) + 1)   # slopes in bins per metre
        lam, NS = .5, len(SL); C = np.full((NZ, NS), -1e9); hi = np.max(np.nonzero(H[:3].sum(0) > .5)[0]) if t.get('top') is None else int((t['top'] - Z0) / DZ)
        C[:hi + 1] = H[0][:hi + 1, None]; back = []
        for k in range(1, n + 1):   # state: height bin and the slope that led there
            B = np.full((NZ, NS), -1e9); F = np.zeros((NZ, NS), np.int8)
            for a in range(-4, 5):
                X = np.full((NZ, NS), -1e9); src = slice(max(0, -a), NS - max(0, a)); dst = slice(max(0, a), NS + min(0, a)); X[:, dst] = C[:, src] - lam * abs(a) * (.6 if abs(a) == 1 else 1); m = X > B; B[m] = X[m]; F[m] = a
            N = np.full((NZ, NS), -1e9); K = np.zeros((NZ, NS), np.int8)
            for q, sl in enumerate(SL): N[max(0, sl):NZ + min(0, sl), q] = B[max(0, -sl):NZ - max(0, sl), q]; K[max(0, sl):NZ + min(0, sl), q] = F[max(0, -sl):NZ - max(0, sl), q]
            C = N + H[k][:, None]; back.append(K)
        jz, q = np.unravel_index(np.argmax(C), C.shape); out = [jz]
        for K in back[::-1]: a = K[jz, q]; jz = jz - SL[q]; q = q - a; out.append(jz)
        v = np.array(out[::-1]) * DZ + Z0; v = np.convolve(np.pad(v, 2, mode='edge'), [.1, .2, .4, .2, .1], 'valid') + t.get('lift', .25); v = np.maximum(v, t.get('end', .3)); keep = [0]
        for k in range(1, n):   # points on straight stretches are left out
            a = keep[-1]
            if any(abs(v[a] + (v[k + 1] - v[a]) * (m - a) / (k + 1 - a) - v[m]) > .1 for m in range(a + 1, k + 1)): keep.append(k)
        keep.append(n); t['z'] = [[round(k * step, 1), round(float(v[k]), 1)] for k in keep]; print('%-10s %4.0f m  %4.1f to %3.1f m  %d points' % (s['ride'], L, v[0], v[-1], len(keep)))
    for t in s['tracks']:
        if 'copy' in t: t['z'] = [list(q) for q in s['tracks'][t['copy']]['z']]
json.dump(D, open(fn, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
