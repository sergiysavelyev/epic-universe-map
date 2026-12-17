package io.github.sergiysavelyev.parkdaymap;

import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.location.Location;
import android.location.LocationListener;
import android.location.LocationManager;
import android.location.LocationRequest;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Watches the visitor's location while the app is in the background, on the visit day only,
 * for the alerts they turned on. After a few minutes at the stop they are on now, it posts
 * "At <stop>?" with a Mark done button (AlertStore.postAt).
 *
 * Battery: far from the stop it asks for a rough fix every couple of minutes; only within a few
 * hundred metres does it ask for precise fixes, and once the alert is out it slows down again.
 * It stops itself after the day's end time (the web app sends it), when every stop is done, or
 * when the visitor taps Stop. Fixes are used here and never stored or sent anywhere.
 *
 * The "at the stop" rule mirrors PARKALERTS.inside/dwellStep in src/core/alerts.js. Keep them in step.
 */
public class AlertService extends Service implements LocationListener {
    static volatile AlertService instance;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private LocationManager lm;
    private int tier = -1;
    private final Runnable tick = new Runnable() {
        @Override
        public void run() {
            if (!check()) return;
            handler.postDelayed(this, 5 * 60000);
        }
    };

    static boolean start(Context c) {
        try {
            if (instance != null) {
                instance.refresh();
                return true;
            }
            Intent i = new Intent(c, AlertService.class);
            if (Build.VERSION.SDK_INT >= 26) c.startForegroundService(i);
            else c.startService(i);
            return true;
        } catch (Exception e) {
            return false;   // e.g. Android refuses to start it from the background: the app retries when opened
        }
    }

    static void stop(Context c) {
        AlertService s = instance;
        if (s != null) s.quit();
        try {
            c.stopService(new Intent(c, AlertService.class));
        } catch (Exception ignored) {
        }
    }

    /** Leave the foreground and take the notice away now, then stop. */
    void quit() {
        handler.removeCallbacksAndMessages(null);
        try {
            if (lm != null) lm.removeUpdates(this);
        } catch (Exception ignored) {
        }
        try {
            if (Build.VERSION.SDK_INT >= 24) stopForeground(STOP_FOREGROUND_REMOVE);
            else stopForeground(true);
        } catch (Exception ignored) {
        }
        stopSelf();
    }

    @Override
    public void onCreate() {
        super.onCreate();
        AlertStore.channels(this);
        lm = (LocationManager) getSystemService(LOCATION_SERVICE);
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        JSONObject cfg = AlertStore.cfg(this);
        try {
            if (Build.VERSION.SDK_INT >= 29) startForeground(AlertStore.ID_FOLLOW, AlertStore.following(this, cfg), ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION);
            else startForeground(AlertStore.ID_FOLLOW, AlertStore.following(this, cfg));
        } catch (Exception e) {
            stopSelf();
            return START_NOT_STICKY;
        }
        instance = this;
        AlertStore.cancel(this, AlertStore.ID_LIVE);   // the live card now lives in this notice
        AlertStore.prefs(this).edit().putBoolean("running", true).apply();
        if (!check()) return START_NOT_STICKY;
        tier = -1;
        listen(2);
        handler.removeCallbacks(tick);
        handler.postDelayed(tick, 5 * 60000);
        return START_NOT_STICKY;
    }

    /** New config from the web app while running. */
    void refresh() {
        handler.post(() -> {
            if (!check()) return;
            AlertStore.refreshFollowing(this);
            tier = -1;
            listen(2);
        });
    }

    /** Keep going? Stops the service when the day is over, alerts are off, Stop was tapped or nothing is left. */
    private boolean check() {
        JSONObject cfg = AlertStore.cfg(this);
        boolean on = cfg != null && cfg.optBoolean("watch")
                && System.currentTimeMillis() < cfg.optLong("until", 0)
                && !cfg.optString("date").equals(AlertStore.prefs(this).getString("stopped", ""))
                && AlertStore.current(this, cfg) != null;
        if (!on) quit();
        return on;
    }

