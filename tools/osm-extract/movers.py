"""Fills the lines of a park's moving vehicles (parks/<park>/movers.json) from OpenStreetMap downloads.
Each mover lists its OSM ways (`osm`); this joins them end to end, in map metres, and writes `line`. Vehicles never leave the mapped line.
Optional for a line that is used both ways (a cable car, a ferry): `clip` [x0, y0, x1, y1] keeps the part inside the map,
`pair` metres = how far each direction runs beside the mapped line; the result is one loop, out on one side and back on the other.
`ordered`: take the ways in the order they are listed (a minus sign = against the mapped direction, a closed way is entered at its nearest
point), for a car that goes back over the same track. `cut`: two points, keeps the part of a closed line between them. `offset`: metres beside the mapped line (the second slip of a ferry dock). `close`: join the two ends where the line leaves the map (hide the jump with a wide `fade`).
Usage: python3 movers.py <park-id> <file.osm> [more.osm ...]     © OpenStreetMap contributors, ODbL."""
import json, math, os, sys, xml.etree.ElementTree as ET
from shapely.geometry import LineString, Point, box
from shapely.ops import substring
HERE = os.path.dirname(os.path.abspath(__file__)); PARK = os.path.join(HERE, '..', '..', 'parks', sys.argv[1])
G = json.load(open(os.path.join(PARK, 'osm.json'), encoding='utf-8'))['geo']; KX = math.cos(G['lat'] * math.pi / 180) * 111320; KY = 110574
N, W = {}, {}
for f in sys.argv[2:]:
    for e in ET.parse(f).getroot():
        if e.tag == 'node': N[e.get('id')] = (round((float(e.get('lon')) - G['lon']) * KX - G['x0'], 1), round((G['lat'] - float(e.get('lat'))) * KY - G['y0'], 1))
        elif e.tag == 'way' and (e.get('id') not in W): W[e.get('id')] = [q.get('ref') for q in e.findall('nd')]
P = os.path.join(PARK, 'movers.json'); M = json.load(open(P, encoding='utf-8'))
for m in M['movers']:
    parts = [[N[r] for r in W[str(abs(w))]][::1 if w > 0 else -1] for w in m['osm']]; line = parts.pop(0); gaps = []
    while parts and m.get('ordered'):
        q = parts.pop(0)
        if q[0] == q[-1]: k = min(range(len(q) - 1), key=lambda k: math.dist(line[-1], q[k])); q = q[k:-1] + q[:k + 1]
        gaps.append(round(math.dist(line[-1], q[0]), 1)); line += q[1:] if gaps[-1] < .5 else q
    while parts:   # the next way is the one that starts nearest to where the line ends (one-way ways keep their direction)
        i = min(range(len(parts)), key=lambda i: math.dist(line[-1], parts[i][0])); q = parts.pop(i); gaps.append(round(math.dist(line[-1], q[0]), 1)); line += q[1:] if gaps[-1] < .5 else q
    if m.get('cut'):   # the part of a closed line from one point to the other, in the line's direction
        if line[0] == line[-1]: line = line[:-1]
        g = LineString(line + line[:1]); a, b = (g.project(Point(q)) for q in m['cut']); g2 = LineString(line + line + line[:1]); b += g.length if b < a else 0
        line = [(round(x, 1), round(y, 1)) for x, y in substring(g2, a, b).coords]
    if m.get('clip'):
        cut = LineString(line).intersection(box(*m['clip'])); cut = max(getattr(cut, 'geoms', [cut]), key=lambda g: g.length); line = [(round(x, 1), round(y, 1)) for x, y in cut.coords]
    if m.get('offset'): line = [(round(x, 1), round(y, 1)) for x, y in LineString(line).offset_curve(m['offset']).coords]
    if m.get('pair'):   # out on the right, back on the left
        out, back = LineString(line).offset_curve(-m['pair']), LineString(line).offset_curve(m['pair'])
        line = [(round(x, 1), round(y, 1)) for x, y in list(out.coords) + list(back.coords)[::-1]]
    m['loop'] = not m.get('shuttle') and math.dist(line[0], line[-1]) < 40 or bool(m.get('close'))
    if math.dist(line[0], line[-1]) < .5: line.pop()
    m['line'] = [list(p) for p in line]
    print(m['id'], len(line), 'points', round(sum(math.dist(a, b) for a, b in zip(line, line[1:]))), 'm, gaps', gaps, 'loop', m['loop'])
    if max(gaps + [0]) > 12: raise SystemExit('ways do not join')
s = json.dumps(M, ensure_ascii=False, indent=1)
import re
s = re.sub(r'\[\s+([^\[\]{}]*?)\s+\]', lambda k: '[' + re.sub(r'\s+', ' ', k[1]) + ']', s)   # short lists on one line
open(P, 'w', encoding='utf-8').write(s + '\n')
