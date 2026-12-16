"""Builds the park pack's parking detail (parks/<park>/parking.json) from out/parking.json of parking.py.

Usage: python tools/osm-check/make_parking.py <parking.json from the osm-check release> [park id]
Keeps only surveyed OpenStreetMap features outside the park's lands: drive lanes (service roads,
parking aisles, the main road), kerbs, grass islands, tree rows, light poles, small buildings
(toll plaza, shelters), bus bays, taxi stand, EV chargers, footways and pedestrian areas between the
lots and the gates (walks, plazas), and the lots' tags (capacity, accessible, access, use). Nothing is guessed; OSM fixme notes are kept as approx:true so the app can say so.
"""
import json, math, os, sys
ROOT = os.path.join(os.path.dirname(__file__), '..', '..')
sys.path.insert(0, os.path.join(ROOT, 'src'))
from load import load  # noqa: E402
src = json.load(open(sys.argv[1], encoding='utf-8'))
park = sys.argv[2] if len(sys.argv) > 2 else 'epic-universe'
feats, pts = load(os.path.join(ROOT, 'src', 'data.txt'))
lands = [f['p'] for f in feats if f['k'] == 'LAND']
oldB = [f for f in feats if f['k'] == 'B']
oldL = [(x, y) for k, n, x, y in pts if k == 'l']
lots = []
for ln in open(os.path.join(ROOT, 'src', 'parking.txt'), encoding='utf-8'):
    p = ln.split('|')
    if p[0] == 'PK': lots.append({'n': p[1], 'p': [tuple(map(float, q.split(','))) for q in p[-1].split()]})
