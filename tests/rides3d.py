# Checks that the rides, spinning rides and stops of a park pack fit its built 3D model (faults found in Magic Kingdom, December 2026):
# - a coaster or flume track that shows doesn't run through a roof, a canopy, rock or a set piece, and nothing cuts into the room a train needs
#   (0.9 m to either side, 1.6 m up); going into a building is fine, brushing its roof isn't;
# - a roof that the pack puts over a ride (`canopy.over`) is above its track everywhere;
# - a spinning ride stands in the middle of the round outline it is mapped with;
# - a stop (where the walk ends and the pin stands) isn't inside a building.
# Usage: python3 tests/rides3d.py [parks/<park-id> ...]   (needs node, numpy and shapely; run from the repo root, after ./build.sh model)
import glob, json, math, os, subprocess, sys
import numpy as np, shapely
from shapely.geometry import Point, Polygon
from shapely.strtree import STRtree
sys.path[:0] = ['src', 'tests']; from load import load, source; from clean3d import mesh
JS = """const T=require('./src/core/track.js'),q=JSON.parse(require('fs').readFileSync(0));console.log(JSON.stringify(q.map(({line,track})=>{const l=T.layout(line,track.z,track.roll,4,track);
return (T.showing(l,track.inside)||[[{d:0},{d:l.L}]]).map(r=>{const a=r[0].d,b=r[r.length-1].d,n=Math.round(b-a);return [...Array(n+1).keys()].map(k=>T.pointAt(l,a+(b-a)*k/n)).map(p=>[p.x,p.y,p.z,...p.side,...p.up])})})))"""

def cuts(T, N, tree, a, b):   # triangles that the short line a-b (model frame) goes through
    c = tree.query(shapely.linestrings([[a[0], a[2]], [b[0], b[2]]])); d = b - a; V = T[c, 0]; e1, e2 = T[c, 1] - V, T[c, 2] - V; P = np.cross(d, e2); det = (e1 * P).sum(1); ok = np.abs(det) > 1e-9
    iv = np.where(ok, 1 / np.where(ok, det, 1), 0); s = a - V; u = (s * P).sum(1) * iv; Q = np.cross(s, e1); v = (Q * d).sum(1) * iv; t = (e2 * Q).sum(1) * iv
    return c[ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)]

