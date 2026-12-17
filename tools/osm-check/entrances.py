"""Doors and entrances around the park from OpenStreetMap, for the map's door markers.

Fetches every node tagged entrance=* or door=* in the park area, the ways those nodes sit on
(buildings, attraction outlines, queue paths) and named attractions, then projects them into the
map's local metres (same projection as the app). Writes out/entrances.json:
  {fetched, nodes: [{id, tags, x, y, on: [{id, tags}]}], attractions: [{id, tags, x, y, ring?}]}
Only surveyed OSM data; nothing is guessed. Run: python tools/osm-check/entrances.py
"""
import json, math, os, sys, time, urllib.parse, urllib.request

ROOT = os.path.join(os.path.dirname(__file__), '..', '..')
sys.path.insert(0, os.path.join(ROOT, 'src'))
from load import load  # noqa: E402

LAT0, LON0 = 28.4435, -81.4477
KX = math.cos(LAT0 * math.pi / 180) * 111320; KY = 110574; X0, Y0 = -470, -180
def xy(lat, lon): return (round((lon - LON0) * KX - X0, 2), round((LAT0 - lat) * KY - Y0, 2))
def ll(x, y): return (LAT0 - (y + Y0) / KY, LON0 + (x + X0) / KX)

feats, _ = load(os.path.join(ROOT, 'src', 'data.txt'))
xs = [x for f in feats for x, y in f['p']]; ys = [y for f in feats for x, y in f['p']]
s, w = ll(min(xs) - 60, max(ys) + 60); n, e = ll(max(xs) + 60, min(ys) - 60)
B = f'{s},{w},{n},{e}'
SERVERS = ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter', 'https://maps.mail.ru/osm/tools/overpass/api/interpreter', 'https://overpass.kumi.systems/api/interpreter']
T_END = time.time() + 12 * 60
def overpass(qs):
    for attempt in range(6):
        if time.time() > T_END: break
        url = SERVERS[attempt % len(SERVERS)]
        try:
            req = urllib.request.Request(url, data=urllib.parse.urlencode({'data': qs}).encode(), headers={'User-Agent': 'park-map-osm-check/1.0'})
            return json.load(urllib.request.urlopen(req, timeout=max(10, min(120, T_END - time.time()))))
        except Exception as ex:
            print('overpass', url, 'failed:', ex); time.sleep(10 * (attempt + 1))
    sys.exit('Overpass did not answer')

q = f'''[out:json][timeout:120];
(node["entrance"]({B});node["door"]({B}););out body;
way(bn);out tags;
(nwr["attraction"]({B});nwr["tourism"="attraction"]({B}););out center tags;'''
body = overpass(q)
els = body['elements']
nodes = [x for x in els if x['type'] == 'node' and ('entrance' in x.get('tags', {}) or 'door' in x.get('tags', {}))]
ways = [x for x in els if x['type'] == 'way' and 'nodes' not in x]
# out tags for way(bn) gives no node list, so ask again with node ids to link doors to their ways
q2 = f'[out:json][timeout:120];(node["entrance"]({B});node["door"]({B}););way(bn);out body;'
wb = {x['id']: x for x in overpass(q2)['elements'] if x['type'] == 'way'}
onmap = {}
for wid, wy in wb.items():
    for nid in wy.get('nodes', []): onmap.setdefault(nid, []).append({'id': f'way/{wid}', 'tags': wy.get('tags', {})})
out_nodes = []
for nd in nodes:
    x, y = xy(nd['lat'], nd['lon'])
    out_nodes.append({'id': f"node/{nd['id']}", 'tags': nd.get('tags', {}), 'x': x, 'y': y, 'on': onmap.get(nd['id'], [])})
attr = []
seen = set()
for a in els:
    t = a.get('tags', {})
    if not (t.get('attraction') or t.get('tourism') == 'attraction'): continue
    k = f"{a['type']}/{a['id']}"
    if k in seen: continue
    seen.add(k)
    c = a.get('center') or ({'lat': a['lat'], 'lon': a['lon']} if 'lat' in a else None)
    if not c: continue
    x, y = xy(c['lat'], c['lon']); attr.append({'id': k, 'tags': t, 'x': x, 'y': y})
os.makedirs('out', exist_ok=True)
json.dump({'fetched': time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()), 'nodes': out_nodes, 'attractions': attr}, open('out/entrances.json', 'w'), indent=0, ensure_ascii=False)
from collections import Counter
md = ['', '## Doors and entrances in OpenStreetMap', '', f'{len(out_nodes)} entrance or door nodes, {len(attr)} attractions.', '']
md += [f'- entrance={k}: {v}' for k, v in Counter(n['tags'].get('entrance', '(door only)') for n in out_nodes).most_common()]
onb = [n for n in out_nodes if any('building' in w['tags'] for w in n['on'])]
md += ['', f'{len(onb)} sit on a building outline.', '']
for n in out_nodes:
    names = [w['tags'].get('name', '') for w in n['on'] if w['tags'].get('name')]
    md.append(f"- {n['id']} at ({n['x']:.0f}, {n['y']:.0f}) {n['tags'].get('entrance', '')} {n['tags'].get('name', '')} {n['tags'].get('ref', '')} on: {', '.join(names) or ', '.join(sorted({k for w in n['on'] for k in w['tags'] if k in ('building', 'highway', 'attraction', 'barrier')}))}")
os.makedirs('out', exist_ok=True)
open('out/report.md', 'a').write('\n'.join(md) + '\n')
print('\n'.join(md))
