package io.github.sergiysavelyev.parkdaymap;

/**
 * The live card's bar for one stop, as plain numbers (no Android classes, so tests/LiveBarTest.java runs it on
 * any JVM). Two parts (Sergiy 2026-12-19): the walk there (orange), then the time at the stop (green).
 *
 * The green part starts only once you are really there: the app or the dwell said so (here). Being past the
 * planned arrival time is not arriving (Sergiy 2026-12-19: right after Mark done on Mine-Cart Madness the card
 * for Monsters Unchained, a 10 min walk away, already said "Mark done after the ride", in green).
 *
 * The plan's times can be old when you mark a stop done from the card before the app re-plans: then the walk
 * starts from when you finished (doneAt), as the app's own re-timing does.
 */
final class LiveBar {
    long go, join, end, target;
    int phase;        // 0 before you leave, 1 walking (also when later than planned), 2 at the stop
    boolean late;     // walking and past the (re-timed) arrival time: "Almost there", no countdown
    boolean shifted;  // times moved to start from doneAt
    int walkPct, prog;

    /** go, join, end: the plan's ms (end 0 = unknown); here: you got there (hereAt ms, 0 = unknown); doneAt: the
     *  previous stop was marked done on the card at this ms (0 = not). */
    static LiveBar of(long go, long join, long end, boolean here, long hereAt, long doneAt, long now) {
        LiveBar b = new LiveBar();
        go = Math.min(go, join);
        if (!here && doneAt > go) {
            long sh = doneAt - go;
            go += sh; join += sh; if (end > 0) end += sh;
            b.shifted = true;
        }
        long walkMs = Math.max(60000, join - go), stayMs = Math.max(60000, (end > join ? end : join + 20 * 60000) - join);
        long arrAt = here ? (hereAt > 0 ? hereAt : now) : join;
        b.go = go; b.join = join; b.end = arrAt + stayMs;
        b.phase = here ? 2 : now < go ? 0 : 1;
        b.late = b.phase == 1 && now >= join;
        b.target = b.phase == 0 ? go : b.phase == 1 ? join : b.end;
        b.walkPct = (int) Math.max(8, Math.min(92, walkMs * 100 / (walkMs + stayMs)));
        // walking never reaches the green part: the figure waits at the end of the walk until you arrive
        b.prog = b.phase == 0 ? 0 : b.phase == 1 ? (int) Math.max(0, Math.min(b.walkPct - 1, (now - go) * b.walkPct / walkMs))
                : b.walkPct + (int) Math.max(0, Math.min(99 - b.walkPct, (now - arrAt) * (100 - b.walkPct) / stayMs));
        return b;
    }
}
