"""Compare the map's building outlines (src/data.txt) with OpenStreetMap.

Fetches every building and building part around the park from the Overpass API, projects it into
the map's local metres (same projection as the app), matches each of our buildings to the OSM
outline it overlaps most, and reports how far apart they are. Writes:
  out/osm_buildings.json  every OSM outline, projected (id, tags, ring in metres)
  out/report.json         one row per building in data.txt
  out/report.md           a readable summary (also shown on the workflow run page)
Run: python tools/osm-check/check.py   (needs network access and shapely)
"""
import json, math, os, sys, time, urllib.parse, urllib.request
from shapely.geometry import Polygon
from shapely.validation import make_valid

ROOT = os.path.join(os.path.dirname(__file__), '..', '..')
sys.path.insert(0, os.path.join(ROOT, 'src'))
from load import load  # noqa: E402

# the app's projection (template3d.html): local metres, x east, y south
LAT0, LON0 = 28.4435, -81.4477
KX = math.cos(LAT0 * math.pi / 180) * 111320; KY = 110574; X0, Y0 = -470, -180
def xy(lat, lon): return ((lon - LON0) * KX - X0, (LAT0 - lat) * KY - Y0)
def ll(x, y): return (LAT0 - (y + Y0) / KY, LON0 + (x + X0) / KX)

feats, _ = load(os.path.join(ROOT, 'src', 'data.txt'))
ours = [f for f in feats if f['k'] in ('B', 'BR')]
xs = [x for f in feats for x, y in f['p']]; ys = [y for f in feats for x, y in f['p']]
s, w = ll(min(xs) - 60, max(ys) + 60); n, e = ll(max(xs) + 60, min(ys) - 60)
q = f'[out:json][timeout:90];(way["building"]({s},{w},{n},{e});way["building:part"]({s},{w},{n},{e});relation["building"]({s},{w},{n},{e}););out geom tags;'
# public Overpass instances, tried in turn (they share the same OSM data and history)
SERVERS = ['https://overpass-api.de/api/interpreter', 'https://overpass.kumi.systems/api/interpreter', 'https://overpass.private.coffee/api/interpreter']
T_END = time.time() + 15 * 60  # stay well inside the job's time limit
def overpass(qs, need=False):
    for attempt in range(6):
        if time.time() > T_END: break
        url = SERVERS[attempt % len(SERVERS)]
        try:
            req = urllib.request.Request(url, data=urllib.parse.urlencode({'data': qs}).encode(), headers={'User-Agent': 'park-map-osm-check/1.0'})
            return json.load(urllib.request.urlopen(req, timeout=max(10, min(120, T_END - time.time()))))
        except Exception as ex:
            print('overpass', url, 'failed:', ex); time.sleep(10 * (attempt + 1))
    if need: sys.exit('Overpass did not answer')
    return {'elements': []}
body = overpass(q, need=True)

osm = []
for el in body['elements']:
    rings = []
    if el['type'] == 'way' and 'geometry' in el: rings = [el['geometry']]
    elif el['type'] == 'relation':
        rings = [m['geometry'] for m in el.get('members', []) if m.get('role') == 'outer' and 'geometry' in m]
    for r in rings:
        ring = [xy(p['lat'], p['lon']) for p in r]
        if len(ring) >= 4: osm.append({'id': f"{el['type']}/{el['id']}", 'tags': el.get('tags', {}), 'ring': [[round(a, 2), round(b, 2)] for a, b in ring]})

def poly(r):
    p = Polygon(r)
    return p if p.is_valid else make_valid(p)
for o in osm: o['_p'] = poly(o['ring'])

rows = []
for f in ours:
    p = poly(f['p']); best, bi = None, 0
    for o in osm:
        if not o['_p'].intersects(p): continue
        inter = o['_p'].intersection(p).area; iou = inter / (o['_p'].union(p).area or 1)
        if iou > bi: bi, best = iou, o
    row = {'name': f['n'], 'kind': f['k'], 'layer': f['ly'], 'ours': f['p'], 'area': round(p.area)}
    if best:
        row.update(osm=best['id'], osm_name=best['tags'].get('name', ''), iou=round(bi, 3), hausdorff_m=round(p.exterior.hausdorff_distance(Polygon(best['ring']).exterior), 1) if p.geom_type == 'Polygon' else None,
                   ours_pts=len(f['p']), osm_pts=len(best['ring']), osm_ring=best['ring'])
    rows.append(row)

