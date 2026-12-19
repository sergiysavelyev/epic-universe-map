package io.github.sergiysavelyev.parkdaymap;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.drawable.Icon;
import android.os.Build;
import java.util.Collections;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Phone alerts for the visit day: what the web app asked for (the day's stops, alert choices and
 * texts), the stops marked done from a notification, and the notifications themselves.
 *
 * Everything here stays on the phone (app-private SharedPreferences). The web app sends the
 * config through ParkAlertsPlugin.start(); nothing park-specific is hard-coded in this file.
 * The rules (which stops, when to remind) live in src/core/alerts.js; this is only the platform side.
 */
final class AlertStore {
    static final String PREFS = "parkAlerts";
    static final String CH_ALERT = "alerts";      // heads-up: at your stop, time to go, shorter line
    static final String CH_FOLLOW = "follow";     // quiet ongoing notice while the phone watches the day
    static final int ID_FOLLOW = 1001, ID_AT = 1002, ID_TIP = 1003, ID_DONE = 1004, ID_LIVE = 1005, ID_GO = 2000;
    static final String ACT_DONE = "io.github.sergiysavelyev.parkdaymap.alerts.DONE";
    static final String ACT_STOP = "io.github.sergiysavelyev.parkdaymap.alerts.STOP";
    static final String ACT_GO = "io.github.sergiysavelyev.parkdaymap.alerts.GO";
    static final String ACT_LIVE = "io.github.sergiysavelyev.parkdaymap.alerts.LIVE";
    static final int ACCENT = 0xFFFF9F43;          // the icon's orbit orange (red stays the route colour)
    static final int HERE = 0xFF34C759;            // the live card's "time at the stop" part (Sergiy: green for time inside)

    private AlertStore() {}

