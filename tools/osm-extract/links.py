"""Routes between parks for park hopping, drawn from OpenStreetMap.

  python3 tools/osm-extract/links.py [--only='park-a|park-b'] area1.osm [area2.osm ...]

Reads parks/links.json and, for every option with an "osm" entry, writes its line to parks/links-lines.json:
  ways      = OSM ways joined end to end (a cable car, a boat); waysBack = those of the way back, when it runs on another track
  relations = [there, back] bus route relations; the file also has to hold those relations with their ways
  walk      = [from, to] points; the shortest way between them on mapped footways and paths
--only = just this pair of parks; the lines and water of the others stay as they are in the file.
Water of the area is added for the little route picture. Nothing is drawn that OpenStreetMap doesn't have.
"""
import heapq, json, math, os, sys, xml.etree.ElementTree as ET

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
nodes, ways, rels = {}, {}, {}
ONLY = next((a.split('=', 1)[1] for a in sys.argv[1:] if a.startswith('--only=')), None)
for f in [a for a in sys.argv[1:] if not a.startswith('--')]:
    r = ET.parse(f).getroot()
    tags = lambda x: {t.get('k'): t.get('v') for t in x.findall('tag')}
    for n in r.iter('node'): nodes[n.get('id')] = (float(n.get('lat')), float(n.get('lon')))
    for w in r.iter('way'): ways[w.get('id')] = ([d.get('ref') for d in w.findall('nd')], tags(w))
    for x in r.iter('relation'): rels[x.get('id')] = ([(m.get('type'), m.get('ref'), m.get('role')) for m in x.findall('member')], tags(x))

KY = 111320
def dist(a, b): return math.hypot((a[0] - b[0]) * KY, (a[1] - b[1]) * KY * math.cos(math.radians(a[0])))
def length(l): return sum(dist(a, b) for a, b in zip(l, l[1:]))

def join(ids, start=None):
    """Ways end to end, each turned the way that continues the line."""
    segs = [[nodes[n] for n in ways[str(i)][0] if n in nodes] for i in ids]
    line = segs[0][:]
    if len(segs) > 1 and min(dist(line[0], segs[1][0]), dist(line[0], segs[1][-1])) < min(dist(line[-1], segs[1][0]), dist(line[-1], segs[1][-1])): line.reverse()
    for s in segs[1:]:
        if dist(line[-1], s[-1]) < dist(line[-1], s[0]): s = s[::-1]
        gap = dist(line[-1], s[0])
        if gap > 60: raise SystemExit('gap of %d m between ways' % gap)
        line += s[1:] if gap < 1 else s
    return line

def walk(a, b):
    ok = {'footway', 'path', 'pedestrian', 'steps', 'corridor', 'cycleway'}
    adj = {}
    for ns, t in ways.values():
        if t.get('highway') not in ok or t.get('area') == 'yes' or t.get('access') in ('private', 'no'): continue
        for p, q in zip(ns, ns[1:]):
            if p in nodes and q in nodes:
                d = dist(nodes[p], nodes[q]); adj.setdefault(p, []).append((q, d)); adj.setdefault(q, []).append((p, d))
    near = lambda c: min(adj, key=lambda n: dist(nodes[n], c))
    s, e = near(a), near(b); D = {s: 0}; prev = {}; H = [(0, s)]
    while H:
        d, u = heapq.heappop(H)
        if u == e: break
        if d > D[u]: continue
        for v, w in adj[u]:
            if d + w < D.get(v, 1e18): D[v] = d + w; prev[v] = u; heapq.heappush(H, (d + w, v))
    if e not in D: raise SystemExit('no mapped walk between %s and %s' % (a, b))
    out = [e]
    while out[-1] != s: out.append(prev[out[-1]])
    return [nodes[n] for n in out[::-1]]

