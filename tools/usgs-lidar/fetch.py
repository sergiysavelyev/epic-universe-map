#!/usr/bin/env python3
"""Download the ground scan of a park from the US Geological Survey's 3D Elevation Program (public domain).

  python3 tools/usgs-lidar/fetch.py parks/<park-id> points.npy

osm.json `terrain` says which survey and which part: {"source": "<survey folder>", "box": [x0, y0, x1, y1] in map metres}.
Surveys are listed at https://usgs.entwine.io (bucket usgs-lidar-public). Writes one row per point: x, y (map metres), height
above sea level (m), class (2 ground, 6 building, 7 and 18 noise, 9 water). Keep the points file out of the repository.
Credit: "Data available from U.S. Geological Survey, National Geospatial Program."  Needs numpy, laspy, lazrs.
"""
import io, json, math, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
import laspy, numpy as np
CFG = json.load(open(os.path.join(sys.argv[1], 'osm.json'), encoding='utf-8')); G = CFG['geo']; T = CFG['terrain']
BASE = 'https://usgs-lidar-public.s3.us-west-2.amazonaws.com/%s/' % T['source']
get = lambda u: urllib.request.urlopen(BASE + u, timeout=60).read()
R = 6378137; KX = math.cos(G['lat'] * math.pi / 180) * 111320; KY = 110574
mx = lambda x: math.radians(G['lon'] + (x + G['x0']) / KX) * R
my = lambda y: math.log(math.tan(math.pi / 4 + math.radians(G['lat'] - (y + G['y0']) / KY) / 2)) * R
x0, y0, x1, y1 = T['box']; W = (mx(x0), my(y1), mx(x1), my(y0))
ept = json.loads(get('ept.json')); b = ept['bounds']; S = b[3] - b[0]
def hit(k):
    d, x, y, z = map(int, k.split('-')); s = S / 2 ** d
    return b[0] + x * s < W[2] and b[0] + (x + 1) * s > W[0] and b[1] + y * s < W[3] and b[1] + (y + 1) * s > W[1]
keys = []
def hier(k):
    for q, c in json.loads(get('ept-hierarchy/%s.json' % k)).items():
        if hit(q): (hier if c == -1 else keys.append if c else (lambda q: 0))(q)
hier('0-0-0-0')
def read(k):
    l = laspy.read(io.BytesIO(get('ept-data/%s.laz' % k))); x, y = np.asarray(l.x), np.asarray(l.y); m = (x > W[0]) & (x < W[2]) & (y > W[1]) & (y < W[3])
    return np.column_stack([x[m], y[m], np.asarray(l.z)[m], np.asarray(l.classification)[m]])
with ThreadPoolExecutor(12) as pool: P = np.vstack(list(pool.map(read, keys)))
lon = np.degrees(P[:, 0] / R); lat = np.degrees(2 * np.arctan(np.exp(P[:, 1] / R)) - math.pi / 2)
P[:, 0] = (lon - G['lon']) * KX - G['x0']; P[:, 1] = (G['lat'] - lat) * KY - G['y0']
np.save(sys.argv[2], P); print(len(P), 'points', P.min(0).round(1), P.max(0).round(1))