    static SharedPreferences prefs(Context c) {
        return c.getApplicationContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    static JSONObject cfg(Context c) {
        try {
            String s = prefs(c).getString("cfg", null);
            return s == null ? null : new JSONObject(s);
        } catch (Exception e) {
            return null;
        }
    }

    static JSONArray arr(Context c, String key) {
        try {
            return new JSONArray(prefs(c).getString(key, "[]"));
        } catch (Exception e) {
            return new JSONArray();
        }
    }

    static String text(JSONObject cfg, String key, String dflt) {
        JSONObject t = cfg == null ? null : cfg.optJSONObject("text");
        String v = t == null ? null : t.optString(key, null);
        return v == null || v.isEmpty() ? dflt : v;
    }

    static boolean doneHere(Context c, String id) {
        JSONArray d = arr(c, "doneLocal");
        for (int i = 0; i < d.length(); i++) if (id.equals(d.optString(i))) return true;
        return false;
    }

    /** The stop the visitor is on now: the first one in plan order not marked done. */
    static JSONObject current(Context c, JSONObject cfg) {
        return nextAfter(c, cfg, null);
    }

    /** The first stop not done after `id` (or from the start when id is null). */
    static JSONObject nextAfter(Context c, JSONObject cfg, String id) {
        JSONArray st = cfg == null ? null : cfg.optJSONArray("stops");
        if (st == null) return null;
        boolean past = id == null;
        for (int i = 0; i < st.length(); i++) {
            JSONObject s = st.optJSONObject(i);
            if (s == null) continue;
            String sid = s.optString("id");
            if (!past) {
                if (sid.equals(id)) past = true;
                continue;
            }
            if (!doneHere(c, sid)) return s;
        }
        return null;
    }

    static JSONObject stop(JSONObject cfg, String id) {
        JSONArray st = cfg == null ? null : cfg.optJSONArray("stops");
        if (st == null) return null;
        for (int i = 0; i < st.length(); i++) {
            JSONObject s = st.optJSONObject(i);
            if (s != null && id.equals(s.optString("id"))) return s;
        }
        return null;
    }

    /** Mark a stop done from a notification: kept for the web app to pick up (takeDone). */
    static synchronized void markDone(Context c, String id) {
        JSONObject cfg = cfg(c);
        if (cfg == null || id == null || doneHere(c, id)) return;
        try {
            JSONObject e = new JSONObject();
            e.put("id", id);
            e.put("park", cfg.optString("park"));
            e.put("date", cfg.optString("date"));
            e.put("t", System.currentTimeMillis());
            JSONArray ev = arr(c, "events");
            ev.put(e);
            JSONArray d = arr(c, "doneLocal");
            d.put(id);
            prefs(c).edit().putString("events", ev.toString()).putString("doneLocal", d.toString())
                    .putString("doneAtId", id).putLong("doneAt", System.currentTimeMillis()).apply();
        } catch (Exception ignored) {
        }
    }

    static synchronized JSONArray takeEvents(Context c) {
        JSONArray ev = arr(c, "events");
        prefs(c).edit().remove("events").apply();
        return ev;
    }

    static void channels(Context c) {
        if (Build.VERSION.SDK_INT < 26) return;
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        NotificationChannel a = new NotificationChannel(CH_ALERT, "Day alerts", NotificationManager.IMPORTANCE_HIGH);
        a.setDescription("At your stop, time to go, and shorter lines nearby. Only the ones you turn on in My day.");
        NotificationChannel f = new NotificationChannel(CH_FOLLOW, "Following your day", NotificationManager.IMPORTANCE_LOW);
        f.setDescription("Your next stop on the lock screen, and the notice while the app checks your location for your alerts. Tap Stop for today to end it.");
        f.setShowBadge(false);
        nm.createNotificationChannel(a);
        nm.createNotificationChannel(f);
    }

    static PendingIntent openApp(Context c) {
        Intent i = c.getPackageManager().getLaunchIntentForPackage(c.getPackageName());
        if (i == null) i = new Intent(c, MainActivity.class);
        i.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        return PendingIntent.getActivity(c, 0, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    static PendingIntent action(Context c, String act, String id, int code) {
        Intent i = new Intent(c, AlertReceiver.class).setAction(act);
        if (id != null) i.putExtra("id", id);
        return PendingIntent.getBroadcast(c, code, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    static final String EXTRA_MAP = "parkloop.showMap";

    /** Opens the app on the map at stop `id` (Show map on the "X done" notice). The app reads it via takeOpen / "open". */
    static PendingIntent showMap(Context c, String id) {
        Intent i = c.getPackageManager().getLaunchIntentForPackage(c.getPackageName());
        if (i == null) i = new Intent(c, MainActivity.class);
        i.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP).putExtra(EXTRA_MAP, id == null ? "" : id);
        return PendingIntent.getActivity(c, 3, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    static Notification.Builder builder(Context c, String ch) {
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(c, ch) : new Notification.Builder(c);
        return b.setSmallIcon(R.drawable.ic_stat_parkloop).setColor(ACCENT).setContentIntent(openApp(c));
    }

    static boolean stoppedToday(Context c, JSONObject cfg) {
        return cfg != null && cfg.optString("date").equals(prefs(c).getString("stopped", ""));
    }

    /**
     * The live card: your next stop, when to leave and when you join the line, with a walking progress bar
     * and a countdown. On Android 16+ it asks to be a Live Update (lock screen, status bar chip, always-on).
     * Each stop from the web app carries go / join (ms) and the three texts t0 (before you leave),
     * t1 (walking) and t2 (at the stop), so nothing here is park-specific. Null when there is nothing to show.
     */
    static Notification live(Context c, JSONObject cfg) {
        long now = System.currentTimeMillis();
        if (cfg == null || !cfg.optBoolean("live") || now > cfg.optLong("until", Long.MAX_VALUE) || stoppedToday(c, cfg)) return null;
        JSONObject s = current(c, cfg);
        if (s == null || !s.has("join")) return null;
        // Two parts: the walk (orange), then the time at the stop (green, from when you got there). LiveBar has the rules.
        SharedPreferences p = prefs(c);
        boolean here = s.has("here") || s.optString("id").equals(p.getString("hereId", ""));
        LiveBar bar = bar(c, s, here, now);
        int phase = bar.phase, walkPct = bar.walkPct, prog = bar.prog;
        long target = bar.target, endAt = bar.end;
        String body = s.optString("t" + phase, "");
        // the plan's times were old (marked done from the card): the walking text with the new arrival time
        if (bar.shifted && phase == 1 && s.has("t1f")) {
            try { body = String.format(s.optString("t1f"), android.text.format.DateFormat.getTimeFormat(c).format(new java.util.Date(bar.join))); }
            catch (Exception ignored) { }
        }
        if (bar.late) body = text(cfg, "almost", "Almost there.");
        String title = s.optString("name");
        long left = Math.max(0, (endAt - now + 59999) / 60000);
        // you are at this stop: the card says so, with the time left there (one notice, not a second "At ...?" one)
        if (here) {
            title = String.format(text(cfg, "atTitle", "At %s?"), s.optString("name"));
            body = left > 0 ? String.format(text(cfg, "atLeft", "About %d min here (estimate). Tap Mark done when you're finished."), left)
                    : text(cfg, "atBody", "Tap Mark done when you're finished here.");
        }
        Notification.Builder b = builder(c, CH_FOLLOW).setContentTitle(title).setContentText(body)
                .setOngoing(true).setOnlyAlertOnce(true).setCategory(Notification.CATEGORY_PROGRESS)
                .addAction(new Notification.Action.Builder(null, text(cfg, "done", "Mark done"), action(c, ACT_DONE, s.optString("id"), 1)).build())
                .addAction(new Notification.Action.Builder(null, text(cfg, "stop", "Stop for today"), action(c, ACT_STOP, null, 2)).build());
        if (target > now) {
            b.setWhen(target).setShowWhen(true).setUsesChronometer(true);
            if (Build.VERSION.SDK_INT >= 24) b.setChronometerCountDown(true);
        } else b.setShowWhen(false);
        if (Build.VERSION.SDK_INT >= 36) {
            java.util.List<Notification.ProgressStyle.Segment> seg = new java.util.ArrayList<>();
            seg.add(new Notification.ProgressStyle.Segment(walkPct).setColor(ACCENT));
            seg.add(new Notification.ProgressStyle.Segment(100 - walkPct).setColor(HERE));
            Notification.ProgressStyle ps = new Notification.ProgressStyle().setStyledByProgress(true).setProgress(prog)
                    .setProgressSegments(seg)
                    .setProgressPoints(Collections.singletonList(new Notification.ProgressStyle.Point(walkPct).setColor(HERE)))
                    .setProgressTrackerIcon(Icon.createWithResource(c, phase == 2 ? R.drawable.ic_here : R.drawable.ic_walk));
            b.setStyle(ps);
            long mins = Math.max(0, (target - now + 59999) / 60000);
            promote(b, bar.late ? text(cfg, "soon", "Soon") : phase < 2 || mins > 0 ? String.format(text(cfg, "min", "%d min"), mins) : text(cfg, "here", "Here"));
        } else {
            b.setProgress(100, prog, false);
        }
        return b.build();
    }

    /** The bar for stop s now. doneAt counts only when it was the stop just before s that you marked done on the card. */
    static LiveBar bar(Context c, JSONObject s, boolean here, long now) {
        SharedPreferences p = prefs(c);
        long join = s.optLong("join"), doneAt = 0;
        JSONObject nx = nextAfter(c, cfg(c), p.getString("doneAtId", ""));
        if (nx != null && nx.optString("id").equals(s.optString("id"))) doneAt = p.getLong("doneAt", 0);
        long hereAt = s.has("here") ? s.optLong("here") : here ? p.getLong("hereAt", now) : 0;
        return LiveBar.of(s.optLong("go", join), join, s.optLong("end", 0), here, hereAt, doneAt, now);
    }

    /** Android 16+: ask for a Live Update with a short status bar chip (by reflection, so older SDKs never see the calls). */
    private static void promote(Notification.Builder b, String chip) {
        try {
            Notification.Builder.class.getMethod("setRequestPromotedOngoing", boolean.class).invoke(b, true);
        } catch (Exception ignored) {
        }
        try {
            Notification.Builder.class.getMethod("setShortCriticalText", String.class).invoke(b, chip);
        } catch (Exception ignored) {
        }
    }

    /** May this app show Live Updates? (Android 16+; the visitor can turn it off per app.) Null when the phone has none. */
    static Boolean canPromote(Context c) {
        if (Build.VERSION.SDK_INT < 36) return null;
        try {
            NotificationManager nm = c.getSystemService(NotificationManager.class);
            return (Boolean) NotificationManager.class.getMethod("canPostPromotedNotifications").invoke(nm);
        } catch (Exception e) {
            return null;
        }
    }

    /** Show, move on or take away the live card, and wake it again at its next step. While the location
     *  watch runs, the card is the watch's own notice (one notification, not two). */
    static void postLive(Context c) {
        JSONObject cfg = cfg(c);
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        Notification n = live(c, cfg);
        if (n == null) {
            nm.cancel(ID_LIVE);
            AlertReceiver.liveAlarm(c, 0);
            if (AlertService.instance != null) refreshFollowing(c);
            return;
        }
        if (AlertService.instance != null) {
            nm.cancel(ID_LIVE);
            nm.notify(ID_FOLLOW, n);
        } else nm.notify(ID_LIVE, n);
        JSONObject s = current(c, cfg);
        long now = System.currentTimeMillis();
        SharedPreferences p = prefs(c);
        LiveBar bar = bar(c, s, s.has("here") || s.optString("id").equals(p.getString("hereId", "")), now);
        long go = bar.go, join = bar.join, end = bar.end;
        long next = now < go ? go : now < join ? Math.min(join, now + 120000) : end > now ? Math.min(end, now + 120000) : cfg.optLong("until", 0);
        AlertReceiver.liveAlarm(c, next);
    }

    /** The quiet ongoing notice of the foreground service: your stop now, and Stop. With the live card on, the card. */
    static Notification following(Context c, JSONObject cfg) {
        Notification card = live(c, cfg);
        if (card != null) return card;
        JSONObject cur = current(c, cfg);
        String title = cur == null ? text(cfg, "following", "Following your day")
                : String.format(text(cfg, "next", "Next: %s"), cur.optString("name"));
        String body = text(cfg, "followBody", "Alerts on for your day. Location stays on this phone.");
        return builder(c, CH_FOLLOW).setContentTitle(title).setContentText(body).setOngoing(true).setOnlyAlertOnce(true)
                .setCategory(Notification.CATEGORY_SERVICE)
                .addAction(new Notification.Action.Builder(null, text(cfg, "stop", "Stop for today"), action(c, ACT_STOP, null, 2)).build())
                .build();
    }

    static void refreshFollowing(Context c) {
        JSONObject cfg = cfg(c);
        if (cfg == null || AlertService.instance == null) return;
        c.getSystemService(NotificationManager.class).notify(ID_FOLLOW, following(c, cfg));
    }

    /** "At Stardust Racers?" with Mark done, after a few minutes at the stop. */
    static void postAt(Context c, JSONObject cfg, JSONObject s) {
        String id = s.optString("id"), name = s.optString("name");
        // the live card is up for this stop: it turns into the "At ...?" notice instead of a second notification
        // when you got there: the start of the time in range (the dwell), else now
        SharedPreferences p = prefs(c);
        long since = id.equals(p.getString("dwellId", "")) ? p.getLong("since", 0) : 0;
        p.edit().putString("hereId", id).putLong("hereAt", since > 0 ? since : System.currentTimeMillis()).apply();
        JSONObject cur = current(c, cfg);
        if (live(c, cfg) != null && cur != null && id.equals(cur.optString("id"))) {
            prefs(c).edit().putString("atId", id).apply();
            postLive(c);
            return;
        }
        Notification n = builder(c, CH_ALERT)
                .setContentTitle(String.format(text(cfg, "atTitle", "At %s?"), name))
                .setContentText(text(cfg, "atBody", "Tap Mark done when you're finished here."))
                .setCategory(Notification.CATEGORY_REMINDER).setAutoCancel(true)
                .addAction(new Notification.Action.Builder(null, text(cfg, "done", "Mark done"), action(c, ACT_DONE, id, 1)).build())
                .build();
        c.getSystemService(NotificationManager.class).notify(ID_AT, n);
        prefs(c).edit().putString("atId", id).apply();
    }

    /** Short confirmation after Mark done, with the next stop. Goes away on its own. */
    static void postDone(Context c, JSONObject cfg, String id) {
        JSONObject s = stop(cfg, id), nx = nextAfter(c, cfg, id);
        if (nx == null) nx = current(c, cfg);
        String name = s == null ? "" : s.optString("name");
        String body;
        if (nx == null) body = text(cfg, "allDone", "That was your last stop.");
        else if (nx.has("walk") && !nx.isNull("walk"))
            body = String.format(text(cfg, "nextWalk", "Next: %s, about %d min walk"), nx.optString("name"), nx.optInt("walk"));
        else body = String.format(text(cfg, "next", "Next: %s"), nx.optString("name"));
        Notification.Builder b = builder(c, CH_FOLLOW).setContentTitle(String.format(text(cfg, "doneTitle", "%s done"), name))
                .setContentText(body).setAutoCancel(true);
        // Show map (Sergiy 2026-12-19): straight to the map with the walk to the next stop
        if (nx != null) b.addAction(new Notification.Action.Builder(null, text(cfg, "showMap", "Show map"), showMap(c, nx.optString("id"))).build());
        if (Build.VERSION.SDK_INT >= 26) b.setTimeoutAfter(nx != null ? 60000 : 12000);
        c.getSystemService(NotificationManager.class).notify(ID_DONE, b.build());
    }

    /** Short confirmation after Stop for today, so the tap visibly did something. Goes away on its own. */
    static void postStopped(Context c, JSONObject cfg) {
        Notification.Builder b = builder(c, CH_FOLLOW).setContentTitle(text(cfg, "stoppedTitle", "Stopped for today"))
                .setContentText(text(cfg, "stoppedBody", "Turn alerts back on in My day > Alerts.")).setAutoCancel(true);
        if (Build.VERSION.SDK_INT >= 26) b.setTimeoutAfter(8000);
        c.getSystemService(NotificationManager.class).notify(ID_DONE, b.build());
    }

    static void post(Context c, int id, String title, String body) {
        Notification n = builder(c, CH_ALERT).setContentTitle(title).setContentText(body)
                .setStyle(new Notification.BigTextStyle().bigText(body)).setAutoCancel(true)
                .setCategory(Notification.CATEGORY_REMINDER).build();
        c.getSystemService(NotificationManager.class).notify(id, n);
    }

    static void cancel(Context c, int id) {
        c.getSystemService(NotificationManager.class).cancel(id);
    }
}
