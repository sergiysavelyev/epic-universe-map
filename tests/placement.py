# Checks that the raised shapes a park pack adds to its buildings (props.json) line up with the mapped walls:
# - a block or roof that belongs to a building stays on the outline: past 1.3 m of eaves, at most 13 % of it may stick out (corner towers);
# - it runs parallel to a wall of that building, within 4 degrees;
# - pieces of two different props don't run into each other;
# - vehicles that hang from a rope (movers.json `heights` with `pair`) have that rope and its towers in the model.
# - a door and a window of one front don't run into each other.
# Blocks made with the model option `masses` can't leave their outline: src/blender/gen.py stops the build.
# Usage: python3 tests/placement.py [parks/<park-id> ...]   (needs shapely; run from the repo root)
import json, math, os, sys
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

def world(p, x, y):   # from the frame of a piece (x to the right as you face it, y into the building) to the map, like facing() in gen.py
    fx, fy = p.get('face', [0, 1]); fy = -fy; k = math.hypot(fx, fy); fx /= k; fy /= k
    return (p['at'][0] - fy * x - fx * y, p['at'][1] - (fx * x - fy * y))
def rect(x, y, w, d, t=0): return [(x + math.cos(t) * u - math.sin(t) * v, y + math.sin(t) * u + math.cos(t) * v) for u, v in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]
def blocks(parts):   # (outline in the piece's frame, bottom, top) of its boxes and hipped roofs
    out = []
    for k, *a in parts:
        if k == 'box': out.append((rect(*a[:4], math.radians(a[7]) if len(a) > 7 else 0), a[4], a[5]))
        elif k == 'hips': w = max(a[2], key=lambda v: v[0] * v[1]); z = [v[2] for v in a[2]]; out.append((rect(a[0], a[1], w[0], w[1]), min(z), max(z)))
        elif k == 'mirror': b = blocks(a[0]); out += b + [([(-x, y) for x, y in r], z0, z1) for r, z0, z1 in b]
        elif k == 'copies': out += [([(x + d[0], y + d[1]) for x, y in r], z0 + d[2], z1 + d[2]) for d in a[0] for r, z0, z1 in blocks(a[1])]
    return out
def openings(parts, dx=0, dz=0, sx=1):   # (kind, x0, x1, bottom, top, y) of its doors and windows, with their frames
    out = []
    for k, *a in parts:
        if k == 'door': w = a[2] / 2 + .45; z = dz + (a[6] if len(a) > 6 else 0); out.append((k, dx + sx * a[0] - w, dx + sx * a[0] + w, z, z + a[3] + .45, a[1]))
        elif k == 'windows':
            x0, x1, y, n, zs, w, h = a[:7]; c = [dx + sx * (x0 + (x1 - x0) * (i + .5) / n) for i in range(n)]
            out += [(k, x - w / 2 - .22, x + w / 2 + .22, dz + z - .2, dz + z + h + .22, y) for z in zs for x in c]
        elif k == 'mirror': out += openings(a[0], dx, dz, sx) + openings(a[0], dx, dz, -sx)
        elif k == 'copies': out += [q for d in a[0] for q in openings(a[1], dx + sx * d[0], dz + d[2], sx)]
    return out
def angle(a, b): return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 90

def check(park):
    fails = []; J = lambda f: json.load(open(os.path.join(park, f), encoding='utf-8'))
    foot = [Polygon(b['ring'], b.get('holes', [])).buffer(0) for b in J('footprints.json')['buildings']]; near = unary_union(foot).buffer(1.3); on = unary_union(foot); seen = []
    for p in J('props.json')['props']:
        o = openings(p['parts'])
        for d in o:
            for w in o:
                if d[0] == 'door' and w[0] == 'windows' and abs(d[5] - w[5]) < .6 and min(d[2], w[2]) - max(d[1], w[1]) > .05 and min(d[4], w[4]) - max(d[3], w[3]) > .05: fails.append('%s: a door and a window overlap' % p['id'])
        for r, z0, z1 in blocks(p['parts']):
            g = Polygon([world(p, *q) for q in r])
            if g.area < 20 or z1 < 4.5 or g.intersection(on).area < .3 * g.area: continue   # small parts, and pieces that stand free
            seen.append((p['id'], g, z0, z1)); out = g.difference(near).area
            if out > .13 * g.area: fails.append('%s: %.0f of %.0f m2 outside its building' % (p['id'], out, g.area))
            c = list(max(foot, key=lambda q: q.intersection(g).area).exterior.coords); q = list(g.exterior.coords); an = angle(q[0], q[1])
            off = min((min(abs(an - t), 90 - abs(an - t)) for t in (angle(a, b) for a, b in zip(c, c[1:]) if math.dist(a, b) > 4)), default=0)
            if off > 4: fails.append('%s: %.0f degrees off every wall' % (p['id'], off))
    for i, (a, g, z0, z1) in enumerate(seen):
        for b, h, y0, y1 in seen[:i]:
            if a != b and min(z1, y1) - max(z0, y0) > .5 and g.intersection(h).area > 1.5: fails.append('%s and %s overlap by %.0f m2' % (a, b, g.intersection(h).area))
    if os.path.exists(os.path.join(park, 'movers.json')):
        M = J('movers.json'); hung = [m for m in M['movers'] if m.get('pair') and m.get('heights')]; ropes = {c['mover']: c for c in M.get('cables', [])}
        if hung and not ropes: fails.append('cabins without a rope')
        for m in hung:
            c = next((c for k, c in ropes.items() if next(q for q in M['movers'] if q['id'] == k)['line'] == m['line']), None)
            if not c: fails.append(m['id'] + ': no rope on its line'); continue
            if m['heights'] != next(q for q in M['movers'] if q['id'] == c['mover'])['heights']: fails.append(m['id'] + ': runs at other heights than its rope')
            line = LineString(m['line'])
            for t in c['towers']:
                if abs(line.distance(Point(t)) - m['pair']) > 1: fails.append('tower at %s is not between the two ropes' % t)
        if ropes and '"R_cable"' not in open(os.path.basename(os.path.normpath(park)) + '.json').read(): fails.append('the model has no rope: run ./build.sh model')
    return fails, len(seen)
bad = 0
for park in sys.argv[1:] or ['parks/epcot']:
    f, n = check(park); f = sorted(set(f)); bad += len(f); print(park, n, 'blocks and roofs checked,', len(f), 'problems'); [print('  ' + q) for q in f]
print('OK' if not bad else 'FAILED'); sys.exit(bool(bad))
