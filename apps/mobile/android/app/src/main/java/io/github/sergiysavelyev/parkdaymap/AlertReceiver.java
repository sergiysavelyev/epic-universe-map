package io.github.sergiysavelyev.parkdaymap;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Notification buttons and timed reminders, handled without opening the app:
 * - Mark done: records the stop as done (the app folds it into the day's progress next time it runs),
 *   then shows a short "done, next: ..." note.
 * - Stop for today: ends the location watch for this visit day.
 * - Time to go: a reminder the app scheduled before a table booking or a show.
 * - Live card: moves the lock-screen card on when it is time to go and when you reach the line.
 */
public class AlertReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context c, Intent in) {
        String act = in.getAction();
        if (act == null) return;
        JSONObject cfg = AlertStore.cfg(c);
        if (AlertStore.ACT_DONE.equals(act)) {
            String id = in.getStringExtra("id");
            if (id == null || cfg == null) return;
            AlertStore.markDone(c, id);
            AlertStore.cancel(c, AlertStore.ID_AT);
            AlertStore.postDone(c, cfg, id);
            ParkAlertsPlugin.done(id);
            AlertStore.refreshFollowing(c);
            if (AlertService.instance != null) AlertService.instance.refresh();
            AlertStore.postLive(c);
        } else if (AlertStore.ACT_STOP.equals(act)) {
            // Saved first (commit, not apply), so nothing can bring the watch or the card back today.
            if (cfg != null) AlertStore.prefs(c).edit().putString("stopped", cfg.optString("date")).commit();
            AlertService.stop(c);
            // Take the notices away ourselves too: the service may already be gone (killed by the phone)
            // while its notice was left behind, and then stopping the service alone changes nothing.
            AlertStore.cancel(c, AlertStore.ID_FOLLOW);
            AlertStore.cancel(c, AlertStore.ID_LIVE);
            AlertStore.cancel(c, AlertStore.ID_AT);
            liveAlarm(c, 0);
            AlertStore.postStopped(c, cfg);
            ParkAlertsPlugin.stopped();
        } else if (AlertStore.ACT_LIVE.equals(act)) {
            AlertStore.postLive(c);
        } else if (AlertStore.ACT_GO.equals(act)) {
            // still wanted? (alerts may have been turned off or the day moved since it was scheduled)
            // order-ahead reminders (id "<stop>:order") come with any alert on; the others need Time to go
            String id = in.getStringExtra("id");
            boolean order = id != null && id.endsWith(":order");
            if (cfg == null || (!cfg.optBoolean("go") && !order) || !cfg.optString("date").equals(in.getStringExtra("date"))) return;
            if (order) id = id.substring(0, id.length() - 6);
            if (id != null && AlertStore.doneHere(c, id)) return;
            AlertStore.post(c, AlertStore.ID_GO + in.getIntExtra("n", 0), in.getStringExtra("title"), in.getStringExtra("body"));
        }
    }

    /** Wake the live card at `at` (ms) to move it on; 0 cancels. Inexact, so the card's own countdown carries it meanwhile. */
    static void liveAlarm(Context c, long at) {
        AlarmManager am = c.getSystemService(AlarmManager.class);
        Intent i = new Intent(c, AlertReceiver.class).setAction(AlertStore.ACT_LIVE);
        if (at <= 0) {
            PendingIntent p = PendingIntent.getBroadcast(c, 90, i, PendingIntent.FLAG_NO_CREATE | PendingIntent.FLAG_IMMUTABLE);
            if (p != null) {
                am.cancel(p);
                p.cancel();
            }
            return;
        }
        PendingIntent p = PendingIntent.getBroadcast(c, 90, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, p);
    }

    /** Replace the scheduled time-to-go reminders with the ones in cfg.reminders ([{id, at (ms), title, body}]). */
    static void schedule(Context c, JSONObject cfg) {
        AlarmManager am = c.getSystemService(AlarmManager.class);
        int old = AlertStore.prefs(c).getInt("goCount", 0);
        for (int n = 0; n < old; n++) {
            PendingIntent p = PendingIntent.getBroadcast(c, 100 + n, new Intent(c, AlertReceiver.class).setAction(AlertStore.ACT_GO),
                    PendingIntent.FLAG_NO_CREATE | PendingIntent.FLAG_IMMUTABLE);
            if (p != null) {
                am.cancel(p);
                p.cancel();
            }
        }
        // the web app only sends Time to go reminders when that is on; order-ahead ones come with any alert
        JSONArray r = cfg != null ? cfg.optJSONArray("reminders") : null;
        int count = 0;
        long now = System.currentTimeMillis();
        if (r != null) {
            for (int n = 0; n < r.length() && count < 20; n++) {
                JSONObject x = r.optJSONObject(n);
                if (x == null || x.optLong("at") <= now) continue;
                Intent i = new Intent(c, AlertReceiver.class).setAction(AlertStore.ACT_GO)
                        .putExtra("id", x.optString("id")).putExtra("title", x.optString("title")).putExtra("body", x.optString("body"))
                        .putExtra("date", cfg.optString("date")).putExtra("n", count);
                PendingIntent p = PendingIntent.getBroadcast(c, 100 + count, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
                // Inexact but allowed in Doze: it may come a few minutes late, which is why reminders leave spare time.
                am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, x.optLong("at"), p);
                count++;
            }
        }
        AlertStore.prefs(c).edit().putInt("goCount", count).apply();
    }
}
