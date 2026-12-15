package local.ire;

import android.app.Application;
import android.content.SharedPreferences;
import android.util.Log;
import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.util.Arrays;

/** Start the private game service once in the UI process, before Unity requests its first patch. */
public final class IreApp extends Application {
    private static final String TAG = "IreOffline";
    private static final String DATA = "ire-data.zip";
    private static volatile String base = "";
    private static volatile String failure = "";

    public static String baseURL() { return base; }
    public static String getBaseUrl() { return base; }
    public static String startupError() { return failure; }

    @Override public void onCreate() {
        super.onCreate();
        new Thread(new Runnable() {
            @Override public void run() { begin(); }
        }, "Ire bootstrap").start();
    }

    private void begin() {
        try {
            installData();
            Python.start(new AndroidPlatform(this));
            PyObject backend = Python.getInstance().getModule("ire_offline");
            String url = backend.callAttr("start", getFilesDir().getAbsolutePath()).toString();
            if (!url.matches("http://127[.]0[.]0[.]1:18749/[0-9a-fA-F]{16,128}") ||
                !backend.callAttr("status").toBoolean()) {
                throw new IOException("Local startup check failed");
            }
            base = url;
            Log.i(TAG, "Private service ready");
        } catch (Throwable err) {
            failure = "Could not load the offline game. Close and reopen the app. If this continues, check free storage and reinstall the same update over this copy.";
            Log.e(TAG, "Offline startup failed", err);
        }
    }

    private void installData() throws Exception {
        File cache = new File(getFilesDir(), DATA);
        SharedPreferences state = getSharedPreferences("ire-bundle", MODE_PRIVATE);
        if (cache.isFile() && cache.length() == BundleInfo.SIZE &&
                BundleInfo.ID.equals(state.getString("installed", ""))) return;
        File temp = new File(getFilesDir(), DATA + ".part");
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try {
            try (InputStream input = getAssets().open(DATA);
                 FileOutputStream output = new FileOutputStream(temp)) {
                byte[] buf = new byte[65536];
                int n;
                while ((n = input.read(buf)) != -1) {
                    digest.update(buf, 0, n);
                    output.write(buf, 0, n);
                }
                output.getFD().sync();
            }
            if (temp.length() != BundleInfo.SIZE || !Arrays.equals(digest.digest(), BundleInfo.SHA256))
                throw new IOException("Invalid offline data");
            if (!temp.renameTo(cache)) throw new IOException("Failed to install offline data");
            state.edit().putString("installed", BundleInfo.ID).apply();
        } finally {
            if (temp.exists()) temp.delete();
        }
    }
}
