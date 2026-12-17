"""Everything OpenStreetMap has in and around the park's parking area, for a more detailed parking map.

Takes the extent of src/parking.txt (the lots already drawn) plus a margin, fetches every OSM element
there with geometry (out geom), projects it into the map's local metres (same projection as the app)
and writes out/parking.json: {fetched, bbox, elements: [{id, tags, kind: node|way|relation,
xy (node) | p (way) | rings (relation outer/inner)}]} and a summary in out/report.md.
Only surveyed OSM data; nothing is guessed. Run: python tools/osm-check/parking.py
"""
import json, math, os, sys, time, urllib.parse, urllib.request
from collections import Counter

ROOT = os.path.join(os.path.dirname(__file__), '..', '..')
PARK = sys.argv[1] if len(sys.argv) > 1 else 'epic-universe'
G = json.load(open(os.path.join(ROOT, 'parks', PARK, 'park.json'), encoding='utf-8'))['geo']  # the app's map grid
LAT0, LON0 = G['lat'], G['lon']
KX = math.cos(LAT0 * math.pi / 180) * 111320; KY = 110574; X0, Y0 = G['x0'], G['y0']
def xy(lat, lon): return [round((lon - LON0) * KX - X0, 2), round((LAT0 - lat) * KY - Y0, 2)]
def ll(x, y): return (LAT0 - (y + Y0) / KY, LON0 + (x + X0) / KX)

xs, ys = [], []
for ln in open(os.path.join(ROOT, 'src', 'parking.txt'), encoding='utf-8'):
    for q in ln.split('|')[-1].split():
        a, b = q.split(','); xs.append(float(a)); ys.append(float(b))
M = 120
s, w = ll(min(xs) - M, max(ys) + M); n, e = ll(max(xs) + M, min(ys) - M)
B = f'{s},{w},{n},{e}'
SERVERS = ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter', 'https://maps.mail.ru/osm/tools/overpass/api/interpreter', 'https://overpass.kumi.systems/api/interpreter']
T_END = time.time() + 12 * 60
def overpass(qs):
    for attempt in range(8):
        if time.time() > T_END: break
        url = SERVERS[attempt % len(SERVERS)]
        try:
            req = urllib.request.Request(url, data=urllib.parse.urlencode({'data': qs}).encode(), headers={'User-Agent': 'park-map-osm-check/1.0'})
            return json.load(urllib.request.urlopen(req, timeout=max(10, min(150, T_END - time.time()))))
        except Exception as ex:
            print('overpass', url, 'failed:', ex); time.sleep(10 * (attempt + 1))
    sys.exit('Overpass did not answer')

body = overpass(f'[out:json][timeout:150];(nwr({B}););out geom;')
# drive roads in a wider box, so the roads leading to the lots and bus bays come in whole and connected
# (make_parking.py keeps only the ones joined to the lots' network)
R = 450
s2, w2 = ll(min(xs) - R, max(ys) + R); n2, e2 = ll(max(xs) + R, min(ys) - R)
roads = overpass(f'[out:json][timeout:150];way[highway~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|service|busway)(_link)?$"]({s2},{w2},{n2},{e2});out geom;')
seen = {(e['type'], e['id']) for e in body['elements']}
body['elements'] += [e for e in roads['elements'] if (e['type'], e['id']) not in seen]
out = []
for el in body['elements']:
    t = el.get('tags', {})
    k = f"{el['type']}/{el['id']}"
    if el['type'] == 'node':
        if not t: continue
        out.append({'id': k, 'tags': t, 'kind': 'node', 'xy': xy(el['lat'], el['lon'])})
    elif el['type'] == 'way':
        if not t or 'geometry' not in el: continue
        out.append({'id': k, 'tags': t, 'kind': 'way', 'p': [xy(g['lat'], g['lon']) for g in el['geometry'] if g]})
    else:
        rings = [{'role': m.get('role', ''), 'p': [xy(g['lat'], g['lon']) for g in m['geometry'] if g]} for m in el.get('members', []) if m.get('type') == 'way' and m.get('geometry')]
        out.append({'id': k, 'tags': t, 'kind': 'relation', 'rings': rings})
os.makedirs('out', exist_ok=True)
json.dump({'fetched': time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()), 'bbox': [min(xs) - M, min(ys) - M, max(xs) + M, max(ys) + M], 'elements': out}, open('out/parking.json', 'w'), ensure_ascii=False)
KEYS = ('amenity', 'parking', 'service', 'highway', 'building', 'landuse', 'leisure', 'natural', 'barrier', 'public_transport', 'access', 'capacity', 'capacity:disabled', 'name', 'ref', 'level', 'building:levels', 'parking_space', 'footway', 'crossing', 'surface', 'area:highway', 'man_made', 'shelter', 'vending', 'operator', 'fee')
md = ['', '## Parking area in OpenStreetMap', '', f'{len(out)} tagged elements in the box {B}.', '']
for key in KEYS:
    c = Counter(f"{x['kind']} {key}={x['tags'][key]}" for x in out if key in x['tags'])
    if c: md += [f'- {a}: {b}' for a, b in c.most_common(25)]
md += ['', '### Named features', '']
md += sorted({f"- {x['id']} {x['tags'].get('name')} ({', '.join(f'{a}={b}' for a, b in x['tags'].items() if a in ('amenity', 'parking', 'highway', 'building', 'capacity', 'access'))})" for x in out if x['tags'].get('name')})
open('out/report.md', 'a').write('\n'.join(md) + '\n')
print('\n'.join(md))
