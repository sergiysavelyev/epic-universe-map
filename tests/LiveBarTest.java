// The live card's bar rules (apps/mobile/android/.../LiveBar.java), on any JVM:
//   javac -d /tmp/lb apps/mobile/android/app/src/main/java/io/github/sergiysavelyev/parkdaymap/LiveBar.java tests/LiveBarTest.java
//   java -cp /tmp/lb io.github.sergiysavelyev.parkdaymap.LiveBarTest
package io.github.sergiysavelyev.parkdaymap;

public class LiveBarTest {
    static int fails = 0;
    static void check(boolean c, String m) { System.out.println((c ? "PASS " : "FAIL ") + m); if (!c) fails++; }
    static final long MIN = 60000, T = 1_800_000_000_000L;

    public static void main(String[] a) {
        // Sergiy 2026-12-19 16:03: Mine-Cart Madness marked done on the card, running behind the plan. The card for
        // Monsters Unchained (10 min walk) had the plan's old times: leave 15:30, in line 15:40, end 17:27.
        long go = T, join = T + 10 * MIN, end = T + 117 * MIN, now = T + 33 * MIN;
        LiveBar b = LiveBar.of(go, join, end, false, 0, now, now);
        check(b.phase == 1, "just marked done, 10 min walk ahead: walking, not at the stop (phase " + b.phase + ")");
        check(b.prog < b.walkPct, "the figure is in the orange walk part (" + b.prog + " < " + b.walkPct + ")");
        check(b.join == now + 10 * MIN && b.shifted && !b.late, "the walk is re-timed from when you finished: arrive in 10 min");
        check(b.target == b.join, "countdown to arrival");
        // the same old times without a card Mark done (the app had not re-planned): still walking, never green
        b = LiveBar.of(go, join, end, false, 0, 0, now);
        check(b.phase == 1 && b.late && b.prog < b.walkPct, "later than planned but not there: 'Almost there', not green");
        // 9 min into the re-timed walk: moving along the orange part
        LiveBar w = LiveBar.of(go, join, end, false, 0, now, now + 9 * MIN);
        LiveBar w0 = LiveBar.of(go, join, end, false, 0, now, now + 1 * MIN);
        check(w.phase == 1 && w.prog > w0.prog && w.prog < w.walkPct, "the figure walks forward and stays orange");
        // arrived (the app or the dwell said so): green, from the arrival
        LiveBar h = LiveBar.of(go, join, end, true, now + 11 * MIN, now, now + 12 * MIN);
        check(h.phase == 2 && h.prog >= h.walkPct, "arrived: the green part");
        check(h.end == now + 11 * MIN + (end - join), "time left counts from when you got there");
        // on time, fresh plan: before leaving, then walking
        LiveBar f = LiveBar.of(T + 40 * MIN, T + 50 * MIN, T + 80 * MIN, false, 0, 0, T + 35 * MIN);
        check(f.phase == 0 && f.target == T + 40 * MIN && !f.shifted, "before leaving: countdown to leave");
        System.out.println(fails == 0 ? "ALL PASS" : fails + " FAILED");
        if (fails > 0) System.exit(1);
    }
}
