#!/usr/bin/env python3
"""Make a park's map data from OpenStreetMap extracts.

  python3 -I tools/osm-extract/extract.py parks/<park-id> area1.osm [area2.osm ...]

The .osm files are plain API downloads (https://api.openstreetmap.org/api/0.6/map?bbox=west,south,east,north).
parks/<park-id>/osm.json says what belongs to the park (see parks/animal-kingdom/osm.json); this script holds nothing
about any one park. It writes, all in map metres (x east, y south, the pack's geo):
  map.txt          the map's features, one per line: KIND|name|height|layer|x,y dx,dy ... (same format as src/data.txt)
  extra.txt        walls, fences, piers, shrubs, cave mouths, rails and unpaved vehicle tracks
  parking.txt      parking lots, drive aisles, the main walk to the gate
  parking.json     parking detail (lanes, kerbs, lamps, bus bays, walks to the gate)
  footprints.json  exact building outlines for the 3D model
  doors.json       mapped entrances
  grounds.json     (osm.json grounds) lawns, woods, parking, roads and walks round the hotels, drawn by the app and never routed
  osm-out.json     the park boundary and every named place found, for checks and for writing the pack
Everything is a surveyed OpenStreetMap feature. Two widths are assumed because OSM has only a centre line: footbridges
(osm.json bridgeWidth) and raft channels (channelWidth). © OpenStreetMap contributors, ODbL.
Needs shapely.
"""
import json, math, os, sys
import xml.etree.ElementTree as ET
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import linemerge, polygonize, substring, unary_union
from shapely.validation import make_valid

PARK = sys.argv[1]; FILES = sys.argv[2:]
CFG = json.load(open(os.path.join(PARK, 'osm.json'), encoding='utf-8'))
G = CFG['geo']; KX = math.cos(G['lat'] * math.pi / 180) * 111320; KY = 110574
def xy(lat, lon): return ((lon - G['lon']) * KX - G['x0'], (G['lat'] - lat) * KY - G['y0'])

# ---------- read
NODE, WAY, REL = {}, {}, {}
for fn in FILES:
    for e in ET.parse(fn).getroot():
        t = {x.get('k'): x.get('v') for x in e.findall('tag')}; i = e.get('id')
        if e.tag == 'node': NODE[i] = (xy(float(e.get('lat')), float(e.get('lon'))), t)
        elif e.tag == 'way': WAY[i] = ([x.get('ref') for x in e.findall('nd')], t)
        elif e.tag == 'relation': REL[i] = ([(m.get('type'), m.get('ref'), m.get('role')) for m in e.findall('member')], t)
def line(i): return [NODE[n][0] for n in WAY[i][0] if n in NODE]
def polys(g):
    if g.is_empty: return []
    if g.geom_type == 'Polygon': return [g]
    return [p for q in getattr(g, 'geoms', []) for p in polys(q)]
def lines(g):
    if g.is_empty: return []
    if g.geom_type == 'LineString': return [g]
    return [p for q in getattr(g, 'geoms', []) for p in lines(q)]
def ring_poly(p): return make_valid(Polygon(p)) if len(p) > 3 else Polygon()
def rel_poly(i):
    out = {'outer': [], 'inner': []}
    for ty, ref, role in REL[i][0]:
        if ty == 'way' and ref in WAY: out['inner' if role == 'inner' else 'outer'].append(LineString(line(ref)) if len(line(ref)) > 1 else None)
    def area(ls):
        ls = [l for l in ls if l is not None]
        if not ls: return Polygon()
        m = linemerge(ls) if len(ls) > 1 else ls[0]
        return unary_union([make_valid(Polygon(l.coords)) for l in lines(m) if l.is_ring and len(l.coords) > 3] or [Polygon()])
    return make_valid(area(out['outer']).difference(area(out['inner'])))
FOODA = ('restaurant', 'fast_food', 'cafe', 'bar', 'pub', 'ice_cream', 'food_court')
SKIP = set(CFG.get('drop', []))
def closed(i): return len(WAY[i][0]) > 3 and WAY[i][0][0] == WAY[i][0][-1]
# areas: (osm id, tags, shapely geometry); a relation's tags win over its member ways
AREA = []; member = set()
for i, (m, t) in REL.items():
    if t.get('type') != 'multipolygon' or 'r' + i in SKIP: continue
    g = rel_poly(i)
    if not g.is_empty:
        AREA.append(('relation/' + i, t, g))
        member |= {ref for ty, ref, role in m if ty == 'way' and role != 'inner' and not WAY.get(ref, (0, {}))[1]}
for i, (n, t) in WAY.items():
    if closed(i) and t and i not in member and 'w' + i not in SKIP: AREA.append(('way/' + i, t, ring_poly(line(i))))

# ---------- the park's ground
def geom(ref): return next(g for o, t, g in AREA if o == ref)
LAND = []
for l in CFG['lands']:   # several lands can share one mapped outline: `within` (map points) cuts a part out of it, and each later one gets what is left
    g = geom(l['osm']); g = g.intersection(Polygon(l['within']).buffer(0)) if l.get('within') else g
    for m, h in LAND:
        if m['osm'] == l['osm'] or l.get('rest'): g = g.difference(h)   # rest: the lands before it are mapped as areas of their own inside this outline
    LAND.append((l, make_valid(g)))
# a part of a closed area that is open to guests moves to the land you reach it from (osm.json openParts, checked by hand)
for m in CFG.get('openParts', []):
    b = box(*m['box']); part = unary_union([g.intersection(b) for l, g in LAND if l.get('closed')])
    LAND = [(l, make_valid(g.difference(b)) if l.get('closed') else make_valid(g.union(part.buffer(0.5))) if l['osm'] == m['to'] else g) for l, g in LAND]
