"""Every tagged OpenStreetMap element inside the park, for checking the map's places (food, shops,
toilets, rides, shows) against OSM.

Fetches all tagged nodes, ways and relations in the extent of src/data.txt plus a margin, with geometry
(out geom), projects them into the map's local metres (same projection as the app) and writes
out/pois.json: {fetched, bbox, elements: [{id, tags, kind: node|way|relation, xy (node) | p (way) |
rings (relation)}]} and a list of named places in out/report.md.
Only surveyed OSM data; nothing is guessed. Run: python tools/osm-check/pois.py
"""
import json, math, os, sys, time, urllib.parse, urllib.request

ROOT = os.path.join(os.path.dirname(__file__), '..', '..')
sys.path.insert(0, os.path.join(ROOT, 'src'))
from load import load  # noqa: E402

LAT0, LON0 = 28.4435, -81.4477
KX = math.cos(LAT0 * math.pi / 180) * 111320; KY = 110574; X0, Y0 = -470, -180
def xy(lat, lon): return [round((lon - LON0) * KX - X0, 2), round((LAT0 - lat) * KY - Y0, 2)]
def ll(x, y): return (LAT0 - (y + Y0) / KY, LON0 + (x + X0) / KX)

feats, _ = load(os.path.join(ROOT, 'src', 'data.txt'))
xs = [x for f in feats for x, y in f['p']]; ys = [y for f in feats for x, y in f['p']]
M = 40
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
out = []
for el in body['elements']:
    t = el.get('tags', {})
    if not t: continue
    k = f"{el['type']}/{el['id']}"
    if el['type'] == 'node':
        out.append({'id': k, 'tags': t, 'kind': 'node', 'xy': xy(el['lat'], el['lon'])})
    elif el['type'] == 'way':
        if 'geometry' not in el: continue
        out.append({'id': k, 'tags': t, 'kind': 'way', 'p': [xy(g['lat'], g['lon']) for g in el['geometry'] if g]})
    else:
        rings = [{'role': m.get('role', ''), 'p': [xy(g['lat'], g['lon']) for g in m['geometry'] if g]} for m in el.get('members', []) if m.get('type') == 'way' and m.get('geometry')]
        out.append({'id': k, 'tags': t, 'kind': 'relation', 'rings': rings})
os.makedirs('out', exist_ok=True)
json.dump({'fetched': time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()), 'bbox': [min(xs) - M, min(ys) - M, max(xs) + M, max(ys) + M], 'elements': out}, open('out/pois.json', 'w'), ensure_ascii=False)
def where(x):
    if x['kind'] == 'node': return x['xy']
    p = x['p'] if x['kind'] == 'way' else [q for r in x['rings'] for q in r['p']]
    return [round(sum(a for a, b in p) / len(p), 1), round(sum(b for a, b in p) / len(p), 1)] if p else None
KEYS = ('amenity', 'shop', 'tourism', 'attraction', 'leisure', 'building', 'cuisine', 'brand')
md = ['', '## Named places in OpenStreetMap', '', f'{len(out)} tagged elements in the box {B}.', '']
md += sorted(f"- {x['tags']['name']} | {x['id']} | {where(x)} | {', '.join(f'{a}={b}' for a, b in x['tags'].items() if a in KEYS)}" for x in out if x['tags'].get('name'))
open('out/report.md', 'a').write('\n'.join(md) + '\n')
print('\n'.join(md))