    // 0: near the stop (precise, every 15 s), 1: a few hundred metres away, 2: far or alert already shown
    private void listen(int t) {
        if (t == tier || lm == null) return;
        tier = t;
        long every = t == 0 ? 15000 : t == 1 ? 45000 : 150000;
        try {
            lm.removeUpdates(this);
            if (Build.VERSION.SDK_INT >= 31 && lm.hasProvider(LocationManager.FUSED_PROVIDER)) {
                LocationRequest r = new LocationRequest.Builder(every).setMinUpdateIntervalMillis(every / 2)
                        .setQuality(t == 0 ? LocationRequest.QUALITY_HIGH_ACCURACY : LocationRequest.QUALITY_BALANCED_POWER_ACCURACY).build();
                lm.requestLocationUpdates(LocationManager.FUSED_PROVIDER, r, getMainExecutor(), this);
            } else {
                String p = t == 0 || !lm.isProviderEnabled(LocationManager.NETWORK_PROVIDER) ? LocationManager.GPS_PROVIDER : LocationManager.NETWORK_PROVIDER;
                lm.requestLocationUpdates(p, every, 0f, this, Looper.getMainLooper());
            }
        } catch (SecurityException e) {
            stopSelf();     // location permission was taken away
        } catch (Exception ignored) {
        }
    }

    @Override
    public void onLocationChanged(Location loc) {
        if (!check()) return;
        JSONObject cfg = AlertStore.cfg(this), target = AlertStore.current(this, cfg);
        if (target == null) return;
        JSONObject o = cfg.optJSONObject("o");
        if (o == null) o = new JSONObject();
        long now = System.currentTimeMillis();
        float acc = loc.hasAccuracy() ? loc.getAccuracy() : (float) o.optDouble("maxAccM", 80);
        float[] d = new float[1];
        Location.distanceBetween(loc.getLatitude(), loc.getLongitude(), target.optDouble("lat"), target.optDouble("lon"), d);
        String id = target.optString("id");
        boolean fired = fired(id);
        if (cfg.optBoolean("done") && !fired) dwell(cfg, o, target, d[0], acc, now);
        listen(fired(id) || !cfg.optBoolean("done") ? 2 : d[0] < 250 ? 0 : d[0] < 1000 ? 1 : 2);
        ParkAlertsPlugin.tick(loc.getLatitude(), loc.getLongitude(), acc);
    }

    private boolean fired(String id) {
        JSONArray f = AlertStore.arr(this, "fired");
        for (int i = 0; i < f.length(); i++) if (id.equals(f.optString(i))) return true;
        return false;
    }

    /** Same rule as PARKALERTS.dwellStep: in range for dwellMin minutes, with a short grace for GPS jumps. */
    private void dwell(JSONObject cfg, JSONObject o, JSONObject target, float dist, float acc, long now) {
        double maxAcc = o.optDouble("maxAccM", 80), radius = o.optDouble("radiusM", 40), slack = o.optDouble("accSlackM", 30);
        long dwellMs = (long) (o.optDouble("dwellMin", 5) * 60000), graceMs = (long) (o.optDouble("graceSec", 90) * 1000);
        if (acc > maxAcc) return;   // too fuzzy to say either way
        String id = target.optString("id");
        android.content.SharedPreferences p = AlertStore.prefs(this);
        if (!id.equals(p.getString("dwellId", ""))) p.edit().putString("dwellId", id).putLong("since", 0).putLong("lastIn", 0).apply();
        long since = p.getLong("since", 0), lastIn = p.getLong("lastIn", 0);
        boolean in = dist <= radius + Math.min(acc, slack);
        if (in) {
            if (since == 0) since = now;
            p.edit().putLong("since", since).putLong("lastIn", now).apply();
            if (now - since >= dwellMs) {
                JSONArray f = AlertStore.arr(this, "fired");
                f.put(id);
                p.edit().putString("fired", f.toString()).apply();
                if (!ParkAlertsPlugin.at(id)) AlertStore.postAt(this, cfg, target);
            }
        } else if (since != 0 && now - lastIn > graceMs) {
            p.edit().putLong("since", 0).putLong("lastIn", 0).apply();
        }
    }

    @Override
    public void onStatusChanged(String provider, int status, Bundle extras) {}

    @Override
    public void onProviderEnabled(String provider) {}

    @Override
    public void onProviderDisabled(String provider) {}

    @Override
    public void onDestroy() {
        handler.removeCallbacksAndMessages(null);
        try {
            if (lm != null) lm.removeUpdates(this);
        } catch (Exception ignored) {
        }
        instance = null;
        AlertStore.prefs(this).edit().putBoolean("running", false).apply();
        super.onDestroy();
        // the live card was the service's notice; it carries on as its own notification
        AlertStore.postLive(this);
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
