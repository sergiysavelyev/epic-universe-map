"""Build a park's 3D map model in Blender (headless) and export it as park.glb.

Usage, from src/blender:   python3 gen.py [../../parks/<park-id>]      (needs: pip install bpy)
./build.sh model runs this, then glb2json.py turns park.glb into the app's park.json.

What comes from where:
- Footprints: OpenStreetMap only. Buildings use the exact OSM rings in the park's footprints.json
  (matched to src/data.txt by first point); everything else uses src/data.txt (OSM, 1 m grid).
  Rings are only thinned where a vertex lies within 0.12 m of the line through its neighbours.
- Heights, colours, roof styles, window rhythm: the park's model.json. Heights are estimates and the
  facade style is generic and illustrative (no logos, signs, characters or branded detail).

Modelling follows the blender-buildings-streets method: real metres, a base / middle / top on every
building (plinth, recessed window rows with reveals, coping and parapet or a pitched roof),
show buildings broken up with panel joints, one shared material per surface type and colour in vertex
colours (one draw call per building), paths as a bordered ribbon network with round joins.

Object names are the app's contract (src/template3d.html): B### buildings with extras bid/nm/land/h/ghost,
G_* ground layers, R_* canopies, P_tree / P_lamp prototypes the app instances.
"""
import bpy, bmesh, math, sys, os, json, random
sys.path.insert(0, '..')
from load import load

PARK = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else '../../parks/epic-universe')
MODEL = json.load(open(os.path.join(PARK, 'model.json'), encoding='utf-8'))
FOOT = {}
fp = os.path.join(PARK, 'footprints.json')
if os.path.exists(fp):
    # keyed by data.txt first point; two buildings can share a first corner (Battle at the Ministry and Le Cirque
    # Arcanus), so keep every ring and pick the one whose centre is nearest the data.txt outline's centre
    for b in json.load(open(fp, encoding='utf-8'))['buildings']: FOOT.setdefault(tuple(b['first']), []).append(b['ring'])
F, PTS = load('../data.txt')
CX, CY = MODEL.get('origin', [520, 500])
R = random.Random(3)
ST = MODEL['style']
def B(x, y): return (x - CX, -(y - CY))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'; scene.unit_settings.scale_length = 1.0

# ---------- colour helpers (byte vertex colours take sRGB values, like the pack's hex colours;
# the glTF exporter converts them to linear)
def hexc(h):
    h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
def mul(c, k): return (c[0] * k, c[1] * k, c[2] * k)
def mix(a, b, t): return tuple(a[i] * (1 - t) + b[i] * t for i in range(3))

# ---------- materials
MATS = {}
def mat(name, tex=None, color=(1, 1, 1, 1), rough=0.85, metal=0.0):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; bs = nt.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value = rough; bs.inputs['Metallic'].default_value = metal
    bs.inputs['Base Color'].default_value = color
    if tex:
        im = bpy.data.images.load(os.path.abspath(f'tex/{tex}.jpg')); im.pack()
        tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = im
        nt.links.new(tn.outputs['Color'], bs.inputs['Base Color'])
    MATS[name] = m; return m
# buildings, canopies and portals share one white material; their colours are vertex colours
mat('MAT_building', None, (1, 1, 1, 1), rough=0.78)
mat('MAT_dome', None, (1, 1, 1, 1), rough=0.45, metal=0.25)
# windows: one shared atlas of generic designs (windows.py), mapped per window quad
mat('MAT_window', 'windows', rough=0.45)
for g in ['pave', 'grass', 'rock', 'ground']: mat(g, g, rough=0.95)
mat('water', None, (0.25, 0.55, 0.78, 1), rough=0.1)
mat('path', 'path', rough=0.9); mat('bridge', 'pave', rough=0.9); mat('play', None, (0.95, 0.62, 0.78, 1))
mat('trunk', None, (0.36, 0.25, 0.16, 1)); mat('leaf', None, (1, 1, 1, 1), rough=0.9)
mat('lamp', None, (0.15, 0.15, 0.16, 1), rough=0.4, metal=0.7); mat('bulb', None, (1, 0.92, 0.65, 1))

# ---------- geometry helpers
def inside(x, y, p):
    c = False
    for i in range(len(p)):
        a, b = p[i], p[i - 1]
        if (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]: c = not c
    return c
def sarea(p): return sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p))) / 2
def area(p): return abs(sarea(p))
def ccw(p): return p if sarea(p) > 0 else p[::-1]
def clean(p, d=0.3):
    q = []
    for v in p:
        if not q or math.dist(q[-1], v) > d: q.append(tuple(v))
    if len(q) > 2 and math.dist(q[0], q[-1]) < d: q.pop()
    return q