def check(park):
    pid = os.path.basename(os.path.normpath(park)); J = lambda f: json.load(open(os.path.join(park, f), encoding='utf-8')) if os.path.exists(os.path.join(park, f)) else {}
    F, _ = load(source(park, 'data.txt')); X0, Y0 = J('model.json').get('origin', [520, 500]); fails = []; B = [(b.get('name') or b['first'], Polygon(b['ring'], b.get('holes', [])).buffer(0)) for b in J('footprints.json')['buildings']]
    lines = {tuple(f['p'][0]): f['p'] for f in F if f['k'] == 'C'}; Q = [(c['ride'], t, lines.get(tuple(t['first']))) for c in J('park.json').get('coasters', []) for t in c['tracks']]
    fails += [f'{r}: no mapped track starts at {t["first"]}' for r, t, l in Q if not l]; Q = [q for q in Q if q[2]]; runs = 0
    if Q:
        T, _, O, N, _, names, nodes = mesh('park.json' if pid == 'epic-universe' else pid + '.json'); own = {n['name'] for n in nodes if n.get('extras', {}).get('bid') is not None}; wall = np.array([names[o][0] in own for o in O]) & (np.abs(N[:, 1]) < .35)
        spin = np.array([names[o][0].startswith('R_spin') for o in O]); T, N, O = T[~wall & ~spin], N[~wall & ~spin], O[~wall & ~spin]
        lo, hi = T.min(1), T.max(1); tree = STRtree(shapely.box(lo[:, 0], lo[:, 2], hi[:, 0], hi[:, 2])); over = {k: v['canopy']['over'] for k, v in J('model.json').get('special', {}).items() if (v.get('canopy') or {}).get('over')}; roofs = [(over[k], Polygon(f['p']).buffer(0)) for f in F if f['k'] == 'R' and len(f['p']) > 3 for k in [f['n'] or '@%d,%d' % tuple(f['p'][0])] if k in over]
        for (ride, t, _), R in zip(Q, json.loads(subprocess.run(['node', '-e', JS], input=json.dumps([dict(line=l, track=t) for _, t, l in Q]), capture_output=True, text=True, check=True).stdout)):
            half = max(.9, t.get('deck', 0) / 2); bad = {}
            M = lambda q, s, u: np.array([q[0] - X0 + q[3] * s + q[6] * u, q[2] + q[5] * s + q[8] * u, q[1] - Y0 + q[4] * s + q[7] * u])
            def under(q): m = M(q, 0, .5); return {names[O[k]][0] for k in cuts(T, N, tree, m, m + np.array([0, 60, 0]))} & own
            for r in R:
                P = np.array(r); runs += 1
                for i in range(len(P) - 1):
                    if t.get('inside') and min(i, len(P) - 2 - i) < 2: continue   # the frame of a tunnel mouth
                    p, q = P[i], P[i + 1]; hit = set()
                    for a, b in ((M(p, -half, .9), M(p, half, .9)), (M(p, 0, .3), M(p, 0, 1.6)), (M(p, 0, .9), M(q, 0, .9)), (M(p, -half, .7), M(q, -half, .7)), (M(p, half, .7), M(q, half, .7))): hit |= {names[O[k]][0] for k in cuts(T, N, tree, a, b)}
                    for h in hit:
                        if h in own and any(h in under(P[k]) for k in range(max(0, i - 24), min(len(P), i + 25), 4)): continue   # the way into the building through its roof or rock
                        bad.setdefault(h, []).append((round(p[0]), round(p[1]), round(float(p[2]), 1)))
                    if any(w == ride and g.contains(Point(p[0], p[1])) for w, g in roofs):   # a roof the pack puts `over` this ride
                        m = M(p, 0, .3); c = cuts(T, N, tree, m, m + np.array([0, 60, 0]))
                        if not len(c): bad.setdefault('over', []).append((round(p[0]), round(p[1]), round(float(p[2]), 1)))
            fails += [f'{ride}: {len(v)} m of track run into {k}, for example at x, y, height {v[len(v) // 2]}' if k != 'over' else f'{ride}: {len(v)} m of track on top of the roof that belongs over it, for example at {v[len(v) // 2]}' for k, v in bad.items() if len(v) > 1]
    outl = [g for _, g in B] + [Polygon(f['p']).buffer(0) for f in F if f['k'] in 'RW' and len(f['p']) > 3]
    for s in J('props.json').get('spinRides', []) if J('props.json') else []:
        for x, y, *_ in s['spots']:
            near = []
            for g in outl:
                d = g.centroid.distance(Point(x, y)); w = g.minimum_rotated_rectangle.exterior.length / 4
                if g.area < 900 and d < w * .35 and g.convex_hull.area < 1.35 * w * w: near.append((d, g.centroid))
            if near and min(q[0] for q in near) > .3: d, c = min(near, key=lambda q: q[0]); fails.append(f'{s["id"]} at {x}, {y} stands {d:.1f} m off the middle of its outline ({c.x:.2f}, {c.y:.2f})')
    for s in J('stops.json') or []:
        for n, g in B:
            if g.contains(Point(s['xy'])) and g.boundary.distance(Point(s['xy'])) > .3: fails.append(f'stop {s["id"]} at {s["xy"]} is inside the building {n}')
    print(f'{park}: {runs} stretches of track, {"fails: " + str(len(fails)) if fails else "ok"}'); [print('  -', q) for q in fails]; return not fails

if __name__ == '__main__':
    P = sys.argv[1:] or sorted(d for d in glob.glob('parks/*') if os.path.exists(os.path.join(d, 'footprints.json')))
    sys.exit(0 if all([check(p) for p in P]) else 1)