SITE = unary_union([g for l, g in LAND if l.get('closed')] or [Polygon()])
INSIDE = unary_union([g for l, g in LAND])
CLIP = INSIDE.buffer(CFG.get('reach', 60)).intersection(geom(CFG['boundary']).buffer(15)) if CFG.get('clipToBoundary', True) else INSIDE.buffer(CFG.get('reach', 60))
CLIP = unary_union([CLIP] + [box(*b) for b in CFG.get('boxes', [])])
FARM = NEARBY = CLIP.buffer(CFG.get('nature', 0))
# osm.json scenery: areas around the park that only add ground, water, rails and buildings (a lake and the hotels on it),
# never walks, shops or restrooms. Out there buildings under sceneryKeep and planting under sceneryGreen square metres are left out
SCENE = unary_union([box(*b) for b in CFG.get('scenery', [])] or [Polygon()]); FARM = unary_union([FARM, SCENE])
# osm.json coarse: areas beside the park (a hotel's grounds) whose planting under 250 square metres is left out and the rest drawn with fewer corners
COARSE = unary_union([box(*b) for b in CFG.get('coarse', [])] or [Polygon()])
# osm.json grounds: {"boxes": [...]}, the surroundings the app draws from grounds.json as plain ground: planting, pools, squares, parking lots,
# roads and walks as mapped, so that a hotel outside the park stands on its own streets. Nothing there is routed or named.
GROUNDS = unary_union([box(*b) for b in CFG.get('grounds', {}).get('boxes', [])] or [Polygon()]); GREEN = []
RN = CFG.get('rename', {})
def name(t, o=''):
    if o in RN: return RN[o]
    n = (t.get('name') or '').strip().replace('’', "'"); return RN.get(n, n)

# ---------- writers
def r1(p): return [[round(a, 1), round(b, 1)] for a, b in p]
def r2(p): return [[round(a, 2), round(b, 2)] for a, b in p]
def ints(p, shut):
    q = []
    for a, b in p:
        v = (round(a), round(b))
        if not q or v != q[-1]: q.append(v)
    if shut and len(q) > 1 and q[0] == q[-1]: q.pop()
    return q
def pack(q): return ' '.join(['%d,%d' % q[0]] + ['%d,%d' % (q[i][0] - q[i - 1][0], q[i][1] - q[i - 1][1]) for i in range(1, len(q))])
OUT, EXTRA, FOOT, FIRST = [], [], [], set()
def feat(k, n, p, h='', ly='', shut=True):
    q = ints(p, shut)
    if len(q) < (3 if shut else 2): return None
    OUT.append('%s|%s|%s|%s|%s' % (k, n, h, ly, pack(q))); return q[0]
def keyhole(p):
    """A polygon with holes as one ring: each hole is joined to the outside by a slit of no width."""
    ring = list(p.exterior.coords)[:-1]
    for hole in sorted(p.interiors, key=lambda h: min(x for x, y in h.coords)):
        h = list(hole.coords)[:-1]
        a, b = min(((i, j) for i in range(len(ring)) for j in range(len(h))), key=lambda ij: math.dist(ring[ij[0]], h[ij[1]]))
        ring = ring[:a + 1] + h[b:] + h[:b + 1] + ring[a:]
    return ring
def fill(k, n, g, small=6, simp=0.35, ly=''):
    for p in polys(g):
        if p.area < small: continue
        far = not SCENE.is_empty and not NEARBY.intersects(p)
        if far and k == 'G' and GROUNDS.intersects(p): GREEN.append((n, p)); continue
        half = not far and k == 'G' and not COARSE.is_empty and COARSE.contains(p.representative_point())
        if (far and p.area < CFG.get('sceneryGreen', 500)) or (half and p.area < 250): continue
        s = p.simplify(1.6 if far else 1.2 if half else simp); s = s if s.geom_type == 'Polygon' and not s.is_empty else p
        s = Polygon(s.exterior, [h for h in s.interiors if Polygon(h).area > 8]); feat(k, n, keyhole(s), ly=ly)
PTS = {}
def spot(k, n, p): PTS.setdefault(CFG.get('kinds', {}).get(n, k), []).append((n, p))   # osm.json kinds: another kind of point for a name (lockers mapped as a shop)

# ---------- lands
for l, g in LAND: q = max(polys(g), key=lambda p: p.area).simplify(0.5); feat('LAND', l['name'], keyhole(q) if l.get('rest') else q.exterior.coords)

# ---------- ground: water, planting, rock, sand
PLANT = {'forest': 'wood', 'wood': 'wood', 'grass': '', 'meadow': 'meadow', 'garden': '', 'scrub': 'wood', 'wetland': 'marsh'}
GN = CFG.get('ground', {})
water = [g for o, t, g in AREA if t.get('natural') == 'water' or t.get('leisure') == 'swimming_pool']
WATER = unary_union(water).intersection(FARM) if water else Polygon()
chan = [LineString(line(i)) for i, (n, t) in WAY.items() if t.get('roller_coaster') == 'water_track' and len(line(i)) > 1]
if chan: WATER = unary_union([WATER] + [c.buffer(CFG.get('channelWidth', 5) / 2, 4) for c in chan])
# mapped streams (OSM waterway lines) with the width osm.json `streams` gives them: {way id: metres}, the width is an estimate
if CFG.get('streams'): WATER = unary_union([WATER] + [LineString(line(i)).buffer(w / 2, 3) for i, w in CFG['streams'].items()])
fill('W', '', WATER)
for o, t, g in sorted(AREA, key=lambda a: -a[2].area):
    k = t.get('natural') or t.get('landuse') or t.get('leisure'); g = g.intersection(FARM)
    if g.is_empty: continue
    if o in GN: fill('G', GN[o], g.difference(WATER)); continue
    if k in PLANT and 'building' not in t: fill('G', PLANT[k], g.difference(WATER))
    elif k in ('sand', 'beach'): fill('G', 'sand', g.difference(WATER))
    elif k == 'glacier': fill('G', 'snow', g.difference(WATER))   # built snow scenery of a snow themed park
    elif k == 'bare_rock': fill('K', name(t, o), g)
    elif t.get('leisure') == 'playground' and not g.intersects(SITE): fill('P', name(t, o), g)

