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
q = f'[out:json][timeout:90];(way["building"]({s},{w},{n},{e});way["building:part"]({s},{w},{n},{e});relation["building"]({s},{w},{n},{e}););out geom;'
# public Overpass instances, tried in turn (they share the same OSM data and history)
SERVERS = ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter', 'https://maps.mail.ru/osm/tools/overpass/api/interpreter', 'https://overpass.kumi.systems/api/interpreter']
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

def stitch(parts):
    """Join way geometries (lists of (x, y)) into closed rings, as multipolygon outers are often split."""
    parts = [p[:] for p in parts if len(p) >= 2]; rings = []
    while parts:
        r = parts.pop(0)
        while r[0] != r[-1]:
            for k, q2 in enumerate(parts):
                if q2[0] == r[-1]: r += q2[1:]
                elif q2[-1] == r[-1]: r += q2[-2::-1]
                elif q2[-1] == r[0]: r = q2[:-1] + r
                elif q2[0] == r[0]: r = q2[:0:-1] + r
                else: continue
                parts.pop(k); break
            else: break
        if r[0] == r[-1] and len(r) >= 4: rings.append(r)
    return rings

def outlines(elements):
    out = []
    for el in elements:
        if el['type'] == 'way' and 'geometry' in el:
            rings = [[(p['lat'], p['lon']) for p in el['geometry']]]
        elif el['type'] == 'relation':
            rings = stitch([[(p['lat'], p['lon']) for p in m['geometry']] for m in el.get('members', []) if m.get('type') == 'way' and m.get('role', 'outer') in ('outer', '') and 'geometry' in m])
        else: continue
        for r in rings:
            ring = [xy(a, b) for a, b in r]
            if len(ring) >= 4: out.append({'id': f"{el['type']}/{el['id']}", 'tags': el.get('tags', {}), 'ring': [[round(a, 2), round(b, 2)] for a, b in ring]})
    return out

osm = outlines(body['elements'])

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
gone = [r for r in rows if r['kind'] == 'B' and ('osm' not in r or r['iou'] < 0.5)]
def best_match(p, cands):
    b, bi = None, 0
    for o in cands:
        g = poly(o['ring'])
        if not g.intersects(p): continue
        iou = g.intersection(p).area / (g.union(p).area or 1)
        if iou > bi: bi, b = iou, o
    return b, round(bi, 3)
hist = []
if gone:
    boxes = []
    for r in gone:
        P = Polygon(r['ours']); x0, y0, x1, y1 = P.bounds; s2, w2 = ll(x0 - 5, y1 + 5); n2, e2 = ll(x1 + 5, y0 - 5); boxes.append(f'{s2},{w2},{n2},{e2}')
    dated = {}
    for d in ('2025-03-01', '2025-09-01', '2026-03-01', '2026-06-01', '2026-09-01', '2026-11-01'):
        qs = f'[out:json][timeout:120][date:"{d}T00:00:00Z"];(' + ''.join(f'way["building"]({b});relation["building"]({b});' for b in boxes) + ');out geom;'
        dated[d] = outlines(overpass(qs)['elements'])
    for r in gone:
        P = poly(r['ours']); h = {'name': r['name'], 'at': r['ours'][0], 'area': r['area'], 'before': {}}
        o, v = best_match(P, osm); h['now'] = {'id': o['id'], 'name': o['tags'].get('name') or o['tags'].get('ref', ''), 'iou': v, 'area': round(poly(o['ring']).area)} if o else None
        for d, cands in dated.items():
            o, v = best_match(P, cands); h['before'][d] = {'id': o['id'], 'name': o['tags'].get('name') or o['tags'].get('ref', ''), 'building': o['tags'].get('building', ''), 'iou': v} if o else None
        hist.append(h)
    # what is mapped there now, whatever its tags (a building may have become a multipolygon, a roof or an area)
    anyq = '[out:json][timeout:120];(' + ''.join(f'way({b});relation({b});' for b in boxes) + ');out geom;'
    here = [o for o in outlines(overpass(anyq)['elements']) if o['tags']]
    for r, h in zip(gone, hist):
        P = poly(r['ours']); o, v = best_match(P, here)
        h['any_now'] = {'id': o['id'], 'iou': v, 'tags': {k: t for k, t in o['tags'].items() if not k.startswith(('website', 'wiki', 'source'))}, 'ring': o['ring']} if o else None
json.dump(hist, open('out/missing.json', 'w'), indent=1)
md = ['', '## Buildings that match no OSM building closely (best overlap today and in the past)', '']
for h in hist:
    fmt_m = lambda m: f"{m['id']} {m['name']} (overlap {m['iou']})" if m else 'none'
    a = h.get('any_now'); a = f"{a['id']} overlap {a['iou']} tags {a['tags']}" if a else 'nothing'
    md.append(f"- {h['name'] or '(unnamed) at ' + str(h['at'])}, {h['area']} m²: best OSM building now {fmt_m(h['now'])}; any feature now: {a}; " + '; '.join(f"{d}: {fmt_m(v)}" for d, v in h['before'].items()))
open('out/report.md', 'a').write('\n'.join(md) + '\n')
print('\n'.join(md))
