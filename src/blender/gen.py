"""Build a park's 3D map model in Blender (headless) and export it as park.glb.

Usage, from src/blender:   python3 gen.py [../../parks/<park-id>]      (needs: pip install bpy shapely)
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
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
sys.path.insert(0, '..')
from load import load, source, rides

PARK = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else '../../parks/epic-universe')
MODEL = json.load(open(os.path.join(PARK, 'model.json'), encoding='utf-8'))
if os.path.exists(os.path.join(PARK, 'props.json')): MODEL.update({k: v for k, v in json.load(open(os.path.join(PARK, 'props.json'), encoding='utf-8')).items() if k in ('props', 'spinRides')})
FOOT = {}
fp = os.path.join(PARK, 'footprints.json')
if os.path.exists(fp):
    # keyed by data.txt first point; two buildings can share a first corner (Battle at the Ministry and Le Cirque
    # Arcanus), so keep every ring and pick the one whose centre is nearest the data.txt outline's centre
    # an entry can also carry holes (inner rings of an OSM multipolygon: open courtyards) and ref (OSM ref of an unnamed building)
    for b in json.load(open(fp, encoding='utf-8'))['buildings']: FOOT.setdefault(tuple(b['first']), []).append(b)
F, PTS = load(source(PARK, 'data.txt'))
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
def soft(c, top=0.8):
    """A pale roof kept below white: a big flat deck in full sun would glare and lose its edges."""
    k = max(c); return c if k <= top else tuple(v * top / k for v in c)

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
# night-lit stone (pack special nightWash): same look by day; the app adds a coloured floodlight glow after dark
mat('MAT_wash', None, (1, 1, 1, 1), rough=0.78)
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
def clean_line(p, d=0.3):
    """Like clean, for a walkway line: a closed loop keeps its last point, so its closing segment is drawn too."""
    q = []
    for v in p:
        if not q or math.dist(q[-1], v) > d: q.append(tuple(v))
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
        if inside(x, y, l['p']): return lkey(l['n'])
    return ''
def lkey(n): return n if n in MODEL['lands'] else n.split(' ')[-1]   # a land's key in model.json: its whole name, else the last word
def colls(n):
    c = bpy.data.collections.new(n); scene.collection.children.link(c); return c
CB = colls('COL_Buildings'); CG = colls('COL_Ground'); CP = colls('COL_Props')

class Mesh:
    """bmesh with a per-face colour: faces are added with a colour, loop colours are filled at the end,
    darkened a little toward the ground (contact shading)."""
    def __init__(self):
        self.bm = bmesh.new(); self.id = self.bm.faces.layers.int.new('id'); self.col = []; self.uv = {}; self.mat = 0   # material slot for faces added without one
        self.loose = 0   # height above which corners closer than 25 cm become one, for big roofs seen from afar
    def face(self, vs, c, want=None, uv=None, mat=None):
        bm = self.bm
        if len(vs) < 3: return None   # a roof level that has shrunk to a line
        if want is not None:
            ax, ay, az = (vs[1][i] - vs[0][i] for i in range(3)); bx, by, bz = (vs[2][i] - vs[0][i] for i in range(3))
            n = (ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx)
            if n[0] * want[0] + n[1] * want[1] + n[2] * want[2] < 0:
                vs = vs[::-1]; uv = uv[::-1] if uv else uv
        try: f = bm.faces.new([bm.verts.new(v) for v in vs])
        except ValueError: return None
        f.smooth = False; f.material_index = self.mat if mat is None else mat; f[self.id] = len(self.col); self.col.append(c)   # by number: a face can change while faces are joined
        if uv: self.uv[f[self.id]] = uv
        return f
    def join(self):
        """Neighbouring faces in one plane and one colour become one face: the same picture from fewer triangles."""
        bm = self.bm; I = self.id
        for near, turn in ((.99999, .002),) + (((.9985, .055),) if self.loose else ()):   # loose: roofs of big buildings, where planes 3 degrees apart count as one
            bm.normal_update()
            same = lambda a, b: a.material_index == b.material_index and a[I] not in self.uv and b[I] not in self.uv and a.normal.dot(b.normal) > near and max(abs(p - q) for p, q in zip(self.col[a[I]], self.col[b[I]])) < .004
            ed = [e for e in bm.edges if len(e.link_faces) == 2 and same(*e.link_faces) and (turn < .01 or min(v.co.z for v in e.verts) > self.loose and abs(e.link_faces[0].normal.z) > .1)]; es = set(ed)
            for e in bm.edges: e.smooth = e in es
            if ed: bmesh.ops.dissolve_limit(bm, angle_limit=turn, use_dissolve_boundaries=False, verts=list({v for e in ed for v in e.verts}), edges=ed, delimit={'SHARP', 'MATERIAL'})
    def finish(self, name, mats, props=None, col=None, ao=True, uvs=0):
        bm = self.bm
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
        if self.loose: bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if v.co.z > self.loose], dist=.25)
        if not uvs: self.join()
        cl = bm.loops.layers.color.new('Col'); ul = bm.loops.layers.uv.new('UVMap') if (uvs or self.uv) else None
        for f in bm.faces:
            c = self.col[f[self.id]]; uv = self.uv.get(f[self.id])
            for lp in f.loops:
                z = lp.vert.co.z; k = (0.74 + 0.26 * min(1.0, max(0.0, z) / 3.0)) if ao else 1.0
                lp[cl] = (c[0] * k, c[1] * k, c[2] * k, 1.0)
            if uv:
                for lp, t in zip(f.loops, uv): lp[ul].uv = t
            elif ul and uvs:
                for lp in f.loops: lp[ul].uv = ((lp.vert.co.x + lp.vert.co.y * 0.3) / uvs, (lp.vert.co.z + lp.vert.co.y * 0.7) / uvs)
        bm.faces.layers.int.remove(self.id); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        if me.color_attributes:
            me.color_attributes.active_color = me.color_attributes[0]; me.color_attributes.render_color_index = 0
        for m in mats: me.materials.append(m)
        ob = bpy.data.objects.new(name, me); (col or scene.collection).objects.link(ob)
        for k, v in (props or {}).items(): ob[k] = v
        return ob

DOORS = {'on': False, 'plan': [], 'walk': None}   # doors of the building being drawn (plan_doors) and the walkway points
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
    """UVs (bottom-left, bottom-right, top-right, top-left) of atlas cell k in the 4 x 4 window atlas; 16 to 19 are the four
    quarters of its last cell (doors and the shop window, see windows.py)."""
    e = 0.004
    if k > 15: a, b = (6 + k % 2) / 8, (6 + (k - 16) // 2) / 8; return [(u, 1 - v) for u, v in ((a + e, b + .125 - e), (a + .125 - e, b + .125 - e), (a + .125 - e, b + e), (a + e, b + e))]
    cx, cy = k % 4, k // 4
    u0, u1 = cx / 4 + e, (cx + 1) / 4 - e; v1, v0 = 1 - cy / 4 - e, 1 - (cy + 1) / 4 + e
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]

def strata_rows(z0, z1, st):
    """Wall colour bands for terraced rockwork (pack strata: soil/brick colours, band height, grass lip on top).
    A generic layered-earth look; not traced from any building."""
    cols = [hexc(c) for c in st['colors']]; band = st.get('band', 1.2); lip = min(st.get('lip', 0.6), (z1 - z0) / 3)
    rows = [(z1 - lip, z1, hexc(st['grass']))]; z = z1 - lip; k = 0
    while z > z0 + 1e-3:
        a = max(z0, z - band); rows.append((a, z, cols[k % len(cols)])); z = a; k += 1
    return rows

def merlons(M, A, Bp, z, c, w=0.9, gap=0.9, hgt=1.0, d=0.6):
    """Battlements along the top of one wall edge (generic castle look)."""
    L = math.dist(A, Bp); dx, dy = (Bp[0] - A[0]) / L, (Bp[1] - A[1]) / L; o = (dy, -dx); ang = math.atan2(dy, dx)
    n = int((L - gap) // (w + gap))
    for i in range(n):
        u = (L - (n * w + (n - 1) * gap)) / 2 + i * (w + gap) + w / 2
        box(M, A[0] + dx * u - o[0] * d / 2, A[1] + dy * u - o[1] * d / 2, w / 2, d / 2, z, z + hgt, c, ang)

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
    ops = []; body = hexc(pal.get('showWall', pal['wall'])); pl = ST['plinth']
    if not show: return ops
    n = int(L // 8) if ST.get('panels', True) else 0   # style.panels false: no upright joints (a big park saves its triangles for the fronts)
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
    top = h - ST['coping'] - 0.5; pl = fac.get('plinth', ST['plinth'])
    for (k, z, fh) in floors:
        if k == 0 and fac.get('shop'):
            w, wh, bay, cl, z0 = 3.2, 3.2, max(fac['bay'], 4.2), [7], pl + 0.05
        else:
            w, wh, bay = fac['w'], fac['h'], fac['bay']
            cl = [fac['floor1']] if (k == 1 and 'floor1' in fac) else cells
            z0 = z + (pl + 0.4 if k == 0 else fac.get('sill', 0.6))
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

def add_windows(M, A, Bp, wins, z0=0.0):
    """Flat window quads 5 cm in front of the wall, textured from the atlas (frames, bars, shutters,
    reveal shadow and glass reflection are painted, which costs one quad per window). Shop windows go only where guests
    walk past, a door takes the place of the window behind it, and a wall nobody walks past keeps fewer windows."""
    L = math.dist(A, Bp)
    dx, dy = (Bp[0] - A[0]) / L, (Bp[1] - A[1]) / L; o = (dy, -dx)
    def P(u, z): return (A[0] + dx * u + o[0] * 0.05, A[1] + dy * u + o[1] * 0.05, z)
    if z0 > 0: wins = [w for w in wins if w[2] > z0 + 0.3]   # a block that rises out of a roof: nothing below it
    elif DOORS['on']:
        at = lambda u: (A[0] + dx * u, A[1] + dy * u); seen = [walk_near(at(L * t), o) is not None for t in ((.5,) if L < 4 else (.15, .5, .85))]; keep = []
        gaps = [(u - d['w'] / 2 - .15, u + d['w'] / 2 + .15) for d in DOORS['plan'] for u in [(d['at'][0] - A[0]) * dx + (d['at'][1] - A[1]) * dy] if abs((d['at'][0] - A[0]) * o[0] + (d['at'][1] - A[1]) * o[1]) < .2 and d['n'][0] * o[0] + d['n'][1] * o[1] > .9 and -d['w'] < u < L + d['w']]
        low = sorted({w[0] for w in wins if w[2] < 3})
        for w in wins:
            if w[2] < 3:
                if any(w[0] < b_ and w[1] > a_ for a_, b_ in gaps): continue
                if w[4] == 7:
                    if walk_near(at((w[0] + w[1]) / 2), o) is None: continue
                    w = (*w[:4], 19)
                elif not any(seen) and low.index(w[0]) % 2: continue
            keep.append(w)
        wins = keep
    for (u0, u1, z0, z1, k) in wins:
        M.face([P(u0, z0), P(u1, z0), P(u1, z1), P(u0, z1)], (1, 1, 1), (o[0], o[1], 0), cell_uv(k), 1)

def wall_rows(z0, z1, wc, bc, tc, fac, floors, bands):
    if not bands: return [(z0, z1, wc)]
    pl = fac.get('plinth', ST['plinth'])
    rows = [(z0, min(z1, pl), bc), (max(pl, z1 - ST['coping']), z1, tc)]
    if fac.get('courses'):   # string courses: a trim band at each floor line
        rows += [(z - 0.3, z, tc) for (k, z, fh) in floors if k >= 1]
    rows.append((min(z1, pl), max(pl, z1 - ST['coping']), wc))
    return rows

def prism_walls(M, ring, z0, z1, pal, show, bands=True, seed=0, front=None):
    """front: (point, radius) for a show building whose public face is themed: wall edges with their middle
    within radius of point get the land's walls and windows, the rest is the plain show box (land showWall)."""
    wc = hexc(pal['wall']); bc = hexc(pal['base']); tc = hexc(pal['trim'])
    fac = pal.get('facade') or {}
    floors = floors_for(z1, fac) if fac.get('cells') else []
    rows = strata_rows(z0, z1, pal['strata']) if pal.get('strata') else wall_rows(z0, z1, wc, bc, tc, fac, floors, bands)
    windowed = fac.get('cells') and (not show or fac.get('showFacade'))
    if show and not front and not windowed and pal.get('showWall') and not pal.get('strata'):   # plain show building
        sw = hexc(pal['showWall']); rows = wall_rows(z0, z1, sw, mul(sw, 0.9), mul(sw, 1.04), {}, [], bands)
    if front:
        sw = hexc(pal.get('showWall', pal['wall'])); rows_box = wall_rows(z0, z1, sw, mul(sw, 0.9), mul(sw, 1.04), {}, [], bands)
    n = len(ring)
    if front and len(front) < 3: front = (front[0], front[1], False)
    all_rows = rows
    for i in range(n):
        A, Bp = ring[i], ring[(i + 1) % n]
        L = math.dist(A, Bp); rows = all_rows
        if ST.get('plainBack') and L > .05 and not front and len(rows) > 1 and not pal.get('strata') and walk_near(((A[0] + Bp[0]) / 2, (A[1] + Bp[1]) / 2), ((Bp[1] - A[1]) / L, (A[0] - Bp[0]) / L)) is None:
            wall(M, A, Bp, z0, z1, [], rows[-1:]); continue   # nobody walks past this wall: one plain face
        if front:
            mid = ((A[0] + Bp[0]) / 2, (A[1] + Bp[1]) / 2); themed = math.dist(mid, front[0]) <= front[1]
            if themed:
                M.mat = 2 if pal.get('nightWash') else 0
                wall(M, A, Bp, z0, z1, [], rows)
                if front[2] and L > 2.0: merlons(M, A, Bp, z1, tc)
                M.mat = 0
                if fac.get('cells') and L > 1.5: add_windows(M, A, Bp, windows_for(L, z1, fac, floors, seed * 1000 + i), z0)
            else:
                wall(M, A, Bp, z0, z1, openings(L, z1, pal, True) if L > 1.5 else [], rows_box)
            continue
        houses = fac.get('houses')
        if houses and windowed and L > houses['w'] * 1.5:
            # a long street front drawn as several town houses side by side: each its own wall tone, with a joint between
            k = max(2, round(L / houses['w'])); r = random.Random(seed * 77 + i); last = None
            for j in range(k):
                a, b = ((A[0] + (Bp[0] - A[0]) * t, A[1] + (Bp[1] - A[1]) * t) for t in (j / k, (j + 1) / k))
                c = r.choice([q for q in houses['walls'] if q != last] or houses['walls']); last = c; hc = hexc(c)
                wall(M, a, b, z0, z1, [(0, 0.12, ST['plinth'], z1 - 0.5, 0.1, mul(hc, 0.6))] if j else [], wall_rows(z0, z1, hc, bc, tc, fac, floors, bands))
                f2 = dict(fac, cells=[r.choice(fac['cells'])]); add_windows(M, a, b, windows_for(L / k, z1, f2, floors, seed * 1000 + i * 20 + j), z0)
            continue
        ops = openings(L, z1, pal, show and not windowed) if L > 1.5 else []
        wall(M, A, Bp, z0, z1, ops, rows)
        if windowed and L > 1.5: add_windows(M, A, Bp, windows_for(L, z1, fac, floors, seed * 1000 + i), z0)

# ---------- buildings
HT = MODEL['heights']; GH = MODEL['ghost']; LP = MODEL['lands']; SP = MODEL.get('special', {})
def height(name, a):
    if name in HT: return HT[name]
    for lim, h in MODEL['defaultHeights']:
        if a <= lim: return h
    return MODEL['defaultHeights'][-1][1]
def palette(L, name, seed=0, big=False, at=None):
    p = dict(LP.get(L) or LP[''])
    for z in p.get('zones', []):   # a themed area inside a land (pack zones: near, r, palette overrides; area estimated)
        if at and math.dist(at, z['near']) <= z['r']: p.update({k: v for k, v in z.items() if k not in ('near', 'r', 'name', '_about')})
    p.update(SP.get(name, {}))
    if seed:
        # small, repeatable tone shifts so neighbouring buildings of one land don't merge into one mass
        r = random.Random(seed); kw = 1 + r.uniform(-0.035, 0.035); kr = 1 + r.uniform(-0.06, 0.06)
        if p.get('roofAlt') and r.random() < p.get('roofAltShare', 0) and not big: p['roof'] = p['roofAlt']
        if p.get('wallAlt') and r.random() < p.get('wallAltShare', 0) and not big: p['wall'] = p['wallAlt']
        for k, kk in (('wall', kw), ('roof', kr)):
            c = hexc(p[k]); p[k] = '#%02x%02x%02x' % tuple(max(0, min(255, round(v * 255 * kk))) for v in c)
    return p

STATS = {}; ERR = []
def roof(M, ring, h, style, a, pal, conv):
    """Roof over the top ring at height h. Pitched styles use an inset that must stay inside the footprint;
    anything that fails falls back to a flat roof with a parapet."""
    rc = hexc(pal['roof']); tc = hexc(pal['trim']); wc = hexc(pal['wall'])
    sq = math.sqrt(a)
    if style == 'thatch' and conv > 0.85:
        # round hut: a wide conical thatch roof with an overhang, in two layers (pack roofStyle thatch; generic shape)
        n = len(ring); cx = sum(q[0] for q in ring) / n; cy = sum(q[1] for q in ring) / n
        rr = math.sqrt(a / math.pi); rise = pal.get('thatchRise', 1.05) * rr + 0.8; ov = pal.get('thatchOver', 0.8)
        ex = lambda q, k: (cx + (q[0] - cx) * k, cy + (q[1] - cy) * k)
        k0 = (rr + ov) / rr; prof = [(k0, h - 0.6), (k0, h - 0.3), (k0 * 0.93, h + rise * 0.25), (k0 * 0.72, h + rise * 0.52), (k0 * 0.42, h + rise * 0.74), (0.26, h + rise * 0.86), (0.24, h + rise * 0.98), (0.34, h + rise * 1.12)]
        for (ka, za), (kb, zb) in zip(prof, prof[1:]):   # bulging thatch that narrows to a bound neck with a flared top
            for i in range(n):
                A, Bp = ring[i], ring[(i + 1) % n]
                M.face([(*ex(A, ka), za), (*ex(Bp, ka), za), (*ex(Bp, kb), zb), (*ex(A, kb), zb)], mul(rc, (0.92 if i % 2 else 1.0) * (0.86 if kb == 0.24 else 1.0)), (A[0] + Bp[0] - 2 * cx, A[1] + Bp[1] - 2 * cy, 0.6))
        M.face([(*ex(q, 0.34), h + rise * 1.12 - 0.01) for q in ring], mul(rc, 0.5), (0, 0, 1))
        STATS[style] = STATS.get(style, 0) + 1; return h + rise
    if style == 'thatch': style = 'steep'
    if style == 'hipped' and full_roof(M, ring, h, a, pal): STATS[style] = STATS.get(style, 0) + 1; return h
    if style == 'steep':
        if steep_roof(M, ring, h, a, pal): STATS[style] = STATS.get(style, 0) + 1; return h
        tries = []
    else:
        if conv < 0.78: style = 'flat'
        elif conv < 0.93 and style in ('hip', 'lowhip'): sq *= 0.55
        tries = [{'hip': (min(5.0, 0.28 * sq), min(5.0, 0.32 * sq)), 'mansard': (min(1.6, 0.12 * sq), 3.0), 'lowhip': (min(2.5, 0.18 * sq), 1.6)}[style]] if style != 'flat' else []
    for th, dp in tries:
        tmp = bmesh.new(); vs = [tmp.verts.new((x, y, h)) for x, y in ring]
        try:
            top = tmp.faces.new(vs); tmp.normal_update()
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
    rc = soft(rc)
    if ST.get('plainBack') and not any(math.dist(A, Bp) > .05 and walk_near(((A[0] + Bp[0]) / 2, (A[1] + Bp[1]) / 2), ((Bp[1] - A[1]) / math.dist(A, Bp), (A[0] - Bp[0]) / math.dist(A, Bp))) is not None for A, Bp in zip(ring, ring[1:] + ring[:1])):
        M.face([(x, y, h) for x, y in ring], rc, (0, 0, 1)); return h   # no walk passes this building: a plain roof without an edge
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
    inn = [q for q in shrink(ring, .4) if area(q) > 2] if a > 60 and len(ring) > 3 else []   # an outline with a very short wall somewhere: the same edge, cut to shape instead of moved in corner by corner
    if inn:
        d = min(ST['parapet'], 0.12 * sq); lp = [[Vector((x, y, 0)) for x, y in r] for r in [list(ring)] + inn]; pts = [v for r in lp for v in r]
        for t in tessellate_polygon(lp): M.face([(pts[i].x, pts[i].y, h) for i in t], tc, (0, 0, 1))
        for I in inn:
            for A, Bp in zip(I, I[1:] + I[:1]): M.face([(*A, h), (*A, h - d), (*Bp, h - d), (*Bp, h)], mul(wc, 0.86), (-(Bp[1] - A[1]), Bp[0] - A[0], 0))
            M.face([(x, y, h - d) for x, y in I], rc, (0, 0, 1))
        STATS['flat'] = STATS.get('flat', 0) + 1; return h
    M.face([(x, y, h) for x, y in ring], rc, (0, 0, 1)); return h

def fit_rects(ring, a, most=4, cell=0.5, holes=(), minside=3.0, share=0.07):
    """Rectangles that fit inside the footprint, for roof masses: the ring is gridded (cell metres) along its
    minimum-area-rectangle axes and the largest all-inside rectangle is taken again and again (no overlaps),
    while it covers at least 7 % of the area. Returns [(centre, long-axis unit vector, half length, half width)]."""
    hp = hull([tuple(v) for v in ring]); best = None
    for i in range(len(hp)):
        A, Bp = hp[i], hp[(i + 1) % len(hp)]; L = math.dist(A, Bp)
        if L < 1e-6: continue
        ux, uy = (Bp[0] - A[0]) / L, (Bp[1] - A[1]) / L
        us = [p[0] * ux + p[1] * uy for p in hp]; vs = [-p[0] * uy + p[1] * ux for p in hp]
        ar = (max(us) - min(us)) * (max(vs) - min(vs))
        if best is None or ar < best[0]: best = (ar, ux, uy, min(us), min(vs), max(us), max(vs))
    _, ux, uy, u0, v0, u1, v1 = best
    W = (u0, v0); nu = int((u1 - u0) / cell) + 1; nv = int((v1 - v0) / cell) + 1
    XY = lambda u, v: (u * ux - v * uy, u * uy + v * ux)
    ins = {}
    def pin(i, j):
        if (i, j) not in ins:
            q = XY(u0 + i * cell, v0 + j * cell); ins[(i, j)] = inside(*q, ring) and not any(inside(*q, hl) for hl in holes)
        return ins[(i, j)]
    G = [[pin(i, j) and pin(i + 1, j) and pin(i, j + 1) and pin(i + 1, j + 1) for i in range(nu)] for j in range(nv)]
    out = []
    while len(out) < most:
        bestr = None; hgt = [0] * nu
        for j in range(nv):
            for i in range(nu): hgt[i] = hgt[i] + 1 if G[j][i] else 0
            st = []
            for i in range(nu + 1):
                hh = hgt[i] if i < nu else 0; start = i
                while st and st[-1][1] >= hh:
                    s0, sh = st.pop(); ar = sh * (i - s0)
                    if sh and (bestr is None or ar > bestr[0]) and min(sh, i - s0) * cell >= minside: bestr = (ar, s0, i, j - sh + 1, j + 1)
                    start = s0
                st.append((start, hh))
        if not bestr or bestr[0] * cell * cell < max(20.0, share * a): break
        _, i0, i1, j0, j1 = bestr
        for j in range(j0, j1):
            for i in range(i0, i1): G[j][i] = False
        ua, ub, va, vb = u0 + i0 * cell, u0 + i1 * cell, v0 + j0 * cell, v0 + j1 * cell
        c = XY((ua + ub) / 2, (va + vb) / 2); hl, hw = (ub - ua) / 2, (vb - va) / 2
        out.append((c, (ux, uy), hl, hw) if hl >= hw else (c, (-uy, ux), hw, hl))
    return out

def steep_roof(M, ring, h, a, pal):
    """Steep slate roofs for village buildings: a dark flat deck over the exact OSM ring and, on it, one hipped
    roof with a real ridge over each large rectangle that fits inside (fit_rects), so an irregular footprint
    reads as a cluster of roofs; stone chimneys from the pack's chimneys. Generic, illustrative shapes."""
    rects = fit_rects(ring, a)
    if not rects or sum(4 * r[2] * r[3] for r in rects) < 0.35 * a: return False
    rc0 = hexc(pal['roof']); tc = hexc(pal['trim'])
    M.face([(x, y, h) for x, y in ring], mul(rc0, 0.8), (0, 0, 1))
    ch = pal.get('chimneys'); nch = max(1, min(ch.get('max', 2), int(a // ch.get('area', 200)))) if ch else 0
    for k, ((cx, cy), (ux, uy), hl, hw) in enumerate(rects):
        rc = mul(rc0, (1.0, 0.94, 1.05, 0.97)[k % 4]); vx, vy = -uy, ux
        rise = min(pal.get('roofRise', 8.0), 1.25 * hw); rl = max(0.0, hl - hw * 0.55)
        P = lambda u, v, z: (cx + ux * u + vx * v, cy + uy * u + vy * v, z)
        c0 = [P(-hl, -hw, h), P(hl, -hw, h), P(hl, hw, h), P(-hl, hw, h)]
        r0, r1 = P(-rl, 0, h + rise), P(rl, 0, h + rise)
        M.face([c0[0], c0[1], r1, r0], rc, (0, 0, 1)); M.face([c0[2], c0[3], r0, r1], mul(rc, 0.9), (0, 0, 1))
        M.face([c0[1], c0[2], r1], mul(rc, 0.95), (0, 0, 1)); M.face([c0[3], c0[0], r0], mul(rc, 0.85), (0, 0, 1))
        for (p, q) in ((c0[0], c0[1]), (c0[1], c0[2]), (c0[2], c0[3]), (c0[3], c0[0])):   # eave board
            M.face([p, q, (q[0], q[1], h - 0.3), (p[0], p[1], h - 0.3)], mul(tc, 0.9), None)
        if k < nch and hl > 2.5:
            c = hexc(ch.get('color', pal['base'])); x, y, _ = P(rl * 0.8 if k % 2 == 0 else -rl * 0.8, hw * 0.35, 0)
            box(M, x, y, ch.get('w', 1.1) / 2, ch.get('d', 0.8) / 2, h, h + rise + ch.get('above', 1.6), c, math.atan2(uy, ux), mul(c, 0.7))
    return True

def box(M, cx, cy, hw, hd, z0, z1, c, ang=0.0, top=None):
    """Upright box centred on (cx, cy), half sizes hw x hd, turned by ang; top face colour top (or c)."""
    ca, sa = math.cos(ang), math.sin(ang)
    q = [(cx + ca * x - sa * y, cy + sa * x + ca * y) for x, y in ((-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd))]
    for i in range(4):
        a, b = q[i], q[(i + 1) % 4]
        M.face([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], mul(c, 0.92 if i % 2 else 1.0), ((b[1] - a[1]), -(b[0] - a[0]), 0))
    M.face([(x, y, z1) for x, y in q], top or mul(c, 1.06), (0, 0, 1))

def tower(M, x, y, r, z0, z1, cone, wc, tc, rc, sides=8):
    """Round (8-sided) turret with a conical roof and a finial (pack special towers; generic shape)."""
    P = lambda k, rr, z: (x + rr * math.cos(2 * math.pi * k / sides + 0.4), y + rr * math.sin(2 * math.pi * k / sides + 0.4), z)
    if cone <= 0:
        # castle tower with a flat top and battlements on a corbelled rim (generic shape)
        e = r + 0.45
        for k in range(sides):
            wall(M, P(k, r, 0)[:2], P(k + 1, r, 0)[:2], z0, z1 - 1.2, [], [(z0, z0 + 0.6, mul(wc, 0.82)), (z0 + 0.6, z1 - 1.2, wc)])
            wall(M, P(k, e, 0)[:2], P(k + 1, e, 0)[:2], z1 - 1.2, z1, [], [(z1 - 1.2, z1, tc)])
            M.face([P(k, r, z1 - 1.2), P(k + 1, r, z1 - 1.2), P(k + 1, e, z1 - 1.2), P(k, e, z1 - 1.2)], mul(tc, 0.7), (0, 0, -1))
            merlons(M, P(k, e, 0)[:2], P(k + 1, e, 0)[:2], z1, tc, w=min(0.9, math.dist(P(k, e, 0), P(k + 1, e, 0)) * 0.45), gap=0.4, d=0.5)
        M.face([P(k, e, z1) for k in range(sides)], mul(rc, 0.9), (0, 0, 1))
        return
    for k in range(sides):
        wall(M, P(k, r, 0)[:2], P(k + 1, r, 0)[:2], z0, z1, [], [(z0, z0 + 0.6, mul(wc, 0.82)), (z0 + 0.6, z1 - 0.5, wc), (z1 - 0.5, z1, tc)])
        e = r * 1.12
        M.face([P(k, e, z1), P(k + 1, e, z1), (x, y, z1 + cone)], mul(rc, 1.0 if k % 2 else 0.88), None)
        M.face([P(k, r, z1 - 0.01), P(k + 1, r, z1 - 0.01), P(k + 1, e, z1), P(k, e, z1)], mul(tc, 0.9), None)
    box(M, x, y, 0.06, 0.06, z1 + cone - 0.2, z1 + cone + 1.2, mul(tc, 0.8))

def windmill(M, x, y, z0, z1, sail, ang, wood, dark):
    """Generic timber mill on a building (pack special windmill): tapered 8-sided tower from the roof, a cap and
    four lattice sails facing ang (degrees on the map). Spot, size and facing are estimates."""
    sides = 8; r0, r1 = 3.0, 2.0
    P = lambda k, rr, z: (x + rr * math.cos(2 * math.pi * k / sides), y + rr * math.sin(2 * math.pi * k / sides), z)
    for k in range(sides):
        zm = (z0 + z1) / 2
        for (za, zb, ra, rb, cc) in ((z0, zm, r0, (r0 + r1) / 2, wood), (zm, z1, (r0 + r1) / 2, r1, mul(wood, 0.92))):
            q = [P(k, ra, za), P(k + 1, ra, za), P(k + 1, rb, zb), P(k, rb, zb)]
            M.face(q, mul(cc, 1.0 if k % 2 else 0.86), (math.cos(2 * math.pi * (k + 0.5) / sides), math.sin(2 * math.pi * (k + 0.5) / sides), 0))
        M.face([P(k, r1 * 1.2, z1), P(k + 1, r1 * 1.2, z1), (x, y, z1 + 2.6)], mul(dark, 1.0 if k % 2 else 0.85), None)
    a = math.radians(ang); fx, fy = math.cos(a), math.sin(a); sx, sy = -fy, fx
    hx, hy, hz = x + fx * (r1 + 0.6), y + fy * (r1 + 0.6), z1 + 0.6
    box(M, x + fx * (r1 + 0.3), y + fy * (r1 + 0.3), 0.5, 0.25, z1 - 0.2, z1 + 1.0, dark, a)
    fire = []   # flame spots along the sail lattices, in three.js axes (x, up, map y); the app lights them at night
    for k in range(4):
        t = math.pi / 4 + k * math.pi / 2; ux, uz = math.cos(t), math.sin(t)
        for j in range(5):
            s_ = sail * (0.32 + 0.17 * j); q = (hx + sx * ux * s_ + fx * 0.4, hy + sy * ux * s_ + fy * 0.4, hz + uz * s_)
            fire.append([round(q[0], 2), round(q[2], 2), round(-q[1], 2)])
        for (o0, o1, wdt) in ((0.0, sail, 0.18), (sail * 0.25, sail, 1.1)):
            p0 = (hx + sx * ux * o0, hy + sy * ux * o0, hz + uz * o0); p1 = (hx + sx * ux * o1, hy + sy * ux * o1, hz + uz * o1)
            px, pz = -uz * wdt / 2, ux * wdt / 2   # across the arm, in the sail plane
            q = [(p0[0] + sx * px, p0[1] + sy * px, p0[2] + pz), (p1[0] + sx * px, p1[1] + sy * px, p1[2] + pz),
                 (p1[0] - sx * px, p1[1] - sy * px, p1[2] - pz), (p0[0] - sx * px, p0[1] - sy * px, p0[2] - pz)]
            off = 0.0 if wdt < 0.5 else 0.12; th = 0.2 if wdt < 0.5 else 0.06
            fr = [(v[0] + fx * (off + th), v[1] + fy * (off + th), v[2]) for v in q]; bk = [(v[0] + fx * off, v[1] + fy * off, v[2]) for v in q]
            cc = dark if wdt < 0.5 else mul(wood, 0.8)
            M.face(fr, cc, (fx, fy, 0)); M.face(bk, mul(cc, 0.85), (-fx, -fy, 0))
            for j in range(4):
                M.face([bk[j], bk[(j + 1) % 4], fr[(j + 1) % 4], fr[j]], mul(cc, 0.75), None)
    return fire

def needle(M, x, y, z0, z1, r, c, band):
    """Tall tiered spire (pack special needle on a gate): tapered 8-sided shaft with rings, a finial ball."""
    sides = 8; tiers = 5
    for t in range(tiers):
        za = z0 + (z1 - z0) * t / tiers; zb = z0 + (z1 - z0) * (t + 1) / tiers
        ra = r * (1 - 0.8 * t / tiers); rb = r * (1 - 0.8 * (t + 1) / tiers) * (0.82 if t < tiers - 1 else 0.15)
        for k in range(sides):
            a0 = 2 * math.pi * k / sides; a1 = 2 * math.pi * (k + 1) / sides
            M.face([(x + ra * math.cos(a0), y + ra * math.sin(a0), za), (x + ra * math.cos(a1), y + ra * math.sin(a1), za), (x + rb * math.cos(a1), y + rb * math.sin(a1), zb), (x + rb * math.cos(a0), y + rb * math.sin(a0), zb)], mul(c, 1.0 if k % 2 else 0.84), None)
        if t < tiers - 1:
            for k in range(sides):
                a0 = 2 * math.pi * k / sides; a1 = 2 * math.pi * (k + 1) / sides; rr = rb * 1.3
                M.face([(x + rr * math.cos(a0), y + rr * math.sin(a0), zb - 0.35), (x + rr * math.cos(a1), y + rr * math.sin(a1), zb - 0.35), (x + rr * math.cos(a1), y + rr * math.sin(a1), zb), (x + rr * math.cos(a0), y + rr * math.sin(a0), zb)], band, None)
                M.face([(x + rb * math.cos(a0), y + rb * math.sin(a0), zb), (x + rb * math.cos(a1), y + rb * math.sin(a1), zb), (x + rr * math.cos(a1), y + rr * math.sin(a1), zb), (x + rr * math.cos(a0), y + rr * math.sin(a0), zb)], mul(band, 1.1), (0, 0, 1))
    box(M, x, y, 0.3, 0.3, z1 - 0.2, z1 + 0.4, band)

def ring_for(f):
    e = foot_for(f)
    return thin(e['ring']) if e else clean(f['p'])

def foot_for(f):
    """The footprints.json entry of a data.txt building (exact OSM ring, holes, ref), or None."""
    es = FOOT.get(tuple(f['p'][0])); p = f['p']
    if not es: return None
    c = (sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p))
    return min(es, key=lambda e: math.dist(c, (sum(q[0] for q in e['ring']) / len(e['ring']), sum(q[1] for q in e['ring']) / len(e['ring']))))

def dome(M, c, z0, r, drum, col, trim, flat=1.0, seg=16, rings=6):
    """Generic roof dome (pack special domes): a short drum, a ribbed hemisphere and a small finial. flat < 1: a low dome without the finial."""
    cx, cy = c; rz = r * flat
    P = lambda a, rr, z: (cx + rr * math.cos(a), cy + rr * math.sin(a), z)
    for k in range(seg):
        a0 = 2 * math.pi * k / seg; a1 = 2 * math.pi * (k + 1) / seg
        M.face([P(a0, r * 0.92, z0), P(a1, r * 0.92, z0), P(a1, r * 0.92, z0 + drum), P(a0, r * 0.92, z0 + drum)], trim, None)
        M.face([P(a0, r * 0.92, z0 + drum), P(a1, r * 0.92, z0 + drum), P(a1, r, z0 + drum + 0.35), P(a0, r, z0 + drum + 0.35)], mul(trim, 0.9), None)
        for j in range(rings):
            e0 = math.pi / 2 * j / rings; e1 = math.pi / 2 * (j + 1) / rings; zb = z0 + drum + 0.35
            q = [P(a0, r * math.cos(e0), zb + rz * math.sin(e0)), P(a1, r * math.cos(e0), zb + rz * math.sin(e0)), P(a1, r * math.cos(e1), zb + rz * math.sin(e1)), P(a0, r * math.cos(e1), zb + rz * math.sin(e1))]
            if j == rings - 1: q = q[:3]
            shade = (0.78 + 0.3 * math.sin(e1)) * (1.0 if k % 2 else 0.93)
            M.face(q, mul(col, shade), None)
    if flat < 1: return
    top = z0 + drum + 0.35 + r
    for k in range(6):
        a0 = 2 * math.pi * k / 6; a1 = 2 * math.pi * (k + 1) / 6
        M.face([P(a0, 0.18 + r * 0.02, top - 0.1), P(a1, 0.18 + r * 0.02, top - 0.1), (cx, cy, top + r * 0.35)], mul(col, 1.08), None)

def slab(M, poly, z0, z1, st, deck=None, wash=False):
    """Upright block over a CCW polygon with layered strata walls and a grass top (terraces, generic look)."""
    rows = strata_rows(z0, z1, st)
    if wash: M.mat = 2
    for i in range(len(poly)): wall(M, poly[i], poly[(i + 1) % len(poly)], z0, z1, [], rows)
    M.mat = 0
    lo = st.get('lipOut', 0); g_ = hexc(st['grass'])
    if lo:   # rolled grass edge that hangs a little over the wall
        n = len(poly); cx = sum(q[0] for q in poly) / n; cy = sum(q[1] for q in poly) / n; zl = z1 - st.get('lip', .6)
        big = [(x + (x - cx) / math.dist((x, y), (cx, cy)) * lo * 1.41, y + (y - cy) / math.dist((x, y), (cx, cy)) * lo * 1.41) for x, y in poly]
        for i in range(n): a, b, c, d = poly[i], poly[(i + 1) % n], big[(i + 1) % n], big[i]; M.face([(*d, zl), (*c, zl), (*c, z1), (*d, z1)], g_, (d[0] + c[0] - 2 * cx, d[1] + c[1] - 2 * cy, 0))
        poly = big
    M.face([(x, y, z1) for x, y in poly], deck or mul(g_, 0.92), (0, 0, 1))

def rect_poly(c, u, hl, hw):
    (cx, cy), (ux, uy) = c, u; vx, vy = -uy, ux
    return ccw([(cx + ux * a + vx * b, cy + uy * a + vy * b) for a, b in ((-hl, -hw), (hl, -hw), (hl, hw), (-hl, hw))])

def bush(M, x, y, z, r, c, seg=8, rings=5):
    """Round low-poly bush or topiary ball (generic)."""
    for j in range(rings):
        e0 = -math.pi / 2 + math.pi * j / rings; e1 = -math.pi / 2 + math.pi * (j + 1) / rings
        for k in range(seg):
            a0 = 2 * math.pi * k / seg; a1 = 2 * math.pi * (k + 1) / seg
            P = lambda a, e: (x + r * math.cos(e) * math.cos(a), y + r * math.cos(e) * math.sin(a), z + r + r * math.sin(e))
            q = [P(a0, e0), P(a1, e0), P(a1, e1), P(a0, e1)]
            if j == 0: q = [q[0], q[2], q[3]]
            elif j == rings - 1: q = q[:3]
            M.face(q, mul(c, (0.62 + 0.45 * (j + 1) / rings) * (1.0 if k % 2 else 0.93)), None)

def clump(M, x, y, z, r, c, seg=5, turn=0.0):
    """Leafy lump seen from above: the cheap shape for low planting (no underside)."""
    P = lambda k, q, h: (x + r * q * math.cos(turn + 2 * math.pi * k / seg), y + r * q * math.sin(turn + 2 * math.pi * k / seg), z + r * h)
    for k in range(seg):
        n = (math.cos(turn + 2 * math.pi * (k + .5) / seg), math.sin(turn + 2 * math.pi * (k + .5) / seg)); t = 1.0 if k % 2 else .92
        M.face([P(k, 1, 0), P(k + 1, 1, 0), P(k + 1, .74, .72), P(k, .74, .72)], mul(c, .82 * t), (*n, .4)); M.face([P(k, .74, .72), P(k + 1, .74, .72), (x, y, z + r * 1.05)], mul(c, 1.08 * t), (0, 0, 1))

def hiproof(M, c, u, hl, hw, z, rise, col):
    """Small hipped roof over a rectangle (centre c, long axis u, half length/width)."""
    (cx, cy), (ux, uy) = c, u; vx, vy = -uy, ux; rl = max(0.0, hl - hw)
    P = lambda a, b, zz: (cx + ux * a + vx * b, cy + uy * a + vy * b, zz)
    c0 = [P(-hl, -hw, z), P(hl, -hw, z), P(hl, hw, z), P(-hl, hw, z)]; r0, r1 = P(-rl, 0, z + rise), P(rl, 0, z + rise)
    M.face([c0[0], c0[1], r1, r0], col, (0, 0, 1)); M.face([c0[2], c0[3], r0, r1], mul(col, 0.88), (0, 0, 1))
    M.face([c0[1], c0[2], r1], mul(col, 0.95), (0, 0, 1)); M.face([c0[3], c0[0], r0], mul(col, 0.82), (0, 0, 1))

def mushroom(M, x, y, z0, r, cap, dots, stem, seg=20, rings=7):
    """Generic spotted mushroom dome (pack special mushroom): a pale stem drum and a wide cap with round pale
    spots (vertex colours). Spot and size are estimates."""
    P = lambda a, rr, z: (x + rr * math.cos(a), y + rr * math.sin(a), z)
    drum = 0.22 * r; zc = z0 + drum
    spots = [(math.radians(a), math.radians(e)) for a, e in ((20, 30), (110, 28), (200, 32), (290, 30), (65, 62), (245, 64), (0, 88))]
    for k in range(seg):
        a0 = 2 * math.pi * k / seg; a1 = 2 * math.pi * (k + 1) / seg
        M.face([P(a0, r * 0.78, z0), P(a1, r * 0.78, z0), P(a1, r * 0.78, zc), P(a0, r * 0.78, zc)], mul(stem, 1.0 if k % 2 else 0.94), None)
        M.face([P(a0, r * 0.78, zc), P(a1, r * 0.78, zc), P(a1, r * 1.04, zc + 0.25), P(a0, r * 1.04, zc + 0.25)], mul(cap, 0.7), None)
        for j in range(rings):
            e0 = math.pi / 2 * j / rings; e1 = math.pi / 2 * (j + 1) / rings; zb = zc + 0.25
            q = [P(a0, r * 1.04 * math.cos(e0), zb + r * 0.82 * math.sin(e0)), P(a1, r * 1.04 * math.cos(e0), zb + r * 0.82 * math.sin(e0)),
                 P(a1, r * 1.04 * math.cos(e1), zb + r * 0.82 * math.sin(e1)), P(a0, r * 1.04 * math.cos(e1), zb + r * 0.82 * math.sin(e1))]
            if j == rings - 1: q = q[:3]
            M.face(q, mul(cap, (0.8 + 0.25 * math.sin(e1)) * (1.0 if k % 2 else 0.96)), None)
    zb = zc + 0.25   # round pale spots: patches laid just over the cap
    for (sa, se) in spots:
        d = Vector((math.cos(se) * math.cos(sa), math.cos(se) * math.sin(sa), math.sin(se))); t1 = d.orthogonal().normalized(); t2 = d.cross(t1); n = 14
        S = lambda w, k: (lambda q: (x + r * 1.06 * q.x, y + r * 1.06 * q.y, zb + r * 0.84 * max(0.0, q.z)))((d * math.cos(w) + (t1 * math.cos(2 * math.pi * k / n) + t2 * math.sin(2 * math.pi * k / n)) * math.sin(w)).normalized())
        for k in range(n):
            M.face([S(.2, k), S(.2, k + 1), S(.40, k + 1), S(.40, k)], mul(dots, .97), tuple(d)); M.face([S(.2, k), S(.2, k + 1), S(0, 0)], dots, tuple(d))

def stack(M, x, y, w, z0, top, steps, st, ang=0.0, shrink=0.72, wash=False):
    """Stepped mass of square blocks, each set back from the one below, strata walls and grass on every step
    (pack special peak / temple: tall terraced hill or stepped temple; generic, spot and heights estimated)."""
    ca, sa = math.cos(ang), math.sin(ang); hw = w / 2; zs = [z0 + (top - z0) * (k + 1) / steps for k in range(steps)]; za = z0; tops = []
    for k, zb in enumerate(zs):
        sq = ccw([(x + ca * u - sa * v, y + sa * u + ca * v) for u, v in ((-hw, -hw), (hw, -hw), (hw, hw), (-hw, hw))])
        slab(M, sq, za, zb, st, wash=wash); tops.append((zb, hw)); za = zb; hw *= shrink
    return tops

def waterfall(M, x, y, w, z0, z1, ang, c0, c1):
    """Thin falling-water sheet in front of a wall (pack special waterfall at an OSM waterway=waterfall node):
    vertical streaks in two pale water tones. ang: the way the water faces (degrees, map east = 0, north up)."""
    a = math.radians(ang); fx, fy = math.cos(a), -math.sin(a); sx, sy = -fy, fx
    n = 7
    for i in range(n):
        u0 = -w / 2 + w * i / n; u1 = -w / 2 + w * (i + 1) / n; c = c0 if i % 2 else c1
        bulge = 0.25 + 0.15 * math.sin(i * 1.7)
        q = [(x + sx * u0 + fx * bulge, y + sy * u0 + fy * bulge, z0), (x + sx * u1 + fx * bulge, y + sy * u1 + fy * bulge, z0),
             (x + sx * u1, y + sy * u1, z1), (x + sx * u0, y + sy * u0, z1)]
        M.face(q, c, (fx, fy, 0))

def terraced(M, ring, holes, h, pal, sp, seed, keepout=()):
    """Terraced land building (pack special terraces): the exact OSM outer ring and courtyard holes as walls in
    layered strata with a grass lip, a grass deck with the courtyards left open, and stepped grass-topped terraces on
    the rectangles that fit the solid part (keepout: squares left free for the special's peak, castle and dome), with
    round bushes and plain coloured blocks on top. Generic shapes; the terrace heights, blocks and bushes are illustrative."""
    T = sp['terraces']; st = T['strata']; r = random.Random(seed)
    pw = dict(pal, strata=st)
    if T.get('outer'):   # backstage side: plain painted panel walls, layered earth only near the public side (pack strataNear: x, y, radius)
        oc = hexc(T['outer']); near = [(B(q[0], q[1]), q[2]) for q in T.get('strataNear', [])]; srows = strata_rows(0.0, h, st); rows = [(0, .6, mul(oc, .8)), (.6, h - .5, oc), (h - .5, h, mul(oc, 1.25))]
        for i in range(len(ring)):
            A, Bp = ring[i], ring[(i + 1) % len(ring)]; mid = ((A[0] + Bp[0]) / 2, (A[1] + Bp[1]) / 2); L = math.dist(A, Bp); pub = any(math.dist(mid, c) < r_ for c, r_ in near)
            wall(M, A, Bp, 0.0, h, [] if pub else [(L * k / n_ - .1, L * k / n_ + .1, .6, h - .6, .1, mul(oc, .8)) for n_ in [max(1, round(L / 9))] for k in range(1, n_)], srows if pub else rows)
    else: prism_walls(M, ring, 0.0, h, pw, False, seed=seed)
    for k, hl in enumerate(holes): prism_walls(M, hl[::-1], 0.0, h, pw, False, seed=seed + 50 + k)   # CW: walls face the courtyard
    loops = [[Vector((x, y, h)) for x, y in ring]] + [[Vector((x, y, h)) for x, y in hl] for hl in holes]
    flat = [v for lp in loops for v in lp]; gc = hexc(T['deck']) if T.get('deck') else mul(hexc(st['grass']), 0.9)
    for t in tessellate_polygon(loops):
        M.face([tuple(flat[i]) for i in t], gc, (0, 0, 1))
    rects = fit_rects(ring, area(ring), most=T.get('most', 6), holes=holes + list(keepout), minside=T.get('minSide', 7.0), share=T.get('share', 0.03))
    steps = T.get('steps', [5.0, 4.5]); back = T.get('setback', 2.0); seg = T.get('segment', 14.0)
    blocks = [hexc(c) for c in T.get('blocks', [])]; bc = hexc(T.get('bush', '#3f9a3c')); nb = 0
    for k, (c, u, hl_, hw) in enumerate(rects):
        # each rectangle is cut along its length into blocks of a few steps each, so the terraces read as a
        # cluster of stacked blocks rather than one long step
        (cx, cy), (ux, uy) = c, u; vx, vy = -uy, ux; n = max(1, round(2 * hl_ / seg)); sl = hl_ / n
        for i in range(n):
            mc = (cx + ux * (-hl_ + sl * (2 * i + 1)), cy + uy * (-hl_ + sl * (2 * i + 1)))
            z = h; a_, b_ = sl, hw; ns = 1 + r.randrange(min(len(steps), T.get('tall', 2)))
            for j, dz in enumerate(steps[:ns]):
                a_ -= back if (n == 1 or j) else back * 0.5; b_ -= back
                if a_ < 2.5 or b_ < 2.5: break
                slab(M, rect_poly(mc, u, a_, b_), z, z + dz, st, wash=bool(sp.get('nightWash'))); z += dz
            if z == h: continue
            s_ = 1 if i % 2 else -1; mx, my = mc
            bush(M, mx + ux * s_ * a_ * 0.5 + vx * b_ * 0.35, my + uy * s_ * a_ * 0.5 + vy * b_ * 0.35, z, min(1.5, b_ * 0.3), mul(bc, 1 + 0.06 * s_))
            if blocks and a_ > 3.5 and r.random() < 0.6:
                bx, by = mx - ux * s_ * a_ * 0.45 - vx * b_ * 0.3, my - uy * s_ * a_ * 0.45 - vy * b_ * 0.3
                bcol = blocks[nb % len(blocks)]; nb += 1
                box(M, bx, by, 0.9, 0.9, z, z + 1.8, bcol, math.atan2(uy, ux), mul(bcol, 1.12))
    return rects

def clip_half(poly, f, keep):
    """Sutherland-Hodgman: the part of polygon poly where f(point) <= keep (f linear)."""
    out = []
    n = len(poly)
    for i in range(n):
        A, Bp = poly[i], poly[(i + 1) % n]; fa, fb = f(A) - keep, f(Bp) - keep
        if fa <= 0: out.append(A)
        if (fa < 0 < fb) or (fb < 0 < fa):
            t = fa / (fa - fb); out.append((A[0] + (Bp[0] - A[0]) * t, A[1] + (Bp[1] - A[1]) * t))
    return out

def prism(M, poly, z0, z1, rows, top):
    """Plain upright prism over a polygon (CCW) with colour bands and a top face."""
    poly = ccw(poly); n = len(poly)
    for i in range(n): wall(M, poly[i], poly[(i + 1) % n], z0, z1, [], rows)
    M.face([(x, y, z1) for x, y in poly], top, (0, 0, 1))

def arch_gate(M, ring, h, ar, pal):
    """Triumphal-arch gate (pack special arch): solid stone block on the OSM footprint with one round-headed passage
    along the mapped walkway, a cornice and an attic. Plain shapes only: no reliefs, statues or sculpture."""
    (ax, ay), (bx, by) = B(*ar['walk'][0]), B(*ar['walk'][1])
    L = math.dist((ax, ay), (bx, by)); u = ((bx - ax) / L, (by - ay) / L); v = (-u[1], u[0])
    fv = lambda q: (q[0] - ax) * v[0] + (q[1] - ay) * v[1]
    fu = lambda q: (q[0] - ax) * u[0] + (q[1] - ay) * u[1]
    hw = ar.get('open', 4.6) / 2; spring = ar.get('spring', 6.0); top = spring + hw   # crown of the arch
    mx, my = (ax + bx) / 2, (ay + by) / 2
    if ar.get('clip'):   # leave out a part of the outline that is not the arch (pack clip: a line; the walkway's side is kept)
        (cx0, cy0), (cx1, cy1) = B(*ar['clip'][0]), B(*ar['clip'][1])
        side = lambda q: (cx1 - cx0) * (q[1] - cy0) - (cy1 - cy0) * (q[0] - cx0); sg = 1 if side((mx, my)) > 0 else -1
        ring = ccw(clip_half(ring, lambda q: -sg * side(q), 0.0))
    if ar.get('depth'):   # the arch is a slab this deep along the walkway, its outer face through pack face (estimated)
        uf = fu(B(*ar['face'])); lo_, hi_ = (uf - ar['depth'], uf) if fu((mx, my)) < uf else (uf, uf + ar['depth'])
        ring = ccw(clip_half(clip_half(ring, fu, hi_), lambda q: -fu(q), -lo_))
    st = hexc(ar.get('stone', pal['wall'])); dk = mul(st, 0.8); tc = hexc(ar.get('trim', pal['trim']))
    zc = h - ar.get('attic', 3.0)
    rows = [(0, 1.0, dk), (1.0, zc - 0.6, st), (zc - 0.6, zc, tc), (zc, h - 0.3, mul(st, 0.96)), (h - 0.3, h, tc)]
    left = clip_half(ring, fv, -hw); right = clip_half(ring, lambda q: -fv(q), -hw)
    for part in (left, right):
        if len(part) >= 3 and area(part) > 0.5: prism(M, part, 0.0, h, rows, hexc(pal['roof']))
    mid = clip_half(clip_half(ring, fv, hw), lambda q: -fv(q), hw)
    if len(mid) < 3: return
    mrows = [(max(r[0], top), r[1], r[2]) for r in rows if r[1] > top] or [(top, h, st)]
    prism(M, mid, top, h, [(top, max(top, mrows[0][0]), st)] + mrows, hexc(pal['roof']))
    u0 = min(fu(q) for q in mid); u1 = max(fu(q) for q in mid); seg = 10
    P = lambda uu, vv, z: (ax + u[0] * uu + v[0] * vv, ay + u[1] * uu + v[1] * vv, z)
    for k in range(seg):   # the vault under the passage, and the spandrels on both faces
        t0 = math.pi * k / seg; t1 = math.pi * (k + 1) / seg
        v0, z0 = hw * math.cos(t0), spring + hw * math.sin(t0); v1, z1 = hw * math.cos(t1), spring + hw * math.sin(t1)
        M.face([P(u0, v0, z0), P(u1, v0, z0), P(u1, v1, z1), P(u0, v1, z1)], mul(st, 0.7), None)
        for uu, sg in ((u0, -1), (u1, 1)):
            M.face([P(uu, v0, z0), P(uu, v1, z1), P(uu, v1, top), P(uu, v0, top)], st, (u[0] * sg, u[1] * sg, 0))
            # a slim arch band (archivolt) just in front of each face
            e = 0.06 * sg; w = 0.55
            M.face([P(uu + e, v0, z0), P(uu + e, v1, z1), P(uu + e, v1 * (hw + w) / hw, spring + (z1 - spring) * (hw + w) / hw), P(uu + e, v0 * (hw + w) / hw, spring + (z0 - spring) * (hw + w) / hw)], tc, (u[0] * sg, u[1] * sg, 0))
    if ar.get('pilasters'):   # plain pilasters either side of the passage on both faces
        for uu, sg in ((u0, -1), (u1, 1)):
            for vv in (-hw - 1.1, hw + 1.1):
                x, y, _ = P(uu + sg * 0.18, vv, 0); box(M, x, y, 0.2, 0.45, 1.0, zc - 0.6, mul(st, 1.06), ang=math.atan2(u[1], u[0]))
    for vv in (-hw, hw):   # passage side walls up to the springing
        w_ = vv - math.copysign(.03, vv); M.face([P(u0, w_, 0.02), P(u1, w_, 0.02), P(u1, w_, spring), P(u0, w_, spring)], mul(st, 0.78), None)

def pavilion(M, ring, h, pv, pal):
    """Glass pavilion (pack special pavilion): glass walls between slim mullions, a column at each corner and a stone
    cornice with a gilded band; a low attic on the roof. Generic shapes; heights and colours estimated from a photo."""
    gl = hexc(pv.get('glass', '#2f4a5e')); co = hexc(pv.get('column', '#efe7d6')); gd = hexc(pv.get('gold', '#c9a24a'))
    stn = hexc(pv.get('stone', '#e6dccb')); mu = hexc(pv.get('mullion', '#cfc5b0')); zc = h - pv.get('cornice', 2.4)
    n = len(ring); cx = sum(q[0] for q in ring) / n; cy = sum(q[1] for q in ring) / n
    for i in range(n):
        A, Bp = ring[i], ring[(i + 1) % n]; L = math.dist(A, Bp)
        wall(M, A, Bp, 0.0, h, [], [(0, 0.5, mul(stn, 0.85)), (0.5, zc, gl), (zc, zc + 0.4, gd), (zc + 0.4, h - 0.35, stn), (h - 0.35, h, mul(stn, 1.05))])
        if L < 1.0: continue
        dx, dy = (Bp[0] - A[0]) / L, (Bp[1] - A[1]) / L; o = (dy, -dx); k = max(1, round(L / pv.get('bay', 2.4)))
        for j in range(1, k):
            q = (A[0] + dx * L * j / k + o[0] * 0.07, A[1] + dy * L * j / k + o[1] * 0.07)
            box(M, q[0], q[1], 0.08, 0.05, 0.5, zc, mu, ang=math.atan2(dy, dx))
        M.face([(A[0] + o[0] * 0.07, A[1] + o[1] * 0.07, zc * 0.55), (Bp[0] + o[0] * 0.07, Bp[1] + o[1] * 0.07, zc * 0.55), (Bp[0] + o[0] * 0.07, Bp[1] + o[1] * 0.07, zc * 0.55 + 0.14), (A[0] + o[0] * 0.07, A[1] + o[1] * 0.07, zc * 0.55 + 0.14)], mu, o + (0,))
    for i in range(n):   # columns where the outline turns (not on straight runs)
        a0, a1, a2 = ring[i - 1], ring[i], ring[(i + 1) % n]
        t = abs(math.atan2(a2[1] - a1[1], a2[0] - a1[0]) - math.atan2(a1[1] - a0[1], a1[0] - a0[0])) % (2 * math.pi)
        if min(t, 2 * math.pi - t) < math.radians(12) or min(math.dist(a0, a1), math.dist(a1, a2)) < 1.5: continue
        d = math.dist(a1, (cx, cy)) or 1; r = pv.get('colR', 0.55); x = a1[0] + (a1[0] - cx) / d * 0.25; y = a1[1] + (a1[1] - cy) / d * 0.25
        for k in range(8):
            P = lambda kk, z: (x + r * math.cos(math.pi * kk / 4), y + r * math.sin(math.pi * kk / 4), z)
            M.face([P(k, 0.02), P(k + 1, 0.02), P(k + 1, zc), P(k, zc)], mul(co, 0.92 if k % 2 else 1.0), (math.cos(math.pi * (k + 0.5) / 4), math.sin(math.pi * (k + 0.5) / 4), 0))
        box(M, x, y, r + 0.2, r + 0.2, zc - 0.5, zc + 0.05, gd)
        box(M, x, y, r + 0.25, r + 0.25, h - 0.1, h + 0.9, gd)   # gilded crest above the cornice at each corner
    tmp = bmesh.new(); top = tmp.faces.new([tmp.verts.new((x, y, h)) for x, y in ring]); tmp.normal_update()
    r_ = bmesh.ops.inset_region(tmp, faces=[top], thickness=pv.get('atticIn', 2.2), depth=0, use_even_offset=True, use_boundary=True)
    for fc in r_['faces']: M.face([tuple(v_.co) for v_ in fc.verts], hexc(pv.get('deck', '#9aa6ae')), (0, 0, 1))
    inner = [(v_.co.x, v_.co.y) for v_ in top.verts]; tmp.free()
    prism(M, inner, h, h + pv.get('attic', 1.0), [(h, h + 0.15, gd), (h + 0.15, h + pv.get('attic', 1.0), stn)], hexc(pv.get('roof', '#b9c3c9')))

def lodge(M, ring, holes, q, pal, name):
    """A big building with many equal rooms, such as a hotel (pack special `lodge`), on the mapped outline: wings of different height, walls,
    roofs, turrets and chimneys. The room fronts (balconies, windows, dormers, gables) are only listed here and drawn by the app
    (src/core/fronts.js), so they cost next to no model size. Returns that list for the building's extras.
    front = look (model.json `fronts`), base = height of the ground storey, floor = height of a storey, floors, bay = width of a room;
    roof = flat, hip or gable, pitch, rise, tidy (steps of the wall up to twice this wide don't show in the roof), eaves, dormers = metres
    between dormers, gables = {every, w, rise, kind} along every long wall; wings = [{box: [x, y, length, width, angle] or ring, ...any of the
    above}], cut out of the outline in that order; blank = [x, y, r] walls without rooms, flat = [x, y, r] walls with windows only,
    shafts = [x, y, w] glazed strips, fronts = [x, y, w, rise, kind] single gables, turrets = [x, y, r, top, cone, z0], chimneys =
    [x, y, w, d, top, angle], crown = [x, y, w, d, h, angle] an open frame on the roof."""
    from shapely.geometry import Point, Polygon
    from shapely.ops import unary_union
    polys = lambda g: [p for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon' and p.area > .05]
    M.loose = 2.0; foot = Polygon(ring, holes).buffer(0); left = foot; parts = []; wc, bc, tc, rc = (hexc(pal[k]) for k in ('wall', 'base', 'trim', 'roof')); fr, gb = [], []
    for w in q.get('wings', []):
        if 'box' in w: x, y, l, d, an = w['box']; an = -math.radians(an); poly = Polygon(rect_poly(B(x, y), (math.cos(an), math.sin(an)), l / 2, d / 2))
        else: poly = Polygon([B(*v) for v in w['ring']]).buffer(0)
        cut = polys(poly.intersection(left))
        if not cut: raise SystemExit(f'model.json special {name!r}: a wing at {w.get("box") or w["ring"][0]} misses its OSM footprint')
        left = left.difference(poly); parts += [[p, dict(q, **w)] for p in cut]
    parts += [[p, dict(q)] for p in polys(left)]
    parts.sort(key=lambda p: -p[0].area)
    for p in parts[:]:   # slivers join the part they touch most
        if p[0].area < q.get('least', 25) and len(parts) > 1:
            m = max((o for o in parts if o is not p), key=lambda o: o[0].buffer(.02).intersection(p[0].boundary).length); g_ = m[0].union(p[0])
            if g_.geom_type == 'Polygon' or len(polys(g_.buffer(.01))) == 1: m[0] = g_ if g_.geom_type == 'Polygon' else polys(g_.buffer(.01))[0]; parts.remove(p)
    top = lambda s: s.get('base', 4) + s['floors'] * s['floor'] + s.get('attic', 0)
    corners = [c for p, _ in parts for r in [p.exterior, *p.interiors] for c in r.coords[:-1]]
    fronts_ = [(B(*v[:2]), v) for v in q.get('fronts', [])]; best = {}; edges = []
    for i, (p, s) in enumerate(parts):
        for no, r in enumerate([p.exterior, *p.interiors]):
            c = [tuple(v) for v in r.coords[:-1]]; c = c if r.is_ccw == (no == 0) else c[::-1]
            for A, Bp in zip(c, c[1:] + c[:1]):
                L = math.dist(A, Bp)
                if L < .02: continue
                u = ((Bp[0] - A[0]) / L, (Bp[1] - A[1]) / L); o = (u[1], -u[0])
                cut = sorted({0.0, L} | {round(t, 4) for v in corners for t in [(v[0] - A[0]) * u[0] + (v[1] - A[1]) * u[1]] if .03 < t < L - .03 and abs((v[0] - A[0]) * o[0] + (v[1] - A[1]) * o[1]) < .03})
                for t0, t1 in zip(cut, cut[1:]):
                    m = Point(A[0] + u[0] * (t0 + t1) / 2 + o[0] * .06, A[1] + u[1] * (t0 + t1) / 2 + o[1] * .06); nb = next((j for j, (g_, _) in enumerate(parts) if j != i and g_.contains(m)), None)
                    if nb is None and foot.buffer(-.02).contains(m): continue
                    edges.append((i, (A[0] + u[0] * t0, A[1] + u[1] * t0), (A[0] + u[0] * t1, A[1] + u[1] * t1), u, o, t1 - t0, nb))
    ox, oy = (round(v) for v in foot.centroid.coords[0]); cm = lambda v: round(v * 100)
    for i, A, Bp, u, o, L, nb in edges:
        s = parts[i][1]; H = top(s); z0 = top(parts[nb][1]) if nb is not None else 0.0
        if z0 > H - .05: continue
        near = lambda k: any(math.dist(B(*v[:2]), ((A[0] + Bp[0]) / 2, (A[1] + Bp[1]) / 2)) < v[2] for v in q.get(k, []))
        fl, base = s['floor'], s.get('base', 4); full = lambda a, b, lo, hi: wall(M, a, b, lo, hi, [], [(0, .6, bc), (.6, 999, wc)])
        k0 = max(0, math.ceil((z0 - base) / fl - .02)); zf = base + k0 * fl; n = s['floors'] - k0; kind = 0 if L < 1.5 or near('blank') or n < 1 else 2 if near('flat') or L < s.get('least_balcony', 3) or s.get('rooms') == 2 else 1
        if not kind: full(A, Bp, z0, H); continue
        full(A, Bp, z0, .6 if nb is None else zf)
        if s.get('attic'): full(A, Bp, base + s['floors'] * fl, H)
        cuts = [(0, L, kind)]
        for v in q.get('shafts', []):
            c = B(*v[:2]); t = (c[0] - A[0]) * u[0] + (c[1] - A[1]) * u[1]; d = abs((c[0] - A[0]) * o[0] + (c[1] - A[1]) * o[1])
            if d < 1.5 and 0 < t < L: a, b = max(0, t - v[2] / 2), min(L, t + v[2] / 2); cuts = [x for x in ((0, a, kind), (a, b, 3), (b, L, kind)) if x[1] - x[0] > .3]
        for a, b, k in cuts:
            P = lambda t: (A[0] + u[0] * t, A[1] + u[1] * t); p0, p1 = P(a), P(b)
            fr += [cm(p0[0] - ox), cm(p0[1] - oy), cm(p1[0] - ox), cm(p1[1] - oy), cm(.6 if nb is None else zf), n, max(1, round((b - a) / s.get('bay', 4))), k + (10 if nb is None else 0)]
        # gables and dormers over this wall
        for c, v in fronts_:
            t = max(v[2] / 2, min(L - v[2] / 2, (c[0] - A[0]) * u[0] + (c[1] - A[1]) * u[1])) if L > v[2] else L / 2; d = math.dist(P(t), c) + max(0, v[2] - L) * .5
            if tuple(v) not in best or d < best[tuple(v)][0]: best[tuple(v)] = (d, P(t), o, H, s)
    def gab(p, o, w, z0, ze, rise, depth, kind): gb.extend([cm(p[0] - ox), cm(p[1] - oy), round(math.degrees(math.atan2(o[1], o[0]))), round(w * 10), round(z0 * 10), round(ze * 10), round(rise * 10), round(depth * 10), kind])
    for v, (d, p, o, H, s) in best.items():
        up = v[5] if len(v) > 5 else 0; e = s.get('eaves', .7); flat = s.get('roof', 'flat') == 'flat'; k = .2 if flat else e - .3; z = H if flat else H - .3
        gab((p[0] + o[0] * k, p[1] + o[1] * k), o, v[2], z, z + up + .3, v[3], v[2] / 2 if flat else (v[3] + up) / s.get('pitch', .6) + 1, v[4])
    for i, (p, s) in enumerate(parts):
        H = top(s); kind = s.get('roof', 'flat'); e = s.get('eaves', .7); pt = s.get('pitch', .6); ext = [tuple(v) for v in p.exterior.coords[:-1]]; ext = ccw(ext)
        if kind == 'flat' or p.interiors:
            pr = s.get('parapet', .9); inn = shrink(ext, .4)   # a pale edge round the roof, level with it
            for a, b in zip(ext, ext[1:] + ext[:1]): wall(M, a, b, H, H + pr, [], [(0, 999, tc)])
            if len(inn) != 1: M.face([(x, y, H + pr) for x, y in ext], rc, (0, 0, 1)); continue
            from mathutils.geometry import delaunay_2d_cdt
            M.face([(x, y, H + pr) for x, y in inn[0]], rc, (0, 0, 1)); pts = [Vector(v) for v in ext + inn[0]]; n = len(ext); m = len(inn[0])
            vs, _, fs, *_ = delaunay_2d_cdt(pts, [(k, (k + 1) % n) for k in range(n)] + [(n + k, n + (k + 1) % m) for k in range(m)], [], 1, 1e-5)
            for f_ in fs:
                c = [sum(vs[k][j] for k in f_) / len(f_) for j in (0, 1)]
                if inside(*c, ext) and not inside(*c, inn[0]): M.face([(vs[k][0], vs[k][1], H + pr) for k in f_], tc, (0, 0, 1))
            continue
        higher = unary_union([g_ for j, (g_, s_) in enumerate(parts) if j != i and top(s_) > H + .5] or [Point(1e6, 1e6).buffer(.1)])
        t_ = s.get('tidy', 0); gs = [p]
        if t_: gs = [v.simplify(.6) for v in polys(p.buffer(-t_, join_style='mitre', mitre_limit=3).buffer(t_, join_style='mitre', mitre_limit=3).intersection(p)) if v.area > 40] or [p]
        if kind == 'gable': gs = [max(gs, key=lambda v: v.area)]
        if sum(v.area for v in gs) < p.area - .5:   # bays that the sloped roof leaves out get a small flat roof with the same overhang
            M.face([(x, y, H) for x, y in ext], rc, (0, 0, 1))
            for v in polys(p.difference(unary_union(gs)).buffer(-.35, join_style='mitre').buffer(.35 + e * .95, join_style='mitre', mitre_limit=2).difference(unary_union([o.buffer(.05) for j, (o, s_) in enumerate(parts) if j != i and top(s_) > H - .1] or [Point(1e6, 1e6).buffer(.1)]))):
                if v.interiors or v.area < 8: continue
                c = ccw([tuple(w) for w in v.simplify(.3).exterior.coords[:-1]]); M.face([(x, y, H + .06) for x, y in c], rc, (0, 0, 1)); M.face([(x, y, H - .26) for x, y in c], mul(tc, .72), (0, 0, -1))
                for a, b in zip(c, c[1:] + c[:1]): wall(M, a, b, H - .26, H + .06, [], [(0, 999, tc)])
        ze = H - .3 if kind == 'hip' else H - e * pt * s.get('swoop', 1); eav = []
        if kind == 'gable':
            r = [tuple(v) for v in gs[0].minimum_rotated_rectangle.exterior.coords[:-1]]; l0, l1 = math.dist(r[0], r[1]), math.dist(r[1], r[2])
            if (l0 < l1) != bool(s.get('across')): r = r[1:] + r[:1]; l0, l1 = l1, l0
            u = ((r[1][0] - r[0][0]) / l0, (r[1][1] - r[0][1]) / l0); v = ((r[2][0] - r[1][0]) / l1, (r[2][1] - r[1][1]) / l1); c = (sum(a[0] for a in r) / 4, sum(a[1] for a in r) / 4); W = l1 / 2; ov = s.get('ends', 1.2); tk = .3
            P = lambda a, b, z: (c[0] + u[0] * a + v[0] * b, c[1] + u[1] * a + v[1] * b, z); zr = H + W * pt; M.face([P(a * (l0 / 2 + ov - .1), b * (W + .25), H - .3) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], mul(tc, .72), (0, 0, -1)); low = s.get('swoop', 1)
            prof = [(0, zr), (W + e, H - e * pt)] if low >= 1 else [(0, zr), (W * .55, zr - W * .55 * pt * 1.25), (W + e, zr - W * .55 * pt * 1.25 - (W * .45 + e) * pt * low)]   # a lower slope at the foot of the roof
            for g in (-1, 1):
                for (b0, z0), (b1, z1) in zip(prof, prof[1:]):
                    a0 = l0 / 2 + ov * (1.6 if b0 == 0 else 1); a1 = l0 / 2 + ov; nr = (v[0] * g * pt, v[1] * g * pt, 1)
                    M.face([P(-a0, g * b0, z0 + tk), P(a0, g * b0, z0 + tk), P(a1, g * b1, z1 + tk), P(-a1, g * b1, z1 + tk)], mul(rc, 1.0 if g > 0 else .92), nr)
                    M.face([P(-a0, g * b0, z0), P(a0, g * b0, z0), P(a1, g * b1, z1), P(-a1, g * b1, z1)], mul(tc, .7), (-nr[0], -nr[1], -1))
                    for d in (-1, 1): M.face([P(d * a0, g * b0, z0 - .15), P(d * a1, g * b1, z1 - .15), P(d * a1, g * b1, z1 + tk), P(d * a0, g * b0, z0 + tk)], tc, (u[0] * d, u[1] * d, 0))
                b, z = prof[-1]; M.face([P(-l0 / 2 - ov, g * b, z), P(l0 / 2 + ov, g * b, z), P(l0 / 2 + ov, g * b, z + tk), P(-l0 / 2 - ov, g * b, z + tk)], tc, (v[0] * g, v[1] * g, 0))
            gc = hexc(s.get('gable', pal['wall'])); pf = [(b, z) for b, z in prof if b < W] + [(W, H)]
            for d in (-1, 1): M.face([P(d * l0 / 2, b, z) for b, z in [(-b, z) for b, z in pf[:0:-1]] + pf], gc, (u[0] * d, u[1] * d, 0))
            if s.get('beam'): box(M, c[0], c[1], l0 / 2 + ov * 2.1, .22, zr + tk - .1, zr + tk + .35, hexc(s['beam']), math.atan2(u[1], u[0]))
            for g in (-1, 1):
                a_, b_ = P(-l0 / 2, g * W, 0)[:2], P(l0 / 2, g * W, 0)[:2]; eav.append((a_, b_) if ((b_[1] - a_[1]) * v[0] - (b_[0] - a_[0]) * v[1]) * g > 0 else (b_, a_))
        else:
            for g_ in gs:
                M.face([(x, y, H - .3) for x, y in ccw([tuple(v) for v in g_.buffer(e, join_style='mitre', mitre_limit=2).exterior.coords[:-1]])], mul(tc, .72), (0, 0, -1))   # underside of the eaves
                big = g_.buffer(e, join_style='mitre', mitre_limit=2); big = max(polys(big.union(g_.buffer(9, join_style='mitre').intersection(higher)).buffer(.01).buffer(-.01)), key=lambda v: v.area).simplify(.15)
                r = ccw([tuple(v) for v in big.exterior.coords[:-1]]); z = H - .3
                for a, b in zip(r, r[1:] + r[:1]): wall(M, a, b, z - .02, z + .3, [], [(0, 999, tc)])
                full_roof(M, r, z + .3, area(r), dict(pal, roofPitch=pt, roofRise=s.get('rise', 6), roofTidy=0, roofDeck=None, roofEven=True)); STATS['hipped'] = STATS.get('hipped', 0) + 1
                c = ccw([tuple(v) for v in g_.exterior.coords[:-1]]); eav += list(zip(c, c[1:] + c[:1]))
        for a, b in eav:
            L = math.dist(a, b); u = ((b[0] - a[0]) / max(L, .01), (b[1] - a[1]) / max(L, .01)); o = (u[1], -u[0])
            if higher.distance(Point((a[0] + b[0]) / 2 + o[0], (a[1] + b[1]) / 2 + o[1])) < .5: continue
            dm, gg = s.get('dormers'), s.get('gables')
            if gg and L > gg['w'] + 1:
                n = max(1, int(L // gg['every']))
                for k in range(n): t = L * (k + .5) / n; gab((a[0] + u[0] * t + o[0] * (e - .3), a[1] + u[1] * t + o[1] * (e - .3)), o, gg['w'], ze, ze + gg.get('up', 0) + .3, gg['rise'], (gg['rise'] + gg.get('up', 0)) / pt + 1, gg.get('kind', 2))
            if dm and L > dm + 2:
                n = max(1, int((L - 3) // dm))
                for k in range(n):
                    t = L / 2 + (k - (n - 1) / 2) * dm; p_ = (a[0] + u[0] * t, a[1] + u[1] * t)
                    if any(math.dist(p_, B(*v[:2])) < v[2] / 2 + 2.5 for v in q.get('fronts', [])) or any(math.dist(p_, B(*v[:2])) < v[2] + 3 for v in q.get('turrets', [])) or higher.distance(Point(p_)) < 1.5: continue
                    z = ze + .3 + (e + .9) * pt; gab((p_[0] - o[0] * .9, p_[1] - o[1] * .9), o, 2.3, z - .2, z + 1.5, 1.0, 2.6 / pt, 0)
    for v in q.get('turrets', []):
        x, y = B(*v[:2]); r = v[2]; zb = v[5] if len(v) > 5 else 0; P = lambda k, rr, z: (x + rr * math.cos(math.pi * (k / 4 + .125)), y + rr * math.sin(math.pi * (k / 4 + .125)), z)
        for k in range(8):   # drum, trim ring and cone
            o = P(k + .5, 1, 0); o = (o[0] - x, o[1] - y, 0); M.face([P(k, r, zb), P(k + 1, r, zb), P(k + 1, r, v[3]), P(k, r, v[3])], wc, o); M.face([P(k, r * 1.14, v[3]), P(k + 1, r * 1.14, v[3]), P(k + 1, r * 1.14, v[3] + .35), P(k, r * 1.14, v[3] + .35)], tc, o)
            M.face([P(k, r * 1.14, v[3] + .35), P(k + 1, r * 1.14, v[3] + .35), (x, y, v[3] + .35 + v[4])], rc, (*o[:2], .6))
            if len(v) > 5 and r < 4.5: M.face([P(k + .22, r * .985, v[3] - 2.6), P(k + .78, r * .985, v[3] - 2.6), P(k + .78, r * .985, v[3] - .7), P(k + .22, r * .985, v[3] - .7)], hexc('#4a565c'), o)
        M.face([P(k, r * 1.14, v[3]) for k in range(8)], mul(tc, .75), (0, 0, -1))
    for v in q.get('chimneys', []): box(M, *B(*v[:2]), v[2] / 2, v[3] / 2, v[6] if len(v) > 6 else 0, v[4], hexc(q.get('brick', '#a5694c')), -math.radians(v[5])); box(M, *B(*v[:2]), v[2] / 2 + .2, v[3] / 2 + .2, v[4], v[4] + .35, tc, -math.radians(v[5]))
    for v in q.get('blocks', []): box(M, *B(*v[:2]), v[2] / 2, v[3] / 2, v[4], v[5], hexc(v[7]) if len(v) > 7 else wc, -math.radians(v[6]))   # plant rooms and lift heads on the roof: x, y, w, d, z0, z1, angle, colour
    if q.get('crown'):   # an open concrete frame, wider at the foot
        x, y, w, d, z, hh, an = q['crown']; x, y = B(x, y); an = -math.radians(an); u = (math.cos(an), math.sin(an)); n = (-u[1], u[0]); P = lambda a, b, z_: (x + u[0] * a + n[0] * b, y + u[1] * a + n[1] * b, z_)
        w0, w1 = w / 2, w * .36; ot = [(-w0, z), (w0, z), (w1, z + hh), (-w1, z + hh)]; tk = w * .13; inn = [(-w0 + tk, z), (w0 - tk, z), (w1 - tk, z + hh * .74), (-w1 + tk, z + hh * .74)]
        for g in (-1, 1):
            for j in (1, 2, 3): k = (j + 1) % 4; M.face([P(ot[j][0], g * d / 2, ot[j][1]), P(ot[k][0], g * d / 2, ot[k][1]), P(inn[k][0], g * d / 2, inn[k][1]), P(inn[j][0], g * d / 2, inn[j][1])], tc, (n[0] * g, n[1] * g, 0))
        for j in (1, 2, 3):
            k = (j + 1) % 4; nx, nz = (1, .2) if j == 1 else (0, 1) if j == 2 else (-1, .2)
            for t, s_, sh in ((ot, 1, .96), (inn, -1, .7)): M.face([P(t[j][0], -d / 2, t[j][1]), P(t[k][0], -d / 2, t[k][1]), P(t[k][0], d / 2, t[k][1]), P(t[j][0], d / 2, t[j][1])], mul(tc, sh), (u[0] * nx * s_, u[1] * nx * s_, nz * s_))
    return {'k': q['front'], 'at': [ox, oy], 'fl': q['floor'], 'base': round(q.get('base', 4) - .6, 2), 'fr': fr, 'gb': gb}

def shelter(M, ring, q, pal):
    """Open shelter (pack special shelter) on the mapped outline, such as a boat landing: a floor, slim posts along the edge that leave the
    mapped walks open, a beam on top and gabled metal roofs. post = colour of the frame, floor, bay = metres between posts, h = underside
    of the roof, flat = thickness of a flat roof over the whole outline (0 = none), roofs = [{line: [x0, y0, x1, y1], half, h, rise, over,
    ends}]: ridge line and half width in map metres, height at the eaves, how far the ridge rises, how far the roof reaches past the line
    (over) and which ends show a truss. Heights, posts and colours are estimates; the outline is the survey's."""
    from shapely.geometry import LineString, Point
    pc = hexc(q.get('post', '#2f5a48')); fl = hexc(q.get('floor', '#c9a595')); rc = hexc(pal['roof']); tr = hexc(pal['trim']); h = q.get('h', 2.8); w = q.get('w', .13); z0 = .09; n = len(ring)
    walks = [LineString([B(*v) for v in f['p']]) for f in F if f['k'] in ('F', 'ST') and len(f['p']) > 1 and f['ly'] != '1']
    walks = [l for l in walks if l.distance(Point(ring[0])) < 80]
    for a, b in zip(ring, ring[1:] + ring[:1]): wall(M, a, b, 0, z0, [], [(0, z0, mul(fl, .8))])
    M.face([(x, y, z0) for x, y in ring], fl, (0, 0, 1))
    sg = 1 if area(ring) > 0 else -1; done = []
    for a, b in zip(ring, ring[1:] + ring[:1]):
        L = math.dist(a, b)
        if L < 1.2: continue
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); i = (-u[1] * sg * .3, u[0] * sg * .3); k = max(1, round((L - .6) / q.get('bay', 3.6))); an = math.atan2(u[1], u[0])
        box(M, (a[0] + b[0]) / 2 + i[0], (a[1] + b[1]) / 2 + i[1], L / 2 - .2, .1, h - .32, h, pc, an)
        for j in range(k + 1):
            t = .3 + (L - .6) * j / k; x, y = a[0] + u[0] * t + i[0], a[1] + u[1] * t + i[1]
            if any(math.dist((x, y), d) < 1.4 for d in done) or any(l.distance(Point(x, y)) < 1.5 for l in walks): continue
            done.append((x, y)); box(M, x, y, w, w, z0, h - .32, pc, an)
            for s in (-1, 1):   # a brace to each side, under the beam
                e = t + s * .9
                if .2 < e < L - .2: M.face([(x + u[0] * s * .1, y + u[1] * s * .1, h - 1.2), (x + u[0] * s * .1, y + u[1] * s * .1, h - 1.05), (x + u[0] * s * .85, y + u[1] * s * .85, h - .3), (x + u[0] * s * .7, y + u[1] * s * .7, h - .3)], pc, None)
    if q.get('flat'):
        z1 = h + q['flat']
        for a, b in zip(ring, ring[1:] + ring[:1]): wall(M, a, b, h, z1, [], [(h, z1, tr)])
        M.face([(x, y, z1) for x, y in ring], mul(rc, .92), (0, 0, 1)); M.face([(x, y, h) for x, y in ring], mul(tr, .8), (0, 0, -1))
    for r in q.get('roofs', []):
        (ax, ay), (bx, by) = B(*r['line'][:2]), B(*r['line'][2:]); L = math.dist((ax, ay), (bx, by)); u = ((bx - ax) / L, (by - ay) / L); v = (-u[1], u[0]); ov = r.get('over', .7); H = r['half']; e0 = r['h']; e1 = e0 + r['rise']; sl = r['rise'] / H
        ends = r.get('ends', [1, 1]); s0, s1 = -ov if ends[0] else 0, L + (ov if ends[1] else 0)
        P = lambda s, o, z: (ax + u[0] * s + v[0] * o, ay + u[1] * s + v[1] * o, z); zz = lambda o: e1 - abs(o) * sl
        for g in (-1, 1):
            W = H + ov; nr = (v[0] * g * sl, v[1] * g * sl, 1); t_ = .16; c_ = mul(rc, 1.0 if g * v[1] < 0 or g * v[0] > 0 else .93)
            M.face([P(s0, 0, zz(0)), P(s1, 0, zz(0)), P(s1, g * W, zz(W)), P(s0, g * W, zz(W))], c_, nr)
            M.face([P(s0, 0, zz(0) - t_), P(s1, 0, zz(0) - t_), P(s1, g * W, zz(W) - t_), P(s0, g * W, zz(W) - t_)], mul(tr, .8), (-nr[0], -nr[1], -1))
            M.face([P(s0, g * W, zz(W) - t_), P(s1, g * W, zz(W) - t_), P(s1, g * W, zz(W)), P(s0, g * W, zz(W))], tr, (v[0] * g, v[1] * g, 0))
            for s, d, on in ((s0, -1, ends[0]), (s1, 1, ends[1])):
                if on: M.face([P(s, 0, zz(0) - t_ - .1), P(s, g * W, zz(W) - t_ - .1), P(s, g * W, zz(W)), P(s, 0, zz(0))], tr, (u[0] * d, u[1] * d, 0))
            k = max(2, round((s1 - s0) / r.get('seam', 1.3)))
            for j in range(1, k):   # standing seams of the metal sheets
                s = s0 + (s1 - s0) * j / k; M.face([P(s - .05, 0, zz(0) + .05), P(s + .05, 0, zz(0) + .05), P(s + .05, g * W, zz(W) + .05), P(s - .05, g * W, zz(W) + .05)], mul(c_, .8), nr)
        x, y, _ = P((s0 + s1) / 2, 0, 0); box(M, x, y, (s1 - s0) / 2, .14, e1 - .02, e1 + .1, mul(rc, .8), math.atan2(u[1], u[0]))
        for s, d, on in ((0, -1, ends[0]), (L, 1, ends[1])):   # an open truss at each end
            if not on: continue
            f = (u[0] * d, u[1] * d, 0); M.face([P(s, -H, e0 - .32), P(s, H, e0 - .32), P(s, H, e0 - .16), P(s, -H, e0 - .16)], pc, f)
            for o in (-H * .5, 0, H * .5): M.face([P(s, o - .07, e0 - .16), P(s, o + .07, e0 - .16), P(s, o + .07, zz(o) - .24), P(s, o - .07, zz(o) - .24)], pc, f)
        if r.get('side'):   # a raised roof: low glazed sides between it and the flat roof round it
            for g in (-1, 1): M.face([P(0, g * H, h), P(L, g * H, h), P(L, g * H, e0 - .1), P(0, g * H, e0 - .1)], hexc(r['side']), (v[0] * g, v[1] * g, 0))

def tiki(M, ring, q, pal):
    """Open timber hut or slide tower (pack special tiki) on the mapped outline: posts, decks and a straw roof in tiers that ends in a
    spike. h = height of the eaves, decks = heights of the floors above the ground (a slide tower), roofs = [[share of the outline's
    width, metres above the eaves, colour], ...] from the eaves up, spike = its length (0 = none), counter = height of a bar counter or a
    low wall round the hut, core = colour of a closed middle (stairs, a store room) taking `coreK` of the width, bay = metres between posts,
    legs = colour of the posts, k = how much of the outline the hut takes (a roof over the mapped edge starts at 1). Outline from the
    survey; heights, posts, roofs and colours are estimates."""
    from shapely.geometry import LineString, Point, Polygon
    g_ = Polygon(ring); c = g_.centroid; cx, cy = c.x, c.y; h = q.get('h', 3.2); lc = hexc(q.get('legs', '#6b4a30')); dc = hexc(q.get('deck', '#a5825a')); n = len(ring)
    ex = lambda p, k: (cx + (p[0] - cx) * k, cy + (p[1] - cy) * k)
    M.face([(x, y, .07) for x, y in ring], hexc(q.get('floor', '#c9b394')), (0, 0, 1)); walks = [LineString([B(*v) for v in f['p']]) for f in F if f['k'] in ('F', 'ST') and len(f['p']) > 1]; walks = [l for l in walks if l.distance(c) < 40]
    w = q.get('w', .16); feet = []
    for a, b in zip(ring, ring[1:] + ring[:1]):
        L = math.dist(a, b); m = max(1, round(L / q.get('bay', 3.2)))
        for j in range(m):
            p = ex((a[0] + (b[0] - a[0]) * j / m, a[1] + (b[1] - a[1]) * j / m), .93)
            if any(math.dist(p, v) < 1.5 for v in feet) or any(l.distance(Point(p)) < 1.7 for l in walks): continue
            feet.append(p); box(M, *p, w, w, .05, h + .2, lc)
    def band(k, z0, z1, col):   # an upright band round the hut, open where a walk goes through
        for a, b in zip(ring, ring[1:] + ring[:1]):
            a, b = ex(a, k), ex(b, k); m = max(1, round(math.dist(a, b) / 2)); o = (b[1] - a[1], a[0] - b[0], 0)
            for j in range(m):
                u, v = [(a[0] + (b[0] - a[0]) * t / m, a[1] + (b[1] - a[1]) * t / m) for t in (j, j + 1)]
                if z0 < 2 and any(l.distance(Point((u[0] + v[0]) / 2, (u[1] + v[1]) / 2)) < 2 for l in walks): continue
                M.face([(*u, z0), (*v, z0), (*v, z1), (*u, z1)], col, o); M.face([(*u, z0), (*v, z0), (*v, z1), (*u, z1)], mul(col, .8), (-o[0], -o[1], 0))
    if q.get('counter'):
        band(.9, .05, q['counter'], hexc(q.get('counterColor', pal['wall']))); band(.96, q['counter'], q['counter'] + .12, lc)
    if q.get('core'):
        r_ = ccw([ex(p, q.get('coreK', .45)) for p in ring]); cc = hexc(q['core'])
        for a, b in zip(r_, r_[1:] + r_[:1]): wall(M, a, b, .05, h + .1, [], [(.05, h + .1, cc)])
    for z in q.get('decks', []):
        r_ = [ex(p, 1.02) for p in ring]; M.face([(x, y, z) for x, y in r_], dc, (0, 0, 1)); M.face([(x, y, z - .3) for x, y in r_], mul(dc, .6), (0, 0, -1)); band(1.02, z - .3, z, mul(dc, .75)); band(1.0, z + .95, z + 1.08, lc); band(1.0, z + .5, z + .58, lc)
    rf = [[1.24, -.35, pal['roof']], [1.22, 0, pal['roof']], [.66, .9, pal['roof']], [.34, 2.0, pal['trim']], [.1, 3.6, pal['trim']]] if not q.get('roofs') else q['roofs']
    k0, z0, _ = rf[0]; M.face([(*ex(p, k0), h + z0 + .02) for p in ring], mul(hexc(rf[0][2]), .45), (0, 0, -1))
    for (ka, za, ca), (kb, zb, _) in zip(rf, rf[1:]):
        col = hexc(ca)
        for i in range(n):
            a, b = ring[i], ring[(i + 1) % n]; m = max(1, round(math.dist(a, b) * ka / 2.6)); o = (b[1] - a[1], a[0] - b[0], 1.5)
            for j in range(m):
                u, v = [(a[0] + (b[0] - a[0]) * t / m, a[1] + (b[1] - a[1]) * t / m) for t in (j, j + 1)]
                M.face([(*ex(u, ka), h + za), (*ex(v, ka), h + za), (*ex(v, kb), h + zb), (*ex(u, kb), h + zb)], mul(col, (1.0, .93, .97)[(i * 2 + j) % 3]), o)
    kz, zz = rf[-1][0], h + rf[-1][1]; M.face([(*ex(p, kz), zz) for p in ring], hexc(rf[-1][2]), (0, 0, 1))
    if q.get('spike', 0): s_ = q['spike']; lathe(M, cx, cy, [(.24, zz - .1), (.3, zz + s_ * .15), (.13, zz + s_ * .4), (.17, zz + s_ * .5), (0, zz + s_)], [hexc(q.get('spikeColor', '#7a4a34'))], 6)

def smooth(p):
    for _ in range(2): p = [p[0]] + [w for a, b in zip(p, p[1:]) for w in ((a[0] * .75 + b[0] * .25, a[1] * .75 + b[1] * .25), (a[0] * .25 + b[0] * .75, a[1] * .25 + b[1] * .75))] + [p[-1]]
    return p

def rail_lines(names):
    """Mapped railway lines of the pack (extra.txt RL) with these OSM names ("" = lines without one), in the model's frame."""
    from shapely.geometry import LineString
    out = []
    for q in (l.split('|') for l in open(source(PARK, 'extra.txt'), encoding='utf-8').read().split('\n')):
        if q[0] != 'RL' or q[1] not in names: continue
        v = [tuple(map(int, c.split(','))) for c in q[-1].split()]; o = [v[0]]
        for d in v[1:]: o.append((o[-1][0] + d[0], o[-1][1] + d[1]))
        if len(o) > 1: out.append(LineString([B(*c) for c in smooth(o)]))
    return out

def station(M, ring, holes, q, pal):
    """Raised station on the mapped outline (pack special station) that trains run through: a closed ground floor, platforms level with the
    train floor and an open upper floor with posts under a flat roof. Along every mapped railway line named in `names` the platforms leave a
    slot `slot` metres wide (the mapped line is rounded to a metre), open from the outline's one end to the other. deck = platform height, under = height of the slot's floor (just
    below the guideway), roof = underside of the roof, thick, rail = parapet height, bay = metres between posts. ramps = [{ring, line}]: a mapped
    part of the outline (map points) with a covered ramp along the mapped walk `line` (from its foot up to the platforms), head = height
    under its roof. Heights, posts, windows and colours are estimates; outline, ramps, platform sides and tracks are the survey's."""
    from shapely.geometry import LineString, Point, Polygon
    from shapely.ops import linemerge, unary_union
    wc, bc, tc, rc, fl, gl = hexc(pal['wall']), hexc(pal['base']), hexc(pal['trim']), hexc(pal['roof']), hexc(q.get('floor', '#cfc8ba')), hexc(q.get('glass', '#4d5b66'))
    zp, zu, zr, th, rl, bay = q['deck'], q['under'], q['roof'], q.get('thick', .9), q.get('rail', 1.05), q.get('bay', 6.5)
    full = Polygon(ring, holes).buffer(0); R_ = [(Polygon([B(*v) for v in r['ring']]).buffer(0).intersection(full.buffer(.3)), r) for r in q.get('ramps', [])]
    main = full.difference(unary_union([g.buffer(.02) for g, _ in R_])) if R_ else full
    big = lambda g, a=4: [v for v in getattr(g, 'geoms', [g]) if v.geom_type == 'Polygon' and v.area > a]
    main = max(big(main), key=lambda g: g.area).simplify(.08); T = linemerge(rail_lines(q.get('names', ['']))); T = [l for l in getattr(T, 'geoms', [T]) if l.intersection(main).length > 8]
    if not T: raise SystemExit('model.json station: no mapped railway line runs through the outline')
    slot = unary_union([l.buffer(q.get('slot', 4.2) / 2, cap_style=2) for l in T]); edge = lambda c: list(zip(c[:-1], c[1:]))
    def flat(g, z, c, up=1):
        if not g.interiors: M.face([(x, y, z) for x, y in g.exterior.coords[:-1]], c, (0, 0, up)); return
        x0, y0, x1, y1 = g.bounds; cut = g.interiors[0].centroid.x   # a floor with an opening: cut through its middle, so each half is one outline
        for a, b in ((x0 - 1, cut), (cut, x1 + 1)):
            for h in big(g.intersection(Polygon([(a, y0 - 1), (b, y0 - 1), (b, y1 + 1), (a, y1 + 1)])), .05): flat(h, z, c, up)
    def outer(g, away):   # the edges of g that stand on the outline (not beside a slot)
        for c in [g.exterior, *g.interiors]:
            for a, b in edge(rings_(c, c is g.exterior)): yield a, b, away.distance(Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)) > .06
    def rings_(c, out): v = ccw(list(c.coords)[:-1]); v = v if out else v[::-1]; return v + v[:1]
    posts = []
    def post(x, y, z0, z1, w=.2):
        if all(math.dist((x, y), p) > 2 for p in posts) and slot.distance(Point(x, y)) > .25: posts.append((x, y)); box(M, x, y, w, w, z0, z1, tc)
    # ground floor and platforms
    for g in big(main.difference(slot)):
        flat(g, zp, fl)
        for a, b, out in outer(g, slot.boundary):
            L = math.dist(a, b)
            if L < .05: continue
            if not out:   # the platform edge over the guideway, with a pale safety strip on top
                wall(M, a, b, zu, zp, [], [(zu, zp - .35, mul(bc, .8)), (zp - .35, zp, tc)]); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); n = (-u[1] * .5, u[0] * .5)
                if L > 1: M.face([(*a, zp + .02), (*b, zp + .02), (b[0] + n[0], b[1] + n[1], zp + .02), (a[0] + n[0], a[1] + n[1], zp + .02)], hexc(q.get('strip', '#e9d9a6')), (0, 0, 1))
                continue
            k = int(L // bay); w = L / k if k else 0
            ops = [(w * i + w * .2, w * i + w * .8, .9, zu - 1.4, .35, gl) for i in range(k)] if k and L > 3 else []
            wall(M, a, b, 0, zp + rl, ops, [(0, .6, bc), (.6, zp - .5, wc), (zp - .5, zp, tc), (zp, zp + rl - .15, mul(wc, 1.03)), (zp + rl - .15, zp + rl, tc)])
            o = ((b[1] - a[1]) / L, -(b[0] - a[0]) / L); M.face([(*a, zp + rl), (*b, zp + rl), (b[0] - o[0] * .25, b[1] - o[1] * .25, zp + rl), (a[0] - o[0] * .25, a[1] - o[1] * .25, zp + rl)], tc, (0, 0, 1))
            M.face([(a[0] - o[0] * .25, a[1] - o[1] * .25, zp), (b[0] - o[0] * .25, b[1] - o[1] * .25, zp), (b[0] - o[0] * .25, b[1] - o[1] * .25, zp + rl), (a[0] - o[0] * .25, a[1] - o[1] * .25, zp + rl)], mul(wc, .92), (-o[0], -o[1], 0))
            for i in range(max(1, k) + 1): t = min(max(L * i / max(1, k), .3), L - .3); post(a[0] + (b[0] - a[0]) * t / L - o[0] * .3, a[1] + (b[1] - a[1]) * t / L - o[1] * .3, zp, zr)
    for g in big(main.intersection(slot), .5):   # the slot: floor just under the guideway, closed below it at both ends
        flat(g, zu, mul(bc, .75))
        for a, b in edge(rings_(g.exterior, True)):
            if math.dist(a, b) > .3 and main.boundary.distance(Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)) < .06: wall(M, a, b, 0, zu, [], [(0, .6, bc), (.6, zu, wc)])
    # roof over the whole hall, a little past its walls
    top = main.buffer(q.get('over', .7), join_style='mitre').simplify(.1)
    for a in big(top): flat(a, zr + th, rc); flat(a, zr, mul(tc, .8), -1)
    for g in big(top):
        for c in [g.exterior, *g.interiors]:
            for a, b in edge(rings_(c, c is g.exterior)): wall(M, a, b, zr, zr + th, [], [(zr, zr + th * .25, mul(tc, .85)), (zr + th * .25, zr + th, tc)])
    for v in q.get('lights', []):   # raised roof light over the platforms: [x0, y0, x1, y1, half width, rise]
        a, b = B(*v[:2]), B(*v[2:4]); L = math.dist(a, b); an = math.atan2(b[1] - a[1], b[0] - a[0]); c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); u = (math.cos(an), math.sin(an)); sq = rect_poly(c, u, L / 2, v[4])
        for i in range(4): wall(M, sq[i], sq[(i + 1) % 4], zr + th, zr + th + v[5], [], [(zr + th, zr + th + v[5], gl)])
        hiproof(M, c, u, L / 2 + .4, v[4] + .4, zr + th + v[5], .5, mul(rc, 1.08))
    # covered ramps from the ground up to the platforms, cut across every few metres
    for g, r in R_:
        l = LineString([B(*v) for v in r['line']]); hd = r.get('head', 3.1); n = max(4, round(l.length / r.get('step', 7))); S = []
        for i in range(n + 1):
            d = l.length * i / n; p, p2 = l.interpolate(max(0, d - .5)), l.interpolate(min(l.length, d + .5)); m = l.interpolate(d); k = math.dist(p.coords[0], p2.coords[0]); v = (-(p2.y - p.y) / k, (p2.x - p.x) / k)
            c = LineString([(m.x - v[0] * 7, m.y - v[1] * 7), (m.x + v[0] * 7, m.y + v[1] * 7)]).intersection(g); c = min(getattr(c, 'geoms', [c]), key=lambda h: h.distance(m)) if not c.is_empty else None
            if c is None or c.length < 2: continue
            a, b = c.coords[0], c.coords[-1]
            if (a[0] - m.x) * v[0] + (a[1] - m.y) * v[1] > 0: a, b = b, a
            S.append((a, b, zp * min(1, d / (l.length - 3))))
        for j, ((a0, b0, z0), (a1, b1, z1)) in enumerate(zip(S, S[1:])):
            fwd = (a1[0] + b1[0] - a0[0] - b0[0], a1[1] + b1[1] - a0[1] - b0[1])
            M.face([(*a0, z0 + .06), (*a1, z1 + .06), (*b1, z1 + .06), (*b0, z0 + .06)], fl, (0, 0, 1))
            for p0, p1, sg in ((a0, a1, 1), (b0, b1, -1)):
                o = (fwd[1] * sg, -fwd[0] * sg, 0)
                M.face([(*p0, 0), (*p1, 0), (*p1, z1 + rl), (*p0, z0 + rl)], wc, o)
                M.face([(*p0, z0 + .06), (*p1, z1 + .06), (*p1, z1 + rl), (*p0, z0 + rl)], mul(wc, .9), (-o[0], -o[1], 0))
                M.face([(*p0, z0 + hd), (*p1, z1 + hd), (*p1, z1 + hd + .4), (*p0, z0 + hd + .4)], tc, o)
                if j % 2 == 0: post(p0[0] + ((b0 if sg > 0 else a0)[0] - p0[0]) * .05, p0[1] + ((b0 if sg > 0 else a0)[1] - p0[1]) * .05, z0 + rl - .1, z0 + hd + .05, .15)
            M.face([(*a0, z0 + hd + .4), (*a1, z1 + hd + .4), (*b1, z1 + hd + .4), (*b0, z0 + hd + .4)], rc, (0, 0, 1)); M.face([(*a0, z0 + hd), (*a1, z1 + hd), (*b1, z1 + hd), (*b0, z0 + hd)], mul(tc, .8), (0, 0, -1))
        a, b, z = S[0]; M.face([(*a, z + hd), (*b, z + hd), (*b, z + hd + .4), (*a, z + hd + .4)], tc, (S[0][0][0] - S[1][0][0], S[0][0][1] - S[1][0][1], 0))

def stepped(M, ring, h, st, pal, seed):
    """Building whose roof steps down towards its ends (pack special steps): list of ends, each a list of
    [x0, y0, x1, y1, height] cut lines from the middle outwards; beyond a line the building is only that high.
    The outline stays the OSM ring; cut lines and heights are estimates. Returns the height at a point."""
    ref = (sum(B(e[0][0], e[0][1])[0] + B(e[0][2], e[0][3])[0] for e in st) / (2 * len(st)), sum(B(e[0][0], e[0][1])[1] + B(e[0][2], e[0][3])[1] for e in st) / (2 * len(st)))
    ends = []
    for e in st:
        cs = []
        for x0, y0, x1, y1, z in e:
            a, b = B(x0, y0), B(x1, y1); L = math.dist(a, b); nx, ny = (b[1] - a[1]) / L, -(b[0] - a[0]) / L
            k = nx * a[0] + ny * a[1]
            if nx * ref[0] + ny * ref[1] > k: nx, ny, k = -nx, -ny, -k
            cs.append((nx, ny, k, z))
        ends.append(cs)
    f = lambda c: (lambda q: c[0] * q[0] + c[1] * q[1] - c[2]); neg = lambda c: (lambda q: -f(c)(q))
    parts = []; mid = ring   # (polygon, height, [(cut, height beyond it)])
    for cs in ends: mid = clip_half(mid, f(cs[0]), 0.0)
    parts.append((mid, h, [(cs[0], cs[0][3]) for cs in ends]))
    for cs in ends:
        for i, c in enumerate(cs):
            q = clip_half(ring, neg(c), 0.0)
            if i + 1 < len(cs): q = clip_half(q, f(cs[i + 1]), 0.0)
            parts.append((q, c[3], [(c, None)] + ([(cs[i + 1], cs[i + 1][3])] if i + 1 < len(cs) else [])))
    wc, bc, tc = hexc(pal['wall']), hexc(pal['base']), hexc(pal['trim']); cope = hexc(pal.get('cope', pal['trim'])); fac = pal.get('facade') or {}
    rp = dict(pal, trim=pal.get('cope', pal['trim']))
    bays = [(B(b[0], b[1]), b[2]) for b in pal.get('glassBays', [])]
    for pi, (q, z, cuts) in enumerate(parts):
        q = ccw(q); n = len(q); floors = floors_for(z, fac) if fac.get('cells') else []
        rows = wall_rows(0, z, wc, bc, tc, fac, floors, True); rows = [(z - ST['coping'], z, cope)] + [r for r in rows if r[1] < z or r[0] < z - ST['coping']]
        for i in range(n):
            A, Bp = q[i], q[(i + 1) % n]; L = math.dist(A, Bp)
            if L < 0.05: continue
            z0 = 0.0
            for c, low in cuts:
                if abs(f(c)(A)) < 0.02 and abs(f(c)(Bp)) < 0.02: z0 = z if low is None else low
            if z0 >= z: continue   # the higher neighbour draws this wall
            wall(M, A, Bp, z0, z, [], rows)
            if L < 1.5: continue
            wins = [w for w in windows_for(L, z, fac, floors, seed * 1000 + pi * 100 + i) if z0 == 0 or (w[2] > z0 + 0.4 and w[3] - w[2] < 4)]
            dx, dy = (Bp[0] - A[0]) / L, (Bp[1] - A[1]) / L; glass = []
            for (cx, cy), r in bays if z0 == 0 else []:   # tall glass bay: the stretch of wall within r of the point
                t = (cx - A[0]) * dx + (cy - A[1]) * dy; d2 = r * r - (A[0] + dx * t - cx) ** 2 - (A[1] + dy * t - cy) ** 2
                if d2 <= 0: continue
                u0, u1 = max(0.12, t - math.sqrt(d2)), min(L - 0.12, t + math.sqrt(d2))
                if u1 - u0 < 0.8: continue
                wins = [w for w in wins if w[1] <= u0 - 0.1 or w[0] >= u1 + 0.1]
                k = max(1, round((u1 - u0) / 2.6)); top = z - ST['coping'] - 0.4; m = max(1, round((top - 5.2) / 7.0))
                glass += [(u0 + (u1 - u0) * a / k, u0 + (u1 - u0) * (a + 1) / k, 5.2 + (top - 5.2) * b / m, 5.2 + (top - 5.2) * (b + 1) / m, pal.get('bayCell', 5)) for a in range(k) for b in range(m)]
            add_windows(M, A, Bp, wins + glass, z0)
        roof(M, q, z, 'flat', area(q), rp, 1.0)
    def at(q):
        z = h
        for cs in ends:
            for c in cs:
                if f(c)(q) > 0: z = c[3]
        return z
    return at

def vault(M, x0, y0, x1, y1, w, z, rise, col, rib, seg=10, bay=7.0, patch=None):
    """Barrel-vault glass roof standing on a flat roof (pack special vaults): panels between slim ribs, flat ends.
    Generic shape; line, width and height are estimates."""
    a, b = B(x0, y0), B(x1, y1); L = math.dist(a, b); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); v = (-u[1], u[0])
    P = lambda s, t, k=0.0: (a[0] + u[0] * s + v[0] * (w / 2 + k) * math.cos(t), a[1] + u[1] * s + v[1] * (w / 2 + k) * math.cos(t), z + (rise + k) * math.sin(t))
    n = max(2, round(L / bay)); rr = random.Random(round(L * w))   # patch: weathered panels in a second colour
    for k in range(seg):
        t0, t1 = math.pi * k / seg, math.pi * (k + 1) / seg; tm = (t0 + t1) / 2; nr = (v[0] * math.cos(tm), v[1] * math.cos(tm), max(0.15, math.sin(tm)))
        for i in range(n):
            s0, s1 = L * i / n, L * (i + 1) / n
            M.face([P(s0, t0), P(s1, t0), P(s1, t1), P(s0, t1)], mul(mix(col, patch, rr.choice((0, 0, .12, .22, .4))) if patch else col, (0.82 + 0.26 * math.sin(tm)) * (1.0 if i % 2 else 0.95)), nr)
        for i in range(n + 1):
            s = L * i / n; s0, s1 = max(0, s - 0.3), min(L, s + 0.3)
            M.face([P(s0, t0, 0.15), P(s1, t0, 0.15), P(s1, t1, 0.15), P(s0, t1, 0.15)], rib, nr)
    for s, sg in ((0, -1), (L, 1)):
        M.face([P(s, math.pi * k / seg) for k in range(seg + 1)], mul(col, 0.7), (u[0] * sg, u[1] * sg, 0))

def crag(M, x, y, r, z0, z1, rock, moss, seed=1, seg=11, rings=9, lean=(0, 0)):
    """Tall rocky spire with moss on its lower and gentler parts (pack special crags): a jagged cone that narrows fast,
    then runs up to a thin point. Generic rockwork; spot, size and height are estimates."""
    rr = random.Random(seed); pts = []
    for j in range(rings + 1):
        t = j / rings; w = r * (0.10 * (1 - t) + 0.90 * (1 - t) ** 2.4) + 0.35 * (1 - t)
        z = z0 + (z1 - z0) * (t ** 0.92)
        pts.append([(x + lean[0] * t + w * (1 + rr.uniform(-.24, .24)) * math.cos(2 * math.pi * (k + 0.5 * (j % 2)) / seg), y + lean[1] * t + w * (1 + rr.uniform(-.24, .24)) * math.sin(2 * math.pi * (k + 0.5 * (j % 2)) / seg),
                     z + (rr.uniform(-.35, .35) * (z1 - z0) / rings if 0 < j < rings else 0)) for k in range(seg)])
    for j in range(rings):
        for k in range(seg):
            k2 = (k + 1) % seg; a, b, c, d = pts[j][k], pts[j][k2], pts[j + 1][k2], pts[j + 1][k]
            for tri in (((a, b, d), (b, c, d)) if j % 2 == 0 else ((a, b, c), (a, c, d))):
                m = max(0.0, 0.85 - 1.0 * (j / rings)) * (1 if rr.random() < 0.72 else 0.15) if rr.random() < 0.85 else 0.7
                M.face(list(tri), mul(mix(rock, moss, min(1, m)), rr.uniform(0.86, 1.1)), None)

def gable(M, x, y, w, h, d, face, pal_):
    """Arched timber gable at a shop front (pack special gables): a pointed-arch gable end with a coloured barge board,
    a shingle roof running back into the building and a dark doorway. Generic shape, no carvings or signs."""
    fx, fy = face; tx, ty = -fy, fx; n = 7
    prof = [(-w / 2 * (1 - (i / n) ** 1.9), h * i / n) for i in range(n + 1)]   # left edge, bottom to tip
    P = lambda u, z, e: (x + tx * u + fx * e, y + ty * u + fy * e, max(0.02, z))
    roofc, barge, wood, door = (hexc(pal_[k]) for k in ('roof', 'barge', 'wood', 'door'))
    full = prof + [(-u, z) for u, z in prof[-2::-1]]
    M.face([P(u * 0.93, z * 0.97, 0.25) for u, z in full], wood, (fx, fy, 0))
    for i in range(1, 5):   # plank joints
        z = h * 0.16 * i; u = w / 2 * (1 - (z / h) ** 1.9) * 0.9; M.face([P(-u, z, 0.29), P(u, z, 0.29), P(u, z + 0.12, 0.29), P(-u, z + 0.12, 0.29)], mul(wood, 0.7), (fx, fy, 0))
    dw, dh = min(1.6, w * 0.17), min(3.4, h * 0.42)
    M.face([P(-dw, 0.02, 0.33), P(dw, 0.02, 0.33), P(dw, dh * 0.75, 0.33), P(0, dh, 0.33), P(-dw, dh * 0.75, 0.33)], door, (fx, fy, 0))
    for sg in (-1, 1):
        for i in range(n):
            (u0, z0), (u1, z1) = prof[i], prof[i + 1]; u0 *= -sg; u1 *= -sg; o = (tx * sg, ty * sg, 0.5)
            M.face([P(u0, z0, 0.8), P(u1, z1, 0.8), P(u1, z1, -d), P(u0, z0, -d)], mul(roofc, 1.0 if i % 2 else 0.9), o)   # roof
            iu0, iu1 = u0 * 0.84, u1 * 0.84 if i < n - 1 else 0
            M.face([P(u0, z0, 0.85), P(u1, z1, 0.85), P(iu1, max(0, z1 - h * 0.09), 0.85), P(iu0, max(0, z0 - h * 0.05), 0.85)], mul(barge, 1.0 if i % 2 else 1.12), (fx, fy, 0))   # barge board
    c = P(0, h, 0.6); box(M, c[0], c[1], 0.16, 0.16, h - 0.6, h + 1.3, barge)

def giant(M, x, y, rockr, z, h, kind, cols, face):
    """Tall carved-looking guardian figure on a rock islet (pack statues). Plain stacked shapes only: tapered body with
    colour bands, a simple head, and either two horns (kind horned) or a long snout and a back fin (kind serpent).
    Not a likeness of any character. Height from news reports (40 ft), shape and colours by eye."""
    body, band, head, tip, metal = (hexc(c) for c in cols); a = math.atan2(face[1], face[0]); ca, sa = math.cos(a), math.sin(a)
    G = lambda f, s: (x + ca * f - sa * s, y + sa * f + ca * s)
    crag(M, x, y, rockr * 1.15, 0.03, z * 1.9, hexc('#8b8578'), hexc('#7c8f4e'), seed=int(x * 7) % 97, seg=9, rings=3)
    def drum(prof, col, col2=None, seg=10, off=(0, 0)):
        cx, cy = G(*off)
        for i in range(len(prof) - 1):
            (r0, z0), (r1, z1) = prof[i], prof[i + 1]
            for k in range(seg):
                a0, a1 = 2 * math.pi * k / seg + a, 2 * math.pi * (k + 1) / seg + a
                M.face([(cx + r0 * math.cos(a0), cy + r0 * math.sin(a0), z0), (cx + r0 * math.cos(a1), cy + r0 * math.sin(a1), z0), (cx + r1 * math.cos(a1), cy + r1 * math.sin(a1), z1), (cx + r1 * math.cos(a0), cy + r1 * math.sin(a0), z1)], mul(col2 if col2 and i % 2 else col, 1.0 if k % 2 else 0.92), None)
    w = h * 0.24
    if kind == 'horned':
        drum([(w, z), (w * 1.02, z + h * .12), (w * .98, z + h * .24), (w * .95, z + h * .36)], body, mul(body, 1.12))
        drum([(w * .95, z + h * .36), (w * .9, z + h * .5), (w * .55, z + h * .62)], band)
        drum([(w * .55, z + h * .60), (w * .58, z + h * .72), (w * .6, z + h * .74)], head)
        drum([(w * .64, z + h * .74), (w * .5, z + h * .83), (w * .06, z + h * .9)], metal)
        for sg in (-1, 1):
            q = [G(0, sg * w * .5), G(0, sg * w * 1.05), G(0, sg * w * 1.15)]; zs = [z + h * .77, z + h * .82, z + h]
            for (p0, p1, z0, z1, r0, r1) in ((q[0], q[1], zs[0], zs[1], .42, .34), (q[1], q[2], zs[1], zs[2], .34, .05)): limb(M, (*p0, z0), (*p1, z1), r0, r1, tip)
            limb(M, (*G(0, sg * w * .9), z + h * .5), (*G(w * .5, sg * w * 1.15), z + h * .26), .55, .5, band)
        limb(M, (*G(w * .75, w * 1.2), z + h * .2), (*G(w * .75, w * 1.35), z + h * .78), .28, .06, hexc('#c9ccc8'))
        cx, cy = G(w * 1.0, -w * .75); limb(M, (cx, cy, z + h * .3), (cx + ca * .35, cy + sa * .35, z + h * .3), h * .11, h * .10, metal, seg=10)
    else:
        drum([(w * 1.05, z), (w * 1.0, z + h * .15), (w * .82, z + h * .32), (w * .55, z + h * .5), (w * .42, z + h * .66), (w * .46, z + h * .8), (w * .2, z + h * .88)], body, mul(body, 1.15))
        for i in range(9):   # belly bands
            z0 = z + h * (.04 + .07 * i); r0 = w * (1.05 - .95 * max(0, (.07 * i - .1))) * 1.0; f_ = max(w * .45, r0) + 0.06
            M.face([(*G(f_, -w * .34), z0), (*G(f_, w * .34), z0), (*G(f_ - .1, w * .3), z0 + h * .05), (*G(f_ - .1, -w * .3), z0 + h * .05)], band, (ca, sa, 0.2))
        limb(M, (*G(0, 0), z + h * .79), (*G(w * 1.15, 0), z + h * .81), w * .46, w * .3, head, seg=8); limb(M, (*G(w * .2, 0), z + h * .70), (*G(w * .95, 0), z + h * .70), w * .26, w * .2, tip, seg=8)
        limb(M, (*G(0, 0), z + h * .86), (*G(-w * .1, 0), z + h), .3, .04, metal)
        for sg in (-1, 1):   # folded fins on the back
            M.face([(*G(-w * .5, sg * w * .5), z + h * .2), (*G(-w * 1.5, sg * w * .9), z + h * .3), (*G(-w * 1.3, sg * w * .8), z + h * .62), (*G(-w * .4, sg * w * .3), z + h * .6)], hexc('#8a5a3a'), (-ca * .2 - sa * sg, -sa * .2 + ca * sg, 0))
            M.face([(*G(-w * .4, sg * w * .3 - .05), z + h * .6), (*G(-w * 1.3, sg * w * .8 - .05), z + h * .62), (*G(-w * 1.5, sg * w * .9 - .05), z + h * .3), (*G(-w * .5, sg * w * .5 - .05), z + h * .2)], hexc('#7a4e32'), (sa * sg, -ca * sg, 0))

def limb(M, p0, p1, r0, r1, col, seg=6):
    """Tapered round bar between two points."""
    d = Vector(p1) - Vector(p0); d.normalize(); u = d.orthogonal().normalized(); v = d.cross(u)
    Q = lambda p, r, k: tuple(Vector(p) + u * (r * math.cos(2 * math.pi * k / seg)) + v * (r * math.sin(2 * math.pi * k / seg)))
    for k in range(seg): M.face([Q(p0, r0, k), Q(p0, r0, k + 1), Q(p1, r1, k + 1), Q(p1, r1, k)], mul(col, 1.0 if k % 2 else 0.92), None)
    M.face([Q(p1, r1, k) for k in range(seg)], col, tuple(d))

def rib_dome(M, cx, cy, R, H, glass, rib, base, ribs=16, rings=8, foot=0.6, gm=0, rm=1):
    """Ribbed glass dome standing in a pool (pack special ribDomes): ribs flare out at the foot, glass between them,
    a small lantern and spike on top. Generic shape; size from the OSM ride outline, height estimated."""
    prof = [(R * (1.0 - 0.12 * (j / rings)) * math.cos(math.pi / 2 * j / rings) ** 0.75, foot + (H - foot) * math.sin(math.pi / 2 * j / rings)) for j in range(rings + 1)]
    P = lambda a, rr, z: (cx + rr * math.cos(a), cy + rr * math.sin(a), z)
    seg = ribs * 2
    for k in range(seg):
        a0 = 2 * math.pi * k / seg; a1 = 2 * math.pi * (k + 1) / seg
        M.face([P(a0, R * 0.98, 0.02), P(a1, R * 0.98, 0.02), P(a1, R * 0.98, foot), P(a0, R * 0.98, foot)], base, (math.cos(a0), math.sin(a0), 0), mat=rm)
        for j in range(rings):
            (r0, z0), (r1, z1) = prof[j], prof[j + 1]
            sh = 0.85 + 0.25 * (j / rings)
            q = [P(a0, r0, z0), P(a1, r0, z0), P(a1, r1, z1), P(a0, r1, z1)]
            M.face(q, mix(mul(glass, sh), hexc('#dfe9ff'), 0.15 * (j / rings)), (math.cos(a0), math.sin(a0), 0.4), mat=gm)
    for k in range(ribs):
        a = 2 * math.pi * k / ribs; w = 0.32 + R * 0.012
        for j in range(rings):
            (r0, z0), (r1, z1) = prof[j], prof[j + 1]; e = 0.22
            c0, c1 = math.cos(a), math.sin(a); t = (-c1, c0)
            Q = lambda rr, z, s: (cx + c0 * (rr + e) + t[0] * w * s, cy + c1 * (rr + e) + t[1] * w * s, z)
            M.face([Q(r0, z0, -1), Q(r0, z0, 1), Q(r1, z1, 1), Q(r1, z1, -1)], mul(rib, 1.0 if j % 2 else 0.94), (c0, c1, 0.3), mat=rm)
    lr = max(0.5, R * 0.08); zt = H
    for k in range(8):
        a0 = math.pi * k / 4; a1 = math.pi * (k + 1) / 4
        M.face([P(a0, lr, zt - 0.2), P(a1, lr, zt - 0.2), P(a1, lr, zt + R * 0.07), P(a0, lr, zt + R * 0.07)], rib, (math.cos(a0), math.sin(a0), 0), mat=rm)
        M.face([P(a0, lr * 1.2, zt + R * 0.07), P(a1, lr * 1.2, zt + R * 0.07), (cx, cy, zt + R * 0.07 + lr * 1.6)], mul(rib, 0.95 if k % 2 else 1.05), None, mat=rm)
    box(M, cx, cy, 0.07, 0.07, zt + R * 0.07 + lr * 1.4, zt + R * 0.2 + 1.5, mul(rib, 0.85))

def barrel(M, x, y, z, r, ln, ang, wood, hoop, seg=12):
    """Big wooden barrel lying on its side (pack special barrels; generic shape)."""
    ca, sa = math.cos(ang), math.sin(ang)
    def P(s, t):   # s along the barrel -1..1, t angle round it
        bulge = r * (1.0 + 0.12 * (1 - s * s)); return (x + ca * s * ln / 2 - sa * bulge * math.cos(t), y + sa * s * ln / 2 + ca * bulge * math.cos(t), z + r + bulge * math.sin(t))
    ss = [-1, -0.75, -0.6, -0.2, 0.2, 0.6, 0.75, 1]
    for i in range(len(ss) - 1):
        c = hoop if i in (1, 5) else mul(wood, 0.95 if i % 2 else 1.0)
        for k in range(seg):
            t0 = 2 * math.pi * k / seg; t1 = 2 * math.pi * (k + 1) / seg
            M.face([P(ss[i], t0), P(ss[i + 1], t0), P(ss[i + 1], t1), P(ss[i], t1)], c, None)
    for s in (-1, 1):
        M.face([P(s, 2 * math.pi * k / seg) for k in range(seg)], mul(wood, 0.8), None)

def plane(M, x, y, z, ln, ang, body, trim):
    """Small crashed propeller plane on a shop (pack special plane): fuselage, wings and tail, nose tipped down.
    Generic shape only, no markings."""
    ca, sa = math.cos(ang), math.sin(ang); tilt = 0.2
    def P(a, b, c):   # a along the plane (nose +), b across, c up
        zz = z + c + a * -tilt
        return (x + ca * a - sa * b, y + sa * a + ca * b, zz)
    r = ln * 0.11; seg = 8; st = [-0.5, -0.3, 0.25, 0.45, 0.5]; rs = [0.35, 1.0, 1.0, 0.75, 0.45]
    for i in range(len(st) - 1):
        for k in range(seg):
            t0 = 2 * math.pi * k / seg; t1 = 2 * math.pi * (k + 1) / seg
            q = [P(st[i] * ln, rs[i] * r * math.cos(t0), rs[i] * r * math.sin(t0)), P(st[i + 1] * ln, rs[i + 1] * r * math.cos(t0), rs[i + 1] * r * math.sin(t0)),
                 P(st[i + 1] * ln, rs[i + 1] * r * math.cos(t1), rs[i + 1] * r * math.sin(t1)), P(st[i] * ln, rs[i] * r * math.cos(t1), rs[i] * r * math.sin(t1))]
            M.face(q, mul(body, 0.92 if k % 2 else 1.0), None)
    M.face([P(0.5 * ln, 0.45 * r * math.cos(2 * math.pi * k / seg), 0.45 * r * math.sin(2 * math.pi * k / seg)) for k in range(seg)], trim, None)
    w = ln * 0.55
    for c in (0.0, 0.06):   # wing (two faces so it shows from above and below)
        M.face([P(0.12 * ln, -w, c), P(0.12 * ln, w, c), P(-0.08 * ln, w * 0.9, c), P(-0.08 * ln, -w * 0.9, c)], mul(body, 0.97), (0, 0, 1) if c else (0, 0, -1))
    M.face([P(-0.42 * ln, -w * 0.32, r * 0.2), P(-0.42 * ln, w * 0.32, r * 0.2), P(-0.5 * ln, w * 0.28, r * 0.2), P(-0.5 * ln, -w * 0.28, r * 0.2)], body, (0, 0, 1))
    M.face([P(-0.38 * ln, 0, r * 0.6), P(-0.5 * ln, 0, r * 0.6), P(-0.5 * ln, 0, r * 2.4)], trim, None)
    M.face([P(-0.38 * ln, 0, r * 0.6), P(-0.5 * ln, 0, r * 2.4), P(-0.5 * ln, 0, r * 0.6)], trim, None)

# ---------- dressing for themed buildings (pack special keys of the same names); generic shapes, spots and sizes estimated
def checks(M, x, y, hw, hd, z0, z1, ang, col, cell=1.5):
    """Block with a two-tone chequer on its walls."""
    ca, sa = math.cos(ang), math.sin(ang); q = [(x + ca * a - sa * b, y + sa * a + ca * b) for a, b in ((-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd))]; dk = mul(col, .74)
    for i in range(4):
        A, Bp = q[i], q[(i + 1) % 4]; L = math.dist(A, Bp); n = max(1, round(L / cell)); m = max(1, round((z1 - z0) / cell)); nr = (Bp[1] - A[1], A[0] - Bp[0], 0)
        W = lambda u, z: (A[0] + (Bp[0] - A[0]) * u, A[1] + (Bp[1] - A[1]) * u, z)
        for a in range(n):
            for b in range(m): za, zb = z0 + (z1 - z0) * b / m, z0 + (z1 - z0) * (b + 1) / m; M.face([W(a / n, za), W((a + 1) / n, za), W((a + 1) / n, zb), W(a / n, zb)], col if (a + b) % 2 else dk, nr)
    M.face([(*p, z1) for p in q], mul(col, 1.08), (0, 0, 1))

def pyramid(M, x, y, w, z0, z1, ang, cols, steps=3):
    """Sand-coloured stepped pyramid with sloping sides and a flat top."""
    ca, sa = math.cos(ang), math.sin(ang); Q = lambda i, r, z: (lambda a, b: (x + ca * a - sa * b, y + sa * a + ca * b, z))(*((-r, -r), (r, -r), (r, r), (-r, r))[i % 4])
    for s in range(steps):
        a, b = w / 2 * (1 - .27 * s), w / 2 * (1 - .27 * s - .2); za, zb = z0 + (z1 - z0) * s / steps, z0 + (z1 - z0) * (s + 1) / steps; c = cols[s % len(cols)]; n = w / 2 * (1 - .27 * (s + 1))
        for i in range(4):
            M.face([Q(i, a, za), Q(i + 1, a, za), Q(i + 1, b, zb), Q(i, b, zb)], mul(c, 1.0 if i % 2 else .9), None)
            if s < steps - 1: M.face([Q(i, b, zb), Q(i + 1, b, zb), Q(i + 1, n, zb), Q(i, n, zb)], mul(c, 1.1), (0, 0, 1))
        if s == steps - 1: M.face([Q(i, b, zb) for i in range(4)], mul(c, 1.1), (0, 0, 1))

def ball_tree(M, x, y, z, hgt, r, leaf, trunk):
    limb(M, (x, y, z - .3), (x, y, z + hgt), r * .2, r * .15, trunk, seg=5); bush(M, x, y, z + hgt - r * .35, r, leaf, 9, 6)

def palm(M, x, y, z, hgt, seed, leaf, trunk):
    r = random.Random(seed); tx, ty = x + r.uniform(-.7, .7), y + r.uniform(-.7, .7); limb(M, (x, y, z - .3), (tx, ty, z + hgt), .24, .15, trunk, seg=4); n = 7; a0 = r.random() * 6
    for k in range(n):
        a = a0 + 2 * math.pi * k / n; ca, sa = math.cos(a), math.sin(a); l1, l2 = 1.5, 2.9 + r.uniform(-.3, .3); w = .5
        T = lambda d, s, dz: (tx + ca * d - sa * s, ty + sa * d + ca * s, z + hgt + dz); c = mul(leaf, r.uniform(.85, 1.1))
        M.face([T(0, 0, 0), T(l1, -w, .5), T(l1, w, .5)], c, (0, 0, 1)); M.face([T(l1, -w, .5), T(l2, 0, -.7), T(l1, w, .5)], mul(c, .86), (0, 0, 1))

def scrim(M, A, Bp, z0, lo_, hi_, waves, cols, seed, th=.3):
    """Painted hill skyline standing along a roof edge: a rolling silhouette in two greens."""
    L = math.dist(A, Bp); u = ((Bp[0] - A[0]) / L, (Bp[1] - A[1]) / L); o = (u[1], -u[0]); r = random.Random(seed); n = max(6, round(L / 2.2)); ph = [r.random() * 6.28 for _ in range(3)]
    for k_, (sc, back, c) in enumerate(((1.0, .5, cols[1]), (.62, .1, cols[0]))):
        f = lambda t: z0 + (lo_ + (hi_ - lo_) * (.5 + .32 * math.sin(2 * math.pi * waves * t + ph[k_]) + .18 * math.sin(2 * math.pi * waves * 2.3 * t + ph[2]))) * sc * min(1, .35 + 6 * min(t, 1 - t))
        P = lambda t, z, d: (A[0] + u[0] * L * t - o[0] * d, A[1] + u[1] * L * t - o[1] * d, z)
        for i in range(n):
            a, b = i / n, (i + 1) / n
            M.face([P(a, z0 - .3, back), P(b, z0 - .3, back), P(b, f(b), back), P(a, f(a), back)], c, (*o, 0)); M.face([P(a, z0 - .3, back + th), P(b, z0 - .3, back + th), P(b, f(b), back + th), P(a, f(a), back + th)], mul(c, .8), (-o[0], -o[1], 0))
            M.face([P(a, f(a), back), P(b, f(b), back), P(b, f(b), back + th), P(a, f(a), back + th)], mul(c, 1.08), (0, 0, 1))

def doorway(M, x, y, n_, w, hgt, frame, dark, z=0.05, round_=True, seg=8):
    """Dark arched doorway with a raised frame, standing just in front of a wall that faces n_."""
    t = (-n_[1], n_[0]); hw = w / 2; zs = z + hgt - (hw if round_ else 0); P = lambda u, zz, d: (x + t[0] * u + n_[0] * d, y + t[1] * u + n_[1] * d, zz); nr = (*n_, 0)
    prof = lambda k: [(-k, z)] + ([(k * math.cos(math.pi * (1 - i / seg)), zs + k * math.sin(math.pi * i / seg)) for i in range(seg + 1)] if round_ else [(-k, zs + k - hw), (k, zs + k - hw)]) + [(k, z)]
    a, b = prof(hw), prof(hw + .45)
    M.face([P(u, zz, .12) for u, zz in a], dark, nr)
    for i in range(len(a) - 1): M.face([P(*a[i], .4), P(*a[i + 1], .4), P(*b[i + 1], .4), P(*b[i], .4)], frame, nr); M.face([P(*b[i], .4), P(*b[i + 1], .4), P(*b[i + 1], 0), P(*b[i], 0)], mul(frame, .85), None); M.face([P(*a[i], .4), P(*a[i + 1], .4), P(*a[i + 1], .1), P(*a[i], .1)], mul(frame, .7), None)

def cone_house(M, x, y, z0, tiers, wc, tc, rc, sides=12):
    """Round tower in tiers: each a stone drum (radius, top) under a flared cone skirt (overhang, rise); the last one ends in a point."""
    P = lambda k, r, z: (x + r * math.cos(2 * math.pi * k / sides), y + r * math.sin(2 * math.pi * k / sides), z); za = z0
    for i, (r, zt, ov, rise) in enumerate(tiers):
        nx = tiers[i + 1][0] if i + 1 < len(tiers) else 0.0
        for k in range(sides):
            s = 1.0 if k % 2 else .93; nr = (math.cos(2 * math.pi * (k + .5) / sides), math.sin(2 * math.pi * (k + .5) / sides), 0)
            M.face([P(k, r, za), P(k + 1, r, za), P(k + 1, r, zt), P(k, r, zt)], mul(wc, s), nr); M.face([P(k, r, zt), P(k + 1, r, zt), P(k + 1, r + ov, zt - .25), P(k, r + ov, zt - .25)], mul(tc, .8), None)
            m = (r + ov) * .5 + nx * .5 - .12 * (r + ov - nx); zm = zt - .25 + rise * .42
            M.face([P(k, r + ov, zt - .25), P(k + 1, r + ov, zt - .25), P(k + 1, m, zm), P(k, m, zm)], mul(rc, s), (*nr[:2], .5)); q = [P(k, m, zm), P(k + 1, m, zm), P(k + 1, nx, zt + rise), P(k, nx, zt + rise)]
            M.face(q[:3] if nx == 0 else q, mul(rc, s * 1.05), (*nr[:2], .5))
        za = zt + rise - .3
    limb(M, (x, y, za), (x, y, za + 1.6), .12, .05, tc, seg=5)

def nearest_wall(rings, q):
    """The wall point nearest q over CCW outline and courtyard rings: (point, outward normal)."""
    best = None
    for j, rg in enumerate(rings):
        for i in range(len(rg)):
            A, Bp = rg[i], rg[(i + 1) % len(rg)]; L = math.dist(A, Bp)
            if L < .5: continue
            t = max(0.0, min(L, ((q[0] - A[0]) * (Bp[0] - A[0]) + (q[1] - A[1]) * (Bp[1] - A[1])) / L)); c = (A[0] + (Bp[0] - A[0]) * t / L, A[1] + (Bp[1] - A[1]) * t / L); d = math.dist(c, q); s = -1 if j else 1
            if best is None or d < best[0]: best = (d, c, (s * (Bp[1] - A[1]) / L, -s * (Bp[0] - A[0]) / L))
    return best[1], best[2]

def dress(M, sp, ring, holes, h, spot):
    H = lambda q, k, d: hexc(q[k]) if len(q) > k else hexc(d)
    for q in sp.get('checks', []): x, y = spot(q, 'chequered block'); checks(M, x, y, q[2] / 2, q[3] / 2, q[4], q[5], math.radians(q[7]), hexc(q[6]))            # x, y, width, depth, bottom, top, colour, angle
    for q in sp.get('pyramids', []): x, y = spot(q, 'pyramid'); pyramid(M, x, y, q[2], h - .2, q[3], math.radians(q[4]), [hexc(c) for c in sp.get('pyramidColors', ['#cf9860', '#b97e49'])])   # x, y, width, top, angle
    for q in sp.get('pipes', []): x, y = spot(q, 'pipe'); pipe(M, x, y, q[2], q[3], q[4], H(q, 5, '#3fa648'), 10)                                                    # x, y, radius, bottom, top, colour
    for i, q in enumerate(sp.get('ballTrees', [])): x, y = spot(q, 'tree'); ball_tree(M, x, y, q[2], q[3], q[4], H(q, 5, '#3f9d3a'), hexc('#8a5f3a'))             # x, y, bottom, trunk, crown radius, colour
    for i, q in enumerate(sp.get('palms', [])): x, y = spot(q, 'palm'); palm(M, x, y, q[2], q[3], i + 5, hexc('#5f9a3f'), hexc('#8a6a48'))                         # x, y, bottom, height
    for i, q in enumerate(sp.get('scrims', [])): scrim(M, B(q[0], q[1]), B(q[2], q[3]), h, q[4], q[5], q[6], [hexc(c) for c in sp.get('scrimColors', ['#57b84c', '#3d9a45'])], i + 2)    # along a roof edge, outside on the right: x0, y0, x1, y1, low, high, waves
    for q in sp.get('doorways', []):   # x, y (snapped to the nearest wall), width, height, frame colour, round?, bottom
        c, n_ = nearest_wall([ring] + list(holes), B(q[0], q[1])); doorway(M, c[0], c[1], n_, q[2], q[3], hexc(q[4]), hexc('#231f20'), q[6] if len(q) > 6 else .05, q[5] if len(q) > 5 else True)
    for q in sp.get('ruins', []):      # x0, y0, x1, y1 along a wall, height above the ground, colours: uneven stone blocks and a round window ring
        a, b = B(*q[:2]), B(*q[2:4]); L = math.dist(a, b); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); r = random.Random(int(L)); s = 0.0; an = math.atan2(u[1], u[0])
        while s < L:
            w = min(L - s, r.uniform(1.8, 4.2)); t = s + w / 2; z = q[4] * r.uniform(.72, 1.1); c = mul(hexc(q[5]), r.uniform(.85, 1.12)); x, y = a[0] + u[0] * t, a[1] + u[1] * t; d = r.uniform(.5, 1.0)
            box(M, x, y, w / 2 - .04, d, .05, z, c, an); 
            if r.random() < .55: box(M, x, y, w * .32, d + .28, z * .35, z * .62, mul(c, 1.12), an)
            if r.random() < .4: box(M, x + u[0] * .4, y + u[1] * .4, w * .22, d * .7, z, z + r.uniform(.6, 1.6), mul(c, .94), an)
            s += w
        for t, R_ in q[6] if len(q) > 6 else []: hoop(M, (a[0] + u[0] * L * t, a[1] + u[1] * L * t, R_ + 1.6), R_, .75, (-u[1], u[0], 0), mul(hexc(q[5]), 1.1), 14)
    for q in sp.get('banners', []):    # x, y, facing (degrees on the map), width, bottom, top, colour
        x, y = B(q[0], q[1]); a = math.radians(q[2]); fx, fy = math.cos(a), math.sin(a); W = lambda s, z: (x - fy * s, y + fx * s, z); hw = q[3] / 2
        M.face([W(-hw, q[4] + hw * .7), W(0, q[4]), W(hw, q[4] + hw * .7), W(hw, q[5]), W(-hw, q[5])], hexc(q[6]), (fx, fy, 0)); M.face([W(-hw - .2, q[5]), W(hw + .2, q[5]), W(hw + .2, q[5] + .25), W(-hw - .2, q[5] + .25)], mul(hexc(q[6]), .6), (fx, fy, 0))
    ch = sp.get('coneHouse')
    if ch:                             # pale castle: round tiered towers and a gate house (at, face = degrees the gate looks at)
        wc, tc, rc = hexc(ch['wall']), hexc(ch['trim']), hexc(ch['roof'])
        for t in ch['towers']: x, y = spot(t, 'castle tower'); cone_house(M, x, y, h - .5, t[2], wc, tc, rc)
        for b in ch.get('halls', []):  # x, y, length, width, top, angle, roof rise
            x, y = spot(b, 'castle hall'); an = math.radians(b[5]); sq = rect_poly((x, y), (math.cos(an), math.sin(an)), b[2] / 2, b[3] / 2)
            for i in range(4): wall(M, sq[i], sq[(i + 1) % 4], h - .5, b[4], [], [(h - .5, b[4] - .4, wc), (b[4] - .4, b[4], tc)])
            hiproof(M, (x, y), (math.cos(an), math.sin(an)), b[2] / 2 + .3, b[3] / 2 + .3, b[4], b[6], rc)
        for d in ch.get('gates', []): x, y = B(d[0], d[1]); a = math.radians(d[2]); doorway(M, x, y, (math.cos(a), math.sin(a)), d[3], d[4], tc, hexc('#3a3136'), h + .02)

def set_back(M, ring, h, fr, pal, idx):
    """Show building with a lower themed front: a strip `depth` metres deep behind the themed walls stops at `top`, and the
    plain box rises behind it. Outer walls stay on the OSM outline. Returns the box outline and the height at a point."""
    from shapely.geometry import Polygon, LineString, Point
    from shapely.ops import unary_union
    p, r, top, dp = B(*fr['near']), fr['r'], fr['top'], fr.get('depth', 8); n = len(ring); E = [(ring[i], ring[(i + 1) % n]) for i in range(n)]
    P = Polygon(ring); near = [e for e in E if math.dist(((e[0][0] + e[1][0]) / 2, (e[0][1] + e[1][1]) / 2), p) <= r]
    strip = unary_union([LineString(e).buffer(dp, cap_style=2, join_style=2) for e in near] + [Point(e[0]).buffer(dp * .7, 2) for e in near]).intersection(P)
    box_ = P.difference(strip.buffer(.01)); k = fr.get('plain', 6)   # one plain box: nooks and arms narrower than 2 k go to the low part
    box_ = box_.buffer(-k, join_style=2).buffer(k, join_style=2).intersection(P); box_ = max(getattr(box_, 'geoms', [box_]), key=lambda g: g.area); box_ = Polygon(box_.simplify(.25).exterior)
    low = P.difference(box_); sw = hexc(pal.get('showWall', pal['wall'])); outer = P.exterior
    bx = ccw([tuple(v) for v in list(box_.exterior.coords)[:-1]]); wash = 2 if pal.get('nightWash') else 0
    fac = pal.get('facade') or {}; fl = floors_for(top, fac) if fac.get('cells') else []; rows = wall_rows(0, top, hexc(pal['wall']), hexc(pal['base']), hexc(pal['trim']), fac, fl, True)
    plain = lambda z0, z1: wall_rows(z0, z1, sw, mul(sw, .9), mul(sw, 1.04), {}, [], z0 == 0)
    for i, (A, Bp) in enumerate(E):   # outer walls, whole OSM edges: themed ones to `top`, the rest to the box height where the box reaches them
        L = math.dist(A, Bp); mid = ((A[0] + Bp[0]) / 2, (A[1] + Bp[1]) / 2)
        if (A, Bp) in near:
            M.mat = wash; wall(M, A, Bp, 0, top, [], rows)
            if fr.get('crenels') and L > 2: merlons(M, A, Bp, top, hexc(pal['trim']))
            M.mat = 0
            if fl and L > 1.5: add_windows(M, A, Bp, windows_for(L, top, fac, fl, (idx + 1) * 1000 + i))
        else: z = h if box_.distance(Point(mid)) < .3 else top; wall(M, A, Bp, 0, z, openings(L, z, pal, True) if L > 1.5 else [], plain(0, z))
    for i in range(len(bx)):   # the box walls that rise behind the strip
        A, Bp = bx[i], bx[(i + 1) % len(bx)]; mid = Point((A[0] + Bp[0]) / 2, (A[1] + Bp[1]) / 2)
        if outer.distance(mid) > .3 or outer.distance(Point(A)) > .3 or outer.distance(Point(Bp)) > .3:   # 4 cm back, so a stretch that follows an outer wall never flickers against it
            L = math.dist(A, Bp); ix, iy = -(Bp[1] - A[1]) / L * .04, (Bp[0] - A[0]) / L * .04; wall(M, (A[0] + ix, A[1] + iy), (Bp[0] + ix, Bp[1] + iy), top - .5, h, [], plain(top - .5, h))
    rc = hexc(fr.get('roof', pal['roof']))
    for g in getattr(low, 'geoms', [low]):
        if g.area < 1 or g.geom_type != 'Polygon': continue
        rg = ccw([tuple(v) for v in list(g.exterior.coords)[:-1]]); M.face([(x, y, top) for x, y in rg], rc, (0, 0, 1))
    if fr.get('mansard'):   # steep slate roof rising behind the themed walls, with dormers
        rs = fr['mansard']; sl = hexc(pal['roof'])
        for i, (A, Bp) in enumerate(near):
            L = math.dist(A, Bp)
            if L < 1.2: continue
            u = ((Bp[0] - A[0]) / L, (Bp[1] - A[1]) / L); o = (u[1], -u[0]); Q = lambda s, d, z: (A[0] + u[0] * s - o[0] * d, A[1] + u[1] * s - o[1] * d, z)
            M.face([Q(0, .1, top), Q(L, .1, top), Q(L, 1.5, top + rs), Q(0, 1.5, top + rs)], mul(sl, 1.0 if i % 2 else .94), (*o, .5)); M.face([Q(0, 1.5, top + rs), Q(L, 1.5, top + rs), Q(L, min(dp, 5), top + rs + .5), Q(0, min(dp, 5), top + rs + .5)], mul(sl, 1.1), (0, 0, 1))
            for j in range(int(L // 4)):
                c = Q(L * (j + .5) / int(L // 4), .9, 0); D = facing(M, c[0], c[1], o); box(D, 0, .2, .75, .8, top, top + 2.1, hexc(pal['trim'])); D.face([(-.5, -.62, top + .35), (.5, -.62, top + .35), (.5, -.62, top + 1.8), (-.5, -.62, top + 1.8)], hexc(pal['glass']), (0, -1, 0)); hiproof(D, (0, .2), (1, 0), .95, .95, top + 2.1, .8, mul(sl, .85))
    return bx, lambda q: h if box_.contains(Point(q)) else top

# ---------- small set pieces: ride entrances, tents, wagons, spinning rides (pack props and spinRides)
class Local:
    """A Mesh seen through a turned and moved frame: x to the right as you face the piece, y away from you, z up."""
    def __init__(self, M, R, t): self.M, self.R, self.t = M, R, t
    mat = property(lambda s: s.M.mat, lambda s, v: setattr(s.M, 'mat', v))
    def turn(self, v): return tuple(sum(self.R[i][k] * v[k] for k in range(3)) for i in range(3))
    def face(self, vs, c, want=None, uv=None, mat=None):
        q = [self.turn(v) for v in vs]
        return self.M.face([tuple(a + b for a, b in zip(v, self.t)) for v in q], c, self.turn(want) if want is not None else None, uv, mat)

class Backed(Local):
    """The frame of a piece that stands against a wall h metres high: faces that look into that wall are left out, nobody can see them."""
    def __init__(self, L, h): super().__init__(L.M, L.R, L.t); self.h = h
    def face(self, vs, c, want=None, uv=None, mat=None):
        if want is not None and want[1] > .9 * math.hypot(*want) and max(v[2] for v in vs) <= self.h and min(v[1] for v in vs) > -.45: return None
        return super().face(vs, c, want, uv, mat)

def facing(M, x, y, face, z=0.0):
    """Frame of a piece at (x, y) whose front looks along face (scene directions)."""
    k = math.hypot(*face); fx, fy = face[0] / k, face[1] / k
    return Local(M, ((-fy, -fx, 0), (fx, -fy, 0), (0, 0, 1)), (x, y, z))

def lathe(M, x, y, prof, cols, seg=12, a0=0.0, level=False):
    """Turned shape: profile [(radius, z)], panels in turn take the colours (tents, domes, posts, pads); level: each step of the profile takes the next colour."""
    P = lambda k, r, z: (x + r * math.cos(a0 + 2 * math.pi * k / seg), y + r * math.sin(a0 + 2 * math.pi * k / seg), z)
    for i, ((r0, z0), (r1, z1)) in enumerate(zip(prof, prof[1:])):
        for k in range(seg):
            q = [P(k, r0, z0), P(k + 1, r0, z0), P(k + 1, r1, z1), P(k, r1, z1)]
            if r1 < 1e-3: q = q[:3]
            elif r0 < 1e-3: q = q[1:]
            a = a0 + 2 * math.pi * (k + .5) / seg; M.face(q, mul(cols[(i if level else k) % len(cols)], 1.0 if k % 2 else .94), (math.cos(a) * abs(z1 - z0), math.sin(a) * abs(z1 - z0), (r0 - r1) * (1 if z1 >= z0 else -1) + 1e-4))

def bow_roof(M, x, y, z, w, d, rise, t, col, edge, seg=6):
    """Curved wagon roof: an arc across its width with a thick coloured edge."""
    f = lambda i: (x + w * (i / seg - .5), z + rise * (1 - (2 * i / seg - 1) ** 2))
    for i in range(seg):
        (a, za), (b, zb) = f(i), f(i + 1)
        M.face([(a, y - d / 2, za + t), (b, y - d / 2, zb + t), (b, y + d / 2, zb + t), (a, y + d / 2, za + t)], mul(col, 1.0 if i % 2 else .92), (0, 0, 1))
        for sg in (-1, 1): M.face([(a, y + sg * d / 2, za), (b, y + sg * d / 2, zb), (b, y + sg * d / 2, zb + t), (a, y + sg * d / 2, za + t)], edge, (0, sg, 0))
    for i in (0, seg): a, za = f(i); M.face([(a, y - d / 2, za), (a, y + d / 2, za), (a, y + d / 2, za + t), (a, y - d / 2, za + t)], mul(edge, .85), (1 if i else -1, 0, 0))

PAINT = [0]
def part(M, q):
    """One part of a set piece. Every length in metres, in the piece's own frame (see Local); colours are hex."""
    k, *a = q; c = lambda v: [hexc(x) for x in v] if isinstance(v, list) else hexc(v); g = lambda i, d: a[i] if len(a) > i else d
    if k == 'box': box(M, a[0], a[1], a[2] / 2, a[3] / 2, a[4], a[5], c(a[6]), math.radians(g(7, 0)))            # x, y, width, depth, bottom, top, colour, turn
    elif k == 'bar': limb(M, a[0], a[1], a[2], a[3], c(a[4]), g(5, 5))                                            # from, to, radius at each end, colour, sides
    elif k == 'bent':                                                                                            # points, radius at each end, colour, sides
        n = len(a[0]) - 1; r = lambda i: a[1] + (a[2] - a[1]) * i / n
        for i in range(n): limb(M, a[0][i], a[0][i + 1], r(i), r(i + 1), c(a[3]), g(4, 5))
    elif k == 'post':                                                                                            # foot, head, radius at each end, colour bands, sides
        n = len(a[4]); L = lambda t: [u + (v - u) * t for u, v in zip(a[0], a[1])]
        for i in range(n): limb(M, L(i / n), L((i + 1) / n), a[2] + (a[3] - a[2]) * i / n, a[2] + (a[3] - a[2]) * (i + 1) / n, c(a[4][i]), g(5, 6))
    elif k == 'ball': ball(M, a[0], a[1], a[2], a[3], c(a[4]), g(5, 8), g(6, 5))                                   # x, y, z, radius, colour
    elif k == 'turn': lathe(M, a[0], a[1], a[2], c(a[3]), g(4, 12), math.radians(g(5, 0)))   # x, y, [[radius, z]...], [colours], sides, turn
    elif k == 'spun': lathe(M, a[0], a[1], a[2], c(a[3]), g(4, 12), math.radians(g(5, 0)), True)   # like turn, but each step of the profile has its own colour
    elif k == 'sheet': M.face([tuple(v) for v in a[0]], c(a[1]), (0, -1, 0))                                       # corners, colour
    elif k == 'cloth':                                                                                           # x, y, width, bottom, top, colour, border: hanging cloth
        x, y, w, z0, z1 = a[:5]
        if g(6, None): M.face([(x - w / 2, y, z0), (x + w / 2, y, z0), (x + w / 2, y, z1), (x - w / 2, y, z1)], c(a[6]), (0, -1, 0)); w *= .84; z0 += .08 * (z1 - z0); z1 -= .08 * (z1 - z0); y -= .04
        M.face([(x - w / 2, y, z0), (x + w / 2, y, z0), (x + w / 2, y, z1), (x - w / 2, y, z1)], c(a[5]), (0, -1, 0))
    elif k == 'door' and not isinstance(g(5, True), bool): raise SystemExit('a door in props.json has its height where "round" (true or false) belongs: %s' % q)
    elif k == 'door': doorway(M, a[0], a[1], (0, -1), a[2], a[3], c(a[4]), hexc('#231f20'), g(6, .05), g(5, True))     # x, y, width, height, frame, round, bottom
    elif k == 'hoop': hoop(M, a[0], a[1], a[2], a[3], c(a[4]), g(5, 20))                                          # centre, radius, thickness, axis, colour, sides
    elif k == 'arch': ring_arch(M, (a[0], a[1]), (0, -1), a[2], a[3], a[4], a[5], c(a[6]), a[7], g(8, 14))          # x, y, inner, outer radius, front, back, colour, springing height
    elif k == 'fan':                                                                                             # x, y, z, inner radius and depth, outer radius and depth, panes, panel, rib: glazed fan over an arch
        x, y, z, r0, d0, r1, d1, n = a[:8]; P = lambda t, r, d: (x + r * math.cos(t), y - d, z + r * math.sin(t)); T = lambda i: math.radians(8 + 164 * i / n)
        for i in range(n): M.face([P(T(i), r0, d0), P(T(i + 1), r0, d0), P(T(i + 1), r1, d1), P(T(i), r1, d1)], mul(c(a[8]), 1.0 if i % 2 else .93), (0, 0, 1))
        for i in range(n + 1): limb(M, P(T(i), r0, d0 + .1), P(T(i), r1 + .2, d1 + .12), .13, .1, c(a[9]), 4)
        for r, d in ((r0, d0), (r1, d1)):
            for i in range(n): limb(M, P(T(i), r, d + .06), P(T(i + 1), r, d + .06), .1, .1, c(a[9]), 4)
    elif k == 'gable': gable(M, a[0], a[1], a[2], a[3], a[4], (0, -1), {'roof': a[5], 'barge': a[6], 'wood': a[7], 'door': '#2f2620'})   # x, y, width, height, depth, roof, barge board, wood
    elif k == 'bow': bow_roof(M, a[0], a[1], a[2], a[3], a[4], a[5], a[6], c(a[7]), c(a[8]), g(9, 6))               # x, y, z, width, depth, rise, thickness, roof, edge
    elif k == 'hip': hiproof(M, (a[0], a[1]), (1, 0), a[2] / 2, a[3] / 2, a[4], a[5], c(a[6]))                      # x, y, width, depth, z, rise, colour
    elif k == 'pediment':                                                                                        # x, y, width, depth, z, rise, colour: low triangle on top
        x, y, w, d, z, r, col = a[0], a[1], a[2] / 2, a[3] / 2, a[4], a[5], c(a[6]); f = lambda s: [(x - w, y + s, z), (x + w, y + s, z), (x, y + s, z + r)]
        M.face(f(-d), col, (0, -1, 0)); M.face(f(d), mul(col, .85), (0, 1, 0)); M.face([f(-d)[0], f(-d)[2], f(d)[2], f(d)[0]], mul(col, 1.08), (0, 0, 1)); M.face([f(-d)[1], f(-d)[2], f(d)[2], f(d)[1]], mul(col, .95), (0, 0, 1))
    elif k == 'wheel':                                                                                           # centre, radius, axis, rim, spokes
        hoop(M, a[0], a[1], .1, a[2], c(a[3]), 12)
        ax = Vector(a[2]).normalized(); u = ax.orthogonal().normalized(); v = ax.cross(u)
        for i in range(4): e = (u * math.cos(math.pi * i / 4) + v * math.sin(math.pi * i / 4)) * a[1]; limb(M, tuple(Vector(a[0]) - e), tuple(Vector(a[0]) + e), .06, .06, c(g(4, a[3])), 3)
    elif k == 'cask': lathe(M, a[0], a[1], [(a[2] * .82, a[3]), (a[2], a[3] + a[4] * .3), (a[2], a[3] + a[4] * .7), (a[2] * .82, a[3] + a[4]), (0, a[3] + a[4])], [c(g(5, '#8a5a30'))], 8)   # x, y, radius, bottom, height, colour
    elif k == 'fence':                                                                                           # points on the ground, height, post, rail
        for (p0, p1) in zip(a[0], a[0][1:]):
            L = math.dist(p0, p1); n = max(1, round(L / 2.4)); an = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
            for i in range(n): t = i / n; box(M, p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t, .13, .13, .05, a[1], c(a[2]), an)
            for z in (.45, .85): box(M, (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, L / 2, .05, a[1] * z - .09, a[1] * z + .09, c(a[3]), an)
        box(M, *a[0][-1][:2], .13, .13, .05, a[1], c(a[2]))
    elif k == 'bush': bush(M, a[0], a[1], .05, a[2], c(a[3]), 7, 4)                                                # x, y, radius, colour
    elif k == 'clump': clump(M, a[0], a[1], a[2], a[3], c(a[4]), g(5, 5))                                          # x, y, z, radius, colour, sides: leafy lump
    elif k == 'lattice': lattice(M, a[0], a[1], a[2], a[3], a[4], a[5], a[6], 0, c(a[7]), c(a[8]), c(a[9]))          # x, y, half width at foot and top, bottom, top, tiers, bars, bands, core
    elif k == 'windows':                                                                                         # x0, x1, y, columns, [bottoms], width, height, frame, glass: plain painted windows
        x0, x1, y, n, zs, w, h_ = a[:7]
        for z in zs:
            for i in range(n):
                x = x0 + (x1 - x0) * (i + .5) / n; M.face([(x - w / 2 - .22, y, z - .2), (x + w / 2 + .22, y, z - .2), (x + w / 2 + .22, y, z + h_ + .22), (x - w / 2 - .22, y, z + h_ + .22)], c(a[7]), (0, -1, 0))
                for s in (-1, 1): e = s * w * .27; M.face([(x + e - w * .22, y - .03, z), (x + e + w * .22, y - .03, z), (x + e + w * .22, y - .03, z + h_), (x + e - w * .22, y - .03, z + h_)], c(a[8]), (0, -1, 0))
    elif k == 'lit':                                                                                             # x, y, width, bottom, top, atlas cell, [left, bottom, right, top] share of the cell: a window from the shared designs, so it lights up at night
        x, y, w, z0, z1, cell = a[:6]; u0, v0, u1, v1 = g(6, [0, 0, 1, 1]); q = cell_uv(cell); U = lambda s, t: (q[0][0] + (q[2][0] - q[0][0]) * s, q[0][1] + (q[2][1] - q[0][1]) * t)
        M.face([(x - w / 2, y, z0), (x + w / 2, y, z0), (x + w / 2, y, z1), (x - w / 2, y, z1)], (1, 1, 1), (0, -1, 0), [U(u0, v0), U(u1, v0), U(u1, v1), U(u0, v1)], 1)
    elif k == 'pagoda':                                                                                          # x, y, width, bottom, tiers, tier height, wall, roof, trim: roofs in tiers with a spire
        x, y, w, z, n, th = a[:6]; wc, rf, tr = c(a[6]), c(a[7]), c(a[8])
        for i in range(n):
            u = w * (1 - .27 * i); box(M, x, y, u / 2, u / 2, z, z + th * .62, wc)
            for s_ in range(4):   # dark openings on every side
                t_ = s_ * math.pi / 2; q = lambda e, v: (x + math.cos(t_) * e - math.sin(t_) * (-u / 2 - .04), y + math.sin(t_) * e + math.cos(t_) * (-u / 2 - .04), v)
                for e in (-u * .26, u * .26): M.face([q(e - u * .11, z + th * .1), q(e + u * .11, z + th * .1), q(e + u * .11, z + th * .5), q(e - u * .11, z + th * .5)], mul(rf, .55), (math.sin(t_), -math.cos(t_), 0))
            z += th * .62; e0, e1, zt = u / 2 + u * .2, u * .73 / 2 if i < n - 1 else .12, z + th * (.38 if i < n - 1 else .8)
            box(M, x, y, e0, e0, z - .12, z + .04, tr); em = (e0 + e1) / 2; zm = z + (zt - z) * .36   # a roof that sweeps up
            for (ra, za), (rb, zb) in (((e0, z + .04), (em, zm)), ((em, zm), (e1, zt))):
                A = [(x - ra, y - ra, za), (x + ra, y - ra, za), (x + ra, y + ra, za), (x - ra, y + ra, za)]; C_ = [(x - rb, y - rb, zb), (x + rb, y - rb, zb), (x + rb, y + rb, zb), (x - rb, y + rb, zb)]
                for j in range(4): M.face([A[j], A[(j + 1) % 4], C_[(j + 1) % 4], C_[j]], mul(rf, 1 - .06 * (j % 2)), (0, 0, 1))
            z = zt - .05
        lathe(M, x, y, [(.3, z), (.34, z + .4), (.1, z + .7), (0, z + 1.7)], [tr], 6)
    elif k == 'flags':                                                                                           # from, to, sag, count, colours, size: little flags on a sagging line
        A, Z_, sg, n, cs, sz = a; P = lambda t: tuple(A[j] + (Z_[j] - A[j]) * t - (sg * 4 * t * (1 - t) if j == 2 else 0) for j in range(3))
        for i in range(n):
            p, q = P((i + .12) / n), P((i + .88) / n); M.face([p, q, (q[0], q[1], q[2] - sz), (p[0], p[1], p[2] - sz)], c(cs[i % len(cs)]), (0, -1, 0)); M.face([p, q, (q[0], q[1], q[2] - sz), (p[0], p[1], p[2] - sz)], c(cs[i % len(cs)]), (0, 1, 0))
    elif k == 'thatch':                                                                                          # x0, x1, back y, front y, back z, front z, colour: straw awning with a ragged front edge
        x0, x1, yb, yf, zb, zf, col = *a[:6], c(a[6]); n = max(3, round((x1 - x0) / 1.05)); rr = random.Random(round((x0 + x1 + zb) * 7)); X = lambda i: x0 + (x1 - x0) * i / n
        for i in range(n):
            t = mul(col, rr.uniform(.8, 1.12)); d = rr.uniform(.25, .75); m = (X(i) + X(i + 1)) / 2
            M.face([(X(i), yb, zb), (X(i + 1), yb, zb), (X(i + 1), yf, zf), (X(i), yf, zf)], t, (0, -.4, 1))
            M.face([(X(i), yf, zf), (X(i + 1), yf, zf), (m, yf - .15, zf - d)], mul(t, .85), (0, -1, .1))
            M.face([(X(i), yb, zb - .12), (X(i + 1), yb, zb - .12), (X(i + 1), yf, zf - .12), (X(i), yf, zf - .12)], mul(col, .5), (0, 0, -1))
    elif k == 'paint':                                                                                           # [[x, z]...], y, width, colour: painted ribbon on a wall, straight pieces
        PAINT[0] = (PAINT[0] + 1) % 6   # ribbons that cross lie one over the other, they never flicker
        for n_, ((xa, za), (xb, zb)) in enumerate(zip(a[0], a[0][1:])):
            yp = a[1] - PAINT[0] * .024 - n_ % 2 * .012; L = math.hypot(xb - xa, zb - za) or 1; u, w = (xb - xa) / L * a[2] * .2, (zb - za) / L * a[2] * .2; dx, dz = -(zb - za) / L * a[2] / 2, (xb - xa) / L * a[2] / 2
            M.face([(xa - u - dx, yp, za - w - dz), (xb + u - dx, yp, zb + w - dz), (xb + u + dx, yp, zb + w + dz), (xa - u + dx, yp, za - w + dz)], c(a[3]), (0, -1, 0))
    elif k == 'plate':                                                                                           # [[x, z]...], front y, back y, colour, edge colour: a flat cut-out standing upright
        p, y0, y1, col = a[0], a[1], a[2], c(a[3]); ed = c(g(4, a[3])); n = len(p); sg = 1 if sarea([tuple(v) for v in p]) > 0 else -1
        M.face([(x, y0, z) for x, z in p], col, (0, -1, 0)); M.face([(x, y1, z) for x, z in p], mul(col, .85), (0, 1, 0))
        for (xa, za), (xb, zb) in zip(p, p[1:] + p[:1]): M.face([(xa, y0, za), (xb, y0, zb), (xb, y1, zb), (xa, y1, za)], mul(ed, .92), ((zb - za) * sg, 0, -(xb - xa) * sg))
    elif k == 'hips':                                                                                            # x, y, [[width, depth, z]...], colour, top colour: a body or roof that narrows in steps, like a sweeping hipped roof
        x, y, lv, col = a[0], a[1], a[2], c(a[3]); R4 = lambda w, d, z: [(x - w / 2, y - d / 2, z), (x + w / 2, y - d / 2, z), (x + w / 2, y + d / 2, z), (x - w / 2, y + d / 2, z)]
        for u, v in zip(lv, lv[1:]):
            A, C_ = R4(*u), R4(*v)
            for j in range(4):
                nr = ((0, -1), (1, 0), (0, 1), (-1, 0))[j]; run = ((u[1] - v[1]) if j % 2 == 0 else (u[0] - v[0])) / 2; dz = v[2] - u[2]
                M.face([A[j], A[(j + 1) % 4], C_[(j + 1) % 4], C_[j]], mul(col, (1, .92, .95, .88)[j]), (nr[0] * abs(dz), nr[1] * abs(dz), run * (1 if dz >= 0 else -1) + 1e-4))
        if min(lv[-1][:2]) > .05: M.face(R4(*lv[-1]), mul(c(g(4, a[3])), 1.05), (0, 0, 1))
    elif k == 'copies':                                                                                          # [[dx, dy, dz]...], parts
        for d in a[0]: [part(Local(M, ((1, 0, 0), (0, 1, 0), (0, 0, 1)), tuple(d)), w) for w in a[1]]
    elif k == 'mirror': [(part(M, w), part(Local(M, ((-1, 0, 0), (0, 1, 0), (0, 0, 1)), (0, 0, 0)), w)) for w in a[0]]   # parts drawn on both sides of the middle
    else: raise SystemExit(f'props.json: unknown part {k!r}')

def tent(M, x, y, r, z0, z1, cols, trim, seg=12):
    """Marquee: a swept cloth cone on a scalloped valance, with a gilt ball on its pole."""
    lathe(M, x, y, [(r, z0 - .55), (r + .12, z0), (r * .55, z0 + (z1 - z0) * .34), (r * .2, z0 + (z1 - z0) * .72), (0, z1)], cols, seg)
    limb(M, (x, y, z1 - .3), (x, y, z1 + .9), .08, .06, trim, 4); ball(M, x, y, z1 + 1.0, .26, trim, 6, 4)

def bay(M, c, n_, w, d, top, rise, pal, seed, wash):
    """Projecting bay on a wall: windowed like its land, under a stone gable (stepped sides) and a short roof running back."""
    u = (-n_[1], n_[0]); an = math.atan2(u[1], u[0]); m = (c[0] + n_[0] * (d / 2 - .3), c[1] + n_[1] * (d / 2 - .3)); sq = rect_poly(m, u, w / 2, d / 2 + .3)
    M.mat = 2 if wash else 0; prism_walls(M, sq, .05, top, dict(pal, strata=None, facade=dict(pal.get('facade') or {}, door=None)), False, seed=seed)
    L = facing(M, c[0] + n_[0] * d, c[1] + n_[1] * d, n_); wc, tc, rc = hexc(pal['wall']), hexc(pal['trim']), hexc(pal['roof']); n = 4; M.mat = 2 if wash else 0
    for i in range(n): hw = w / 2 * (1 - i / n) + .12; box(L, 0, .25, hw, .3, top + rise * i / n, top + rise * (i + 1) / n, mul(wc, 1.12 if i % 2 else 1.04))
    box(L, 0, .25, .14, .14, top + rise, top + rise + 1.1, tc); M.mat = 0
    e = d + 3.5; z = top - .1
    for s in (-1, 1): L.face([(s * w / 2, .4, z), (0, .4, z + rise * .86), (0, e, z + rise * .86), (s * w / 2, e, z)], mul(rc, 1.0 if s > 0 else .86), (s, 0, 1))

# ---------- mountains, great trees and hanging rocks (park packs; generic shapes, heights and spots estimated unless a source says so)
def shrink(ring, d):
    """The outline moved inwards by d on every side, with sharp corners: a list of rings (it can fall apart in several)."""
    from shapely.geometry import Polygon
    g = Polygon(ring).buffer(-d, join_style='mitre', mitre_limit=20) if d else Polygon(ring)
    return [[tuple(q) for q in p.exterior.coords[:-1]] if p.exterior.is_ccw else [tuple(q) for q in p.exterior.coords[:-1]][::-1] for p in getattr(g, 'geoms', [g]) if p.area > 0.02]

def full_roof(M, ring, h, a, pal):
    """One pitched roof over the whole outline (pack roofStyle 'hipped'): every wall has its own slope and the slopes meet in hips,
    valleys and ridges, so no flat deck shows. roofPitch = rise per metre inwards, roofRise = where a wide building levels off."""
    from mathutils.geometry import delaunay_2d_cdt
    r0 = ccw(thin(ring, min(0.7, 0.35 + a / 4000))); rc = hexc(pal['roof']); tc = hexc(pal['trim']); pitch = pal.get('roofPitch', 0.55); dk = pal.get('roofDeck'); most = (dk[1] if dk and a > dk[0] else pal.get('roofRise', 6.0)) / pitch   # roofDeck [area, rise]: a larger building gets a sloped rim round a level middle
    if len(r0) < 3 or abs(area(r0) - area(ring)) > 0.08 * area(ring): r0 = ccw(ring)
    if pal.get('roofTidy') and a > 60:   # roofTidy: bays and steps of the wall narrower than twice this (metres) get a flat cap; the sloped roof keeps to the plain shape behind them
        from shapely.geometry import Polygon
        t = pal['roofTidy']; g_ = Polygon(ring).buffer(0); q = g_.buffer(-t, join_style='mitre', mitre_limit=3).buffer(t, join_style='mitre', mitre_limit=3).intersection(g_)
        q = max(getattr(q, 'geoms', [q]), key=lambda v: v.area); q = q.simplify(.7)
        if q.geom_type == 'Polygon' and q.area > .8 * g_.area and len(q.exterior.coords) > 3: r0 = ccw(clean([tuple(v) for v in q.exterior.coords[:-1]]))
        else: return False
    if len(r0) < len(ring): M.face([(x, y, h) for x, y in ring], mul(rc, 0.8), (0, 0, 1))   # closes the slivers where the roof line is simpler than the wall
    Z = lambda d: h + 0.02 + d * pitch
    def slope(poly, d0, d1):   # one roof plane: tone by the way it faces
        (x0, y0, _), (x1, y1, _) = poly[0], poly[1]; L = math.dist((x0, y0), (x1, y1)) or 1
        M.face(poly, rc if pal.get('roofEven') else mul(rc, 1.0 + 0.09 * ((y1 - y0) / L * -0.6 + (x1 - x0) / L * 0.8)), (0, 0, 1))
    def moved(r, dd):   # where each corner of r goes when all sides move in by dd
        out = []; n = len(r)
        for i in range(n):
            a_, b_, c_ = r[i - 1], r[i], r[(i + 1) % n]; u = (b_[0] - a_[0], b_[1] - a_[1]); v = (c_[0] - b_[0], c_[1] - b_[1]); lu, lv = math.hypot(*u), math.hypot(*v)
            if lu < 1e-9 or lv < 1e-9: return None
            n0 = (-u[1] / lu, u[0] / lu); n1 = (-v[1] / lv, v[0] / lv); k = 1 + n0[0] * n1[0] + n0[1] * n1[1]
            if k < 1e-3: return None
            out.append((b_[0] + (n0[0] + n1[0]) / k * dd, b_[1] + (n0[1] + n1[1]) / k * dd))
        return out
    def same(r, dd):   # the moved outline when no corner has met another yet, else None
        m = moved(r, dd); g = shrink(r, dd)
        if not m or len(g) != 1 or len(clean(g[0], 0.01)) != len(clean(m, 0.01)): return None
        return m if all(min(math.dist(q, w) for w in g[0]) < 0.02 for q in m) and abs(area(m) - area(g[0])) < 0.05 else None
    todo = [(r0, 0.0, 0)]
    while todo:
        r, d, deep = todo.pop(); left = most - d
        if left <= 0.05 or deep > 60: M.face([(x, y, Z(d)) for x, y in r], rc if pal.get('roofEven') else mul(rc, 1.05), (0, 0, 1)); continue
        lo, hi = 0.0, left
        if same(r, left): lo = left
        else:
            for _ in range(16):
                md = (lo + hi) / 2
                if same(r, md): lo = md
                else: hi = md
        cur = r
        if lo > 0.03:
            m = same(r, lo) or moved(r, lo); n = len(r)
            for i in range(n):
                j = (i + 1) % n; q = [(*r[i], Z(d)), (*r[j], Z(d)), (*m[j], Z(d + lo)), (*m[i], Z(d + lo))]
                if math.dist(m[i], m[j]) < 0.02: q = q[:3]
                slope(q, d, d + lo)
            cur = clean(m, 0.02); d += lo
        if most - d <= 0.05: todo.append((cur, d, deep + 1)); continue
        if len(cur) < 3 or area(cur) < 0.05: continue
        if lo > 0.03 and same(cur, 0.05): todo.append((cur, d, deep + 1)); continue   # corners only merged: the slopes go straight on
        # corners meet here: a narrow strip is filled with triangles up to the outline(s) that go on from there
        st = 0.08; parts = shrink(cur, st); pts = [Vector(q) for q in cur]; ed = [(i, (i + 1) % len(cur)) for i in range(len(cur))]; hs = [Z(d)] * len(cur)
        parts = [clean(p, 0.02) for p in parts]; parts = [p for p in parts if len(p) >= 3 and area(p) > 0.05]
        for p in parts: b0 = len(pts); pts += [Vector(q) for q in p]; hs += [Z(d + st)] * len(p); ed += [(b0 + i, b0 + (i + 1) % len(p)) for i in range(len(p))]
        vs, _, fs, ov, *_ = delaunay_2d_cdt(pts, ed, [], 1, 1e-5)
        for f_ in fs:
            c = [sum(vs[i][k] for i in f_) / len(f_) for k in (0, 1)]
            if not inside(*c, cur) or any(inside(*c, p) for p in parts): continue
            t3 = [(vs[i][0], vs[i][1], max(hs[o] for o in ov[i]) if ov[i] else Z(d)) for i in f_]; (ax, ay, az), (bx, by, bz) = [[t3[k][j] - t3[0][j] for j in range(3)] for k in (1, 2)]
            nx, ny, nz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx; ln = math.hypot(nx, ny) * (1 if nz > 0 else -1) or 1   # the same tone as the slope it belongs to, else it shows as a stripe
            M.face(t3, mul(rc, 1.0 + (0.09 * (nx / ln * -0.6 - ny / ln * 0.8) if abs(ln) > 1e-9 and abs(nz) < 60 * abs(ln) else 0)), (0, 0, 1))
        todo += [(p, d + st, deep + 1) for p in parts]
    e0 = [q if math.dist(q, w) < .3 else w for q, w in zip(moved(r0, -.05) or r0, r0)]   # the eave board stands 5 cm proud of the wall, so the two never share a plane and flicker
    for A, Bp in zip(e0, e0[1:] + e0[:1]):   # eave board
        M.face([(*A, h + 0.02), (*Bp, h + 0.02), (*Bp, h - 0.32), (*A, h - 0.32)], mul(tc, 0.9), (Bp[1] - A[1], A[0] - Bp[0], 0))
    return True

def masses(M, ring, holes, h, pal, sp, name):
    """Raised blocks and roofs of one building (pack special `masses`): the tall box behind a low front, a hipped roof over one wing.
    ring = map points, which must lie on the building's own OSM outline, so a block can't stick out or sit crooked; top = height of its walls;
    base = where they start (default: the building's height); style flat or hipped (pitch, rise, eaves = overhang in metres); crenels."""
    from shapely.geometry import Polygon
    foot = Polygon(ring, holes).buffer(0.05)
    for i, q in enumerate(sp['masses']):
        r = ccw([B(*v) for v in q['ring']])
        if not foot.contains(Polygon(r)): raise SystemExit(f'model.json special {name!r}: mass {i} leaves its OSM footprint')
        z0, z1 = q.get('base', h - 0.05), q['top']; p = dict(pal, wall=q.get('wall', pal['wall']), roof=q.get('roof', pal['roof']), trim=q.get('trim', pal['trim']), roofPitch=q.get('pitch', .5), roofRise=q.get('rise', 3))
        if z1 > z0 + .1:
            wc = hexc(p['wall']); rows = wall_rows(z0, z1, wc, wc, hexc(p['trim']), {}, [], False)
            for A, Bp in zip(r, r[1:] + r[:1]): wall(M, A, Bp, z0, z1, [], rows)
        if q.get('crenels'):
            for A, Bp in zip(r, r[1:] + r[:1]):
                if math.dist(A, Bp) > 2: merlons(M, A, Bp, z1, hexc(p['trim']))
        e = q.get('eaves', 0); o = shrink(r, -e)[0] if e else r
        if e: M.face([(x, y, z1 - .3) for x, y in o], mul(hexc(p['trim']), .6), (0, 0, -1))   # underside of the overhang
        roof(M, o, z1, q.get('style', 'flat'), area(o), p, 1.0)

def rough(x, y, k, seed=0):
    """Repeatable smooth noise in -1..1 (sums of sines), k = size of its features in metres."""
    a = x / k * 6.283 + seed * 1.7; b = y / k * 6.283 + seed * 2.9
    return (math.sin(a + 1.3 * math.sin(b * .7)) + math.sin(b * 1.1 + 1.7 * math.sin(a * .6)) + math.sin((a + b) * .8 + 1.1)) / 3
def surface(ring, height_at, step, keep=(), holes=(), loops=None):
    """Triangles over a ring (CCW, map frame) with a height for every corner. Edge corners stay on the ring; inner corners sit on a
    staggered grid. holes stay open; loops (a list) gets the corner indices of each hole's edge. Returns ([(x, y, z)], [triangles], [indices of the edge corners in order])."""
    from mathutils.geometry import delaunay_2d_cdt
    from mathutils import Vector as V
    def cut(ring_): return [(A[0] + (Bp[0] - A[0]) * k / n, A[1] + (Bp[1] - A[1]) * k / n) for A, Bp in zip(ring_, ring_[1:] + ring_[:1]) for n in [max(1, round(math.dist(A, Bp) / step))] for k in range(n)]
    edge = cut(ring); nr = len(edge); lines = [(i, (i + 1) % nr) for i in range(nr)]
    for h_ in holes:
        q_ = cut(h_); k0 = len(edge); ids = list(range(k0, k0 + len(q_))); edge += q_; lines += list(zip(ids, ids[1:] + ids[:1]))
        if loops is not None: loops.append(ids)
    xs_ = [q[0] for q in ring]; ys_ = [q[1] for q in ring]; pts = list(edge); rr = random.Random(5); j = 0; y = min(ys_)
    while y < max(ys_):
        x = min(xs_) + (step / 2 if j % 2 else 0)
        while x < max(xs_):
            q = (x + rr.uniform(-.22, .22) * step, y + rr.uniform(-.22, .22) * step)
            if inside(*q, ring) and not any(inside(*q, h_) for h_ in holes) and min(math.dist(q, e) for e in edge) > step * .55: pts.append(q)
            x += step
        y += step * .87; j += 1
    pts += [q for q in keep if inside(*q, ring)]
    vs, es, fs, *_ = delaunay_2d_cdt([V(q) for q in pts], lines, [], 1, 1e-4)
    out = [(v.x, v.y, height_at(v.x, v.y)) for v in vs]; tr = []
    for f in fs:
        c = [sum(out[i][k] for i in f) / 3 for k in (0, 1)]
        if inside(*c, ring) and not any(inside(*c, h_) for h_ in holes): tr.append(tuple(f))
    return out, tr, list(range(nr))
HILLT = None
def hill_at(x, y):
    """Height of the park's hill (pack terrain.json) above the flat ground at a map point; 0 in a flat park. The app lays the ground over
    the hill and lifts the buildings; set pieces and cable towers get their height here."""
    global HILLT
    if HILLT is None:
        fn = os.path.join(PARK, 'terrain.json'); T = json.load(open(fn, encoding='utf-8')) if os.path.exists(fn) else {'v': [], 't': []}; v = T['v']; P_ = [(v[i], v[i + 1], v[i + 2] / 10) for i in range(0, len(v), 3)]
        HILLT = [q for i in range(0, len(T['t']), 3) for q in [[P_[k] for k in T['t'][i:i + 3]]] if any(c[2] for c in q)]
    for a, b, c in HILLT:
        if not (min(a[0], b[0], c[0]) <= x <= max(a[0], b[0], c[0]) and min(a[1], b[1], c[1]) <= y <= max(a[1], b[1], c[1])): continue
        d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(d) < 1e-9: continue
        u = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / d; w = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / d
        if u >= -1e-6 and w >= -1e-6 and u + w <= 1 + 1e-6: return max(0.0, a[2] + u * (b[2] - a[2]) + w * (c[2] - a[2]))
    return 0.0

def track_points(ride, step=1.0):
    """[(x, y, z, shown)] every step metres along the tracks of a ride (park.json coasters: height profile and `inside` stretches),
    on their OSM lines, in the model's frame. The heights are the ones the app draws (src/core/track.js heightAt), counted from the
    park's hill where it has one: the model is made on flat ground."""
    out = []
    for c in rides(PARK):
        if c['ride'] != ride: continue
        for t in c['tracks']:
            ln = t.get('line') or next((f['p'] for f in F if f['k'] == 'C' and tuple(f['p'][0]) == tuple(t['first'])), None)
            if not ln: raise SystemExit(f'park.json coasters: no track line starts at {t["first"]}')
            if not t.get('open') and tuple(ln[0]) != tuple(ln[-1]): ln = list(ln) + [ln[0]]
            L = sum(math.dist(a, b) for a, b in zip(ln, ln[1:])); z = t['z']; n = len(z)
            if not t.get('open'): z = [[q[0] - L, q[1]] for q in z[-2:]] + z + [[q[0] + L, q[1]] for q in z[:2]]; n = len(z)
            sl = [(b[1] - a[1]) / max(1e-6, b[0] - a[0]) for a, b in zip(z, z[1:])]; tn = [0] + [0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in zip(sl, sl[1:])] + [0]
            def hz(d):
                if d <= z[0][0]: return z[0][1]
                if d >= z[-1][0]: return z[-1][1]
                i = next(i for i in range(n - 1) if z[i + 1][0] >= d); h = z[i + 1][0] - z[i][0]; u = (d - z[i][0]) / h
                return (2 * u ** 3 - 3 * u * u + 1) * z[i][1] + (u ** 3 - 2 * u * u + u) * h * tn[i] + (3 * u * u - 2 * u ** 3) * z[i + 1][1] + (u ** 3 - u * u) * h * tn[i + 1]
            hid = lambda d: any(a < d < b if a <= b else d > a or d < b for a, b in t.get('inside', []))
            d = 0.0
            for a, b in zip(ln, ln[1:]):
                l = math.dist(a, b); m = max(1, round(l / step))
                for k in range(m): q = d + l * k / m; e = (a[0] + (b[0] - a[0]) * k / m, a[1] + (b[1] - a[1]) * k / m); out.append((*B(*e), hz(q) - hill_at(*e), not hid(q)))
                d += l
    return out
def round_track(hz, mt):
    """Rock heights that leave a ride's track free (rocks.crags `track`): below the rails with a bank up either side where the track
    shows, and over it where it runs in a tunnel. Returns the new height function and extra corners along the open track."""
    cell = {}; w = mt.get('half', 2.3); bank = mt.get('bank', 2.4)   # an entry of a `track` list may be [ride, half, bank] with its own room and steepness
    T = [(*q, *own) for r_ in ([mt['track']] if isinstance(mt['track'], str) else mt['track']) for own in [(w, bank) if isinstance(r_, str) else r_[1:]] for q in track_points(r_ if isinstance(r_, str) else r_[0])]
    for q in T: cell.setdefault((int(q[0] // 6), int(q[1] // 6)), []).append(q)
    def near(x, y, r=2): i, j = int(x // 6), int(y // 6); return [q for a in range(i - r, i + r + 1) for b in range(j - r, j + r + 1) for q in cell.get((a, b), ())]
    def hz2(x, y):
        h = hz(x, y); lo, hi = 0, 1e9
        for qx, qy, qz, shown, qw, qb in near(x, y):
            d = math.hypot(x - qx, y - qy)
            if shown: hi = min(hi, max(.03, qz - 1.5) + max(0, d - qw) * qb)
            elif d < 5: lo = max(lo, qz + 4 - max(0, d - 2.6) * 1.5)
        return min(max(h, lo), hi)
    keep = []
    for a, b in zip(T, T[1:]):
        L_ = math.dist(a[:2], b[:2])
        if not 0 < L_ < 3: continue
        nx, ny = -(b[1] - a[1]) / L_, (b[0] - a[0]) / L_
        if not a[3] and not any(q[3] for q in near(*a[:2], 1) if abs(q[2] - a[2]) < 3): continue   # in a tunnel only the rock round its mouths needs its own corners
        w = a[4]
        for k in (-w, w, -w - 1.6, w + 1.6) if a[3] else (-2.4, 2.4, -5, 5):
            q = (a[0] + nx * k, a[1] + ny * k)
            if all(math.dist(q, v) > (2.7 if abs(k) == w else 3.3) for v in keep[-160:]) and all(math.dist(q, v) > 1.8 for v in keep): keep.append(q)
    return hz2, keep
def butte(M, x, y, w, top, cols, cap, seed=1, n=9):
    """An upright weathered rock (rocks.crags `buttes`): it narrows upwards in ledges, with bands of colour and a rounded top; cap = colour of the top."""
    rr = random.Random(seed); lv = [(0, 1.12), (.14, 1.0), (.33, .8), (.4, .88), (.57, .62), (.63, .7), (.8, .46), (.86, .52), (.95, .36), (1, .14)]; rib = [1 + rr.uniform(-.2, .12) for _ in range(n)]; rg = []
    for i, (t, k) in enumerate(lv):
        rg.append([(x + math.cos(a) * w * k * r * rr.uniform(.93, 1.07), y + math.sin(a) * w * k * r * rr.uniform(.93, 1.07), top * t + (rr.uniform(-.025, .025) * top if 0 < i < len(lv) - 1 else 0)) for a, r in ((2 * math.pi * (j + .5 * (i % 2)) / n, rib[j]) for j in range(n))])
    for i, (lo_, up) in enumerate(zip(rg, rg[1:])):
        c = cols[(i + seed) % len(cols)] if not cap or i < len(lv) - 3 else cap
        for j in range(n):
            k = (j + 1) % n; o = (lo_[j][0] + lo_[k][0] - 2 * x, lo_[j][1] + lo_[k][1] - 2 * y, .3)
            for t in ((lo_[j], lo_[k], up[j]), (lo_[k], up[k], up[j])) if i % 2 == 0 else ((lo_[j], lo_[k], up[k]), (lo_[j], up[k], up[j])): M.face(t, mul(c, rr.uniform(.9, 1.06)), o)
    M.face(rg[-1], mul(cap or cols[-1], 1.05), (0, 0, 1))
def mountain(M, ring, mt, seed=1, holes=()):
    """Rock massif on a building outline (pack special mountain). peaks: [x, y, top, spread, sharpness]; edge: height at the outline;
    foot: the least height anywhere (1.5; near 0 for boulders that rise out of the ground);
    snow: height where the snow line starts, or [from, to] for streaks that grow denser with height; rock colours from low to high; step: size of the facets in metres."""
    pk = [(*B(q[0], q[1]), q[2], q[3], q[4] if len(q) > 4 else 1.35) for q in mt['peaks']]; low = mt.get('edge', 6); foot = mt.get('foot', 1.5); ru = mt.get('rough', 2.2); cl = mt.get('columns')
    def hz(x, y):
        d_ = min(seg_dist((x, y), r_[i - 1], r_[i]) for r_ in (ring, *holes) for i in range(len(r_))); t = 0.0
        for px, py, top, sp_, pw in pk: t = max(t, top * max(0.0, 1 - math.dist((x, y), (px, py)) / sp_) ** pw)
        k = min(1.0, d_ / 5); base_ = low * (1 + .55 * rough(x, y, 19, seed))
        if cl:   # columns: the height jumps from one rock column to the next, so the sides stand upright
            gx, gy = x / cl[0], y / cl[0]; bx, by, bd = 0, 0, 9e9
            for ix in range(math.floor(gx) - 1, math.floor(gx) + 2):
                for iy in range(math.floor(gy) - 1, math.floor(gy) + 2):
                    q_ = random.Random(ix * 7919 + iy * 104729 + seed); e_ = (ix + q_.random() - gx) ** 2 + (iy + q_.random() - gy) ** 2
                    if e_ < bd: bd = e_; bx = q_.random()
            return max(foot, base_ + max(0, t - base_) * (.45 + .55 * k) + cl[1] * (bx - .35))
        return max(foot, base_ * (1 - k * .15) + max(0, t - base_) * (.35 + .65 * k) + ru * k * (rough(x, y, 9, seed) + .6 * rough(x, y, 4.3, seed + 3)) * (0.4 if any(math.dist((x, y), q[:2]) < 2 for q in pk) else 1))
    more = []
    if mt.get('track'): hz, more = round_track(hz, mt)
    vs, tr, ed = surface(ring, hz, mt.get('step', 3.2), [q[:2] for q in pk] + more, holes, inner := []); cols = [hexc(c) for c in mt['rock']]; sn = mt.get('snow'); hi = max(q[2] for q in pk); rr = random.Random(seed)
    def tone(tri):
        z = sum(v[2] for v in tri) / 3; u = [tri[1][i] - tri[0][i] for i in range(3)]; w = [tri[2][i] - tri[0][i] for i in range(3)]
        n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]); L_ = math.sqrt(sum(q * q for q in n)) or 1; up = abs(n[2]) / L_
        x, y = tri[0][:2]; k = min(len(cols) - 1.001, max(0, z / hi * (len(cols) - 1) + .5 * rough(x, y, 14, seed + 7))); c = mix(cols[int(k)], cols[int(k) + 1], k - int(k)) if len(cols) > 1 else cols[0]
        if isinstance(sn, list): snowy = (z - sn[0]) / (sn[1] - sn[0]) + .55 * rough(x, y, 7, seed + 1) + .25 * rough(x, y, 3.1, seed + 5) > .5   # [from, to]: streaks from the first height, all white above the second
        else: snowy = sn and z > sn + 5 * rough(x, y, 11, seed + 1) and up > .22
        if snowy: c = mix(c, hexc(mt.get('snowColor', '#f3f6fa')), .93)
        elif mt.get('moss') and up > mt.get('mossUp', .62) + (.12 * rough(x, y, 6, seed + 11) if 'mossUp' in mt else 0) and z < mt.get('mossTop', 14) + 5 * rough(x, y, 13, seed): c = mix(c, hexc(mt['moss']), .75)
        return mul(c, rr.uniform(.9, 1.07) * (.86 + .2 * up))
    for f in tr: t = [vs[i] for i in f]; M.face(t, tone(t), (0, 0, 1))
    for a, b in [e for r_ in (ed, *inner) for e in zip(r_, r_[1:] + r_[:1])]:
        A, Bp = vs[a], vs[b]; o = (Bp[1] - A[1], A[0] - Bp[0], 0)
        M.face([(A[0], A[1], 0), (Bp[0], Bp[1], 0), Bp, A], mul(cols[0], .82 + .16 * rr.random()), o)
def great_tree(M, ring, gt, seed=1):
    """A giant broad tree on a building outline (pack special greatTree): root buttresses out to the outline, a flared trunk, branches
    and a crown of leaf clumps. at: map x, y of the trunk; h: total height; trunk: radius; crown: radius. A plain tree, nothing carved in it."""
    x0, y0 = B(*gt['at']); H = gt['h']; tr_ = gt['trunk']; cr = gt['crown']; bark = hexc(gt.get('bark', '#9a8468')); rr = random.Random(seed); ph = [rr.uniform(0, 6.283) for _ in range(5)]
    low = gt.get('edge', 3.5)
    def hz(x, y):
        d = math.dist((x, y), (x0, y0)); a = math.atan2(y - y0, x - x0); rib = .5 + .5 * math.sin(7 * a + 1.2 * math.sin(2 * a + ph[0]) + d * .06)
        return low * (.55 + .6 * rib) + (H * .24) * max(0, min(1, 1 - (d - tr_ * .8) / (tr_ * 2.2))) ** 2.4 * (.62 + .5 * rib)
    vs, tri, ed = surface(ring, hz, gt.get('step', 3.0)); moss = hexc(gt.get('moss', '#7f9a57'))
    for f in tri:
        t = [vs[i] for i in f]; z = sum(v[2] for v in t) / 3; d = math.dist(t[0][:2], (x0, y0)); M.face(t, mul(mix(moss, bark, min(1, max(0, z / low - .75) / 1.6)), rr.uniform(.88, 1.06)), (0, 0, 1))
    for i, a in enumerate(ed):
        b = ed[(i + 1) % len(ed)]; A, Bp = vs[a], vs[b]; M.face([(A[0], A[1], 0), (Bp[0], Bp[1], 0), Bp, A], mul(bark, .72 + .14 * rr.random()), (Bp[1] - A[1], A[0] - Bp[0], 0))
    # trunk: a fluted column that leans out into the branches
    n = 22; lv = [(0.10, 1.55), (.2, 1.15), (.32, .95), (.44, .9), (.54, 1.05), (.6, 1.3)]; rg = []
    for t, k in lv: rg.append([(x0 + tr_ * k * (1 + .13 * math.sin(7 * a + ph[1] + t * 5) + .05 * math.sin(15 * a + ph[2])) * math.cos(a), y0 + tr_ * k * (1 + .13 * math.sin(7 * a + ph[1] + t * 5) + .05 * math.sin(15 * a + ph[2])) * math.sin(a), H * t) for a in (2 * math.pi * i / n for i in range(n))])
    for lo_, up in zip(rg, rg[1:]):
        for i in range(n):
            j = (i + 1) % n; m = (lo_[i][0] - x0, lo_[i][1] - y0, 0); M.face([lo_[i], lo_[j], up[j]], mul(bark, rr.uniform(.86, 1.06)), m); M.face([lo_[i], up[j], up[i]], mul(bark, rr.uniform(.86, 1.06)), m)
    top_ = lambda z: z if z < H - 4 else H - 4 * math.exp(-(z - H + 4) / 4)   # the crown rounds off below the published height, it is not cut flat
    lf = [hexc(c) for c in gt.get('leaf', ['#5f8f3f', '#6f9f49', '#547f38', '#7fae55'])]; k = 0
    for nb, rad, zz, sz in gt.get('clumps', [[13, .74, .66, .27], [11, .5, .8, .29], [6, .24, .93, .25], [9, .42, .62, .22]]):   # how many, how far out, how high, size (shares of crown and height)
        for i in range(nb):
            a = 2 * math.pi * (i + .5 * (k % 2)) / nb + rr.uniform(-.12, .12); d = cr * rad * rr.uniform(.9, 1.1); x, y, z = x0 + d * math.cos(a), y0 + d * math.sin(a), H * zz * rr.uniform(.97, 1.03); r_ = cr * sz * rr.uniform(.88, 1.12)
            if rad > .3 and zz < .9: limb(M, (x0 + tr_ * .7 * math.cos(a), y0 + tr_ * .7 * math.sin(a), H * .46), (x, y, z - r_ * .3), tr_ * .2, tr_ * .08, mul(bark, .95), 5)
            bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1); c = lf[k % len(lf)]; k += 1
            j = {v: 1 + rr.uniform(-.13, .13) for v in bm.verts}
            for f in bm.faces:
                q = [(x + v.co.x * r_ * j[v], y + v.co.y * r_ * j[v], top_(z + v.co.z * r_ * .62 * j[v])) for v in f.verts]; M.face(q, mul(c, .72 + .34 * (f.calc_center_median().z + 1) / 2 + rr.uniform(-.05, .05)), tuple(f.normal))
            bm.free()
def ray_out(ring, c, a):
    """Distance from c to the ring in direction a (the farthest crossing)."""
    dx, dy = math.cos(a), math.sin(a); best = 0.0
    for p, q in zip(ring, ring[1:] + ring[:1]):
        ex, ey = q[0] - p[0], q[1] - p[1]; den = dx * ey - dy * ex
        if abs(den) < 1e-9: continue
        t = ((p[0] - c[0]) * ey - (p[1] - c[1]) * ex) / den; u = ((p[0] - c[0]) * dy - (p[1] - c[1]) * dx) / den
        if t > 0 and -1e-6 <= u <= 1 + 1e-6: best = max(best, t)
    return best
def moss_ball(M, x, y, z, r, col, rr):
    """Low clump of green on top of a rock."""
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1); j = {v: 1 + rr.uniform(-.2, .2) for v in bm.verts}
    for f in bm.faces:
        if f.calc_center_median().z > -.45: M.face([(x + v.co.x * r * j[v], y + v.co.y * r * j[v], z + v.co.z * r * .6 * j[v]) for v in f.verts], mul(col, .74 + .3 * (f.calc_center_median().z + 1) / 2 + rr.uniform(-.06, .06)), tuple(f.normal))
    bm.free()
def rock_mass(M, reach, c, z0, zw, z1, foot, cols, green, seed=1, seg=16, moss=5, drip=0, root='#4f4232'):
    """One faceted rock, widest at zw and tapering to a narrow foot at z0 (it floats when z0 is in the air): upright ribs of
    rock, green over the top and hanging a little way down its sides. reach(angle) = half width at its widest."""
    rr = random.Random(seed); an = [2 * math.pi * k / seg for k in range(seg)]; rib = [1 + rr.uniform(-.17, .05) for _ in an]; tone = [cols[rr.randrange(len(cols))] for _ in an]; H = z1 - z0; lo = zw - z0; hi = z1 - zw
    lev = [(z0, foot), (z0 + lo * .3, foot + (1 - foot) * .42), (z0 + lo * .68, foot + (1 - foot) * .8), (zw, 1.0), (zw + hi * .4, .98), (zw + hi * .78, .9), (z1 - hi * .05, .66)]
    rg = []
    for li, (z, k) in enumerate(lev):
        rg.append([(c[0] + math.cos(a) * reach(a) * k * r_ * (1 + rr.uniform(-.06, .06)), c[1] + math.sin(a) * reach(a) * k * r_ * (1 + rr.uniform(-.06, .06)), z + (rr.uniform(-.05, .05) * H if 0 < li < len(lev) else (rr.uniform(-.09, .02) * H if li == 0 and z0 > 1 else 0))) for a, r_ in zip(an, rib)])
    for li, (A_, C_) in enumerate(zip(rg, rg[1:])):
        for i in range(seg):
            j = (i + 1) % seg; o = (math.cos(an[i] + math.pi / seg), math.sin(an[i] + math.pi / seg), -.4 if li < 3 else .25)
            t = (li + .5) / (len(lev) - 1); c1 = mul(tone[i], (.8 + .32 * t) * rr.uniform(.9, 1.08))
            for tri in ((A_[i], A_[j], C_[j]), (A_[i], C_[j], C_[i])):
                g_ = li == 5 and rr.random() < .8 or li == 4 and rr.random() < .42 or li == 3 and rr.random() < .14
                M.face(tri, mul(green, rr.uniform(.78, 1.05)) if g_ else mul(c1, rr.uniform(.95, 1.05)), o)
    tc = (c[0], c[1], z1); bc = (c[0], c[1], z0 - (H * .05 if z0 > 1 else 0))
    for i in range(seg):
        j = (i + 1) % seg; M.face((rg[-1][i], rg[-1][j], tc), mul(green, rr.uniform(.85, 1.08)), (0, 0, 1))
        if z0 > 1: M.face((rg[0][i], rg[0][j], bc), mul(tone[i], .55), (0, 0, -1))
    for k in range(moss):
        a = rr.uniform(0, 6.283); d = reach(a) * rr.uniform(.2, .68); q = min(1, d / reach(a) / .84); moss_ball(M, c[0] + math.cos(a) * d, c[1] + math.sin(a) * d, z1 - hi * (.02 + .24 * q ** 3), max(.7, reach(a) * rr.uniform(.2, .34)), mul(green, rr.uniform(.85, 1.15)), rr)
    for k in range(drip):   # thin roots hanging free from the underside, never to the ground
        a = 2 * math.pi * (k + rr.uniform(-.3, .3)) / drip; d = reach(a) * rr.uniform(.5, .9); z = z0 + lo * rr.uniform(.35, .6); L_ = min(z - 5, H * rr.uniform(.14, .34))
        if L_ > 1: p = (c[0] + math.cos(a) * d, c[1] + math.sin(a) * d); limb(M, (*p, z + 1), (p[0] * .98 + c[0] * .02, p[1] * .98 + c[1] * .02, z - L_), .17, .05, hexc(root), 3)
def rock_roof(M, ring, rk, pal, seed=1):
    """Rockwork over a mapped roof outline (pack special rock): one main rock as wide as the outline and smaller ones leaning on it.
    z: [foot, widest, top]; foot: its width at the bottom (share of the outline); knobs: smaller rocks. Heights are estimates."""
    n = len(ring); a_ = area(ring); c = (sum((ring[i][0] + ring[(i + 1) % n][0]) * (ring[i][0] * ring[(i + 1) % n][1] - ring[(i + 1) % n][0] * ring[i][1]) for i in range(n)), sum((ring[i][1] + ring[(i + 1) % n][1]) * (ring[i][0] * ring[(i + 1) % n][1] - ring[(i + 1) % n][0] * ring[i][1]) for i in range(n))); k_ = 6 * sum(ring[i][0] * ring[(i + 1) % n][1] - ring[(i + 1) % n][0] * ring[i][1] for i in range(n)) / 2; c = (c[0] / k_, c[1] / k_)
    cols = [hexc(q) for q in rk.get('colors', pal['colors'])]; green = hexc(rk.get('green', pal['green'])); z0, zw, z1 = rk['z']; rr = random.Random(seed * 13 + 5)
    reach = lambda a: max(.6, ray_out(ring, c, a)); rock_mass(M, reach, c, z0, zw, z1, rk.get('foot', .3), cols, green, seed, rk.get('seg', 16), rk.get('moss', 5), rk.get('drip', 0), pal.get('root', '#4f4232'))
    nk = rk.get('knobs', 0)
    for i in range(nk):
        a = 2 * math.pi * (i + rr.uniform(-.2, .2)) / nk + rk.get('turn', .6); R_ = reach(a); r_ = R_ * rr.uniform(.26, .4); q = (c[0] + math.cos(a) * (R_ - r_ * .8), c[1] + math.sin(a) * (R_ - r_ * .8)); H = z1 - z0; t = z1 + H * rr.uniform(-.2, .1); h_ = H * rr.uniform(.3, .46)
        rock_mass(M, lambda b, r_=r_: r_, q, max(z0 + 1.2, t - h_), t - h_ * .45, t, .3, cols, green, seed * 7 + i, 8, 1, 0)
def cliff(M, ring, so, pal):
    """Rock front on a mapped roof outline (pack special mountain + pillars): the massif with upright pillars of rock along it.
    pillars: [x, y, half width, top]; spots and heights are estimates."""
    mountain(M, ring, so['mountain'], 3); cols = [hexc(q) for q in pal['colors']]; green = hexc(pal['green'])
    for i, q in enumerate(so.get('pillars', [])):
        x, y = B(q[0], q[1]); rock_mass(M, lambda a, w=q[2], i=i: w * (1 + .3 * math.cos(2 * a + i * 1.3)), (x, y), 0, q[3] * .62, q[3], .85, cols, green, 40 + i, 9, 1 + i % 2, 0)
def vines(M, sets, col, green):
    """Bundles of thick twisted roots between rocks (pack `vines`): [x, y, z, x, y, z, sag, how many, radius, spread]. They swoop from
    one rock to the next or down a rock to the garden; sag < 0 arches up. Spots and shapes are illustrative."""
    for i, v in enumerate(sets):
        rr = random.Random(i * 31 + 7); a = (*B(v[0], v[1]), v[2]); b = (*B(v[3], v[4]), v[5]); L_ = math.dist(a[:2], b[:2]) or 1; nx, ny = -(b[1] - a[1]) / L_, (b[0] - a[0]) / L_
        for k in range(v[7]):
            o0, o1, om = (rr.uniform(-1, 1) * v[9] for _ in range(3)); dz = rr.uniform(-.5, .5) * v[9]; sg = v[6] * rr.uniform(.55, 1.25); r0 = v[8] * rr.uniform(.55, 1.2); pts = []; N = 7; ph = rr.uniform(0, 6.283)
            for m in range(N + 1):
                t = m / N; w = 4 * t * (1 - t); off = o0 * (1 - t) + o1 * t + om * w * .7 + .35 * v[9] * math.sin(ph + t * 7) * w
                pts.append((a[0] + (b[0] - a[0]) * t + nx * off, a[1] + (b[1] - a[1]) * t + ny * off, max(.05, a[2] + (b[2] - a[2]) * t - sg * w + dz * (1 - abs(2 * t - 1)))))
            for m, (p, q) in enumerate(zip(pts, pts[1:])): limb(M, p, q, r0 * (1.15 - .5 * abs(2 * m / N - 1) ** 2 * .6), r0 * (1.15 - .5 * abs(2 * (m + 1) / N - 1) ** 2 * .6), mul(green if rr.random() < .22 else col, rr.uniform(.8, 1.15)), 4)

def pieces(g_, least, tiny=0.5, tol=0.15):
    """Simple rings (no holes) covering a shapely shape: shapes with holes are cut in two at a hole until none are left."""
    from shapely.geometry import box as sbox
    out = []; todo = list(getattr(g_, 'geoms', [g_]))
    while todo:
        a = todo.pop()
        if a.geom_type != 'Polygon' or a.area < tiny: continue
        holes = [i for i in a.interiors if abs(ring_area(i.coords)) >= least]
        if not holes:
            r_ = [tuple(q) for q in a.exterior.simplify(tol).coords][:-1]
            if len(r_) > 2: out.append(r_)
            continue
        x0, y0, x1, y1 = a.bounds; xs_ = [q[0] for q in holes[0].coords]; m = (min(xs_) + max(xs_)) / 2
        for bx in (sbox(x0 - 1, y0 - 1, m, y1 + 1), sbox(m, y0 - 1, x1 + 1, y1 + 1)):
            c = a.intersection(bx); todo += list(getattr(c, 'geoms', [c]))
    return out

def ring_area(c): return sum(c[i - 1][0] * c[i][1] - c[i][0] * c[i - 1][1] for i in range(1, len(c))) / 2

def stands(M, st):
    """Open-air seating on a mapped outline (pack `stands`): rows step up away from the front line to a level deck at the back.
    outline, front: map x, y; rows, depth, rise: number and size of the steps; lower: how many rows are stone, the rest are timber benches;
    aisles: [from, to] middle lines of the stairs; keep: walks left free (keepWidth from their middle); rail, wall: handrails and the back wall."""
    from shapely.geometry import Polygon, LineString, Point
    from shapely.ops import unary_union
    P = lambda q: [B(*v) for v in q]; fr = P(st['front']); far = 60
    ext = lambda a, b: (a[0] + (a[0] - b[0]) / math.dist(a, b) * far, a[1] + (a[1] - b[1]) / math.dist(a, b) * far)
    F = LineString([ext(fr[0], fr[1])] + fr + [ext(fr[-1], fr[-2])]); near = lambda d: F.buffer(max(d, .001), cap_style=2, join_style=2, mitre_limit=4); dist = lambda q: F.distance(Point(q))
    O = Polygon(P(st['outline'])).buffer(0)
    if st.get('keep'): O = O.difference(unary_union([LineString(P(q)).buffer(st.get('keepWidth', 1.3)) for q in st['keep']]))
    O = max(getattr(O, 'geoms', [O]), key=lambda g: g.area)
    n, dp, rs, lo = st['rows'], st['depth'], st['rise'], st.get('lower', 0); c = {k: hexc(v) for k, v in st['colors'].items()}
    al = [l for l in (O.intersection(LineString(P(q))) for q in st.get('aisles', [])) if l.geom_type == 'LineString' and l.length > 1]; A = unary_union([a.buffer(st.get('aisleWidth', 1.5) / 2, cap_style=3) for a in al]) if al else Polygon()
    S = O.difference(A); A = A.intersection(O)
    def top(g, z, col):
        for r in pieces(g, 0.01, 0.02, 0.02): M.face([(x, y, z) for x, y in r], col, (0, 0, 1))
    def rise(g, d, z0, z1, col):   # the upright front of a step: the part of the line at distance d inside g
        ln = near(d).exterior.intersection(g.buffer(-.01))
        for l in getattr(ln, 'geoms', [ln]):
            q = list(l.coords) if l.geom_type == 'LineString' else []
            for a, b in zip(q, q[1:]):
                if math.dist(a, b) < .05: continue
                w = (a[1] - b[1], b[0] - a[0]); e = .1 / math.dist(a, b); m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                if dist((m[0] + w[0] * e, m[1] + w[1] * e)) > dist(m): w = (-w[0], -w[1])   # it faces the front line
                M.face([(*a, z0), (*b, z0), (*b, z1), (*a, z1)], col, (*w, 0))
    for k in range(n):
        d = k * dp; z = (k + 1) * rs; stone = k < lo; seat = near(d + dp * .45).difference(near(d)); foot = near(d + dp).difference(near(d + dp * .45))
        top(S.intersection(seat), z, c['stoneSeat' if stone else 'woodSeat']); top(S.intersection(foot), z, c['stoneFoot' if stone else 'woodFoot'])
        rise(S, d, z - rs, z, c['stone' if stone else 'wood'])
        for h in (0, 1):               # two steps of the stairs to every row of seats
            top(A.intersection(near(d + dp * (h + 1) / 2).difference(near(d + dp * h / 2))), z - rs * (1 - h) / 2, c['stair']); rise(A, d + dp * h / 2, z - rs + rs * h / 2, z - rs * (1 - h) / 2, mul(c['stair'], .74))
    H = n * rs; top(O.difference(near(n * dp)), H, c['deck'])
    # sides and back: a stone wall from the ground up to the steps, with a low parapet around the deck
    ring = list(O.exterior.coords); pr = st.get('parapet', .8)
    if sarea(ring[:-1]) < 0: ring = ring[::-1]
    for a, b in zip(ring, ring[1:]):
        L = math.dist(a, b); da, db = dist(a), dist(b)
        if L < .02: continue
        cut = [0, *sorted(t for t in ((k * dp / 2 - da) / (db - da) for k in range(2 * n + 1)) if .001 < t < .999), 1] if abs(da - db) > .3 else [0, 1]
        for t0, t1 in zip(cut, cut[1:]):
            u, v = ((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for t in (t0, t1)); e = dist(((u[0] + v[0]) / 2, (u[1] + v[1]) / 2))
            if e < .02: continue
            z = min(H, (math.floor(e / dp) + 1) * rs); z += pr if e >= n * dp - .1 else 0; o = (b[1] - a[1], a[0] - b[0], 0)
            if math.dist(u, v) < .05: continue
            back = e >= n * dp - .1; zw = H if back else z; M.face([(*u, 0), (*v, 0), (*v, zw), (*u, zw)], c['wall'], o)   # behind the deck the parapet box carries on above the wall, never in front of it
            if back:
                an = math.atan2(v[1] - u[1], v[0] - u[0]); g = (-o[0] / L * .16, -o[1] / L * .16); box(M, (u[0] + v[0]) / 2 + g[0], (u[1] + v[1]) / 2 + g[1], math.dist(u, v) / 2, .16, H, z, c['wall'], an, c['stoneSeat'])
    for l in al:                        # a handrail up one side of every flight of stairs
        p, q = l.coords[0], l.coords[-1]; L = l.length; u = ((q[0] - p[0]) / L, (q[1] - p[1]) / L); w = st.get('aisleWidth', 1.5) / 2
        Z = lambda t: min(H, max(0, dist((p[0] + u[0] * t, p[1] + u[1] * t)) / dp * rs)); R = lambda t, h: (p[0] + u[0] * t - u[1] * w, p[1] + u[1] * t + u[0] * w, Z(t) + h); m = max(1, round(L / 3))
        limb(M, R(.3, 1), R(L, 1), .05, .05, c['rail'], 4)
        for i in range(m + 1): t = .3 + (L - .3) * i / m; limb(M, R(t, 0), R(t, 1), .045, .045, c['rail'], 4)

def geosphere(M, x, y, q):
    """Great faceted ball on splayed legs (pack special sphere: r, z = its middle, n = triangles along an edge, spike = how far each facet's point
    stands out, legs = [angles], colours). Every triangle of a geodesic ball becomes a low three-sided pyramid. Generic shape, sizes from the pack."""
    r, zc, n, sp = q['r'], q['z'], q.get('n', 8), q.get('spike', .45); col = hexc(q['color']); al = hexc(q.get('color2', q['color'])); lo = hexc(q.get('low', q['color']))
    g = (1 + 5 ** .5) / 2; V = [Vector(v).normalized() for v in ((-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1))]
    FS = ((0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1))
    O = Vector((x, y, zc)); clip = q.get('clip')
    for a, b, c in FS:
        P = lambda i, j: (V[a] * (n - i - j) + V[b] * i + V[c] * j).normalized()
        for i in range(n):
            for j in range(n - i):
                for t in ([P(i, j), P(i + 1, j), P(i, j + 1)],) + (([P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)],) if i + j < n - 1 else ()):
                    m = (t[0] + t[1] + t[2]).normalized(); tip = O + m * (r + sp)
                    for k in range(3):
                        A, B_ = O + t[k] * r, O + t[(k + 1) % 3] * r; w = mix(lo, (col, al, mix(col, al, .5))[k], min(1, max(0, (m.z + .95) / .7)))
                        M.face([tuple(A), tuple(B_), tuple(tip)], w, tuple(m))
    lc = hexc(q.get('leg', q['color']))
    for an in q.get('legs', []):   # a thick slab leaning in under the ball, wide at the ground
        an = math.radians(an); u = Vector((math.cos(an), -math.sin(an), 0)); v = Vector((-u.y, u.x, 0)); r0, r1, z1 = q.get('foot', r * .72), q.get('grip', r * .5), q.get('gripZ', zc - r * .8)
        c0 = Vector((x, y, 0)); w0, w1, th = q.get('legW', 3.2), q.get('legW', 3.2) * .62, .75
        F_ = [c0 + u * r0 + v * s * w0 / 2 for s in (-1, 1)] + [c0 + u * r1 + v * s * w1 / 2 + Vector((0, 0, z1)) for s in (1, -1)]; K_ = [p + u * -th * 2 for p in F_]
        M.face([tuple(p) for p in F_], lc, tuple(u)); M.face([tuple(p) for p in K_], mul(lc, .8), tuple(-u))
        for i in range(4): j = (i + 1) % 4; M.face([tuple(F_[i]), tuple(F_[j]), tuple(K_[j]), tuple(K_[i])], mul(lc, .9), tuple((F_[i] + F_[j]) / 2 - (F_[0] + F_[2]) / 2))

def beams(b, tag=''):
    """Elevated guideway over the pack's mapped railway lines (extra.txt RL): a deep beam on T-shaped pylons that keep off walks, water edges and
    buildings. h = its top, depth, width, gap = metres between pylons, clear = metres a pylon keeps from a mapped walk. Heights are estimates.
    names = only the lines with these OSM names ("" = lines without one). heights = {at: [x, y], z: [[metres from it, top], ...]} for a line that comes
    down to the ground; tol = how far (metres) the drawn line may cut a bend, for long lines; head = false leaves out the wider top of the pylons; step = length of its pieces (3 m); solid = an embankment with walls down to the ground, open where a walk passes under it (open = metres each side); rails = steel colour on top."""
    from shapely.geometry import LineString, Point, Polygon
    from shapely.ops import unary_union
    RL = []
    for ln_ in open(source(PARK, 'extra.txt'), encoding='utf-8').read().split('\n'):
        q_ = ln_.split('|')
        if q_[0] != 'RL' or (b.get('names') is not None and q_[1] not in b['names']): continue
        v_ = [tuple(map(int, c.split(','))) for c in q_[-1].split()]; o_ = [v_[0]]
        for d_ in v_[1:]: o_.append((o_[-1][0] + d_[0], o_[-1][1] + d_[1]))
        RL.append(o_)
    walks = unary_union([LineString(f['p']) for f in F if f['k'] in ('F', 'ST') and len(f['p']) > 1]); blds_ = unary_union([Polygon(f['p']).buffer(0) for f in F if f['k'] in ('B', 'R') and len(f['p']) > 2])
    if b.get('heights'):   # only the raised part, cut into short pieces so it can slope
        at_, k_ = b['heights']['at'], b['heights']['z']
        def top_(x, y):
            d = math.dist((x, y), at_)
            for (d0, z0), (d1, z1) in zip(k_, k_[1:]):
                if d <= d1: return z0 + (z1 - z0) * max(0, d - d0) / (d1 - d0)
            return k_[-1][1]
        cut_ = []
        for p in RL:
            g_ = LineString(smooth(p)); n_ = max(1, round(g_.length / b.get('step', 3))); q_ = [g_.interpolate(i / n_, True).coords[0] for i in range(n_ + 1)]; run = []
            for q in q_ + [None]:
                if q and top_(*q) > .35: run.append(q)
                elif run: cut_.append(run) if len(run) > 1 else None; run = []
        RL = cut_
    M = Mesh(); col, side, pc = hexc(b['color']), hexc(b.get('side', b['color'])), hexc(b.get('pylon', b['color'])); zt, zb, hw = b['h'], b['h'] - b.get('depth', 1.5), b.get('width', .9) / 2
    for p in RL if b.get('solid') else []:
        q = [B(*v) for v in p]; n = len(q); dp = b.get('depth', .8); st_ = hexc(b.get('rails', '#6d6f73')); L_ = []
        for i in range(n):
            a, c = q[max(0, i - 1)], q[min(n - 1, i + 1)]; d = math.dist(a, c) or 1; L_.append((q[i], -(c[1] - a[1]) / d, (c[0] - a[0]) / d, top_(*p[i]) - .12))
        for i, ((a, ax, ay, za), (c, cx_, cy_, zc)) in enumerate(zip(L_, L_[1:])):
            m_ = Point((p[i][0] + p[i + 1][0]) / 2, (p[i][1] + p[i + 1][1]) / 2); low = (min(za, zc) - dp) if m_.distance(walks) < b.get('open', 3.2) else 0
            P_ = lambda s, z0, z1: ((a[0] + ax * s, a[1] + ay * s, z0), (c[0] + cx_ * s, c[1] + cy_ * s, z1))
            u, v = P_(hw, za, zc); w, x = P_(-hw, za, zc); M.face([u, v, x, w], col, (0, 0, 1))
            for s_, sg in ((hw, 1), (-hw, -1)):
                e, f = P_(s_, low, low); g, h_ = P_(s_, za, zc); M.face([e, f, h_, g], mul(side, 1 if i % 2 else .96), (ax * sg, ay * sg, 0)); e, f = P_(s_ + sg * .12, za - .3, zc - .3); g, h_ = P_(s_ + sg * .12, za + .1, zc + .1); M.face([e, f, h_, g], pc, (ax * sg, ay * sg, 0)); i0, i1 = P_(s_, za + .1, zc + .1); M.face([g, h_, i1, i0], pc, (0, 0, 1))
            if low: e, f = P_(hw, low, low); g, h_ = P_(-hw, low, low); M.face([e, f, h_, g], mul(side, .6), (0, 0, -1))
            for s_ in (-.55, .55): e, f = P_(s_ - .06, za + .14, zc + .14); g, h_ = P_(s_ + .06, za + .14, zc + .14); M.face([e, f, h_, g], st_, (0, 0, 1))
            tn_ = max(1, round(math.dist(a, c) / b.get('tieGap', 1.5)))
            for t in [(j_ + .5) / tn_ for j_ in range(tn_)]:
                z_ = za + (zc - za) * t; box(M, a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t, .12, .95, z_ + .02, z_ + .09, hexc(b.get('tie', '#6a5140')), math.atan2(c[1] - a[1], c[0] - a[0]))
            for j, (en, nx) in enumerate(((L_[i], i > 0 and Point(*[(p[i - 1][k] + p[i][k]) / 2 for k in (0, 1)]).distance(walks) < b.get('open', 3.2)), (L_[i + 1], i + 2 < n and Point(*[(p[i + 1][k] + p[i + 2][k]) / 2 for k in (0, 1)]).distance(walks) < b.get('open', 3.2)))):
                if low == 0 and nx: M.face([(en[0][0] + en[1] * hw, en[0][1] + en[2] * hw, 0), (en[0][0] - en[1] * hw, en[0][1] - en[2] * hw, 0), (en[0][0] - en[1] * hw, en[0][1] - en[2] * hw, en[3]), (en[0][0] + en[1] * hw, en[0][1] + en[2] * hw, en[3])], mul(side, .85), ((a[0] - c[0]) * (1 if j == 0 else -1), (a[1] - c[1]) * (1 if j == 0 else -1), 0))   # the end walls beside an opening
    for p in [] if b.get('solid') else RL:
        q = [B(*v) for v in (list(LineString(smooth(p)).simplify(b['tol']).coords) if b.get('tol') else smooth(p))]; n = len(q); L_ = [];
        for i in range(n):
            a, c = q[max(0, i - 1)], q[min(n - 1, i + 1)]; d = math.dist(a, c) or 1; nx, ny = -(c[1] - a[1]) / d * hw, (c[0] - a[0]) / d * hw; L_.append(((q[i][0] + nx, q[i][1] + ny), (q[i][0] - nx, q[i][1] - ny), (nx, ny)))
        for (a0, a1, na), (b0, b1, nb) in zip(L_, L_[1:]):
            M.face([(*a0, zt), (*b0, zt), (*b1, zt), (*a1, zt)], col, (0, 0, 1)); M.face([(*a0, zb), (*b0, zb), (*b1, zb), (*a1, zb)], mul(side, .7), (0, 0, -1))
            M.face([(*a0, zb), (*b0, zb), (*b0, zt), (*a0, zt)], side, (na[0], na[1], 0)); M.face([(*a1, zb), (*b1, zb), (*b1, zt), (*a1, zt)], mul(side, .9), (-na[0], -na[1], 0))
        g_ = LineString(smooth(p)); k = b['gap'] / 2
        while k < g_.length:
            for e in (0, 3, -3, 6, -6, 9, -9):   # the nearest free spot along the beam
                pt = g_.interpolate(k + e)
                if 0 < k + e < g_.length and pt.distance(walks) > b.get('clear', 3.2) and pt.distance(blds_) > 1:
                    x, y = B(pt.x, pt.y); q2 = B(*g_.interpolate(min(g_.length, k + e + 1)).coords[0]); an = math.atan2(q2[1] - y, q2[0] - x) if math.dist(q2, (x, y)) > .1 else 0
                    box(M, x, y, .55, .8, 0, zb - (1.0 if b.get('head', True) else 0), pc, an)
                    if b.get('head', True): box(M, x, y, .75, 1.35, zb - 1.0, zb, mul(pc, 1.05), an)
                    break
            k += b['gap']
    M.finish('R_beam' + tag, [MATS['MAT_building']], {'nm': ''}, CB, ao=False)

def cables(cs):
    """Cable cars (pack movers.json `cables`): the rope follows the very line and heights the cabins run on, grip metres above their floor
    level, and its towers stand at the mapped pylons. The line is rounded like in src/core/movers.js."""
    M = Mesh()
    for c in cs['cables']:
        m = next(q for q in cs['movers'] if q['id'] == c['mover']); k = m['heights']['z']; at = m['heights']['at']; p = [tuple(q) for q in m['line']]; n = len(p)
        def high(q):
            d = math.dist(q, at)
            for (d0, z0), (d1, z1) in zip(k, k[1:]):
                if d <= d1: return z0 + (z1 - z0) * max(0, d - d0) / max(1e-6, d1 - d0)
            return k[-1][1]
        for _ in range(2): p = [w for i in range(len(p)) for a, b in [(p[i], p[(i + 1) % len(p)])] for w in ((a[0] * .75 + b[0] * .25, a[1] * .75 + b[1] * .25), (a[0] * .25 + b[0] * .75, a[1] * .25 + b[1] * .75))]
        col = hexc(c['color']); tc = hexc(c['tower']); g_ = c['grip']; end = m.get('fade')
        for a, b in zip(p, p[1:] + p[:1]):
            L = math.dist(a, b); far = max(math.dist(q, at) for q in c['towers'])
            if L < .01 or (end and math.dist(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), end[:2]) < 2.6): continue   # the rope is not drawn across the end, where the line leaves the map
            s_ = max(1, round(L / 9)); q = [(a[0] + (b[0] - a[0]) * i / s_, a[1] + (b[1] - a[1]) * i / s_) for i in range(s_ + 1)]
            for u, v in zip(q, q[1:]): limb(M, (*B(*u), high(u) + g_), (*B(*v), high(v) + g_), .075, .075, col, 3)
        for i, t in enumerate(c['towers']):
            o = c['towers'][i - 1] if i else at; x, y = B(*t); x0, y0 = B(*o); an = math.atan2(y - y0, x - x0); z = high(t) + g_ - .3; w = m['pair']; nx, ny = -math.sin(an), math.cos(an)
            zg = hill_at(*t); box(M, x, y, .9, .9, zg - .2 if zg else 0, zg + .35, mul(tc, .8), an); limb(M, (x, y, zg + .3), (x, y, z - .1), .62, .42, tc, 10)
            box(M, x, y, .3, w + .25, z - .55, z - .1, tc, an)   # cross arm
            for sg in (-1, 1): box(M, x + nx * w * sg, y + ny * w * sg, min(1.9, z / 5), .16, z - .12, z + .2, mul(tc, .72), an)   # rollers under the rope
            box(M, x, y, .24, .9, z - .1, z + 1.1, mul(tc, .92), an)
    M.finish('R_cable', [MATS['MAT_building']], {'nm': ''}, CB, ao=False)

def props():
    """Pack props: set pieces at an entrance or beside a walk. at = map x, y; face = the way the front looks (map directions). Heights count from the ground there."""
    M = Mesh()
    for p in MODEL.get('props', []):
        x, y = B(*p['at']); fc = p.get('face', [0, 1]); L = facing(M, x, y, (fc[0], -fc[1]), hill_at(*p['at']))
        if p.get('wall'): L = Backed(L, p['wall'])
        for q in p['parts']: part(L, q)
    for st in MODEL.get('stands', []): stands(M, st)
    vn = MODEL.get('vines')
    if vn: V_ = Mesh(); vines(V_, vn['sets'], hexc(vn['color']), hexc(vn['green'])); [waterfall(V_, *B(w[0], w[1]), w[2], .1, w[3], w[4], hexc('#bfe6f2'), hexc('#f2fbff')) for w in vn.get('falls', [])]; V_.finish('R_vines', [MATS['MAT_building']], {'nm': ''}, CB, ao=False)
    if MODEL.get('props'): M.finish('R_props', [MATS['MAT_building']] + ([MATS['MAT_window']] if any(q[0] == 'lit' for p in MODEL['props'] for q in p['parts']) else []), {'nm': ''}, CB)
    # spinning rides: the part that turns is its own object; the app turns it about its axis while the map is moving
    for i, r in enumerate(MODEL.get('spinRides', [])):
        S_ = [(*B(q[0], q[1]), q[2] if len(q) > 2 else 0) for q in r['spots']]; x, y = S_[0][:2]; fc = r.get('low', [0, 1]); k = math.hypot(*fc); d = (fc[0] / k, -fc[1] / k); t = math.radians(r['tilt']); c_, s_ = math.cos(t), math.sin(t)
        n = (d[0] * s_, d[1] * s_, c_); a = (d[0] * c_, d[1] * c_, -s_); b = (n[1] * a[2] - n[2] * a[1], n[2] * a[0] - n[0] * a[2], n[0] * a[1] - n[1] * a[0])
        M = Mesh(); L = Local(M, tuple((a[j], b[j], n[j]) for j in range(3)), (x, y, r['hub']))   # frame: x along the arm, y across it, z along the axis
        for q in r['parts']: part(L, q)
        M.finish(f'R_spin{i}', [MATS['MAT_building']], {'nm': '', 'spin': [round(v, 4) for v in (n[0], n[2], -n[1], r.get('turn', 9))], 'hubs': [round(v, 3) for q in S_ for v in (q[0], r['hub'], -q[1], q[2])]}, CB, ao=False)

# ---------- doors: which walls guests walk past, and where each building's doors go
DOOR = {'glass': (16, 2.4, 2.7), 'timber': (17, 2.2, 2.7), 'steel': (18, 1.3, 2.3), 'stone': (14, 2.2, 3.2), 'shop': (7, 3.2, 3.3)}   # atlas cell, width, height
SEE = 18.0   # metres: a wall this close to a mapped walkway or square, with nothing in between, is one guests see up close
def walk_setup():
    """Points along the mapped guest walkways and squares, and every building outline, both in Blender's frame."""
    from mathutils.kdtree import KDTree
    from shapely.geometry import Polygon, Point
    from shapely.strtree import STRtree
    bs = [f for f in F if f['k'] == 'B' and len(ring_for(f)) > 2]; solid = [f for f in bs if not (GH['gate'] in f['n'] and f['n'] not in GH.get('solidGates', [])) and not {'portal', 'arch', 'passage'} & set(SP.get(skey(f), {}))]
    polys = [Polygon([B(*v) for v in ring_for(f)]).buffer(0) for f in solid]; tree = STRtree(polys); pts = []
    for f in F:
        if f['k'] in ('F', 'ST') and f['ly'] != '1':
            for a, b in zip(f['p'], f['p'][1:]): n = max(1, round(math.dist(a, b) / 1.5)); pts += [B(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n + 1)]
    for q in [f['p'] for f in F if f['k'] == 'FA'] + [z['pts'] for z in MODEL.get('plazas', [])]:
        x0, x1 = min(v[0] for v in q), max(v[0] for v in q); y0, y1 = min(v[1] for v in q), max(v[1] for v in q)
        pts += [B(*v) for v in q] + [B(x, y) for x in range(int(x0), int(x1) + 1, 2) for y in range(int(y0), int(y1) + 1, 2) if inside(x, y, q)]
    pts = [q for q in pts if not len(tree.query(Point(q), predicate='within'))]
    kd = KDTree(len(pts)); [kd.insert((*q, 0), i) for i, q in enumerate(pts)]; kd.balance()
    water = [Polygon([B(*v) for v in f['p']]).buffer(0) for f in F if f['k'] == 'W' and len(f['p']) > 2]
    DOORS.update(walk=kd, tree=tree, polys=polys, water=STRtree(water), seen={})
def walk_near(p, n):
    """Distance from a wall point to the nearest walkway point in front of that wall (n: the way it faces) with no building between, or None."""
    from shapely.geometry import LineString
    if not DOORS['walk']: walk_setup()
    key = (round(p[0], 1), round(p[1], 1), round(n[0], 2), round(n[1], 2))
    if key not in DOORS['seen']:
        res = None; tried = 0
        for co, i, d in sorted(DOORS['walk'].find_range((*p, 0), SEE), key=lambda q: q[2]):
            u = (co[0] - p[0], co[1] - p[1])
            if u[0] * n[0] + u[1] * n[1] < max(.3, d * .34): continue
            if not len(DOORS['tree'].query(LineString([(p[0] + n[0] * .3, p[1] + n[1] * .3), (co[0], co[1])]), predicate='intersects')): res = d; break
            tried += 1
            if tried > 14: break
        DOORS['seen'][key] = res
    return DOORS['seen'][key]
def off_walk(posts, p, keep=1.5):
    """Posts of a canopy moved off the mapped walkways and the lines of the vehicles (or, by name, coaster tracks) in model.json `mouths`: `keep` metres from their middle line, still under the canopy p, or left out when there is no such spot (at least two stay)."""
    from shapely.geometry import Polygon, Point, LineString
    from shapely.ops import unary_union
    if 'lines' not in DOORS: DOORS['lines'] = unary_union([LineString([B(*v) for v in f['p']]) for f in F if f['k'] in ('F', 'ST') and f['ly'] != '1' and len(f['p']) > 1 or f['k'] == 'C' and f['n'] in (MODEL.get('mouths') or [])] + [LineString([B(*v) for v in m['line']]) for m in (json.load(open(os.path.join(PARK, 'movers.json'), encoding='utf-8'))['movers'] if MODEL.get('mouths') else []) if m['id'] in MODEL['mouths']])
    g = Polygon(p).buffer(0); ln = DOORS['lines'].intersection(g.buffer(keep)); out = []; lost = []
    if ln.is_empty: return posts
    ok = lambda q, k: g.buffer(-.25).contains(Point(q)) and ln.distance(Point(q)) >= k and all(math.dist(q, o) > 1.6 for o in out)
    for x, y in posts:
        if ln.distance(Point(x, y)) >= keep: out.append((x, y)); continue
        c = [q for kp in (keep, 1.1, .8, .65) for r in (.4, .8, 1.2, 1.6, 2, 2.5, 3) for k in range(12) for q in [(x + r * math.cos(k * math.pi / 6), y + r * math.sin(k * math.pi / 6))] if ok(q, kp)]   # a roof hardly wider than its walk: at least at its edge
        out.append(c[0]) if c else lost.append((x, y))
    if len(out) < 2:   # a small roof over a bending walk: up to four posts along its edge, as far apart as they go
        ins = g.buffer(-.3); edge = [e.interpolate(k * .5) for e in [q.exterior for q in getattr(ins, 'geoms', [ins]) if not q.is_empty] for k in range(int(e.length * 2) + 1)]
        edge = [(q.x, q.y) for q in edge if ln.distance(q) >= .8]
        while edge and len(out) < 4:
            q = max(edge, key=lambda v: min((math.dist(v, o) for o in out), default=9))
            if out and min(math.dist(q, o) for o in out) < 2: break
            out.append(q)
    return out if len(out) > 1 else out + lost
def part_of(ring):
    """How many bigger building outlines this outline mostly lies inside."""
    from shapely.geometry import Polygon
    if not DOORS['walk']: walk_setup()
    g = Polygon(ring).buffer(0); return sum(DOORS['polys'][i].area > g.area * 1.05 and DOORS['polys'][i].intersection(g).area > .6 * g.area for i in DOORS['tree'].query(g))
def clear_front(p, n, w):
    """Room to open a door: no other building and no water in the metre in front of the wall."""
    from shapely.geometry import Point
    return not any(len(t.query(Point(p[0] + n[0] * e - n[1] * s, p[1] + n[1] * e + n[0] * s), predicate='within')) for t in (DOORS['tree'], DOORS['water']) for s in (-w / 2, 0, w / 2) for e in (.5, 1.1))
def set_doors():
    """Spots that already have an entrance of their own, in Blender's frame: pack props with a door, gable or portal, and the looks the app draws."""
    out = []
    for p in MODEL.get('props', []):
        if any(q[0] in ('door', 'gable') for q in p['parts']): out.append(B(*p['at']))
    f = os.path.join(PARK, 'looks.json')
    if os.path.exists(f):
        out += [B(*q['xy']) for q in json.load(open(f, encoding='utf-8'))['looks'] if 'xy' in q]
    return out
def plan_doors(f, ring, holes, name, sp, h, pal, a):
    """The doors of one building: [{at, n, w, h, cell, kind, src}] in Blender's frame. First the doors mapped in OpenStreetMap, snapped to the
    wall; then one for each place inside it (shop, restaurant, restrooms) and one where the building meets the walkway, on walls that
    guests walk past (spots estimated); a plain service door goes on a wall at the back."""
    if any(k in sp for k in ('sphere', 'mountain', 'greatTree', 'pavilion', 'archHall', 'slantHall', 'shelter', 'tiki', 'passage', 'portal', 'arch')) or h < 2.6 or sp.get('noDoors') or not DOORS['on']: return []
    if DOORS['walk'] is None: walk_setup()
    if 'osm' not in DOORS:
        q = os.path.join(PARK, 'doors.json'); DOORS['osm'] = [d for d in json.load(open(q, encoding='utf-8'))['doors'] if d['kind'] in ('door', 'main')] if os.path.exists(q) else []
        DOORS['set'] = set_doors(); DOORS['poi'] = [(k, n, B(x, y)) for k, n, x, y in PTS if k in ('e', 's', 'w')]
    fac = pal.get('facade') or {}; E = []; lows = [[B(*v) for v in q['ring']] for q in sp.get('low', [])]   # low bases under a set piece have no wall for a door
    for rg in [ring] + [hl[::-1] for hl in holes]:
        for A, Bp in zip(rg, rg[1:] + rg[:1]):
            L = math.dist(A, Bp)
            if L > 1.1 and not any(inside((A[0] + Bp[0]) / 2, (A[1] + Bp[1]) / 2, q) or min(seg_dist(((A[0] + Bp[0]) / 2, (A[1] + Bp[1]) / 2), u, v) for u, v in zip(q, q[1:] + q[:1])) < .4 for q in lows): E.append((A, Bp, L, ((Bp[0] - A[0]) / L, (Bp[1] - A[1]) / L)))
    if not E: return []
    has = [B(q[0], q[1]) for k in ('doorways', 'gables') for q in sp.get(k, [])] + [B(q[0], q[1]) for q in (sp.get('coneHouse') or {}).get('gates', [])] + [q for q in DOORS['set'] if min(seg_dist(q, e[0], e[1]) for e in E) < 14]
    block = [(B(q[0], q[1]), q[2] / 2 + .6) for q in sp.get('bays', [])] + [(B(q[0], q[1]), q[2] + .6) for q in sp.get('towers', [])]
    style = pal.get('door') or ('timber' if set(fac.get('cells') or []) & {8, 13} else 'glass'); out = []; small = a < 34
    if fac.get('door'): style = 'stone'
    def put(e, u, kind, src, st=None):
        A, Bp, L, d = e; n = (d[1], -d[0]); st = st or style; cell, w, hh = DOOR[st]
        if kind == 'main' and st in ('glass', 'timber'): w *= 1.3; hh += .2
        if w > L - .3: st = 'steel' if st == 'shop' else st; cell, w, hh = DOOR[st]; w = min(w, L - .3)
        if w < .8: return False
        hh = min(hh, h - .35); u = max(w / 2 + .15, min(L - w / 2 - .15, u)); c = (A[0] + d[0] * u, A[1] + d[1] * u)
        gap = 1.5 if kind != 'service' else 4
        if any(math.dist(c, q['at']) < (q['w'] + w) / 2 + gap for q in out) or any(math.dist(c, q) < r for q, r in block): return False
        if src != 'osm' and (any(math.dist(c, q) < 9 for q in has) or not clear_front(c, n, w)): return False
        out.append({'at': c, 'n': n, 'w': w, 'h': hh, 'cell': cell, 'kind': kind, 'src': src, 'ang': math.atan2(d[1], d[0])}); return True
    for d in DOORS['osm']:
        q = B(d['x'], d['y']); e = min(E, key=lambda e: seg_dist(q, e[0], e[1])); r = seg_dist(q, e[0], e[1])
        if r > 2.5 or any(math.dist(q, v) < 4 for v in has): continue
        if any(seg_dist(q, u, v) < r - .05 for g in DOORS['polys'] for rg in [list(g.exterior.coords)] if abs(rg[0][0] - q[0]) < 200 and abs(rg[0][1] - q[1]) < 200 for u, v in zip(rg, rg[1:])): continue   # another building's wall is nearer
        for e in sorted((v for v in E if seg_dist(q, v[0], v[1]) <= 2.5), key=lambda v: seg_dist(q, v[0], v[1])):   # a door mapped where two buildings touch goes on the nearest wall with room in front of it
            u = min(max((q[0] - e[0][0]) * e[3][0] + (q[1] - e[0][1]) * e[3][1], 0), e[2]); n = (e[3][1], -e[3][0]); c = (e[0][0] + e[3][0] * u, e[0][1] + e[3][1] * u)
            if clear_front(c, n, .3) and put(e, u, d['kind'], 'osm'): break
    # bays on walls guests walk past: (distance to the walkway, edge, position along it)
    bays = []
    for e in E:
        A, Bp, L, d = e; b = max(fac.get('bay', 4.4), 4.2); parts = max(2, round(L / fac['houses']['w'])) if fac.get('houses') and L > fac['houses']['w'] * 1.5 else 1; l = L / parts; n = max(1, int((l - .6) // b))
        for j in range(parts):
            for i in range(n):
                u = l * j + l / 2 + (i - (n - 1) / 2) * b; k = walk_near((A[0] + d[0] * u, A[1] + d[1] * u), (d[1], -d[0]))
                if k is not None: bays.append((k + (3 if L < 2.6 else 0), e, u))
    spot_ = lambda q: (q[1][0][0] + q[1][3][0] * q[2], q[1][0][1] + q[1][3][1] * q[2]); shop = bool(fac.get('shop')) and h > 4.4; est = 'shop' if shop and not small else None
    if small:
        food = [q for q in DOORS['poi'] if q[0] in 'es' and (inside(*q[2], ring) or min(seg_dist(q[2], e[0], e[1]) for e in E) < 3)]
        for q in sorted(bays, key=lambda q: q[0]):
            if out or has and min(math.dist(spot_(q), v) for v in has) < 9: break
            if food and q[1][2] > 2:   # a counter with a hatch, towards the walkway
                w = min(2.6, q[1][2] - .7); c = spot_(q); A, Bp, L, d = q[1]; c = (A[0] + d[0] * L / 2, A[1] + d[1] * L / 2) if L < 5 else c
                if clear_front(c, (d[1], -d[0]), w): out.append({'at': c, 'n': (d[1], -d[0]), 'w': w, 'h': min(2.35, h - .5), 'cell': -1, 'kind': 'hatch', 'src': 'est', 'ang': math.atan2(d[1], d[0])}); break
            elif put(q[1], q[2], 'door', 'est'): break
    else:
        for k, nm, q in DOORS['poi']:
            if not bays or not (inside(*q, ring) or min(seg_dist(q, e[0], e[1]) for e in E) < 2.5): continue
            for b in sorted(bays, key=lambda b: math.dist(spot_(b), q) + b[0] * .5)[:3]:
                if any(math.dist(spot_(b), o['at']) < 7 for o in out) or math.dist(spot_(b), q) > 30 or put(b[1], b[2], 'door', 'est', est if k != 'w' else None): break
        far = 26 if shop else 45
        for b in sorted(bays, key=lambda b: b[0] - min(3, b[1][2] / 4)):   # nearest to the walkway first; a long front gets another one now and then
            if any(math.dist(spot_(b), v) < far for v in [o['at'] for o in out] + has): continue
            put(b[1], b[2], 'door', 'est', est)
    if a > 20 and (not small or not out):   # one plain service door at the back
        for e in sorted(E, key=lambda e: -e[2]):
            A, Bp, L, d = e; n = (d[1], -d[0])
            if L < 2.2 or any(walk_near((A[0] + d[0] * L * t, A[1] + d[1] * L * t), n) is not None for t in (.15, .5, .85)): continue
            if put(e, L * .3 if L > 8 else L / 2, 'service', 'est', 'steel'): break
    return out
def draw_doors(M, plan, pal):
    """Each door is one painted quad that reaches the ground; main doors get a flat canopy, a counter gets a hatch, a ledge and an awning."""
    tc = hexc(pal['trim'])
    for q in plan:
        (x, y), n, w, hh = q['at'], q['n'], q['w'] / 2, q['h']; t = (-n[1], n[0]); P = lambda u, z, e: (x + t[0] * u + n[0] * e, y + t[1] * u + n[1] * e, z)
        if q['cell'] < 0:
            M.face([P(-w, 1.0, .06), P(w, 1.0, .06), P(w, hh, .06), P(-w, hh, .06)], hexc('#2b2723'), (*n, 0)); box(M, *P(0, 0, .2)[:2], w + .15, .22, .9, 1.02, mul(tc, .9), q['ang'])
            M.face([P(-w - .2, hh + .35, .04), P(w + .2, hh + .35, .04), P(w + .2, hh - .1, .95), P(-w - .2, hh - .1, .95)], tc, (*n, 1)); continue
        M.face([P(-w, .02, .07), P(w, .02, .07), P(w, hh, .07), P(-w, hh, .07)], (1, 1, 1), (*n, 0), cell_uv(q['cell']) if t[0] * math.cos(q['ang']) + t[1] * math.sin(q['ang']) > 0 else [cell_uv(q['cell'])[i] for i in (1, 0, 3, 2)], 1)
        if q['kind'] == 'main': box(M, *P(0, 0, .75)[:2], w + .5, .75, hh + .25, hh + .5, tc, q['ang'])

MOUTHS = []   # tunnel mouths of the building being made: x, y on the map
def mouths(M, ring, h):
    """Tunnel mouths where a moving vehicle of the pack (movers.json; its id listed in model.json `mouths`) goes through the wall of a closed
    building: a dark opening with a frame, as wide and high as the vehicle needs. Spots from the mapped line, sizes from the vehicle's shape."""
    from shapely.geometry import LineString, Point
    MOUTHS.clear(); ids = MODEL.get('mouths', [])
    if not ids: return
    mv = json.load(open(os.path.join(PARK, 'movers.json'), encoding='utf-8')); dark = hexc('#1d2023'); fr = hexc(MODEL.get('mouthFrame', '#c9ced0')); e_ = ring[1:] + ring[:1]
    for m in mv['movers']:
        if m['id'] not in ids: continue
        bx = [b for n, _ in m['cars'] for b in mv['shapes'][n] if b[0] == 'box']; k = m.get('scale', 1); w = max(abs(b[1]) + b[4] / 2 for b in bx) * k + .45; tp = max(b[3] + b[6] for b in bx) * k + .5
        l = m['line'] + (m['line'][:1] if m.get('loop') else [])
        for p, q in zip(l, l[1:]):
            a, b = B(*p), B(*q); s = LineString([a, b])
            for u, v in zip(ring, e_):
                c = s.intersection(LineString([u, v])); L = math.dist(u, v)
                if c.is_empty or c.geom_type != 'Point' or L < .5: continue
                t = ((v[0] - u[0]) / L, (v[1] - u[1]) / L); o = (t[1], -t[0]); D = math.dist(a, b); sn = abs(((b[0] - a[0]) * o[0] + (b[1] - a[1]) * o[1]) / D)
                hz = m.get('heights'); mx, my = c.x + CX, CY - c.y; z = m.get('z', 0)
                if hz:
                    d = math.dist((mx, my), hz['at']); z = hz['z'][-1][1]
                    for (d0, z0), (d1, z1) in zip(hz['z'], hz['z'][1:]):
                        if d <= d1: z = z0 + (z1 - z0) * max(0, d - d0) / (d1 - d0); break
                if z + tp > h + 1.5 or sn < .2: continue   # over the roof, or only along the wall
                MOUTHS.extend([round(mx, 1), round(my, 1)])
                hw = min(w / sn, w + 1.6); at = (c.x - u[0]) * t[0] + (c.y - u[1]) * t[1]; g0 = max(.1, at - hw) if L > hw * 2 else at - hw; g1 = min(L - .1, at + hw) if L > hw * 2 else at + hw; z0, z1 = max(0, z - .75) if z > 1 else .02, min(z + tp, h - .15)
                P = lambda s_, z_, d_: (u[0] + t[0] * s_ + o[0] * d_, u[1] + t[1] * s_ + o[1] * d_, z_)
                M.face([P(g0, z0, .12), P(g1, z0, .12), P(g1, z1, .12), P(g0, z1, .12)], dark, (*o, 0))
                for x0, x1, y0, y1 in ((g0 - .3, g0, z0, z1 + .3), (g1, g1 + .3, z0, z1 + .3), (g0, g1, z1, z1 + .3)):
                    M.face([P(x0, y0, .22), P(x1, y0, .22), P(x1, y1, .22), P(x0, y1, .22)], fr, (*o, 0)); M.face([P(x0, y1, .22), P(x1, y1, .22), P(x1, y1, 0), P(x0, y1, 0)], fr, (0, 0, 1))

def building(idx, f, ghost):
    no = idx + sum(idx >= k for k in MODEL.get('seedSkips', []))   # tones follow the building's number; a building that left the list keeps its number (seedSkips)
    p = ring_for(f)
    if len(p) < 3: return
    a = area(p); cx = sum(v[0] for v in f['p']) / len(f['p']); cy = sum(v[1] for v in f['p']) / len(f['p'])
    e = foot_for(f) or {}
    # an unnamed OSM building can be styled by its OSM ref (special and heights keys)
    L = landkey(cx, cy); name = f['n'] or e.get('ref', '') or skey(f); pal = palette(L, name, no + 1, area(p) >= ST['show'], (cx, cy))
    h = height(name, area(f['p']))
    ring = ccw([B(*v) for v in p]); holes = [ccw([B(*v) for v in thin(hl)]) for hl in e.get('holes', [])]
    plain = pal.get('plain') and not holes and not (set(SP.get(name, {})) - {'wall', 'roof', 'trim', 'base', 'plain'})   # a building far from the guests' walks (`plain`): walls and a flat roof, no doors or roof edge; plain = 2 or more: as many dark window bands
    inn = 0 if e.get('holes') is not None else min(3, int(part_of(ring)))
    if inn: ring = ccw(shrink([B(*v) for v in e.get('ring', p)], -.01 - .035 * inn)[0]); h += .3 * inn   # a part mapped inside a bigger outline stands 4 cm proud and a little higher, so two walls or two flat roofs never share a plane and flicker
    M = Mesh(); top_at = lambda q: h; DOORS['plan'] = [] if plain or SP.get(name, {}).get('lodge') or SP.get(name, {}).get('station') else plan_doors(f, ring, holes, name, SP.get(name, {}), h, pal, a)
    conv = a / max(1e-6, area(hull([tuple(v) for v in p])))
    show = a >= ST['show'] and ('facade' not in SP.get(name, {}) or 'front' in SP.get(name, {}))   # a themed front keeps the plain show box
    tiers = SP.get(name, {}).get('tiers')
    rooms = None
    if SP.get(name, {}).get('lodge'): rooms = lodge(M, ring, holes, SP[name]['lodge'], pal, name)
    elif plain:
        nb = int(pal['plain']); fh = (h - 1) / nb; wc_ = hexc(pal['wall']); gl_ = hexc(pal.get('glass', '#3a4752')); rw = [(0, h, wc_)] if nb < 2 else [(0, 1.4, wc_)] + [r for i in range(nb) for r in ((1.4 + i * fh, 1.4 + (i + .5) * fh, gl_), (1.4 + (i + .5) * fh, min(h, 1.4 + (i + 1) * fh), wc_))]
        for A, Bp in zip(ring, ring[1:] + ring[:1]): wall(M, A, Bp, 0, h, [], rw)
        M.face([(x, y, h) for x, y in ring], hexc(pal['roof']), (0, 0, 1))
    elif tiers:
        # stepped tower: each tier set back 1 m from the one below (footprint stays the OSM ring)
        levels = [0] + tiers + [h]; cur = ring
        for i in range(len(levels) - 1):
            if i == 0 and SP[name].get('passage'): arch_gate(M, cur, levels[1] - .03, SP[name]['passage'], pal)   # walk-through ground tier, its top just under the ledge
            else: prism_walls(M, cur, levels[i], levels[i + 1], pal, i == 0, bands=(i == 0))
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
    elif SP.get(name, {}).get('terraces') or holes and not SP.get(name, {}).get('station') and not SP.get(name, {}).get('mountain'):
        sp_ = SP.get(name, {}); ko = []
        def sq_(x, y, hw): return [(x - hw, y - hw), (x + hw, y - hw), (x + hw, y + hw), (x - hw, y + hw)]
        for pk in sp_.get('peak', []): ko.append(sq_(*B(pk[0], pk[1]), pk[2] / 2 + 1.5))
        if sp_.get('mushroom'): ko.append(sq_(*B(*sp_['mushroom'][:2]), sp_['mushroom'][2] + 1.5))
        for t in (sp_.get('castle') or {}).get('towers', []): ko.append(sq_(*B(t[0], t[1]), t[2] + 2.0))
        for t in (sp_.get('coneHouse') or {}).get('towers', []): ko.append(sq_(*B(t[0], t[1]), t[2][0][0] + 1.5))
        for b in (sp_.get('coneHouse') or {}).get('halls', []): ko.append(sq_(*B(b[0], b[1]), max(b[2], b[3]) / 2 + 1))
        for q in sp_.get('checks', []): ko.append(sq_(*B(q[0], q[1]), max(q[2], q[3]) / 2 + .8))
        for q in sp_.get('pyramids', []): ko.append(sq_(*B(q[0], q[1]), q[2] / 2 + 1))
        for q in (sp_.get('terraces') or {}).get('clear', []): ko.append(sq_(*B(q[0], q[1]), q[2]))
        for bd in (sp_.get('castle') or {}).get('bodies', []): ko.append(sq_(*B(bd[0], bd[1]), max(bd[2], bd[3]) / 2 + 2.0))
        terraced(M, ring, holes, h, pal, sp_ if sp_.get('terraces') else {'terraces': {'strata': {'colors': [pal['wall']], 'grass': pal['roof']}, 'most': 0}}, no + 1, ko)
    elif SP.get(name, {}).get('sphere'): geosphere(M, *B(*SP[name]['sphere']['at']), SP[name]['sphere'])
    elif SP.get(name, {}).get('mountain'): mountain(M, ring, SP[name]['mountain'], no + 1, holes)
    elif SP.get(name, {}).get('greatTree'): great_tree(M, ring, SP[name]['greatTree'], no + 1)
    elif SP.get(name, {}).get('steps'):
        top_at = stepped(M, ring, h, SP[name]['steps'], pal, no + 1)
    elif SP.get(name, {}).get('archHall'): arch_hall(M, ring, SP[name]['archHall'], no + 1)
    elif SP.get(name, {}).get('slantHall'): slant_hall(M, ring, holes, h, SP[name]['slantHall'], pal)
    elif SP.get(name, {}).get('shelter'): shelter(M, ring, SP[name]['shelter'], pal)
    elif SP.get(name, {}).get('tiki'): tiki(M, ring, SP[name]['tiki'], pal)
    elif SP.get(name, {}).get('station'): station(M, ring, holes, SP[name]['station'], pal)
    elif SP.get(name, {}).get('pavilion'):
        pavilion(M, ring, h, SP[name]['pavilion'], pal)
    else:
        fr = SP.get(name, {}).get('front'); body = ring
        fin = SP.get(name, {}).get('fins')
        if fin:   # parts of the outline narrower than fins.w are free-standing walls fins.h high, not rooms with a roof
            from shapely.geometry import Polygon
            g_ = Polygon(ring).buffer(0); wide = g_.buffer(-fin['w'] / 2, join_style='mitre').buffer(fin['w'] / 2, join_style='mitre').intersection(g_)
            wide = max(getattr(wide, 'geoms', [wide]), key=lambda q: q.area); ring = body = ccw([tuple(q) for q in wide.simplify(.05).exterior.coords[:-1]]); fw = hexc(fin.get('color', pal['wall'])); fr2 = wall_rows(0, fin['h'], fw, fw, hexc(pal['trim']), {}, [], False)
            for t_ in getattr(g_.difference(wide.buffer(.02)), 'geoms', [g_.difference(wide.buffer(.02))]):
                if t_.is_empty or t_.area < 1: continue
                fr_ = ccw([tuple(q) for q in t_.simplify(.05).exterior.coords[:-1]]); [wall(M, u_, v_, 0, fin['h'], [], fr2) for u_, v_ in zip(fr_, fr_[1:] + fr_[:1])]; M.face([(x, y, fin['h']) for x, y in fr_], hexc(pal['trim']), (0, 0, 1))
        for q in SP.get(name, {}).get('low', []):   # a part of the outline (map points) that stays a low base h high, under a set piece
            from shapely.geometry import Polygon
            lo_ = Polygon([B(*v) for v in q['ring']]); g_ = Polygon(ring).buffer(0); rest = g_.difference(lo_.buffer(.02)); rest = max(getattr(rest, 'geoms', [rest]), key=lambda v: v.area); lo_ = lo_.intersection(g_)
            ring = body = ccw([tuple(v) for v in rest.simplify(.03).exterior.coords[:-1]]); r_ = ccw([tuple(v) for v in lo_.exterior.coords[:-1]]); c_ = hexc(pal['base'])
            for u_, v_ in zip(r_, r_[1:] + r_[:1]): wall(M, u_, v_, 0, q['h'], [], [(0, q['h'], c_)])
            M.face([(x, y, q['h']) for x, y in r_], hexc(pal['trim']), (0, 0, 1))
        if fr and fr.get('top'): body, top_at = set_back(M, ring, h, fr, pal, idx)   # the themed front is lower than the show box behind it
        else: prism_walls(M, ring, 0.0, h, pal, show, seed=no + 1, front=(B(*fr['near']), fr['r'], fr.get('crenels', False)) if fr else None)
        style = pal.get('roofStyle', 'flat')
        if a > pal.get('roofMax', 0): style = 'flat'
        rp = dict(pal, roof=pal['showRoof'], wall=pal.get('showWall', pal['wall'])) if (show and pal.get('showRoof')) else pal
        roof(M, body, h, style, a, rp, conv)
    sp = SP.get(name, {})
    if sp.get('masses'): masses(M, ring, holes, h, pal, sp, name)
    def spot(q, what):
        x, y = B(q[0], q[1])
        if not inside(x, y, ring) or any(inside(x, y, hl) for hl in holes): raise SystemExit(f'model.json special {name!r} {what} at {q[:2]} is outside its OSM footprint')
        return x, y
    for d in sp.get('domes', []):
        dome(M, spot(d, 'dome'), top_at(B(d[0], d[1])) - 0.6, d[2], d[3], hexc(sp.get('domeColor', '#c98b46')), hexc(pal['trim']), d[4] if len(d) > 4 else 1.0, **dict(zip(('seg', 'rings'), sp.get('domeDetail', []))))
    for ph in sp.get('penthouse', []):
        # glazed block on the roof with a low hipped metal roof (x, y, length, width, height above the roof, angle)
        x, y = spot(ph, 'penthouse'); an = math.radians(ph[5]); z0 = top_at((x, y)) - 0.6; u = (math.cos(an), math.sin(an)); sq = rect_poly((x, y), u, ph[2] / 2, ph[3] / 2)
        prism_walls(M, sq, z0, z0 + ph[4], dict(pal, wall=sp.get('penthouseWall', '#4d6a6c'), base=pal['trim'], facade=None), False, bands=False, seed=no)
        hiproof(M, (x, y), u, ph[2] / 2 + 0.8, ph[3] / 2 + 0.8, z0 + ph[4], 1.6, hexc(sp.get('domeColor', '#c98b46')))
    for i, cg in enumerate(sp.get('crags', [])):   # x, y, base radius, top height, lean x, lean y
        x, y = spot(cg, 'crag'); crag(M, x, y, cg[2], h - 1.0, cg[3], hexc(sp.get('rock', '#8f8a7e')), hexc(sp.get('moss', '#7f9450')), seed=no * 10 + i, lean=(cg[4], -cg[5]) if len(cg) > 5 else (0, 0), **dict(zip(('seg', 'rings'), sp.get('cragDetail', []))))
    for gb in sp.get('gables', []):   # x, y (near the front), width, height, depth, [roof, barge]; snapped to the nearest wall
        q = B(gb[0], gb[1]); best = None
        for i in range(len(ring)):
            A, Bp = ring[i], ring[(i + 1) % len(ring)]; L_ = math.dist(A, Bp)
            if L_ < gb[2] * 0.6: continue
            t = max(gb[2] * .5 if L_ > gb[2] else L_ / 2, min(L_ - gb[2] * .5 if L_ > gb[2] else L_ / 2, ((q[0] - A[0]) * (Bp[0] - A[0]) + (q[1] - A[1]) * (Bp[1] - A[1])) / L_))
            c = (A[0] + (Bp[0] - A[0]) * t / L_, A[1] + (Bp[1] - A[1]) * t / L_); dd = math.dist(c, q)
            if best is None or dd < best[0]: best = (dd, c, ((Bp[1] - A[1]) / L_, -(Bp[0] - A[0]) / L_))
        if best is None: raise SystemExit(f'model.json special {name!r}: no wall for a gable at {gb[:2]}')
        gable(M, best[1][0], best[1][1], gb[2], gb[3], gb[4], best[2], {'roof': gb[5], 'barge': gb[6], 'wood': sp.get('gableWood', pal['wall']), 'door': '#2f2620'})
    for vt in sp.get('vaults', []):   # x0, y0, x1, y1, width, rise
        for q in (vt[:2], vt[2:4]): spot(q, 'vault')
        vault(M, *vt[:5], h - 0.7, vt[5], hexc(sp.get('vaultColor', '#5fa39a')), hexc(sp.get('vaultRib', '#e9e2d0')), bay=sp.get('vaultBay', 7.0), patch=hexc(sp['vaultPatch']) if sp.get('vaultPatch') else None)
    wc, tc, rc = hexc(pal['wall']), hexc(pal['trim']), hexc(pal.get('towerRoof', pal['roof'])); fire = []
    if sp.get('nightWash'): M.mat = 2   # keeps and turrets are lit with the themed front
    for t in sp.get('keeps', []):
        # square tower rising out of the building, windowed like its land, with a steep pyramid roof
        x, y = spot(t, 'keep'); hw = t[2] / 2; ang = math.radians(t[5] if len(t) > 5 else 0)
        ca, sa = math.cos(ang), math.sin(ang)
        sq = ccw([(x + ca * u - sa * v, y + sa * u + ca * v) for u, v in ((-hw, -hw), (hw, -hw), (hw, hw), (-hw, hw))])
        prism_walls(M, sq, top_at((x, y)) - 1.0, t[3], dict(pal, facade=dict(pal.get('facade') or {}, door=None)), False, seed=no + 7)
        for i in range(4):
            A, Bp = sq[i], sq[(i + 1) % 4]; e = 0.35
            ex = lambda P: (P[0] + (P[0] - x) * e / hw, P[1] + (P[1] - y) * e / hw)
            M.face([(*ex(A), t[3]), (*ex(Bp), t[3]), (x, y, t[3] + t[4])], mul(rc, 1.0 if i % 2 else 0.88), None)
        box(M, x, y, 0.07, 0.07, t[3] + t[4] - 0.3, t[3] + t[4] + 1.5, mul(tc, 0.8))
        if len(t) > 6:   # small round turrets on the corners of the tower (radius)
            for q in sq: tower(M, q[0], q[1], t[6], t[3] - 4, t[3] + 1.2, t[6] * 3.6, wc, tc, rc, sides=6)
    for t in sp.get('towers', []):
        x, y = spot(t, 'tower'); tower(M, x, y, t[2], t[5] if len(t) > 5 else top_at((x, y)) - 1.0, t[3], t[4], wc, tc, rc)
    M.mat = 0
    for i, q in enumerate(sp.get('bays', [])):   # x, y (snapped to the nearest wall), width, depth, eaves, gable rise, [wall colour]
        c, n_ = nearest_wall([ring], B(q[0], q[1])); bay(M, c, n_, q[2], q[3], q[4], q[5], dict(pal, wall=q[6]) if len(q) > 6 else pal, no * 50 + i, bool(sp.get('nightWash')))
    for q in sp.get('balconies', []):   # x, y (snapped), width, floor height: timber balcony on brackets
        c, n_ = nearest_wall([ring], B(q[0], q[1])); L_ = facing(M, c[0], c[1], n_); w_, z_, tb = q[2] / 2, q[3], hexc(sp.get('balconyWood', '#3d342d'))
        box(L_, 0, -.8, w_, .85, z_ - .3, z_, tb); box(L_, 0, -1.55, w_, .07, z_ + .85, z_ + 1.05, tb)
        for i in range(round(q[2] / .55) + 1): box(L_, -w_ + q[2] * i / round(q[2] / .55), -1.55, .06, .06, z_, z_ + .9, tb)
        for s in (-1, 1): limb(L_, (s * w_ * .8, 0, z_ - 1.7), (s * w_ * .8, -1.4, z_ - .3), .13, .13, tb, 4)
    for q in sp.get('tents', []): tent(M, *B(q[0], q[1]), q[2], q[3], q[4], [hexc(c) for c in sp['tentColors']], hexc(sp.get('tentTrim', '#c9a24a')), q[5] if len(q) > 5 else 12)   # x, y, radius, eaves, top, sides
    M.mat = 2 if sp.get('nightWash') else 0
    for pk in sp.get('peak', []):
        # tall terraced hill on the building (x, y, base width, top, steps, angle, shrink per step)
        x, y = spot(pk, 'peak'); st = sp['terraces']['strata']
        tops = stack(M, x, y, pk[2], h, pk[3], pk[4], st, math.radians(pk[5] if len(pk) > 5 else 0), shrink=pk[6] if len(pk) > 6 else 0.72, wash=bool(sp.get('nightWash')))
        bush(M, x, y, tops[-1][0], min(2.2, tops[-1][1] * 0.6), hexc(sp['terraces'].get('bush', '#3f9a3c')))
    if sp.get('mushroom'):
        m_ = sp['mushroom']; x, y = spot(m_, 'mushroom')
        if sp.get('nightWash'): M.mat = 0
        mushroom(M, x, y, h - 0.5, m_[2], hexc(sp.get('capColor', '#cf7038')), hexc(sp.get('dotColor', '#f6f1e6')), hexc(sp.get('stemColor', '#efe4cc')))
        if sp.get('nightWash'): M.mat = 2
    if sp.get('castle'):
        # castle on the building: round keep and turrets with cone roofs and a body with a hipped roof (generic shapes)
        cs = sp['castle']; cw, ct, cr = hexc(cs['wall']), hexc(cs['trim']), hexc(cs['roof']); z0 = h - 0.5
        for bd in cs.get('bodies', []):
            x, y = spot(bd, 'castle body'); ang = math.radians(bd[5] if len(bd) > 5 else 0)
            sq = rect_poly((x, y), (math.cos(ang), math.sin(ang)), bd[2] / 2, bd[3] / 2)
            prism_walls(M, sq, z0, bd[4], dict(pal, wall=cs['wall'], base=cs['wall'], trim=cs['trim'], facade=cs.get('facade') or {}, strata=None), False, seed=no + 3)
            hiproof(M, (x, y), (math.cos(ang), math.sin(ang)), bd[2] / 2 + 0.4, bd[3] / 2 + 0.4, bd[4], cs.get('rise', 3.5), cr)
        for t in cs.get('towers', []):
            x, y = spot(t, 'castle tower'); tower(M, x, y, t[2], z0, t[3], t[4], cw, ct, cr, sides=10)
    for wf in sp.get('waterfall', []):
        # falling water on the themed face (x, y, width, top, facing); starts just above the ground
        x, y = B(wf[0], wf[1]); waterfall(M, x, y, wf[2], 0.2, wf[3], wf[4], hexc(sp.get('waterColor', '#bfe6f2')), hexc(sp.get('foamColor', '#f2fbff')))
    for br in sp.get('barrels', []):
        # x, y, z (base), radius, length, angle; estimated
        x, y = spot(br, 'barrel'); barrel(M, x, y, br[2], br[3], br[4], math.radians(br[5]), hexc(sp.get('barrelWood', '#8a5a30')), hexc(sp.get('barrelHoop', '#3e3a36')))
    if sp.get('plane'):
        pl = sp['plane']; x, y = B(pl[0], pl[1]); plane(M, x, y, pl[2], pl[3], math.radians(pl[4]), hexc(sp.get('planeColor', '#f4f4f2')), hexc(sp.get('planeTrim', '#b5643c')))
    for tp in sp.get('temple', []):
        # stepped temple block rising out of the building (x, y, base width, top, steps, angle)
        x, y = spot(tp, 'temple'); tst = sp.get('templeStrata') or {'colors': [sp.get('wall', pal['wall'])], 'grass': pal['trim']}
        stack(M, x, y, tp[2], h - 0.5, tp[3], tp[4], tst, math.radians(tp[5] if len(tp) > 5 else 0), shrink=0.8, wash=bool(sp.get('nightWash')))
    M.mat = 0; dress(M, sp, ring, holes, h, spot)
    if sp.get('windmill'):
        w = sp['windmill']; x, y = spot(w, 'windmill')
        fire = windmill(M, x, y, h - 0.5, w[2], w[3], w[4], hexc(sp.get('millWood', '#6b5440')), hexc(sp.get('millDark', '#3e342c')))
    M.mat = 0; draw_doors(M, DOORS['plan'], pal)
    if SP.get(name, {}).get('slantHall'):   # its openings are part of the shape
        q = SP[name]['slantHall']; (x0, y0, x1, y1), k = q['line'], math.dist(q['line'][:2], q['line'][2:]); ux, uy = (x1 - x0) / k, (y1 - y0) / k
        MOUTHS[:] = [round(c, 1) for r in q.get('rails', []) for d in (q['recess'], k - q['recess']) for c in (x0 + ux * d - uy * r[0], y0 + uy * d + ux * r[0])]
    elif not SP.get(name, {}).get('station') and not SP.get(name, {}).get('shelter') and not SP.get(name, {}).get('tiki'): mouths(M, ring, h)
    mats = [MATS['MAT_building'], MATS['MAT_window']] + ([MATS['MAT_wash']] if sp.get('nightWash') else [])
    ex = {'bid': idx, 'nm': f['n'], 'land': L, 'h': h, 'ghost': 1 if ghost else 0}
    if sp.get('nightWash'): ex['wash'] = sp['nightWash']
    if rooms: ex['front'] = rooms
    if MOUTHS: ex['mouth'] = list(MOUTHS); MOUTHS.clear()
    if DOORS['plan']: ex['doors'] = [v for q in DOORS['plan'] for v in (round(q['at'][0], 1), round(-q['at'][1], 1), round(math.degrees(math.atan2(-q['n'][1], q['n'][0]))), ('door', 'main', 'hatch', 'service').index(q['kind']) + (10 if q['src'] == 'osm' else 0))]   # for the tests: x, y (from the model's middle), facing (degrees on the map), kind (+10: mapped in OpenStreetMap)
    if sp.get('windmill') and sp.get('fire'): ex['fire'] = [v for q in fire for v in q]   # night flames (illustrative)
    return M.finish(f'B{idx:03d}', mats, ex, CB)

# ---------- land gates (pack special portal)
def ball(M, x, y, z, r, c, seg=10, rings=6): bush(M, x, y, z - r, r, c, seg, rings)

def ring_arch(M, o, u, r0, r1, f, b, c, z=0.0, seg=16):
    """Half-round band standing on the ground: o centre, u the way it faces, r0..r1 radii, f / b front and back offsets along u."""
    v = (-u[1], u[0])
    P = lambda t, r, d: (o[0] + v[0] * r * math.cos(t) + u[0] * d, o[1] + v[1] * r * math.cos(t) + u[1] * d, z + r * math.sin(t))
    for k in range(seg):
        a, e = math.pi * k / seg, math.pi * (k + 1) / seg; m = (a + e) / 2; n = (v[0] * math.cos(m), v[1] * math.cos(m), math.sin(m)); s = 1.0 if k % 2 else 0.93
        M.face([P(a, r0, f), P(e, r0, f), P(e, r1, f), P(a, r1, f)], mul(c, s), (u[0], u[1], 0))
        M.face([P(a, r1, f), P(e, r1, f), P(e, r1, b), P(a, r1, b)], mul(c, 0.86 * s), n)
        M.face([P(a, r0, f), P(e, r0, f), P(e, r0, b), P(a, r0, b)], mul(c, 0.72 * s), (-n[0], -n[1], -n[2]))

def shell(M, ring, levels, top, skip=None, rough=0.0, step=2.6, seed=1, cuts=()):
    """Outside of a mass over a footprint: levels = [(z, inset, colour below this level)], first one the ground. rough > 0 jitters it
    into rockwork; skip(x, y, z) leaves a piece out (the mouth of a passage); cuts = [(f, value)] lines where walls are split."""
    r = random.Random(seed); pts = []; n = len(ring)
    for i in range(n):
        A, Bp = ring[i], ring[(i + 1) % n]; L = math.dist(A, Bp); ts = {0.0}
        if rough: ts |= {k / max(1, round(L / step)) for k in range(max(1, round(L / step)))}
        for f, val in cuts:
            fa, fb = f(A) - val, f(Bp) - val
            if fa * fb < 0: ts.add(fa / (fa - fb))
        ts = sorted(ts); ts = [t for i_, t in enumerate(ts) if i_ == 0 or (t - ts[i_ - 1]) * L > 0.05]
        pts += [(A[0] + (Bp[0] - A[0]) * t, A[1] + (Bp[1] - A[1]) * t) for t in ts]
    n = len(pts); nor = []
    for i in range(n):
        a, b = pts[i - 1], pts[(i + 1) % n]; d = math.dist(a, b) or 1; nor.append((-(b[1] - a[1]) / d, (b[0] - a[0]) / d))   # inwards for a CCW ring
    rows = []
    for j, (z, ins, c) in enumerate(levels):
        k_ = rough if 0 < j else 0
        rows.append([(p[0] + q[0] * (ins + k_ * r.uniform(-.5, 1)), p[1] + q[1] * (ins + k_ * r.uniform(-.5, 1)), z + (k_ * r.uniform(-.6, .6) if j else 0)) for p, q in zip(pts, nor)])
    for j in range(1, len(rows)):
        c = levels[j][2]
        for i in range(n):
            k = (i + 1) % n; a, b, e, d = rows[j - 1][i], rows[j - 1][k], rows[j][k], rows[j][i]
            if skip and skip((pts[i][0] + pts[k][0]) / 2, (pts[i][1] + pts[k][1]) / 2, (levels[j - 1][0] + levels[j][0]) / 2): continue
            out = (-nor[i][0] - nor[k][0], -nor[i][1] - nor[k][1], 0.3)
            for q in (((a, b, d), (b, e, d)) if rough else ((a, b, e, d),)): M.face(list(q), mul(c, r.uniform(0.86, 1.1) if rough else 1.0), out)
    cap = [Vector(p) for p in rows[-1]]
    for t in tessellate_polygon([[Vector((p.x, p.y, 0)) for p in cap]]): M.face([tuple(cap[i]) for i in t], mul(top, r.uniform(0.9, 1.08) if rough else 1.0), (0, 0, 1))

def pipe(M, x, y, r, z0, z1, c, seg=12):
    """Upright pipe with a wider lip and a dark mouth (generic)."""
    P = lambda k, rr, z: (x + rr * math.cos(2 * math.pi * k / seg), y + rr * math.sin(2 * math.pi * k / seg), z); lip = min(1.1, r * 0.8); zl = z1 - lip; R_ = r * 1.22
    for k in range(seg):
        n = P(k + 0.5, 1, 0); n = (n[0] - x, n[1] - y, 0); s = 0.84 + 0.2 * (0.5 + 0.5 * math.cos(2 * math.pi * (k + 0.5) / seg - 0.9))
        M.face([P(k, r, z0), P(k + 1, r, z0), P(k + 1, r, zl), P(k, r, zl)], mul(c, s), n)
        M.face([P(k, R_, zl), P(k + 1, R_, zl), P(k + 1, R_, z1), P(k, R_, z1)], mul(c, s * 1.06), n)
        M.face([P(k, R_, z1), P(k + 1, R_, z1), P(k + 1, r * .8, z1), P(k, r * .8, z1)], mul(c, 1.12), (0, 0, 1))
    M.face([P(k, r * .8, z1 - 0.02) for k in range(seg)], mul(c, 0.3), (0, 0, 1))

def hoop(M, c0, R, t, ax, col, seg=24):
    """Thin round hoop: centre, radius, bar thickness, axis direction."""
    d = Vector(ax).normalized(); a = d.orthogonal().normalized(); b = d.cross(a); c0 = Vector(c0)
    Q = lambda k, r, h: tuple(c0 + (a * math.cos(2 * math.pi * k / seg) + b * math.sin(2 * math.pi * k / seg)) * r + d * h)
    for k in range(seg):
        for (r_, h0, h1, s) in ((R + t, -t, t, 1.0), (R - t, -t, t, 0.8)): M.face([Q(k, r_, h0), Q(k + 1, r_, h0), Q(k + 1, r_, h1), Q(k, r_, h1)], mul(col, s), None)
        for h in (-t, t): M.face([Q(k, R - t, h), Q(k + 1, R - t, h), Q(k + 1, R + t, h), Q(k, R + t, h)], mul(col, 0.92), None)

def lattice(M, x, y, w0, w1, z0, z1, tiers, ang, green, gold, core):
    """Tapered square lattice tower: a dark core, corner posts, crossed bars and a gilded band at each tier (generic)."""
    W = lambda z: w0 + (w1 - w0) * ((z - z0) / (z1 - z0)) ** 0.75; ca, sa = math.cos(ang), math.sin(ang)
    Q = lambda i, w, z: (lambda a, b: (x + ca * a - sa * b, y + sa * a + ca * b, z))(*((-w, -w), (w, -w), (w, w), (-w, w))[i % 4])
    zs = [z0 + (z1 - z0) * (1 - (1 - k / tiers) ** 1.15) for k in range(tiers + 1)]
    for k in range(tiers):
        a, b = zs[k], zs[k + 1]; wa, wb = W(a), W(b)
        for i in range(4):
            M.face([Q(i, wa * .8, a), Q(i + 1, wa * .8, a), Q(i + 1, wb * .8, b), Q(i, wb * .8, b)], mul(core, 1.0 if i % 2 else 0.88), None)
            limb(M, Q(i, wa, a), Q(i, wb, b), 0.2, 0.17, green, seg=4)
            for p, q in (((i, wa, a), (i + 1, wb, b)), ((i + 1, wa, a), (i, wb, b))): limb(M, Q(*p), Q(*q), 0.09, 0.09, mul(green, 1.15), seg=3)
        box(M, x, y, wb + .22, wb + .22, b - .22, b + .16, gold, ang)

def lookout(M, x, y, z0, z1, w, ang, wood, roof_c, crest):
    """Timber lookout tower: splayed posts, a railed deck and a steep two-tier shingle roof with crossed finials (generic)."""
    ca, sa = math.cos(ang), math.sin(ang); T = lambda a, b, z: (x + ca * a - sa * b, y + sa * a + ca * b, z); zd = z0 + (z1 - z0) * .5
    c4 = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for i, (a, b) in enumerate(c4):
        a2, b2 = c4[(i + 1) % 4]
        limb(M, T(a * w * 1.25, b * w * 1.25, z0 - 1), T(a * w * .85, b * w * .85, zd), .26, .2, wood, seg=5); limb(M, T(a * w * .85, b * w * .85, zd), T(a * w * .85, b * w * .85, zd + 3), .16, .16, mul(wood, 1.1), seg=4)
        limb(M, T(a * w * 1.2, b * w * 1.2, z0 + .3), T(a2 * w * .9, b2 * w * .9, zd - .4), .1, .1, mul(wood, .85), seg=3)
        M.face([T(a * w * 1.15, b * w * 1.15, zd + .9), T(a2 * w * 1.15, b2 * w * 1.15, zd + .9), T(a2 * w * 1.1, b2 * w * 1.1, zd), T(a * w * 1.1, b * w * 1.1, zd)], mul(wood, .8 if i % 2 else .95), None)
        for (r0, za, r1, zb, k) in ((1.55, zd + 2.7, .75, zd + 4.6, 1.0), (1.0, zd + 4.3, .06, z1, 1.1)):
            M.face([T(a * w * r0, b * w * r0, za), T(a2 * w * r0, b2 * w * r0, za), T(a2 * w * r1, b2 * w * r1, zb), T(a * w * r1, b * w * r1, zb)], mul(roof_c, k * (1.0 if i % 2 else .86)), None)
    box(M, x, y, w * 1.15, w * 1.15, zd - .3, zd, mul(wood, .75), ang)
    for s in (-1, 1):   # crossed barge boards at the top and at the eaves
        limb(M, T(-s * .9, 0, z1 - 1.0), T(s * 1.1, 0, z1 + 1.5), .14, .05, crest, seg=4)
        for b in (-1, 1): limb(M, T(s * w * 1.5, b * w * 1.5, zd + 2.7), T(s * w * 1.95, b * w * 1.95, zd + 3.7), .13, .04, crest, seg=4)

def portal(M, name, ring, h, po, pal):
    """Walk-through land gate (pack special portal): a mass on the OSM footprint (rock, planted hill or stone) with a round
    tunnel along the mapped walkway, a big stepped half-round ring at its mouth with studs and an orb on top, and one
    landmark above it. Shapes are generic, sizes, heights and colours estimated by eye from photos."""
    (ax, ay), (bx, by) = B(*po['walk'][0]), B(*po['walk'][1]); L = math.dist((ax, ay), (bx, by)); u = ((ax - bx) / L, (ay - by) / L); v = (-u[1], u[0])   # u: out of the front mouth
    fv = lambda q: (q[0] - ax) * v[0] + (q[1] - ay) * v[1]; fu = lambda q: (q[0] - ax) * u[0] + (q[1] - ay) * u[1]
    ro = po.get('open', 6.8) / 2; bd = po['body']; h = bd.get('h', h); C_ = lambda k, d: hexc(bd.get(k, d)); rough = bd.get('rough', 0)
    zc = ro + 0.5; lo = C_('low', pal['wall']); hi = C_('high', pal['wall']); top = C_('top', pal['roof']); ins = bd.get('inset', 0.0)
    if rough: lv = [(0, 0, lo), (zc * .5, .1, lo), (zc, .3, mix(lo, hi, .5)), ((zc + h) / 2, .5 + ins * .4, hi), (h - .8, .8 + ins * .8, mix(hi, top, .5)), (h, 1.6 + ins, top)]
    else: lv = [(0, 0, lo), (1.0, 0, mul(lo, .85)), (zc, .06, lo), (h - 1.3, .06, hi), (h - 1.3, -.3, hexc(bd.get('trim', pal['trim']))), (h - .5, -.3, hexc(bd.get('trim', pal['trim']))), (h, 0, hi)]
    ways = [(fv, ro, zc)]   # openings in the mass: the gate's own walk, and other mapped walks that cut through its outline (pack aisles)
    for q in po.get('aisles', []):
        p0, p1 = B(*q['walk'][0]), B(*q['walk'][1]); L2 = math.dist(p0, p1); d2 = ((p1[0] - p0[0]) / L2, (p1[1] - p0[1]) / L2); w2 = q.get('open', 5) / 2
        ways.append((lambda t, p0=p0, d2=d2: (t[0] - p0[0]) * -d2[1] + (t[1] - p0[1]) * d2[0], w2, w2 + .5)); c2 = hexc(po.get('tunnel', '#4a4a52'))
        for k in range(10):
            a, e = math.pi * k / 10, math.pi * (k + 1) / 10; V = lambda t, o: (o[0] - d2[1] * w2 * math.cos(t), o[1] + d2[0] * w2 * math.cos(t), w2 * math.sin(t))
            M.face([V(a, p0), V(e, p0), V(e, p1), V(a, p1)], mul(c2, 1.0 if k % 2 else .9), None)
    def skip(x, y, z): return any(abs(f((x, y))) < w and z < z_ and (i == 0 or min(math.dist((x, y), m) for m in [B(*e) for e in po['aisles'][i - 1]['walk']]) < w + 2.5) for i, (f, w, z_) in enumerate(ways))
    shell(M, ring, lv, top, skip, rough, seed=sum(map(ord, name)), cuts=[(f, s_ * w) for f, w, z_ in ways for s_ in (-1, 1)])
    back = po.get('back', True); u1 = 0.0; u0 = -L; seg = 12; inr = hexc(po.get('tunnel', '#4a4a52'))   # the tunnel, front mouth at 0
    P = lambda t, r, d: (ax + v[0] * r * math.cos(t) + u[0] * d, ay + v[1] * r * math.cos(t) + u[1] * d, r * math.sin(t))
    for k in range(seg):
        a, e = math.pi * k / seg, math.pi * (k + 1) / seg; m = (a + e) / 2
        M.face([P(a, ro, u1), P(e, ro, u1), P(e, ro, u0), P(a, ro, u0)], mul(inr, 1.0 if k % 2 else .9), (-v[0] * math.cos(m), -v[1] * math.cos(m), -math.sin(m)))
    if not back: M.face([P(math.pi * k / seg, ro, u0 + .05) for k in range(seg + 1)], mul(inr, .45), (u[0], u[1], 0))
    r = ro; R_ = po['rings']; deep = po.get('deep', 3.0)
    for i, (w, f, c) in enumerate(R_):   # bands from the opening outwards: width, how far it stands out, colour
        ring_arch(M, (ax, ay), u, r, r + w, f, -deep, hexc(c), seg=po.get('seg', 18)); r += w
    fo = R_[-1][1]
    st = po.get('studs')
    if st:
        for i in range(st['n']):
            t = math.pi * (i + .5) / st['n']
            if abs(t - math.pi / 2) < .16: continue
            limb(M, P(t, r - .1, fo - .5), P(t, r + st.get('len', .8), fo - .5), st.get('r', .22), st.get('r', .22) * .6, hexc(st['color']), seg=4)
    ob = po.get('orb')
    if ob:
        ox, oy, oz = P(math.pi / 2, r - .1, fo - .1); hoop(M, (ox, oy, oz), ob['r'] * 1.25, .2, (u[0], u[1], 0), hexc(ob.get('frame', R_[-1][2])), seg=16); ball(M, ox, oy, oz, ob['r'], hexc(ob['color']))
    if back and po.get('backRing'):   # a plainer ring on the land side
        w, f, c = po['backRing']; ring_arch(M, (bx, by), (-u[0], -u[1]), ro, ro + w, f, -deep, hexc(c), seg=14)
    sign = po.get('frame')
    if sign:   # simple metal walk-through frame in front of the land-side mouth: two posts and a cross board (no lettering)
        c = hexc(sign['color']); d = -L - sign.get('out', 2.5); hw = sign.get('w', 6) / 2; zt = sign.get('h', 5)
        for s in (-1, 1): x, y = ax + v[0] * hw * s + u[0] * d, ay + v[1] * hw * s + u[1] * d; box(M, x, y, .18, .18, 0, zt + .5, c, math.atan2(u[1], u[0])); ball(M, x, y, zt + .8, .34, hexc(sign.get('lamp', '#f5e6b8')), 6, 4)
        box(M, ax + u[0] * d, ay + u[1] * d, .15, hw, zt - .9, zt, mul(c, 1.15), math.atan2(u[1], u[0]))
    for q in po.get('pipes', []): x, y = B(q[0], q[1]); pipe(M, x, y, q[2], h - .8 if len(q) < 6 else q[5], q[3], hexc(q[4]))
    for q in po.get('cubes', []): x, y = B(q[0], q[1]); box(M, x, y, q[2], q[2], q[3], q[3] + 2 * q[2], hexc(q[4]), math.radians(q[5] if len(q) > 5 else 0))
    for q in po.get('trees', []): x, y = B(q[0], q[1]); limb(M, (x, y, h - 1), (x, y, h + q[3]), q[2] * .22, q[2] * .16, hexc(po.get('trunk', '#8a5f3a')), seg=5); bush(M, x, y, h + q[3] - q[2] * .4, q[2], hexc(q[4]), 8, 5)
    for i, q in enumerate(po.get('crags', [])): x, y = B(q[0], q[1]); crag(M, x, y, q[2], h - 1.5, q[3], hexc(bd.get('high', '#8f8a7e')), top, seed=i + 3, seg=8, rings=5, lean=(q[4], -q[5]) if len(q) > 5 else (0, 0))
    for q in po.get('limbs', []): limb(M, (*B(q[0], q[1]), q[2]), (*B(q[3], q[4]), q[5]), q[6], q[7], hexc(po.get('limbColor', '#3a332e')), seg=5)
    if po.get('lookout'):
        q = po['lookout']; lookout(M, *B(q['at'][0], q['at'][1]), h - .5, q['top'], q.get('w', 2), math.radians(q.get('angle', 0)), hexc(q['wood']), hexc(q['roof']), hexc(q['crest']))
    if po.get('column'):   # single tall fluted column with a gilded capital and a plain ball finial
        q = po['column']; x, y = B(*q['at']); c = hexc(q['stone']); g_ = hexc(q['gold']); rr = q.get('r', 1.2); zt = q['top']; s_ = 12
        box(M, x, y, rr * 1.7, rr * 1.7, h - .3, h + 1.6, c, math.atan2(u[1], u[0])); hoop(M, (x, y, h + 1.9), rr * 1.05, .3, (0, 0, 1), mul(c, .9), 12)
        for k in range(s_): a, e = 2 * math.pi * k / s_, 2 * math.pi * (k + 1) / s_; M.face([(x + rr * math.cos(a), y + rr * math.sin(a), h + 1.6), (x + rr * math.cos(e), y + rr * math.sin(e), h + 1.6), (x + rr * .84 * math.cos(e), y + rr * .84 * math.sin(e), zt), (x + rr * .84 * math.cos(a), y + rr * .84 * math.sin(a), zt)], mul(c, 1.0 if k % 2 else .84), None)
        hoop(M, (x, y, zt - .5), rr * .95, .35, (0, 0, 1), g_, 12); box(M, x, y, rr * 1.35, rr * 1.35, zt, zt + .7, c, math.atan2(u[1], u[0])); ball(M, x, y, zt + 1.6, .95, g_, 10, 6); limb(M, (x, y, zt + 2.3), (x, y, zt + 4.6), .22, .03, g_, seg=5)
    if po.get('lattice'):   # tall lattice clock-tower shape with slowly turned hoops round a globe on top
        q = po['lattice']; x, y = B(*q['at']); an = math.atan2(u[1], u[0]); g_ = hexc(q['gold']); z1 = q['top']
        lattice(M, x, y, q['w'][0], q['w'][1], h - .3, z1, q.get('tiers', 5), an, hexc(q['green']), g_, hexc(q['core']))
        box(M, x, y, q['w'][1] + .8, q['w'][1] + .8, z1, z1 + .6, hexc(q['green']), an, g_); R2 = q.get('globe', 2.6); zc_ = z1 + .9 + R2; limb(M, (x, y, z1 + .5), (x, y, zc_), .3, .3, g_, seg=6)
        for ax_ in ((u[0], u[1], .0), (v[0], v[1], .35), (.25, .2, 1)): hoop(M, (x, y, zc_), R2, .13, ax_, g_, 20)
        ball(M, x, y, zc_, R2 * .42, mul(g_, 1.08)); limb(M, (x, y, zc_ + R2), (x, y, zc_ + R2 + 1.8), .16, .03, g_, seg=5)
        if q.get('dial'):   # plain round dial on the front and back of the tower (no lettering)
            for s in (1, -1):
                zd = h + (z1 - h) * .3; d_ = q['w'][0] * .86; o_ = (x + u[0] * s * d_, y + u[1] * s * d_); n_ = 16; rr = q['dial']
                M.face([(o_[0] + v[0] * rr * math.cos(2 * math.pi * k / n_), o_[1] + v[1] * rr * math.cos(2 * math.pi * k / n_), zd + rr * math.sin(2 * math.pi * k / n_)) for k in range(n_)], hexc('#f4ead0'), (u[0] * s, u[1] * s, 0)); hoop(M, (*o_, zd), rr, .16, (u[0], u[1], 0), g_, 16)
    if po.get('needle'):
        nd = po['needle']; x, y = B(nd[0], nd[1]); needle(M, x, y, h - 1, nd[2], nd[3], hexc(po.get('needleColor', '#3c3a3a')), hexc(po.get('needleBand', '#a88a52'))); ball(M, x, y, nd[2] + .5, po.get('needleBall', .8), hexc(po.get('needleBand', '#a88a52')))

def slant_hall(M, ring, holes, h, q, pal):
    """A long hotel hall whose room sides lean inwards over an open hall (pack special slantHall), with a glass wall set back between solid
    slabs at both ends. line = the middle of its two ends (map), width = at the ground, lean = how far each side leans in at the top, base =
    height of the ground part, floors and bays of rooms, slab = length of the end slabs, inner = [ground, top] distance of their inner edge
    from the middle, recess = how far the glass stands back, rails = [[off the middle, half width, from, to], ...] openings in the glass that
    a railway runs through, roof = [[along, off the middle, half length, half width, height], ...] blocks on the roof. What the mapped
    outline has outside line x width becomes a low block, base high. Heights and all sizes but the outline are estimates."""
    from shapely.geometry import Polygon
    x0, y0, x1, y1 = q['line']; L = math.dist((x0, y0), (x1, y1)); u = ((x1 - x0) / L, (y1 - y0) / L); n = (-u[1], u[0]); W = q['width'] / 2; ln = q['lean']; zb = q['base']; nf = q['floors']; nb = q['bays']; sl = q['slab']; rc = q['recess']; i0, i1 = q['inner']
    co = hexc(pal['wall']); tr = hexc(pal['trim']); dk = hexc(q.get('dark', '#3a3f45')); gd = hexc(q.get('ground', pal['base'])); cap = 1.8; fh = (h - cap - zb) / nf; d = 1.5; rs = nb // 2
    def P(s, v, z): return (*B(x0 + u[0] * s + n[0] * v, y0 + u[1] * s + n[1] * v), z)
    def D(s, v, z=0): return (u[0] * s + n[0] * v, -(u[1] * s + n[1] * v), z)
    off = lambda z: W - ln * z / h; inn = lambda z: i0 + (i1 - i0) * z / h; k_ = ln / h
    g0 = .5   # a plinth on the whole outline
    for A, Bp in zip(ring, ring[1:] + ring[:1]): wall(M, A, Bp, 0, g0, [], [(0, g0, mul(gd, .85))])
    M.face([(x, y, g0) for x, y in ring], mul(gd, .95), (0, 0, 1))
    foot = Polygon(ring, holes).buffer(0); body = Polygon([P(s, v, 0)[:2] for s, v in ((0, -W), (L, -W), (L, W), (0, W))])
    for t in getattr(foot.difference(body.buffer(-.05)), 'geoms', [foot.difference(body.buffer(-.05))]):
        if t.area < 6 or t.geom_type != 'Polygon': continue
        r = ccw([tuple(v) for v in t.simplify(.6).exterior.coords[:-1]])
        for A, Bp in zip(r, r[1:] + r[:1]): wall(M, A, Bp, g0, zb, [], [(g0, zb - .5, gd), (zb - .5, zb, tr)])
        M.face([(x, y, zb) for x, y in r], hexc(pal['roof']), (0, 0, 1))
    for g in (-1, 1):
        O = D(0, g, k_); a, b = sl, L - sl; row = lambda z, z2, e, c, *m: M.face([P(a, g * (off(z) - e), z), P(b, g * (off(z) - e), z), P(b, g * (off(z2) - e), z2), P(a, g * (off(z2) - e), z2)], c, O, *m)
        shelf = lambda z, c, up: M.face([P(a, g * off(z), z), P(b, g * off(z), z), P(b, g * (off(z) - d), z), P(a, g * (off(z) - d), z)], c, (0, 0, up))
        row(g0, zb, d, mul(co, .74))
        for i in range(nf):   # each storey: a parapet at the sloping face and, behind it, the shaded balcony with its windows
            z = zb + i * fh; zp = z + .4 * fh; z2 = z + fh; row(z, zp, .2, co); shelf(zp, mul(co, .9), 1); shelf(z, mul(co, .55), -1)
            for j in range(rs):
                s0, s1 = (a + (b - a) * (j + e) / rs for e in (0, 1)); M.face([P(s0, g * (off(zp) - d), zp), P(s1, g * (off(zp) - d), zp), P(s1, g * (off(z2) - d), z2), P(s0, g * (off(z2) - d), z2)], (.78, .78, .8), O, cell_uv(11), 1)
        row(h - cap, h, 0, tr); shelf(h - cap, mul(co, .55), -1)
        for j in range(1, nb):   # the sloping concrete frames between the rooms, down to the ground
            s0 = a + (b - a) * j / nb; w = .4
            M.face([P(s0 - w, g * off(g0), g0), P(s0 + w, g * off(g0), g0), P(s0 + w, g * off(h - cap), h - cap), P(s0 - w, g * off(h - cap), h - cap)], tr, O)
            for e in (-w, w): M.face([P(s0 + e, g * off(g0), g0), P(s0 + e, g * (off(g0) - d), g0), P(s0 + e, g * (off(h - cap) - d), h - cap), P(s0 + e, g * off(h - cap), h - cap)], mul(co, .82), D(e, 0))
        ht = h + 1.0
        for s0, s1, e in ((0, sl, -1), (L, L - sl, 1)):   # end slabs, with the balconies that step out towards the glass
            M.face([P(s0, g * off(g0), g0), P(s1, g * off(g0), g0), P(s1, g * off(ht), ht), P(s0, g * off(ht), ht)], tr, O)
            M.face([P(s0, g * off(g0), g0), P(s0, g * inn(g0), g0), P(s0, g * inn(ht), ht), P(s0, g * off(ht), ht)], tr, D(e, 0)); M.face([P(s1, g * off(g0), g0), P(s1, g * inn(g0), g0), P(s1, g * inn(ht), ht), P(s1, g * off(ht), ht)], mul(co, .86), D(-e, 0))
            M.face([P(s0, g * inn(g0), g0), P(s1, g * inn(g0), g0), P(s1, g * inn(ht), ht), P(s0, g * inn(ht), ht)], mul(co, .8), D(0, -g)); M.face([P(s0, g * off(ht), ht), P(s1, g * off(ht), ht), P(s1, g * inn(ht), ht), P(s0, g * inn(ht), ht)], hexc(pal['roof']), (0, 0, 1))
            for i in range(1, nf + 1):
                z = zb + i * fh; f = s0 - e * .5; b2 = s0 - e * rc; v0, v1 = inn(z), inn(z) - 2.8
                if any(min(g * v0, g * v1) < v + hw and max(g * v0, g * v1) > v - hw and z > z_ and z - 1.1 < z2_ for v, hw, z_, z2_ in q.get('rails', [])): continue   # no ledge in the way of the trains
                M.face([P(f, g * v0, z), P(b2, g * v0, z), P(b2, g * v1, z), P(f, g * v1, z)], co, (0, 0, 1)); M.face([P(f, g * v0, z), P(f, g * v1, z), P(f, g * v1, z - 1.1), P(f, g * v0, z - 1.1)], tr, D(e, 0)); M.face([P(f, g * v1, z), P(b2, g * v1, z), P(b2, g * v1, z - 1.1), P(f, g * v1, z - 1.1)], mul(co, .85), D(0, -g))
        M.face([P(sl, g * i1, h), P(L - sl, g * i1, h), P(L - sl, g * off(h), h), P(sl, g * off(h), h)], hexc(pal['roof']), (0, 0, 1))
    for s0, e in ((0, -1), (L, 1)):
        g_ = s0 - e * rc; zt = h - 4.5; nc, nr = 4, 4
        M.face([P(s0, -i0, zb), P(s0, i0, zb), P(g_, i0, zb), P(g_, -i0, zb)], hexc(pal['roof']), (0, 0, 1)); M.face([P(s0, -i0, g0), P(s0, i0, g0), P(s0, i0, zb), P(s0, -i0, zb)], gd, D(e, 0))
        for i in range(nr):
            z, z2 = (zb + (zt - zb) * (i + t) / nr for t in (0, 1))
            for j in range(nc): v0, v1 = -1 + 2 * j / nc, -1 + 2 * (j + 1) / nc; M.face([P(g_, v0 * inn(z), z), P(g_, v1 * inn(z), z), P(g_, v1 * inn(z2), z2), P(g_, v0 * inn(z2), z2)], (.6, .6, .63), D(e, 0), cell_uv(5), 1)
        M.face([P(g_, -inn(zt), zt), P(g_, inn(zt), zt), P(g_, inn(h), h), P(g_, -inn(h), h)], tr, D(e, 0))
        for v, hw, z, z2 in q.get('rails', []):
            f = g_ + e * .5
            M.face([P(f, v - hw, z), P(f, v + hw, z), P(f, v + hw, z2), P(f, v - hw, z2)], hexc('#1d2023'), D(e, 0))
            for v0, v1, za, ze in ((v - hw - .7, v - hw, z, z2 + .7), (v + hw, v + hw + .7, z, z2 + .7), (v - hw, v + hw, z2, z2 + .7)):
                f1 = g_ + e * .9; M.face([P(f1, v0, za), P(f1, v1, za), P(f1, v1, ze), P(f1, v0, ze)], co, D(e, 0)); M.face([P(f1, v0, ze), P(f1, v1, ze), P(g_, v1, ze), P(g_, v0, ze)], co, (0, 0, 1))
                for v_, t in ((v0, -1), (v1, 1)): M.face([P(f1, v_, za), P(f1, v_, ze), P(g_, v_, ze), P(g_, v_, za)], mul(co, .8), D(0, t))
    M.face([P(rc, -i1, h), P(L - rc, -i1, h), P(L - rc, i1, h), P(rc, i1, h)], mul(hexc(pal['roof']), .94), (0, 0, 1))
    for s, v, hs, hv, dz in q.get('roof', []): x, y, _ = P(s, v, 0); box(M, x, y, hs, hv, h - .05, h + dz, co, math.atan2(-u[1], u[0]), hexc(pal['roof']))

def arch_hall(M, ring, hall, no):
    """Open-air theatre under one wide arched roof (pack special archHall): lattice arches carry the roof from low piers on both sides,
    a cloth screen with a scalloped lower edge hangs in the front arch, bench rows face a stage house with nested arches. No solid side walls.
    at: map x, y of the front's middle; face: the way the front looks (map); half: half the span; foot, top: heights of the arch at its ends and
    crown; depth: length of the roof; ribs: number of arches; screen: [half width, lower edge, scallop depth, scallops]; cloths: plain
    [x, z0, z1, width, colour] hangings on the screen; stage: [front, back, from x, to x, height]; bands: [[outer radius, colour], ...]."""
    fc = hall['face']; L = facing(M, *B(*hall['at']), (fc[0], -fc[1])); c = {k: hexc(v) for k, v in hall['colors'].items()}
    hs, ft, tp, D = hall['half'], hall['foot'], hall['top'], hall['depth']; rise = tp - ft; Rr = (hs * hs + rise * rise) / (2 * rise); am = math.asin(min(1, hs / Rr))
    if rise > hs: am = math.pi - am
    P = lambda t, y, r=0.0: ((Rr - r) * math.sin(t), y, tp - Rr + (Rr - r) * math.cos(t))
    zx = lambda x, r=0.0: tp - Rr + math.sqrt(max(0, (Rr - r) ** 2 - x * x))   # height of the arch (r below its top) at x
    M.face([(x, y, .07) for x, y in ring], c['floor'], (0, 0, 1)); G0 = .03   # the floor slab is the building's OSM outline; everything else stands on it
    for A, Bp in zip(ring, ring[1:] + ring[:1]): M.face([(*A, 0), (*Bp, 0), (*Bp, .07), (*A, .07)], c['floor'], (Bp[1] - A[1], A[0] - Bp[0], 0))
    n = 24; T = [am * (2 * i / n - 1) for i in range(n + 1)]; rows = max(2, round(D / 6)); th = .35; dp = hall.get('rib', 1.0); over = .7
    for a, b in zip(T, T[1:]):
        m = (a + b) / 2; up = (math.sin(m), 0, math.cos(m))
        for j in range(rows):
            y0, y1 = -over + (D + 2 * over) * j / rows, -over + (D + 2 * over) * (j + 1) / rows
            L.face([P(a, y0), P(b, y0), P(b, y1), P(a, y1)], mul(c['roof'], 1.0 if j % 2 else .95), up)
        L.face([P(a, -over, th), P(b, -over, th), P(b, D + over, th), P(a, D + over, th)], c['under'], tuple(-v for v in up))
        for y, s in ((-over, -1), (D + over, 1)): L.face([P(a, y), P(b, y), P(b, y, th), P(a, y, th)], c['edge'], (0, s, 0))
    for t, s in ((-am, -1), (am, 1)): L.face([P(t, -over), P(t, D + over), P(t, D + over, th), P(t, -over, th)], c['edge'], (s, 0, -.3))
    nr = hall['ribs']
    for k in range(nr):   # lattice arches: two chords and a zigzag between them
        y = D * k / (nr - 1); w = .16; first = k in (0, nr - 1); step = 1 if first else 2
        for r0, r1 in ((th, th + .22), (th + dp - .22, th + dp)):
            for a, b in zip(T[::step], T[step::step]):
                m = (a + b) / 2; up = (math.sin(m), 0, math.cos(m))
                for s in (-1, 1): L.face([P(a, y + s * w, r0), P(b, y + s * w, r0), P(b, y + s * w, r1), P(a, y + s * w, r1)], c['rib'], (0, s, 0))
                L.face([P(a, y - w, r1), P(b, y - w, r1), P(b, y + w, r1), P(a, y + w, r1)], mul(c['rib'], .8), tuple(-v for v in up))
        nz = 44 if first else 22
        for i in range(nz):
            a, b = am * (2 * i / nz - 1), am * (2 * (i + 1) / nz - 1); r0, r1 = ((th + .2, th + dp - .2) if i % 2 else (th + dp - .2, th + .2)); e = .09 / Rr
            for s in (-1, 1): L.face([P(a - e, y + s * w * .6, r0), P(a + e, y + s * w * .6, r0), P(b + e, y + s * w * .6, r1), P(b - e, y + s * w * .6, r1)], mul(c['rib'], .92), (0, s, 0))
        for s in (-1, 1): box(L, s * (hs - .35), y, .75, .6, G0, ft + .15, c['pier'])
    for i in range(1, 6):   # ties along the roof between the arches
        x, _, z = P(am * (i / 3 - 1), 0, th + .3); limb(L, (x, 0, z), (x, D, z), .1, .1, mul(c['rib'], .85), 4)
    if hall.get('screen'):
        W, zb, sag, ns = hall['screen']; ns_ = ns * 6; low = lambda x: zb + .9 * (x / W) ** 2 - sag * abs(math.sin(math.pi * ns * (x + W) / (2 * W)))
        X = [W * (2 * i / ns_ - 1) for i in range(ns_ + 1)]; r = th + dp - .1
        for i, (a, b) in enumerate(zip(X, X[1:])):
            q = [(a, .35, min(low(a), zx(a, r))), (b, .35, min(low(b), zx(b, r))), (b, .35, zx(b, r)), (a, .35, zx(a, r))]
            for s in (-1, 1): L.face([(v[0], v[1] + s * .04, v[2]) for v in q], mul(c['screen'], (1.0 if i % 6 else .95) * (1 if s < 0 else .7)), (0, s, 0))
        for x, z0, z1, w, col in hall.get('cloths', []): box(L, x, .16, w / 2, .05, z0, z1, hexc(col))
    if hall.get('stage'):
        y0, y1, x0, x1, hh = hall['stage']
        box(L, (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, G0, hh, c['stage'], top=c['stageTop'])
        for s, q in ((0, (x0, x1, y0, y0 + .4)), (0, (x0, x1, y1 - .4, y1)), (1, (x0, x0 + .4, y0, y1)), (1, (x1 - .4, x1, y0, y1))): box(L, (q[0] + q[1]) / 2, (q[2] + q[3]) / 2, (q[1] - q[0]) / 2, (q[3] - q[2]) / 2, hh, hh + .5, mul(c['stage'], .93))
        bd = hall['bands']; zf = hall.get('deck', 1.0); inner = hall['curtain'][0]
        for i, (r1, col) in enumerate(bd):   # nested arches, each a step further back
            r0 = bd[i + 1][0] if i + 1 < len(bd) else inner; ring_arch(L, (0, y0), (0, -1), r0, r1, 1.9 - i * .4, 0, hexc(col), zf, 18)
        seg = 14; cu = hexc(hall['curtain'][1])
        for i in range(seg):
            a, b = inner * math.cos(math.pi * (1 - i / seg)), inner * math.cos(math.pi * (1 - (i + 1) / seg)); g = lambda x: zf + math.sqrt(max(0, inner * inner - x * x))
            L.face([(a, y0 - .12, zf), (b, y0 - .12, zf), (b, y0 - .12, g(b)), (a, y0 - .12, g(a))], mul(cu, 1.0 if i % 2 else .8), (0, -1, 0))
        box(L, 0, y0 - 3, bd[0][0] + 1, 3, G0, zf, c['pier'], top=c['deck'])
        ys = y0 - 8.5; nb = 0
        while ys > 5.5 and nb < 14:   # bench rows, bent towards the stage
            w = min(hs - 4.5, hall.get('bench', 14))
            for a, b in ((-w, -w / 3 - .7), (-w / 3 + .7, w / 3 - .7), (w / 3 + .7, w)):
                yb = lambda x: ys - 3.2 * (1 - (x / w) ** 2) + 3.2
                for z, d_ in ((.55, .25), (1.0, .06)):
                    q = [(a, yb(a) - (.3 if z > .9 else 0)), (b, yb(b) - (.3 if z > .9 else 0))]
                    L.face([(q[0][0], q[0][1] - d_, z), (q[1][0], q[1][1] - d_, z), (q[1][0], q[1][1] + d_, z), (q[0][0], q[0][1] + d_, z)], c['bench'], (0, 0, 1))
                    zl = z - .35 if z > .9 else G0   # the seat stands on the floor
                    L.face([(q[0][0], q[0][1] - d_, zl), (q[1][0], q[1][1] - d_, zl), (q[1][0], q[1][1] - d_, z), (q[0][0], q[0][1] - d_, z)], mul(c['bench'], .8), (0, -1, 0))
            ys -= 2.4; nb += 1

def skey(f):
    """Key of a building in the pack's heights/special: its name, else its OSM ref, else '@x,y' (first data.txt point)."""
    if f['n']: return f['n']
    ref = (foot_for(f) or {}).get('ref')
    if ref: return ref
    return '@%d,%d' % tuple(f['p'][0])

def gate(idx, f):
    """Walk-through land gate: the pack's portal or arch, else a plain lintel over the OSM footprint on two pillars."""
    p = ring_for(f); ring = ccw([B(*v) for v in p]); name = skey(f); h = height(name, area(f['p']))
    L = landkey(*f['p'][0]); pal = palette(L, name); M = Mesh(); lo = 6.0
    if SP.get(name, {}).get('arch'):   # solid triumphal arch with the walkway through it
        arch_gate(M, ring, h, SP[name]['arch'], pal)
        return M.finish(f'B{idx:03d}', [MATS['MAT_building']], {'bid': idx, 'nm': f['n'], 'land': L, 'h': h, 'ghost': 0}, CB)
    if SP.get(name, {}).get('portal'):
        portal(M, name, ring, h, SP[name]['portal'], pal)
        return M.finish(f'B{idx:03d}', [MATS['MAT_building']], {'bid': idx, 'nm': f['n'], 'land': L, 'h': h, 'ghost': 1}, CB)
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
    nd = SP.get(name, {}).get('needle')
    if nd:   # tall spire over the gate (pack special needle: x, y, top height, base radius; estimated)
        needle(M, *B(nd[0], nd[1]), h, nd[2], nd[3], hexc(SP[name].get('needleColor', '#3c3a3a')), hexc(SP[name].get('needleBand', '#a88a52')))
    return M.finish(f'B{idx:03d}', [MATS['MAT_building']], {'bid': idx, 'nm': f['n'], 'land': L, 'h': h, 'ghost': 1}, CB)

blds = [f for f in F if f['k'] == 'B' and len(f['p']) > 2]
gfirst = {tuple(x) for x in GH.get('firstPoints', [])}; DOORS['on'] = True
for idx, f in enumerate(blds):
    isgate = GH['gate'] in f['n'] and f['n'] not in GH.get('solidGates', [])
    ref = (foot_for(f) or {}).get('ref')
    ghost = isgate or tuple(f['p'][0]) in gfirst or (f['ly'] == GH.get('unnamedLayer') and not f['n'] and ref not in GH.get('solidRefs', []))
    if isgate or {'arch', 'portal'} & set(SP.get(skey(f), {})): gate(idx, f)
    else: building(idx, f, ghost)

props()

# ---------- ground opened over a ride track that runs below it (pack trenches)
def trench_frames(t):
    """Left and right edge of an open trench along its mapped line: [(left, right, floor height)] in map x, y, a step every 2 m or less (step: metres)."""
    ln = [t['line'][0]]
    for p, q in zip(t['line'], t['line'][1:]):
        n = max(1, math.ceil(math.dist(p[:2], q[:2]) / t.get('step', 2))); ln += [[p[i] + (q[i] - p[i]) * k / n for i in range(3)] for k in range(1, n + 1)]
    out = []; hw = t['half']
    for i, p in enumerate(ln):
        a, b = ln[max(0, i - 1)], ln[min(len(ln) - 1, i + 1)]; L_ = math.dist(a[:2], b[:2]) or 1; n = (-(b[1] - a[1]) / L_, (b[0] - a[0]) / L_)
        out.append(((p[0] + n[0] * hw, p[1] + n[1] * hw), (p[0] - n[0] * hw, p[1] - n[1] * hw), p[2]))
    return out
def trench_cut():
    """The ground left out over the trenches (map frame), without their covered parts; None when the park has none."""
    if not MODEL.get('trenches'): return None
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    out = []
    for t in MODEL['trenches']:
        fr = trench_frames(t); g_ = unary_union([Polygon([a[0], b[0], b[1], a[1]]).buffer(.01) for a, b in zip(fr, fr[1:])])
        for c in t.get('cover', []): g_ = g_.difference(Polygon(c).buffer(0))
        out.append(g_)
    return unary_union(out)
CUT = trench_cut()
def opened(polys, cut=None):
    """Ground outlines (map frame) without the trenches, or without another area."""
    cut = CUT if cut is None else cut
    if cut is None: return polys
    from shapely.geometry import Polygon
    out = []
    for p in polys:
        g_ = Polygon(p).buffer(0) if len(p) > 2 else None
        out += pieces(g_.difference(cut), 0.3, .05, .02) if g_ is not None and g_.intersects(cut) else [p]
    return out
def trenches():
    """Walls, floor, coping, a fence and tunnel mouths of the open trenches. line: [x, y, floor height] along the mapped track; half: half the
    width; cover: map outlines (a mapped bridge) where the ground stays closed and the track runs through a tunnel. Depths and widths are estimates."""
    from shapely.geometry import Polygon, Point
    M = Mesh(); P3 = lambda q, z: (*B(*q), z)
    for t in MODEL.get('trenches', []):
        fr = trench_frames(t); c = {k: hexc(v) for k, v in t['colors'].items()}; cov = [Polygon(q).buffer(0) for q in t.get('cover', [])]; top = .1; acc = 0
        for i, (a, b) in enumerate(zip(fr, fr[1:])):
            mid = Point(sum(q[0] for q in (*a[:2], *b[:2])) / 4, sum(q[1] for q in (*a[:2], *b[:2])) / 4); dark = any(g_.contains(mid) for g_ in cov); k = .35 if dark else 1.0
            M.face([P3(a[0], a[2]), P3(b[0], b[2]), P3(b[1], b[2]), P3(a[1], a[2])], mul(c['floor'], k), (0, 0, 1))
            for s in (0, 1):
                A, Bp = a[s], b[s]; o = (a[1 - s][0] - A[0], a[1 - s][1] - A[1]); iw = B(A[0] + o[0], A[1] + o[1]); w = (iw[0] - B(*A)[0], iw[1] - B(*A)[1], 0); L_ = math.hypot(*o); e = (-o[0] / L_, -o[1] / L_)
                M.face([P3(A, a[2]), P3(Bp, b[2]), P3(Bp, top), P3(A, top)], mul(c['wall'], k * (1.0 if i % 2 else .95)), w)
                if dark: continue
                A2, B2 = (A[0] + e[0] * .35, A[1] + e[1] * .35), (Bp[0] + e[0] * .35, Bp[1] + e[1] * .35)   # coping and its outer face
                M.face([P3(A, top + .14), P3(Bp, top + .14), P3(B2, top + .14), P3(A2, top + .14)], c['cope'], (0, 0, 1)); M.face([P3(A, top), P3(Bp, top), P3(Bp, top + .14), P3(A, top + .14)], mul(c['cope'], .85), w); M.face([P3(A2, 0), P3(B2, 0), P3(B2, top + .14), P3(A2, top + .14)], mul(c['cope'], .85), (-w[0], -w[1], 0))
                am, bm_ = B(A[0] + e[0] * .18, A[1] + e[1] * .18), B(Bp[0] + e[0] * .18, Bp[1] + e[1] * .18)   # fence on the coping
                for z in (.65, 1.15): limb(M, (*am, z), (*bm_, z), .045, .045, c['rail'], 3)
                if i % 2 == 0: limb(M, (*am, top), (*am, 1.2), .06, .06, c['post'], 4)
            if dark: M.face([P3(a[0], -.2), P3(b[0], -.2), P3(b[1], -.2), P3(a[1], -.2)], mul(c['wall'], .3), (0, 0, -1))
        for q in t.get('cover', []):   # tunnel mouths: a beam under the edge of the deck and a fence along it, where the outline crosses the trench
            from shapely.geometry import LineString
            band = unary([Polygon([a[0], b[0], b[1], a[1]]).buffer(.01) for a, b in zip(fr, fr[1:])]).buffer(.35)
            for A, Bp in zip(q, q[1:] + q[:1]):
                g_ = LineString([A, Bp]).intersection(band)
                if g_.is_empty or g_.length < 2 * t['half'] * .8 or g_.geom_type != 'LineString': continue
                p0, p1 = B(*g_.coords[0]), B(*g_.coords[-1]); L_ = math.dist(p0, p1); an = math.atan2(p1[1] - p0[1], p1[0] - p0[0]); m = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
                box(M, *m, L_ / 2, .22, -.55, .28, c['portal'], an)
                for z in (.7, 1.2): limb(M, (*p0, z), (*p1, z), .045, .045, c['rail'], 3)
                for k in range(4): x, y = p0[0] + (p1[0] - p0[0]) * k / 3, p0[1] + (p1[1] - p0[1]) * k / 3; limb(M, (x, y, .2), (x, y, 1.25), .06, .06, c['post'], 4)
    if MODEL.get('trenches'): M.finish('R_trench', [MATS['MAT_building']], {'nm': ''}, CB, ao=False)
def unary(gs):
    from shapely.ops import unary_union
    return unary_union(gs)
trenches()

# ---------- ground layers (merged per material)
def flat_polys(name, polys, z, m, uvscale=8.0, c=CG, extrude=0.0, tint=None, edge=None):
    bm = bmesh.new(); uv = bm.loops.layers.uv.new('UVMap'); col = bm.loops.layers.color.new('Col'); EDGE = set()
    for p in opened(polys):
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
pad = 120; BX = [min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad]
hill_at(0, 0); HV = [v for q in HILLT for v in q]   # the ground reaches as far as the park's hill does
if HV: BX = [min(BX[0], min(v[0] for v in HV)), min(BX[1], min(v[1] for v in HV)), max(BX[2], max(v[0] for v in HV)), max(BX[3], max(v[1] for v in HV))]
flat_polys('G_base', [[(BX[0], BX[1]), (BX[2], BX[1]), (BX[2], BX[3]), (BX[0], BX[3])]], -0.05, MATS['ground'], 16)
def paved_part(ring, gd):
    """The paved part of a land (pack ground): within `near` metres of a mapped walkway, `square` of a mapped paved area,
    `canopy` of a canopy, `wall` of a building and `edge` of water, inside the land's OSM outline, with small slivers closed. Needs shapely."""
    from shapely.geometry import Polygon, LineString
    from shapely.ops import unary_union
    land = Polygon(ring).buffer(0); near = gd.get('near', 5); out = []
    box_ = land.buffer(30)
    for f in F:
        q = f['p']
        if f['k'] in ('F', 'ST') and len(q) > 1: g_ = LineString(q).buffer(near, 6)
        elif f['k'] == 'FA' and len(q) > 2: g_ = Polygon(q).buffer(0).buffer(gd.get('square', 1), 4)
        elif f['k'] == 'B' and len(q) > 2: g_ = Polygon(q).buffer(0).buffer(gd.get('wall', 3), 2)
        elif f['k'] == 'R' and len(q) > 3: g_ = Polygon(q).buffer(0).buffer(gd.get('canopy', 4), 3)
        elif f['k'] == 'W' and len(q) > 2: g_ = Polygon(q).buffer(0).buffer(gd.get('water', 0.8), 3)
        else: continue
        if g_.intersects(box_): out.append(g_)
    for pz in MODEL.get('plazas', []): out.append(Polygon(pz['pts']).buffer(0).buffer(1))
    for a in gd.get('extra', []): out.append(Polygon(a).buffer(0))   # paved areas the owner's photos show (estimated)
    if paved: land = land.difference(unary_union([Polygon(q).buffer(0) for q in paved]))   # already paved by a land drawn before
    c = gd.get('close', 3); g_ = unary_union(out).buffer(c, 4).buffer(-2 * c, 4).buffer(c, 4).intersection(land)
    return pieces(g_, gd.get('min', 40))

def lawn_part(rings, paved):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    # land outlines overlap a little, so all lawns are merged first (no two surfaces at the same height)
    U = lambda rs: unary_union([Polygon(q).buffer(0) for q in rs])
    return pieces(U(rings).difference(U(paved)), 0.5)

lawn = []; paved = []
def off_site(rings):
    """Paving without the building sites (lands with no `ground` rules beside lands that have them), so no two surfaces share a height."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    site = unary_union([Polygon(q['p']).buffer(0) for q in LANDS if lkey(q['n']) == 'construction'])
    return rings if site.is_empty or not any(Polygon(q).buffer(0).intersects(site) for q in rings) else pieces(unary_union([Polygon(q).buffer(0) for q in rings]).difference(site), 0.5)
for l in LANDS:
    k = lkey(l['n'])
    gd = (LP.get(k) or {}).get('ground')
    if gd:   # paving only near mapped walks, squares and buildings; the rest of the land's outline is lawn (illustrative)
        pv = off_site(paved_part(l['p'], gd))
        flat_polys('G_land_' + k, pv, 0.0, MATS['pave'], 8, tint=tuple(LP[k].get('groundTint', (1, 1, 1))))
        lawn.append(l['p']); paved += pv; continue
    flat_polys('G_land_' + k, [l['p']], 0.0, MATS['pave'], 8, tint=tuple((LP.get(k) or {}).get('groundTint', (1, 1, 1)))); paved += [l['p']] if k == 'construction' else []
for gp in MODEL.get('groundPaint', []):   # painted ground inside a mapped courtyard (OSM inner ring) with soft patches and a chequered disc; patterns illustrative
    from shapely.geometry import Polygon, Point
    from shapely import affinity
    fe = next(b for bs in FOOT.values() for b in bs if b.get('ref') == gp['ref']); hole = min((Polygon(q).buffer(0) for q in fe['holes']), key=lambda q: q.distance(Point(gp['near'])))
    flat_polys(gp['name'], pieces(hole, 1), 0.012, MATS['pave'], 8, tint=tuple(c * 1.0 for c in hexc(gp['color'])))
    pat = [affinity.rotate(affinity.scale(Point(q[0], q[1]).buffer(1, 5), q[2], q[3]), q[4]).intersection(hole) for q in gp.get('patches', [])]
    if pat: flat_polys(gp['name'] + '_patch', [r_ for q in pat for r_ in pieces(q, 1)], 0.022, MATS['pave'], 8, tint=hexc(gp['patchColor']))
    if gp.get('disc'):
        d = gp['disc']; x, y = d['at']; A_, B_ = [], []; rs = [d['r'] * k / d['rings'] for k in range(d['rings'] + 1)]
        for k in range(d['rings']):
            for i in range(d['n']):
                pt = lambda r, t: (x + r * math.cos(2 * math.pi * t / d['n']), y + r * math.sin(2 * math.pi * t / d['n']))
                (A_ if (i + k) % 2 else B_).append([pt(rs[k], i), pt(rs[k + 1], i), pt(rs[k + 1], i + .5), pt(rs[k + 1], i + 1), pt(rs[k], i + 1)] if rs[k] else [(x, y), pt(rs[1], i), pt(rs[1], i + .5), pt(rs[1], i + 1)])
        for nm_, qs_, c_ in (('_a', A_, d['colors'][0]), ('_b', B_, d['colors'][1])): flat_polys(gp['name'] + nm_, qs_, d.get('z', 0.095), MATS['pave'], 8, tint=hexc(c_))
pads = []
for f in F:   # paved ground under and just around a canopy whose pack style asks for it (illustrative)
    if f['k'] != 'R' or len(f['p']) < 4: continue
    pd = (palette(landkey(*f['p'][0]), f['n']).get('canopy') or {}).get('pad')
    if pd:
        from shapely.geometry import Polygon
        pads += pieces(Polygon(f['p']).buffer(0).buffer(pd, 4), 1)
if pads: flat_polys('G_landpad', pads, 0.005, MATS['pave'], 8)
if lawn: flat_polys('G_landlawn', lawn_part(lawn, paved), 0.0, MATS['grass'], 10, tint=tuple(MODEL.get('lawnTint', (0.95, 0.97, 0.92))))
GR = MODEL.get('greens', {})   # named planting (woods, meadow, dry savanna, sand) in its own tone, each a little lower than the next
gnames = sorted({f['n'] for f in F if f['k'] == 'G' and f['n']} & set(GR), key=lambda n: GR[n].get('order', 0))
flat_polys('G_grass', [f['p'] for f in F if f['k'] == 'G' and f['n'] not in gnames], 0.03, MATS['grass'], 10)
def green_polys(i, n):
    """The mapped outlines of one named planting; `cut` takes out the plantings above it and the water, so no two lie on top of each other."""
    own = [f['p'] for f in F if f['k'] == 'G' and f['n'] == n]
    if not GR[n].get('cut'): return own
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    top = [Polygon(f['p']).buffer(0) for f in F if len(f['p']) > 2 and (f['k'] == 'G' and f['n'] in gnames[i + 1:] or f['k'] == 'W')]
    return pieces(unary_union([Polygon(q).buffer(0) for q in own]).difference(unary_union(top)), 0.3, 0.3)
for i, n in enumerate(gnames): flat_polys('G_green_' + n, green_polys(i, n), 0.018 + 0.002 * i, MATS['pave' if GR[n].get('bare') else 'grass'], 10, tint=tuple(GR[n]['tint']))
def shrubs():
    """Low planting on the mapped beds of a kind (pack greens[kind].shrubs): round shrubs, leafy tufts and a few in flower on a loose
    grid. step: metres between them; colors, leaf, flowers: tones; share: how many are tufts and how many flower; clear: [x, y, r]
    spots left open. The beds are mapped; every plant on them is illustrative."""
    from shapely.geometry import Polygon, LineString, Point
    from shapely.ops import unary_union
    from shapely.prepared import prep
    M = Mesh()
    for n in gnames:
        sh = GR[n].get('shrubs')
        if not sh: continue
        bed = unary_union([Polygon(q).buffer(0) for q in green_polys(gnames.index(n), n)])
        off = [Polygon(f['p']).buffer(0.5) for f in F if f['k'] in ('W', 'K', 'B', 'FA', 'BR') and len(f['p']) > 2] + [LineString(f['p']).buffer(sh.get('walk', 2.2)) for f in F if f['k'] in ('F', 'ST') and len(f['p']) > 1] + [Point(q[:2]).buffer(q[2]) for q in sh.get('clear', [])]
        bed = bed.buffer(-sh.get('edge', 0.7)).difference(unary_union(off)); ok = prep(bed)
        if bed.is_empty: continue
        rr = random.Random(23); st = sh['step']; x0, y0, x1, y1 = bed.bounds; tuft, flower = sh.get('share', [.35, .2]); cs, lf, fl = ([hexc(c) for c in sh[k]] for k in ('colors', 'leaf', 'flowers')); j = 0; y = y0
        while y < y1:
            x = x0 + (st / 2 if j % 2 else 0)
            while x < x1:
                px, py = x + rr.uniform(-.35, .35) * st, y + rr.uniform(-.35, .35) * st; u, a, k = rr.random(), rr.uniform(0, 6.28), rr.uniform(.75, 1.25); x += st
                if not ok.contains(Point(px, py)): continue
                bx, by = B(px, py)
                if u < tuft:   # broad leaves standing up from one root
                    c = lf[int(rr.random() * len(lf))]
                    for i in range(4):
                        t = a + i * 1.5708; ca, sa = math.cos(t), math.sin(t); r_, z_, w = .62 * k, 1.25 * k, .2 * k
                        M.face([(bx, by, 0), (bx + ca * r_ * .55 - sa * w, by + sa * r_ * .55 + ca * w, z_ * .65), (bx + ca * r_, by + sa * r_, z_), (bx + ca * r_ * .55 + sa * w, by + sa * r_ * .55 - ca * w, z_ * .65)], mul(c, rr.uniform(.85, 1.15)), (-ca * .5, -sa * .5, 1))
                else:
                    r_ = .62 * k; c = mul(cs[int(rr.random() * len(cs))], rr.uniform(.9, 1.1)); clump(M, bx, by, 0, r_, c, 5, a)
                    if u > 1 - flower:
                        f_ = fl[int(rr.random() * len(fl))]
                        for i in range(3): t = a + i * 2.09; q = (bx + math.cos(t) * r_ * .55, by + math.sin(t) * r_ * .55, r_ * .98); M.face([(q[0] - .13, q[1] - .13, q[2]), (q[0] + .13, q[1] - .13, q[2]), (q[0] + .13, q[1] + .13, q[2] + .05), (q[0] - .13, q[1] + .13, q[2] + .05)], f_, (0, 0, 1))
            y += st * .87; j += 1
    if M.bm.faces: M.finish('R_shrubs', [MATS['MAT_building']], {'nm': ''}, CB, ao=False)
    else: M.bm.free()
shrubs()
flat_polys('G_water', [f['p'] for f in F if f['k'] == 'W'], 0.015, MATS['water'], 20)
# pack plazas: paved ground between mapped footways that OSM has no area for; corners are OSM footway nodes and building corners
DOCKCUT = None   # pack docks: walks and squares stop where a pier's own deck (drawn by the app) or a shelter's floor begins, and no walk runs past the pier over the water
if MODEL.get('docks'):
    from shapely.geometry import Polygon as P_, Point as Q_
    from shapely.ops import unary_union as uu_
    pr_ = []
    for ln_ in open(source(PARK, 'extra.txt'), encoding='utf-8').read().split('\n'):
        if not ln_.startswith('PR|'): continue
        q_ = []; x_ = y_ = 0
        for i_, c_ in enumerate(ln_.split('|')[-1].split()): a_, b_ = map(int, c_.split(',')); x_, y_ = (a_, b_) if not i_ else (x_ + a_, y_ + b_); q_.append((x_, y_))
        if len(q_) > 3: pr_.append(P_(q_).buffer(0))
    pr_ = uu_(pr_ + [P_(d).buffer(0) for d in MODEL['docks'].get('decks', [])]); wt_ = uu_([P_(f['p']).buffer(0) for f in F if f['k'] == 'W' and len(f['p']) > 2])
    fl_ = [P_(b['ring']).buffer(0) for b in json.load(open(fp, encoding='utf-8'))['buildings'] if {'shelter', 'tiki'} & set(SP.get(b.get('name') or '@%d,%d' % tuple(b['first']), {}))]
    DOCKCUT = uu_([pr_, pr_.buffer(4.5).intersection(wt_)] + fl_)
flat_polys('G_plaza', opened([f['p'] for f in F if f['k'] == 'FA'], DOCKCUT) + [[tuple(q) for q in pz['pts']] for pz in MODEL.get('plazas', [])], 0.05, MATS['pave'], 6)
if MODEL.get('playColor'): MATS['play'] = mat('playpack', None, (*[v for v in hexc(MODEL['playColor'])[:3]], 1))   # the pack's own colour for mapped play areas
flat_polys('G_play', [f['p'] for f in F if f['k'] == 'P'], 0.05, MATS['play'], 6)
# rocks: extruded with jittered tops
bm = bmesh.new(); uv = bm.loops.layers.uv.new('UVMap'); col = bm.loops.layers.color.new('Col')
def rock_parts():
    """OSM rock outlines, open where a mapped walk runs through them (pack rocks.gap metres wide)."""
    from shapely.geometry import Polygon, LineString
    from shapely.ops import unary_union
    walks = unary_union([LineString(f['p']).buffer(MODEL.get('rocks', {}).get('gap', 4.8) / 2, 3) for f in F if f['k'] in ('F', 'ST') and len(f['p']) > 1])
    for f in F:
        if f['k'] != 'K' or len(clean(f['p'])) < 3 or crag_of(f['p']): continue
        g_ = Polygon(f['p']).buffer(0)
        yield from ([clean(f['p'])] if not g_.intersects(walks) else pieces(g_.difference(walks), 3))
def crag_of(p):
    """The pack's own look for this rock (rocks.crags, found by a point inside its outline), else None."""
    return next((c for c in MODEL.get('rocks', {}).get('crags', []) if inside(*c['at'], p)), None)
def crags():
    """Rockwork on an OSM rock outline (pack rocks.crags): upright columns or worn boulders like `mountain`, open along the mapped walks
    (`gap` metres wide); `outline` (map points) = a hill that OpenStreetMap has no outline for: then its shape on the map is an estimate too; `arches` [x, y, reach, underside, top] are rocks lying over a walk that OSM maps as a tunnel; `falls` [x, y, width, way it faces] run down the rock face there."""
    from shapely.geometry import Polygon, LineString
    from shapely.ops import unary_union
    rk = MODEL.get('rocks', {}); M = Mesh(); lines = [LineString(f['p']) for f in F if f['k'] in ('F', 'ST') and len(f['p']) > 1]
    for f in F + [{'k': 'K', 'p': [tuple(q) for q in c['outline']], 'cr': c} for c in rk.get('crags', []) if c.get('outline')]:
        cr = f.get('cr') or (crag_of(f['p']) if f['k'] == 'K' and len(clean(f['p'])) > 2 else None)
        if not cr or (cr.get('outline') and 'cr' not in f): continue
        walks = unary_union([l.buffer(cr.get('gap', 3) / 2, 3) for l in lines] + ([CUT.buffer(.4)] if CUT is not None else []))
        for i, p in enumerate(pieces(Polygon(f['p']).buffer(0).difference(walks), 1.5)): mountain(M, ccw([B(*v) for v in clean(p)]), cr, 5 + i)
        for i, q in enumerate(cr.get('buttes', [])):   # tall upright rocks standing on the massif: x, y, half width, top
            butte(M, *B(q[0], q[1]), q[2], q[3], [hexc(c) for c in cr['rock']], hexc(cr['cap']) if cr.get('cap') else None, 40 + i, cr.get('sides', 9))
        for i, q in enumerate(cr.get('arches', [])): rock_mass(M, lambda a, r=q[2], i=i: r * (1 + .12 * math.cos(3 * a + i)), B(q[0], q[1]), q[3], q[3] + .5, q[4], .92, [hexc(c) for c in cr['rock']], hexc(cr.get('moss', '#7f9a57')), 60 + i, 11, 2)
    if any(c.get('falls') for c in rk.get('crags', [])):   # [x, y, width, way it faces]: from the top of the rock there down to the water
        from mathutils.bvhtree import BVHTree
        M.bm.verts.ensure_lookup_table(); tree = BVHTree.FromBMesh(M.bm)
        for w in [w for c in rk['crags'] for w in c.get('falls', [])]:
            x, y = B(w[0], w[1]); t = math.radians(w[3]); d = (-math.cos(t), math.sin(t)); hit = tree.ray_cast(Vector((x - d[0] * 4, y - d[1] * 4, .9)), Vector((*d, 0)), 9)[0]
            if hit is None: raise SystemExit(f'model.json rocks.crags: no rock behind the fall at {w[:2]}')
            top = tree.ray_cast(Vector((hit.x + d[0] * .5, hit.y + d[1] * .5, 30)), Vector((0, 0, -1)))[0]; waterfall(M, hit.x - d[0] * .12, hit.y - d[1] * .12, w[2], .05, top.z, w[3], hexc('#8fcbe0'), hexc('#e4f5fb'))
    CA = [(c, w) for c in rk.get('crags', []) for w in c.get('cascades', [])]
    if CA:   # {at, heading, w, end}: water that runs down the rock from a map point, always the lowest way within its heading (degrees, 0 = up the map, clockwise); w = width at the top and at the foot
        from mathutils.bvhtree import BVHTree
        M.bm.verts.ensure_lookup_table(); M.bm.faces.ensure_lookup_table(); tree = BVHTree.FromBMesh(M.bm); Fl = Mesh(); c0, c1 = hexc('#b4d6e2'), hexc('#f4fafc')
        zat = lambda x, y: (lambda q: q.z if q else None)(tree.ray_cast(Vector((x, y, 200)), Vector((0, 0, -1)))[0])
        for n, (c_, w) in enumerate(CA):
            x, y = B(*w['at']); h0 = math.radians(90 - w['heading']); h = h0; path = [(x, y)]; rr = random.Random(n + 3)
            for _ in range(int(w.get('max', 70))):
                best = None
                for k in range(-4, 5):
                    t = h * .6 + h0 * .4 + k * .2; z = zat(x + 1.6 * math.cos(t), y + 1.6 * math.sin(t))
                    q = (z if z is not None else -1) + abs(k) * .16
                    if best is None or q < best[0]: best = (q, t, z)
                h = best[1]; x += .9 * math.cos(h); y += .9 * math.sin(h); path.append((x, y))
                if best[2] is None:   # over the edge: the last bit falls straight down
                    path += [(x + .5 * math.cos(h), y + .5 * math.sin(h)), (x + .9 * math.cos(h), y + .9 * math.sin(h))]; break
            m = len(path); rows = []; top = 1e9
            for i, (x, y) in enumerate(path):
                a, b = path[max(0, i - 2)], path[min(m - 1, i + 2)]; L_ = math.dist(a, b) or 1; dx, dy = (b[0] - a[0]) / L_, (b[1] - a[1]) / L_; half = (w['w'][0] + (w['w'][1] - w['w'][0]) * i / (m - 1)) / 2 * (1 + .25 * math.sin(i * .7 + n)); row = []
                for s in (-1, -.4, .3, 1):
                    px, py = x - dy * half * s, y + dx * half * s; row.append((px + dx * .25, py + dy * .25, (zat(px, py) or 0) + .28))
                rows.append((row, dx, dy))
            for (u, dx, dy), (v, *_ ) in zip(rows, rows[1:]):
                for k in range(3): Fl.face([u[k], u[k + 1], v[k + 1], v[k]], mix(c0, c1, (.55, 1, .7)[k] * rr.uniform(.75, 1)), (dx, dy, .6))
        Fl.finish('R_falls', [MATS['MAT_building']], {'nm': ''}, CB, ao=False)
    if M.bm.faces: M.finish('R_crags', [MATS['MAT_building']], {'nm': ''}, CB, ao=False)
    else: M.bm.free()
crags()
for p in rock_parts():
    q = ccw([B(*v) for v in p]); h = 2 + R.random() * 2.5; RSTEP = MODEL.get('rocks', {}).get('step', 3)
    if RSTEP > 3:
        from shapely.geometry import Polygon
        q = ccw([tuple(v) for v in Polygon(q).simplify(.5).exterior.coords[:-1]])
    rc = (sum(v[0] for v in p) / len(p), sum(v[1] for v in p) / len(p))
    for rx, ry, rh in MODEL.get('rocks', {}).get('heights', []):
        if math.dist(rc, (rx, ry)) < 12: h = rh
    # boulder: edges split every rocks.step (3) metres, two rings that lean inwards with a little jitter
    pts = [(A[0] + (Bp[0] - A[0]) * k / n_, A[1] + (Bp[1] - A[1]) * k / n_) for A, Bp in zip(q, q[1:] + q[:1]) for n_ in [max(1, round(math.dist(A, Bp) / RSTEP))] for k in range(n_)]; n = len(pts)
    ins_ = min(0.9, 0.45 * area(q) / sum(math.dist(pts[i - 1], pts[i]) for i in range(n))); nor = []
    for i in range(n): a, b = pts[i - 1], pts[(i + 1) % n]; d = math.dist(a, b) or 1; nor.append((-(b[1] - a[1]) / d, (b[0] - a[0]) / d))
    lay = [[bm.verts.new((x + o[0] * ins_ * k * R.uniform(.6, 1.2), y + o[1] * ins_ * k * R.uniform(.6, 1.2), h * z * (R.uniform(.82, 1.1) if z else 1))) for (x, y), o in zip(pts, nor)] for k, z in ((0, 0), (.35, .5), (1, .95))]
    for lo_, up in zip(lay, lay[1:]):
        for i in range(n):
            for t in ((lo_[i], lo_[(i + 1) % n], up[i]), (lo_[(i + 1) % n], up[(i + 1) % n], up[i])): bm.faces.new(t)
    for t in tessellate_polygon([[Vector((v.co.x, v.co.y, 0)) for v in lay[-1]]]):
        try: fc = bm.faces.new([lay[-1][i] for i in t])
        except ValueError: continue
        fc.normal_update()
        if fc.normal.z < 0: fc.normal_flip()
for fc in bm.faces:
    for lp in fc.loops:
        lp[uv].uv = ((lp.vert.co.x + lp.vert.co.z) / 6, (lp.vert.co.y + lp.vert.co.z) / 6); k = 0.6 + 0.4 * min(1, lp.vert.co.z / 3); lp[col] = (k, k, k, 1)
me = bpy.data.meshes.new('G_rock'); bm.to_mesh(me); bm.free(); me.materials.append(MATS['rock'])
ob = bpy.data.objects.new('G_rock', me); CG.objects.link(ob); ob['layer'] = 'rock'
def own_walks():
    """Mapped areas that are the walkway themselves (pack greens[kind].walk): no path ribbon is drawn over them or over a stream through them."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    g = [Polygon(f['p']).buffer(0) for f in F if f['k'] == 'G' and f['n'] in gnames and GR[f['n']].get('walk')]
    return unary_union(g).buffer(1.3).buffer(-1.0) if g else None
OWNWALK = own_walks()
def centre_pt(q):
    from shapely.geometry import Polygon
    return Polygon(q).buffer(0).centroid
# bridges: deck with a darker fascia edge
def over_trench(p):
    from shapely.geometry import Polygon
    return any(Polygon(c).buffer(0).intersection(Polygon(p).buffer(0)).area > .5 * abs(ring_area(p + p[:1])) for t in MODEL.get('trenches', []) for c in t.get('cover', []))
BRS = [f['p'] for f in F if f['k'] == 'BR' and not over_trench(f['p'])]
for wood in (False, True):   # a footbridge inside such a walk area is timber (its `bridge` tone)
    g_ = [q for q in BRS if (OWNWALK is not None and OWNWALK.buffer(1).contains(centre_pt(q))) == wood]
    if g_: flat_polys('G_bridge' + '_wood' * wood, g_, 0.07 if wood else 0.055, MATS['bridge'], 6, tint=tuple(next((g['bridge'] for g in GR.values() if isinstance(g, dict) and g.get('bridge')), (.72, .55, .38))) if wood else None)   # level with the walks, so the path and the route run over it
def bridge_edges():
    """A low kerb along the sides of each bridge deck that look onto water, away from the walks that cross it."""
    from shapely.geometry import Polygon, LineString, Point
    from shapely.ops import unary_union
    if not BRS: return
    water = unary_union([Polygon(f['p']).buffer(0) for f in F if f['k'] == 'W' and len(f['p']) > 2]); decks = unary_union([Polygon(q).buffer(0) for q in BRS]); walks = unary_union([LineString(f['p']) for f in F if f['k'] in ('F', 'ST') and len(f['p']) > 1]).buffer(2.6); M = Mesh(); c = (0.72, 0.7, 0.68)
    for q in BRS:
        q = ccw(clean(q))
        for A, Bp in zip(q, q[1:] + q[:1]):
            L = math.dist(A, Bp)
            if L < 1.5: continue
            u = ((Bp[0] - A[0]) / L, (Bp[1] - A[1]) / L); o = (u[1], -u[0])
            side = LineString([(v[0] + o[0] * .5, v[1] + o[1] * .5) for v in (A, Bp)]).intersection(water).difference(decks).difference(walks)
            for g in getattr(side, 'geoms', [side]):
                if g.length < 1.5: continue
                a, b = g.coords[0], g.coords[-1]; x, y = B((a[0] + b[0]) / 2 - o[0] * .65, (a[1] + b[1]) / 2 - o[1] * .65); box(M, x, y, g.length / 2, .15, -.02, .4, c, math.atan2(-u[1], u[0]))
    if M.bm.faces: M.finish('R_bridge', [MATS['MAT_building']], {'nm': ''}, CB, ao=False)
    else: M.bm.free()
bridge_edges()
if MODEL.get('trenches'): flat_polys('G_bridge_flush', opened([f['p'] for f in F if f['k'] == 'BR' and over_trench(f['p'])]), -0.35, MATS['bridge'], 6, extrude=0.45, edge=(0.72, 0.7, 0.68))   # the ground is open under it, so its deck is level with the walk

# ---------- paths: bordered ribbons with round joins (OSM footway centre lines, width estimated)
PW = MODEL.get('paths', {})
def affinity_b(g_):
    """A map-frame shape in Blender's frame."""
    from shapely.ops import transform
    return transform(lambda x, y: tuple(zip(*(B(a, b) for a, b in zip(x, y)))), g_)
def path_net(lines, w, edge, z, name, m, core=None, border=None):
    bm = bmesh.new(); uv = bm.loops.layers.uv.new('UVMap'); col = bm.loops.layers.color.new('Col')
    core = hexc(core or PW.get('core', '#f1ebdf')); bord = hexc(border or PW.get('border', '#d8cfbe'))
    # the pave texture is cream; colours here tint it toward the path tones
    # base: the path tile's own colour
    base = hexc('#f4f1ea'); kc = tuple(min(1.0, core[i] / base[i]) for i in range(3)); kb = tuple(min(1.0, bord[i] / base[i]) for i in range(3))
    from shapely.geometry import LineString
    from shapely.ops import unary_union
    FC = {}; qs = []
    for p in lines:
        p = clean_line(p, 0.2)
        if len(p) >= 2: qs.append(LineString([B(*v) for v in p]))
    # one merged outline per layer: clean junctions and far fewer triangles than a strip per walk
    for hw, zz, k in ((w / 2 + edge, z, kb), (w / 2, z + 0.02, kc)):
        net = unary_union([q.buffer(hw, 3) for q in qs])
        if PW.get('tol'): net = net.simplify(PW['tol'])   # metres the drawn edge may cut a bend, for a big park
        if CUT is not None: net = net.difference(affinity_b(CUT))
        if DOCKCUT is not None: net = net.difference(affinity_b(DOCKCUT))
        if name == 'G_paths' and OWNWALK is not None: net = net.difference(affinity_b(OWNWALK))
        for ring in pieces(net, 0.5):
            try: FC[bm.faces.new([bm.verts.new((x, y, zz)) for x, y in ccw(ring)])] = k
            except ValueError: pass
    for fc in bm.faces:
        k = FC.get(fc, (1, 1, 1))
        for lp in fc.loops: lp[uv].uv = (lp.vert.co.x / 6, lp.vert.co.y / 6); lp[col] = (k[0], k[1], k[2], 1)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(m)
    ob = bpy.data.objects.new(name, me); CG.objects.link(ob); ob['layer'] = name; return ob
path_net([f['p'] for f in F if f['k'] in ('F', 'ST') and f['ly'] != '1'], PW.get('width', 3.6), PW.get('edge', 0.45), 0.06, 'G_paths', MATS['path'])
if OWNWALK is not None:   # inside the area a lighter band shows where the mapped walk runs
    from shapely.geometry import LineString as LS_
    ow = next(g['walk'] for g in GR.values() if isinstance(g, dict) and g.get('walk')); ins = [LS_(f['p']).intersection(OWNWALK.buffer(-.2)) for f in F if f['k'] in ('F', 'ST') and len(f['p']) > 1]
    path_net([list(l.coords) for g in ins for l in getattr(g, 'geoms', [g]) if l.geom_type == 'LineString' and l.length > .5], ow['width'], ow.get('edge', .3), 0.045, 'G_paths_own', MATS['path'], ow['core'], ow['border'])

# vehicle tracks and rails from the pack's extra.txt (DR unpaved ride road, RL railway): centre lines are OSM, widths estimated
LN = {'DR': [], 'RL': []}; TK = MODEL.get('tracks', {})
if TK:
    for ln_ in open(source(PARK, 'extra.txt'), encoding='utf-8').read().split('\n'):
        q_ = ln_.split('|')
        if q_[0] in LN and not (q_[0] == 'RL' and TK['rail'].get('names') is not None and q_[1] not in TK['rail']['names']):
            v_ = [tuple(map(int, c.split(','))) for c in q_[-1].split()]; o_ = [v_[0]]
            for d_ in v_[1:]: o_.append((o_[-1][0] + d_[0], o_[-1][1] + d_[1]))
            LN[q_[0]].append(o_)
if LN['DR']: d_ = TK['road']; path_net([smooth(p) for p in LN['DR']], d_['width'], d_.get('edge', .5), 0.045, 'G_track_road', MATS['path'], d_['core'], d_['border'])
if LN['RL']:
    d_ = TK['rail']; RLS = [smooth(p) for p in LN['RL']]
    if d_.get('tol'):   # metres the drawn rails may cut a bend, for long lines
        from shapely.geometry import LineString
        RLS = [list(LineString(p).simplify(d_['tol']).coords) for p in RLS]
    if d_.get('skip'):   # [x, y, metres]: where an embankment (beams) carries the rails instead
        from shapely.geometry import LineString, Point
        k_ = Point(*d_['skip'][:2]).buffer(d_['skip'][2], 24); RLS = [list(g.coords) for p in RLS for c in [LineString(p).difference(k_)] for g in getattr(c, 'geoms', [c]) if not g.is_empty and g.length > .5]
    path_net(RLS, d_['width'], .3, 0.05, 'G_track_bed', MATS['path'], d_['core'], d_['border'])
    M = Mesh(); rc_ = hexc(d_.get('steel', '#6d6f73')); tc_ = hexc(d_.get('tie', '#6a5140')); g_ = d_.get('gauge', 1.0) / 2 + .06; ts_ = d_.get('tieGap', 1.6)
    for p in RLS:
        q = [B(*v) for v in p]; acc = 0
        for a, b in zip(q, q[1:]):
            L_ = math.dist(a, b)
            if L_ < .05: continue
            u = ((b[0] - a[0]) / L_, (b[1] - a[1]) / L_); nn = (-u[1], u[0])
            for s_ in (-g_, g_): M.face([(a[0] + nn[0] * (s_ + w), a[1] + nn[1] * (s_ + w), .2) for w in (-.09, .09)] + [(b[0] + nn[0] * (s_ + w), b[1] + nn[1] * (s_ + w), .2) for w in (.09, -.09)], rc_, (0, 0, 1))
            t = (-acc) % ts_
            while t < L_:
                m = (a[0] + u[0] * t, a[1] + u[1] * t); M.face([(m[0] + nn[0] * w - u[0] * e, m[1] + nn[1] * w - u[1] * e, .14) for w, e in ((-g_ * 1.8, .14), (g_ * 1.8, .14), (g_ * 1.8, -.14), (-g_ * 1.8, -.14))], tc_, (0, 0, 1)); t += ts_
            acc += L_
    M.finish('R_rails', [MATS['MAT_building']], {'nm': ''}, CB, ao=False)

for i, b in enumerate(MODEL['beams'] if isinstance(MODEL.get('beams'), list) else [MODEL['beams']] if MODEL.get('beams') else []): beams(b, str(i or ''))
CW_ = source(PARK, 'movers.json')
if os.path.exists(CW_):
    CW_ = json.load(open(CW_, encoding='utf-8'))
    if CW_.get('cables'): cables(CW_)

# ---------- ride canopies (OSM building=roof) and the carousel dome
for f in F:
    if f['k'] != 'R' or len(f['p']) < 3: continue
    p = ccw([B(*v) for v in clean(f['p'])]); n = len(p)
    if n < 3: continue
    cx = sum(v[0] for v in p) / n; cy = sum(v[1] for v in p) / n
    L = landkey(*f['p'][0]); pal = palette(L, f['n']); tc = hexc(pal['trim']); wc = hexc(pal['wall']); rc = hexc(pal['roof'])
    rd = SP.get(f['n'], {}).get('ribDomes')
    if rd:
        # ribbed glass domes over the ride outline's lobes (pack special ribDomes: x, y, radius, height, ribs; estimated)
        sp_ = SP[f['n']]; M = Mesh()
        for d in rd:
            x, y = B(d[0], d[1]); rib_dome(M, x, y, d[2], d[3], hexc(sp_.get('glass', '#5a7fd0')), hexc(sp_.get('rib', '#c9a24a')), hexc(sp_.get('base', '#f1ece2')), ribs=d[4] if len(d) > 4 else 16)
        M.finish('R_carousel', [MATS['MAT_dome'], MATS['MAT_building']], {'nm': f['n']}, CB, ao=False)
        continue
    so = SP.get(skey(f), {})
    if so.get('canopy'): pal = dict(pal, canopy=so['canopy'])
    if so.get('rock') or so.get('mountain'):
        M = Mesh(); (cliff(M, p, so, pal['rockwork']) if so.get('mountain') else rock_roof(M, p, so['rock'], pal['rockwork'], len(f['p']))); M.finish('R_rock', [MATS['MAT_building']], {'nm': f['n']}, CB, ao=False); continue
    if (pal.get('canopy') or {}).get('tol'):   # metres the roof's edge may cut a bend, for long winding roofs
        from shapely.geometry import Polygon
        g_ = Polygon(p).simplify(pal['canopy']['tol']); p = ccw([tuple(q) for q in g_.exterior.coords[:-1]]) if g_.geom_type == 'Polygon' and len(g_.exterior.coords) > 4 else p; n = len(p)
    M = Mesh(); cn = pal.get('canopy') or {}; zc = cn.get('h', 6.0); fas = hexc(cn['trim']) if 'trim' in cn else tc
    if cn.get('over'):   # a roof that follows the ride below it: `clear` metres over its track (park.json coasters), bent down by `droop` at the edge
        T_ = track_points(cn['over'], 3.0)
        def over(x, y):
            w_ = [(1 / (4 + (x - q[0]) ** 2 + (y - q[1]) ** 2) ** 1.5, q[2]) for q in T_]; e_ = min(seg_dist((x, y), p[i - 1], p[i]) for i in range(n)); tz = sum(a * b for a, b in w_) / sum(a for a, _ in w_)
            return max(zc, tz + cn.get('clear', 4.5) - cn.get('droop', 1.5) * max(0, 1 - e_ / 4) ** 2)
        vs_, tr_, ed_ = surface(p, over, cn.get('step', 5)); top = soft(hexc(cn.get('roof', '#dfe6ea')), .84); fas = hexc(cn.get('trim', '#ffffff'))
        for f_ in tr_:
            t_ = [vs_[i] for i in f_]; u_ = [[t_[k][i] - t_[0][i] for i in range(3)] for k in (1, 2)]; nx, ny = u_[0][1] * u_[1][2] - u_[0][2] * u_[1][1], u_[0][2] * u_[1][0] - u_[0][0] * u_[1][2]; k_ = 1 + max(-.09, min(.09, (nx * .6 + ny * .8) / (abs(area([q[:2] for q in t_])) * 2 + .01) * .5))
            M.face(t_, mul(top, k_), (0, 0, 1)); M.face([(q[0], q[1], q[2] - .45) for q in t_], mul(top, .8), (0, 0, -1))
        for i, a_ in enumerate(ed_):
            A, Bp = vs_[a_], vs_[ed_[(i + 1) % len(ed_)]]; M.face([(A[0], A[1], A[2] - .45), (Bp[0], Bp[1], Bp[2] - .45), Bp, A], fas, (Bp[1] - A[1], A[0] - Bp[0], 0))
        got = []   # posts just inside the edge, clear of the track and the walks
        for i in range(n):
            A, Bp = p[i], p[(i + 1) % n]; L_ = math.dist(A, Bp)
            for k in range(int(L_ // 3) + 1):
                t = min(L_, k * 3 + 1) / (L_ or 1); x, y = A[0] + (Bp[0] - A[0]) * t - (Bp[1] - A[1]) / (L_ or 1) * 1.4, A[1] + (Bp[1] - A[1]) * t + (Bp[0] - A[0]) / (L_ or 1) * 1.4
                if inside(x, y, p) and all(math.dist((x, y), q) > cn.get('gap', 14) for q in got) and min(math.dist((x, y), q[:2]) for q in T_) > 3: got.append((x, y))
        for x, y in off_walk(got, p): box(M, x, y, cn.get('postW', .5) / 2, cn.get('postW', .5) / 2, 0, over(x, y) - .9, hexc(cn.get('post', '#cfd8dd')))
        M.finish(f"R_{f['n'] or 'canopy'}", [MATS['MAT_building']], {'nm': f['n']}, CB); continue
    # canopy: 0.4 m deck with a trim fascia; pack canopy can colour it, raise its middle (rise) and add corner pillars
    for i in range(n):
        wall(M, p[i], p[(i + 1) % n], zc - 0.4, zc, [], [(zc - 0.4, zc, fas)])
    top = hexc(cn['roof']) if 'roof' in cn else mix(hexc('#f4f1ea'), rc, 0.15); top = soft(top, .84); k_ = 0.42; rise = cn.get('rise', 0)
    if rise:
        inn = [(cx + (x - cx) * k_, cy + (y - cy) * k_) for x, y in p]
        for i in range(n):
            j = (i + 1) % n; M.face([(*p[i], zc), (*p[j], zc), (*inn[j], zc + rise), (*inn[i], zc + rise)], mul(top, (1.0, 0.93, 0.97)[i % 3]), (0, 0, 1))
        M.face([(x, y, zc + rise) for x, y in inn], mul(top, 1.05), (0, 0, 1))
    else: M.face([(x, y, zc) for x, y in p], top, (0, 0, 1))
    M.face([(x, y, zc - 0.4) for x, y in p], mul(top, 0.82), (0, 0, -1))
    pil = cn.get('pillars')
    if pil:   # square pillars with a lattice panel and a round lamp, where the outline turns (from the owner's photos; spots estimated)
        last = None
        for i in range(n):
            a0, a1, a2 = p[i - 1], p[i], p[(i + 1) % n]
            if min(math.dist(a0, a1), math.dist(a1, a2)) < 3 or (last and math.dist(last, a1) < pil.get('gap', 9)): continue
            last = a1; x, y = a1; w_ = pil.get('w', 0.7); ang = math.atan2(a2[1] - a1[1], a2[0] - a1[0]); ht = zc + pil.get('above', 1.6)
            box(M, x, y, w_ + 0.15, w_ + 0.15, 0, 0.9, hexc(pil.get('base', '#b9b2a4')), ang)
            box(M, x, y, w_, w_, 0.9, ht, hexc(pil['color']), ang); box(M, x, y, w_ + 0.2, w_ + 0.2, ht, ht + 0.25, mul(hexc(pil['color']), 0.85), ang)
            pc = hexc(pil.get('panel', '#e08a3c')); dk = mul(hexc(pil['color']), 0.7); ca, sa = math.cos(ang), math.sin(ang)
            for q_ in range(4):
                fx, fy = ((ca, sa), (-sa, ca), (-ca, -sa), (sa, -ca))[q_]; tx, ty = -fy, fx; e_ = w_ + 0.03; hw_ = w_ * 0.62
                Q = lambda u, z, e=0.0: (x + fx * (e_ + e) + tx * u, y + fy * (e_ + e) + ty * u, z)
                M.face([Q(-hw_, 1.3), Q(hw_, 1.3), Q(hw_, ht - 0.4), Q(-hw_, ht - 0.4)], pc, (fx, fy, 0))
                m_ = max(2, round((ht - 1.7) / (2 * hw_)))
                for t in range(m_):
                    z0_ = 1.3 + (ht - 1.7) * t / m_; z1_ = 1.3 + (ht - 1.7) * (t + 1) / m_; b_ = 0.09
                    M.face([Q(-hw_, z0_, .02), Q(-hw_, z0_ + 2 * b_, .02), Q(hw_, z1_, .02), Q(hw_, z1_ - 2 * b_, .02)], dk, (fx, fy, 0))
                    M.face([Q(hw_, z0_, .02), Q(hw_, z0_ + 2 * b_, .02), Q(-hw_, z1_, .02), Q(-hw_, z1_ - 2 * b_, .02)], dk, (fx, fy, 0))
            bush(M, x, y, ht + 0.25, 0.38, hexc(pil.get('lamp', '#fff3d6')), seg=6, rings=4)
    # slim posts on a regular 6 m grid inside the canopy (layout illustrative)
    xs2 = [v[0] for v in p]; ys2 = [v[1] for v in p]; posts = []
    gx = min(xs2) + 1.5
    while gx < max(xs2):
        gy = min(ys2) + 1.5
        while gy < max(ys2):
            if inside(gx, gy, p) and min(seg_dist((gx, gy), p[i], p[(i + 1) % n]) for i in range(n)) > 0.8: posts.append((gx, gy))
            gy += 6.0
        gx += 6.0
    if cn.get('rows'):   # a long narrow canopy: posts along both long sides, rows = metres between them
        from shapely.geometry import Polygon, Point
        g_ = Polygon(p).buffer(0); r_ = list(g_.minimum_rotated_rectangle.exterior.coords)[:4]; k_ = 0 if math.dist(r_[0], r_[1]) >= math.dist(r_[1], r_[2]) else 1; r_ = r_[k_:] + r_[:k_]
        L_, W_ = math.dist(r_[0], r_[1]), math.dist(r_[1], r_[2]); m_ = max(1, round((L_ - 1.6) / cn['rows'])); e_ = min(.8, W_ / 4); P_ = lambda u, v: (r_[0][0] + (r_[1][0] - r_[0][0]) * u / L_ + (r_[3][0] - r_[0][0]) * v / W_, r_[0][1] + (r_[1][1] - r_[0][1]) * u / L_ + (r_[3][1] - r_[0][1]) * v / W_)
        posts = [q for i in range(m_ + 1) for v in (e_, W_ - e_) for q in [P_(.8 + (L_ - 1.6) * i / m_, v)] if g_.contains(Point(q))]
    if len(posts) < 4 and abs(area(p)) > 12 and not cn.get('rows') and not pil:   # a canopy too small for the grid stands on posts near its corners, not on one in the middle
        from shapely.geometry import Polygon, Point
        g_ = Polygon(p).buffer(0); r_ = list(g_.minimum_rotated_rectangle.exterior.coords)[:4]; mx_, my_ = sum(q[0] for q in r_) / 4, sum(q[1] for q in r_) / 4; got = []
        for x, y in r_:
            d_ = math.dist((x, y), (mx_, my_)); f_ = next((f_ for f_ in range(9, 40, 3) if g_.buffer(-.3).contains(Point(x + (mx_ - x) * f_ / 10 / d_, y + (my_ - y) * f_ / 10 / d_)) and f_ / 10 < d_ * .7), None)
            if f_: got.append((x + (mx_ - x) * f_ / 10 / d_, y + (my_ - y) * f_ / 10 / d_))
        if len(got) > 2: posts = got
    if not posts: posts = [(cx, cy)]
    if not pil: posts = off_walk(posts, p)
    for (x, y) in posts:
        s = cn.get('postW', 0.24) / 2; sq = [(x - s, y - s), (x + s, y - s), (x + s, y + s), (x - s, y + s)]
        for i in range(4): wall(M, sq[i], sq[(i + 1) % 4], 0, zc - 0.4, [], [(0, zc - 0.4, hexc(cn.get('post', '#8d9096')))])
    M.finish(f"R_{f['n'] or 'canopy'}", [MATS['MAT_building']], {'nm': f['n']}, CB)

# ---------- tall figures at surveyed artwork points (pack statues)
for i, st_ in enumerate(MODEL.get('statues', {}).get('list', [])):
    M = Mesh(); x, y = B(*st_['at']); fx, fy = B(*st_['faces']); d_ = math.dist((fx, fy), (x, y))
    giant(M, x, y, st_.get('rock', 4), st_.get('base', 2.5), st_['h'], st_['kind'], st_['colors'], ((fx - x) / d_, (fy - y) / d_))
    M.finish(f'R_statue{i}', [MATS['MAT_building']], {'nm': ''}, CB)

# ---------- room for the trees: how wide a crown can grow at each mapped tree before it runs into a building, a canopy or a set piece
def tree_room():
    """[x, y, room in decimetres, ...] for trees with less than 5 m of room (0: the spot itself is built over); the app draws those crowns
    narrower, or leaves the tree out. The spots stay as they are on the map."""
    from mathutils.bvhtree import BVHTree
    from shapely.geometry import Point
    vs, fs = [], []
    for o in CB.objects:
        if o.name.startswith(('R_cable', 'R_rails', 'R_trench', 'R_bridge', 'R_shrubs')): continue
        b0 = len(vs); vs += [v.co[:] for v in o.data.vertices]; fs += [[b0 + i for i in q.vertices] for q in o.data.polygons]
    tree = BVHTree.FromPolygons(vs, fs); out = []
    for k, n, x, y in PTS:
        if k not in 'tyz' or not k: continue
        q = B(x, y); r = min((tree.find_nearest((*q, z), 5.0)[3] or 5.0) for z in (2.2, 4.4, 6.4))
        if r > .3 and tree.ray_cast((*q, .3), (0, 0, 1), 9)[3] is not None: r = 0.0   # under a roof
        if len(DOORS['tree'].query(Point(q), predicate='within')): r = 0.0
        if r < 4.9: out += [x, y, round(r * 10)]
    return out
if not DOORS['walk']: walk_setup()
ROOM = tree_room()

# ---------- prototypes the app instances: tree and lamp
bm = bmesh.new(); col = bm.loops.layers.color.new('Col')
r = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.28, radius2=0.18, depth=3.2)
for v in r['verts']: v.co.z += 1.6
wood = set(bm.faces)
for (dx, dy, dz, rr) in [(0, 0, 4.4, 1.9), (0.9, 0.5, 3.8, 1.4), (-0.8, -0.6, 3.9, 1.5), (0.2, -0.9, 5.2, 1.3), (-0.4, 0.8, 5.0, 1.2)]:
    r = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rr)
    for v in r['verts']: v.co.x += dx; v.co.y += dy; v.co.z += dz; v.co.x += R.uniform(-.08, .08); v.co.z += R.uniform(-.08, .08)
for i, fc in enumerate(bm.faces):
    fc.material_index = 0 if fc in wood else 1; fc.smooth = fc not in wood
    for lp in fc.loops:
        if fc in wood: lp[col] = (1, 1, 1, 1)
        else:
            z = lp.vert.co.z; k = 0.55 + 0.45 * min(1, max(0, (z - 2.6) / 3.6)); g = R.uniform(-0.04, 0.04)
            lp[col] = (0.33 * k + g, 0.58 * k + g, 0.25 * k, 1)
me = bpy.data.meshes.new('P_tree'); bm.to_mesh(me); bm.free()
for m in (MATS['trunk'], MATS['leaf']): me.materials.append(m)
ob = bpy.data.objects.new('P_tree', me); CP.objects.link(ob); ob['proto'] = 1; ob['room'] = ROOM

def tree_shape(name, trunk, parts):
    """Another tree shape for the app (pack lands.<land>.trees picks shares): trunk (radius, height, tint) and parts,
    cones ('cone', x, y, z0, z1, radius) or lumps ('ball', x, y, z, radius, height), each with a leaf colour."""
    bm = bmesh.new(); col = bm.loops.layers.color.new('Col'); rr = random.Random(len(name)); tone = {}
    r = bmesh.ops.create_cone(bm, cap_ends=True, segments=5, radius1=trunk[0], radius2=trunk[0] * 0.55, depth=trunk[1])
    for v in r['verts']: v.co.z += trunk[1] / 2
    wood = set(bm.faces)   # by face, not by position: new faces can take slots freed by the ones before
    for q in parts:
        before = set(bm.faces)
        if q[0] in ('cone', 'frond'):   # frond: the same with fewer sides, for palms
            _, x, y, z0, z1, rad, c = q; k = 9 if q[0] == 'cone' else 4; tip = bm.verts.new((x, y, z1)); low = bm.verts.new((x, y, z0 + (z1 - z0) * 0.12)); a0 = rr.random()
            rim = [bm.verts.new((x + rad * (1 if i % 2 else 0.82) * math.cos(2 * math.pi * i / (2 * k) + a0), y + rad * (1 if i % 2 else 0.82) * math.sin(2 * math.pi * i / (2 * k) + a0), z0 + (0 if i % 2 else 0.16))) for i in range(2 * k)]
            for i in range(2 * k): bm.faces.new((rim[i], rim[(i + 1) % (2 * k)], tip)); bm.faces.new((rim[(i + 1) % (2 * k)], rim[i], low))
        else:
            _, x, y, z, rad, hh, c = q
            r = bmesh.ops.create_icosphere(bm, subdivisions=1 if q[0] == 'lump' else 2, radius=1)
            for v in r['verts']: j = 1 + rr.uniform(-.09, .09); v.co.x = x + v.co.x * rad * j; v.co.y = y + v.co.y * rad * j; v.co.z = z + v.co.z * hh * j
        bm.faces.ensure_lookup_table()
        for f in bm.faces:
            if f not in before: tone[f] = (hexc(c), min(v.co.z for v in f.verts))
    top = max(v.co.z for v in bm.verts)
    for i, fc in enumerate(bm.faces):
        fc.material_index = 0 if fc in wood else 1; fc.smooth = fc not in wood
        for lp in fc.loops:
            if fc in wood: lp[col] = (*trunk[2], 1)
            else: k = 0.6 + 0.5 * lp.vert.co.z / top + rr.uniform(-.03, .03); c = tone[fc][0]; lp[col] = (min(1, c[0] * k), min(1, c[1] * k), min(1, c[2] * k), 1)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in (MATS['trunk'], MATS['leaf']): me.materials.append(m)
    ob = bpy.data.objects.new(name, me); CP.objects.link(ob); ob['proto'] = 1
tree_shape('P_tree_conifer', (0.24, 2.2, (1, 1, 1)), [('cone', 0, 0, 1.2, 4.0, 1.75, '#3f6b45'), ('cone', 0, 0, 2.7, 5.4, 1.4, '#41704a'), ('cone', 0, 0, 4.1, 6.7, 1.0, '#467650'), ('cone', 0, 0, 5.3, 8.0, 0.62, '#4c7d55')])
tree_shape('P_tree_slim', (0.15, 4.6, (1, 1, 1)), [('ball', 0.1, 0, 4.3, 0.95, 1.7, '#7f9f55'), ('ball', -0.35, 0.3, 5.6, 0.75, 1.35, '#8aa95e'), ('ball', 0.3, -0.3, 6.3, 0.55, 1.1, '#93b266')])
tree_shape('P_tree_round', (0.2, 2.8, (1, 1, 1)), [('ball', 0, 0, 4.1, 1.75, 1.65, '#5d9146'), ('ball', 0.25, 0.2, 5.0, 1.15, 1.0, '#689d4d')])
SHAPES = {k for v in LP.values() for k in (v.get('trees') or {})} | set(MODEL.get('woods', {}).get('mix', {}))   # shapes only some parks use
if 'acacia' in SHAPES: tree_shape('P_tree_acacia', (0.22, 4.4, (1, 1, 1)), [('ball', 0, 0, 5.0, 2.7, .62, '#8a9a4a'), ('ball', 1.3, .7, 4.5, 1.5, .5, '#7f9145'), ('ball', -1.2, -.6, 4.6, 1.4, .5, '#93a352')])
if 'palm' in SHAPES: tree_shape('P_tree_palm', (0.16, 5.2, (1, 1, 1)), [('frond', .55 * math.cos(i * 1.0472), .55 * math.sin(i * 1.0472), 4.7 - .25 * (i % 2), 5.5, 1.35, ('#5f8f3f', '#6d9d49')[i % 2]) for i in range(6)])
if 'tallpalm' in SHAPES: tree_shape('P_tree_tallpalm', (0.15, 10.6, (1, 1, 1)), [('frond', .6 * math.cos(i * 1.0472), .6 * math.sin(i * 1.0472), 9.8 - .3 * (i % 2), 11, 1.5, ('#5f8f3f', '#6d9d49')[i % 2]) for i in range(6)])
if 'wood' in SHAPES: tree_shape('P_tree_wood', (0.24, 2.6, (1, 1, 1)), [('lump', 0, 0, 4.1, 2.5, 2.0, '#4c7a38'), ('lump', 1.2, .8, 3.5, 1.6, 1.3, '#567f3c'), ('lump', -1.1, -.7, 4.9, 1.5, 1.2, '#5f8c44')])
if 'pine' in SHAPES: tree_shape('P_tree_pine', (0.2, 5.4, (1, 1, 1)), [('lump', 0, 0, 5.9, 1.5, 1.2, '#42683a'), ('lump', .5, .3, 7.0, 1.0, .9, '#4d7541')])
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

# ---------- windows and doors cut by something in front of them
def drop_cut():
    """A window or door painted on a wall that a set piece, a wing or a roof covers in part would look cut in half: it is left out, and so
    is one that is covered whole. Rays run straight out of the wall. Something right against it (0.35 m) covers it, and so does the
    inside of a block that stands in front of the wall; posts, porches, awnings and the next building do not."""
    from mathutils import Matrix, Vector
    from mathutils.bvhtree import BVHTree
    V, T, wins = [], [], []
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or ob.get('proto') or ob.name.startswith(('G_', 'P_', 'R_shrubs', 'R_cable')): continue
        me = ob.data; m = ob.matrix_world; k0 = len(V); V += [m @ v.co for v in me.vertices]; win = [i for i, q in enumerate(me.materials) if q and q.name == 'MAT_window']
        own = 'slantHall' in SP.get(ob.get('nm') or '-', {})   # its windows are drawn to stand behind the frames
        for p in me.polygons:
            if p.material_index in win:
                if abs(p.normal.z) < .3 and not own: wins.append((ob, p.index, [m @ me.vertices[i].co for i in p.vertices], (m.to_3x3() @ p.normal).normalized()))
            else: T.append([k0 + i for i in p.vertices])
    tree = BVHTree.FromPolygons(V, T); cut = {}; n = 0
    for ob, i, q, d in wins:
        if len(q) != 4: continue
        hit = 0
        for a in (.06, .28, .5, .72, .94):
            for b in (.08, .36, .64, .92):
                p = q[0].lerp(q[1], a).lerp(q[3].lerp(q[2], a), b) + d * .03; far = 0
                while far < 7:
                    at, nr, _, r = tree.ray_cast(p + d * far, d, 7 - far)
                    if at is None: break
                    far += r + .01
                    if far > 2.5 and nr.dot(d) > .1 or abs(nr.z) < .35 and (far < .35 or nr.dot(d) > .1): hit += 1; break
                    if far > .35: break
        if hit >= 3:
            cut.setdefault(ob.name, []).append(i); c = sum((Vector(v) for v in q), Vector()) / 4; l = list(ob.get('doors') or [])
            keep = [v for k in range(0, len(l), 4) if min(v.z for v in q) > .3 or math.hypot(l[k] - c.x, -l[k + 1] - c.y) > .35 for v in l[k:k + 4]]   # nor is it in the list of doors
            if len(keep) < len(l): ob['doors'] = keep
    for name, l in cut.items():
        me = bpy.data.objects[name].data; bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); n += len(l)
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in l], context='FACES'); bm.to_mesh(me); bm.free()
    print('windows and doors left out because something covers them:', n, 'of', len(wins), {k: len(v) for k, v in cut.items()})
drop_cut()

# ---------- report and export
for me in bpy.data.meshes:
    if me.color_attributes:
        me.color_attributes.active_color = me.color_attributes[0]; me.color_attributes.render_color_index = 0
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == 'MESH')
print('objects', len(bpy.data.objects), 'buildings', len(CB.objects), 'triangles', tris, 'roofs', STATS, ERR[:3])
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('park.blend' if os.path.basename(PARK) == 'epic-universe' else os.path.basename(PARK) + '.blend'), compress=True)
kw = dict(filepath=os.path.abspath('park.glb'), export_format='GLB', export_extras=True, export_apply=True, export_image_format='JPEG', export_jpeg_quality=82)
try: bpy.ops.export_scene.gltf(**kw, export_vertex_color='ACTIVE')
except TypeError: bpy.ops.export_scene.gltf(**kw, export_colors=True)