def seg_dist(p, a, b):
    ax, ay = a; bx, by = b; dx, dy = bx - ax, by - ay; L2 = dx * dx + dy * dy
    if L2 == 0: return math.dist(p, a)
    t = max(0, min(1, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    return math.dist(p, (ax + t * dx, ay + t * dy))
def thin(p, tol=0.12):
    """Drop vertices that sit within tol metres of the line through their neighbours (survey-faithful)."""
    p = clean(p, 0.05)
    while len(p) > 3:
        best = None
        for i in range(len(p)):
            d = seg_dist(p[i], p[i - 1], p[(i + 1) % len(p)])
            if d < tol and (best is None or d < best[0]): best = (d, i)
        if not best: break
        p.pop(best[1])
    return p
def hull(ps):
    ps = sorted(set(ps))
    if len(ps) < 3: return ps
    def cr(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo = []; up = []
    for q in ps:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], q) <= 0: lo.pop()
        lo.append(q)
    for q in reversed(ps):
        while len(up) >= 2 and cr(up[-2], up[-1], q) <= 0: up.pop()
        up.append(q)
    return lo[:-1] + up[:-1]

LANDS = [f for f in F if f['k'] == 'LAND']
def landkey(x, y):
    for l in LANDS:
        if inside(x, y, l['p']): return l['n'].split(' ')[-1]
    return ''
def colls(n):
    c = bpy.data.collections.new(n); scene.collection.children.link(c); return c
CB = colls('COL_Buildings'); CG = colls('COL_Ground'); CP = colls('COL_Props')

class Mesh:
    """bmesh with a per-face colour: faces are added with a colour, loop colours are filled at the end,
    darkened a little toward the ground (contact shading)."""
    def __init__(self):
        self.bm = bmesh.new(); self.col = {}; self.uv = {}
    def face(self, vs, c, want=None, uv=None, mat=0):
        bm = self.bm
        if want is not None and len(vs) >= 3:
            ax, ay, az = (vs[1][i] - vs[0][i] for i in range(3)); bx, by, bz = (vs[2][i] - vs[0][i] for i in range(3))
            n = (ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx)
            if n[0] * want[0] + n[1] * want[1] + n[2] * want[2] < 0:
                vs = vs[::-1]; uv = uv[::-1] if uv else uv
        try: f = bm.faces.new([bm.verts.new(v) for v in vs])
        except ValueError: return None
        f.smooth = False; f.material_index = mat; self.col[f] = c
        if uv: self.uv[f] = uv
        return f
    def finish(self, name, mats, props=None, col=None, ao=True, uvs=0):
        bm = self.bm
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
        cl = bm.loops.layers.color.new('Col'); ul = bm.loops.layers.uv.new('UVMap') if (uvs or self.uv) else None
        for f in bm.faces:
            c = self.col.get(f, (1, 1, 1))
            for lp in f.loops:
                z = lp.vert.co.z; k = (0.74 + 0.26 * min(1.0, max(0.0, z) / 3.0)) if ao else 1.0
                lp[cl] = (c[0] * k, c[1] * k, c[2] * k, 1.0)
            if f in self.uv:
                for lp, t in zip(f.loops, self.uv[f]): lp[ul].uv = t
            elif ul and uvs:
                for lp in f.loops: lp[ul].uv = ((lp.vert.co.x + lp.vert.co.y * 0.3) / uvs, (lp.vert.co.z + lp.vert.co.y * 0.7) / uvs)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        if me.color_attributes:
            me.color_attributes.active_color = me.color_attributes[0]; me.color_attributes.render_color_index = 0
        for m in mats: me.materials.append(m)
        ob = bpy.data.objects.new(name, me); (col or scene.collection).objects.link(ob)
        for k, v in (props or {}).items(): ob[k] = v
        return ob

# ---------- facade: one wall edge, split into rows, with recessed openings (glass back + 4 reveals)
def wall(M, A, Bp, z0, z1, ops, rows):
    """A,Bp: edge ends (outward normal = right of A->B for a CCW ring). ops: (u0,u1,za,zb,depth,colour).
    rows: [(z_lo, z_hi, colour)] colour bands of the solid wall (plinth, body, coping)."""
    L = math.dist(A, Bp)
    if L < 0.05: return
    dx, dy = (Bp[0] - A[0]) / L, (Bp[1] - A[1]) / L; o = (dy, -dx)
    def P(u, z, d=0.0): return (A[0] + dx * u - o[0] * d, A[1] + dy * u - o[1] * d, z)
    zs = {z0, z1}
    for (u0, u1, za, zb, dp, c) in ops: zs.update((za, zb))
    for (a, b, c) in rows: zs.update((a, b))
    zs = sorted(z for z in zs if z0 <= z <= z1)
    out = (o[0], o[1], 0)
    for i in range(len(zs) - 1):
        lo, hi = zs[i], zs[i + 1]
        if hi - lo < 1e-4: continue
        mid = (lo + hi) / 2
        c = next((rc for (a, b, rc) in rows if a <= mid <= b), rows[-1][2])
        cut = sorted((u0, u1) for (u0, u1, za, zb, dp, cc) in ops if za <= lo and zb >= hi)
        cur = 0.0
        for (u0, u1) in cut + [(L, L)]:
            if u0 - cur > 1e-4: M.face([P(cur, lo), P(u0, lo), P(u0, hi), P(cur, hi)], c, out)
            cur = max(cur, u1)
    for (u0, u1, za, zb, dp, c) in ops:
        M.face([P(u0, za, dp), P(u1, za, dp), P(u1, zb, dp), P(u0, zb, dp)], c, out)          # glass / panel back
        rv = mix(c, rows[min(1, len(rows) - 1)][2], 0.55)
        M.face([P(u0, za), P(u1, za), P(u1, za, dp), P(u0, za, dp)], mul(rv, 1.05), (0, 0, 1))   # sill
        # (no head/soffit face: the map camera always looks down, so it is never seen)
        M.face([P(u0, za), P(u0, za, dp), P(u0, zb, dp), P(u0, zb)], mul(rv, 0.85), (dx, dy, 0))
        M.face([P(u1, za), P(u1, za, dp), P(u1, zb, dp), P(u1, zb)], mul(rv, 0.85), (-dx, -dy, 0))

def cell_uv(k):
    """UVs (bottom-left, bottom-right, top-right, top-left) of atlas cell k in the 4 x 4 window atlas."""
    e = 0.004; cx, cy = k % 4, k // 4
    u0, u1 = cx / 4 + e, (cx + 1) / 4 - e; v1, v0 = 1 - cy / 4 - e, 1 - (cy + 1) / 4 + e
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]

