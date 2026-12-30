# Checks a park's built 3D model (park.json, or <park-id>.json) against its park pack:
# - every building footprint in the model sits on its OpenStreetMap ring (footprints.json, with any courtyard holes) within 0.15 m,
#   both ways (model corners on the OSM outline, OSM corners on the model outline);
# - object names and extras the app relies on are there;
# - phone budget: file size and triangle count.
# Usage: python3 tests/model.py [parks/<park-id>]   (run from the repo root, after ./build.sh model)
import base64, json, math, struct, sys, os
PARK = sys.argv[1] if len(sys.argv) > 1 else 'parks/epic-universe'
MODEL = json.load(open(os.path.join(PARK, 'model.json'), encoding='utf-8'))
CX, CY = MODEL.get('origin', [520, 500])
sys.path.insert(0, 'src'); from load import load, source
F, _ = load(source(PARK, 'data.txt')); PID = os.path.basename(os.path.normpath(PARK)); FILE = 'park.json' if PID == 'epic-universe' else PID + '.json'
FOOT = {}
HOLES = {}   # inner rings (open courtyards) of OSM multipolygons, by id of their outer ring
for b in json.load(open(os.path.join(PARK, 'footprints.json')))['buildings']:
    FOOT.setdefault(tuple(b['first']), []).append(b['ring']); HOLES[id(b['ring'])] = b.get('holes', [])
def cen(r): return (sum(q[0] for q in r) / len(r), sum(q[1] for q in r) / len(r))
def pick(f):   # same rule as gen.py: rings sharing a first corner go to the outline whose centre is nearest
    rs = FOOT.get(tuple(f['p'][0])); c = cen(f['p'])
    return min(rs, key=lambda r: math.dist(c, cen(r))) if rs else None
USED = {}
raw = open(FILE).read(); g = json.loads(raw)
buf = base64.b64decode(g['buffers'][0]['uri'].split(',', 1)[1])
CT = {5120: 'b', 5121: 'B', 5122: 'h', 5123: 'H', 5125: 'I', 5126: 'f'}; NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
def read(ai):
    a = g['accessors'][ai]; v = g['bufferViews'][a['bufferView']]; o = v.get('byteOffset', 0) + a.get('byteOffset', 0)
    if v.get('byteStride'): return [struct.unpack_from('<%d%s' % (NC[a['type']], CT[a['componentType']]), buf, o + i * v['byteStride']) for i in range(a['count'])]
    n = a['count'] * NC[a['type']]; d = struct.unpack_from('<%d%s' % (n, CT[a['componentType']]), buf, o)
    k = NC[a['type']]; return [d[i:i + k] for i in range(0, n, k)]
def corners(node, ai):   # metres: whole-number corners are put back with the node's scale and position (glb2json.py)
    s = node.get('scale', [1, 1, 1]); t = node.get('translation', [0, 0, 0]); return [tuple(v[i] * s[i] + t[i] for i in range(3)) for v in read(ai)]
def segd(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; L2 = dx * dx + dy * dy
    t = 0 if L2 == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))
