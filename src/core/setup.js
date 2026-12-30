/* Visit setup core: which stops the visitor wants and how they arrive.
 * Pure functions, no DOM. Park specifics (attractions, presets, arrival modes) come from the
 * park pack passed in. Unit-tested in tests/test_setup.mjs.
 *
 * A setup is { v: 1, rides: [id], arrival: modeId, riderIn: number|null, needs: [needId], food, arriveAt: minute|null }.
 * needs = access needs the group picked (pack.needs ids, e.g. stay in a wheelchair); rides whose flags
 *   clash with a need are left out.
 * riderIn = the shortest rider's height. It only decides what is picked to begin with (heightPicks, presets): a ride
 *   over it can still be in "rides", because parents swap or one person rides while the others wait.
 * arriveAt = when the visitor plans to reach the entrance (park local minutes); null = before opening.
 * "rides" holds every chosen stop id: rides, shows and the meal break.
 * food describes the meal break: { place: diningId|null, slot: mealSlotId, at: minute|null, ahead: bool }
 *   place null = no preference (the plan's default spot), at = reservation time (table service only),
 *   ahead = order ahead in the park's app where the place offers it.
 * adds = the visitor's own extra stops, in the order they were added:
 *   { id: 'again:<rideId>:<n>', again: rideId }            ride number n (2, 3 or 4) of a chosen ride
 *   { id: 'place:<key>', name, kind, xy: [x, y], min, dining? } any mapped place (a coffee shop, a store)
 *     min = minutes planned there (an estimate), dining = the pack's dining id when the place is one of them
 * pass = the group's line-skip passes, { on, at } (src/core/passes.js); only for packs with lineSkip.products.
 * stay = where the group is staying (pack.stays option id, null when the pack has none). Some extra hours
 *   (early entry) come with the stay: see stayExtra.
 */
