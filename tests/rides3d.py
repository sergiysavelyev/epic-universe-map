# Checks that the rides, spinning rides and stops of a park pack fit its built 3D model (faults found in Magic Kingdom, December 2026):
# - a coaster or flume track that shows doesn't run through a roof, a canopy, rock or a set piece, and nothing cuts into the room a train needs
#   (0.9 m to either side, 1.6 m up); going into a building is fine, brushing its roof isn't;
# - a roof that the pack puts over a ride (`canopy.over`) is above its track everywhere;
# - a spinning ride stands in the middle of the round outline it is mapped with;
# - a moving vehicle on a track (train, monorail, truck) has room along its whole line: no wall, roof or canopy cuts into it, so a station has
#   openings where its trains go through and a closed building a tunnel mouth (model.json mouths) (Magic Kingdom's monorail station was a closed box, December 2026);
# - a stop (where the walk ends and the pin stands) isn't inside a building, on a lawn or a flower bed, or closed off from the walkways by a fence;
# - a track is only left out (`inside`) where something covers it: a roof, rock, a tube or a bridge, else the rails end in the air
#   (Islands of Adventure, December 2026);
# - a track that ends in rock (`mountain`) has a tunnel mouth there (`frames`), and nothing cuts through the ropes of a spinning ride: a roof mapped over
#   the Golden Zephyr hid its rockets (Disneyland and California Adventure, December 2026);
# - a track that goes into a building reaches its wall, and a side track meets the track it branches off from.
# Usage: python3 tests/rides3d.py [parks/<park-id> ...]   (needs node, numpy and shapely; run from the repo root, after ./build.sh model)
import glob, json, math, os, subprocess, sys
import numpy as np, shapely
from shapely.geometry import LineString, Point, Polygon
from shapely.strtree import STRtree
sys.path[:0] = ['src', 'tests']; from load import load, source, rides; from clean3d import mesh, lifted, ground
JS = """const T=require('./src/core/track.js'),q=JSON.parse(require('fs').readFileSync(0));console.log(JSON.stringify(q.map(({line,track})=>{const l=T.layout(line,track.z,track.roll,track.step||4,track);
return (T.showing(l,track.inside)||[[{d:0},{d:l.L}]]).map(r=>{const a=r[0].d,b=r[r.length-1].d,n=Math.round(b-a);return [...Array(n+1).keys()].map(k=>T.pointAt(l,a+(b-a)*k/n)).map(p=>[p.x,p.y,p.z,...p.side,...p.up])})})))"""

HJS = """const T=require('./src/core/track.js'),q=JSON.parse(require('fs').readFileSync(0));console.log(JSON.stringify(q.map(({line,track})=>{const l=T.layout(line,track.z,track.roll,track.step||4,track);
return [...Array(Math.floor(l.L)).keys()].filter(d=>(track.inside||[]).some(([a,b])=>a<=b?d>a+1&&d<b-1:d>a+1||d<b-1)).map(d=>{const p=T.pointAt(l,d);return [d,p.x,p.y,p.z]})})))"""

EJS = """const T=require('./src/core/track.js'),q=JSON.parse(require('fs').readFileSync(0));console.log(JSON.stringify(q.map(({line,track})=>{const l=T.layout(line,track.z,track.roll,track.step||4,track);
return (T.showing(l,track.inside)||(track.open?[l.pts]:[])).flatMap(r=>[[r[0],-1],[r[r.length-1],1]].map(([p,o])=>[p.d%l.L,p.x,p.y,p.z,p.dir[0]*o,p.dir[1]*o,!!track.open&&(p.d<.5||p.d>l.L-.5)]))})))"""

MJS = """const M=require('./src/core/movers.js'),q=JSON.parse(require('fs').readFileSync(0));console.log(JSON.stringify(q.map(m=>{const p=M.path(m.line,m.loop);
return [...Array(Math.floor(p.L/1.5)).keys()].map(i=>{const v=M.at(p,i*1.5);return [...v,M.height(m,...v)]})})))"""