FIRSTS = set()   # map points the buildings' outlines start at
# ---------- buildings, roofs (osm.json shelters: buildings a mapped walk runs under, drawn as a roof on posts)
for o, t, g in AREA:
    b = t.get('building')
    if not b or b == 'no': continue
    c = g.representative_point(); far = not CLIP.contains(c)
    if far and not (SCENE.contains(c) and g.area >= CFG.get('sceneryKeep', 60)): continue
    shut = SITE.contains(c) or far; n = '' if SITE.contains(c) else name(t, o)
    if shut and not far and g.area < CFG.get('siteKeep', 400): continue
    if o in CFG.get('cuts', {}):   # osm.json cuts {id: metres}: a mapped walk runs through this building; its way is left open this wide
        g = g.difference(unary_union([LineString(line(i)).buffer(CFG['cuts'][o] / 2, cap_style='square') for i, (nd, q) in WAY.items() if q.get('highway') in ('footway', 'pedestrian', 'path') and len(line(i)) > 1 and LineString(line(i)).intersection(g).length > 1.2]))
    for p in polys(g):
        if p.area < (15 if o in CFG.get('cuts', {}) else 3): continue
        ring = list(p.exterior.coords)[:-1]   # touching buildings can share their first corner: start the ring at one no other building starts at, it is the building's key
        at = next((i for i, q in enumerate(ring) if tuple(round(v) for v in q[:2]) not in FIRSTS), 0); ring = ring[at:] + ring[:at + 1]; FIRSTS.add(tuple(round(v) for v in ring[0][:2]))
        if b == 'roof' or o.split('/')[-1] in CFG.get('shelters', {}): feat('R', n, ring); continue
        first = feat('B', n, ring)
        if first:
            f = {'first': list(first), 'osm': o, 'ring': r2(ring)}
            if p.interiors: f['holes'] = [r2(h.coords) for h in p.interiors if Polygon(h).area > 4]
            for k in ('height', 'building:levels'):
                if t.get(k): f[k] = t[k]
            FOOT.append(f)
    q = max(polys(g), key=lambda p: p.area).centroid
    if not shut and n and t.get('shop') and t['shop'] not in ('ticket',) and n not in CFG.get('noLabel', []): spot('s', n, (q.x, q.y))
    if not shut and n and t.get('amenity') in FOODA and n not in CFG.get('noLabel', []): spot('e', n, (q.x, q.y))
    if t.get('amenity') == 'toilets' and not shut: spot('w', '', (q.x, q.y))
for o, t, g in AREA:
    if t.get('amenity') == 'toilets' and 'building' not in t and CLIP.contains(g.centroid): spot('w', '', (g.centroid.x, g.centroid.y))

# ---------- walkways (osm.json streets: true adds the park's car-free streets, OSM highway=living_street)
FOOTWAY = ('footway', 'pedestrian', 'path', 'steps') + (('living_street',) if CFG.get('streets') else ())
def walk(t): return t.get('highway') in FOOTWAY and t.get('foot') not in ('no', 'private') and (t.get('access') not in ('no', 'private') or t.get('foot') in ('yes', 'designated'))
OPEN = CLIP.difference(SITE.buffer(CFG.get('siteEdge', -1)))
RAISED = {i for d in CFG.get('terrain', {}).get('decks', []) for i in d.get('osm', [])}   # raised walks the app draws from terrain.json (tools/usgs-lidar/terrain.py)
decks = [g for o, t, g in AREA if t.get('man_made') == 'bridge' and g.intersects(CLIP)]
DECK = unary_union(decks) if decks else Polygon()
for g in decks: fill('BR', '', g, ly='1')
KEEP = set(CFG.get('walks', [])); PATHS = []
# osm.json sidewalks: true = the park has streets with sidewalks of their own, so those inside its lands are guest walks
if CFG.get('sidewalks'): KEEP |= {i for i, (nd, t) in WAY.items() if walk(t) and t.get('footway') in ('sidewalk', 'crossing') and len(line(i)) > 1 and OPEN.intersection(INSIDE).contains(LineString(line(i)))}
for i, (nd, t) in WAY.items():
    if not walk(t) or 'w' + i in SKIP or len(line(i)) < 2: continue
    if closed(i) and i in RAISED: continue
    if closed(i) and (t.get('area') == 'yes' or t.get('area:highway')): fill('FA', '', ring_poly(line(i)).intersection(OPEN)); continue
    if t.get('footway') in ('sidewalk', 'crossing', 'traffic_island') and i not in KEEP: continue   # along service roads, not a guest path
    L = LineString(line(i)); L = L if i in KEEP else L.intersection(OPEN)
    PATHS += [(i, t, p) for p in lines(L) if p.length >= 0.8]
# walkways that join up; loose pieces (backstage, behind a closed area) are left out unless osm.json islands names one of their ways
left = list(range(len(PATHS))); groups = []
while left:
    grp = [left.pop()]; k = 0
    while k < len(grp):
        near = [j for j in left if PATHS[j][2].distance(PATHS[grp[k]][2]) < 3]; grp += near; left = [j for j in left if j not in near]; k += 1
    groups.append(grp)
glen = lambda g: sum(PATHS[j][2].length for j in g)
groups.sort(key=glen, reverse=True); ISL = set(CFG.get('islands', []))
for g in groups[1:]: print('separate walkways', round(glen(g)), 'm', 'kept' if ISL & {PATHS[j][0] for j in g} else 'left out', [(PATHS[j][0], tuple(round(v) for v in PATHS[j][2].coords[0])) for j in g][:6])
for i, t, p in [PATHS[j] for g in groups if g is groups[0] or ISL & {PATHS[j][0] for j in g} for j in sorted(g)]:
    if True:
        k = 'ST' if t['highway'] == 'steps' else 'F'; up = i in RAISED or t.get('bridge') not in (None, 'no')
        if up and i not in RAISED and not DECK.contains(p.interpolate(0.5, normalized=True)): fill('BR', '', p.buffer(CFG.get('bridgeWidth', 5) / 2, cap_style=2), ly='1')
        feat(k, '', p.coords, h=CFG.get('wide', 5) if t['highway'] in ('pedestrian', 'living_street') else '', ly='1' if up else '', shut=False)
