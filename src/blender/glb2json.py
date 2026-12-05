"""Convert Blender's park.glb into park.json: a self-contained JSON glTF with the binary buffer
embedded as base64. The artifact viewer and some static hosts won't serve .glb, so the app loads this.
Usage: python3 glb2json.py park.glb ../../park.json"""
import base64, json, struct, sys
src, dst = sys.argv[1], sys.argv[2]
b = open(src, 'rb').read()
magic, ver, total = struct.unpack_from('<III', b, 0); assert magic == 0x46546C67, 'not a GLB'
off, gj, binc = 12, None, b''
while off < total:
    ln, ty = struct.unpack_from('<II', b, off); chunk = b[off+8:off+8+ln]; off += 8 + ln
    if ty == 0x4E4F534A: gj = json.loads(chunk)
    elif ty == 0x004E4942: binc = chunk
gj['buffers'][0]['uri'] = 'data:application/octet-stream;base64,' + base64.b64encode(binc).decode()
json.dump(gj, open(dst, 'w'), separators=(',', ':'))
print('wrote', dst, round(len(open(dst).read())/1e6, 2), 'MB')
