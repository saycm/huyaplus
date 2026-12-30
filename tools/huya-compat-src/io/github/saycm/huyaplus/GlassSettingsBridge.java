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
    private static Context application;
    private static Connected notifiedCallback;
    private static SharedPreferences notifiedPreferences;
    private static boolean notified;

    public interface Connected {
        void onConnected(SharedPreferences prefs);
    }

    private GlassSettingsBridge() {
    }

    public static synchronized void prepare(Context context) {
        application = context.getApplicationContext();
        if (boundService != null && connected != null && !syncPersistentSettings(connected)) connected = null;
        ensureRegistered();
    }

    public static synchronized void connect(Connected current) {
        callback = current;
        SharedPreferences prefs = connected;
        if (prefs != null) {
            if (!syncPersistentSettings(prefs)) connected = null;
            notifyConnected();
            return;
        }
        if (boundService != null) readPreferences(boundService);
        ensureRegistered();
    }

    private static void ensureRegistered() {
        if (registered) return;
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

    public static synchronized void disconnect(Connected current) {
        if (callback == current) callback = null;
        if (notifiedCallback == current) {
            notifiedCallback = null;
            notifiedPreferences = null;
            notified = false;
        }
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
        connected = syncPersistentSettings(prefs) ? prefs : null;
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

    private static boolean syncPersistentSettings(SharedPreferences prefs) {
        if (application == null) return false;
        TaskSettingsStore tasks = new TaskSettingsStore(
                application.getSharedPreferences(TaskSettingsStore.PREFS, Context.MODE_PRIVATE));
        if (!tasks.resetGamesForHiddenEntry(prefs)) {
            Log.w(TAG, "Game task reset is waiting for synchronization");
            return false;
        }
        syncConsent();
        SharedPreferences gifts = application.getSharedPreferences(GiftVisibility.SETTINGS, Context.MODE_PRIVATE);
        if (!GiftVisibility.sync(gifts, prefs)) Log.w(TAG, "Gift settings are waiting for synchronization");
        return true;
    }

    static synchronized boolean syncConsent() {
        if (application == null || boundService == null) return false;
        try {
            long version = application.getPackageManager().getPackageInfo(application.getPackageName(), 0).getLongVersionCode();
            return RiskConsent.sync(application.getSharedPreferences(RiskConsent.PREFS, Context.MODE_PRIVATE),
                    boundService.getRemotePreferences(RiskConsent.PREFS), version);
        } catch (android.content.pm.PackageManager.NameNotFoundException | RuntimeException | LinkageError failure) {
            Log.w(TAG, "Risk confirmation could not sync to LSPosed", failure);
            return false;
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
