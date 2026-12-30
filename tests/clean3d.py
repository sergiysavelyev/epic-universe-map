# Checks that a park's built 3D model (park.json, or <park-id>.json) has none of the faults found in the December 2026 model review:
# - two faces of different colour in the same plane, which flicker against each other (up to 1.5 m2 in all is let through: small bolts and joints);
# - a canopy post, or any other part of a canopy, in the middle of a mapped walkway;
# - doors off the wall, facing into another building, or not reaching the ground;
# - large faces in the red of the route line, which is kept for the visitor's own route;
# - trees without a word on how much room they have (extras `room` of P_tree: x, y, decimetres).
# - trees standing in open water.
# Usage: python3 tests/clean3d.py [parks/<park-id> ...]   (needs numpy and shapely; run from the repo root, after ./build.sh model)
import base64, collections, colorsys, json, math, os, sys
import numpy as np, shapely
from shapely.geometry import LineString, Point, Polygon
from shapely.strtree import STRtree
sys.path.insert(0, 'src'); from load import load, source
DT = {5120: 'i1', 5121: 'u1', 5122: 'i2', 5123: 'u2', 5125: 'u4', 5126: 'f4'}; NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}; FULL = {5121: 255, 5123: 65535, 5120: 127, 5122: 32767}

def mesh(file):   # every triangle that is not ground or a tree: corners (m), colour, normal, area, owner; and the nodes
    g = json.load(open(file)); buf = base64.b64decode(g['buffers'][0]['uri'].split(',', 1)[1])
    def read(i):
        a = g['accessors'][i]; v = g['bufferViews'][a['bufferView']]; n = NC[a['type']]; dt = np.dtype('<' + DT[a['componentType']])
        r = np.ndarray((a['count'], n), dt, buf, v.get('byteOffset', 0) + a.get('byteOffset', 0), (v.get('byteStride') or dt.itemsize * n, dt.itemsize)).astype(float)
        return r / FULL[a['componentType']] if a.get('normalized') else r
    T, C, O, names = [], [], [], []
    for n in g['nodes']:
        if 'mesh' not in n or n['name'].startswith(('G_', 'P_')): continue
        for p in g['meshes'][n['mesh']]['primitives']:
            P = read(p['attributes']['POSITION']) * n.get('scale', [1, 1, 1]) + n.get('translation', [0, 0, 0]); I = (read(p['indices']).astype(int).ravel() if 'indices' in p else np.arange(len(P))).reshape(-1, 3)
            runs = np.array(p.get('extras', {}).get('runs', [])).reshape(-1, 4)   # few colours: how many corners have each (glb2json.py)
            c = read(p['attributes']['COLOR_0'])[:, :3] if 'COLOR_0' in p['attributes'] else np.repeat(runs[:, 1:] / 255, runs[:, 0].astype(int), 0) if len(runs) else np.ones((len(P), 3))
            O += [len(names)] * len(I); names.append((n['name'], g['materials'][p.get('material', 0)]['name'])); T.append(P[I]); C.append(c[I].mean(1))
    T, C, O = np.concatenate(T), np.concatenate(C), np.array(O); N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); A = np.linalg.norm(N, axis=1) / 2; k = A > 1e-6
    return T[k], C[k], O[k], N[k] / (2 * A[k][:, None]), A[k], names, g['nodes']

def ground(park):
    """The hill of a park (pack terrain.json) as a function of map x, y; None on a flat park."""
    fn = os.path.join(park, 'terrain.json')
    if not os.path.exists(fn): return None
    H = json.load(open(fn)); V = np.array(H['v'], float).reshape(-1, 3); V[:, 2] /= 10; I = np.array(H['t']).reshape(-1, 3); I = I[V[I, 2].any(1)]; P = V[I]
    tr = STRtree(shapely.polygons(P[:, :, :2])); up = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    def at(x, y):
        z = np.zeros(len(x)); q, t = tr.query(shapely.points(x, y), predicate='intersects'); n = up[t]; z[q] = np.maximum(0, P[t, 0, 2] - (n[:, 0] * (x[q] - P[t, 0, 0]) + n[:, 1] * (y[q] - P[t, 0, 1])) / n[:, 2]); return z
    return at
