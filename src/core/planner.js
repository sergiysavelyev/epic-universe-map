/* Day planner core: pure functions, no DOM, no park data.
 * Shared by the web app and the mobile apps; unit-tested in tests/test_planner.mjs.
 *
 * Times are minutes after midnight in the park's time zone. Distances are metres.
 * A "stop state" describes one remaining stop:
 *   ride: { typ, dur, base?, fc?, outdoor?, availFrom? }
 *         typ = typical wait, dur = ride minutes,
 *         base = { w, at }: posted wait w at minute at (live data)
 *         pace = how the day's real lines compare with the posted ones (1 = as posted, 1.3 = 30 % slower), from the visitor's own timing
 *         fc = [[minute, wait], ...]: the park's own wait forecast for today, when the feed has one
 *         outdoor = closes for lightning, so storm risk counts against it
 *         availFrom = minute it is expected back (it is down now); the plan won't count on it earlier
 *         until = last minute to join it (it closes before the park does)
 *         win = [from, to]: a booked return window; arriving early means waiting for it, arriving late loses it
 *         line = minutes in the pass line, used with win instead of the regular wait
 *   show: { show: { list: [start minutes], est }, dur, lead? }   lead = minutes to be there before the start (default 8)
 *   meal: { food: true, dur, win?, at?, typ?, base? }
 *                               win = [from, to] minutes to eat in (defaults to o.lunch),
 *                               at = reservation minute (a fixed time, like a show),
 *                               typ/base = expected minutes in line to order or be seated
 */
