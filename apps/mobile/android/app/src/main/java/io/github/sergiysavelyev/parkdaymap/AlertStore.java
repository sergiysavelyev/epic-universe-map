package io.github.sergiysavelyev.parkdaymap;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;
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
    static final int ID_FOLLOW = 1001, ID_AT = 1002, ID_TIP = 1003, ID_DONE = 1004, ID_GO = 2000;
    static final String ACT_DONE = "io.github.sergiysavelyev.parkdaymap.alerts.DONE";
    static final String ACT_STOP = "io.github.sergiysavelyev.parkdaymap.alerts.STOP";
    static final String ACT_GO = "io.github.sergiysavelyev.parkdaymap.alerts.GO";
    static final int ACCENT = 0xFFFF9F43;          // the icon's orbit orange (red stays the route colour)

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
            prefs(c).edit().putString("events", ev.toString()).putString("doneLocal", d.toString()).apply();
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
        f.setDescription("Shown while the app checks your location for your alerts. Tap Stop to end it for the day.");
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

    static Notification.Builder builder(Context c, String ch) {
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(c, ch) : new Notification.Builder(c);
        return b.setSmallIcon(R.drawable.ic_stat_parkloop).setColor(ACCENT).setContentIntent(openApp(c));
    }

    /** The quiet ongoing notice of the foreground service: your stop now, and Stop. */
    static Notification following(Context c, JSONObject cfg) {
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
        if (Build.VERSION.SDK_INT >= 26) b.setTimeoutAfter(12000);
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