for o, t, g in AREA:
    if o.startswith('relation/') and walk(t): fill('FA', '', g.intersection(OPEN))

# ---------- tracks, rails, walls
# a circuit mapped in pieces is written as one line when osm.json circuits lists its ways in riding order ("-" = against the way's direction)
JOINED = set()
def shorten(p, d):
    """Cut d metres off both ends: the middle line runs into a corner there."""
    l = LineString(p); return list(substring(l, d, l.length - d).coords) if d and l.length > 3 * d else p


def spine(i, tol=0.25):   # a track mapped as an area only (the outline of a car track): the line along its middle, from one short end to the other
    from shapely.geometry import MultiPoint
    from shapely.ops import voronoi_diagram
    import heapq
    a = ring_poly(line(i)); a = max(polys(a), key=lambda q: q.area); edge = [a.exterior.interpolate(d * 0.7) for d in range(int(a.exterior.length / 0.7))]; E = {}; R = lambda q: (round(q[0], 2), round(q[1], 2))
    for g in lines(voronoi_diagram(MultiPoint(edge), edges=True)):
        for u, v in zip(g.coords, g.coords[1:]):
            u, v = R(u), R(v)
            if u != v and a.contains(LineString([u, v])): E.setdefault(u, {})[v] = E.setdefault(v, {})[u] = math.dist(u, v) * (1 + 4 / max(.3, a.boundary.distance(Point(u))))
    def far(s):
        best, back, H = {s: 0}, {}, [(0, s)]
        while H:
            d, u = heapq.heappop(H)
            if d > best[u]: continue
            for v, w in E[u].items():
                if d + w < best.get(v, 1e9): best[v] = d + w; back[v] = u; heapq.heappush(H, (d + w, v))
        # length along the line decides which end is farthest, not the weight that keeps the line in the middle
        n = {s: 0}
        for v in sorted(best, key=best.get):
            if v != s: n[v] = n[back[v]] + math.dist(v, back[v])
        t = max(n, key=n.get); o = [t]
        while o[-1] != s: o.append(back[o[-1]])
        return o
    m = LineString(far(far(max(E, key=lambda u: a.boundary.distance(Point(u))))[0])); w = 2 * a.area / a.exterior.length
    # the last few metres of the middle line run into a corner: cut them and go straight on to the short end
    m = substring(m, w * .8, m.length - w * .8); q = list(m.coords)
    def out(u, v):
        d = math.dist(u, v); z = LineString([v, (v[0] + (v[0] - u[0]) / d * w * 2, v[1] + (v[1] - u[1]) / d * w * 2)]).intersection(a); z = min(lines(z), key=lambda l: l.distance(Point(v)), default=None)
        return z.coords[-1] if z is not None else v
    k = m.interpolate(min(3, m.length / 3)).coords[0]; e = m.interpolate(max(m.length - 3, m.length * 2 / 3)).coords[0]
    q = [out(k, q[0])] + q + [out(e, q[-1])]
    return [tuple(v) for v in LineString(q).simplify(tol).coords]
for c in CFG.get('circuits', []):
    if c.get('areas'):   # osm.json circuits `areas`: outlines in riding order; gaps between them (a bridge over the track, a building) are closed with a straight piece up to `join` metres
        parts = []; p = []
        for i in (a if isinstance(a, list) else a.strip('-') for a in c['areas']):   # a nearly square piece has no long way: its middle point is enough
            if isinstance(i, list): parts.append([tuple(i)]); continue
            r = list(ring_poly(line(i)).minimum_rotated_rectangle.exterior.coords); u, v = math.dist(r[0], r[1]), math.dist(r[1], r[2]); m = ring_poly(line(i)).centroid
            parts.append([(m.x, m.y)] if max(u, v) < 1.8 * min(u, v) and ring_poly(line(i)).area > .8 * u * v else shorten(spine(i), c.get('trim', 0)))
        for n, q in enumerate(parts):
            if not p and len(parts) > 1 and min(math.dist(q[0], v) for v in (parts[1][0], parts[1][-1])) < min(math.dist(q[-1], v) for v in (parts[1][0], parts[1][-1])): q = q[::-1]
            if p and math.dist(p[-1], q[-1]) < math.dist(p[-1], q[0]): q = q[::-1]
            if isinstance(c['areas'][n], str) and c['areas'][n].startswith('-'): q = q[::-1]   # entered at the end that is farther away (the track crosses itself there)
            gap = math.dist(p[-1], q[0]) if p else 0
            if gap > c.get('join', 0.5): raise SystemExit('circuit %s: area %s starts %.1f m from the last one' % (c['name'], c['areas'][n], gap))
            p += q
        if c.get('close'): p += ([tuple(q) for q in c['close']] if isinstance(c['close'], list) else []) + [p[0]]
        feat('C', c['name'], p, ly=c.get('layer', ''), shut=False); continue
    p = []
    for w in c['ways']:
        i = w.strip('-'); q = line(i)[::-1] if w.startswith('-') else line(i); JOINED.add(i); gap = math.dist(p[-1], q[0]) if p else 0
        if gap > c.get('join', 0.5): raise SystemExit('circuit %s: way %s starts %.1f m from the last one' % (c['name'], i, gap))
        p += q if gap > 0.5 else q[1:] if p else q
    if c.get('close'): p += ([tuple(q) for q in c['close']] if isinstance(c['close'], list) else []) + [p[0]]
    feat('C', c['name'], p, ly=c.get('layer', ''), shut=False)