const PLANNER = (function () {
  const WALK_M_PER_MIN = 65;
  const LATE = 400;     // cost of reaching a stop after it closed for the day (more than any detour)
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

  // Linear interpolation in a [[minute, value], ...] table, clamped at the ends.
  function interp(tab, T) {
    if (T <= tab[0][0]) return tab[0][1];
    for (let i = 1; i < tab.length; i++) if (T <= tab[i][0]) {
      const a = tab[i - 1], b = tab[i]; return a[1] + (b[1] - a[1]) * (T - a[0]) / ((b[0] - a[0]) || 1);
    }
    return tab[tab.length - 1][1];
  }

  // Expected standby wait for a ride joined at minute T.
  // With the park's forecast: forecast at T, shifted by how far the posted wait is off the forecast now.
  function waitAt(st, T, crowd, curve) {
    const w = waitRaw(st, T, crowd, curve);
    return st.pace > 0 && st.pace !== 1 ? w * st.pace : w;
  }
  function waitRaw(st, T, crowd, curve) {
    if (st.fc && st.fc.length) {
      const f = interp(st.fc, T);
      if (st.base) { const f0 = interp(st.fc, st.base.at); return Math.max(0, f + (st.base.w - f0) * Math.max(0, 1 - Math.abs(T - st.base.at) / 180)); }
      return Math.max(0, f);
    }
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
   *   risk: T => 0..1         chance outdoor rides are closed for weather at minute T (optional)
   *   stormMin                expected minutes lost when an outdoor ride is closed on arrival (default 40)
   *   startKey                where the visitor is now (the last done stop), for stops pinned right after it
   *   prefix: [key]           optional order the plan must start with (the visitor arranged these); a stop in it that is
   *                           closed for now (availFrom ahead) may slide later, the rest keep their order
   *   area: key => id|null    the land a stop is in (null: none, like a meal or an own stop; those don't count)
   *   hubs: [id]              lands you cross anyway to go between the others (a central hub): leaving one is free
   *   splitMin                minutes it counts as to leave a land while stops in it are still to do and come back
   *                           later (default 0); with walkCost it keeps each land's stops together unless the lines
   *                           really pay for the extra walk (Sergiy 2026-12-19: less walking between lands)
   *   walkCost                extra minutes counted per minute walked, on top of the time itself (default 0)
   *                           Both are only preferences: they choose the order but never change the times in det.
   *   locks: [{ k, before }]  stops the visitor locked in place: stop k always comes after exactly as many stops as are
   *                           still to do in `before` (the stops that were ahead of it when it was locked or last moved
   *                           by hand). Nothing moves a locked stop: not live waits, a ride going down, Go next or
   *                           the fit, which never leaves it out either. The other stops are planned around it.
   * }
   * A show whose state has `closing: true` (it starts around the park's close) comes after everything else and may end past close.
   * A stop whose state has `follows: key` comes some time after that stop (a ride's second go after its first), if both are to do.
   * A stop whose state has `after: key` is pinned: it comes straight after that stop (the visitor put it
   * there). If that stop is startKey it comes first; if that stop is not in the day any more, it is free.
   * Returns { seq: [key], det: [{ arr, wait, start, end, walk, wm, pen }] } aligned with seq.
   */
  /* Expected cost of a show not placed yet, seen from minute `end`: the show itself plus, on average, half the gap
   * between its later start times (the wait for a start time when you get there at a random moment), or 180 when no
   * start time is left. Counting that wait keeps the search from leaving every show for last and then waiting for the
   * evening ones (Sergiy 2026-12-17: finish the picked stops fast, don't spread them until close). */
  function showRest(s, end) {
    const dur = s.dur || 25, L = s.show.list.filter(v => v >= end + 8);
    // a show with one start (a parade): the whole charge at once, or the search walks past it and only pays at the end
    if (!L.length) return dur + (s.show.est === false && s.show.list.length === 1 ? 1000 : 180);
    let gap = 0; for (let i = 1; i < L.length; i++) gap += L[i] - L[i - 1];
    const avg = L.length > 1 ? gap / (L.length - 1) : Math.min(120, L[0] - end);
    return dur + Math.min(avg / 2, L[0] - end);
  }

  function plan(o) {
    const st = o.st, curve = o.curve, crowd = o.crowd, walkF = o.walkF || 1;
    const close = o.close, L0 = o.lunch[0], L1 = o.lunch[1], risk = o.risk || null, storm = o.stormMin || 40;
    const todo = o.todo.slice();
    const evalStep = (pos, t, k, first) => {
      const wm = (first ? o.from(k) : o.walk(pos, k)) * walkF; const walk = wm / WALK_M_PER_MIN;
      let arr = t + walk, wait = 0, dur = 0, pen = 0, start = arr; const s = st[k];
      if (s.show) {
        start = null; for (const v of s.show.list) if (v >= arr + (s.lead === undefined ? 8 : s.lead)) { start = v; break; }
        // no start left to reach: much worse when the times are the park's own (est false) than our every-2-hours guess
        if (start === null) { start = arr; pen += s.show.est === false ? 1000 : 180; }
        wait = start - arr; dur = s.dur || 25;
      } else if (s.food && typeof s.at === 'number') {
        // reservation: wait for the booked time; arriving late risks losing the table
        start = Math.max(arr, s.at); wait = start - arr; dur = s.dur || 40;
        if (arr > s.at + RES_GRACE) pen += 300 + (arr - s.at) * 6;
      } else if (s.food) {
        const w0 = s.win ? s.win[0] : L0, w1 = s.win ? s.win[1] : L1;
        dur = s.dur || 40; if (arr < w0) pen += (w0 - arr) * 1.2; if (arr > w1) pen += (arr - w1) * 1.2;
        wait = waitAt(s, arr, crowd, curve);
      } else if (s.win) {
        // a booked return window: wait for it to start; getting there after it ends loses it
        start = Math.max(arr, s.win[0], s.availFrom || 0); if (start > s.win[1]) pen += 300 + (start - s.win[1]) * 6;
        wait = start - arr + (s.line || 0); dur = s.dur || 6;
        if (s.outdoor && risk) pen += risk(start) * storm;
      } else {
        if (s.availFrom !== undefined && arr < s.availFrom) { start = s.availFrom; pen += 10; }
        wait = (start - arr) + waitAt(s, start, crowd, curve); dur = s.dur || 6;
        if (s.outdoor && risk) pen += risk(start) * storm;
      }
      if (s.until !== undefined && start > s.until) pen += LATE;
      const fixedStart = s.show || (s.food && typeof s.at === 'number');
      const end = (fixedStart ? start : arr + wait) + dur; if (end > close && !s.closing) pen += (end - close) * 6;
      return { arr, wait, start, end, walk, wm, pen };
    };
    const rest = (seq, end) => {
      let h = 0;
      for (const k of todo) {
        if (seq.includes(k)) continue; const s = st[k];
        if (s.food && typeof s.at === 'number') { h += (s.dur || 40) + (end > s.at + RES_GRACE ? 300 : 0); continue; }
        if (s.food) { const w1 = s.win ? s.win[1] : L1; h += (s.dur || 40) + waitAt(s, end, crowd, curve) + (end > w1 ? (end - w1) * 1.2 : 0); continue; }
        if (s.closing) continue;   // always last, so it is the same for every order
        if (s.show) { h += showRest(s, end); continue; }
        if (s.win) { h += (s.line || 0) + (s.dur || 6) + 3 + (end > s.win[1] ? 300 : 0); continue; }
        const t = s.availFrom !== undefined ? Math.max(end, s.availFrom) : end;
        h += (t - end) + waitAt(s, t, crowd, curve) + (s.dur || 6) + 3 + (s.outdoor && risk ? risk(t) * storm : 0) + (s.until !== undefined && t > s.until ? LATE : 0);
      }
      return h;
    };
    // pinned stops: anchor -> follower (only anchors that are still to do, or where the visitor is now)
    const glue = new Map();
    for (const k of todo) {
      const a = st[k].after; if (a === undefined || a === k || glue.has(a) || !(todo.includes(a) || a === o.startKey)) continue;
      let c = a, loop = false; for (let n = 0; n < todo.length && c !== undefined; n++) { if (c === k) { loop = true; break; } c = st[c] ? st[c].after : undefined; }
      if (!loop) glue.set(a, k);
    }
    const LK = lockSlots(o.locks, todo), lockAt = LK.at, locked = LK.locked;
    for (const [a, f] of [...glue]) if (locked.has(f)) glue.delete(a);
    const pinned = new Set(glue.values());
    const pre = (o.prefix || []).filter((k, i, a) => todo.includes(k) && !pinned.has(k) && !locked.has(k) && a.indexOf(k) === i);
    const anchorOf = new Map([...glue].map(([a, f]) => [f, a]));
    // a stop that follows another (a repeat ride after the first ride) waits until that stop is in the day
    const ready = (seq, k) => !(st[k].follows !== undefined && st[k].follows !== k && todo.includes(st[k].follows) && !seq.includes(st[k].follows));
    const allowed = (seq, t) => {
      // a locked stop takes its own place in the order, whatever else would want it
      const lk = lockAt.get(seq.length); if (lk !== undefined && !seq.includes(lk)) return [lk];
      const out = free(seq, t).filter(k => !locked.has(k));
      return out.length ? out : todo.filter(k => !seq.includes(k) && !locked.has(k)).concat(todo.filter(k => !seq.includes(k) && locked.has(k))).slice(0, 1);
    };
    const free = (seq, t) => {
      const last = seq.length ? seq[seq.length - 1] : o.startKey, f = glue.get(last);
      if (f !== undefined && !seq.includes(f) && ready(seq, f)) return [f];
      // the visitor's order: the next stop in it, and while that one is closed for now (availFrom still ahead), the ones
      // after it too, up to the first open one, so a ride that went down slides later instead of holding up the day
      const pend = pre.filter(k => !seq.includes(k) && ready(seq, k));
      // (when every stop left in it is closed for now, the other stops may go first as well)
      if (pend.length) { const out = []; for (const k of pend) { out.push(k); if (!(st[k].availFrom !== undefined && st[k].availFrom > t)) return out; } }
      // a pinned stop that couldn't go straight after its anchor (it had to wait for the stop it follows) is free after that
      const day = todo.some(k => !st[k].closing && !seq.includes(k));   // the show at closing time waits until the rest is done
      return todo.filter(k => !seq.includes(k) && ready(seq, k) && !(day && st[k].closing) && (!pinned.has(k) || (seq.includes(anchorOf.get(k)) && seq[seq.length - 1] !== anchorOf.get(k)) || anchorOf.get(k) === o.startKey && seq.length > 0));
    };
    // walking preferences (soft cost `wp`, kept apart from `pen` so finish times and penalties stay what they are)
    const areaOf = typeof o.area === 'function' ? o.area : () => null, hubs = new Set(o.hubs || []);
    const splitMin = o.splitMin || 0, walkCost = o.walkCost || 0;
    const AR = new Map(todo.map(k => [k, areaOf(k)]));
    if (o.startKey !== undefined && !AR.has(o.startKey)) AR.set(o.startKey, areaOf(o.startKey));
    const prefer = (s, k, e, seq) => {
      let c = e.walk * walkCost;
      const to = AR.get(k), at = s.area;
      // (not for the visitor's own order: they chose where to walk)
      if (splitMin && to && at && to !== at && !hubs.has(at) && !pre.includes(k) && todo.some(j => AR.get(j) === at && !seq.includes(j))) c += splitMin;
      return c;
    };
    // done = when the day's stops are over; the show at closing time ends at the same minute whatever the order, so it doesn't count
    // (else minutes saved in lines would be worth nothing on such a day)
    const real = b => b.done + b.pen + b.wp, cost = b => real(b) + b.h;
    let beam = [{ seq: [], t: o.T0, done: o.T0, pos: null, pen: 0, wp: 0, h: 0, det: [], area: AR.get(o.startKey) || null }]; const B = o.beam || 260;
    for (let d = 0; d < todo.length; d++) {
      const nb = [];
      for (const s of beam) for (const k of allowed(s.seq, s.t)) {
        if (s.seq.includes(k)) continue;
        const e = evalStep(s.pos, s.t, k, s.seq.length === 0); const seq = s.seq.concat(k);
        nb.push({ seq, t: e.end, done: st[k].closing ? s.done : e.end, pos: k, pen: s.pen + e.pen, wp: s.wp + prefer(s, k, e, seq), h: rest(seq, e.end), det: s.det.concat(e), area: AR.get(k) || s.area });
      }
      nb.sort((a, b) => cost(a) - cost(b)); beam = nb.slice(0, B);
    }
    let best = beam[0] || { seq: [], det: [], done: o.T0, pen: 0, wp: 0 };
    // stability: keep the current next stop unless switching saves 8+ minutes
    if (o.keepNext !== undefined && best.seq.length && best.seq[0] !== o.keepNext && todo.includes(o.keepNext)) {
      const keep = beam.filter(b => b.seq[0] === o.keepNext).sort((a, b) => real(a) - real(b))[0];
      if (keep && real(keep) - real(best) < 8) best = keep;
    }
    return { seq: best.seq, det: best.det };
  }

  /* Minutes a planned day runs past the park's close (negative: time left). A show at closing time (state closing: its
   * only starts left are around close) may end after close; getting there after its last start counts as running over. */
  function overrun(r, st, close, T0) {
    const n = r.det.length; if (!n) return T0 - close;
    let i = n, late = -Infinity;   // there can be more than one (fireworks after the last film on the wall)
    for (; i > 0; i--) {
      const s = st[r.seq[i - 1]] || {}; if (!s.closing || !s.show) break;
      const L = s.show.list; late = Math.max(late, r.det[i - 1].arr + (s.lead === undefined ? 8 : s.lead) - L[L.length - 1]);
    }
    return Math.max((i ? r.det[i - 1].end : T0) - close, late);
  }

  /* Where each locked stop goes: { at: Map(slot -> key), locked: Set(key) }. A stop's slot is how many of its `before`
   * stops are still to do; two locks never share a slot (the later one moves one on), and no slot is past the end. */
  function lockSlots(locks, todo) {
    const at = new Map(), locked = new Set(), n = todo.length;
    const L = (locks || []).filter(x => x && todo.includes(x.k)).filter((x, i, a) => a.findIndex(y => y.k === x.k) === i)
      .map(x => ({ k: x.k, s: (x.before || []).filter((b, i, a) => b !== x.k && todo.includes(b) && a.indexOf(b) === i).length }))
      .sort((a, b) => a.s - b.s);
    for (let i = 0; i < L.length; i++) L[i].s = Math.max(L[i].s, i ? L[i - 1].s + 1 : 0);
    for (let i = L.length - 1; i >= 0; i--) L[i].s = Math.min(L[i].s, i < L.length - 1 ? L[i + 1].s - 1 : n - 1);
    for (const x of L) { at.set(x.s, x.k); locked.add(x.k); }
    return { at, locked };
  }

  /* Better options with locks on: for each locked stop, the same day planned with that one lock off. Returns the
   * best gain { k, save (minutes the day finishes sooner), fits (more stops that fit before close), seq, det } or
   * null when no lock costs at least `min` minutes (default 10) or a stop. Uses fit() when o.useFit !== false. */
  function lockGain(o, min) {
    min = min === undefined ? 10 : min;
    if (!o.locks || !o.locks.length) return null;
    const run = x => o.useFit === false ? Object.assign(plan(x), { drop: [] }) : fit(x);
    const end = r => r.det.length ? r.det[r.det.length - 1].end : o.T0, pen = r => r.det.reduce((a, d) => a + d.pen, 0);
    const lo = Object.assign({}, o, { beam: Math.min(o.beam || 260, 160) }), base = run(lo);
    let best = null;
    for (const l of o.locks) {
      if (!o.todo.includes(l.k)) continue;
      const keep = (o.keep || []).filter(k => k !== l.k);
      const r = run(Object.assign({}, lo, { locks: o.locks.filter(x => x !== l), keep, prefix: (o.prefix || []).filter(k => k !== l.k) }));
      const fits = base.drop.length - r.drop.length, save = Math.round(end(base) - end(r));
      const ok = fits > 0 || (fits === 0 && save >= min && pen(r) <= pen(base) + 1);
      if (ok && (!best || fits > best.fits || (fits === best.fits && save > best.save))) best = { k: l.k, save, fits, seq: r.seq, det: r.det };
    }
    return best;
  }

  /* Fit the day into the park's hours: plan every stop, and while the plan still ends after close, leave one stop out and
   * plan again. The stop left out is the shortest one that wins all the time back on its own, else the longest one,
   * so as few stops as possible are left out. Each stop's cost is the time it adds where it sits (walk, line, ride).
   * Same options as plan(), plus:
   *   keep: [key]   stops never left out (besides meals and stops the visitor pinned, which always stay; a walk-up
   *                 meal whose window was over before the plan starts can be left out)
   *   grace         minutes past close that still count as fitting (default 0)
   * A stop the plan could only reach after its last entry (state until) is left out as well, unless it is in keep.
   * Returns plan()'s { seq, det } for the stops that fit, plus drop: [key] (left out, best first to bring back last)
   * and over: minutes the kept stops still run past close (0 when the day fits).
   */
  function fit(o) {
    const keep = new Set((o.keep || []).concat((o.locks || []).map(x => x.k))), grace = o.grace || 0, drop = [];
    let todo = o.todo.slice(), r = plan(o);
    for (let n = 0; n < o.todo.length; n++) {
      const over = overrun(r, o.st, o.close, o.T0) - grace;
      const shut = r.seq.find((k, i) => o.st[k].until !== undefined && r.det[i].start > o.st[k].until && !keep.has(k));
      if (shut !== undefined) { drop.push(shut); todo = todo.filter(k => k !== shut); r = plan(Object.assign({}, o, { todo, keepNext: o.keepNext === shut ? undefined : o.keepNext })); continue; }
      if (over <= 0) return Object.assign(r, { drop, over: 0 });
      const c = [];
      r.seq.forEach((k, i) => {
        const s = o.st[k];
        // a meal stays, unless it is a walk-up meal whose time window was already over when the plan starts
        const mealGone = s && s.food && typeof s.at !== 'number' && o.T0 > (s.win ? s.win[1] : o.lunch[1]);
        if (keep.has(k) || (s && ((s.food && !mealGone) || s.after !== undefined))) return;
        c.push({ k, cost: r.det[i].end - (i ? r.det[i - 1].end : o.T0) });
      });
      if (!c.length) return Object.assign(r, { drop, over: Math.round(over) });
      const enough = c.filter(x => x.cost >= over).sort((a, b) => a.cost - b.cost);
      const pick = enough.length ? enough[0] : c.slice().sort((a, b) => b.cost - a.cost)[0];
      // leave out a ride's later go before the first one (a second ride is the same ride, so the first one stays)
      for (let f = todo.find(k => o.st[k] && o.st[k].follows === pick.k); f !== undefined; f = todo.find(k => o.st[k] && o.st[k].follows === pick.k)) pick.k = f;
      drop.push(pick.k); todo = todo.filter(k => k !== pick.k);
      r = plan(Object.assign({}, o, { todo, keepNext: o.keepNext === pick.k ? undefined : o.keepNext }));
    }
    return Object.assign(r, { drop, over: Math.max(0, Math.round(overrun(r, o.st, o.close, o.T0) - grace)) });
  }

  /* Weather: hourly periods [{ start, end (minutes), pop (0-100), thunder (bool) }] -> risk(T).
   * Rough model, labelled as an estimate in the app: thunder means a good chance of a lightning
   * closure; heavy rain closes some outdoor rides too, less often. */
  function stormRisk(periods) {
    const ps = (periods || []).filter(p => typeof p.start === 'number');
    return T => {
      const p = ps.find(q => T >= q.start && T < q.end); if (!p) return 0;
      const pop = Math.max(0, Math.min(100, p.pop || 0)) / 100;
      return p.thunder ? Math.min(0.9, 0.15 + pop * 0.85) : pop * 0.3;
    };
  }

  /* A park whose rides all stop for lightning can name its storm season (pack weather.stormSeason: { from: 'MM-DD', to, hours: [open, close
   * minutes], risk, note }): the same kind of risk(T) for a date in it that has no hourly forecast yet, else null. */
  function seasonRisk(q, date) {
    const d = String(date || '').slice(5); if (!q || !q.hours || d < q.from || d > q.to) return null;
    return T => T >= q.hours[0] && T < q.hours[1] ? q.risk || 0.3 : 0;
  }

  /* A park that stays shut on cold days (pack weather.coldClose: { likely, maybe, months, likelyNote, maybeNote, note }, limits in °F):
   * what to say about a date, by the day's forecast high (°F, null when there is none yet). show(f) writes a temperature. An estimate. */
  function coldDay(q, date, hi, show) {
    if (!q || !(q.months || []).includes(String(date || '').slice(5, 7))) return null;
    if (!Number.isFinite(hi)) return q.note ? { k: 'season', note: q.note } : null;
    const k = hi < q.likely ? 'likely' : hi < q.maybe ? 'maybe' : null; if (!k) return null;
    return { k, note: String(q[k + 'Note'] || '').split('{hi}').join(show ? show(hi) : Math.round(hi) + '°F') };
  }

  // When a ride that is down now is likely back: at its posted opening time when the park gives one, else after the
  // storm if weather is the likely cause, otherwise after a typical breakdown. Returns a minute, or null when not before close.
  function expectBack(o) {
    // o = { now, outdoor, risk, typicalDownMin, close, posted? (minute the park says it opens again) }
    if (Number.isFinite(o.posted) && o.posted > o.now) return o.posted < o.close ? Math.round(o.posted) : null;
    let t = o.now + (o.typicalDownMin || 30);
    if (o.outdoor && o.risk && o.risk(o.now) >= 0.3) {
      let u = o.now; while (u < o.close && o.risk(u) >= 0.3) u += 15;
      t = Math.max(t, u + 15);
    }
    return t < o.close ? Math.round(t) : null;
  }

  return { WALK_M_PER_MIN, RES_GRACE, crowdM, interp, waitAt, plan, fit, overrun, lockSlots, lockGain, stormRisk, seasonRisk, coldDay, expectBack };
})();
if (typeof module === 'object' && module.exports) module.exports = PLANNER;