def room(park, J, X0, Y0):
    """Vehicles that touch a building or canopy somewhere on their way: {(vehicle, node name): [points]}"""
    q = J('movers.json') if os.path.exists(os.path.join(park, 'movers.json')) else {}; mv = [m for m in q.get('movers', []) if not m.get('bob') and m.get('pair', 0) <= 1]; out = {}   # boats (bob) keep to a wide channel, cabins (pair) hang on a rope with towers
    if not mv: return out
    pid = os.path.basename(os.path.normpath(park)); T, _, O, N, _, names, nodes = mesh('park.json' if pid == 'epic-universe' else pid + '.json'); T = lifted(park, T, O, names, X0, Y0); own = {n['name']: n['extras'].get('nm') for n in nodes if n.get('extras', {}).get('bid') is not None}; mouth = {n['name']: np.array(n['extras']['mouth']).reshape(-1, 2) for n in nodes if n.get('extras', {}).get('mouth')}
    keep = np.array([names[o][0] in own or names[o][0].startswith('R_canopy') for o in O]); T, N, O = T[keep], N[keep], O[keep]; lo, hi = T.min(1), T.max(1); tree = STRtree(shapely.box(lo[:, 0], lo[:, 2], hi[:, 0], hi[:, 2]))
    outl = [Polygon(b['ring'], b.get('holes', [])).buffer(0) for b in J('footprints.json')['buildings']]
    lines = json.loads(subprocess.run(['node', '-e', MJS], input=json.dumps(mv), capture_output=True, text=True, check=True).stdout); seen = set()
    for m, L in zip(mv, lines):
        if (key := str(m['line'])) in seen: continue
        seen.add(key); bx = [b for n, _ in m['cars'] for b in q['shapes'][n] if b[0] == 'box']; k = m.get('scale', 1); half = max([abs(b[1]) + b[4] / 2 for b in bx] or [.8]) * k * .75; top = max([b[3] + b[6] for b in bx] or [1.8]) * k; fd = m.get('fade')
        P = np.array(L); hill = ground(park) if m.get('ground') else None; P[:, 2] += hill(P[:, 0], P[:, 1]) if hill else 0; ends = [m['line'][0], m['line'][-1]] if fd == 'ends' else [fd] if fd else []; G = [g for g in outl if g.distance(shapely.linestrings(P[:, :2])) < 2.5]; deep = [np.array([g.boundary.distance(q) if g.contains(q) else 0 for q in map(Point, P[:, :2])]) for g in G]; at = lambda p, s, u, n: np.array([p[0] - X0 + n[0] * s, p[2] + u, p[1] - Y0 + n[1] * s])
        for i, (p, r) in enumerate(zip(P, np.roll(P, -1, 0))):
            d = r[:2] - p[:2]; w = np.hypot(*d)
            if not .1 < w < 3 or any(np.hypot(p[0] - e[0], p[1] - e[1]) < (e[2] if len(e) > 2 else 5) + 12 for e in ends): continue
            n = np.array([-d[1], d[0]]) / w; low = max(.4, top * .25)
            for a, b in ((at(p, -half, low, n), at(p, half, low, n)), (at(p, -half, top * .8, n), at(p, half, top * .8, n)), (at(p, 0, low, n), at(p, 0, top * .85, n)), (at(p, 0, top * .5, n), at(r, 0, top * .5, n)), (at(p, -half, top * .5, n), at(r, -half, top * .5, n)), (at(p, half, top * .5, n), at(r, half, top * .5, n))):
                if G and all(e[max(0, i - 8):i + 9].max() < 1 for g, e in zip(G, deep) if g.distance(Point(p[:2])) < 2.5): continue   # only brushes past a corner: both are mapped to about a metre
                for b_ in {names[O[c]][0] for c in cuts(T, N, tree, a, b)}:
                    if b_ in mouth and np.hypot(*(mouth[b_] - p[:2]).T).min() < 9: continue   # a tunnel mouth
                    if b_ in mouth and b_ in {names[O[c]][0] for c in cuts(T, N, tree, at(p, 0, low, n), at(p, .05, top + 90, n))}: continue   # inside, under its roof
                    out.setdefault((m['id'], b_, own.get(b_) or ''), []).append(tuple(round(float(v), 1) for v in p))
    return out

def cuts(T, N, tree, a, b):   # triangles that the short line a-b (model frame) goes through
    c = tree.query(shapely.linestrings([[a[0], a[2]], [b[0], b[2]]])); d = b - a; V = T[c, 0]; e1, e2 = T[c, 1] - V, T[c, 2] - V; P = np.cross(d, e2); det = (e1 * P).sum(1); ok = np.abs(det) > 1e-9
    iv = np.where(ok, 1 / np.where(ok, det, 1), 0); s = a - V; u = (s * P).sum(1) * iv; Q = np.cross(s, e1); v = (Q * d).sum(1) * iv; t = (e2 * Q).sum(1) * iv
    return c[ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)]