# ways through walls and fences: mapped entrances on them (OSM entrance=*), guest walks that cross them, and osm.json openings [[x, y, radius], ...].
# A wall mapped straight over a lake or a ride's channel stands on nothing the map shows and would block the boats: only bridges keep their railings there.
GAPS = [Point(p).buffer(CFG.get('openingWidth', 4.6) / 2) for i, (p, t) in NODE.items() if t.get('entrance') and t['entrance'] not in ('no', 'emergency', 'service', 'staircase') and i not in CFG.get('closed', [])]
GAPS += [Point(x, y).buffer(r) for x, y, r in CFG.get('openings', [])]
PASS = [p.buffer(1.6, cap_style=2) for i, t, p in PATHS if i not in CFG.get('closed', []) and t.get('tunnel') in (None, 'no') and t.get('bridge') in (None, 'no')] if CFG.get('openings') is not None else []
OVER = unary_union([g for o, t, g in AREA if walk(t)] + [p.buffer(4) for i, t, p in PATHS] + [DECK])
GAPS = unary_union(GAPS + PASS + ([WATER.buffer(-0.8).difference(OVER)] if CFG.get('openings') is not None else []))
for i, (nd, t) in WAY.items():
    p = line(i)
    if len(p) < 2 or 'w' + i in SKIP: continue
    L = LineString(p)
    if i in JOINED: continue
    if t.get('roller_coaster') == 'track' and not L.intersects(CLIP): continue   # a ride of the park next door
    if t.get('roller_coaster') == 'track': feat('C', name(t), p, ly=t.get('layer', ''), shut=False); continue
    k = None
    if t.get('railway') in ('narrow_gauge', 'light_rail', 'monorail', 'funicular'): k = 'RL'
    elif t.get('highway') in ('track', 'raceway') and name(t, 'way/' + i) in CFG.get('rideTracks', []): k = 'DR'
    elif t.get('barrier') == 'retaining_wall': k = 'RW'
    elif t.get('barrier') == 'wall': k = 'WL'
    elif t.get('barrier') in ('fence', 'guard_rail', 'gard_rail'): k = 'FN'
    elif t.get('man_made') == 'pier': k = 'PR'
    if not k: continue
    for q in lines(L.intersection(L.buffer(1) if k == 'RL' and CFG.get('wholeRails') else FARM if k in ('RL', 'DR') else L.buffer(1) if i in CFG.get('wholeBarriers', []) else INSIDE if k == 'FN' else CLIP).difference(Polygon() if k in ('RL', 'DR') else SITE.buffer(-2)).difference(GAPS if k in ('RW', 'WL', 'FN') and CFG.get('openings') is not None else Polygon())):
        if q.length > 2: EXTRA.append('%s|%s||%s' % (k, CFG.get('railNames', {}).get(i) or name(t) if k in ('RL', 'DR') else '', ' '.join('%d,%d' % v if j == 0 else '%d,%d' % (v[0] - w[0], v[1] - w[1]) for j, (v, w) in enumerate(zip(ints(q.coords, False), [None] + ints(q.coords, False))))))
for o, t, g in AREA:
    if t.get('natural') == 'scrub' and g.intersects(INSIDE):
        for p in polys(g.intersection(CLIP)):
            q = ints(p.exterior.coords, True); EXTRA.append('SC|||' + pack(q + q[:1]))

# ---------- points
trees, lamps = [], []
for i, (p, t) in NODE.items():
    if not t or 'n' + i in SKIP: continue
    P = Point(p); n = name(t, 'node/' + i)
    if t.get('natural') == 'tree':
        if FARM.contains(P): trees.append(p)
        continue
    if not CLIP.contains(P) or SITE.contains(P): continue
    if t.get('highway') == 'street_lamp': lamps.append(p)
    elif t.get('amenity') in FOODA and n and n not in CFG.get('noLabel', []): spot('e', n, p)
    elif t.get('shop') and t['shop'] != 'photo' and n and n not in CFG.get('noLabel', []): spot('s', n, p)
    elif t.get('amenity') == 'toilets': spot('w', '', p)
    elif t.get('amenity') == 'fountain': spot('f', '', p)
    elif t.get('amenity') == 'parcel_locker' and n: spot('k', n, p)
    elif t.get('amenity') == 'clinic' and n: spot('h', n, p)
    elif t.get('tourism') == 'information' and t.get('information') == 'office' and n: spot('g', n, p)
    elif t.get('natural') == 'cave_entrance': EXTRA.append('CV|||%d,%d' % (round(p[0]), round(p[1])))
for k, l in PTS.items():
    for n, p in l:
        if n: OUT.append('.%s|%s|||%d,%d' % (k, n, round(p[0]), round(p[1])))
# a tree mapped out in open water (an old point, a floating planter) has no ground to stand on: left out
if not WATER.is_empty: trees = [p for p in trees if not WATER.buffer(-1).contains(Point(p))]
many = {'t': trees, 'l': [p for p in lamps if INSIDE.buffer(25).contains(Point(p))], 'w': [p for n, p in PTS.get('w', [])], 'f': [p for n, p in PTS.get('f', [])]}
# woodland fill: illustrative trees inside the mapped woods (OSM landuse=forest / natural=wood), on a staggered grid, kept clear of walks,
# water, roofs, tracks and surveyed trees. Dense beside the guests' walks, thinner and larger away from them (osm.json woods).
# woods.areas (OSM ids) plants these mapped gardens instead of all the woods; woods.clear = [x, y, r] spots kept open.
WD = CFG.get('woods')
if WD:
    import random
    from shapely import prepared
    rr = random.Random(11); W_ = unary_union([g.intersection(FARM) for o, t, g in AREA if (o in WD['areas'] if 'areas' in WD else PLANT.get(t.get('natural') or t.get('landuse')) == 'wood' and 'building' not in t and o not in GN)]).buffer(0)
    W_ = W_.difference(unary_union([Point(q[:2]).buffer(q[2]) for q in WD.get('clear', [])]))
    walks = unary_union([p for i, t, p in PATHS]); near = walks.buffer(WD.get('near', 38)); rails = [LineString(line(i)) for i, (nd, t) in WAY.items() if (t.get('railway') or name(t, 'way/' + i) in CFG.get('rideTracks', []) or t.get('roller_coaster') or t.get('highway') in ('service', 'unclassified', 'track')) and len(line(i)) > 1]
    solid = [g.buffer(1.6) for o, t, g in AREA if 'building' in t or t.get('area') == 'yes' or (t.get('natural') or t.get('landuse')) in ('meadow', 'sand', 'wetland')]
    ok = W_.difference(unary_union([walks.buffer(3.4), WATER.buffer(1.2), unary_union(rails).buffer(3.6)] + solid)); fine, wide = prepared.prep(ok.intersection(near)), prepared.prep(ok.buffer(-1).difference(near)); fill_ = []
    for test, st in ((fine, WD.get('step', 6)), (wide, WD.get('wideStep', 13))):
        x0, y0, x1, y1 = ok.bounds; j = 0; y = y0
        while y < y1:
            x = x0 + (st / 2 if j % 2 else 0)
            while x < x1:
                q = (x + rr.uniform(-.38, .38) * st, y + rr.uniform(-.38, .38) * st)
                if test.contains(Point(q)) and all(abs(a - q[0]) > 3 or abs(b - q[1]) > 3 for a, b in trees): fill_.append(q)
                x += st
            y += st * .87; j += 1
        many['y' if test is fine else 'z'] = fill_; fill_ = []
