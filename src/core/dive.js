/* The dive from the clouds down to the park when its map opens: what the sky looks like, the cloud pictures, and where
 * everything is at each moment of the flight.
 * Pure functions, no DOM, no network, nothing about a park. The app feeds in the light (PARKSUN.light) and the weather
 * (PARKSKY) it already uses for the map, so the clouds match the map underneath.
 * Unit tests: tests/test_dive.mjs. Inlined into the app by build.py.
 */
const PARKDIVE = (function () {
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const ss = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
  const mix = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);

  // top, low = the air behind the clouds; lit, shade = the sunny (or moonlit) and the shadow side of a cloud
  const DAY = { top: [104, 164, 219], low: [176, 210, 238], lit: [255, 255, 255], shade: [168, 192, 220] };
  const DUSK = { top: [122, 118, 176], low: [255, 178, 128], lit: [255, 226, 194], shade: [206, 142, 158] };
  const NIGHT = { top: [9, 15, 36], low: [20, 30, 62], lit: [104, 122, 168], shade: [26, 36, 70] };
  const GREY = { top: [134, 146, 160], low: [172, 182, 192], lit: [228, 233, 238], shade: [142, 153, 167] };
  const SLATE = { top: [62, 71, 88], low: [92, 102, 120], lit: [150, 160, 178], shade: [62, 70, 88] };
  const KEYS = ['top', 'low', 'lit', 'shade'];
  const blend = (a, b, t) => { const o = {}; for (const k of KEYS) o[k] = mix(a[k], b[k], t); return o; };

  /* The look of the sky.
   *   w  { day, warm, night } 0..1 from PARKSUN.light
   *   s  { cloud, rain, storm, fog } 0..1 from PARKSKY, or null when there is no forecast (a fair sky)
   * -> colours [r,g,b]; cover 0..1 how closed the clouds are; haze 0..1 how long the air stays milky; rain, storm 0..1 */
  function look(w, s) {
    w = w || { day: 1, warm: 0, night: 0 }; s = s || {};
    const cloud = clamp(+s.cloud || 0), rain = clamp(+s.rain || 0), storm = clamp(+s.storm || 0), fog = clamp(+s.fog || 0);
    const night = clamp(+w.night || 0), dark = clamp(1 - (+w.day || 0));
    let c = blend(DAY, DUSK, clamp((+w.warm || 0) * 1.1) * (1 - 0.75 * cloud));
    c = blend(c, GREY, clamp(Math.max((cloud - 0.35) * 1.3, rain, fog * 0.8)));
    c = blend(c, SLATE, storm * 0.85);
    c = blend(c, NIGHT, clamp(Math.max(night, (dark - 0.88) * 1.2)));
    // an overcast night has no moon on the clouds
    if (night) { const m = night * Math.max(cloud * 0.35, rain * 0.45, storm * 0.5); c.lit = mix(c.lit, c.shade, m); }
    return Object.assign(c, { cover: clamp(0.42 + 0.4 * cloud + 0.1 * rain + 0.1 * storm + 0.15 * fog, 0, 0.95), haze: Math.max(fog, 0.5 * rain, 0.3 * cloud), rain, storm, night });
  }
  // two looks are the same picture when nothing a person could see has changed
  const lookKey = l => KEYS.map(k => l[k].map(v => Math.round(v / 6)).join(' ')).join('|') + '|' + Math.round(l.cover * 12) + '|' + (l.rain > 0) + (l.storm > 0);
  const css = (c, a) => a === undefined ? `rgb(${c.map(Math.round)})` : `rgba(${c.map(Math.round)},${a})`;

  // Repeatable random numbers.
  function rng(seed) { let r = (seed * 48271) % 2147483647 || 1; return () => (r = (r * 16807) % 2147483647) / 2147483647; }

  // Smooth noise 0..1, n x n: every octave is turned, so no grid shows through.
  function noise(n, seed, cells, octaves) {
    const R = rng(seed), G = 64, v = new Float32Array(G * G), out = new Float32Array(n * n); for (let i = 0; i < v.length; i++) v[i] = R();
    let amp = 1, sum = 0;
    for (let o = 0; o < octaves; o++, amp *= 0.55, cells *= 2.03) {
      const a = 0.6 + o * 1.1, c = Math.cos(a) * cells / n, s = Math.sin(a) * cells / n, ox = 512 + o * 17.3, oy = 512 + o * 9.7; sum += amp;
      for (let y = 0, i = 0; y < n; y++) for (let x = 0; x < n; x++, i++) {
        const fx = x * c - y * s + ox, fy = x * s + y * c + oy, ix = fx | 0, iy = fy | 0; let tx = fx - ix, ty = fy - iy; tx = tx * tx * (3 - 2 * tx); ty = ty * ty * (3 - 2 * ty);
        const x0 = ix & 63, x1 = (ix + 1) & 63, y0 = (iy & 63) * G, y1 = ((iy + 1) & 63) * G, p = v[y0 + x0] + (v[y0 + x1] - v[y0 + x0]) * tx, q = v[y1 + x0] + (v[y1 + x1] - v[y1 + x0]) * tx;
        out[i] += amp * (p + (q - p) * ty);
      }
    }
    for (let i = 0; i < out.length; i++) out[i] = clamp((out[i] / sum - 0.5) * 1.7 + 0.5);
    return out;
  }

  // Cloud shape seen from above, n x n: { h: how much cloud there is 0..1, l: how much light reaches it 0..1 }.
  // Heaps of round puffs, big in the middle and small at the rim, each lit like a ball from the upper left.
  function shape(n, seed) {
    const R = rng(seed), N = n * n, h = new Float32Array(N), z = new Float32Array(N), l = new Float32Array(N);
    const puff = (cx, cy, r, lift) => {
      const x0 = Math.max(0, Math.floor(cx - r)), x1 = Math.min(n - 1, Math.ceil(cx + r)), y0 = Math.max(0, Math.floor(cy - r)), y1 = Math.min(n - 1, Math.ceil(cy + r));
      for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
        const q = ((x - cx) * (x - cx) + (y - cy) * (y - cy)) / (r * r); if (q >= 1) continue;
        const i = y * n + x, w = 1 - q; h[i] += w * w * 0.55; const t = lift + r * Math.sqrt(w) * 0.8; if (t > z[i]) z[i] = t;
      }
    };
    // heaps on a loose honeycomb, so they never line up and never leave one side empty
    const K = 4, cell = n / K;
    for (let gy = -1; gy <= K; gy++) for (let gx = -1; gx <= K; gx++) {
      const cx = (gx + 0.5 + (gy & 1 ? 0.5 : 0) + (R() - 0.5) * 0.7) * cell, cy = (gy + 0.5 + (R() - 0.5) * 0.7) * cell, big = cell * (0.3 + 0.42 * R()), wide = 1.1 + R() * 0.7;
      for (let k = 0; k < 46; k++) {
        const u = Math.sqrt(R()), a = R() * 6.283, d = u * big * 1.25, r = big * (0.5 - 0.36 * u) * (0.7 + 0.6 * R());
        puff(cx + Math.cos(a) * d * wide, cy + Math.sin(a) * d, Math.max(n / 90, r), big * (1 - u * u) * 0.75);
      }
    }
    const at = (x, y) => z[(y < 0 ? 0 : y >= n ? n - 1 : y) * n + (x < 0 ? 0 : x >= n ? n - 1 : x)];
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
      const gx = (at(x + 1, y) - at(x - 1, y)) / 2, gy = (at(x, y + 1) - at(x, y - 1)) / 2, far = at(x - 9, y - 9) - at(x, y);  // far: a taller heap in front of the sun
      l[y * n + x] = clamp(0.66 + (gx * 0.55 + gy * 0.8) * 0.42 / Math.sqrt(1 + gx * gx + gy * gy) - clamp(far / 26, 0, 0.35) + (z[y * n + x] / cell - 0.35) * 0.5);
    }
    // soften: round tops, no hard outline where two puffs meet
    const soft = (f, r) => { const t = new Float32Array(N); for (const [sx, sy, src, dst] of [[1, 0, f, t], [0, 1, t, f]]) for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
      let s = 0; for (let k = -r; k <= r; k++) { const X = clamp(x + k * sx, 0, n - 1), Y = clamp(y + k * sy, 0, n - 1); s += src[Y * n + X]; } dst[y * n + x] = s / (2 * r + 1); } };
    soft(l, 2); soft(l, 2); soft(h, 4);
    // then ragged: fine noise frays the edges and moves the outline about, so nothing looks like a bubble
    const f1 = noise(n, seed + 1, 7, 5), f2 = noise(n, seed + 2, 9, 4), H = new Float32Array(N), L = new Float32Array(N), wob = n / 16;
    for (let y = 0, i = 0; y < n; y++) for (let x = 0; x < n; x++, i++) {
      const X = clamp(Math.round(x + (f1[i] - 0.5) * wob * 2), 0, n - 1), Y = clamp(Math.round(y + (f2[i] - 0.5) * wob * 2), 0, n - 1), j = Y * n + X;
      H[i] = clamp(clamp(h[j], 0, 0.95) + (f1[i] - 0.5) * 0.75); L[i] = clamp(l[j] + (f2[i] - 0.5) * 0.45 + (f1[i] - 0.5) * 0.3);
    }
    h.set(H); l.set(L);
    return { n, h, l };
  }

  // Colour a shape into RGBA bytes. cover 0..1: how much of the picture is cloud. clear 0..1: size of the opening in the
  // middle, which the flight goes through.
  function colour(sh, lk, out, cover, clear) {
    const { n, h, l } = sh, t0 = 0.86 - 0.62 * cover, A = lk.shade, B = lk.lit;
    for (let y = 0, i = 0, k = 0; y < n; y++) {
      const v = (y / n - 0.5) * 2;
      for (let x = 0; x < n; x++, i++, k += 4) {
        const u = (x / n - 0.5) * 2, r = Math.sqrt(u * u + v * v);
        const th = t0 + (clear ? 0.45 * clear * (1 - ss(0, 0.55, r)) : 0), a = ss(th - 0.12, th + 0.42, h[i]), s = l[i];
        out[k] = A[0] + (B[0] - A[0]) * s; out[k + 1] = A[1] + (B[1] - A[1]) * s; out[k + 2] = A[2] + (B[2] - A[2]) * s;
        out[k + 3] = 255 * a * (1 - ss(0.86, 1, r > 1 ? 1 : r));
      }
    }
    return out;
  }

  // The cloud layers from the farthest down to the nearest: which shape, how it is turned, where on the way down the camera
  // goes through it (0..1 of the drop), and its opening.
  const LAYERS = [
    { shape: 0, turn: 0, at: 0.97, cover: 0.06, clear: 0 },
    { shape: 1, turn: 1, at: 0.74, cover: 0.04, clear: 0 },
    { shape: 0, turn: 2, at: 0.52, cover: 0, clear: 0.3 },
    { shape: 1, turn: 3, at: 0.36, cover: -0.06, clear: 0.6 }
  ];
  const MS = { full: 1700, quick: 900 };

  // Drop done (0..1) at time p (0..1): a short lean in, then fast, then a soft landing.
  function drop(p) { p = clamp(p); const q = p < 0.12 ? p * p / 0.24 : p - 0.06; return 1 - Math.pow(1 - q / 0.94, 2.3); }

  // How high the flight starts, as a share of the final zoom: always from about the same height, whether it lands on the
  // whole park or close beside you.  dist = metres from the final camera to the ground it looks at.
  const TOP = 8000, start = dist => clamp(dist / TOP, 0.05, 0.3);

  /* Everything at time p of the flight (0 = waiting above the clouds, 1 = landed); high = start(dist).
   *   cam     zoom: share of the final zoom, tilt: share of the final tilt, turn: radians still to turn
   *   air     how solid the sky behind the clouds is (1 hides the map)
   *   layers  scale and opacity of each cloud layer
   *   rain    opacity and scale of the streaks, flash: lightning inside the clouds */
  function frame(p, lk, high) {
    const d = drop(p), hz = lk ? lk.haze : 0, last = 1 - d;
    const layers = LAYERS.map(L => {
      const gap = L.at - d, scale = gap <= 0.02 ? 50 : L.at / gap;       // perspective: grows without limit as it is reached
      return { scale: Math.min(scale, 9), opacity: 1 - ss(3, 8.5, scale) };
    });
    const st = lk ? lk.storm : 0, rn = lk ? lk.rain : 0;
    return {
      cam: { zoom: Math.exp(Math.log(high || 0.2) * last), tilt: 0.35 + 0.65 * ss(0.25, 1, d), turn: 0.5 * last * last },
      air: 1 - ss(0.2, 0.52 + 0.25 * hz, d),
      layers,
      rain: { opacity: rn ? (0.35 + 0.4 * rn) * ss(0.02, 0.12, p) * (1 - ss(0.55, 0.9, p)) : 0, scale: 1 + 2.2 * ((p * 3) % 1) },
      flash: st ? 0.55 * st * (ss(0.05, 0.08, p) * (1 - ss(0.08, 0.17, p)) + 0.6 * ss(0.19, 0.21, p) * (1 - ss(0.21, 0.32, p))) : 0
    };
  }
  return { look, lookKey, css, rng, noise, shape, colour, LAYERS, MS, TOP, start, drop, frame };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKDIVE;