os.makedirs('out', exist_ok=True)
json.dump([{k: v for k, v in o.items() if k != '_p'} for o in osm], open('out/osm_buildings.json', 'w'), indent=0)
json.dump(rows, open('out/report.json', 'w'), indent=0)
bad = [r for r in rows if 'osm' not in r or r['iou'] < 0.9 or (r['hausdorff_m'] or 0) > 2.0]
md = [f'# Building outlines vs OpenStreetMap', '', f'{len(rows)} buildings in data.txt, {len(osm)} OSM outlines fetched {time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())}.', '',
      f'{len(rows) - len(bad)} match closely (overlap 90%+ and every point within 2 m). {len(bad)} to look at:', '', '| building | OSM | overlap | max gap m | points ours/OSM |', '|---|---|---|---|---|']
for r in sorted(bad, key=lambda r: r.get('iou', 0)):
    md.append(f"| {r['name'] or '(unnamed) at ' + str(r['ours'][0])} | {r.get('osm', 'none')} {r.get('osm_name', '')} | {r.get('iou', '-')} | {r.get('hausdorff_m', '-')} | {r.get('ours_pts', len(r['ours']))}/{r.get('osm_pts', '-')} |")
open('out/report.md', 'w').write('\n'.join(md) + '\n')
print('\n'.join(md))

# Buildings with no OSM building under them today: what is mapped there now, and was a building
# mapped there before (Overpass keeps history, so dated queries show when it changed)?
gone = [r for r in rows if r['kind'] == 'B' and ('osm' not in r or r['iou'] < 0.05)]
pts = []
for r in gone:
    c = Polygon(r['ours']).representative_point(); pts.append((r, c, ll(c.x, c.y)))
def near(els, c):
    out = []
    for e in els:
        g = e.get('center') or ({'lat': e['lat'], 'lon': e['lon']} if 'lat' in e else None)
        if g and math.dist(xy(g['lat'], g['lon']), (c.x, c.y)) < 60: out.append({'id': f"{e['type']}/{e['id']}", 'tags': e.get('tags', {})})
    return out
def union(filt, date=None):
    hdr = f'[out:json][timeout:120]' + (f'[date:"{date}T00:00:00Z"]' if date else '') + ';('
    return hdr + ''.join(f'{filt}(around:6,{lat},{lon});' for _, _, (lat, lon) in pts) + ');out tags center;'
hist = [{'name': r['name'], 'at': r['ours'][0], 'area': r['area'], 'now': [], 'before': {}} for r, _, _ in pts]
if pts:
    now = overpass(union('nwr'))['elements']
    for h, (r, c, _) in zip(hist, pts): h['now'] = near(now, c)
    for d in ('2025-03-01', '2025-09-01', '2026-03-01', '2026-09-01'):
        old = overpass(union('way["building"]', d))['elements']
        for h, (r, c, _) in zip(hist, pts): h['before'][d] = near(old, c)
json.dump(hist, open('out/missing.json', 'w'), indent=1)
md = ['', '## Buildings with no OSM building today', '']
for h in hist:
    md.append(f"- {h['name'] or '(unnamed) at ' + str(h['at'])}, {h['area']} m²: now {', '.join((e['tags'].get('name') or '') + ' ' + ','.join(f'{k}={v}' for k, v in e['tags'].items() if k in ('building', 'man_made', 'attraction', 'amenity', 'shop', 'roof', 'disused:building', 'demolished:building')) for e in h['now']) or 'nothing'}; building there on " + ', '.join(f"{d}: {'yes ' + ' '.join(e['id'] for e in v) if v else 'no'}" for d, v in h['before'].items()))
open('out/report.md', 'a').write('\n'.join(md) + '\n')
print('\n'.join(md))
