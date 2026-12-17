/* AR looks: how the walking line is drawn over the camera in the AR view, with everyday and seasonal styles.
 * No DOM, no park data. The caller passes a CanvasRenderingContext2D and a projector pr(x, y, h) that turns a map point
 * (metres, x east, y south) at h metres above the ground into screen pixels [sx, sy, depth] or null when it is off camera.
 * The route body is the person's route colour (red unless they pick another); decorations and edges never use red.
 * Animations take t (seconds); the caller holds t still when the view is idle or reduced motion is on.
 * Same code for the AR view, the picker tiles in My day and the mobile apps. Unit tests: tests/test_arlooks.mjs.
 */
const PARKARLOOK = (() => {
const TAU = Math.PI * 2;
const ROUTE = 'rgba(224,52,43,.8)';   // the route colour, shared with the map
/* Route colours the person can pick (My day > Route and AR; Sergiy 2026-12-16). Red stays the default.
 * hex is the map line; the AR ribbon uses it at 80% opacity; ink is text on it. */
const ROUTES = [
  { id: 'red', name: 'Red', hex: '#e0342b', ink: '#fff' },
  { id: 'magenta', name: 'Magenta', hex: '#e8318f', ink: '#fff' },
  { id: 'lime', name: 'Lime', hex: '#9be22d', ink: '#10200a' },
  { id: 'sky', name: 'Sky', hex: '#2fb8f4', ink: '#04161f' },
  { id: 'white', name: 'White', hex: '#f4f4f6', ink: '#111' }
];
const routeOf = id => ROUTES.find(r => r.id === id) || ROUTES[0];
const rgba = (hex, a) => { const n = parseInt(hex.slice(1), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`; };
const routeFill = id => !id || id === 'red' ? ROUTE : rgba(routeOf(id).hex, 0.8);
const HALF = 0.18;                    // ribbon half width, metres: a slim line (36 cm), not a carpet across the view (Sergiy, 2026-12-14)
const hash = (k, s) => { const v = Math.sin(k * 127.1 + (s || 0) * 311.7) * 43758.5453; return v - Math.floor(v); };

// Point and direction at distance s (metres from the viewer) along the resampled route pts [[x, y, s]]
function at(pts, s) {
  if (!pts.length || s < pts[0][2] || s > pts[pts.length - 1][2]) return null;
  let i = 0; while (i < pts.length - 2 && pts[i + 1][2] < s) i++;
  const a = pts[i], b = pts[Math.min(pts.length - 1, i + 1)], L = (b[2] - a[2]) || 1, f = Math.max(0, Math.min(1, (s - a[2]) / L));
  let dx = b[0] - a[0], dy = b[1] - a[1], d = Math.hypot(dx, dy);
  if (d < 1e-6 && i > 0) { dx = a[0] - pts[i - 1][0]; dy = a[1] - pts[i - 1][1]; d = Math.hypot(dx, dy); }
  d = d || 1;
  return { x: a[0] + (b[0] - a[0]) * f, y: a[1] + (b[1] - a[1]) * f, ux: dx / d, uy: dy / d };
}
// Visit spots every `gap` metres that stay put on the ground (anchored to the whole path via g.at), shifted by `drift`
function each(g, gap, drift, from, to, fn) {
  const last = g.pts.length ? g.pts[g.pts.length - 1][2] : 0, A = g.at || 0;
  let k = Math.ceil((A + from - drift) / gap);
  for (;; k++) { const s = k * gap + drift - A; if (s > Math.min(to, last)) break; const p = at(g.pts, s); if (p) fn(p, s, k); }
}
// A flat shape lying on the ground: pts as [forward, left] metres around a route spot. Returns projected points or null.
function flat(g, p, shape, h) {
  const out = []; const lx = p.uy, ly = -p.ux;               // left of the walking direction (map y points south)
  for (const [f, l] of shape) { const q = g.pr(p.x + p.ux * f + lx * l, p.y + p.uy * f + ly * l, h || 0); if (!q) return null; out.push(q); }
  return out;
}
const path = (ctx, q, close) => { ctx.beginPath(); q.forEach((v, i) => i ? ctx.lineTo(v[0], v[1]) : ctx.moveTo(v[0], v[1])); if (close) ctx.closePath(); };
const px = (g, z, k) => Math.max(1.5, Math.min(9, k / z)) * (g.px || 1);   // stroke width that shrinks with distance
const ring = (n, rx, ry, f0, wob) => Array.from({ length: n }, (_, i) => { const a = i / n * TAU, r = 1 + (wob ? wob(a) : 0); return [f0 + Math.cos(a) * rx * r, Math.sin(a) * ry * r]; });

// The ribbon: red body, edges in the look's colours
function ribbon(ctx, g, L) {
  const P = g.pts, Ls = [], Rs = [];
  for (let i = 0; i < P.length; i++) {
    const a = P[Math.max(0, i - 1)], b = P[Math.min(P.length - 1, i + 1)], dx = b[0] - a[0], dy = b[1] - a[1], d = Math.hypot(dx, dy) || 1, nx = -dy / d * HALF, ny = dx / d * HALF;
    Ls.push(g.pr(P[i][0] + nx, P[i][1] + ny, 0)); Rs.push(g.pr(P[i][0] - nx, P[i][1] - ny, 0));
  }
  const runs = []; let run = [];
  for (let i = 0; i < P.length; i++) { if (Ls[i] && Rs[i]) run.push(i); else { if (run.length > 1) runs.push(run); run = []; } }
  if (run.length > 1) runs.push(run);
  for (const r of runs) {
    ctx.beginPath(); r.forEach((k, j) => j ? ctx.lineTo(Ls[k][0], Ls[k][1]) : ctx.moveTo(Ls[k][0], Ls[k][1]));
    for (let j = r.length - 1; j >= 0; j--) ctx.lineTo(Rs[r[j]][0], Rs[r[j]][1]);
    ctx.closePath(); ctx.fillStyle = routeFill(g.route); ctx.fill();
  }
  const e = L.edge; ctx.save(); ctx.lineJoin = 'round'; ctx.lineCap = 'round';
  if (e.glow) { ctx.shadowColor = e.glow; ctx.shadowBlur = (g.night ? 16 : 10) * (g.px || 1); }
  for (const side of [Ls, Rs]) for (const r of runs) {
    ctx.beginPath(); r.forEach((k, j) => j ? ctx.lineTo(side[k][0], side[k][1]) : ctx.moveTo(side[k][0], side[k][1]));
    ctx.strokeStyle = e.col; ctx.lineWidth = e.w * (g.px || 1); ctx.stroke();
    if (e.col2) { ctx.strokeStyle = e.col2; ctx.lineWidth = e.w * 0.4 * (g.px || 1); ctx.stroke(); }
  }
  ctx.restore();
}

// Decorations ----------------------------------------------------------------------------------------------------
const CHEV = [[0.18, 0], [-0.1, 0.17], [-0.1, -0.17]];
function chevrons(ctx, g, col, glow) {
  ctx.save(); ctx.strokeStyle = col; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  if (glow) { ctx.shadowColor = glow; ctx.shadowBlur = 8 * (g.px || 1); }
  each(g, 3, (g.t * 1.4) % 3, 1.5, 40, p => { const q = flat(g, p, CHEV); if (!q) return; ctx.lineWidth = px(g, q[0][2], 16); ctx.beginPath(); ctx.moveTo(q[1][0], q[1][1]); ctx.lineTo(q[0][0], q[0][1]); ctx.lineTo(q[2][0], q[2][1]); ctx.stroke(); });
  ctx.restore();
}
function classic(ctx, g) { chevrons(ctx, g, '#fff'); }

// Neon: glowing cyan edges and pulses of light running ahead along the line
function glow(ctx, g) {
  ctx.save(); if (g.night) ctx.globalCompositeOperation = 'lighter';
  ctx.shadowColor = 'rgba(90,240,255,1)'; ctx.shadowBlur = 14 * (g.px || 1);
  each(g, 3.5, (g.t * 3.2) % 3.5, 1, 45, p => { const q = flat(g, p, [[0.6, 0], [0, 0.08], [-0.6, 0], [0, -0.08]]); if (!q) return; path(ctx, q, true); ctx.fillStyle = 'rgba(235,253,255,.95)'; ctx.fill(); });
  ctx.restore();
}

// Footsteps: left-right footprints along the line (a sole and a heel each); a soft brightness wave walks ahead of you
const SOLE = ring(12, 0.12, 0.075, 0.13, a => (Math.cos(a) > 0 ? 0.12 * Math.cos(a) : 0)), HEEL = ring(10, 0.07, 0.06, -0.08);
function steps(ctx, g) {
  ctx.save();
  each(g, 1, 0, 1, 30, (p, s, k) => {
    const side = k % 2 ? 0.08 : -0.08, tilt = k % 2 ? 0.12 : -0.12, c = Math.cos(tilt), sn = Math.sin(tilt);
    const ph = (((s - g.t * 1.3) % 6) + 6) % 6, wave = g.t ? Math.max(0, 1 - ph / 1.6) : 0;
    ctx.fillStyle = `rgba(255,255,255,${0.62 + 0.33 * wave})`;
    for (const sh of [SOLE, HEEL]) { const q = flat(g, p, sh.map(([f, l]) => [(f * c - l * sn) * 0.6, (f * sn + l * c) * 0.6 + side])); if (q) { path(ctx, q, true); ctx.fill(); } }
  });
  ctx.restore();
}

// 4-point twinkle star centred on a screen point
function twinkle(ctx, x, y, r, col) { ctx.fillStyle = col; ctx.beginPath(); for (let i = 0; i < 8; i++) { const a = i / 8 * TAU - Math.PI / 2, rr = i % 2 ? r * 0.28 : r; ctx.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr); } ctx.closePath(); ctx.fill(); }
// Stardust: golden chevrons with sparkles twinkling over the line
function stardust(ctx, g) {
  chevrons(ctx, g, '#ffe08a', 'rgba(255,205,90,.9)');
  ctx.save(); if (g.night) ctx.globalCompositeOperation = 'lighter';
  each(g, 1.1, 0, 1, 30, (p, s, k) => {
    const l = (hash(k) - 0.5) * 0.7, q = g.pr(p.x + p.uy * l, p.y - p.ux * l, 0.05 + hash(k, 2) * 0.5); if (!q) return;
    const tw = 0.5 + 0.5 * Math.sin(g.t * (2 + hash(k, 3) * 3) + k), r = Math.max(2, Math.min(11, 26 / q[2])) * (g.px || 1) * (0.6 + 0.6 * tw);
    twinkle(ctx, q[0], q[1], r, k % 3 ? `rgba(255,236,170,${0.5 + 0.5 * tw})` : `rgba(214,200,255,${0.5 + 0.5 * tw})`);
  });
  ctx.restore();
}

// Snowfall: snowflakes lying on the line, frosted edges, a little snow falling over the view
function flakeAt(ctx, q, r, a) { ctx.beginPath(); for (let i = 0; i < 3; i++) { const t = a + i * Math.PI / 3, c = Math.cos(t) * r, s = Math.sin(t) * r * 0.55; ctx.moveTo(q[0] - c, q[1] - s); ctx.lineTo(q[0] + c, q[1] + s); } ctx.stroke(); }
function snow(ctx, g) {
  ctx.save(); ctx.strokeStyle = '#f4fbff'; ctx.lineCap = 'round'; ctx.shadowColor = 'rgba(170,215,255,.9)'; ctx.shadowBlur = 6 * (g.px || 1);
  each(g, 3, (g.t * 1.4) % 3, 1.5, 40, (p, s, k) => { const q = g.pr(p.x, p.y, 0); if (!q) return; const r = Math.max(3, Math.min(24, 55 / q[2])) * (g.px || 1); ctx.lineWidth = Math.max(1.2, r / 7); flakeAt(ctx, q, r, k * 0.4); });
  ctx.restore();
}
function fallSnow(ctx, o) {
  const n = Math.round(22 * (o.px || 1) + 6); ctx.save(); ctx.fillStyle = 'rgba(255,255,255,.75)';
  for (let i = 0; i < n; i++) { const sp = 20 + hash(i, 1) * 30, x = (hash(i) * o.w + Math.sin(o.t * 0.7 + i) * 12 * (o.px || 1) + o.w) % o.w, y = (hash(i, 2) * (o.h + 20) + o.t * sp * (o.px || 1)) % (o.h + 20) - 10;
    ctx.beginPath(); ctx.arc(x, y, (1 + hash(i, 4) * 2.2) * (o.px || 1), 0, TAU); ctx.fill(); }
  ctx.restore();
}

// Holiday lights: strings of bulbs along both edges, chasing gold, green, blue and white (no red bulbs)
const BULBS = ['255,205,80', '80,230,140', '90,150,255', '255,250,235'];
function lights(ctx, g) {
  chevrons(ctx, g, '#fff');
  ctx.save(); if (g.night) ctx.globalCompositeOperation = 'lighter';
  for (const side of [1, -1]) each(g, 1, 0, 0.8, 35, (p, s, k) => {
    const l = side * (HALF + 0.05), q = g.pr(p.x + p.uy * l, p.y - p.ux * l, 0.06); if (!q) return;
    const c = BULBS[((k % 4) + 4 + (side > 0 ? 0 : 2)) % 4], on = g.t ? 0.55 + 0.45 * Math.sin(g.t * 3 - k * 0.9) : 1, r = Math.max(2, Math.min(9, 22 / q[2])) * (g.px || 1);
    const gl = ctx.createRadialGradient(q[0], q[1], 0, q[0], q[1], r * 3); gl.addColorStop(0, `rgba(${c},${0.55 * on})`); gl.addColorStop(1, `rgba(${c},0)`);
    ctx.fillStyle = gl; ctx.beginPath(); ctx.arc(q[0], q[1], r * 3, 0, TAU); ctx.fill();
    ctx.fillStyle = `rgba(${c},${0.6 + 0.4 * on})`; ctx.beginPath(); ctx.arc(q[0], q[1], r, 0, TAU); ctx.fill();
  });
  ctx.restore();
}

// Sparkler stars: white stars with a blue rim along the line, little sparkles beside them
const STAR = Array.from({ length: 10 }, (_, i) => { const a = i / 10 * TAU, r = i % 2 ? 0.08 : 0.2; return [Math.cos(a) * r, Math.sin(a) * r]; });
function stars(ctx, g) {
  ctx.save(); ctx.lineJoin = 'round';
  each(g, 3, (g.t * 1.4) % 3, 1.5, 40, (p, s, k) => {
    const q = flat(g, p, STAR); if (!q) return; path(ctx, q, true); ctx.fillStyle = '#fff'; ctx.fill(); ctx.strokeStyle = '#3d6bff'; ctx.lineWidth = px(g, q[0][2], 10); ctx.stroke();
    const tw = g.t ? 0.5 + 0.5 * Math.sin(g.t * 5 + k * 1.7) : 1, sp = g.pr(p.x + p.uy * 0.4, p.y - p.ux * 0.4, 0.15); if (sp) twinkle(ctx, sp[0], sp[1], Math.max(2, Math.min(10, 22 / sp[2])) * (g.px || 1) * tw, `rgba(200,220,255,${tw})`);
  });
  ctx.restore();
}

// Falling leaves: autumn leaves resting on the line (they stay put as you walk), a few drifting down
// a maple-like leaf: five pointed lobes with notches between, the middle lobe pointing forward
const LEAF = Array.from({ length: 20 }, (_, i) => { const a = i / 20 * TAU, r = i % 4 === 0 ? 0.26 : i % 4 === 2 ? 0.12 : 0.19; return [Math.cos(a) * r, Math.sin(a) * r * 0.95]; });
const LEAFC = ['240,150,40', '255,195,77', '196,120,40', '230,170,60'];
function leaves(ctx, g) {
  chevrons(ctx, g, '#fff4dc');
  ctx.save();
  each(g, 1.3, 0, 1, 35, (p, s, k) => {
    if (hash(k, 7) < 0.25) return; const l = (hash(k) - 0.5) * 0.4, a = hash(k, 5) * TAU, ca = Math.cos(a), sa = Math.sin(a);
    const q = flat(g, { x: p.x + p.uy * l, y: p.y - p.ux * l, ux: p.ux, uy: p.uy }, LEAF.map(([f, w]) => [(f * ca - w * sa) * 0.6, (f * sa + w * ca) * 0.6])); if (!q) return;
    path(ctx, q, true); ctx.fillStyle = `rgba(${LEAFC[k % 4]},.92)`; ctx.fill();
  });
  ctx.restore();
}
function fallLeaves(ctx, o) {
  ctx.save();
  for (let i = 0; i < 6; i++) { const z = o.px || 1, x = (hash(i, 9) * o.w + Math.sin(o.t * 0.6 + i * 2) * 30 * z + o.w) % o.w, y = (hash(i, 8) * (o.h + 40) + o.t * (18 + 10 * hash(i, 3)) * z) % (o.h + 40) - 20, r = (6 + hash(i, 6) * 4) * z, a = o.t * 0.8 + i;
    ctx.save(); ctx.translate(x, y); ctx.rotate(a); ctx.scale(1, 0.75 + 0.25 * Math.sin(o.t * 2 + i)); path(ctx, LEAF.map(([f, w]) => [f / 0.3 * r, w / 0.3 * r]), true); ctx.fillStyle = `rgba(${LEAFC[i % 4]},.8)`; ctx.fill(); ctx.restore(); }
  ctx.restore();
}

// Pumpkin path: little jack-o'-lanterns flickering along the line, purple glowing edges
function pumpkins(ctx, g) {
  ctx.save();
  each(g, 3, (g.t * 1.4) % 3, 1.5, 40, (p, s, k) => {
    const q = g.pr(p.x, p.y, 0.12); if (!q) return; const r = Math.max(3, Math.min(18, 45 / q[2])) * (g.px || 1), fl = g.t ? 0.75 + 0.25 * Math.sin(g.t * 11 + k * 3) * Math.sin(g.t * 7 + k) : 1, x = q[0], y = q[1];
    ctx.save(); if (g.night) ctx.globalCompositeOperation = 'lighter';
    const gl = ctx.createRadialGradient(x, y, 0, x, y, r * 2.4); gl.addColorStop(0, `rgba(255,170,40,${0.5 * fl})`); gl.addColorStop(1, 'rgba(255,150,30,0)'); ctx.fillStyle = gl; ctx.beginPath(); ctx.arc(x, y, r * 2.4, 0, TAU); ctx.fill(); ctx.restore();
    const b = ctx.createRadialGradient(x - r * 0.3, y - r * 0.3, r * 0.1, x, y, r); b.addColorStop(0, '#ffb347'); b.addColorStop(1, '#e07a10');
    ctx.fillStyle = b; ctx.beginPath(); ctx.ellipse(x, y, r, r * 0.82, 0, 0, TAU); ctx.fill();
    ctx.fillStyle = '#8aa83c'; ctx.fillRect(x - r * 0.1, y - r * 1.05, r * 0.2, r * 0.3);
    ctx.fillStyle = `rgba(255,236,150,${fl})`; for (const sx of [-1, 1]) { ctx.beginPath(); ctx.moveTo(x + sx * r * 0.45, y - r * 0.05); ctx.lineTo(x + sx * r * 0.2, y - r * 0.05); ctx.lineTo(x + sx * r * 0.32, y - r * 0.32); ctx.closePath(); ctx.fill(); }
    ctx.beginPath(); ctx.moveTo(x - r * 0.45, y + r * 0.2); ctx.lineTo(x + r * 0.45, y + r * 0.2); ctx.lineTo(x, y + r * 0.48); ctx.closePath(); ctx.fill();
  });
  ctx.restore();
}

// Minimal: just the line, nothing on it
function minimal() {}

// Bubbles: soap bubbles drifting up beside the line and popping back to the ground
function bubbles(ctx, g) {
  ctx.save(); if (g.night) ctx.globalCompositeOperation = 'lighter';
  each(g, 1.4, 0, 1, 30, (p, s, k) => {
    const side = (hash(k) - 0.5) * 1.2, rise = ((g.t * (0.25 + 0.2 * hash(k, 2)) + hash(k, 3)) % 1), hgt = 0.1 + rise * 1.4;
    const q = g.pr(p.x + p.uy * side, p.y - p.ux * side, hgt); if (!q) return;
    const r = Math.max(3, Math.min(30, (40 + 30 * hash(k, 4)) / q[2])) * (g.px || 1), a = g.t ? Math.min(1, (1 - rise) * 3) : 1, c = k % 2 ? '120,235,255' : '200,170,255';
    const gr = ctx.createRadialGradient(q[0] - r * 0.35, q[1] - r * 0.35, r * 0.1, q[0], q[1], r); gr.addColorStop(0, `rgba(255,255,255,${0.5 * a})`); gr.addColorStop(0.7, `rgba(${c},${0.12 * a})`); gr.addColorStop(1, `rgba(${c},${0.55 * a})`);
    ctx.fillStyle = gr; ctx.beginPath(); ctx.arc(q[0], q[1], r, 0, TAU); ctx.fill();
  });
  ctx.restore();
}

// Ghost trail: friendly little ghosts floating beside the line, bobbing as they keep you company
function ghosts(ctx, g) {
  ctx.save();
  each(g, 5, 0, 2.5, 40, (p, s, k) => {
    const side = k % 2 ? 1.3 : -1.3, bob = g.t ? Math.sin(g.t * 2 + k) * 0.12 : 0, q = g.pr(p.x + p.uy * side, p.y - p.ux * side, 0.9 + bob); if (!q) return;
    const r = Math.max(5, Math.min(40, 70 / q[2])) * (g.px || 1), x = q[0], y = q[1], sw = g.t ? Math.sin(g.t * 3 + k) : 0;
    ctx.save(); ctx.shadowColor = 'rgba(170,140,255,.9)'; ctx.shadowBlur = r * 0.6;
    ctx.fillStyle = 'rgba(248,246,255,.92)'; ctx.beginPath(); ctx.arc(x, y, r, Math.PI, 0); ctx.lineTo(x + r, y + r * 1.1);
    for (let i = 4; i >= 0; i--) { const wx = x - r + i * r / 2; ctx.quadraticCurveTo(wx + r / 4, y + r * (i % 2 ? 1.35 : 0.95) + sw * r * 0.1, wx, y + r * 1.1); }
    ctx.closePath(); ctx.fill(); ctx.restore();
    ctx.fillStyle = '#2a1f4a'; for (const ex of [-0.35, 0.35]) { ctx.beginPath(); ctx.ellipse(x + ex * r, y - r * 0.1, r * 0.13, r * 0.2, 0, 0, TAU); ctx.fill(); }
  });
  ctx.restore();
}

// Looks. chip = background of the labels over the camera, ring = guide ring and destination post, label = destination tag
const LIST = [
  { id: 'classic', name: 'Classic', draw: classic, edge: { col: 'rgba(255,255,255,.75)', w: 2 }, chip: 'rgba(10,15,36,.72)', ring: '#ffffff', label: 'rgba(10,15,36,.85)' },
  { id: 'neon', name: 'Neon glow', draw: glow, edge: { col: 'rgba(120,240,255,.95)', w: 3, glow: 'rgba(60,220,255,1)', col2: '#f0feff' }, chip: 'rgba(8,16,40,.72)', ring: '#7cf3ff', label: 'rgba(8,16,40,.85)' },
  { id: 'minimal', name: 'Minimal', draw: minimal, edge: { col: 'rgba(255,255,255,.85)', w: 1.5 }, chip: 'rgba(10,15,36,.72)', ring: '#ffffff', label: 'rgba(10,15,36,.85)' },
  { id: 'steps', name: 'Footsteps', draw: steps, edge: { col: 'rgba(255,255,255,.6)', w: 1.5 }, chip: 'rgba(10,15,36,.72)', ring: '#ffffff', label: 'rgba(10,15,36,.85)' },
  { id: 'stardust', name: 'Stardust', draw: stardust, edge: { col: 'rgba(255,214,110,.9)', w: 2.5, glow: 'rgba(255,200,80,.8)' }, chip: 'rgba(36,22,70,.72)', ring: '#ffd45a', label: 'rgba(36,22,70,.85)' },
  { id: 'bubbles', name: 'Bubbles', draw: bubbles, edge: { col: 'rgba(150,235,255,.85)', w: 2 }, chip: 'rgba(10,30,60,.72)', ring: '#9eeeff', label: 'rgba(10,30,60,.85)' },
  { id: 'snow', name: 'Snowfall', draw: snow, over: fallSnow, edge: { col: 'rgba(240,250,255,.95)', w: 4, glow: 'rgba(160,210,255,.9)' }, chip: 'rgba(18,36,72,.72)', ring: '#dff1ff', label: 'rgba(18,36,72,.85)', season: ['winter'] },
  { id: 'lights', name: 'Holiday lights', draw: lights, edge: { col: 'rgba(30,40,60,.8)', w: 1.5 }, chip: 'rgba(16,24,56,.72)', ring: '#ffd45a', label: 'rgba(16,24,56,.85)', season: ['winter'] },
  { id: 'stars', name: 'Sparkler stars', draw: stars, edge: { col: 'rgba(255,255,255,.9)', w: 3, col2: '#3d6bff' }, chip: 'rgba(14,26,80,.72)', ring: '#ffffff', label: 'rgba(14,26,80,.85)', season: ['patriotic', 'civic'] },
  { id: 'leaves', name: 'Falling leaves', draw: leaves, over: fallLeaves, edge: { col: 'rgba(255,200,110,.85)', w: 2 }, chip: 'rgba(58,34,14,.72)', ring: '#ffc34d', label: 'rgba(58,34,14,.85)', season: ['autumn'] },
  { id: 'pumpkins', name: 'Pumpkin path', draw: pumpkins, edge: { col: 'rgba(190,150,255,.95)', w: 3, glow: 'rgba(150,100,255,1)' }, chip: 'rgba(40,18,70,.74)', ring: '#c7a6ff', label: 'rgba(40,18,70,.88)', season: ['halloween'] },
  { id: 'ghosts', name: 'Ghost trail', draw: ghosts, edge: { col: 'rgba(220,210,255,.9)', w: 2.5, glow: 'rgba(160,120,255,.9)' }, chip: 'rgba(34,20,64,.74)', ring: '#e6dcff', label: 'rgba(34,20,64,.88)', season: ['halloween'] },
];
const BY = Object.fromEntries(LIST.map(m => [m.id, m]));
const DEFAULT = 'classic';

// Which look to show: the person's pick, or with Seasonal on, a look for the active season or holiday
// (season = PLANSETUP.seasonFor result {id, style}). Same rule as the seasonal location markers:
// Christmas Eve and Day bring the holiday lights (the sleigh marker), other winter days snowfall (the snowman).
function pick(pref, season) {
  const own = BY[pref && pref.id] ? pref.id : DEFAULT;
  if (!pref || pref.seasonal === false || !season || !season.style) return own;
  if (BY[own].season && BY[own].season.includes(season.style)) return own;
  if (season.style === 'winter') return /christmas/i.test(season.id || '') ? 'lights' : 'snow';
  const m = LIST.find(m => m.season && m.season.includes(season.style));
  return m ? m.id : own;
}

// Draw the route ribbon and its decorations. g: {pts: [[x, y, s]], at, pr(x, y, h), t, night, alpha, px, route (a ROUTES id)}
function draw(ctx, id, g) {
  const L = BY[id] || BY[DEFAULT]; if (!g.pts || g.pts.length < 2 || !(g.alpha > 0)) return;
  g = Object.assign({ t: 0, px: 1 }, g);
  ctx.save(); ctx.globalAlpha = g.alpha; ribbon(ctx, g, L); L.draw(ctx, g); ctx.restore();
}
// Screen-wide touches (falling snow, leaves) drawn over the camera. o: {w, h, t, px}
function overlay(ctx, id, o) { const L = BY[id] || BY[DEFAULT]; if (L.over) L.over(ctx, Object.assign({ t: 0, px: 1 }, o)); }
// Colours for the labels and guide ring around the AR view
function chrome(id) { const L = BY[id] || BY[DEFAULT]; return { chip: L.chip, ring: L.ring, label: L.label }; }

// A small still of a look for the picker: a curving walk seen from eye height. Same drawing as the AR view.
function preview(ctx, id, W, H, t, night, route) {
  const sky = ctx.createLinearGradient(0, 0, 0, H);
  if (night) { sky.addColorStop(0, '#0b1328'); sky.addColorStop(0.36, '#1b2540'); sky.addColorStop(0.37, '#252b38'); sky.addColorStop(1, '#3a404c'); }
  else { sky.addColorStop(0, '#9ec5ef'); sky.addColorStop(0.36, '#d7e6f5'); sky.addColorStop(0.37, '#b9b4aa'); sky.addColorStop(1, '#8f8a82'); }
  ctx.fillStyle = sky; ctx.fillRect(0, 0, W, H);
  const pts = [], R = 9; let s = 0;
  for (let i = 0; i <= 40; i++) { let x, y; if (i <= 4) { x = 0; y = -i; } else { const a = (i - 4) / R; x = R - R * Math.cos(a); y = -4 - R * Math.sin(a); if (a > Math.PI * 0.6) break; } if (pts.length) s += Math.hypot(x - pts[pts.length - 1][0], y - pts[pts.length - 1][1]); pts.push([x, y, s]); }
  const HZ = 0.36, pitch = 0.42, f = W * 0.9, cp = Math.cos(pitch), sp = Math.sin(pitch), cy = H * HZ + Math.tan(pitch) * f;
  const pr = (x, y, h) => { const e = x, n = -y + 1.2, u = h - 1.5, z = n * cp - u * sp, v = n * sp + u * cp; if (z < 0.5) return null; return [W / 2 + e / z * f, cy - v / z * f, z]; };
  draw(ctx, id, { pts, at: 0, pr, t: t || 0, night, alpha: 1, px: W / 220, route });
  overlay(ctx, id, { w: W, h: H, t: t || 0, px: W / 220 });
}

return { LIST: LIST.map(({ id, name, season }) => ({ id, name, seasonal: !!season, season: season || null })), DEFAULT, ROUTE, ROUTES, routeOf, routeFill, HALF, pick, draw, overlay, chrome, preview, has: id => !!BY[id] };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKARLOOK;
