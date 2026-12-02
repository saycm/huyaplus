package io.github.saycm.huyaplus;

import android.app.Activity;
import android.content.SharedPreferences;
import android.util.Log;
import java.util.Arrays;

final class NativeP2pGuard {
    private static boolean started;
    private static boolean loaded;
    private static SharedPreferences settings;
    private static native void configure(boolean enabled);
    private static native long[] snapshot();

    static synchronized void start(SharedPreferences preferences) {
        if (started) return;
        started = true;
        settings = preferences;
        try {
            System.loadLibrary("huya_p2p_guard");
            configure(preferences.getBoolean(GlassSettings.KEY_P2P_EXPERIMENT, false));
            loaded = true;
        } catch (RuntimeException | LinkageError failure) {
            Log.w("HuyaP2PUpload", "native upload guard unavailable", failure);
        }
    }

    static long[] read() {
        return loaded ? snapshot() : new long[]{-2, 0, 0, 0, 0, 0, 0, 0};
    }

    static boolean isBlocked() {
        long[] state = read();
        return state[0] == 2 && state[1] != 0;
    }

    static boolean setBlocked(boolean enabled) {
        if (!loaded || read()[0] != 2) return false;
        configure(enabled);
        long[] state = read();
        boolean applied = state[0] == 2 && state[1] == (enabled ? 1 : 0);
        if (applied) P2pCdnControl.changed();
        Log.i("HuyaP2PUpload", "overlay toggle requested=" + enabled + " applied=" + applied
                + " stats=" + Arrays.toString(state));
        return applied;
    }

    static void onResume(Activity activity) {
        if (settings != null && settings.getBoolean(GlassSettings.KEY_P2P_OVERLAY,
                GlassSettings.defaultEnabled(GlassSettings.KEY_P2P_OVERLAY))) {
            P2pFloatingWindow.onResume(activity);
        } else {
            P2pFloatingWindow.onPause(activity);
        }
    }
    static void onPause(Activity activity) { P2pFloatingWindow.onPause(activity); }
}
