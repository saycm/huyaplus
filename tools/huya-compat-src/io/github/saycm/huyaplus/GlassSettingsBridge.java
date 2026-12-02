package io.github.saycm.huyaplus;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.Log;

import io.github.libxposed.service.XposedService;
import io.github.libxposed.service.XposedServiceHelper;

public final class GlassSettingsBridge {
    private static final String TAG = "FuckAD";
    private static volatile SharedPreferences connected;
    private static volatile XposedService boundService;
    private static volatile Connected callback;
    private static boolean registered;
    private static Connected notifiedCallback;
    private static SharedPreferences notifiedPreferences;
    private static boolean notified;

    public interface Connected {
        void onConnected(SharedPreferences prefs);
    }

    private GlassSettingsBridge() {
    }

    public static synchronized void connect(Connected current) {
        callback = current;
        SharedPreferences prefs = connected;
        if (prefs != null) {
            notifyConnected();
            return;
        }
        if (registered) {
            if (boundService != null) readPreferences(boundService);
            return;
        }
        registered = true;
        XposedServiceHelper.registerListener(new XposedServiceHelper.OnServiceListener() {
            @Override
            public void onServiceBind(XposedService service) {
                synchronized (GlassSettingsBridge.class) {
                    boundService = service;
                    readPreferences(service);
                }
            }

            @Override
            public void onServiceDied(XposedService service) {
                synchronized (GlassSettingsBridge.class) {
                    if (boundService != service) return;
                    boundService = null;
                    connected = null;
                    notifyConnected();
                }
            }
        });
    }

    private static void readPreferences(XposedService service) {
        SharedPreferences prefs;
        try {
            prefs = service.getRemotePreferences(GlassSettings.PREFS);
            if (prefs == null) throw new IllegalStateException("remote preferences returned null");
        } catch (RuntimeException failure) {
            Log.w(TAG, "remote preferences unavailable", failure);
            if (boundService != service) return;
            connected = null;
            notifyConnected();
            return;
        }
        if (boundService != service) return;
        connected = prefs;
        notifyConnected();
    }

    private static void notifyConnected() {
        Connected listener = callback;
        SharedPreferences prefs = connected;
        if (listener == null || (notified && notifiedCallback == listener && notifiedPreferences == prefs)) return;
        notified = true;
        notifiedCallback = listener;
        notifiedPreferences = prefs;
        try {
            listener.onConnected(prefs);
        } catch (RuntimeException failure) {
            Log.w(TAG, "settings connection callback failed", failure);
        }
    }

    public static SharedPreferences get() {
        return connected;
    }

    static void syncRootGrant(Context context) {
        XposedService service = boundService;
        if (service == null) return;
        try {
            if (!RootAccess.syncTo(context, service.getRemotePreferences(GlassSettings.ROOT_PREFS))) {
                Log.w(TAG, "Root authorization was not saved to LSPosed");
            }
        } catch (RuntimeException | LinkageError failure) {
            Log.w(TAG, "Root authorization could not sync to LSPosed", failure);
        }
    }
}
