package io.github.sergiysavelyev.parkdaymap;

import android.Manifest;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import androidx.core.content.ContextCompat;
import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.Permission;
import com.getcapacitor.annotation.PermissionCallback;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * The web app's door to phone alerts (window.Capacitor.Plugins.ParkAlerts):
 *   status()                       what is allowed and whether the watch is running
 *   requestNotify / requestLocation / openSettings
 * The watch runs as a location foreground service started while the app is open, so "While using
 * the app" location is enough (no background-location permission).
 *   start(cfg)                     the day's stops, alert choices, reminders and texts (see AlertStore);
 *                                  with cfg.live, the lock-screen live card for the next stop
 *   stop()                         turn everything off
 *   notify({title, body})          a tip the web app worked out (shorter line, running late)
 *   takeDone()                     stops marked done from a notification since the last call
 *   keepAwake({on})                screen stays on while the map follows you in the park
 *   takeOpen()                     {id} when the app was opened with Show map (once), else {}
 * Events: done {id}, at {id} (app open: show it in the app instead), tick {lat, lon, acc}, stopped, open {id}.
 */
@CapacitorPlugin(
    name = "ParkAlerts",
    permissions = {
        @Permission(alias = "notify", strings = { "android.permission.POST_NOTIFICATIONS" }),
        @Permission(alias = "location", strings = { Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION })
    }
)
public class ParkAlertsPlugin extends Plugin {
    private static volatile ParkAlertsPlugin live;
    private volatile boolean visible = true;

    @Override
    public void load() {
        live = this;
        AlertStore.channels(getContext());
    }

    @Override
    protected void handleOnResume() {
        visible = true;
    }

    @Override
    protected void handleOnPause() {
        visible = false;
    }

    @Override
    protected void handleOnDestroy() {
        if (live == this) live = null;
    }

    private boolean has(String p) {
        return ContextCompat.checkSelfPermission(getContext(), p) == PackageManager.PERMISSION_GRANTED;
    }

    private JSObject state() {
        Context c = getContext();
        JSObject o = new JSObject();
        boolean notify = Build.VERSION.SDK_INT < 33 ? c.getSystemService(android.app.NotificationManager.class).areNotificationsEnabled()
                : has("android.permission.POST_NOTIFICATIONS");
        boolean fine = has(Manifest.permission.ACCESS_FINE_LOCATION), coarse = has(Manifest.permission.ACCESS_COARSE_LOCATION);
        o.put("notify", notify);
        o.put("location", fine || coarse);
        o.put("precise", fine);
        o.put("running", AlertService.instance != null);
        o.put("stopped", AlertStore.prefs(c).getString("stopped", ""));
        o.put("sdk", Build.VERSION.SDK_INT);
        Boolean pr = AlertStore.canPromote(c);
        if (pr != null) o.put("promoted", pr.booleanValue());
        return o;
    }

    @PluginMethod
    public void status(PluginCall call) {
        call.resolve(state());
    }

    @PluginMethod
    public void requestNotify(PluginCall call) {
        if (Build.VERSION.SDK_INT < 33 || has("android.permission.POST_NOTIFICATIONS")) call.resolve(state());
        else requestPermissionForAlias("notify", call, "permDone");
    }

    @PluginMethod
    public void requestLocation(PluginCall call) {
        if (has(Manifest.permission.ACCESS_FINE_LOCATION)) call.resolve(state());
        else requestPermissionForAlias("location", call, "permDone");
    }

    @PermissionCallback
    private void permDone(PluginCall call) {
        call.resolve(state());
    }

    /** keepAwake({on}): keep the screen on while the map shows you in the park (only while the app is on screen). */
    @PluginMethod
    public void keepAwake(PluginCall call) {
        final boolean on = Boolean.TRUE.equals(call.getBoolean("on", false));
        if (getActivity() == null) { call.resolve(); return; }
        getActivity().runOnUiThread(() -> {
            android.view.Window w = getActivity().getWindow();
            if (on) w.addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            else w.clearFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        });
        call.resolve();
    }

    @PluginMethod
    public void openSettings(PluginCall call) {
        Intent i = new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", getContext().getPackageName(), null));
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        getContext().startActivity(i);
        call.resolve();
    }