def check(park):
    pid = os.path.basename(os.path.normpath(park)); J = lambda f: json.load(open(os.path.join(park, f), encoding='utf-8')) if os.path.exists(os.path.join(park, f)) else {}
    F, _ = load(source(park, 'data.txt')); X0, Y0 = J('model.json').get('origin', [520, 500]); fails = []; B = [(b.get('name') or b['first'], Polygon(b['ring'], b.get('holes', [])).buffer(0)) for b in J('footprints.json')['buildings']]
    lines = {tuple(f['p'][0]): f['p'] for f in F if f['k'] == 'C'}; Q = [(c['ride'], t, t.get('line') or lines.get(tuple(t['first']))) for c in rides(park) for t in c['tracks']]
    fails += [f'{r}: no mapped track starts at {t["first"]}' for r, t, l in Q if not l]; Q = [q for q in Q if q[2]]; runs = 0
    if Q:
        T, _, O, N, _, names, nodes = mesh('park.json' if pid == 'epic-universe' else pid + '.json'); T = lifted(park, T, O, names, X0, Y0); own = {n['name'] for n in nodes if n.get('extras', {}).get('bid') is not None}; wall = np.array([names[o][0] in own for o in O]) & (np.abs(N[:, 1]) < .35)
        spin = np.array([names[o][0].startswith('R_spin') for o in O]); AT, AN = T[~spin], N[~spin]; T, N, O = T[~wall & ~spin], N[~wall & ~spin], O[~wall & ~spin]; lo, hi = AT.min(1), AT.max(1); ALL = (AT, AN, STRtree(shapely.box(lo[:, 0], lo[:, 2], hi[:, 0], hi[:, 2])))
        lo, hi = T.min(1), T.max(1); tree = STRtree(shapely.box(lo[:, 0], lo[:, 2], hi[:, 0], hi[:, 2])); over = {k: v['canopy']['over'] for k, v in J('model.json').get('special', {}).items() if (v.get('canopy') or {}).get('over')}; roofs = [(over[k], Polygon(f['p']).buffer(0)) for f in F if f['k'] == 'R' and len(f['p']) > 3 for k in [f['n'] or '@%d,%d' % tuple(f['p'][0])] if k in over]
        RUNS = json.loads(subprocess.run(['node', '-e', JS], input=json.dumps([dict(line=l, track=t) for _, t, l in Q]), capture_output=True, text=True, check=True).stdout)
        for (ride, t, _), R in zip(Q, RUNS):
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
        ends = json.loads(subprocess.run(['node', '-e', EJS], input=json.dumps([dict(line=l, track=t) for _, t, l in Q]), capture_output=True, text=True, check=True).stdout)
        special = J('model.json').get('special', {}); rocky = [Polygon(f['p']).buffer(0) for f in F if f['k'] in ('B', 'R', 'RF') and len(f['p']) > 2 and any((special.get(k) or {}).get('mountain') for k in (f.get('n'), '@%d,%d' % tuple(f['p'][0])) if k)]
        for (ride, t, _), E in zip(Q, ends):   # where a shown stretch begins or ends
            for d, x, y, z, hx, hy, tip in E:
                p = Point(x, y); go = LineString([(x, y), (x + 3.5 * hx, y + 3.5 * hy)])
                if tip and t.get('flume'): continue   # a water slide begins at its tower and ends in its pool
                if tip:   # the end of a side track: on the ride's other track, or a real dead end
                    near = min([LineString([q[:2] for q in r]).distance(p) for (r2, t2, _), R in zip(Q, RUNS) if r2 == ride and t2 is not t for r in R if len(r) > 1] or [99])
                    if .5 < near < 6: fails.append(f'{ride}: the side track ends {near:.1f} m short of the other track at {x:.0f}, {y:.0f}')
                elif t.get('inside') and any(g.contains(p) for g in rocky) and not any(abs(d - k) < 1.5 for k in t.get('frames', [])): fails.append(f'{ride}: the track ends in bare rock without an opening at {x:.0f}, {y:.0f} (metre {d:.0f})')
                elif not any(abs(d - k) < 1.5 for k in t.get('frames', [])) and not any(g.contains(p) for _, g in B) and (hit := [(round(g.distance(p), 1), n) for n, g in B if .4 < g.distance(p) < 2.5 and go.intersects(g)]): fails.append(f'{ride}: the track stops {min(hit)[0]} m in front of {min(hit)[1]} at {x:.0f}, {y:.0f} (metre {d:.0f})')
    path = shapely.union_all([Polygon(f['p']).buffer(1) for f in F if f['k'] in ('FA', 'BR') and len(f['p']) > 3] + [LineString(f['p']).buffer(4.5) for f in F if f['k'] == 'F' and len(f['p']) > 1])
    if Q:   # hidden track with open sky above it
        for (ride, t, _), H in zip(Q, json.loads(subprocess.run(['node', '-e', HJS], input=json.dumps([dict(line=l, track=t) for _, t, l in Q]), capture_output=True, text=True, check=True).stdout)):
            run = []; framed = {c['ride']: c.get('mouth') for c in rides(park)}   # a flume may run under a mapped path (a bridge); a framed tunnel mouth may stand a little before its rock
            for d, x, y, z in H + [[-9, 0, 0, 0]]:
                m = np.array([x - X0, z + .5, y - Y0]); sky = d >= 0 and not (z < 2.2 and path.contains(Point(x, y))) and not len(cuts(*ALL, m, m + np.array([.05, 80, .05])))
                if sky and run and d - run[-1][0] < 3: run.append((d, x, y)); continue
                if len(run) > (20 if framed.get(ride) else 5): fails.append(f'{ride}: {len(run)} m of track left out in the open, from {round(run[0][1])}, {round(run[0][2])} to {round(run[-1][1])}, {round(run[-1][2])} (metre {run[0][0]} to {run[-1][0]})')
                run = [(d, x, y)] if sky else []
    fails += [f'{v}: no room for it in {b} {nm}, for example at x, y, height {q[len(q) // 2]} ({len(q)} spots)' for (v, b, nm), q in room(park, J, X0, Y0).items()]
    for s in J('props.json').get('spinRides', []) if J('props.json') else []:   # nothing cuts through what hangs from a spinning ride on its way round
        if not s['spots'] or s.get('tilt'): continue
        T, _, O, N, _, names, nodes = mesh('park.json' if pid == 'epic-universe' else pid + '.json'); T = lifted(park, T, O, names, X0, Y0); keep = np.array([not names[o][0].startswith('R_spin') for o in O]); T, N = T[keep], N[keep]; lo, hi = T.min(1), T.max(1); tr3 = STRtree(shapely.box(lo[:, 0], lo[:, 2], hi[:, 0], hi[:, 2]))
        ropes = [q for q in s['parts'] if q[0] == 'bar' and abs(q[1][2] - q[2][2]) > 1.5 and min(math.hypot(*q[1][:2]), math.hypot(*q[2][:2])) > 1.5]; sc = s.get('scale', 1); bad = 0
        for x, y, *r_ in s['spots']:
            for q in {(round(math.hypot(*q[1][:2]), 1), q[1][2], round(math.hypot(*q[2][:2]), 1), q[2][2]) for q in ropes}:
                for k in range(24):
                    c, d = math.cos(k * math.pi / 12), math.sin(k * math.pi / 12); lo_, up = sorted([(q[1], q[0]), (q[3], q[2])]); P3 = lambda e: np.array([x + c * e[1] * sc - X0, e[0] * sc, y + d * e[1] * sc - Y0])
                    a, b = P3(lo_), P3(up); bad += len(cuts(T, N, tr3, a + (b - a) * .01, b - (b - a) * .1)) > 0
        if bad: fails.append(f'{s["id"]}: a roof or wall cuts through what hangs from it, at {bad} places on its way round')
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
    green = shapely.union_all([Polygon(f['p']).buffer(0) for f in F if f['k'] == 'G' and len(f['p']) > 3]).difference(shapely.union_all([Polygon(f['p']).buffer(0) for f in F if f['k'] in ('FA', 'P', 'BR') and len(f['p']) > 3]))
    ways = shapely.union_all([LineString(f['p']) for f in F if f['k'] in ('F', 'ST') and len(f['p']) > 1]); bars = [LineString(f['p']) for f in F if f['k'] in ('WL', 'FN') and len(f['p']) > 1]
    for s in J('stops.json') or []:
        p = Point(s['xy']); near = shapely.shortest_line(p, ways)
        if green.contains(p) and green.boundary.distance(p) > 2.5 and near.length > 6: fails.append(f'stop {s["id"]} at {s["xy"]} stands on planting')
        if near.length < 25 and any(b.crosses(near) for b in bars): fails.append(f'stop {s["id"]} at {s["xy"]} is behind a fence or wall, seen from the walkway')
    print(f'{park}: {runs} stretches of track, {"fails: " + str(len(fails)) if fails else "ok"}'); [print('  -', q) for q in fails]; return not fails

if __name__ == '__main__':
    P = sys.argv[1:] or sorted(d for d in glob.glob('parks/*') if os.path.exists(os.path.join(d, 'footprints.json')))
    sys.exit(0 if all([check(p) for p in P]) else 1)
