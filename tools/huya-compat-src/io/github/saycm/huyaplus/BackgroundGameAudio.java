package io.github.saycm.huyaplus;

import android.app.Activity;
import android.content.Context;
import android.content.ContextWrapper;
import android.content.SharedPreferences;
import android.util.Log;
import android.webkit.WebView;
import io.github.libxposed.api.XposedModule;
import java.lang.reflect.Executable;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.ArrayList;
import java.util.Map;
import java.util.WeakHashMap;
import java.util.function.Function;

/** WebContents mute covers its media elements, WebAudio and child frames without pausing JS. */
final class BackgroundGameAudio {
    private static final String GAME = "com.duowan.kiwi.hyextgame.impl.MiniGameHostActivity";
    private static final String TAG = "HuyaBackgroundAudio";
    private static SharedPreferences prefs;
    private static int displayId;
    private static Runnable failed;
    private static boolean installed;
    private static final Map<WebView, Endpoint> pages = new WeakHashMap<>();

    static boolean muteEnabled() {
        try { return prefs == null || prefs.getBoolean(GlassSettings.KEY_BACKGROUND_MEDIA_MUTE, true); }
        catch (RuntimeException failure) { return true; }
    }

    static void install(Function<Executable, XposedModule.HookBuilder> hooks, SharedPreferences settings) {
        prefs = settings;
        try {
            for (Method method : WebView.class.getDeclaredMethods()) {
                String name = method.getName();
                if (name.equals("destroy") && method.getParameterCount() == 0) {
                    hooks.apply(method).intercept(chain -> {
                        Endpoint endpoint = pages.remove((WebView) chain.getThisObject());
                        try { return chain.proceed(); }
                        finally { restore(endpoint); }
                    });
                    continue;
                }
                if (!name.equals("loadUrl") && !name.equals("loadData")
                        && !name.equals("loadDataWithBaseURL") && !name.equals("reload")
                        && !name.equals("onAttachedToWindow")) continue;
                hooks.apply(method).intercept(chain -> {
                    WebView view = (WebView) chain.getThisObject();
                    if (owns(view) && !apply(view)) return null;
                    return chain.proceed();
                });
            }
            installed = true;
        } catch (RuntimeException failure) {
            throw new IllegalStateException("background game audio hooks unavailable");
        }
    }

    static synchronized void arm(int id, Runnable onFailure) {
        if (!installed) throw new IllegalStateException("game audio hooks unavailable");
        if (id <= 0) throw new IllegalArgumentException("private display required");
        if (displayId > 0) release(displayId);
        displayId = id;
        failed = onFailure;
    }

    static synchronized void refresh(int id) {
        if (id <= 0 || displayId != id) return;
        for (WebView view : new ArrayList<>(pages.keySet())) {
            if (owns(view)) apply(view);
            else restore(pages.remove(view));
        }
    }

    static synchronized void release(int id) {
        if (id <= 0 || displayId != id) return;
        displayId = 0;
        failed = null;
        for (Endpoint endpoint : pages.values()) restore(endpoint);
        pages.clear();
    }

    private static boolean owns(WebView view) {
        if (displayId <= 0) return false;
        Context context = view.getContext();
        for (int depth = 0; depth < 8; depth++) {
            if (context instanceof Activity) {
                Activity activity = (Activity) context;
                return GAME.equals(activity.getClass().getName())
                        && activity.getWindowManager().getDefaultDisplay().getDisplayId() == displayId;
            }
            if (!(context instanceof ContextWrapper)) return false;
            context = ((ContextWrapper) context).getBaseContext();
        }
        return false;
    }