for k, l in many.items():
    if l: OUT.append('.%s*||||%s' % (k, ' '.join('%d,%d' % (round(a), round(b)) for a, b in l)))

# ---------- doors (entrance nodes; staff and service doors left out)
DOORS = []
for i, (p, t) in NODE.items():
    if t.get('entrance') and t['entrance'] not in ('service', 'staff', 'emergency') and t.get('access') not in ('private', 'no') and CLIP.contains(Point(p)):
        DOORS.append({'osm': 'node/' + i, 'x': round(p[0], 1), 'y': round(p[1], 1), 'kind': 'main' if t['entrance'] == 'main' else 'door', 'name': name(t)})

# ---------- parking and the way to the gate
PK = CFG.get('parking', {}); LOTN = PK.get('lots', {}); lots = []; PTXT = []
pj = {'_about': 'Parking detail from OpenStreetMap (© OpenStreetMap contributors, ODbL), made by tools/osm-extract/extract.py. Drawn as mapped; lane widths and building heights on the map are illustrative.', 'lots': [], 'roads': [], 'kerbs': [], 'grass': [], 'rows': [], 'lamps': [], 'buildings': [], 'points': [], 'walks': [], 'plazas': []}
for o, t, g in AREA:
    if t.get('amenity') != 'parking' or name(t, o) not in LOTN: continue
    c = LOTN[name(t, o)]; n = c.get('name', name(t, o))
    for p in polys(g):
        if p.area < 300: continue
        lots.append(p); s = p.simplify(0.5)
        PTXT.append('PK|%s|%s' % (n, ' '.join('%d,%d' % v for v in ints(s.exterior.coords, True))))
        if t.get('parking') == 'multi-storey': continue   # its openings are light wells, not lawns
        for h in s.interiors:
            if Polygon(h).area > 40: pj['grass'].append(r1(h.coords))
    lot = {'n': n, 'osm': o}
    if t.get('capacity', '').isdigit(): lot['capacity'] = int(t['capacity'])
    if t.get('access') in ('permit', 'private', 'customers'): lot['access'] = t['access']
    if t.get('parking') == 'multi-storey':   # a garage: how many levels, its exact outline and the light wells inside
        q = max(polys(g), key=lambda v: v.area).simplify(0.4); lot['levels'] = int(float(t.get('building:levels') or 1)); lot['p'] = r1(q.exterior.coords)
        lot['wells'] = [r1(h.coords) for h in q.interiors if Polygon(h).area > 40]
    lot.update(c.get('set', {})); pj['lots'].append(lot)
LOTS = unary_union(lots) if lots else Polygon(); NEAR = LOTS.buffer(60); ROADS = LOTS.buffer(PK.get('roadReach', 250))
for i, (nd, t) in WAY.items():
    p = line(i); hw = t.get('highway', '')
    if len(p) < 2 or not hw or 'w' + i in SKIP: continue
    L = LineString(p); mid = L.interpolate(0.5, normalized=True)
    if walk(t):
        if closed(i) and t.get('area') == 'yes': continue
        if LOTS.is_empty or L.distance(LOTS) >= PK.get('walkReach', 90): continue   # no lot (a park reached by bus): no way in from one
        # mostly outside the map's area: as mapped; otherwise only what the edge of that area cut off
        for q in [p] if L.intersection(CLIP).length < 0.4 * L.length else [list(v.coords) for v in lines(L.difference(CLIP)) if v.length > 1]:
            pj['walks'].append({'k': 'steps' if hw == 'steps' else 'moving' if t.get('conveying') not in (None, 'no') else 'wide' if hw == 'pedestrian' else 'foot', 'osm': 'way/' + i, 'p': r1(q)})
        continue
    if INSIDE.contains(mid) or t.get('access') in ('no',): continue
    bus = hw == 'busway' or t.get('service') == 'busway'
    if hw in ('service', 'secondary', 'unclassified', 'tertiary', 'busway', 'primary', 'secondary_link') and (bus or not t.get('access') == 'private') and L.distance(ROADS) == 0 or i in PK.get('roads', []):   # roads: way numbers kept too, so that no approach ends in the grass
        pj['roads'].append({'k': 'aisle' if t.get('service') == 'parking_aisle' else 'bus' if bus else 'lane' if hw == 'service' else 'road', 'osm': 'way/' + i, 'p': r1(p)})
for i, (nd, t) in WAY.items():
    p = line(i)
    if len(p) < 2 or 'w' + i in SKIP: continue
    m = LineString(p).interpolate(0.5, normalized=True)
    if t.get('barrier') == 'kerb' and NEAR.contains(m): pj['kerbs'].append(r1(p))
for o, t, g in AREA:
    if g.is_empty or CLIP.contains(g.representative_point()) or not NEAR.contains(g.representative_point()): continue
    if t.get('landuse') in ('grass', 'forest') or t.get('leisure') == 'garden':
        for p in polys(g):
            if p.area > 15: pj['grass'].append(r1(p.simplify(0.4).exterior.coords))
    elif 'building' in t and o not in {l['osm'] for l in pj['lots']}:
        for p in polys(g): pj['buildings'].append({'osm': o, 'k': 'roof' if o in PK.get('roofs', []) else t['building'], 'p': r1(p.exterior.coords)})