def floors_for(h, fac):
    """Window rows: [(floor index, floor z, storey height)] up to below the coping."""
    out = []; z = 0.0; k = 0; top = h - ST['coping'] - 0.6
    while True:
        fh = (5.0 if fac.get('shop') else fac['floor']) if k == 0 else fac['floor']
        if z + 2.2 > top: break
        out.append((k, z, fh)); z += fh; k += 1
    return out

def openings(L, h, pal, show):
    """Recessed panel joints for windowless show buildings (wall edge of length L, building height h)."""
    ops = []; body = hexc(pal['wall']); pl = ST['plinth']
    if not show: return ops
    n = int(L // 8)
    for i in range(1, n + 1):
        u = L * i / (n + 1)
        if 1.0 < u < L - 1.0: ops.append((u - 0.14, u + 0.14, pl, h - 2.6, 0.14, mul(body, 0.72)))
    if L > 2.5: ops.append((0.9, L - 0.9, h - 2.2, h - 1.8, 0.16, mul(body, 0.62)))
    return ops

def windows_for(L, h, fac, floors, seed):
    """Window quads for one wall edge: (u0, u1, z0, z1, atlas cell). Bays are centred on the wall,
    the ground floor can be shopfronts, one floor can use its own design (a balcony row), and tall
    buildings can have vertical glass bays every few bays."""
    wins = []; r = random.Random(seed); cells = fac['cells']
    top = h - ST['coping'] - 0.5
    for (k, z, fh) in floors:
        if k == 0 and fac.get('shop'):
            w, wh, bay, cl, z0 = 3.2, 3.2, max(fac['bay'], 4.2), [7], ST['plinth'] + 0.05
        else:
            w, wh, bay = fac['w'], fac['h'], fac['bay']
            cl = [fac['floor1']] if (k == 1 and 'floor1' in fac) else cells
            z0 = z + (ST['plinth'] + 0.4 if k == 0 else fac.get('sill', 0.6))
        z1 = min(z0 + wh, top)
        if z1 - z0 < wh * 0.75: continue
        n = int((L - 0.6) // bay)
        if n < 1 and L >= w + 0.6: n = 1
        strip = fac.get('strip')
        for i in range(n):
            c = L / 2 + (i - (n - 1) / 2) * bay
            if strip and k >= 1 and n >= strip['every'] and i % strip['every'] == strip['every'] // 2:
                if k == 1:   # one tall glass bay from the first floor up
                    sw = strip['w']; wins.append((c - sw / 2, c + sw / 2, z0, top - 0.3, strip['cell']))
                continue
            wins.append((c - w / 2, c + w / 2, z0, z1, cl[r.randrange(len(cl))] if len(cl) > 1 else cl[0]))
    return wins

def add_windows(M, A, Bp, wins):
    """Flat window quads 5 cm in front of the wall, textured from the atlas (frames, bars, shutters,
    reveal shadow and glass reflection are painted, which costs one quad per window)."""
    L = math.dist(A, Bp)
    dx, dy = (Bp[0] - A[0]) / L, (Bp[1] - A[1]) / L; o = (dy, -dx)
    def P(u, z): return (A[0] + dx * u + o[0] * 0.05, A[1] + dy * u + o[1] * 0.05, z)
    for (u0, u1, z0, z1, k) in wins:
        M.face([P(u0, z0), P(u1, z0), P(u1, z1), P(u0, z1)], (1, 1, 1), (o[0], o[1], 0), cell_uv(k), 1)

def prism_walls(M, ring, z0, z1, pal, show, bands=True, seed=0):
    wc = hexc(pal['wall']); bc = hexc(pal['base']); tc = hexc(pal['trim'])
    fac = pal.get('facade') or {}
    floors = floors_for(z1, fac) if fac.get('cells') else []
    rows = [(z0, z1, wc)]
    if bands:
        rows = [(z0, min(z1, ST['plinth']), bc), (max(ST['plinth'], z1 - ST['coping']), z1, tc)]
        if fac.get('courses'):   # string courses: a trim band at each floor line
            rows += [(z - 0.3, z, tc) for (k, z, fh) in floors if k >= 1]
        rows.append((min(z1, ST['plinth']), max(ST['plinth'], z1 - ST['coping']), wc))
    n = len(ring)
    windowed = fac.get('cells') and (not show or fac.get('showFacade'))
    for i in range(n):
        A, Bp = ring[i], ring[(i + 1) % n]
        L = math.dist(A, Bp)
        ops = openings(L, z1, pal, show and not windowed) if L > 1.5 else []
        wall(M, A, Bp, z0, z1, ops, rows)
        if windowed and L > 1.5: add_windows(M, A, Bp, windows_for(L, z1, fac, floors, seed * 1000 + i))

# ---------- buildings
HT = MODEL['heights']; GH = MODEL['ghost']; LP = MODEL['lands']; SP = MODEL.get('special', {})
def height(name, a):
    if name in HT: return HT[name]
    for lim, h in MODEL['defaultHeights']:
        if a <= lim: return h
    return MODEL['defaultHeights'][-1][1]
def palette(L, name, seed=0, big=False):
    p = dict(LP.get(L) or LP['']); p.update(SP.get(name, {}))
    if seed:
        # small, repeatable tone shifts so neighbouring buildings of one land don't merge into one mass
        r = random.Random(seed); kw = 1 + r.uniform(-0.035, 0.035); kr = 1 + r.uniform(-0.06, 0.06)
        if p.get('roofAlt') and r.random() < p.get('roofAltShare', 0) and not big: p['roof'] = p['roofAlt']
        for k, kk in (('wall', kw), ('roof', kr)):
            c = hexc(p[k]); p[k] = '#%02x%02x%02x' % tuple(max(0, min(255, round(v * 255 * kk))) for v in c)
    return p

STATS = {}; ERR = []
def roof(M, ring, h, style, a, pal, conv):
    """Roof over the top ring at height h. Pitched styles use an inset that must stay inside the footprint;
    anything that fails falls back to a flat roof with a parapet."""
    rc = hexc(pal['roof']); tc = hexc(pal['trim']); wc = hexc(pal['wall'])
    sq = math.sqrt(a)
    if conv < 0.78: style = 'flat'
    elif conv < 0.93 and style in ('hip', 'lowhip'): sq *= 0.55
    if style != 'flat':
        tmp = bmesh.new(); vs = [tmp.verts.new((x, y, h)) for x, y in ring]
        try:
            top = tmp.faces.new(vs); tmp.normal_update()
            th, dp = {'hip': (min(5.0, 0.28 * sq), min(5.0, 0.32 * sq)), 'mansard': (min(1.6, 0.12 * sq), 3.0), 'lowhip': (min(2.5, 0.18 * sq), 1.6)}[style]
            r = bmesh.ops.inset_region(tmp, faces=[top], thickness=th, depth=dp, use_even_offset=True, use_boundary=True)
            tmp.normal_update()
            inner = [(v.co.x, v.co.y) for v in top.verts]
            ok = top.normal.z > 0.3 and all(inside(x, y, ring) for x, y in inner) and all(f.normal.z > -0.05 for f in r['faces']) and 0 < sarea(inner) < a
            if ok:
                for f in r['faces']: M.face([tuple(v.co) for v in f.verts], rc, (0, 0, 1))
                M.face([tuple(v.co) for v in top.verts], mul(rc, 1.08), (0, 0, 1))
                tmp.free(); STATS[style] = STATS.get(style, 0) + 1; return h + dp
        except Exception as e: ERR.append(repr(e))
        tmp.free()
    # flat roof: parapet ring (coping colour), inner parapet walls, roof deck lowered behind it
    tmp = bmesh.new(); vs = [tmp.verts.new((x, y, h)) for x, y in ring]
    try:
        top = tmp.faces.new(vs); tmp.normal_update()
        t = min(0.45, 0.06 * sq) if a > 30 else 0.0
        if t > 0.08:
            r = bmesh.ops.inset_region(tmp, faces=[top], thickness=t, depth=0, use_even_offset=True, use_boundary=True)
            inner = [(v.co.x, v.co.y) for v in top.verts]
            if all(inside(x, y, ring) for x, y in inner) and 0 < sarea(inner) < a:
                for f in r['faces']: M.face([tuple(v.co) for v in f.verts], tc, (0, 0, 1))
                d = min(ST['parapet'], 0.12 * sq)
                n = len(inner)
                for i in range(n):
                    a0, a1 = inner[i], inner[(i + 1) % n]
                    M.face([(a0[0], a0[1], h), (a0[0], a0[1], h - d), (a1[0], a1[1], h - d), (a1[0], a1[1], h)], mul(wc, 0.86), (-(a1[1] - a0[1]), a1[0] - a0[0], 0))
                M.face([(x, y, h - d) for x, y in inner], rc, (0, 0, 1))
                tmp.free(); STATS['flat'] = STATS.get('flat', 0) + 1; return h
    except Exception as e: ERR.append(repr(e))
    tmp.free()
    M.face([(x, y, h) for x, y in ring], rc, (0, 0, 1)); return h

def ring_for(f):
    r = pick_ring(FOOT.get(tuple(f['p'][0])), f['p'])
    return thin(r) if r else clean(f['p'])

def pick_ring(rings, p):
    if not rings: return None
    c = (sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p))
    return min(rings, key=lambda r: math.dist(c, (sum(q[0] for q in r) / len(r), sum(q[1] for q in r) / len(r))))

def dome(M, c, z0, r, drum, col, trim, seg=16, rings=6):
    """Generic roof dome (pack special domes): a short drum, a ribbed hemisphere and a small finial."""
    cx, cy = c
    P = lambda a, rr, z: (cx + rr * math.cos(a), cy + rr * math.sin(a), z)
    for k in range(seg):
        a0 = 2 * math.pi * k / seg; a1 = 2 * math.pi * (k + 1) / seg
        M.face([P(a0, r * 0.92, z0), P(a1, r * 0.92, z0), P(a1, r * 0.92, z0 + drum), P(a0, r * 0.92, z0 + drum)], trim, None)
        M.face([P(a0, r * 0.92, z0 + drum), P(a1, r * 0.92, z0 + drum), P(a1, r, z0 + drum + 0.35), P(a0, r, z0 + drum + 0.35)], mul(trim, 0.9), None)
        for j in range(rings):
            e0 = math.pi / 2 * j / rings; e1 = math.pi / 2 * (j + 1) / rings; zb = z0 + drum + 0.35
            q = [P(a0, r * math.cos(e0), zb + r * math.sin(e0)), P(a1, r * math.cos(e0), zb + r * math.sin(e0)), P(a1, r * math.cos(e1), zb + r * math.sin(e1)), P(a0, r * math.cos(e1), zb + r * math.sin(e1))]
            if j == rings - 1: q = q[:3]
            shade = (0.78 + 0.3 * math.sin(e1)) * (1.0 if k % 2 else 0.93)
            M.face(q, mul(col, shade), None)
    top = z0 + drum + 0.35 + r
    for k in range(6):
        a0 = 2 * math.pi * k / 6; a1 = 2 * math.pi * (k + 1) / 6
        M.face([P(a0, 0.18 + r * 0.02, top - 0.1), P(a1, 0.18 + r * 0.02, top - 0.1), (cx, cy, top + r * 0.35)], mul(col, 1.08), None)

def building(idx, f, ghost):
    p = ring_for(f)
    if len(p) < 3: return
    a = area(p); cx = sum(v[0] for v in f['p']) / len(f['p']); cy = sum(v[1] for v in f['p']) / len(f['p'])
    L = landkey(cx, cy); name = f['n']; pal = palette(L, name, idx + 1, area(p) >= ST['show'])
    h = height(name, area(f['p']))
    ring = ccw([B(*v) for v in p])
    M = Mesh()
    conv = a / max(1e-6, area(hull([tuple(v) for v in p])))
    show = a >= ST['show'] and 'facade' not in SP.get(name, {})
    tiers = SP.get(name, {}).get('tiers')
    if tiers:
        # stepped tower: each tier set back 1 m from the one below (footprint stays the OSM ring)
        levels = [0] + tiers + [h]; cur = ring
        for i in range(len(levels) - 1):
            prism_walls(M, cur, levels[i], levels[i + 1], pal, i == 0, bands=(i == 0))
            tmp = bmesh.new(); top = tmp.faces.new([tmp.verts.new((x, y, levels[i + 1])) for x, y in cur]); tmp.normal_update()
            if i < len(levels) - 2:
                r = bmesh.ops.inset_region(tmp, faces=[top], thickness=1.0, depth=0, use_even_offset=True, use_boundary=True)
                for fc in r['faces']: M.face([tuple(v.co) for v in fc.verts], hexc(pal['trim']), (0, 0, 1))
                cur = [(v.co.x, v.co.y) for v in top.verts]
            else:
                M.face([(x, y, levels[i + 1]) for x, y in cur], hexc(pal['roof']), (0, 0, 1))
            tmp.free()
        sp = SP[name].get('spire')
        if sp:
            ccx = sum(q[0] for q in cur) / len(cur); ccy = sum(q[1] for q in cur) / len(cur)
            seg = 8; r1 = 3.0
            for k in range(seg):
                a0 = 2 * math.pi * k / seg; a1 = 2 * math.pi * (k + 1) / seg
                M.face([(ccx + r1 * math.cos(a0), ccy + r1 * math.sin(a0), h), (ccx + r1 * math.cos(a1), ccy + r1 * math.sin(a1), h), (ccx, ccy, h + sp + 4)], mul(hexc(pal['trim']), 1.0 if k % 2 else 0.86), None)
    else:
        prism_walls(M, ring, 0.0, h, pal, show, seed=idx + 1)
        style = pal.get('roofStyle', 'flat')
        if a > pal.get('roofMax', 0) or (L in ('', 'World') and a > 2500): style = 'flat'
        roof(M, ring, h, style, a, pal, conv)
    for d in SP.get(name, {}).get('domes', []):
        dome(M, B(d[0], d[1]), h, d[2], d[3], hexc(SP[name].get('domeColor', '#c98b46')), hexc(pal['trim']))
    return M.finish(f'B{idx:03d}', [MATS['MAT_building'], MATS['MAT_window']], {'bid': idx, 'nm': name, 'land': L, 'h': h, 'ghost': 1 if ghost else 0}, CB)

def gate(idx, f):
    """Walk-through land gate: a lintel over the OSM footprint on two pillars (drawn see-through)."""
    p = ring_for(f); ring = ccw([B(*v) for v in p]); name = f['n']; h = height(name, area(f['p']))
    L = landkey(*f['p'][0]); pal = palette(L, name); M = Mesh(); lo = 6.0
    wc = hexc(pal['wall']); tc = hexc(pal['trim']); rc = hexc(pal['roof'])
    n = len(ring)
    for i in range(n):
        A, Bp = ring[i], ring[(i + 1) % n]
        wall(M, A, Bp, lo, h, [], [(lo, lo + 0.6, mul(wc, 0.8)), (lo + 0.6, h - 0.5, wc), (h - 0.5, h, tc)])
    M.face([(x, y, h) for x, y in ring], rc, (0, 0, 1)); M.face([(x, y, lo) for x, y in ring], mul(wc, 0.7), (0, 0, -1))
    best = (0, 0, 1)
    for i in range(n):
        for j in range(i + 1, n):
            d = math.dist(ring[i], ring[j])
            if d > best[0]: best = (d, i, j)
    gx = sum(q[0] for q in ring) / n; gy = sum(q[1] for q in ring) / n
    for k in (best[1], best[2]):
        cx, cy = ring[k]; cx += (gx - cx) * 0.18; cy += (gy - cy) * 0.18
        sq = [(cx - 1.1, cy - 1.1), (cx + 1.1, cy - 1.1), (cx + 1.1, cy + 1.1), (cx - 1.1, cy + 1.1)]
        for i in range(4):
            wall(M, sq[i], sq[(i + 1) % 4], 0, lo, [], [(0, 0.6, hexc(pal['base'])), (0.6, lo, wc)])
    return M.finish(f'B{idx:03d}', [MATS['MAT_building']], {'bid': idx, 'nm': name, 'land': L, 'h': h, 'ghost': 1}, CB)

blds = [f for f in F if f['k'] == 'B' and len(f['p']) > 2]
gfirst = {tuple(x) for x in GH.get('firstPoints', [])}
for idx, f in enumerate(blds):
    isgate = GH['gate'] in f['n'] and f['n'] not in GH.get('solidGates', [])
    ghost = isgate or tuple(f['p'][0]) in gfirst or (f['ly'] == GH.get('unnamedLayer') and not f['n'])
    if isgate: gate(idx, f)
    else: building(idx, f, ghost)

# ---------- ground layers (merged per material)
def flat_polys(name, polys, z, m, uvscale=8.0, c=CG, extrude=0.0, tint=None, edge=None):
    bm = bmesh.new(); uv = bm.loops.layers.uv.new('UVMap'); col = bm.loops.layers.color.new('Col'); EDGE = set()
    for p in polys:
        p = clean(p)
        if len(p) < 3: continue
        q = ccw([B(*v) for v in p])
        vs = [bm.verts.new((x, y, z + extrude)) for x, y in q]
        try: bm.faces.new(vs)
        except ValueError: continue
        if extrude > 0:
            vb = [bm.verts.new((x, y, z)) for x, y in q]
            for i in range(len(q)):
                j = (i + 1) % len(q)
                try: EDGE.add(bm.faces.new((vb[i], vb[j], vs[j], vs[i])))
                except ValueError: pass
    for fc in bm.faces:
        k = (edge if (edge and fc in EDGE) else (tint or (1, 1, 1)))
        for lp in fc.loops:
            lp[uv].uv = (lp.vert.co.x / uvscale, lp.vert.co.y / uvscale); lp[col] = (k[0], k[1], k[2], 1)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(m); ob = bpy.data.objects.new(name, me); c.objects.link(ob); ob['layer'] = name
    return ob
xs = [v[0] for l in LANDS for v in l['p']]; ys = [v[1] for l in LANDS for v in l['p']]
pad = 120
flat_polys('G_base', [[(min(xs) - pad, min(ys) - pad), (max(xs) + pad, min(ys) - pad), (max(xs) + pad, max(ys) + pad), (min(xs) - pad, max(ys) + pad)]], -0.05, MATS['ground'], 16)
TINT = {'Park': (1, 1, 1), 'Berk': (0.93, 0.86, 0.74), 'Universe': (0.74, 0.72, 0.72), 'World': (1, 0.95, 0.78), 'Magic': (0.93, 0.9, 0.86)}
for l in LANDS:
    k = l['n'].split(' ')[-1]
    flat_polys('G_land_' + k, [l['p']], 0.0, MATS['pave'], 8, tint=TINT.get(k))
flat_polys('G_grass', [f['p'] for f in F if f['k'] == 'G'], 0.03, MATS['grass'], 10)
flat_polys('G_water', [f['p'] for f in F if f['k'] == 'W'], 0.015, MATS['water'], 20)
flat_polys('G_plaza', [f['p'] for f in F if f['k'] == 'FA'], 0.05, MATS['pave'], 6)
flat_polys('G_play', [f['p'] for f in F if f['k'] == 'P'], 0.05, MATS['play'], 6)
# rocks: extruded with jittered tops
bm = bmesh.new(); uv = bm.loops.layers.uv.new('UVMap'); col = bm.loops.layers.color.new('Col')
for f in F:
    if f['k'] != 'K': continue
    p = clean(f['p'])
    if len(p) < 3: continue
    q = ccw([B(*v) for v in p]); h = 2 + R.random() * 2.5
    vt = [bm.verts.new((x, y, h * (0.75 + 0.25 * R.random()))) for x, y in q]; vb = [bm.verts.new((x, y, 0)) for x, y in q]
    try: bm.faces.new(vt)
    except ValueError: pass
    for i in range(len(q)):
        j = (i + 1) % len(q)
        try: bm.faces.new((vb[i], vb[j], vt[j], vt[i]))
        except ValueError: pass
for fc in bm.faces:
    for lp in fc.loops:
        lp[uv].uv = ((lp.vert.co.x + lp.vert.co.z) / 6, (lp.vert.co.y + lp.vert.co.z) / 6); k = 0.6 + 0.4 * min(1, lp.vert.co.z / 3); lp[col] = (k, k, k, 1)
me = bpy.data.meshes.new('G_rock'); bm.to_mesh(me); bm.free(); me.materials.append(MATS['rock'])
ob = bpy.data.objects.new('G_rock', me); CG.objects.link(ob); ob['layer'] = 'rock'
# bridges: deck with a darker fascia edge
flat_polys('G_bridge', [f['p'] for f in F if f['k'] == 'BR'], 0.6, MATS['bridge'], 6, extrude=0.4, edge=(0.72, 0.7, 0.68))

# ---------- paths: bordered ribbons with round joins (OSM footway centre lines, width estimated)
PW = MODEL.get('paths', {})
def path_net(lines, w, edge, z, name, m):
    bm = bmesh.new(); uv = bm.loops.layers.uv.new('UVMap'); col = bm.loops.layers.color.new('Col')
    core = hexc(PW.get('core', '#f1ebdf')); bord = hexc(PW.get('border', '#d8cfbe'))
    # the pave texture is cream; colours here tint it toward the path tones
    # base: the path tile's own colour
    base = hexc('#f4f1ea'); kc = tuple(min(1.0, core[i] / base[i]) for i in range(3)); kb = tuple(min(1.0, bord[i] / base[i]) for i in range(3))
    def strip(q, hw, zz, k):
        for i in range(len(q) - 1):
            a, b = q[i], q[i + 1]; L = math.dist(a, b)
            if L < 0.05: continue
            nx, ny = -(b[1] - a[1]) / L * hw, (b[0] - a[0]) / L * hw
            vs = [bm.verts.new(v) for v in ((a[0] - nx, a[1] - ny, zz), (b[0] - nx, b[1] - ny, zz), (b[0] + nx, b[1] + ny, zz), (a[0] + nx, a[1] + ny, zz))]
            try: fc = bm.faces.new(vs)
            except ValueError: fc = None
            if fc: FC[fc] = k
        for i, v in enumerate(q):
            if 0 < i < len(q) - 1:
                a, b = q[i - 1], q[i + 1]
                t1 = math.atan2(v[1] - a[1], v[0] - a[0]); t2 = math.atan2(b[1] - v[1], b[0] - v[0])
                if abs((t2 - t1 + math.pi) % (2 * math.pi) - math.pi) < 0.26: continue   # straight joint: no cap needed
            seg = 8
            vs = [bm.verts.new((v[0] + hw * math.cos(2 * math.pi * s / seg), v[1] + hw * math.sin(2 * math.pi * s / seg), zz)) for s in range(seg)]
            try: FC[bm.faces.new(vs)] = k
            except ValueError: pass
    FC = {}
    qs = []
    for p in lines:
        p = clean(p, 0.2)
        if len(p) >= 2: qs.append([B(*v) for v in p])
    for q in qs: strip(q, w / 2 + edge, z, kb)
    for q in qs: strip(q, w / 2, z + 0.02, kc)
    for fc in bm.faces:
        k = FC.get(fc, (1, 1, 1))
        for lp in fc.loops: lp[uv].uv = (lp.vert.co.x / 6, lp.vert.co.y / 6); lp[col] = (k[0], k[1], k[2], 1)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(m)
    ob = bpy.data.objects.new(name, me); CG.objects.link(ob); ob['layer'] = name; return ob
path_net([f['p'] for f in F if f['k'] in ('F', 'ST') and f['ly'] != '1'], PW.get('width', 3.6), PW.get('edge', 0.45), 0.06, 'G_paths', MATS['path'])

# ---------- ride canopies (OSM building=roof) and the carousel dome
for f in F:
    if f['k'] != 'R' or len(f['p']) < 3: continue
    p = ccw([B(*v) for v in clean(f['p'])]); n = len(p)
    if n < 3: continue
    cx = sum(v[0] for v in p) / n; cy = sum(v[1] for v in p) / n
    L = landkey(*f['p'][0]); pal = palette(L, f['n']); tc = hexc(pal['trim']); wc = hexc(pal['wall']); rc = hexc(pal['roof'])
    if f['n'] == 'Constellation Carousel':
        rad = max(math.dist((cx, cy), v) for v in p) * 0.62
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=12, radius=rad)
        for v in list(bm.verts):
            if v.co.z < 0: v.co.z = 0
        for v in bm.verts: v.co.z = v.co.z * 0.7 + 7; v.co.x += cx; v.co.y += cy
        M = Mesh(); M.bm = bm
        for fc in bm.faces:
            zc = sum(v.co.z for v in fc.verts) / len(fc.verts); fc.smooth = True
            M.col[fc] = mix(hexc('#c9d3dc'), hexc('#d9c49a'), max(0.0, (zc - 7 - rad * 0.55) / (rad * 0.2)) if zc > 7 + rad * 0.55 else 0.0)
        M.finish('R_carousel', [MATS['MAT_dome']], {'nm': 'Constellation Carousel'}, CB, ao=False, uvs=6)
        M = Mesh(); seg = 32
        ring = [(cx + rad * 0.95 * math.cos(2 * math.pi * s / seg), cy + rad * 0.95 * math.sin(2 * math.pi * s / seg)) for s in range(seg)]
        for i in range(seg):
            wall(M, ring[i], ring[(i + 1) % seg], 0, 7, [], [(0, 0.6, hexc('#cfc6b6')), (0.6, 6.4, hexc('#f4efe5')), (6.4, 7, hexc('#d9c49a'))])
        M.finish('R_carousel_base', [MATS['MAT_building']], {}, CB)
        continue
    M = Mesh()
    # canopy slab: 0.4 m deck at 5.6-6.0 m with a trim fascia
    for i in range(n):
        wall(M, p[i], p[(i + 1) % n], 5.6, 6.0, [], [(5.6, 6.0, tc)])
    M.face([(x, y, 6.0) for x, y in p], mix(hexc('#f4f1ea'), rc, 0.15), (0, 0, 1))
    M.face([(x, y, 5.6) for x, y in p], mul(hexc('#f4f1ea'), 0.82), (0, 0, -1))
    # slim posts on a regular 6 m grid inside the canopy (layout illustrative)
    xs2 = [v[0] for v in p]; ys2 = [v[1] for v in p]; posts = []
    gx = min(xs2) + 1.5
    while gx < max(xs2):
        gy = min(ys2) + 1.5
        while gy < max(ys2):
            if inside(gx, gy, p) and min(seg_dist((gx, gy), p[i], p[(i + 1) % n]) for i in range(n)) > 0.8: posts.append((gx, gy))
            gy += 6.0
        gx += 6.0
    if not posts: posts = [(cx, cy)]
    for (x, y) in posts:
        s = 0.12; sq = [(x - s, y - s), (x + s, y - s), (x + s, y + s), (x - s, y + s)]
        for i in range(4): wall(M, sq[i], sq[(i + 1) % 4], 0, 5.6, [], [(0, 5.6, hexc('#8d9096'))])
    M.finish(f"R_{f['n'] or 'canopy'}", [MATS['MAT_building']], {'nm': f['n']}, CB)

