/* The morning holding area: where staff keep people before the park (or the next land) opens. Pure functions, no DOM,
 * no park data: the spots come from the park pack `holds` (see parks/README.md). Sergiy 2027-01-02: shown in every park,
 * only as a mark on the map (never a stop), until you cross it or your first ride is done.
 * A hold: { xy: [x, y], dir: [dx, dy] (the way people walk once let go), width, lands, rides, who, arrive, left, right, showUntil }.
 */
const PARKHOLDS = (function () {
  const UNTIL = 30;    // minutes after the regular opening when a mark goes by itself (everyone has been let in by then)
  const NEAR = 6;      // metres beside the line that still count as walking through it
  const PAST = 12;     // metres beyond the line before a GPS fix counts as across (people stand right at it, GPS drifts)
  const REACH = 60;    // ... and how far beyond it a fix still tells

  // position against the line: along = metres past it (negative before it), side = metres from its middle
  function rel(h, x, y) {
    const d = Math.hypot(h.dir[0], h.dir[1]) || 1, ux = h.dir[0] / d, uy = h.dir[1] / d, dx = x - h.xy[0], dy = y - h.xy[1];
    return { along: dx * ux + dy * uy, side: dx * uy - dy * ux };
  }

  // does this walk go through the line, the right way round?
  function onPath(h, path) {
    for (let i = 1; i < (path || []).length; i++) {
      const a = rel(h, path[i - 1][0], path[i - 1][1]), b = rel(h, path[i][0], path[i][1]);
      if (a.along > 0 || b.along <= 0) continue;
      const t = a.along / (a.along - b.along);
      if (Math.abs(a.side + (b.side - a.side) * t) <= (h.width || 8) / 2 + NEAR) return true;
    }
    return false;
  }

  /* The one holding area on your way to the first ride, or null. o = { ride, land, path, early, arrive, ownDoor }:
   *   path     the walk from the gate to that ride: the line it goes through wins
   *   ride, land   else the area the pack lists for the ride, then for its land, then one for the whole park
   *   early    true when you have the early hour (who: 'early' / 'regular' areas differ in some parks)
   *   arrive   the way you come in; ownDoor = that way has its own entrance, so only areas listing it count */
  function pick(holds, o) {
    const ok = (holds || []).filter(h => h && Array.isArray(h.xy) && Array.isArray(h.dir) && (!h.who || (h.who === 'early') === !!o.early) &&
      (h.arrive ? h.arrive.includes(o.arrive) : !o.ownDoor));
    return ok.find(h => onPath(h, o.path)) || ok.find(h => (h.rides || []).includes(o.ride)) ||
      ok.find(h => o.land && (h.lands || []).includes(o.land)) || ok.find(h => !h.rides && !h.lands) || null;
  }

  // a GPS fix beyond the line, on the walk it closes
  function crossed(h, x, y, acc) {
    const r = rel(h, x, y), a = acc || 0;
    return a <= 40 && r.along > Math.max(PAST, a) && r.along < REACH && Math.abs(r.side) <= (h.width || 8) / 2 + NEAR * 2;
  }

  /* is it still ahead of you? d = { day: -1 past, 0 today, 1 later; now, start (minutes), regOpen, rideDone, crossed }
   * A day that starts after opening never meets it. */
  function ahead(h, d) {
    if (d.day < 0 || d.rideDone || d.crossed || d.start >= d.regOpen) return false;
    return d.day > 0 || d.now < d.regOpen + (h.showUntil === undefined ? UNTIL : h.showUntil);
  }

  return { rel, onPath, pick, crossed, ahead };
})();
if (typeof module === 'object' && module.exports) module.exports = PARKHOLDS;
