/* Day planner core: pure functions, no DOM, no park data.
 * Shared by the web app and the mobile apps; unit-tested in tests/test_planner.mjs.
 *
 * Times are minutes after midnight in the park's time zone. Distances are metres.
 * A "stop state" describes one remaining stop:
 *   ride: { typ, dur, base? }   typ = typical wait, dur = ride minutes,
 *                               base = { w, at } posted wait w at minute at (live data)
 *   show: { show: { list: [start minutes], est }, dur }
 *   meal: { food: true, dur, win?, at?, typ?, base? }
 *                               win = [from, to] minutes to eat in (defaults to o.lunch),
 *                               at = reservation minute (a fixed time, like a show),
 *                               typ/base = expected minutes in line to order or be seated
 */
const PLANNER = (function () {
  const WALK_M_PER_MIN = 65;
  const RES_GRACE = 10; // minutes late for a reservation before the plan counts it as missed

  // Typical-day crowd multiplier at minute T, from a park's [[minute, factor], ...] curve.
  function crowdM(curve, T) {
    if (!curve || !curve.length) return 1;
    if (T <= curve[0][0]) return curve[0][1];
    for (let i = 1; i < curve.length; i++) if (T <= curve[i][0]) {
      const a = curve[i - 1], b = curve[i];
      return a[1] + (b[1] - a[1]) * (T - a[0]) / (b[0] - a[0]);
    }
    return curve[curve.length - 1][1];
  }

  // Expected standby wait for a ride joined at minute T.
  function waitAt(st, T, crowd, curve) {
    if (st.base) return Math.max(0, st.base.w * crowdM(curve, T) / Math.max(0.3, crowdM(curve, st.base.at)));
    if (st.typ === undefined || st.typ === null) return 0;
    return st.typ * crowdM(curve, T) * (crowd ? 0.6 + 0.08 * crowd : 1);
  }

  /* Beam search over the order of the remaining stops, finishing soonest.
   * o = {
   *   todo: [key],            stops to order (any keys: numbers or strings)
   *   st: { key: state },     see above
   *   from: key => metres,    walking distance from the current position to a stop
   *   walk: (a, b) => metres, walking distance between two stops
   *   T0, crowd, walkF,       start minute, crowd level 1-10 or null, walking slow-down factor
   *   close, lunch: [a, b],   park close minute, lunch window
   *   curve, beam, keepNext   crowd curve, beam width, current next stop to keep unless 8+ min better
   * }
   * Returns { seq: [key], det: [{ arr, wait, start, end, walk, wm, pen }] } aligned with seq.
   */
  function plan(o) {
    const st = o.st, curve = o.curve, crowd = o.crowd, walkF = o.walkF || 1;
    const close = o.close, L0 = o.lunch[0], L1 = o.lunch[1];
    const todo = o.todo.slice();
    const evalStep = (pos, t, k, first) => {
      const wm = (first ? o.from(k) : o.walk(pos, k)) * walkF; const walk = wm / WALK_M_PER_MIN;
      let arr = t + walk, wait = 0, dur = 0, pen = 0, start = arr; const s = st[k];
      if (s.show) {
        start = null; for (const v of s.show.list) if (v >= arr + 8) { start = v; break; }
        if (start === null) { start = arr; pen += 180; }
        wait = start - arr; dur = s.dur || 25;
      } else if (s.food && typeof s.at === 'number') {
        // reservation: wait for the booked time; arriving late risks losing the table
        start = Math.max(arr, s.at); wait = start - arr; dur = s.dur || 40;
        if (arr > s.at + RES_GRACE) pen += 300 + (arr - s.at) * 6;
      } else if (s.food) {
        const w0 = s.win ? s.win[0] : L0, w1 = s.win ? s.win[1] : L1;
        dur = s.dur || 40; if (arr < w0) pen += (w0 - arr) * 1.2; if (arr > w1) pen += (arr - w1) * 1.2;
        wait = waitAt(s, arr, crowd, curve);
      } else { wait = waitAt(s, arr, crowd, curve); dur = s.dur || 6; }
      const fixedStart = s.show || (s.food && typeof s.at === 'number');
      const end = start + (fixedStart ? 0 : wait) + dur; if (end > close) pen += (end - close) * 6;
      return { arr, wait, start, end, walk, wm, pen };
    };
    const rest = (seq, end) => {
      let h = 0;
      for (const k of todo) {
        if (seq.includes(k)) continue; const s = st[k];
        if (s.food && typeof s.at === 'number') { h += (s.dur || 40) + (end > s.at + RES_GRACE ? 300 : 0); continue; }
        if (s.food) { const w1 = s.win ? s.win[1] : L1; h += (s.dur || 40) + waitAt(s, end, crowd, curve) + (end > w1 ? (end - w1) * 1.2 : 0); continue; }
        if (s.show) { const last = s.show.list[s.show.list.length - 1]; h += 30 + (end + 8 > last ? 180 : 0); continue; }
        h += waitAt(s, end, crowd, curve) + (s.dur || 6) + 3;
      }
      return h;
    };
    let beam = [{ seq: [], t: o.T0, pos: null, pen: 0, h: 0, det: [] }]; const B = o.beam || 260;
    for (let d = 0; d < todo.length; d++) {
      const nb = [];
      for (const s of beam) for (const k of todo) {
        if (s.seq.includes(k)) continue;
        const e = evalStep(s.pos, s.t, k, s.seq.length === 0); const seq = s.seq.concat(k);
        nb.push({ seq, t: e.end, pos: k, pen: s.pen + e.pen, h: rest(seq, e.end), det: s.det.concat(e) });
      }
      nb.sort((a, b) => (a.t + a.pen + a.h) - (b.t + b.pen + b.h)); beam = nb.slice(0, B);
    }
    let best = beam[0] || { seq: [], det: [], t: o.T0, pen: 0 };
    // stability: keep the current next stop unless switching saves 8+ minutes
    if (o.keepNext !== undefined && best.seq.length && best.seq[0] !== o.keepNext && todo.includes(o.keepNext)) {
      const keep = beam.filter(b => b.seq[0] === o.keepNext).sort((a, b) => (a.t + a.pen) - (b.t + b.pen))[0];
      if (keep && (keep.t + keep.pen) - (best.t + best.pen) < 8) best = keep;
    }
    return { seq: best.seq, det: best.det };
  }

  return { WALK_M_PER_MIN, RES_GRACE, crowdM, waitAt, plan };
})();
if (typeof module === 'object' && module.exports) module.exports = PLANNER;