seen = [Point(p) for p in many['l']]
for p in [NODE[i][0] for i in NODE if NODE[i][1].get('highway') == 'street_lamp']:
    if NEAR.contains(Point(p)) and not INSIDE.buffer(25).contains(Point(p)): pj['lamps'].append(r1([p])[0])
for i, (p, t) in NODE.items():
    pt = None
    if t.get('highway') == 'bus_stop' and t.get('name', '').isdigit() and t.get('access') != 'private': pt = {'k': 'bay', 'n': t['name']}
    elif t.get('amenity') == 'taxi': pt = {'k': 'taxi', 'n': 'Taxi'}
    elif t.get('barrier') == 'toll_booth': pt = {'k': 'toll', 'n': 'Toll plaza'}
    if pt and 'n' + i not in SKIP and Point(p).distance(LOTS) < PK.get('pointReach', 400):
        if t.get('toward'): pt['toward'] = [name({'name': x}) for x in t['toward'].split(';')]
        if 'may be' in t.get('fixme', ''): pt['approx'] = True
        pt.update({'osm': 'node/' + i, 'xy': [round(p[0], 1), round(p[1], 1)]}); pj['points'].append(pt)
if PK.get('walk'):   # walkCut: [from, to], the part of that line between the spots nearest to these two points
    wk = [q for w in PK['walk'] for q in (line(w.strip('-'))[::-1] if w.startswith('-') else line(w))]
    if PK.get('walkCut'): L_ = LineString(wk); wk = list(substring(L_, *(L_.project(Point(q)) for q in PK['walkCut'])).coords)
    PTXT.append('WK|' + ' '.join('%d,%d' % v for v in ints(wk, False)))

