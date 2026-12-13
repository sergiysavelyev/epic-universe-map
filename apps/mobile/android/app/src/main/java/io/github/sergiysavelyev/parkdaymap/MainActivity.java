package io.github.sergiysavelyev.parkdaymap;

import android.os.Bundle;
import androidx.activity.EdgeToEdge;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        // Phone alerts for the visit day (lock screen / status bar), see ParkAlertsPlugin
        registerPlugin(ParkAlertsPlugin.class);
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
    }
}