const PLANSETUP = (function () {
  const VERSION = 1;
  // line-skip passes (src/core/passes.js), for parks that sell more than one
  const PASS = typeof PARKPASS !== 'undefined' ? PARKPASS : require('./passes.js');

  // "10:00 AM" -> 600
  function toMin(s) {
    const m = String(s).match(/(\d+):(\d+)\s*(AM|PM)/i); if (!m) return null;
    let h = +m[1] % 12; if (/PM/i.test(m[3])) h += 12; return h * 60 + +m[2];
  }

  // Can a rider of this height (inches; null = no limit) ride this attraction?
  function fits(a, riderIn) {
    if (riderIn === null || riderIn === undefined) return true;
    return !a.minHeightIn || riderIn >= a.minHeightIn;
  }

  /* The picks after the shortest rider's height changes from `was` to `now`. Rides that stop fitting leave the picks and
   * are remembered in `off`, so they come back once they fit again. A ride picked in spite of the old height stays.
   * Returns { rides, off }. */
  function heightPicks(pack, rides, off, was, now) {
    const by = new Map(pack.attractions.map(a => [a.id, a]));
    const ok = (id, h) => !by.has(id) || fits(by.get(id), h);
    const gone = rides.filter(id => ok(id, was) && !ok(id, now)), back = off.filter(id => ok(id, now) && !rides.includes(id));
    return { rides: rides.filter(id => !gone.includes(id)).concat(back), off: off.filter(id => !ok(id, now)).concat(gone) };
  }

  /* Access needs. pack.needs = [{ id, label, avoid: [flag] }]; an attraction's flags (from the park's own
   * safety and accessibility guide) say what it involves, e.g. 'transfer', 'spin', 'wet', 'loud'.
   * Returns the first picked need this attraction clashes with, or null. */
  function unmet(pack, a, needs) {
    if (!a || !needs || !needs.length) return null;
    const fl = new Set(a.flags || []);
    for (const n of pack.needs || []) if (needs.includes(n.id) && (n.avoid || []).some(f => fl.has(f))) return n;
    return null;
  }
  // Height and access needs together: can the whole group do this one?
  function canDo(pack, a, riderIn, needs) { return !!a && fits(a, riderIn) && !unmet(pack, a, needs); }
  function normalizeNeeds(pack, list) {
    const known = new Set((pack.needs || []).map(n => n.id));
    return Array.isArray(list) ? [...new Set(list.filter(id => known.has(id)))] : [];
  }

  // Ids a preset picks. rule: { none, intensity: [..], shows: bool, meal: bool, ids: [..] (just these), picks: true (what is ticked to begin with) }.
  function presetIds(pack, presetId, riderIn, needs) {
    const p = (pack.presets || []).find(x => x.id === presetId); const rule = (p && p.rule) || {};
    if (rule.none) return [];
    return pack.attractions.filter(a => {
      if (rule.ids && !rule.ids.includes(a.id)) return false;
      if (rule.picks && a.pick === false) return false;
      if (a.kind === 'meal') return rule.meal !== false;
      if (unmet(pack, a, needs)) return false;
      if (a.kind === 'show') return rule.shows !== false;
      if (!fits(a, riderIn)) return false;
      return !rule.intensity || rule.intensity.includes(a.intensity);
    }).map(a => a.id);
  }

  // Which preset (if any) exactly matches a selection.
  function matchPreset(pack, ids, riderIn, needs) {
    const want = new Set(ids);
    for (const p of pack.presets || []) {
      const got = presetIds(pack, p.id, riderIn, needs);
      if (got.length === want.size && got.every(id => want.has(id))) return p.id;
    }
    return null;
  }

  function defaultFood(pack) {
    const slots = pack.mealSlots || [];
    return { place: null, slot: slots.length ? slots[0].id : null, at: null, ahead: true };
  }

  function defaults(pack) {
    return Object.assign({ v: VERSION, rides: pack.attractions.filter(a => a.pick !== false).map(a => a.id), arrival: pack.arrival.default, riderIn: null, needs: [], food: defaultFood(pack), arriveAt: null, extra: normalizeExtra(pack, null), stay: defaultStay(pack), adds: [], keep: [], locks: {}, sr: [] }, PASS.has(pack) ? { pass: PASS.normalize(pack, null) } : {});
  }

  function places(pack) { return (pack.dining && pack.dining.places) || []; }
  function place(pack, id) { return places(pack).find(p => p.id === id) || null; }
  // Is this dining place a meal (lunch, dinner) rather than a coffee or snack stop? Quick and table service
  // places are, unless the pack marks them meal: false. Restaurants that are meals live under My day > Meal.
  function isMeal(p) { return !!p && (p.service === 'quick' || p.service === 'table') && p.meal !== false; }

  // Validate a saved food choice: unknown places and slots fall back, a reservation needs a place that takes them.
  function normalizeFood(pack, f) {
    const d = defaultFood(pack);
    if (!f || typeof f !== 'object') return d;
    const p = f.place ? place(pack, f.place) : null;
    const slot = (pack.mealSlots || []).some(x => x.id === f.slot) ? f.slot : d.slot;
    const at = p && p.reservations && Number.isFinite(f.at) && f.at >= 0 && f.at < 1440 ? Math.round(f.at) : null;
    return { place: p ? p.id : null, slot, at, ahead: f.ahead !== false };
  }

  /* Everything the planners need about the meal break, from the pack and the visitor's food choice.
   * base: the meal attraction (for its default length). Returns
   * { place, slot, label, win: [from, to], at, ahead, dur, typ, custom }
   *   typ = estimated minutes in line (null when unknown or reserved), custom = differs from the default plan.
   */
  function meal(pack, food, base) {
    const f = normalizeFood(pack, food), slots = pack.mealSlots || [];
    const slot = slots.find(x => x.id === f.slot) || null;
    const win = (slot ? slot.window : pack.lunchWindow || ['11:30 AM', '2:30 PM']).map(toMin);
    const p = f.place ? place(pack, f.place) : null;
    const at = f.at;
    const ahead = !!(p && p.mobileOrder && f.ahead && at === null);
    const dur = p ? p.mealMin : (base && base.mealMin) || 40;
    const typ = !p || at !== null ? null : ahead && Number.isFinite(p.mobileWait) ? p.mobileWait : p.typicalWait;
    const label = at !== null ? (at >= 16 * 60 ? 'Dinner' : 'Lunch') : slot ? (slot.id === 'dinner' ? 'Dinner' : 'Lunch') : 'Lunch';
    const custom = !!p || (slots.length > 0 && f.slot !== slots[0].id);
    return { place: p, slot, label, win, at, ahead, dur, typ, custom };
  }

  // Places grouped by service type, in the pack's order, each optionally filtered.
  function placeGroups(pack, filter) {
    const sv = (pack.dining && pack.dining.services) || [];
    return sv.map(s => ({ service: s, places: places(pack).filter(p => p.service === s.id && (!filter || filter(p))) })).filter(g => g.places.length);
  }

  /* Move one stop in a fixed plan so it sits in time order, e.g. a dinner reservation.
   * ids: stop ids in plan order (the first, the arrival, never moves); times: planned minute per id;
   * Returns the new id order. Other stops keep their relative order. */
  function moveByTime(ids, times, id, t) {
    if (!ids.includes(id) || !Number.isFinite(t)) return ids.slice();
    const rest = ids.filter(x => x !== id);
    let k = rest.findIndex((x, i) => i > 0 && times[x] > t);
    if (k < 0) k = rest.length;
    return rest.slice(0, k).concat(id, rest.slice(k));
  }

  // Rides the visitor wants to ride in the single rider line (only rides the pack says have one).
  // An older saved setup with the all-rides switch (single: true) turns it on for every such ride.
  function normalizeSr(pack, saved) {
    if (!pack.singleRider) return [];
    const ok = pack.attractions.filter(a => a.singleRider).map(a => a.id);
    if (Array.isArray(saved.sr)) return saved.sr.filter((id, i, a) => ok.includes(id) && a.indexOf(id) === i);
    return saved.single === true ? ok : [];
  }

  /* Who is in the group (shortest rider, access needs) is the same in every park, but each pack has its own height steps and
   * needs. group = { riderIn, needs } as last set by the visitor in any park.
   * groupFor: that group in this pack's terms. A height between two steps takes the lower one, so no ride is promised that
   * the shortest rider may be too small for. */
  function groupFor(pack, group) {
    const g = group || {}, hs = (pack.riderHeights || []).map(h => h.in).filter(h => h !== null).sort((a, b) => b - a);
    const h = Number.isFinite(g.riderIn) ? hs.find(x => x <= g.riderIn) : undefined;
    return { riderIn: h === undefined ? null : h, needs: normalizeNeeds(pack, g.needs) };
  }
  // The group after this park's setup was saved. It changes only where the visitor changed it, so a height or need that
  // this pack can only show roughly (or not at all) is not lost for the other parks.
  function groupNext(pack, group, setup) {
    const g = { riderIn: group && Number.isFinite(group.riderIn) ? group.riderIn : null, needs: group && Array.isArray(group.needs) ? group.needs.slice() : [] };
    const here = groupFor(pack, g), known = new Set((pack.needs || []).map(n => n.id)), needs = setup.needs || [];
    if (setup.riderIn !== here.riderIn) g.riderIn = setup.riderIn;
    if (needs.slice().sort().join() !== here.needs.slice().sort().join()) g.needs = g.needs.filter(n => !known.has(n)).concat(needs);
    return g;
  }

  // Validate a saved setup against the pack: drop unknown ids, fall back to defaults.
  // Returns { setup, fresh } where fresh means nothing usable was saved (show the picker).
  function normalize(pack, saved) {
    const d = defaults(pack);
    if (!saved || typeof saved !== 'object' || saved.v !== VERSION) return { setup: d, fresh: true };
    const known = new Set(pack.attractions.map(a => a.id));
    const rides = Array.isArray(saved.rides) ? saved.rides.filter((id, i, a) => known.has(id) && a.indexOf(id) === i) : d.rides;
    const arrival = pack.arrival.modes.some(m => m.id === saved.arrival) ? saved.arrival : d.arrival;
    const heights = (pack.riderHeights || []).map(h => h.in);
    const riderIn = heights.includes(saved.riderIn) ? saved.riderIn : null;
    const arriveAt = Number.isFinite(saved.arriveAt) && saved.arriveAt >= 0 && saved.arriveAt < 1440 ? Math.round(saved.arriveAt) : null;
    const stay = normalizeStay(pack, saved.stay, arrival, saved.extra);
    const extra = stayExtra(pack, stay, normalizeExtra(pack, saved.extra), false);
    return { setup: mealFromAdds(pack, Object.assign({ v: VERSION, rides, arrival, riderIn, needs: normalizeNeeds(pack, saved.needs), food: normalizeFood(pack, saved.food), arriveAt, extra, stay, adds: normalizeAdds(pack, saved.adds), keep: normalizeKeep(saved.keep), locks: normalizeLocks(saved.locks), sr: normalizeSr(pack, saved) }, PASS.has(pack) ? { pass: PASS.normalize(pack, saved.pass) } : {})), fresh: false };
  }
  // Restaurants live under Meal, not extra stops. Older saves (and shared plans) could hold a restaurant as an
  // extra stop next to an open meal break: when the meal has no place yet, the first such restaurant becomes the
  // meal and leaves the extra stops (the meal is switched on). Anything else is left as it is.
  function mealFromAdds(pack, setup) {
    const m = pack.attractions.find(a => a.kind === 'meal');
    if (!m || setup.food.place) return setup;
    const x = (setup.adds || []).find(y => !y.again && y.dining && isMeal(place(pack, y.dining)));
    if (!x) return setup;
    const rides = setup.rides.includes(m.id) ? setup.rides : pack.attractions.map(a => a.id).filter(id => id === m.id || setup.rides.includes(id));
    const adds = removeStop(setup.adds, x.id);
    return Object.assign({}, setup, { rides, adds, food: Object.assign({}, setup.food, { place: x.dining, at: null }) });
  }


  /* ---------- the visitor's own stops: rides again and any mapped place ---------- */
  // Rides of one attraction in a day: up to RIDES_AHEAD more than the last one already done, MAX_RIDES in all
  // (rides already done never count against the next ones; Sergiy 2026-12-19)
  const MAX_ADDS = 20, MAX_RIDES = 8, RIDES_AHEAD = 3;
  const STAY = { Food: 20, Shop: 15, Restroom: 5 }; // default minutes at a place (estimate); anything else 10

  const isRide = (pack, id) => pack.attractions.some(a => a.id === id && a.kind === 'ride');

  function normalizeAdds(pack, list) {
    const out = [], seen = new Set();
    for (const x of Array.isArray(list) ? list : []) {
      if (!x || typeof x !== 'object' || typeof x.id !== 'string' || seen.has(x.id) || out.length >= MAX_ADDS) continue;
      if (x.again) {
        const m = x.id.match(/^again:(.+):(\d+)$/);
        if (!m || m[1] !== x.again || !isRide(pack, x.again) || +m[2] < 2 || +m[2] > MAX_RIDES) continue;
        const e = { id: x.id, again: x.again }; if (typeof x.after === 'string' && x.after && x.after !== x.id) e.after = x.after.slice(0, 120); out.push(e);
      } else {
        const ok = /^place:/.test(x.id) && typeof x.name === 'string' && x.name.trim() && Array.isArray(x.xy) && x.xy.length === 2 && x.xy.every(Number.isFinite);
        if (!ok) continue;
        const min = Number.isFinite(x.min) ? Math.max(5, Math.min(180, Math.round(x.min))) : 10;
        const p = { id: x.id, name: x.name.trim().slice(0, 80), kind: typeof x.kind === 'string' ? x.kind.slice(0, 20) : '', xy: [x.xy[0], x.xy[1]], min };
        if (typeof x.dining === 'string' && place(pack, x.dining)) p.dining = x.dining;
        if (typeof x.after === 'string' && x.after && x.after !== x.id) p.after = x.after.slice(0, 120);
        if (x.grp === 'stops') p.grp = 'stops'; // a coffee or snack added from Extra stops stays listed there
        out.push(p);
      }
      seen.add(x.id);
    }
    return out;
  }

  // How many times a ride is planned (1 = once).
  function rideTimes(adds, rideId) { return 1 + (adds || []).filter(x => x.again === rideId).length; }

  /* done = { stopId: minute } for the day. low = the highest ride number of it already done (1 when only the first or none),
   * cap = how many rides of it can be planned now. Repeats up to low stay planned whatever the ride-again button does. */
  function rideCap(done, rideId) {
    let low = 1;
    for (const id of Object.keys(done || {})) { const m = /^again:(.+):(\d+)$/.exec(id); if (m && m[1] === rideId) low = Math.max(low, +m[2]); }
    return { low: Math.min(low, MAX_RIDES), cap: Math.min(MAX_RIDES, low + RIDES_AHEAD) };
  }

  // Set how many times a ride is planned, 1 to MAX_RIDES. Other stops keep their order.
  function setRideTimes(adds, rideId, times) {
    const n = Math.max(1, Math.min(MAX_RIDES, Math.round(times) || 1));
    const had = new Map((adds || []).filter(x => x.again === rideId).map(x => [x.id, x]));
    const out = (adds || []).filter(x => x.again !== rideId);
    for (let k = 2; k <= n; k++) { const id = 'again:' + rideId + ':' + k; out.push(had.get(id) || { id, again: rideId }); }
    return out;
  }

  /* A mapped place as a stop: d = { n: name, k: kind, xy }. Dining places from the pack get
   * their meal length and typical line (estimates). */
  /* Smart standby: stops the visitor arranged by putting a stop between two others keep that order at
   * the start of the plan (ids, oldest first; ids no longer in the day are skipped by the planner). */
  /* Locked stops (Sergiy 2026-12-19: "allow locking certain stops, so they don't get rearranged no matter what"):
   * { id: [ids of the stops ahead of it] }. The planner keeps it after exactly as many of those as are still to do,
   * so it moves up as they get done and never moves for anything else. */
  function normalizeLocks(x) {
    const out = {}; if (!x || typeof x !== 'object' || Array.isArray(x)) return out;
    for (const id of Object.keys(x).slice(0, 30)) { if (!id || id.length > 120 || !Array.isArray(x[id])) continue; out[id] = normalizeKeep(x[id]).filter(b => b !== id); }
    return out;
  }
  // lock stop `id` where it is now; order = the day's stop ids still to do, in plan order
  function lockStop(locks, id, order) {
    const i = (order || []).indexOf(id); if (i < 0) return Object.assign({}, locks || {});
    return Object.assign({}, locks || {}, { [id]: order.slice(0, i) });
  }
  function unlockStop(locks, id) { const o = Object.assign({}, locks || {}); delete o[id]; return o; }
  // the visitor arranged the day by hand: every locked stop stays where that order puts it (ids not in it keep theirs)
  function relock(locks, order) {
    const o = {}; for (const id of Object.keys(locks || {})) o[id] = (order || []).includes(id) ? order.slice(0, order.indexOf(id)) : locks[id].slice();
    return o;
  }
  const isLocked = (locks, id) => !!(locks && Object.prototype.hasOwnProperty.call(locks, id));

  function normalizeKeep(list) { return Array.isArray(list) ? [...new Set(list.filter(x => typeof x === 'string' && x).map(x => x.slice(0, 120)))].slice(0, 60) : []; }

  /* A past visit's saved setup as the start of a new one: the picks come along, the order arranged by hand on that day
   * (keep, locks) does not, so the new day is planned afresh. doneIds (optional) = the stops in the order they were
   * done; they become locks, for "Same order as then". Returns a new object, or null when there is nothing to copy. */
  function copySetup(saved, doneIds) {
    if (!saved || typeof saved !== 'object') return null;
    const o = Object.assign({}, saved); delete o.keep; delete o.locks;
    const ord = doneIds || []; let lk = {};
    for (const id of ord.slice(0, 30)) lk = lockStop(lk, id, ord);
    if (Object.keys(lk).length) o.locks = lk;
    return o;
  }
  /* Builds up to 201 copied keep along with a past visit's picks, so lunch could come first on the new day. Is this keep
   * such a copy: two or more stops, all in the order one of the past visits' keeps has them (some may be taken out since)? */
  function copiedOrder(keep, pastKeeps) {
    const k = normalizeKeep(keep); if (k.length < 2) return false;
    return (pastKeeps || []).some(p => { let i = 0; for (const id of normalizeKeep(p)) if (id === k[i]) i++; return i === k.length; });
  }

  /* The dining entry behind a place on the map, by its official name or its map name (osm). Two entries can share one map
   * name (EPCOT: a café and the eatery beside it): then the one whose own name starts with it. */
  const plain = s => String(s || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
  function diningOf(pack, n) {
    const k = plain(n), l = places(pack), same = l.filter(p => p.osm && plain(p.osm) === k);
    return l.find(p => plain(p.name) === k) || same.find(p => plain(p.name).startsWith(k)) || same[0] || null;
  }
  /* What Search and Add a stop know about a food place beyond its name on the map. A café that serves a well-known brand
   * has `brand` in the pack: it is listed by the pack's name, which says so ("Creature Comforts (Starbucks)"), and Extra
   * stops lists it without a search. words = more words that find it (brand, kind of food). */
  function foodInfo(pack, n) {
    const p = diningOf(pack, n);
    if (!p) return null;
    return { name: p.brand && !plain(n).includes(plain(p.brand)) ? p.name : n, brand: p.brand || null, words: [p.brand, p.food].filter(Boolean).join(' ') };
  }

  function placeStop(pack, d) {
    // d.base = the place's own name when d.n is a told-apart label ("Starbucks by ..."): ids and dining matches use it
    const base = d.base || d.n;
    const key = String(base).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') + '@' + Math.round(d.xy[0]) + ',' + Math.round(d.xy[1]);
    const din = diningOf(pack, base);
    const s = { id: 'place:' + key, name: String(d.n), kind: d.k || '', xy: [d.xy[0], d.xy[1]], min: din ? din.mealMin : (STAY[d.k] || 10) };
    if (din) s.dining = din.id;
    return s;
  }

  // Add a stop (no-op if it is already there or the list is full); remove one by id.
  function addStop(adds, s) { const a = adds || []; return a.some(x => x.id === s.id) || a.length >= MAX_ADDS ? a.slice() : a.concat(s); }
  /* Put a place between two stops: it is pinned right after stop `after` (an id; the start stop's id for
   * "first"). A stop already pinned there moves behind the new one, so the visitor's order is kept.
   * A place already in the day just moves. */
  function insertStop(adds, s, after) {
    let a = removeStop(adds, s.id);
    if (a.length >= MAX_ADDS) return a;
    a = a.map(x => x.after === after ? Object.assign({}, x, { after: s.id }) : x);
    return a.concat(Object.assign({}, s, { after }));
  }
  /* Removing a stop keeps the order around it: a stop pinned after it takes its place. */
  function removeStop(adds, id) {
    const gone = (adds || []).find(x => x.id === id);
    return (adds || []).filter(x => x.id !== id).map(x => {
      if (x.after !== id) return x;
      const y = Object.assign({}, x); if (gone && gone.after) y.after = gone.after; else delete y.after; return y;
    });
  }

  /* Fit one extra stop into a fixed order where it adds the least walking.
   * order: keys with order[0] the start, which stays first; dist(a, b) = metres.
   * min: earliest position allowed (e.g. after the ride it repeats). */
  function insertCheapest(order, x, dist, min) {
    let best = order.length, bc = Infinity;
    for (let k = Math.max(1, min || 1); k <= order.length; k++) {
      const a = order[k - 1], b = order[k];
      const c = dist(a, x) + (b === undefined ? 0 : dist(x, b) - dist(a, b));
      if (c < bc - 1e-9) { bc = c; best = k; }
    }
    return order.slice(0, best).concat(x, order.slice(best));
  }

  function arrivalMode(pack, id) {
    return pack.arrival.modes.find(m => m.id === id) || pack.arrival.modes.find(m => m.id === pack.arrival.default);
  }

  // Keep the plan's stops that are chosen, plus any already done (history is never dropped).
  // ids: stop ids in plan order, the first being the arrival stop, which is always kept.
  function keepIds(ids, chosen, doneIds) {
    const c = new Set(chosen), d = new Set(doneIds || []);
    return ids.filter((id, i) => i === 0 || c.has(id) || d.has(id));
  }

  /* Re-time a fixed (hand-made) plan after stops were removed or the first walk changed.
   * items, in plan order, each { t, dwell, walkIn, fixed }:
   *   t      planned minute in the original plan
   *   dwell  minutes spent at the stop before walking on (original gap minus the original walk out)
   *   walkIn minutes of walking from the previous kept item
   *   fixed  true for shows and meals: never earlier than planned
   * With nothing removed and the original walks, every time comes back unchanged.
   */
  function retimeFixed(items) {
    const out = []; let prevEnd = null;
    items.forEach((it, k) => {
      let t;
      if (k === 0) t = it.t;
      else { const reach = prevEnd + it.walkIn; t = it.fixed ? Math.max(it.t, reach) : reach; }
      out.push(t); prevEnd = t + Math.max(0, it.dwell || 0);
    });
    return out;
  }

  // 600 -> "10:00 AM"
  function fmt(v) {
    v = Math.round(v); let h = Math.floor(v / 60) % 24; const m = ((v % 60) + 60) % 60;
    const ap = h >= 12 ? 'PM' : 'AM'; h = h % 12 || 12; return h + ':' + String(m).padStart(2, '0') + ' ' + ap;
  }

  function diff(before, after) {
    const a = new Set(before), b = new Set(after);
    return { added: after.filter(id => !a.has(id)), removed: before.filter(id => !b.has(id)) };
  }

  // Short line for the plan card, e.g. "8 rides, 2 shows, lunch" or "..., dinner at Atlantic 6:00 PM".
  function summary(pack, ids, food, adds) {
    const by = {}; for (const a of pack.attractions) by[a.id] = a;
    let r = 0, s = 0, m = false; const other = {};
    for (const id of ids) { const a = by[id]; if (!a) continue; if (a.noun && a.noun !== 'show') other[a.noun] = (other[a.noun] || 0) + 1; else if (a.kind === 'show' || a.noun) s++; else if (a.kind === 'ride') r++; else if (a.kind === 'meal') m = true; }
    const own = (adds || []).filter(x => !x.again || ids.includes(x.again));
    r += own.filter(x => x.again).length;
    const pl = own.filter(x => !x.again);
    const parts = [];
    if (r) parts.push(r + (r === 1 ? ' ride' : ' rides'));
    if (s) parts.push(s + (s === 1 ? ' show' : ' shows'));
    for (const n in other) parts.push(other[n] + ' ' + n + (other[n] === 1 ? '' : 's'));
    if (m) {
      const ml = meal(pack, food, null); let t = ml.label.toLowerCase();
      if (ml.place) t += ' at ' + (ml.place.short || ml.place.name);
      if (ml.at !== null) t += ' ' + fmt(ml.at);
      parts.push(t);
    }
    if (pl.length) parts.push(pl.length <= 2 ? pl.map(x => x.name).join(', ') : pl.length + ' of your own stops');
    return parts.length ? parts.join(', ') : 'nothing chosen yet';
  }

  /* ---------- the visit day ----------
   * A day is { v: 1, date: 'YYYY-MM-DD' (park time zone), askedOn?: date }. Progress (done stops) is
   * stored per date, so going back to a date brings its progress back. */
  const ISO = /^\d{4}-\d{2}-\d{2}$/;
  function isDate(s) { return typeof s === 'string' && ISO.test(s) && !isNaN(Date.parse(s + 'T12:00:00Z')); }

  // Today's date in the park's time zone, as YYYY-MM-DD.
  function todayIn(timeZone, now) {
    const f = new Intl.DateTimeFormat('en-CA', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit' });
    const p = {}; for (const x of f.formatToParts(now || new Date())) p[x.type] = x.value;
    return p.year + '-' + p.month + '-' + p.day;
  }

  // "2026-12-19" -> "Sat, Dec 19" (adds the year when it isn't this year's).
  function dayLabel(date, today) {
    if (!isDate(date)) return '';
    const d = new Date(date + 'T12:00:00Z');
    const o = { weekday: 'short', month: 'short', day: 'numeric', timeZone: 'UTC' };
    if (isDate(today) && today.slice(0, 4) !== date.slice(0, 4)) o.year = 'numeric';
    return new Intl.DateTimeFormat('en-US', o).format(d);
  }

  // What to do with the saved day when the app opens:
  //   'current' - it is today or a future (planned) day: keep it
  //   'roll'    - it is in the past with nothing done: quietly move it to today
  //   'ask'     - it is in the past with progress: offer a new day (once per day)
  function dayStatus(day, today, doneCount) {
    if (!day || !isDate(day.date) || day.date >= today) return 'current';
    if (!doneCount) return 'roll';
    return day.askedOn === today ? 'current' : 'ask';
  }

  function normalizeDay(saved, today) {
    if (saved && saved.v === 1 && isDate(saved.date)) return { v: 1, date: saved.date, askedOn: isDate(saved.askedOn) ? saved.askedOn : undefined };
    return { v: 1, date: today };
  }

  /* ---------- park hours and when the plan starts ---------- */

  // "2026-12-19T09:00:00-05:00" -> minutes after midnight on `date` in the park's local time (the
  // feed gives local times with their offset). A closing time after midnight counts past 1440.
  function localMin(iso, date) {
    const m = String(iso || '').match(/^(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2})/); if (!m) return null;
    let v = +m[2] * 60 + +m[3];
    if (isDate(date) && m[1] > date) v += 1440;
    return v;
  }

  /* Opening hours for one date.
   * schedule: entries from the live provider ({ date, type, openingTime, closingTime }), or null.
   * Returns { open, close, src, early } where src is
   *   'schedule' - the park's published schedule for that date
   *   'posted'   - the pack's posted hours, which were checked for exactly that date
   *   'typical'  - the pack's hours used as a stand-in (label as an estimate in the app)
   * and early = start of extra (early entry) hours for that date, or null. */
  /* The whole park shut on a date (maintenance, a season): pack.hours.closed = [{ from?, to?, label, note, firm? }], both days included.
   * A published schedule with opening hours for that date wins, so a park that reopens earlier is open here too; not over an entry with
   * `firm`, a closure announced at short notice that the schedule still leaves out (cold weather). */
  function parkClosed(pack, date, schedule) {
    const on = (((pack && pack.hours) || {}).closed || []).filter(c => (!c.from || c.from <= date) && (!c.to || date <= c.to)), firm = on.find(c => c.firm);
    if (firm) return firm;
    if ((Array.isArray(schedule) ? schedule : []).some(e => e && e.date === date && e.type === 'OPERATING')) return null;
    return on[0] || null;
  }
  // `closed` in the answer: the park is shut that day; the hours are then the usual ones, only good for a trial plan
  function hoursFor(pack, date, schedule, extra) {
    const ph = pack.hours || {};
    const day = (Array.isArray(schedule) ? schedule : []).filter(e => e && e.date === date);
    const op = day.filter(e => e.type === 'OPERATING').map(e => ({ o: localMin(e.openingTime, date), c: localMin(e.closingTime, date) }))
      .filter(x => x.o !== null && x.c !== null && x.c > x.o);
    let h;
    // hours the park has posted for this date (pack hours.dates: [{ from, to, open, close }]), else the usual ones
    const pd = (ph.dates || []).find(x => x.from <= date && date <= x.to);
    if (!op.length) h = { open: toMin((pd || ph).open), close: toMin((pd || ph).close), src: pd || (ph.date && ph.date === date) ? 'posted' : 'typical', early: null }, h.close <= h.open && (h.close += 1440);   // posted close after midnight
    else {
      const ex = day.filter(e => e.type === 'EXTRA_HOURS').map(e => localMin(e.openingTime, date)).filter(v => v !== null);
      const open = Math.min(...op.map(x => x.o)), close = Math.max(...op.map(x => x.c));
      h = { open, close, src: 'schedule', early: ex.length && Math.min(...ex) < open ? Math.min(...ex) : null };
    }
    h.regOpen = h.open; h.regClose = h.close; h.closed = parkClosed(pack, date, schedule);
    h.extras = h.closed ? [] : extrasFor(pack, date, day, h);
    h.used = [];
    // the guest's own extra hours (early entry, late hours) move the planning window
    for (const x of h.extras) {
      if (!extra || !extra[x.id]) continue;
      if (x.when === 'morning' && x.start < h.open) { h.open = x.start; h.used.push(x); }
      if (x.when === 'evening' && x.end > h.close) { h.close = x.end; h.used.push(x); }
    }
    return h;
  }

  /* Extra hours a park offers on one date, from the pack's rules and the day's published schedule.
   * pack.extraHours: [{ id, when: 'morning'|'evening', label, who, minutes?, until?, lands?, fromSchedule?, note? }]
   *   morning: the schedule's EXTRA_HOURS before opening, else (unless fromSchedule) `minutes` before opening up to `until`
   *   evening: from the schedule: EXTRA_HOURS or TICKETED_EVENT running past closing; before it is loaded, from the
   *            announced dates in the pack, dates: { 'YYYY-MM-DD': minutes after closing }
   *   match: the schedule's own name for these hours, when it lists them as events (other events are then left alone)
   *   lands / rides: the only lands or attractions open then (neither = everything)
   *   expected: true = after `until`, on a date with no published schedule, offer the usual timing as src 'expected'
   * Returns [{ id, when, label, who, lands, note, start, end, src: 'schedule'|'usual'|'expected', ticketed }] */
  function extrasFor(pack, date, day, h) {
    const out = [], rows = (day || []).map(e => ({ t: e.type, d: e.description || '', o: localMin(e.openingTime, date), c: localMin(e.closingTime, date) }))
      .filter(x => x.o !== null && x.c !== null && x.c > x.o);
    for (const x of pack.extraHours || []) {
      const base = { id: x.id, when: x.when, label: x.label || x.id, who: x.who || '', whoShort: x.whoShort || '', lands: Array.isArray(x.lands) ? x.lands : null, ...(Array.isArray(x.rides) ? { rides: x.rides } : {}), note: x.note || '', ticketed: !!x.ticketed };
      if (x.when === 'morning') {
        const ex = rows.filter(r => (x.match ? r.d === x.match : r.t === 'EXTRA_HOURS') && r.o < h.open);
        if (ex.length) out.push(Object.assign(base, { start: Math.min(...ex.map(r => r.o)), end: h.open, src: 'schedule' }));
        else if (!x.fromSchedule && Number.isFinite(x.minutes) && (!x.until || date <= x.until)) out.push(Object.assign(base, { start: h.open - x.minutes, end: h.open, src: 'usual' }));
        // past the announced dates, and with no published schedule for the day yet: the usual timing, labelled
        // 'expected' (not announced). A published schedule without it means none that day.
        else if (!x.fromSchedule && x.expected && Number.isFinite(x.minutes) && !rows.some(r => r.t === 'OPERATING')) out.push(Object.assign(base, { start: h.open - x.minutes, end: h.open, src: 'expected' }));
      } else if (x.when === 'evening') {
        const ex = rows.filter(r => (x.match ? r.d === x.match : r.t === 'EXTRA_HOURS' || r.t === 'TICKETED_EVENT') && r.c > h.close);
        if (ex.length) {
          const r = ex.reduce((a, b) => b.c > a.c ? b : a);
          out.push(Object.assign(base, { start: Math.max(h.close, r.o), end: r.c, src: 'schedule', ticketed: base.ticketed || (!x.match && r.t === 'TICKETED_EVENT'), label: x.match ? base.label : r.d || base.label }));
        } else if (x.dates && Number.isFinite(x.dates[date]) && !rows.some(r => r.t === 'EXTRA_HOURS' || (x.match && r.t === 'OPERATING'))) {
          out.push(Object.assign(base, { start: h.close, end: h.close + x.dates[date], src: 'posted' }));
        }
      }
    }
    return out;
  }

  // Is this attraction open during these extra hours (one entry of extrasFor)?
  function inExtra(x, a) { return (!x.lands || x.lands.includes(a.land)) && (!x.rides || x.rides.includes(a.id)); }

  /* Known closures and shows that only run for a season: a.closedDates = [{ from?, to?, note?, hide? }] (dates YYYY-MM-DD, both
   * included; without `to` it has no known end). The one that covers this date, or null. hide: true = leave it off the
   * list of attractions on those dates (a holiday parade in spring), instead of listing it as closed.
   * h = that date's hours (hoursFor), optional: a show whose starts all come over an hour after a posted closing time (an evening
   * show on a day the park closes early) isn't on that day either. */
  function shutOn(a, date, h) {
    const c = ((a && a.closedDates) || []).find(c => (!c.from || c.from <= date) && (!c.to || date <= c.to));
    if (c) return c;
    if (!h || h.src === 'typical' || !a || a.kind !== 'show' || !(a.times || a.timesOn)) return null;
    const t = usualTimes(a, { date, close: h.regClose });
    return t && t.length && t.every(m => m > h.regClose + 60) ? { hide: true, early: true } : null;
  }

  /* When an attraction runs, for one that doesn't run all day: a.hours = { from?, until? }, each "9:00 AM" or
   * "sunset+30" / "sunset-15". until = the last entry. sunset = that day's sunset (minute) or null.
   * A list of those when it runs in parts of the day (a film shown early and again in the evening).
   * Returns { from, until } (null where it follows the park); with several parts, the one for t (see openPart). */
  function runs(a, sunset, t) {
    const at = s => { if (!s) return null; const m = String(s).match(/^sunset([+-]\d+)?$/); return m ? (Number.isFinite(sunset) ? Math.round(sunset + (+m[1] || 0)) : null) : toMin(s); };
    const one = h => ({ from: at(h.from), until: at(h.until) }), h = (a && a.hours) || {};
    return Array.isArray(h) ? openPart(h.map(one), t) || one({}) : one(h);
  }
  /* The part of the day that counts at minute t, of [{ from, until }]: the one it is in with at least 15 minutes left, else the
   * longest one still ahead, else the last one (over for today). Without t: the longest. null for an empty list. */
  function openPart(list, t) {
    const lo = p => p.from === null ? 0 : p.from, hi = p => p.until === null ? 1800 : p.until, l = list.slice().sort((a, b) => lo(a) - lo(b));
    if (!l.length) return null;
    const long = m => m.reduce((a, b) => hi(b) - lo(b) > hi(a) - lo(a) ? b : a);
    if (!Number.isFinite(t)) return long(l);
    const cur = l.find(p => t >= lo(p) && t <= hi(p) - 15), next = l.filter(p => lo(p) > t);
    return cur || (next.length ? long(next) : l[l.length - 1]);
  }
  /* Is a ride running right now, so that its trains, trucks or boats move on the map?
   *   days    [{ h: hoursFor(...), t: minute now on that date's clock, own: { from, until } the ride's own hours or nothing }]
   *           (today, and yesterday with t + 1440 for a park that stays open past midnight)
   *   ride    its attraction; none for something that is no ride and follows the park
   *   status  its status in a fresh live feed, or nothing
   * The park's hours come first: some feeds still say "operating" outside them. Extra hours (early entry, evening hours)
   * count for the rides they open. */
  function running(o) {
    if (o.ride && o.status && o.status !== 'OPERATING') return false;
    return o.days.some(({ h, t, own }) => {
      if (h.closed) return false;
      if ((h.extras || []).some(x => t >= x.start && t < x.end && (!o.ride || inExtra(x, o.ride)))) return true;
      const from = own && Number.isFinite(own.from) ? own.from : -Infinity, until = own && Number.isFinite(own.until) ? own.until : Infinity;
      return t >= Math.max(h.regOpen, from) && t < Math.min(h.regClose, until);
    });
  }
  /* A show's usual start times on any date (minutes), or null when the pack has none: a.times = ["10:00 AM", ...]
   * ("close" = when the park closes; a.timesOn = [{ from, to, times }] for dates with other times, the first that fits), or
   * a.dark = { after, every }: every so many minutes from `after` minutes past sunset until the park closes. */
  function usualTimes(a, o) {
    const on = o && o.date && ((a && a.timesOn) || []).find(q => (!q.from || q.from <= o.date) && (!q.to || o.date <= q.to)), l = on ? on.times : a && a.times;
    if (Array.isArray(l)) return l.map(v => v === 'close' ? (Number.isFinite(o && o.close) ? o.close : null) : toMin(v)).filter(v => v !== null);
    if (a && a.dark && Number.isFinite(o.sunset)) { const l = [], e = a.dark.every || 15; for (let t = Math.ceil((o.sunset + (a.dark.after || 0)) / e) * e; t <= o.close - e; t += e) l.push(t); return l; }
    return null;
  }

  /* Where the visitor is staying. pack.stays = { default, options: [{ id, label, hint, extra: [extraHours ids], arrival? }] }
   * extra = the extra hours that come with staying there (e.g. early entry for the park's own hotels);
   * arrival = the arrival mode that usually goes with it (a hotel's own park entrance, the hotel shuttle).
   * An arrival mode with `stay` is only for that stay's guests (a hotel's private entrance). */
  function stays(pack) { return pack.stays && Array.isArray(pack.stays.options) ? pack.stays.options : []; }
  function stayOf(pack, id) { return stays(pack).find(s => s.id === id) || null; }
  function defaultStay(pack) {
    const o = stays(pack); if (!o.length) return null;
    return o.some(s => s.id === pack.stays.default) ? pack.stays.default : o[o.length - 1].id;
  }
  // Extra hours ids that depend on the stay (any stay lists them).
  function stayBound(pack) { const b = new Set(); for (const s of stays(pack)) for (const id of s.extra || []) b.add(id); return b; }
  // A saved stay, else one read from older saves: the hotel's own entrance means that hotel, early entry
  // switched on means one of the hotels that get it.
  function normalizeStay(pack, id, arrival, extra) {
    const o = stays(pack); if (!o.length) return null;
    if (stayOf(pack, id)) return id;
    const m = (pack.arrival.modes || []).find(x => x.id === arrival);
    if (m && m.stay && stayOf(pack, m.stay)) return m.stay;
    if (extra && typeof extra === 'object') {
      const b = stayBound(pack), on = Object.keys(extra).filter(k => extra[k] === true && b.has(k));
      const priv = new Set((pack.arrival.modes || []).filter(x => x.stay).map(x => x.id));
      const ok = on.length ? o.filter(s => on.every(k => (s.extra || []).includes(k)) && !priv.has(s.arrival)) : [];
      const s = ok.find(s => s.arrival === arrival) || ok[0];
      if (s) return s.id;
    }
    return defaultStay(pack);
  }
  /* The extra hours to use for a stay. Hours tied to stays are off for a stay that doesn't get them.
   * turnOn: also switch on everything the stay gets (when the visitor has just picked the stay); otherwise
   * the visitor's own choice stands (they may skip early entry). Hours no stay lists (a ticketed event) are kept. */
  function stayExtra(pack, stayId, extra, turnOn) {
    const out = normalizeExtra(pack, extra), b = stayBound(pack);
    if (!b.size) return out;
    const s = stayOf(pack, stayId), got = new Set(s ? s.extra || [] : []);
    for (const id of b) if (id in out) out[id] = got.has(id) && (turnOn || out[id]);
    return out;
  }
  // The arrival that goes with a newly picked stay: its own (a hotel entrance, the shuttle), else the current one,
  // unless that is another stay's private entrance (then the pack's default).
  function stayArrival(pack, stayId, arrival) {
    const modes = pack.arrival.modes || [], s = stayOf(pack, stayId);
    if (s && s.arrival && modes.some(m => m.id === s.arrival)) return s.arrival;
    const m = modes.find(x => x.id === arrival);
    return !m || (m.stay && m.stay !== stayId) ? pack.arrival.default : arrival;
  }
  // The stay that goes with a newly picked arrival: a private hotel entrance means that hotel. Leaving that
  // entrance (prev) undoes it, so switching to the hotel and back leaves the day as it was; others keep the stay.
  function arrivalStay(pack, arrival, stayId, prev) {
    const modes = pack.arrival.modes || [], m = modes.find(x => x.id === arrival), p = modes.find(x => x.id === prev);
    if (m && m.stay && stayOf(pack, m.stay)) return m.stay;
    return p && p.stay && p.stay === stayId ? defaultStay(pack) : stayId;
  }

  function normalizeExtra(pack, e) {
    const out = {};
    for (const x of pack.extraHours || []) out[x.id] = !!(e && typeof e === 'object' && e[x.id] === true);
    return out;
  }

  /* The park's seasonal event on a date, if any (pack.seasons: [{ id, name, from, to, style, lands }]).
   * style is a generic look the app knows ('winter', 'halloween'); dates come from the park's announcements. */
  function seasonFor(pack, date) {
    if (!isDate(date)) return null;
    const s = (pack.seasons || []).find(s => isDate(s.from) && isDate(s.to) && s.from <= date && date <= s.to);
    if (s) return s;
    // a country holiday (pack.holidays, from holidays/<country>.json): a one-day touch on the day or its observed day
    const h = (Array.isArray(pack.holidays) ? pack.holidays : []).find(h => h.date === date || h.observed === date);
    return h ? { id: h.id, name: h.name, from: date, to: date, style: h.style, lands: [], holiday: true } : null;
  }

  // Default arrival: a while before opening (pack.arrival.beforeOpenMin, 60 if not set).
  function arriveTime(pack, setup, open) {
    if (setup && Number.isFinite(setup.arriveAt)) return setup.arriveAt;
    const b = pack.arrival && Number.isFinite(pack.arrival.beforeOpenMin) ? pack.arrival.beforeOpenMin : 60;
    return open - b;
  }

  /* When the smart plan starts, and whether today's live data applies.
   * o: { date, today, now (park minutes), open, close, arrive }
   * Today: from now (or the arrival, if that is still ahead), using live waits. A stop is never planned in the past,
   * so a visitor who arrives after opening (or late in the day) gets a day that starts now.
   * Another day: from the arrival time, never before opening, with typical waits only.
   * late = true when today's plan starts after both opening and the planned arrival (the visitor is running late). */
  function planStart(o) {
    const live = o.date === o.today;
    let t0 = Math.max(o.open, Number.isFinite(o.arrive) ? o.arrive : o.open), late = false;
    if (live && Number.isFinite(o.now) && o.now > t0) { t0 = o.now; late = true; }
    return { t0, live, late };
  }

  return { shutOn, parkClosed, foodInfo, VERSION, inExtra, runs, openPart, running, usualTimes, isDate, localMin, hoursFor, extrasFor, normalizeExtra, stays, stayOf, defaultStay, normalizeStay, stayExtra, stayArrival, arrivalStay, arriveTime, planStart, todayIn, dayLabel, dayStatus, normalizeDay, toMin, fmt, heightPicks, fits, unmet, canDo, normalizeNeeds, presetIds, matchPreset, defaults, defaultFood, normalize, mealFromAdds, isMeal, normalizeFood, arrivalMode, keepIds, retimeFixed, diff, summary,
    places, place, placeGroups, meal, moveByTime, normalizeAdds, seasonFor, rideTimes, setRideTimes, rideCap, placeStop, normalizeKeep, copySetup, copiedOrder, normalizeLocks, groupFor, groupNext, lockStop, unlockStop, relock, isLocked, addStop, insertStop, removeStop, insertCheapest, MAX_RIDES, RIDES_AHEAD };
})();
if (typeof module === 'object' && module.exports) module.exports = PLANSETUP;