# ---------- the ground round the hotels (osm.json grounds), as short strings of decimetre steps
if not GROUNDS.is_empty:
    def steps(p):
        q = [(round(a * 10), round(b * 10)) for a, b in p]; return ' '.join('%d,%d' % (v if i == 0 else (v[0] - q[i - 1][0], v[1] - q[i - 1][1])) for i, v in enumerate(q) if i == 0 or v != q[i - 1])
    def areas(g, small, simp):   # one outline each, holes joined on by a slit
        return [steps(keyhole(s)) for p in polys(g) if p.area >= small for s in polys(p.simplify(simp)) if s.area >= small]
    def tidy(rows, near):
        """osm.json grounds.trim: roads and walks that the edge of the drawn area cuts off go back to their last junction, and what then leads to no
        building or parking lot is left out. The kinds of road in `trim` stay and fade out instead: rows of [width, points, 0 or 1 = start fades, 2 = end, 3 = both]."""
        key = lambda p: (round(p[0], 1), round(p[1], 1)); at, seg = {}, {}
        for r, (w, q, main) in enumerate(rows):
            for k in range(len(q) - 1):
                if key(q[k]) != key(q[k + 1]): seg[r, k] = (key(q[k]), key(q[k + 1]))
        for e, ab in seg.items():
            for a in ab: at.setdefault(a, set()).add(e)
        todo = [a for a in at if GROUNDS.exterior.distance(Point(a)) < .2] if GROUNDS.geom_type == 'Polygon' else [a for a in at if GROUNDS.boundary.distance(Point(a)) < .2]; soft = set()
        while todo:
            a = todo.pop()
            if len(at[a]) != 1: continue
            e = next(iter(at[a]))
            if rows[e[0]][2]: soft.add(a); continue
            b = seg[e][0] if seg[e][1] == a else seg[e][1]; at[a].discard(e); at[b].discard(e); del seg[e]; todo.append(b)
        seen = set()
        for e in list(seg):
            if e in seen: continue
            comp, go = set(), [e]
            while go:
                f = go.pop()
                if f not in comp: comp.add(f); go += [h for a in seg[f] for h in at[a] if h not in comp]
            seen |= comp; g = unary_union([LineString(seg[f]) for f in comp])
            if not any(rows[f[0]][2] for f in comp) and (g.length < 20 or not g.intersects(near)):
                for f in comp: del seg[f]
        out = []
        for r, (w, q, main) in enumerate(rows):
            run = []
            for k in range(len(q)):
                run.append(q[k])
                if (r, k) not in seg and not (k + 1 < len(q) and key(q[k]) == key(q[k + 1])):
                    if len(run) > 1: out.append([w, run, (key(run[0]) in soft) + 2 * (key(run[-1]) in soft)])
                    run = []
        return out
    tone = lambda t: 'sand' if t == 'sand' else 'wood' if t in ('wood', 'marsh') else 'lawn'
    lot, square, pool, huts, sheds = [], [], [], [], []
    for o, t, g in AREA:
        if not g.intersects(GROUNDS): continue
        if t.get('building') not in (None, 'no'):   # cabins and small hotel buildings that are too small for the model
            if 25 < g.area < CFG.get('sceneryKeep', 60) and not CLIP.contains(g.representative_point()) and 'w' + o.split('/')[-1] not in SKIP: (sheds if t['building'] == 'roof' else huts).append(max(polys(g), key=lambda p: p.area).simplify(.3))
            continue
        if t.get('amenity') == 'parking' and t.get('parking') in (None, 'surface') and name(t, o) not in LOTN: lot.append(g)
        elif t.get('leisure') in ('pitch',): lot.append(g)
        elif (walk(t) or t.get('highway') == 'service') and (t.get('area') == 'yes' or o.startswith('relation/')): square.append(g)
        elif t.get('leisure') == 'swimming_pool': pool.append(g)
    cut = lambda l: unary_union(l).intersection(GROUNDS) if l else Polygon()
    pool = cut(pool).difference(CLIP); square = cut(square).difference(unary_union([CLIP, pool])); lot = cut(lot).difference(unary_union([CLIP, square])); hard = unary_union([WATER, pool, square, lot]); seen = Polygon(); green = {}
    for k in ('sand', 'lawn', 'wood'):
        g = cut([p for n, p in GREEN if tone(n) == k]).difference(unary_union([hard, seen])); seen = unary_union([seen, g]); green[k] = areas(g, 60, 1.0)
    drawn = {r['osm'] for r in pj['roads']} | {w['osm'] for w in pj['walks']}; WIDE = {'motorway': 8, 'trunk': 8, 'primary': 8, 'secondary': 8, 'tertiary': 7.5, 'unclassified': 7, 'residential': 7, 'busway': 7, 'service': 6}
    wide = lambda t: 5.6 if t.get('service') == 'parking_aisle' else 4.5 if t.get('service') == 'driveway' else float(t['lanes']) * 3.6 if t.get('lanes', '').isdigit() else WIDE.get(t['highway'].replace('_link', ''), 0)
    roads, paths = [], []; TRIM = CFG['grounds'].get('trim'); cars, feet = [], []
    for i, (nd, t) in WAY.items():
        if 'highway' not in t or 'way/' + i in drawn or 'w' + i in SKIP or len(line(i)) < 2 or t.get('tunnel') not in (None, 'no') or t.get('indoor') == 'yes' or t.get('area') == 'yes': continue
        L = LineString(line(i)).intersection(GROUNDS)
        if TRIM:
            car = t['highway'] in WIDE or t['highway'].endswith('_link')
            if not car and (t['highway'] not in ('footway', 'pedestrian', 'path', 'steps', 'living_street', 'cycleway') or i in KEEP or not walk(t) or any(PATHS[j][0] == i for g in groups if g is groups[0] or ISL & {PATHS[k][0] for k in g} for j in g)): continue
            out = INSIDE.buffer(2) if car or t.get('footway') in ('sidewalk', 'crossing') else CLIP; w = wide(t) if car else 4 if t['highway'] in ('pedestrian', 'living_street') else 2.4
            (cars if car else feet).extend([w, list(q.coords), t['highway'] in TRIM] for q in lines(L.difference(out)) if q.length > .1); continue
        if t['highway'] in WIDE or t['highway'].endswith('_link'): L = L.difference(INSIDE.buffer(2)); roads += [[wide(t), steps(q.simplify(.3).coords)] for q in lines(L) if q.length > 3]; continue
        if t['highway'] not in ('footway', 'pedestrian', 'path', 'steps', 'living_street', 'cycleway') or i in KEEP or not walk(t) or any(PATHS[j][0] == i for g in groups if g is groups[0] or ISL & {PATHS[k][0] for k in g} for j in g): continue
        paths += [[4 if t['highway'] in ('pedestrian', 'living_street') else 2.4, steps(q.simplify(.25).coords)] for q in lines(L.difference(INSIDE.buffer(2) if t.get('footway') in ('sidewalk', 'crossing') else CLIP)) if q.length > 2]
    if TRIM:
        near = unary_union([g for o, t, g in AREA if t.get('building') not in (None, 'no') and g.area >= 60 and GROUNDS.contains(g.representative_point())] + [lot]).buffer(25)
        roads = [[w, steps(LineString(q).simplify(.3).coords)] + ([f] if f else []) for w, q, f in tidy(cars, near)]; paths = [[w, steps(LineString(q).simplify(.25).coords)] for w, q, f in tidy(feet, near)]
    roads = [r for r in roads if ' ' in r[1]]; paths = [r for r in paths if ' ' in r[1]]   # a piece that only touches the edge of the box is one point
    gj = {'_about': 'The ground round the hotels, from OpenStreetMap (© OpenStreetMap contributors, ODbL), made by tools/osm-extract/extract.py. Drawn by the app, never routed. Each line is a first point and steps, in decimetres; roads and walks start with their width in metres (an estimate where no lane count is mapped).', **green, 'pool': areas(pool, 8, .3), 'lot': areas(lot, 40, .5), 'square': areas(square, 8, .4), 'roads': roads, 'walks': paths, 'huts': [steps(p.exterior.coords[:-1]) for p in huts], 'sheds': [steps(p.exterior.coords[:-1]) for p in sheds], 'styles': CFG['grounds'].get('styles', [])}
    json.dump(gj, open(os.path.join(PARK, 'grounds.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); print('grounds', {k: len(v) for k, v in gj.items() if k[0] != '_'}, os.path.getsize(os.path.join(PARK, 'grounds.json')))

def dump(fn, o, **k): json.dump(o, open(os.path.join(PARK, fn), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'), **k)
def text(fn, l): open(os.path.join(PARK, fn), 'w', encoding='utf-8').write('\n'.join(l))
order = ['LAND', 'W', 'G', 'K', 'P', 'FA', 'BR', 'F', 'ST', 'C', 'R', 'B']
text('map.txt', sorted([l for l in OUT if l[0] != '.'], key=lambda l: order.index(l.split('|')[0])) + [l for l in OUT if l[0] == '.'])
text('extra.txt', EXTRA); text('parking.txt', PTXT); dump('parking.json', pj)
dump('footprints.json', {'_about': "Exact building outlines from OpenStreetMap (© OpenStreetMap contributors, ODbL) in map metres, made by tools/osm-extract/extract.py. Each is matched to a map.txt building by its first point.", 'buildings': FOOT})
dump('doors.json', {'_about': 'Entrances mapped in OpenStreetMap. © OpenStreetMap contributors, ODbL.', 'doors': DOORS})
named = sorted({(name(t, o), o, round(g.centroid.x), round(g.centroid.y)) for o, t, g in AREA if name(t, o) and CLIP.intersects(g) and g.area < 2e5} | {(name(t, 'node/' + i), 'node/' + i, round(p[0]), round(p[1])) for i, (p, t) in NODE.items() if name(t) and CLIP.contains(Point(p))})
dump('osm-out.json', {'boundary': r1(polys(geom(CFG['boundary']))[0].simplify(0.5).exterior.coords), 'named': named})
from collections import Counter
print(Counter(l.split('|')[0] for l in OUT)); print(Counter(l.split('|')[0] for l in EXTRA)); print({k: len(v) for k, v in many.items()}, 'doors', len(DOORS)); print({k: len(v) for k, v in pj.items() if isinstance(v, list)})
print('bytes', {f: os.path.getsize(os.path.join(PARK, f)) for f in ('map.txt', 'extra.txt', 'parking.json', 'footprints.json')})