def lifted(park, T, O, names, X0, Y0):
    """The same triangles as they stand on the park's hill (pack terrain.json), like onHill() in src/template3d.html: buildings and roofs on
    posts go up as a whole, rock follows the ground, set pieces and cable towers come with their height. A flat park stays as it is."""
    at = ground(park)
    if not at: return T
    T = T.copy()
    for o, (nm, _) in enumerate(names):
        if nm in ('R_props', 'R_cable'): continue
        k = O == o; q = T[k]
        if not len(q): continue
        if nm.startswith(('R_crags', 'R_falls')): q[:, :, 1] += at(q[:, :, 0].ravel() + X0, q[:, :, 2].ravel() + Y0).reshape(-1, 3)
        else: q[:, :, 1] += at(np.array([(q[:, :, 0].min() + q[:, :, 0].max()) / 2 + X0]), np.array([(q[:, :, 2].min() + q[:, :, 2].max()) / 2 + Y0]))[0]
        T[k] = q
    return T

def flicker(T, C, O, N, A, names, X0, Y0):
    big = A > .02; T, C, O, N = T[big], C[big], O[big], N[big]; D = (N * T[:, 0]).sum(1); V, E1, E2 = T[:, 0], T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]; pairs = []; groups = collections.defaultdict(list)
    for i, key in enumerate(zip(*np.round(N / .02).astype(int).T, np.round(D / .02).astype(int))): groups[key].append(i)
    for idx in groups.values():
        if len(idx) < 2: continue
        idx = np.array(idx); n = N[idx[0]]; u = np.cross(n, [0, 1, 0] if abs(n[1]) < .9 else [1, 0, 0]); u /= np.linalg.norm(u); v = np.cross(n, u); X = T[idx]
        flat = shapely.make_valid(shapely.polygons(np.stack([X @ u, X @ v], -1))); a, b = STRtree(flat).query(flat, predicate='intersects'); m = a < b; a, b = a[m], b[m]; i, j = idx[a], idx[b]
        m = ((np.abs(C[i] - C[j]).max(1) > .04) | np.array([(names[p][1] == 'MAT_window') != (names[q][1] == 'MAT_window') for p, q in zip(O[i], O[j])], bool)) & (np.abs(((T[j][:, 0] - T[i][:, 0]) * n).sum(1)) < .008)
        if not m.any(): continue
        both = shapely.intersection(flat[a[m]], flat[b[m]]); area = shapely.area(both); c = shapely.centroid(both)
        pairs += [(s, p, q, u * x + v * y + n * (X[0, 0] @ n)) for s, p, q, x, y in zip(area, i[m], j[m], shapely.get_x(c), shapely.get_y(c)) if s > .03]
    def blocked(o, d):
        P = np.cross(d, E2); det = (E1 * P).sum(1); ok = np.abs(det) > 1e-9; iv = np.where(ok, 1 / np.where(ok, det, 1), 0); s = o - V; u = (s * P).sum(1) * iv; Q = np.cross(s, E1); v = (Q * d).sum(1) * iv; t = (E2 * Q).sum(1) * iv
        return bool((ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > .004) & (t < 60)).any())
    def seen(p, n):   # some way out into the open that does not go downwards
        a = np.cross(n, [.3, .9, .2]); a /= np.linalg.norm(a); b = np.cross(n, a)
        return any(d[1] >= -.05 and not blocked(p + n * .006, d) for w in (0, .7, -.7) for z in (0, .7, -.7) for d in [(n + a * w + b * z) / np.linalg.norm(n + a * w + b * z)])
    spots = collections.defaultdict(float)
    for s, i, j, c in sorted(pairs, key=lambda q: -q[0])[:1200]:
        if seen(c, N[i]): spots[(names[O[i]][0], names[O[j]][0], round((c[0] + X0) / 6) * 6, round((c[2] + Y0) / 6) * 6)] += s
    return sorted(((round(v, 1), *k) for k, v in spots.items()), reverse=True)