def simplify(l, tol):
    if len(l) < 3: return l
    kx = KY * math.cos(math.radians(l[0][0])); P = [(p[1] * kx, p[0] * KY) for p in l]
    (ax, ay), (bx, by) = P[0], P[-1]; L = math.hypot(bx - ax, by - ay)
    def off(p):
        if L < 1e-6: return math.hypot(p[0] - ax, p[1] - ay)
        t = max(0, min(1, ((p[0] - ax) * (bx - ax) + (p[1] - ay) * (by - ay)) / L / L)); return math.hypot(p[0] - ax - t * (bx - ax), p[1] - ay - t * (by - ay))
    i = max(range(1, len(P) - 1), key=lambda k: off(P[k]))
    if off(P[i]) <= tol: return [l[0], l[-1]]
    return simplify(l[:i + 1], tol)[:-1] + simplify(l[i:], tol)
pack = lambda l: [[round(p[0], 5), round(p[1], 5)] for p in l]

data = json.load(open(os.path.join(ROOT, 'parks', 'links.json'), encoding='utf-8')); out = {}
for ln in data['links']:
    a, b = ln['parks']
    if ONLY and ONLY != a + '|' + b: continue
    for o in ln['options']:
        w = o.get('osm')
        if not w: continue
        key = '%s|%s|%s' % (a, b, o['id'])
        if 'ways' in w: L = [join(w[k]) for k in ('ways', 'waysBack') if k in w]
        elif 'relations' in w: L = [join([r for t, r, role in rels[str(i)][0] if t == 'way' and not (role or '').startswith('platform')]) for i in w['relations']]
        else: L = [walk(*w['walk'])]
        out[key] = {'m': [round(length(l)) for l in L], 'line': [pack(simplify(l, 6 if len(L) == 1 else 15)) for l in L]}
        print(key, out[key]['m'], [len(l) for l in out[key]['line']])
# lakes and canals around the drawn routes, for the picture
water = []
for ns, t in ways.values():
    if t.get('natural') != 'water' or ns[0] != ns[-1]: continue
    l = [nodes[n] for n in ns if n in nodes]; k = KY * math.cos(math.radians(l[0][0]))
    if abs(sum((p[1] - l[0][1]) * k * (q[0] - l[0][0]) * KY - (q[1] - l[0][1]) * k * (p[0] - l[0][0]) * KY for p, q in zip(l, l[1:]))) / 2 > 6000: water.append(pack(simplify(l, 12)))
for ms, t in rels.values():
    if t.get('natural') != 'water': continue
    outer = [r for ty, r, role in ms if ty == 'way' and role == 'outer' and r in ways]
    for r in outer:
        ns = ways[r][0]
        if ns[0] == ns[-1]: water.append(pack(simplify([nodes[n] for n in ns if n in nodes], 12)))
    rest = [ways[r][0][:] for r in outer if ways[r][0][0] != ways[r][0][-1]]
    while rest:
        c = rest.pop()
        while c[0] != c[-1]:
            k = next((i for i, s in enumerate(rest) if c[-1] in (s[0], s[-1])), None)
            if k is None: break
            s = rest.pop(k); c += (s if s[0] == c[-1] else s[::-1])[1:]
        if c[0] == c[-1]: water.append(pack(simplify([nodes[n] for n in c if n in nodes], 12)))
def beside(l):
    """Big enough and close enough to a drawn route to help the picture."""
    k = KY * math.cos(math.radians(l[0][0])); size = abs(sum((p[1] - l[0][1]) * k * (q[0] - l[0][0]) * KY - (q[1] - l[0][1]) * k * (p[0] - l[0][0]) * KY for p, q in zip(l, l[1:]))) / 2
    if size < 6000: return False
    near = min(dist(p, q) for p in l for o in out.values() for r in o['line'] for q in r)
    return near < 400 or size > 60000 and near < 900
water = [w for w in water if len(w) > 3 and beside(w)]
if ONLY:
    old = json.load(open(os.path.join(ROOT, 'parks', 'links-lines.json'), encoding='utf-8'))
    out = {**old['lines'], **out}; water = old['water'] + [w for w in water if w not in old['water']]
json.dump({'_about': 'Made by tools/osm-extract/links.py from OpenStreetMap (© OpenStreetMap contributors, ODbL). Don\'t edit by hand. Points are [latitude, longitude]; m = metres; two lines = there and back.', 'lines': out, 'water': water}, open(os.path.join(ROOT, 'parks', 'links-lines.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('water', len(water))