    private static synchronized boolean apply(WebView view) {
        Endpoint previous = pages.get(view);
        if (!muteEnabled()) {
            restore(previous);
            pages.put(view, null);
            return true;
        }
        try {
            // Ensure the provider has initialized AwContents before any game URL loads.
            view.getSettings();
            Method providerMethod = WebView.class.getDeclaredMethod("getWebViewProvider");
            providerMethod.setAccessible(true);
            Object provider = providerMethod.invoke(view);
            Object aw = fieldOfType(provider, "org.chromium.android_webview.AwContents");
            Object contents = fieldOfType(aw, "org.chromium.content_public.browser.WebContents");
            if (previous == null || previous.contents != contents) {
                restore(previous);
                previous = new Endpoint(contents);
                pages.put(view, previous);
            }
            previous.set(true);
            if (!previous.applied) Log.i(TAG, "owned game WebContents muted; game execution unchanged");
            previous.applied = true;
            return true;
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            Log.w(TAG, "owned game mute unavailable: " + failure.getClass().getSimpleName());
            Runnable callback = failed;
            if (callback != null) callback.run();
            return false;
        }
    }

    private static Object fieldOfType(Object source, String typeName) throws ReflectiveOperationException {
        if (source == null) throw new IllegalStateException("game contents not initialized");
        for (Class<?> type = source.getClass(); type != null; type = type.getSuperclass()) {
            for (Field field : type.getDeclaredFields()) {
                if (field.getType().getName().equals(typeName)
                        || typeName.equals("org.chromium.content_public.browser.WebContents")
                        && field.getType().getName().equals("org.chromium.content.browser.webcontents.WebContentsImpl")) {
                    field.setAccessible(true);
                    Object value = field.get(source);
                    if (value != null) return value;
                }
            }
        }
        throw new NoSuchFieldException(typeName);
    }

    private static void restore(Endpoint endpoint) {
        if (endpoint == null || !endpoint.applied) return;
        try { endpoint.set(endpoint.originalMuted); endpoint.applied = false; }
        catch (ReflectiveOperationException | RuntimeException | LinkageError ignored) { }
    }

    private static final class Endpoint {
        final Object contents;
        final Method setter, pointer;
        final boolean originalMuted;
        boolean applied;
        Endpoint(Object contents) throws ReflectiveOperationException {
            this.contents = contents;
            Class<?> type = contents.getClass();
            boolean original = false;
            try { original = Boolean.TRUE.equals(type.getMethod("isAudioMuted").invoke(contents)); }
            catch (NoSuchMethodException ignored) {
                // Chromium 83 exposes no getter and Huya has no WebContents mute caller.
                // Its default is unmuted; HTML/WebAudio volume settings are never modified.
            }
            originalMuted = original;
            Method mute, ptr = null;
            try { mute = type.getMethod("setAudioMuted", boolean.class); }
            catch (NoSuchMethodException unavailable) {
                if (!type.getName().equals("org.chromium.content.browser.webcontents.WebContentsImpl")) throw unavailable;
                // Chromium's exported JNI name is MD5-derived from WebContentsImpl/setAudioMuted.
                // Verify the exact native signature; never guess an obfuscated boolean setter.
                mute = type.getClassLoader().loadClass("J.N").getDeclaredMethod(
                        "M4fkbrQM", long.class, Object.class, boolean.class);
                if (!Modifier.isNative(mute.getModifiers()) || !Modifier.isStatic(mute.getModifiers())
                        || mute.getReturnType() != void.class) throw new NoSuchMethodException("mute ABI mismatch");
                ptr = type.getDeclaredMethod("getNativePointer");
                if (ptr.getReturnType() != long.class) throw new NoSuchMethodException("pointer ABI mismatch");
                ptr.setAccessible(true);
            }
            mute.setAccessible(true);
            setter = mute;
            pointer = ptr;
        }
        void set(boolean muted) throws ReflectiveOperationException {
            if (pointer == null) setter.invoke(contents, muted);
            else {
                long address = ((Number) pointer.invoke(contents)).longValue();
                if (address == 0) throw new IllegalStateException("game contents destroyed");
                setter.invoke(null, address, contents, muted);
            }
        }
    }
}
