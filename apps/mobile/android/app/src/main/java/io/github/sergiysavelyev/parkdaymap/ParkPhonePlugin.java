package io.github.sergiysavelyev.parkdaymap;

import android.text.format.DateFormat;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/**
 * Phone settings the web app can't read by itself (window.Capacitor.Plugins.ParkPhone).
 *   clock()  {h24}: does the phone show 24-hour times? This is the phone's own switch (Settings > Date and time), which can
 *            differ from what its language uses, so a web page can't tell.
 */
@CapacitorPlugin(name = "ParkPhone")
public class ParkPhonePlugin extends Plugin {
    @PluginMethod
    public void clock(PluginCall call) {
        JSObject o = new JSObject();
        o.put("h24", DateFormat.is24HourFormat(getContext()));
        call.resolve(o);
    }
}