def ringd(p, r): return min(segd(p, r[i - 1], r[i]) for i in range(len(r)))
def inp(x, y, r): return sum((r[i - 1][1] > y) != (r[i][1] > y) and x < (r[i - 1][0] - r[i][0]) * (y - r[i][1]) / (r[i - 1][1] - r[i][1]) + r[i][0] for i in range(len(r))) % 2 == 1
fails = []; tris = 0; WORST = [0.0, 0.0]
nodes = {n['name']: n for n in g['nodes']}
blds = [f for f in F if f['k'] == 'B' and len(f['p']) > 2]
for idx, f in enumerate(blds):
    n = nodes.get('B%03d' % idx)
    if not n: fails.append('missing B%03d %s' % (idx, f['n'])); continue
    ex = n.get('extras', {})
    for k in ('bid', 'nm', 'land', 'h', 'ghost'):
        if k not in ex: fails.append('B%03d lacks extra %s' % (idx, k))
    if ex.get('nm') != f['n']: fails.append('B%03d name %r != %r' % (idx, ex.get('nm'), f['n']))
    ring = pick(f)
    if not ring: fails.append('B%03d has no OSM ring' % idx); continue
    if id(ring) in USED: fails.append('B%03d %s uses the same OSM ring as %s' % (idx, f['n'], USED[id(ring)]))
    USED[id(ring)] = f['n'] or 'B%03d' % idx
    gate = MODEL['ghost']['gate'] in f['n'] and f['n'] not in MODEL['ghost'].get('solidGates', [])
    sk = f['n'] or '@%d,%d' % tuple(f['p'][0])
    if gate or {'arch', 'passage', 'portal', 'sphere', 'tiki'} & set(MODEL.get('special', {}).get(sk, {})): continue   # walk-through gates and arches have their passage open at the ground, huts on posts all of it
    pts = []; segs = []
    for p in g['meshes'][n['mesh']]['primitives']:
        P = corners(n, p['attributes']['POSITION']); I = [t[0] for t in read(p['indices'])] if 'indices' in p else list(range(len(P)))
        for t in range(0, len(I), 3):
            low = [(P[k][0] + CX, P[k][2] + CY) for k in I[t:t + 3] if abs(P[k][1]) < 0.01]
            pts += low
            if len(low) == 2: segs.append(tuple(low))   # bottom edge of a wall
    if not segs: fails.append('B%03d has no ground outline' % idx); continue
    rings = [ring] + HOLES[id(ring)]   # courtyard walls stand on the OSM inner rings
    # a raised station's covered ramps are open at their foot and cut into straight pieces: they stay on their mapped parts, the hall is held to the outline
    ramps = [r['ring'] for r in MODEL.get('special', {}).get(sk, {}).get('station', {}).get('ramps', [])]; on = lambda p, m: any(inp(*p, r) or ringd(p, r) < m for r in ramps)
    if ramps: pts = [p for p in pts if not on(p, .6)]; rings = [[q for q in r if not on(q, .6)] for r in rings]
    out = max(min(ringd(p, r) for r in [ring] + HOLES[id(ring)]) for p in pts)
    # every OSM corner must lie on the model's ground outline (thinning only drops corners within 0.12 m)
    worst_back = max(min(segd(q, a, b) for a, b in segs) for r in rings for q in r)
    WORST[0] = max(WORST[0], out); WORST[1] = max(WORST[1], worst_back)
    if round(out, 2) > 0.15 or round(worst_back, 2) > 0.15:   # to the centimetre
        fails.append('B%03d %s off its OSM ring: %.2f m out, %.2f m back' % (idx, f['n'] or '(unnamed)', out, worst_back))
# trenches (tracks below ground): no ground lies over the open part, and the covered part has a deck to walk on
if MODEL.get('trenches'):
    GT = []
    for n in g['nodes']:
        if not n['name'].startswith('G_') or 'mesh' not in n: continue
        for p in g['meshes'][n['mesh']]['primitives']:
            P = corners(n, p['attributes']['POSITION']); I = [t[0] for t in read(p['indices'])] if 'indices' in p else list(range(len(P)))
            GT += [(n['name'], [(P[k][0] + CX, P[k][2] + CY) for k in I[t:t + 3]], max(P[k][1] for k in I[t:t + 3])) for t in range(0, len(I), 3)]
    for tr in MODEL['trenches']:
        for a, b in zip(tr['line'], tr['line'][1:]):
            x, y = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2; over = [(n, z) for n, q, z in GT if inp(x, y, q)]; cov = any(inp(x, y, c) for c in tr.get('cover', []))
            if cov and not any(z > 0 for _, z in over): fails.append('trench: no deck over its covered part at %d,%d' % (x, y))
            if not cov and over: fails.append('trench: %s lies over the open part at %d,%d' % (over[0][0], x, y))
for m in g['meshes']:
    for p in m['primitives']:
        a = g['accessors'][p['indices']] if 'indices' in p else g['accessors'][p['attributes']['POSITION']]
        tris += a['count'] // 3
for nm in ('P_tree', 'P_lamp', 'G_paths', 'G_base', 'G_water'):
    if nm not in nodes: fails.append('missing ' + nm)
# open-air seating (pack `stands`): the top row is really there, above its mapped outline
SEATS = [(v[0] + CX, v[2] + CY, v[1]) for p in (g['meshes'][nodes['R_props']['mesh']]['primitives'] if MODEL.get('stands') else []) for v in corners(nodes['R_props'], p['attributes']['POSITION'])]
for st in MODEL.get('stands', []):
    top = st['rows'] * st['rise']; near = [v for v in SEATS if abs(v[2] - top) < .02 and ringd(v[:2], st['outline']) < 12 and min(q[0] for q in st['outline']) <= v[0] <= max(q[0] for q in st['outline'])]
    if len(near) < 20: fails.append('seating at %s: only %d corners at the top row (%.1f m)' % (st['front'][0], len(near), top))
mb = len(raw) / 1e6
print('model: %d buildings, %d triangles, %.2f MB; footprints vs OSM: worst %.2f m out, %.2f m back' % (len(blds), tris, mb, WORST[0], WORST[1]))
if mb > 4.5: fails.append('%s is %.2f MB, over the 4.5 MB phone budget' % (FILE, mb))
if tris > 150000: fails.append('%d triangles, over the 150k budget' % tris)
for x in fails: print('FAIL', x)
print('OK' if not fails else '%d problem(s)' % len(fails))
sys.exit(1 if fails else 0)
