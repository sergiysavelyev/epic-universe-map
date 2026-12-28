// The fronts of big buildings with many equal rooms (hotels): balconies, railings, posts, windows, dormers and gables.
// The 3D model only says where a front runs and how many storeys and bays it has (extras `front` of a building, written by
// src/blender/gen.py `lodge`); this turns that into triangles, so hundreds of balconies cost the model file next to nothing.
// Plain geometry, no drawing: points are x, y (north up), z in metres from the middle of the map.
const PARKFRONTS = (() => {
  // the look of a front is one small picture (4 bays wide) made of bands on top of each other: [first row, last row] of 512
  const BANDS = { room: [2, 158], ground: [162, 318], flat: [322, 398], shaft: [402, 430], dorm: [434, 458], rail: [462, 478] };
  const FLAT = ['wall', 'slab', 'post', 'roof', 'gable', 'truss', 'cap', 'under'];   // single colours, 8 across the last band
  const BAYS = 4, H = 512;
  const v = row => 1 - row / H;
  const sw = name => [(FLAT.indexOf(name) + 0.5) / 8, v(497)];

  // at: the building's own middle; fr and gb count from there
  // fr: [x0, y0, x1, y1 (cm), z0 (cm), floors, bays, kind] per front, A to B with the outside on the right;
  // kind 1 = rooms with balconies, 2 = rooms with windows only, 3 = glazed shaft; + 10: the first `base` metres are the ground storey
  // gb: [x, y (cm), angle of the outside (degrees), width, z0, z of the eaves, rise, depth (dm), kind] per dormer or gable; kind 0 = dormer, 1 = gable, 2 = gable with a truss
  function build(d, st) {
    const pos = [], nor = [], uv = [], idx = [], fl = d.fl, base = d.base, [ox, oy] = d.at;
    const quad = (p, n, t) => {   // four corners, wanted outside, texture corners (or the name of one colour)
      const a = p[0], b = p[1], c = p[2], ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2], wx = c[0] - a[0], wy = c[1] - a[1], wz = c[2] - a[2];
      let nx = uy * wz - uz * wy, ny = uz * wx - ux * wz, nz = ux * wy - uy * wx; const l = Math.hypot(nx, ny, nz); if (l < 1e-6) return;
      const s = nx * n[0] + ny * n[1] + nz * n[2] < 0 ? -1 : 1, k = pos.length / 3; nx *= s / l; ny *= s / l; nz *= s / l;
      const one = typeof t === 'string' ? sw(t) : null;
      p.forEach((q, i) => { pos.push(q[0], q[2], -q[1]); nor.push(nx, nz, -ny); uv.push(...(one || t[i])); });
      for (let i = 1; i < p.length - 1; i++) s > 0 ? idx.push(k, k + i, k + i + 1) : idx.push(k, k + i + 1, k + i);
    };
    const F = []; for (let i = 0; i < d.fr.length; i += 8) { const q = d.fr.slice(i, i + 8); F.push({ a: [ox + q[0] / 100, oy + q[1] / 100], b: [ox + q[2] / 100, oy + q[3] / 100], z: q[4] / 100, n: q[5], m: q[6], k: q[7] % 10, g: q[7] > 9 }); }
    for (const f of F) { f.L = Math.hypot(f.b[0] - f.a[0], f.b[1] - f.a[1]); f.u = [(f.b[0] - f.a[0]) / f.L, (f.b[1] - f.a[1]) / f.L]; f.o = [f.u[1], -f.u[0]]; f.top = f.z + (f.g ? base : 0) + f.n * fl; }
    // balconies of neighbouring fronts meet in a mitred corner; the others end square with a closed side
    const key = (p, f) => Math.round(p[0] * 20) + ',' + Math.round(p[1] * 20) + ',' + Math.round(f.top * 5), ends = new Map(), starts = new Map();
    for (const f of F) if (f.k === 1) { starts.set(key(f.a, f), f); ends.set(key(f.b, f), f); }
    const corner = (f, g) => { if (!g || g === f) return null; const c = f.o[0] * g.o[0] + f.o[1] * g.o[1]; return c < -0.2 ? null : [(f.o[0] + g.o[0]) / (1 + c), (f.o[1] + g.o[1]) / (1 + c)]; };
    let count = 0;
    for (const f of F) {
      const { a, b, u, o, L } = f, n3 = [o[0], o[1], 0], u0 = (count % BAYS) / BAYS, du = f.m / BAYS; count += f.m + 1;
      const at = (s, e, z) => [a[0] + u[0] * s + o[0] * e, a[1] + u[1] * s + o[1] * e, z];
      const face = (z0, z1, band) => quad([at(0, 0, z0), at(L, 0, z0), at(L, 0, z1), at(0, 0, z1)], n3, [[u0, v(BANDS[band][1])], [u0 + du, v(BANDS[band][1])], [u0 + du, v(BANDS[band][0])], [u0, v(BANDS[band][0])]]);
      let z = f.z; const room = f.k === 3 ? 'shaft' : f.k === 2 ? 'flat' : 'room';
      if (f.g) { face(z, z + base, f.k === 3 ? 'shaft' : 'ground'); z += base; }
      for (let i = 0; i < f.n; i++) face(z + i * fl, z + (i + 1) * fl, room);
      if (f.k !== 1 || !st.depth) continue;
      const D = st.depth, th = st.slab || 0.28, rh = st.railH || 1.05, ja = corner(f, ends.get(key(a, f))), jb = corner(f, starts.get(key(b, f)));
      const A = (e, zz) => ja ? [a[0] + ja[0] * e, a[1] + ja[1] * e, zz] : at(0, e, zz), B = (e, zz) => jb ? [b[0] + jb[0] * e, b[1] + jb[1] * e, zz] : at(L, e, zz);
      const plate = (z0, z1, d0, d1, t) => {   // a level board along the front
        quad([A(d1, z0), B(d1, z0), B(d1, z1), A(d1, z1)], n3, t); quad([A(d0, z1), B(d0, z1), B(d1, z1), A(d1, z1)], [0, 0, 1], t); quad([A(d0, z0), B(d0, z0), B(d1, z0), A(d1, z0)], [0, 0, -1], 'under');
        if (!ja) quad([A(d0, z0), A(d1, z0), A(d1, z1), A(d0, z1)], [-u[0], -u[1], 0], t); if (!jb) quad([B(d0, z0), B(d1, z0), B(d1, z1), B(d0, z1)], [u[0], u[1], 0], t); };
      const r0 = v(BANDS.rail[1]), r1 = v(BANDS.rail[0]);
      const rail = zz => { const t = [[u0, r0], [u0 + du, r0], [u0 + du, r1], [u0, r1]], q = [A(D - 0.06, zz), B(D - 0.06, zz), B(D - 0.06, zz + rh), A(D - 0.06, zz + rh)]; quad(q, n3, t); quad(q, [-o[0], -o[1], 0], t);
        for (const [on, E, s] of [[ja, A, -1], [jb, B, 1]]) if (!on) { const e = [[0, r0], [0.1, r0], [0.1, r1], [0, r1]], w = [E(0, zz), E(D - 0.06, zz), E(D - 0.06, zz + rh), E(0, zz + rh)]; quad(w, [u[0] * s, u[1] * s, 0], e); quad(w, [-u[0] * s, -u[1] * s, 0], e); }
        quad([A(D - 0.14, zz + rh), B(D - 0.14, zz + rh), B(D + 0.02, zz + rh), A(D + 0.02, zz + rh)], [0, 0, 1], 'cap'); };
      for (let i = 0; i < f.n; i++) { plate(z + i * fl - th, z + i * fl, 0, D, 'slab'); rail(z + i * fl); }
      if (st.lid) plate(z + f.n * fl - th, z + f.n * fl, 0, D + (st.lid === true ? 0 : st.lid), 'slab');
      for (const q of st.posts || []) {   // posts and fins: every so many bays, from d0 to d1 metres off the wall
        const k = Math.max(1, Math.round(f.m / q.every)), z0 = q.foot && f.g ? f.z : z - th, z1 = f.top + (q.over || -0.3);
        for (let i = 0; i <= k; i++) { if ((i === 0 && ja) || (i === k && jb && f.m > 1 && q.every <= 1)) continue; const s = Math.min(L - q.w / 2, Math.max(q.w / 2, L * i / k)), t = q.c || 'post';
          quad([at(s - q.w / 2, q.d1, z0), at(s + q.w / 2, q.d1, z0), at(s + q.w / 2, q.d1, z1), at(s - q.w / 2, q.d1, z1)], n3, t);
          for (const e of [-1, 1]) quad([at(s + e * q.w / 2, q.d0, z0), at(s + e * q.w / 2, q.d1, z0), at(s + e * q.w / 2, q.d1, z1), at(s + e * q.w / 2, q.d0, z1)], [u[0] * e, u[1] * e, 0], t);
          if (q.over > 0) quad([at(s - q.w / 2, q.d0, z1), at(s + q.w / 2, q.d0, z1), at(s + q.w / 2, q.d1, z1), at(s - q.w / 2, q.d1, z1)], [0, 0, 1], t); } }
    }
    for (let i = 0; i < d.gb.length; i += 9) {
      const [x, y, an, w10, z10, e10, r10, d10, kind] = d.gb.slice(i, i + 9), an_ = an * Math.PI / 180, o = [Math.cos(an_), Math.sin(an_)], u = [-o[1], o[0]], w = w10 / 20, z0 = z10 / 10, ze = e10 / 10, zr = ze + r10 / 10, dep = d10 / 10;
      const at = (s, e, z) => [ox + x / 100 + u[0] * s + o[0] * e, oy + y / 100 + u[1] * s + o[1] * e, z], n3 = [o[0], o[1], 0], ov = kind ? 0.7 : 0.25, sl = (zr - ze) / w, t = kind ? 0.32 : 0.16;
      const wb = BANDS[kind ? 'flat' : 'dorm'], un = kind ? Math.max(1, Math.round(w * 2 / 4)) / BAYS : 1 / BAYS;
      if (ze > z0 + 0.1) { quad([at(-w, 0, z0), at(w, 0, z0), at(w, 0, ze), at(-w, 0, ze)], n3, [[0, v(wb[1])], [un, v(wb[1])], [un, v(wb[0])], [0, v(wb[0])]]);
        for (const e of [-1, 1]) quad([at(w * e, 0, z0), at(w * e, 0, ze), at(w * e, -dep, ze)], [u[0] * e, u[1] * e, 0], 'wall'); }
      quad([at(-w, 0, ze), at(w, 0, ze), at(0, 0, zr)], n3, 'gable');
      for (const e of [-1, 1]) { const W = w + ov, zo = ze - ov * sl, up = [u[0] * e * sl, u[1] * e * sl, 1];
        quad([at(0, ov, zr + t), at(W * e, ov, zo + t), at(W * e, -dep, zo + t), at(0, -dep, zr + t)], up, 'roof');
        quad([at(0, ov, zr), at(W * e, ov, zo), at(W * e, -dep, zo), at(0, -dep, zr)], [-up[0], -up[1], -1], 'under');
        quad([at(0, ov, zr - (kind ? 0.25 : 0)), at(W * e, ov, zo - (kind ? 0.25 : 0)), at(W * e, ov, zo + t), at(0, ov, zr + t)], n3, 'cap');
        quad([at(W * e, ov, zo), at(W * e, -dep, zo), at(W * e, -dep, zo + t), at(W * e, ov, zo + t)], [u[0] * e, u[1] * e, 0], 'cap'); }
      if (kind === 2) { const b = 0.16, e = ov - 0.12, bar = (s0, a0, s1, a1) => { const l = Math.hypot(s1 - s0, a1 - a0) || 1, px = -(a1 - a0) / l * b, pz = (s1 - s0) / l * b; quad([at(s0 - px, e, a0 - pz), at(s1 - px, e, a1 - pz), at(s1 + px, e, a1 + pz), at(s0 + px, e, a0 + pz)], n3, 'truss'); };
        bar(-w, ze + 0.1, w, ze + 0.1); bar(0, ze, 0, zr); for (const e_ of [-1, 1]) { bar(w * 0.5 * e_, ze, w * 0.5 * e_, (ze + zr) / 2); bar(0, ze + 0.2, w * 0.5 * e_, (ze + zr) / 2); } }
    }
    return { pos, nor, uv, idx };
  }
  return { build, BANDS, FLAT, BAYS, H };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKFRONTS;