def inside(pt, poly):
    x, y = pt; c = False
    for i in range(len(poly)):
        x1, y1 = poly[i]; x2, y2 = poly[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c
def cen(e):
    q = e['xy'] if e['kind'] == 'node' else (e.get('p') or [a for r in e.get('rings', []) for a in r['p']])
    if e['kind'] == 'node': return q
    return [sum(a for a, b in q) / len(q), sum(b for a, b in q) / len(q)]
r1 = lambda p: [[round(a, 1), round(b, 1)] for a, b in p]
out = {'_about': 'Parking detail from OpenStreetMap (© OpenStreetMap contributors, ODbL), made by tools/osm-check/make_parking.py. Drawn as mapped; lane widths and building heights on the map are illustrative.',
       'fetched': src['fetched'], 'lots': [], 'roads': [], 'kerbs': [], 'grass': [], 'rows': [], 'lamps': [], 'buildings': [], 'points': [], 'walks': [], 'plazas': []}
HUBS = [cen(e) for e in src['elements'] if e['kind'] == 'node' and (e['tags'].get('amenity') in ('taxi', 'bus_station') or (e['tags'].get('highway') == 'bus_stop' and e['tags'].get('name', '').isdigit()))]
NAMES = {'Valet parking': 'Valet', 'Charter Bus Parking': 'Charter Bus', 'Explorer': 'Explorer (permit)'}
for e in src['elements']:
    t = e['tags']; c = cen(e)
    if not c: continue
    # footways that run from the lots into the park are kept when most of their points are outside the lands
    if t.get('highway') in ('footway', 'pedestrian', 'path', 'steps') and e['kind'] == 'way' and t.get('area') != 'yes':
        if sum(any(inside(q, L) for L in lands) for q in e['p']) > 0.6 * len(e['p']): continue
    elif any(inside(c, L) for L in lands): continue
    near_lot = any(inside(c, L['p']) for L in lots) or min(math.hypot(c[0] - x, c[1] - y) for L in lots for x, y in L['p']) < 60
    near_hub = min((math.hypot(c[0] - x, c[1] - y) for x, y in HUBS), default=999) < 45
    if t.get('amenity') == 'parking' and t.get('name'):
        n = NAMES.get(t['name'], t['name'])
        if not any(L['n'] == n for L in lots): continue
        lot = {'n': n, 'osm': e['id']}
        for k, kk in (('capacity', 'capacity'), ('capacity:disabled', 'accessible')):
            if t.get(k, '').isdigit(): lot[kk] = int(t[k])
        if t.get('access') in ('permit', 'private', 'customers'): lot['access'] = t['access']
        if t.get('maxstay') == 'load-unload': lot['use'] = 'pickup'
        out['lots'].append(lot)
    elif e['kind'] == 'way' and t.get('highway') in ('service', 'secondary', 'unclassified', 'tertiary') and (near_lot or near_hub or t.get('service') == 'busway' or t.get('name') == 'Taxi Loop'):
        k = 'aisle' if t.get('service') == 'parking_aisle' else 'road' if t['highway'] != 'service' else 'bus' if t.get('service') == 'busway' else 'lane'
        out['roads'].append({'k': k, 'osm': e['id'], 'p': r1(e['p'])})
    elif e['kind'] == 'way' and t.get('highway') in ('footway', 'pedestrian', 'path', 'steps') and t.get('area') != 'yes' and t.get('access') not in ('private', 'no') and len(e['p']) > 1:
        out['walks'].append({'k': 'steps' if t['highway'] == 'steps' else 'wide' if t['highway'] == 'pedestrian' else 'foot', 'osm': e['id'], 'p': r1(e['p'])})
    elif (t.get('highway') == 'pedestrian' or t.get('area:highway') in ('pedestrian', 'footway')) and (e['kind'] == 'relation' or (e['kind'] == 'way' and t.get('area') == 'yes')):
        for r in (e.get('rings') or [{'role': 'outer', 'p': e.get('p') or []}]):
            if r['role'] in ('outer', '') and len(r['p']) > 3: out['plazas'].append({'osm': e['id'], 'p': r1(r['p'])})
    elif e['kind'] == 'way' and t.get('barrier') == 'kerb' and (near_lot or near_hub):
        out['kerbs'].append(r1(e['p']))
    elif e['kind'] == 'way' and (t.get('landuse') == 'grass' or t.get('leisure') == 'garden') and near_lot and len(e['p']) > 3:
        out['grass'].append(r1(e['p']))
    elif e['kind'] == 'way' and t.get('natural') == 'tree_row' and near_lot:
        out['rows'].append(r1(e['p']))
    elif e['kind'] == 'node' and t.get('highway') == 'street_lamp' and near_lot:
        if min((math.hypot(c[0] - x, c[1] - y) for x, y in oldL), default=99) > 2: out['lamps'].append([round(c[0], 1), round(c[1], 1)])
    elif e['kind'] == 'way' and 'building' in t and near_lot and len(e['p']) > 3:
        if min((math.hypot(c[0] - sum(a for a, b in f['p']) / len(f['p']), c[1] - sum(b for a, b in f['p']) / len(f['p'])) for f in oldB), default=99) > 4:
            out['buildings'].append({'osm': e['id'], 'k': t['building'], 'p': r1(e['p'])})
    elif e['kind'] == 'node':
        pt = None
        if t.get('highway') == 'bus_stop' and t.get('name', '').isdigit() and t.get('access') != 'private': pt = {'k': 'bay', 'n': t['name']}
        elif t.get('amenity') == 'bus_station' and t.get('highway') == 'bus_stop': pt = {'k': 'bus', 'n': t.get('name', '')}
        elif t.get('amenity') == 'taxi': pt = {'k': 'taxi', 'n': 'Taxi'}
        elif t.get('amenity') == 'charging_station': pt = {'k': 'ev', 'n': 'EV charging', 'count': int(t['capacity']) if t.get('capacity', '').isdigit() else None}
        elif t.get('barrier') == 'toll_booth': pt = {'k': 'toll', 'n': 'Toll plaza'}
        if pt:
            pt.update({'osm': e['id'], 'xy': [round(c[0], 1), round(c[1], 1)]})
            if t.get('fixme') and 'approx' in t['fixme'].lower(): pt['approx'] = True
            if pt.get('count') is None: pt.pop('count', None)
            out['points'].append(pt)
# Join the drive network: a road kept above can end where the next OSM way of the same road begins, outside
# the lots' reach (Epic Boulevard, the bus-bay loop), and on the map it then stops in the grass. Add every
# public road way (not service, not private) joined to the kept network, and service ways only where they
# link two kept roads. Only whole OSM ways, as mapped.
PUBLIC = ('motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'busway')
def pub(t): return t.get('highway', '').replace('_link', '') in PUBLIC
def drive(t): return t.get('highway', '').replace('_link', '') in PUBLIC + ('service',) and t.get('access') not in ('private', 'no') and t.get('area') != 'yes'
WAYS = {e['id']: e for e in src['elements'] if e['kind'] == 'way' and e.get('p') and drive(e['tags'])}
key = lambda q: (round(q[0], 1), round(q[1], 1))
kept = {r['osm'] for r in out['roads']}
reach = max(math.hypot(x - a, y - b) for L in lots for x, y in L['p'] for a, b in [cen({'kind': 'way', 'p': L['p']})]) + 400
mid = cen({'kind': 'way', 'p': [q for L in lots for q in L['p']]})
def knodes():
    s = set()
    for r in out['roads']: s.update(key(q) for q in r['p'])
    return s
added = 0
while True:
    K = knodes(); new = []
    for i, e in WAYS.items():
        if i in kept or any(inside(cen(e), L) for L in lands): continue
        ends = [key(e['p'][0]), key(e['p'][-1])]; touch = [q in K for q in ends]; anyn = any(key(q) in K for q in e['p'])
        far = min(math.hypot(q[0] - mid[0], q[1] - mid[1]) for q in e['p']) > reach
        if far: continue
        if pub(e['tags']) and anyn: new.append(e)
        elif not pub(e['tags']) and all(touch): new.append(e)
    if not new: break
    for e in new:
        kept.add(e['id']); added += 1; t = e['tags']
        out['roads'].append({'k': 'road' if pub(t) else 'lane', 'osm': e['id'], 'p': r1(e['p'])})
print('joined', added, 'road ways to the drive network')
dst = os.path.join(ROOT, 'parks', park, 'parking.json')
json.dump(out, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print({k: len(v) for k, v in out.items() if isinstance(v, list)}, os.path.getsize(dst), 'bytes')
for L in out['lots']: print(L)
for p in out['points']: print(p)
from collections import Counter; print(Counter(r['k'] for r in out['roads'])); print([b['k'] for b in out['buildings']])
