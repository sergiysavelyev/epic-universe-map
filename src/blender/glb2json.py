"""Convert Blender's park.glb into park.json: a self-contained JSON glTF with the binary buffer
embedded as base64. The artifact viewer and some static hosts won't serve .glb, so the app loads this.

It also slims the model for phones without changing what is drawn:
- flat-shaded meshes (materials listed in FLAT) lose their NORMAL attribute; three.js then shades them
  flat from the face itself (GLTFLoader sets flatShading when a mesh has no normals);
- untextured meshes (NOUV) lose their texture coordinates, and so do ground layers whose texture lies flat over the
  map: the node says how many metres one tile covers (extras.uvs) and the app fills them in, together with the
  normals of layers that face straight up everywhere;
- vertex colours are stored as normalized unsigned bytes instead of shorts, and normals as signed bytes;
- texture coordinates that stay inside 0..1 (the window atlas) are stored as normalized shorts;
- building and canopy corners (nodes B###, R_*) are stored as whole steps of a 16-bit grid over the mesh (KHR_mesh_quantization,
  finer than 3 mm for a 150 m building); the node's scale and position put them back. Ground layers lie millimetres apart, so their
  height has a scale of its own and all of them share one grid over the map (a few centimetres), so that edges that meet still meet;
- corners of flat-shaded meshes that agree in place, colour and window coordinates are stored once (no normals, so nothing shows);
- the triangle list of a welded mesh with fewer than 256 corners is stored as bytes;
- a ground layer of one colour keeps that colour once (extras.tint) and the app gives it to every corner;
- a welded mesh with few colours has its corners sorted by colour and lists each colour once with its number of corners (extras.runs
  of the primitive: count, red, green, blue, ...); the app gives every corner its colour back;
- the buffer is repacked with only the data that is still used, all data of one kind behind each other in one buffer view.
Usage: python3 glb2json.py park.glb ../../park.json"""
import base64, collections, json, math, struct, sys
FLAT = {'MAT_building', 'MAT_window', 'MAT_wash', 'rock'}   # flat-shaded: no normals
NOUV = {'MAT_building', 'MAT_wash'}     # vertex colours only: no texture coordinates
src, dst = sys.argv[1], sys.argv[2]
b = open(src, 'rb').read()
magic, ver, total = struct.unpack_from('<III', b, 0); assert magic == 0x46546C67, 'not a GLB'
off, gj, binc = 12, None, b''
while off < total:
    ln, ty = struct.unpack_from('<II', b, off); chunk = b[off+8:off+8+ln]; off += 8 + ln
    if ty == 0x4E4F534A: gj = json.loads(chunk)
    elif ty == 0x004E4942: binc = chunk
acc, bvs, mats = gj['accessors'], gj['bufferViews'], gj.get('materials', [])
CT = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
def raw(ai):
    a = acc[ai]; v = bvs[a['bufferView']]; o = v.get('byteOffset', 0) + a.get('byteOffset', 0)
    sz = CT[a['componentType']] * NC[a['type']]; stride = v.get('byteStride', sz)
    if stride == sz: return binc[o:o + sz * a['count']]
    return b''.join(binc[o + i * stride:o + i * stride + sz] for i in range(a['count']))
