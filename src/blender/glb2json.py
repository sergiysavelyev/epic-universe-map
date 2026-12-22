"""Convert Blender's park.glb into park.json: a self-contained JSON glTF with the binary buffer
embedded as base64. The artifact viewer and some static hosts won't serve .glb, so the app loads this.

It also slims the model for phones without changing what is drawn:
- flat-shaded meshes (materials listed in FLAT) lose their NORMAL attribute; three.js then shades them
  flat from the face itself (GLTFLoader sets flatShading when a mesh has no normals);
- untextured meshes (NOUV) lose their texture coordinates;
- vertex colours are stored as normalized unsigned bytes instead of shorts;
- texture coordinates that stay inside 0..1 (the window atlas) are stored as normalized shorts;
- the buffer is repacked with only the data that is still used.
Usage: python3 glb2json.py park.glb ../../park.json"""
import base64, json, struct, sys
FLAT = {'MAT_building', 'MAT_window', 'MAT_wash'}   # flat-shaded: no normals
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
used = set()
for m in gj['meshes']:
    for p in m['primitives']:
        used.update(p['attributes'].values())
        if 'indices' in p: used.add(p['indices'])
# keep accessor order stable; drop unused accessors and remap references
order = sorted(used); remap = {o: i for i, o in enumerate(order)}
out = bytearray(); views = []; accs = []
for o in order:
    a = dict(acc[o]); data = new.get(o) or raw(o)
    while len(out) % 4: out.append(0)
    v = {'buffer': 0, 'byteOffset': len(out), 'byteLength': len(data)}
    if a['type'] != 'SCALAR': v['target'] = 34962
    out += data; a['bufferView'] = len(views); a.pop('byteOffset', None); views.append(v); accs.append(a)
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
gj['buffers'] = [{'byteLength': len(out), 'uri': 'data:application/octet-stream;base64,' + base64.b64encode(bytes(out)).decode()}]
json.dump(gj, open(dst, 'w'), separators=(',', ':'))
print('wrote', dst, round(len(open(dst).read())/1e6, 2), 'MB')
