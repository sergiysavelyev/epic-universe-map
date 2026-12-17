package io.github.sergiysavelyev.parkdaymap;

import android.content.ClipData;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import androidx.core.content.FileProvider;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

/**
 * Shared day files (window.Capacitor.Plugins.ParkFiles). A day plan travels as a small .json file
 * that the visitor sends with the phone's share sheet; nothing is uploaded by the app.
 *   share({name, text, message, title})  write the file to the app's cache and open the share sheet
 *                                        with the file and the readable message
 *   takeIncoming()                       a plan file this app was opened with ({text}), once
 * Event: planFile {text} when a file is opened with Parkloop while it is running.
 * The web app checks the file (PARKSHARE.readPlanFile) and asks before it replaces a plan.
 */
@CapacitorPlugin(name = "ParkFiles")
public class ParkFilesPlugin extends Plugin {
    private static final int MAX = 65536;
    private static final String DONE = "parkloopFileTaken";
    private String pending;

    @Override
    public void load() {
        // opened with a file from cold: the web app asks with takeIncoming() once it is ready
        if (getActivity() != null) take(getActivity().getIntent(), false);
    }

    @Override
    protected void handleOnNewIntent(Intent intent) {
        super.handleOnNewIntent(intent);
        take(intent, true);
    }

    private void take(Intent intent, boolean running) {
        if (intent == null || intent.getBooleanExtra(DONE, false)) return;
        Uri uri = null;
        if (Intent.ACTION_VIEW.equals(intent.getAction())) uri = intent.getData();
        else if (Intent.ACTION_SEND.equals(intent.getAction())) {
            uri = Build.VERSION.SDK_INT >= 33 ? intent.getParcelableExtra(Intent.EXTRA_STREAM, Uri.class) : intent.getParcelableExtra(Intent.EXTRA_STREAM);
        }
        if (uri == null || !("content".equals(uri.getScheme()) || "file".equals(uri.getScheme()))) return;
        intent.putExtra(DONE, true);
        String text = read(uri);
        JSObject o = new JSObject();
        if (text == null) o.put("error", "unreadable"); else o.put("text", text);
        if (running) notifyListeners("planFile", o);
        else pending = o.toString();
    }

    private String read(Uri uri) {
        try (InputStream in = getContext().getContentResolver().openInputStream(uri)) {
            if (in == null) return null;
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) > 0) {
                out.write(buf, 0, n);
                if (out.size() > MAX) return null;
            }
            return out.toString(StandardCharsets.UTF_8.name());
        } catch (Exception e) {
            return null;
        }
    }

    @PluginMethod
    public void takeIncoming(PluginCall call) {
        JSObject o = new JSObject();
        if (pending != null) {
            try { o = new JSObject(pending); } catch (Exception ignored) { }
            pending = null;
        }
        call.resolve(o);
    }

    @PluginMethod
    public void share(PluginCall call) {
        String name = call.getString("name", "parkloop-day.json").replaceAll("[^A-Za-z0-9._-]", "");
        String text = call.getString("text");
        if (text == null || text.length() > MAX || !name.endsWith(".json")) { call.reject("No plan to share"); return; }
        try {
            File dir = new File(getContext().getCacheDir(), "shared");
            if (!dir.exists() && !dir.mkdirs()) { call.reject("No space for the file"); return; }
            File[] old = dir.listFiles();
            if (old != null) for (File f : old) f.delete();
            File file = new File(dir, name);
            try (FileOutputStream out = new FileOutputStream(file)) { out.write(text.getBytes(StandardCharsets.UTF_8)); }
            Uri uri = FileProvider.getUriForFile(getContext(), getContext().getPackageName() + ".fileprovider", file);
            Intent send = new Intent(Intent.ACTION_SEND);
            send.setType("application/json");
            send.putExtra(Intent.EXTRA_STREAM, uri);
            String msg = call.getString("message");
            if (msg != null) send.putExtra(Intent.EXTRA_TEXT, msg);
            String title = call.getString("title");
            if (title != null) send.putExtra(Intent.EXTRA_SUBJECT, title);
            send.setClipData(ClipData.newUri(getContext().getContentResolver(), name, uri));
            send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            Intent chooser = Intent.createChooser(send, call.getString("dialogTitle", "Share your day"));
            chooser.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            getActivity().startActivity(chooser);
            call.resolve();
        } catch (Exception e) {
            call.reject("Couldn't share the file", e);
        }
    }
}