def check(park):
    pid = os.path.basename(os.path.normpath(park)); pack = json.load(open(os.path.join(park, 'model.json'), encoding='utf-8')); X0, Y0 = pack.get('origin', [520, 500]); F, PTS = load(source(park, 'data.txt')); fails = []
    T, C, O, N, A, names, nodes = mesh('park.json' if pid == 'epic-universe' else pid + '.json')
    f = flicker(T, C, O, N, A, names, X0, Y0); total = sum(q[0] for q in f)
    if total > 1.5: fails.append(f'{total:.1f} m2 of faces share a plane and flicker, most of all {f[:4]}')
    # canopies and the walkways under them
    own = np.array([names[o][0].startswith('R_') and names[o][0].split('.')[0] in CANOPY(F) for o in O]); lo, hi = T.min(1), T.max(1); k = own & (lo[:, 1] < 1.8) & (hi[:, 1] > .5) & (np.abs(N[:, 1]) < .5); low = T[k]
    walks = shapely.union_all([LineString([(x - X0, y - Y0) for x, y in q['p']]) for q in F if q['k'] in ('F', 'ST') and q['ly'] != '1' and len(q['p']) > 1])
    hit = [t.mean(0) for t in low if walks.distance(LineString(t[:, [0, 2]])) < .5]
    if hit: fails.append(f'{len(hit)} faces of canopy posts stand in the middle of a walkway, for example near {[round(hit[0][0] + X0), round(hit[0][2] + Y0)]}')
    # doors
    rings = [Polygon(b['ring'], b.get('holes', [])).buffer(0) for b in json.load(open(os.path.join(park, 'footprints.json'), encoding='utf-8'))['buildings']]; tree = STRtree(rings); doors = 0
    glass = np.array([names[o][1] == 'MAT_window' for o in O]); feet = T[glass].reshape(-1, 3); feet = STRtree(shapely.points(feet[feet[:, 1] < .25][:, [0, 2]]))   # lower corners of doors and shop fronts
    for n in nodes:
        d = n.get('extras', {}).get('doors') or []
        for x, y, a, kind in zip(d[::4], d[1::4], d[2::4], d[3::4]):
            doors += 1; p = Point(x + X0, y + Y0); wall = min(rings[i].exterior.distance(p) if not rings[i].interiors else min(rings[i].exterior.distance(p), *(Polygon(h).exterior.distance(p) for h in rings[i].interiors)) for i in tree.query(p.buffer(3))) if len(tree.query(p.buffer(3))) else 9
            if wall > .35: fails.append(f'door at {round(p.x)}, {round(p.y)} is {wall:.1f} m off the wall')
            if kind % 10 != 2 and not len(feet.query(Point(x, y).buffer(2.4))): fails.append(f'door at {round(p.x)}, {round(p.y)} does not reach the ground')
            q = Point(p.x + math.cos(math.radians(a)) * .8, p.y + math.sin(math.radians(a)) * .8)
            if any(rings[i].contains(q) for i in tree.query(q)): fails.append(f'door at {round(p.x)}, {round(p.y)} opens into a building')
    if doors < 20: fails.append(f'only {doors} doors')
    # colours: the red of the route line
    G = np.where(C <= .0031308, C * 12.92, 1.055 * np.clip(C, 1e-9, 1) ** (1 / 2.4) - .055).clip(0, 1); red = 0
    for c, s in zip(G, A):
        h, sa, v = colorsys.rgb_to_hsv(*c); red += s if min(h, 1 - h) < 11 / 360 and sa > .62 and v > .55 else 0
    if red > 4: fails.append(f'{red:.0f} m2 are as red as the route line')
    for n in nodes:
        if n['name'] == 'P_tree' and len(n.get('extras', {}).get('room') or [0]) % 3: fails.append('P_tree has no list of the room around the trees')
    lakes = STRtree([Polygon(f['p']).buffer(0).buffer(-1) for f in F if f['k'] == 'W' and len(f['p']) > 2]); wet = [p[2:] for p in PTS if p[0] in ('t', 'y', 'z') and len(lakes.query(Point(p[2:]), predicate='within'))]
    if wet: fails.append(f'{len(wet)} trees stand in open water, for example at {wet[0]}')
    print(f'{pid}: {len(T)} faces, {doors} doors, {total:.1f} m2 flicker, {red:.1f} m2 red'); return [f'{pid}: {q}' for q in fails]

def CANOPY(F, kept={}):   # names of the canopies' objects
    if id(F) not in kept: kept[id(F)] = {'R_canopy'} | {'R_' + f['n'] for f in F if f['k'] == 'R' and f['n']}
    return kept[id(F)]

if __name__ == '__main__':
    parks = sys.argv[1:] or [os.path.join('parks', d) for d in sorted(os.listdir('parks')) if os.path.exists(os.path.join('parks', d, 'model.json'))]
    bad = [q for p in parks for q in check(p)]
    print('\n'.join(bad) if bad else 'clean3d OK'); sys.exit(1 if bad else 0)
