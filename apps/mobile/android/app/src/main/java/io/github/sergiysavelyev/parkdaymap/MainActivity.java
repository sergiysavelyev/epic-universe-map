package io.github.sergiysavelyev.parkdaymap;

import android.app.NotificationManager;
import android.content.Intent;
import android.os.Bundle;
import androidx.activity.EdgeToEdge;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        // Phone alerts for the visit day (lock screen / status bar), see ParkAlertsPlugin
        registerPlugin(ParkAlertsPlugin.class);
        // Shared day plan files: share one, or open one sent by a friend, see ParkFilesPlugin
        registerPlugin(ParkFilesPlugin.class);
        // The phone's 12 or 24-hour clock setting for the time wheels, see ParkPhonePlugin
        registerPlugin(ParkPhonePlugin.class);
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
        showMap(getIntent());
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        showMap(intent);
    }

    /** Opened from Show map on the "X done" notice: tell the web app which stop to show, and take the notice away. */
    private void showMap(Intent i) {
        if (i == null || !i.hasExtra(AlertStore.EXTRA_MAP)) return;
        String id = i.getStringExtra(AlertStore.EXTRA_MAP);
        i.removeExtra(AlertStore.EXTRA_MAP);
        getSystemService(NotificationManager.class).cancel(AlertStore.ID_DONE);
        ParkAlertsPlugin.openMap(id == null ? "" : id);
    }
}
