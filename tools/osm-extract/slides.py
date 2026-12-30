#!/usr/bin/env python3
"""Fill the surveyed lines of a park's water slides (parks/<park>/slides.json).

  python3 -I tools/osm-extract/slides.py <park-id> area.osm [area2.osm ...]

Every track lists its OpenStreetMap ways (attraction=water_slide) in `osm`, from the top of the slide to its end; "-<id>" = that way
runs the other way round. The tool joins them, writes `line` in map metres with one decimal (slides bend too tightly for the whole
metres of map.txt) and lists in `tunnels` which metres the survey tags as tunnel. Heights, colours and shapes in the file are not
touched. A track without `open` is a circuit. © OpenStreetMap contributors, ODbL.
"""
import json, math, os, sys
import xml.etree.ElementTree as ET
pack = os.path.join('parks', sys.argv[1]); fn = os.path.join(pack, 'slides.json')
G = json.load(open(os.path.join(pack, 'osm.json'), encoding='utf-8'))['geo']; KX = math.cos(G['lat'] * math.pi / 180) * 111320
N, W = {}, {}
for f in sys.argv[2:]:
    for e in ET.parse(f).getroot():
        if e.tag == 'node': N[e.get('id')] = ((float(e.get('lon')) - G['lon']) * KX - G['x0'], (G['lat'] - float(e.get('lat'))) * 110574 - G['y0'])
        elif e.tag == 'way': W[e.get('id')] = ([x.get('ref') for x in e.findall('nd')], {x.get('k'): x.get('v') for x in e.findall('tag')})
D = json.load(open(fn, encoding='utf-8'))
for s in D['slides']:
    for t in s['tracks']:
        line, at, tun = [], 0.0, []
        for w in t['osm']:
            ids, tags = W[w.strip('-')]; p = [N[i] for i in (ids[::-1] if w[0] == '-' else ids)]
            if line and math.dist(line[-1], p[0]) > .5: raise SystemExit('%s: way %s starts %.1f m from the last one' % (s['ride'], w, math.dist(line[-1], p[0])))
            l = sum(math.dist(a, b) for a, b in zip(p, p[1:]))
            if tags.get('tunnel') not in (None, 'no'):
                if tun and abs(tun[-1][1] - at) < .2: tun[-1][1] = at + l
                else: tun.append([at, at + l])
            at += l; line += p[1:] if line else p
        t['line'] = [[round(x, 1), round(y, 1)] for x, y in line]
        t.pop('tunnels', 0)
        if tun: t['tunnels'] = [[round(a, 1), round(b, 1)] for a, b in tun]
        print('%-12s %4.0f m  tunnels %s' % (s['ride'], at, t.get('tunnels', '-')))
json.dump(D, open(fn, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