# ---------- prototypes the app instances: tree and lamp
bm = bmesh.new(); col = bm.loops.layers.color.new('Col')
r = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.28, radius2=0.18, depth=3.2)
for v in r['verts']: v.co.z += 1.6
nt = len(bm.faces)
for (dx, dy, dz, rr) in [(0, 0, 4.4, 1.9), (0.9, 0.5, 3.8, 1.4), (-0.8, -0.6, 3.9, 1.5), (0.2, -0.9, 5.2, 1.3), (-0.4, 0.8, 5.0, 1.2)]:
    r = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rr)
    for v in r['verts']: v.co.x += dx; v.co.y += dy; v.co.z += dz; v.co.x += R.uniform(-.08, .08); v.co.z += R.uniform(-.08, .08)
for i, fc in enumerate(bm.faces):
    fc.material_index = 0 if i < nt else 1; fc.smooth = i >= nt
    for lp in fc.loops:
        if i < nt: lp[col] = (1, 1, 1, 1)
        else:
            z = lp.vert.co.z; k = 0.55 + 0.45 * min(1, max(0, (z - 2.6) / 3.6)); g = R.uniform(-0.04, 0.04)
            lp[col] = (0.33 * k + g, 0.58 * k + g, 0.25 * k, 1)
me = bpy.data.meshes.new('P_tree'); bm.to_mesh(me); bm.free()
for m in (MATS['trunk'], MATS['leaf']): me.materials.append(m)
ob = bpy.data.objects.new('P_tree', me); CP.objects.link(ob); ob['proto'] = 1
bm = bmesh.new()
r = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.09, radius2=0.07, depth=4.2)
for v in r['verts']: v.co.z += 2.1
nl = len(bm.faces)
r = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.28)
for v in r['verts']: v.co.z += 4.35
for i, fc in enumerate(bm.faces): fc.material_index = 0 if i < nl else 1
me = bpy.data.meshes.new('P_lamp'); bm.to_mesh(me); bm.free()
for m in (MATS['lamp'], MATS['bulb']): me.materials.append(m)
ob = bpy.data.objects.new('P_lamp', me); CP.objects.link(ob); ob['proto'] = 1
for ob in CP.objects: ob.location.x = -2000

# ---------- report and export
for me in bpy.data.meshes:
    if me.color_attributes:
        me.color_attributes.active_color = me.color_attributes[0]; me.color_attributes.render_color_index = 0
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == 'MESH')
print('objects', len(bpy.data.objects), 'buildings', len(CB.objects), 'triangles', tris, 'roofs', STATS, ERR[:3])
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('park.blend'), compress=True)
kw = dict(filepath=os.path.abspath('park.glb'), export_format='GLB', export_extras=True, export_apply=True, export_image_format='JPEG', export_jpeg_quality=82)
try: bpy.ops.export_scene.gltf(**kw, export_vertex_color='ACTIVE')
except TypeError: bpy.ops.export_scene.gltf(**kw, export_colors=True)