new = {}  # accessor index -> bytes for the repacked buffer
for m in gj['meshes']:
    for p in m['primitives']:
        mn = mats[p['material']]['name'] if 'material' in p else ''
        if mn in FLAT: p['attributes'].pop('NORMAL', None)
        if mn in NOUV: p['attributes'].pop('TEXCOORD_0', None)
        ci = p['attributes'].get('COLOR_0')
        if ci is not None and acc[ci]['componentType'] == 5123 and ci not in new:
            d = raw(ci); n = len(d) // 2
            vals = struct.unpack('<%dH' % n, d)
            new[ci] = bytes(min(255, (v * 255 + 32767) // 65535) for v in vals)
            acc[ci]['componentType'] = 5121; acc[ci]['normalized'] = True
        ti = p['attributes'].get('TEXCOORD_0')
        if ti is not None and acc[ti]['componentType'] == 5126 and ti not in new:
            d = raw(ti); vals = struct.unpack('<%df' % (len(d) // 4), d)
            if min(vals) >= 0 and max(vals) <= 1:
                new[ti] = struct.pack('<%dH' % len(vals), *(round(v * 65535) for v in vals))
                acc[ti]['componentType'] = 5123; acc[ti]['normalized'] = True
                for k in ('min', 'max'): acc[ti].pop(k, None)
quant = {}   # accessor -> (bytes, 8-byte stride)
small = set()   # normals as signed bytes, 4-byte stride
for m in gj['meshes']:
    for p in m['primitives']:
        ni = p['attributes'].get('NORMAL')
        if ni is None or acc[ni]['componentType'] != 5126 or ni in small: continue
        d = raw(ni); f = struct.unpack('<%df' % (len(d) // 4), d); small.add(ni)
        new[ni] = b''.join(struct.pack('<4b', *(max(-127, min(127, round(v * 127))) for v in f[i:i + 3]), 0) for i in range(0, len(f), 3))
        acc[ni].update(componentType=5120, normalized=True); [acc[ni].pop(k, None) for k in ('min', 'max')]
users = [n['mesh'] for n in gj['nodes'] if 'mesh' in n]
up = set()   # meshes of ground layers that face straight up: the app makes their normals
# ground layers whose texture is laid flat over the map (u = x / s, v = 1 + z / s): the app works these out from the corners
for n in gj['nodes']:
    if 'mesh' not in n or not n['name'].startswith('G_') or any(k in n for k in ('matrix', 'translation', 'rotation', 'scale')) or users.count(n['mesh']) > 1: continue
    ps = [p['attributes'] for p in gj['meshes'][n['mesh']]['primitives']]; s_ = None; ok = all('TEXCOORD_0' in q and acc[q['TEXCOORD_0']]['componentType'] == 5126 and q['TEXCOORD_0'] not in new for q in ps)
    for q in ps if ok else []:
        d = raw(q['POSITION']); P = struct.unpack('<%df' % (len(d) // 4), d); d = raw(q['TEXCOORD_0']); T = struct.unpack('<%df' % (len(d) // 4), d)
        if s_ is None: x, t = max(zip(P[::3], T[::2]), key=lambda v: abs(v[0])); s_ = round(x / t, 3) if t else 0
        ok = ok and s_ > 0 and all(abs(x / s_ - u) < 2e-3 and abs(1 + z / s_ - v) < 2e-3 for x, z, u, v in zip(P[::3], P[2::3], T[::2], T[1::2]))
    if ok and s_:
        n.setdefault('extras', {})['uvs'] = s_
        for q in ps: q.pop('TEXCOORD_0')
        if all(new.get(q.get('NORMAL'), b'x') == struct.pack('<4b', 0, 127, 0, 0) * acc[q['NORMAL']]['count'] for q in ps if 'NORMAL' in q):   # and it all faces up
            up.add(n['mesh'])
            for q in ps: q.pop('NORMAL', None)
for n in gj['nodes']:
    if 'mesh' not in n or not (n['name'][0] in 'BR') or any(k in n for k in ('matrix', 'translation', 'rotation', 'scale')) or users.count(n['mesh']) > 1: continue
    pos = {p['attributes']['POSITION'] for p in gj['meshes'][n['mesh']]['primitives']}; P = {}
    for ai in pos: d = raw(ai); f = struct.unpack('<%df' % (len(d) // 4), d); P[ai] = list(zip(f[::3], f[1::3], f[2::3]))
    lo = [min(v[i] for q in P.values() for v in q) for i in range(3)]; hi = [max(v[i] for q in P.values() for v in q) for i in range(3)]
    s = max(max(b - a for a, b in zip(lo, hi)), 1e-3) / 65535
    n['translation'] = lo; n['scale'] = [s] * 3
    for ai, q in P.items():
        iv = [tuple(round((v[i] - lo[i]) / s) for i in range(3)) for v in q]
        quant[ai] = b''.join(struct.pack('<4H', *v, 0) for v in iv)
        acc[ai].update(componentType=5123, min=[min(v[i] for v in iv) for i in range(3)], max=[max(v[i] for v in iv) for i in range(3)]); acc[ai].pop('normalized', None)
# ground layers: one grid over the map for all of them, each with its own scale in height
gn = [n for n in gj['nodes'] if 'mesh' in n and n['name'].startswith('G_') and not any(k in n for k in ('matrix', 'translation', 'rotation', 'scale')) and users.count(n['mesh']) == 1]
gp = {n['name']: {p['attributes']['POSITION'] for p in gj['meshes'][n['mesh']]['primitives']} for n in gn}
if gn:
    P = {ai: struct.unpack('<%df' % (3 * acc[ai]['count']), raw(ai)) for q in gp.values() for ai in q}
    lo = [min(min(f[i::3]) for f in P.values()) for i in (0, 2)]; s = max(max(f[i::3]) - l for f in P.values() for i, l in zip((0, 2), lo)) / 65535
    for n in gn:
        ys = [v for ai in gp[n['name']] for v in P[ai][1::3]]; y0, sy = min(ys), (s if max(ys) - min(ys) < 1e-6 else max(max(ys) - min(ys), .5) / 65535)
        n['translation'] = [lo[0], y0, lo[1]]; n['scale'] = [s, sy, s]
        for ai in gp[n['name']]:
            f = P[ai]; iv = [(round((x - lo[0]) / s), round((y - y0) / sy), round((z - lo[1]) / s)) for x, y, z in zip(f[::3], f[1::3], f[2::3])]
            quant[ai] = b''.join(struct.pack('<4H', *v, 0) for v in iv)
            acc[ai].update(componentType=5123, min=[min(v[i] for v in iv) for i in range(3)], max=[max(v[i] for v in iv) for i in range(3)]); acc[ai].pop('normalized', None)
if quant or small:
    for k in ('extensionsUsed', 'extensionsRequired'): gj[k] = sorted(set(gj.get(k, [])) | {'KHR_mesh_quantization'})
# weld: identical corners of a flat-shaded primitive become one, and the triangle list points at it
share = {}
for m in gj['meshes']:
    for p in m['primitives']:
        for ai in list(p['attributes'].values()) + [p.get('indices')]: share[ai] = share.get(ai, 0) + 1
welded = []
for mi, m in enumerate(gj['meshes']):
    for p in m['primitives']:
        at = list(p['attributes'].values())
        if 'NORMAL' in p['attributes'] or 'indices' not in p or (mats[p['material']]['name'] not in FLAT and mi not in up) or any(share[a] > 1 for a in at + [p['indices']]): continue
        n = acc[at[0]]['count']; D = [quant.get(a) or new.get(a) or raw(a) for a in at]; W = [len(d) // n for d in D]
        seen, mp, keep = {}, [], []
        for i in range(n):
            k = b''.join(d[i * w:i * w + w] for d, w in zip(D, W))
            if k not in seen: seen[k] = len(keep); keep.append(i)
            mp.append(seen[k])
        ii = acc[p['indices']]; I = struct.unpack('<%d%s' % (ii['count'], {2: 'H', 4: 'I'}[CT[ii['componentType']]]), raw(p['indices']))
        T = [t for t in ([mp[v] for v in I[j:j + 3]] for j in range(0, len(I), 3)) if len(set(t)) == 3]; J = [v for t in T for v in t]; big = len(keep) > 65535
        for a, d, w in zip(at, D, W):
            q = b''.join(d[i * w:i * w + w] for i in keep); acc[a]['count'] = len(keep); (quant if a in quant else new)[a] = q
        wide = 'I' if big else 'H' if len(keep) > 255 else 'B'   # a small mesh needs one byte per corner
        ii.update(count=len(J), componentType={'I': 5125, 'H': 5123, 'B': 5121}[wide]); [ii.pop(k, None) for k in ('min', 'max')]; new[p['indices']] = struct.pack('<%d%s' % (len(J), wide), *J); welded.append(p)
for n in gj['nodes']:   # a ground layer of one colour: the colour once
    if n.get('mesh') not in up: continue
    ps = [p['attributes'] for p in gj['meshes'][n['mesh']]['primitives']]; cs = {d[i:i + 4] for q in ps if 'COLOR_0' in q for d in [new.get(q['COLOR_0']) or raw(q['COLOR_0'])] for i in range(0, len(d), 4)}
    if len(cs) == 1 and all('COLOR_0' in q and acc[q['COLOR_0']]['componentType'] == 5121 and share[q['COLOR_0']] == 1 for q in ps): n['extras']['tint'] = list(cs.pop()); [q.pop('COLOR_0') for q in ps]
for p in welded:   # few colours over many corners: corners sorted by colour, and the list of colours says how many corners have each
    ci = p['attributes'].get('COLOR_0')
    if ci is None or acc[ci]['componentType'] != 5121 or acc[ci]['type'] != 'VEC4': continue
    n, d, at, ii = acc[ci]['count'], new.get(ci) or raw(ci), list(p['attributes'].values()), acc[p['indices']]; cs = [d[i:i + 4] for i in range(0, len(d), 4)]; kinds = sorted(set(cs))
    if len(kinds) * 15 > n * 3.5 or any(c[3] != 255 for c in kinds): continue
    order = sorted(range(n), key=lambda i: cs[i]); to = [0] * n; many = collections.Counter(cs)
    for a, i in enumerate(order): to[i] = a
    for a in at:
        if a == ci: continue
        q = quant.get(a) or new.get(a) or raw(a); w = len(q) // n; (quant if a in quant else new)[a] = b''.join(q[i * w:i * w + w] for i in order)
    f = '<%d%s' % (ii['count'], {5121: 'B', 5123: 'H', 5125: 'I'}[ii['componentType']]); new[p['indices']] = struct.pack(f, *(to[i] for i in struct.unpack(f, new[p['indices']])))
    p['attributes'].pop('COLOR_0'); p.setdefault('extras', {})['runs'] = [v for c in kinds for v in (many[c], *c[:3])]
used = set()
for m in gj['meshes']:
    for p in m['primitives']:
        used.update(p['attributes'].values())
        if 'indices' in p: used.add(p['indices'])
# keep accessor order stable; drop unused accessors and remap references
order = sorted(used); remap = {o: i for i, o in enumerate(order)}
out = bytearray(); views = []; accs = []; runs = {}
for o in order:   # data of one kind and stride lies in one run, so a few buffer views serve every mesh
    a = dict(acc[o]); data = quant.get(o) or new.get(o) or raw(o); runs.setdefault((a['componentType'], a['type'], 8 if o in quant else 4 if o in small else 0), []).append((a, data)); accs.append(a)
for (ct, ty, stride), q in runs.items():
    while len(out) % 4: out.append(0)
    start = len(out)
    for a, data in q:
        while (len(out) - start) % (stride or CT[ct]): out.append(0)
        a.pop('byteOffset', None); a['bufferView'] = len(views)
        if len(out) > start: a['byteOffset'] = len(out) - start
        out += data
    views.append({'buffer': 0, 'byteOffset': start, 'byteLength': len(out) - start, **({'byteStride': stride} if stride else {})})
# images live in buffer views too
for im in gj.get('images', []):
    if 'bufferView' in im:
        v = bvs[im['bufferView']]; data = binc[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]
        while len(out) % 4: out.append(0)
        im['bufferView'] = len(views); views.append({'buffer': 0, 'byteOffset': len(out), 'byteLength': len(data)}); out += data
for m in gj['meshes']:
    for p in m['primitives']:
        p['attributes'] = {k: remap[v] for k, v in p['attributes'].items()}
        if 'indices' in p: p['indices'] = remap[p['indices']]
gj['accessors'], gj['bufferViews'] = accs, views
for a in accs:   # bounds of ground layers need no more than a tenth of a millimetre
    for k, f in (('min', math.floor), ('max', math.ceil)):
        if a['componentType'] == 5126 and k in a: a[k] = [f(v * 1e4) / 1e4 for v in a[k]]
for n in gj['nodes']:
    if (n.get('name', '')[:1] in 'BR' or n.get('name', '').startswith('G_')) and 'translation' in n: n['translation'] = [round(v, 5) for v in n['translation']]; n['scale'] = [float('%.7g' % v) for v in n['scale']]
def whole(v):   # 12.0 is written as 12
    if isinstance(v, dict): return {k: whole(q) for k, q in v.items()}
    if isinstance(v, list): return [whole(q) for q in v]
    return int(v) if isinstance(v, float) and v.is_integer() else v
gj['nodes'], accs[:] = whole(gj['nodes']), whole(accs)
for m in gj['meshes']: m.pop('name', None)
gj['buffers'] = [{'byteLength': len(out), 'uri': 'data:application/octet-stream;base64,' + base64.b64encode(bytes(out)).decode()}]
json.dump(gj, open(dst, 'w'), separators=(',', ':'))
print('wrote', dst, round(len(open(dst).read())/1e6, 2), 'MB')
