package local.ire;

import android.app.Activity;
import android.content.Intent;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.graphics.Bitmap;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.View;
import android.view.Gravity;
import android.widget.ImageView;
import android.widget.TextView;
import java.io.InputStream;
import java.io.IOException;

/** Keep a readable title card visible while the private save engine starts. */
public final class Launch extends Activity {
    private final Handler ui = new Handler(Looper.getMainLooper());
    private long begin;
    private boolean sent;

    private void hideBars() {
        getWindow().getDecorView().setSystemUiVisibility(
            View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION |
            View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION |
            View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (!isTaskRoot() && Intent.ACTION_MAIN.equals(getIntent().getAction())
                && getIntent().hasCategory(Intent.CATEGORY_LAUNCHER)) {
            sent = true;
            finish();
            return;
        }
        hideBars();
        ImageView splash = new ImageView(this);
        splash.setBackgroundColor(Color.BLACK);
        splash.setScaleType(ImageView.ScaleType.FIT_CENTER);
        boolean wide = getResources().getDisplayMetrics().widthPixels >
            1.97f * getResources().getDisplayMetrics().heightPixels;
        try (InputStream stream = getAssets().open(wide ? "start-phone.png" : "start-wide.png")) {
            Bitmap b = BitmapFactory.decodeStream(stream);
            if (b == null) throw new IOException();
            splash.setImageBitmap(b);
        } catch (IOException e) {
            failure("Could not read the loading screen. Please reinstall ire_slop.");
            return;
        }
        splash.setContentDescription("ire_slop. Warning. As an Ire fan, I made this unofficial project for educational purposes only. It’s not for sale. I claim no copyright in the original game or its assets. All rights remain with their owners. github.com/Majid2230. Loading.");
        setContentView(splash);
        begin = SystemClock.elapsedRealtime();
    }

    private void failure(String message) {
        sent = true;
        TextView view = new TextView(this);
        view.setBackgroundColor(Color.BLACK);
        view.setGravity(Gravity.CENTER);
        view.setTextColor(0xffff7766);
        view.setTextSize(18);
        view.setPadding(36,36,36,36);
        view.setText(message);
        setContentView(view);
    }

    private final Runnable poll = new Runnable() {
        @Override public void run() {
            if (sent || isFinishing() || isDestroyed()) return;
            long elapsed = SystemClock.elapsedRealtime() - begin;
            if (elapsed >= 6000 && !IreApp.baseURL().isEmpty()) {
                sent = true;
                Intent unity = new Intent();
                unity.setClassName(Launch.this, "com.unity3d.player.UnityPlayerActivity");
                startActivity(unity);
                finish();
            } else if (!IreApp.startupError().isEmpty() || elapsed > 300000) {
                failure("Could not open your offline game. Close ire_slop and try again. Keep your app data to protect your save.");
            } else {
                ui.postDelayed(this,150);
            }
        }
    };

    @Override protected void onResume() {
        super.onResume();
        hideBars();
        if (!sent) ui.post(poll);
    }
    @Override protected void onPause() {
        ui.removeCallbacks(poll);
        super.onPause();
    }
}