    @PluginMethod
    public void start(PluginCall call) {
        Context c = getContext();
        JSONObject cfg = call.getData();
        JSONObject old = AlertStore.cfg(c);
        android.content.SharedPreferences.Editor e = AlertStore.prefs(c).edit();
        String date = cfg.optString("date");
        if (old == null || !date.equals(old.optString("date")) || !cfg.optString("park").equals(old.optString("park"))) {
            e.remove("doneLocal").remove("doneAt").remove("doneAtId").remove("fired").remove("dwellId").remove("since").remove("lastIn").remove("atId");
        }
        if (cfg.optBoolean("restart")) e.remove("stopped");
        e.putString("cfg", cfg.toString()).commit();
        // the "At ...?" alert for a stop that is no longer coming up (done in the app, skipped) goes away
        String atId = AlertStore.prefs(c).getString("atId", null);
        if (atId != null && (AlertStore.stop(cfg, atId) == null || AlertStore.doneHere(c, atId))) AlertStore.cancel(c, AlertStore.ID_AT);
        AlertReceiver.schedule(c, cfg);
        AlertStore.postLive(c);
        boolean located = has(Manifest.permission.ACCESS_FINE_LOCATION) || has(Manifest.permission.ACCESS_COARSE_LOCATION);
        boolean watch = cfg.optBoolean("watch") && located && !date.equals(AlertStore.prefs(c).getString("stopped", ""));
        JSObject r;
        if (watch && AlertStore.current(c, cfg) != null) {
            boolean ok = AlertService.start(c);
            r = state();
            r.put("started", ok);
        } else {
            AlertService.stop(c);
            r = state();
            r.put("started", false);
        }
        call.resolve(r);
    }

    @PluginMethod
    public void stop(PluginCall call) {
        Context c = getContext();
        AlertStore.prefs(c).edit().remove("cfg").apply();
        AlertReceiver.schedule(c, null);
        AlertService.stop(c);
        AlertStore.cancel(c, AlertStore.ID_AT);
        AlertStore.postLive(c);
        call.resolve(state());
    }

    @PluginMethod
    public void notify(PluginCall call) {
        String title = call.getString("title", ""), body = call.getString("body", "");
        if (!title.isEmpty()) AlertStore.post(getContext(), AlertStore.ID_TIP, title, body);
        call.resolve();
    }

    @PluginMethod
    public void takeDone(PluginCall call) {
        JSONArray ev = AlertStore.takeEvents(getContext());
        JSObject r = new JSObject();
        try {
            r.put("list", new JSArray(ev.toString()));
        } catch (Exception e) {
            r.put("list", new JSArray());
        }
        call.resolve(r);
    }

    private void emit(String name, JSObject data) {
        notifyListeners(name, data);
    }

    static void done(String id) {
        ParkAlertsPlugin p = live;
        if (p == null) return;
        JSObject o = new JSObject();
        o.put("id", id);
        p.emit("done", o);
    }

    /** The visitor is at their stop. With the app on screen, the app shows it itself (returns true). */
    static boolean at(String id) {
        ParkAlertsPlugin p = live;
        if (p == null || !p.visible) return false;
        JSObject o = new JSObject();
        o.put("id", id);
        p.emit("at", o);
        return true;
    }

    static void tick(double lat, double lon, float acc) {
        ParkAlertsPlugin p = live;
        if (p == null || p.visible) return;
        JSObject o = new JSObject();
        o.put("lat", lat);
        o.put("lon", lon);
        o.put("acc", (double) acc);
        p.emit("tick", o);
    }

    private static volatile String openId = null;

    /** Show map was tapped (MainActivity): the app opens the map at that stop now, or asks with takeOpen when it starts. */
    static void openMap(String id) {
        openId = id;
        ParkAlertsPlugin p = live;
        if (p == null) return;
        JSObject o = new JSObject();
        o.put("id", id);
        p.emit("open", o);
    }

    @PluginMethod
    public void takeOpen(PluginCall call) {
        JSObject r = new JSObject();
        String id = openId;
        openId = null;
        if (id != null) r.put("id", id);
        call.resolve(r);
    }

    static void stopped() {
        ParkAlertsPlugin p = live;
        if (p != null) p.emit("stopped", new JSObject());
    }
}
