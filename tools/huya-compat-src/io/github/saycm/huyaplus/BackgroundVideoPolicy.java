package io.github.saycm.huyaplus;

import android.app.Activity;
import android.content.Context;
import android.content.ContextWrapper;
import android.media.MediaCodecInfo;
import android.media.MediaCodecList;
import android.media.MediaFormat;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Log;
import android.view.View;
import io.github.libxposed.api.XposedModule;
import java.lang.ref.WeakReference;
import java.lang.reflect.Executable;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.WeakHashMap;
import java.util.function.Consumer;
import java.util.function.Function;

/** Audio and source limits belong to this task's display, never the media stream as a whole. */
final class BackgroundVideoPolicy {
    private static final String VIDEO = "com.duowan.kiwi.immersepage.impl.ImmersePageActivity";
    private static final String GAME = "com.duowan.kiwi.hyextgame.impl.MiniGameHostActivity";
    private static final String TAG = "HuyaBackgroundVideo";
    private static volatile int displayId;
    private static volatile Class<?> urlType;
    private static volatile Consumer<String> failure;
    private static boolean installed;
    private static boolean displayIsolationInstalled;
    private static final Handler main = new Handler(Looper.getMainLooper());
    private static final Map<Object, PendingStart> pendingStarts = new WeakHashMap<>();
    private static final Map<Object, WeakReference<Object>> initializingPlayers = Collections.synchronizedMap(new WeakHashMap<>());
    private static final Map<Activity, Integer> privateActivities = Collections.synchronizedMap(new WeakHashMap<>());
    private static final ThreadLocal<Integer> privateLifecycle = ThreadLocal.withInitial(() -> 0);
    private static final ThreadLocal<Boolean> privateConfiguration = ThreadLocal.withInitial(() -> false);
    private static final ThreadLocal<Boolean> restoringAudio = ThreadLocal.withInitial(() -> false);
    private static final Map<Object, AudioState> audioStates = new WeakHashMap<>();
    private static final Map<Object, Integer> bufferStates = new WeakHashMap<>();
    private static final Map<Object, Boolean> videoPlayers = new WeakHashMap<>();
    private static WeakReference<Object> currentView = new WeakReference<>(null);
    private static Object currentSource;
    private static final class AudioState {
        final boolean muted;
        final int volume;
        boolean volumeRestored, muteRestored;
        AudioState(boolean muted, int volume) { this.muted = muted; this.volume = volume; }
    }

    static boolean ready() { return installed; }
    static synchronized void arm(int id, Consumer<String> stopped) {
        if (!installed || id <= 0) throw new IllegalStateException("background video policy unavailable");
        if (displayId != 0) disarm(displayId);
        failure = stopped;
        displayId = id;
    }
    static synchronized void disarm(int id) {
        if (displayId != id) return;
        displayId = 0;
        failure = null;
        main.removeCallbacksAndMessages(null);
        pendingStarts.clear();
        initializingPlayers.clear();
        restoreAudio();
        for (Map.Entry<Object, Integer> entry : bufferStates.entrySet()) {
            try {
                entry.getKey().getClass().getMethod("setMaxCacheTimeInMs", int.class)
                        .invoke(entry.getKey(), entry.getValue());
            } catch (ReflectiveOperationException | RuntimeException ignored) { }
        }
        bufferStates.clear();
        videoPlayers.clear();
        currentView.clear();
        currentSource = null;
    }

    private static synchronized void restoreAudio() {
        if (restoringAudio.get()) return;
        restoringAudio.set(true);
        try {
        // A native player may return to Huya's pool after the private page is destroyed.
        for (Map.Entry<Object, AudioState> entry : audioStates.entrySet()) {
            try {
                Object player = entry.getKey();
                AudioState state = entry.getValue();
                if (!state.volumeRestored)
                    player.getClass().getMethod("setVolume", int.class).invoke(player, state.volume);
                if (!state.muteRestored)
                    player.getClass().getMethod("mute", boolean.class).invoke(player, state.muted);
            } catch (ReflectiveOperationException | RuntimeException ignored) { }
        }
        audioStates.clear();
        } finally { restoringAudio.remove(); }
    }

    private static synchronized void restorePlayerAudio(Object target) {
        if (restoringAudio.get() || owns(target)) return;
        try {
            Object player = target instanceof View ? call(target, "getIVideoPlayer") : target;
            AudioState state = audioStates.get(player);
            if (state == null) return;
            restoringAudio.set(true);
            try {
                if (!state.volumeRestored) {
                    player.getClass().getMethod("setVolume", int.class).invoke(player, state.volume);
                    state.volumeRestored = true;
                }
                if (!state.muteRestored) {
                    player.getClass().getMethod("mute", boolean.class).invoke(player, state.muted);
                    state.muteRestored = true;
                }
                audioStates.remove(player);
            } finally { restoringAudio.remove(); }
        } catch (ReflectiveOperationException | RuntimeException ignored) { }
    }

    private static synchronized void foregroundAudioSet(Object target, String method) {
        if (owns(target)) return;
        try {
            Object player = target instanceof View ? call(target, "getIVideoPlayer") : target;
            AudioState state = audioStates.get(player);
            if (state == null) return;
            // A successful foreground setter is authoritative, even if another field is still pending.
            if (method.equals("setVolume")) state.volumeRestored = true;
            else state.muteRestored = true;
            if (state.volumeRestored && state.muteRestored) audioStates.remove(player);
        } catch (ReflectiveOperationException | RuntimeException ignored) { }
    }

    static synchronized void installDisplayIsolation(
            Function<Executable, XposedModule.HookBuilder> hooks, ClassLoader loader) {
        if (displayIsolationInstalled) return;
        try {
            Class<?> hostActivity = loader.loadClass("com.duowan.biz.ui.KiwiBaseActivity");
            Method[] configurationCallbacks = {
                    hostActivity.getDeclaredMethod("onConfigurationChanged", android.content.res.Configuration.class),
                    hostActivity.getDeclaredMethod("onMultiWindowModeChanged", boolean.class, android.content.res.Configuration.class)
            };
            Method screenValue = loader.loadClass("com.duowan.ark.ArkValue")
                    .getDeclaredMethod("updateScreenValue", Context.class);
            Method orientation = loader.loadClass("com.duowan.kiwi.ui.utils.OrientationUtil")
                    .getDeclaredMethod("setScreenOrientation", boolean.class);
            Method layoutEvent = loader.loadClass("com.duowan.ark.ArkUtils").getDeclaredMethod("send", Object.class);
            for (Method method : configurationCallbacks) hooks.apply(method).intercept(chain -> {
                Activity activity = (Activity) chain.getThisObject();
                boolean owned = privateActivity(activity);
                if (owned) privateActivities.put(activity, activity.getWindowManager().getDefaultDisplay().getDisplayId());
                boolean previous = privateConfiguration.get();
                privateConfiguration.set(owned);
                try { return chain.proceed(); }
                finally {
                    if (previous) privateConfiguration.set(true);
                    else privateConfiguration.remove();
                }
            });
            hooks.apply(screenValue).intercept(chain -> {
                if (!privateActivity(chain.getArg(0))) return chain.proceed();
                Log.i(TAG, "private display shared screen dimensions update suppressed");
                return null;
            });
            hooks.apply(orientation).intercept(chain -> {
                if (!privateConfiguration.get()) return chain.proceed();
                Log.i(TAG, "private display global orientation change suppressed");
                return null;
            });
            hooks.apply(layoutEvent).intercept(chain -> {
                Object event = chain.getArg(0);
                if (privateConfiguration.get() && event != null
                        && (event.getClass().getName().equals("com.duowan.kiwi.event.ConfigurationChangedEvent")
                        || event.getClass().getName().equals("com.duowan.biz.ui.NotifyFreeformCheck"))) {
                    Log.i(TAG, "private display global layout event suppressed");
                    return null;
                }
                return chain.proceed();
            });
            displayIsolationInstalled = true;
        } catch (ReflectiveOperationException failure) {
            throw new IllegalStateException("background display isolation interface mismatch: "
                    + failureSummary(failure), failure);
        }
    }

    static void install(Function<Executable, XposedModule.HookBuilder> hooks, ClassLoader loader) {
        installDisplayIsolation(hooks, loader);
        if (installed) return;
        try {
            Class<?> base = loader.loadClass("com.duowan.kiwi.hyvideoview.BaseVideoView");
            Class<?> rich = loader.loadClass("com.duowan.kiwi.immersiveplayer.impl.ui.ImmersiveRichVideoView");
            Class<?> richBase = loader.loadClass("com.duowan.kiwi.videocontroller.RichVideoView");
            Class<?> container = loader.loadClass("com.duowan.kiwi.immersiveplayer.impl.ui.VideoViewContainer");
            Class<?> item = loader.loadClass("com.duowan.kiwi.floatingvideo.data.Model$VideoShowItem");
            Class<?> proxy = loader.loadClass("com.duowan.kiwi.videoplayer.kiwiplayer.KiwiVideoPlayerProxy");
            Method init = base.getDeclaredMethod("initVideoPlayer",
                    loader.loadClass("com.duowan.kiwi.videoplayer.kiwiplayer.IPlayerConfig$b"));
            Method source = container.getDeclaredMethod("getKUrl", item, Activity.class, int.class);
            Class<?> url = source.getReturnType();
            Method start = rich.getDeclaredMethod("start", item, url);
            Method startInner = richBase.getDeclaredMethod("startInner", item, url);
            Method preload = base.getDeclaredMethod("preload", url, boolean.class);
            Method proxyPreload = proxy.getDeclaredMethod("preload", url);
            Method proxyPreloadWithFlag = proxy.getDeclaredMethod("preload", url, boolean.class);
            Method focus = proxy.getDeclaredMethod("t");
            Class<?> mediaManager = loader.loadClass("com.duowan.kiwi.immersiveplayer.impl.presenter.ImmerseMediaManager");
            Field mediaActivity = mediaManager.getDeclaredField("curActivity");
            if (mediaActivity.getType() != Activity.class) throw new NoSuchFieldException("media owner ABI mismatch");
            mediaActivity.setAccessible(true);
            Method mediaRegister = mediaManager.getDeclaredMethod("addMediaCallback");
            Method mediaRemove = mediaManager.getDeclaredMethod("removeMediaCallback");
            Method mediaMute = mediaManager.getDeclaredMethod("notifyMute", boolean.class, boolean.class);
            Class<?> nativePlayer = loader.loadClass("com.duowan.kiwi.videoplayer.kiwiplayer.KiwiHYVideoPlayer");
            Method configure = nativePlayer.getDeclaredMethod("O0",
                    loader.loadClass("com.duowan.kiwi.videoplayer.kiwiplayer.KiwiHYVideoPlayer$StartType"), boolean.class);
            Field nativeCore = nativePlayer.getDeclaredField("u");
            Field proxyCore = proxy.getDeclaredField("K");
            proxyCore.setAccessible(true);
            nativeCore.setAccessible(true);
            Class<?> config = loader.loadClass("com.huya.sdk.newapi.HYPlayer.HYVodStreamConfig");
            Method getCache = config.getMethod("getMaxCacheTimeInMs");
            Method setCache = config.getMethod("setMaxCacheTimeInMs", int.class);
            List<Method> audio = new ArrayList<>();
            audio.add(base.getDeclaredMethod("mute", boolean.class));
            audio.add(base.getDeclaredMethod("setMute", boolean.class));
            audio.add(base.getDeclaredMethod("setMute", boolean.class, boolean.class));
            audio.add(base.getDeclaredMethod("setVolume", int.class));
            audio.add(proxy.getMethod("mute", boolean.class));
            audio.add(proxy.getMethod("setVolume", int.class));
            Class<?> videoActivity = loader.loadClass(VIDEO);
            videoActivity.getDeclaredMethod("onCreate", android.os.Bundle.class);
            List<Method> liveMute = new ArrayList<>();
            for (Method method : liveController(loader).getDeclaredMethods())
                if (method.getName().equals("setMute") && method.getReturnType() == void.class
                        && method.getParameterCount() > 0 && method.getParameterTypes()[0] == boolean.class)
                    liveMute.add(method);
            if (liveMute.isEmpty()) throw new NoSuchMethodException("live controller mute ABI mismatch");
            // Resolve all required interfaces before registering any hook.
            base.getMethod("getIVideoPlayer");
            proxy.getMethod("getContainer");
            proxy.getMethod("isMute");
            for (Method method : videoActivity.getDeclaredMethods()) {
                String name = method.getName();
                if (!(name.equals("onCreate") || name.equals("onStart") || name.equals("onResume")
                        || name.equals("onPause") || name.equals("onStop") || name.equals("onDestroy"))) continue;
                hooks.apply(method).intercept(chain -> {
                    Activity activity = (Activity) chain.getThisObject();
                    if (!privateActivity(activity)) return chain.proceed();
                    privateActivities.put(activity, activity.getWindowManager().getDefaultDisplay().getDisplayId());
                    int previous = privateLifecycle.get();
                    privateLifecycle.set(previous + 1);
                    try { return chain.proceed(); }
                    finally {
                        if (previous == 0) privateLifecycle.remove();
                        else privateLifecycle.set(previous);
                        if (name.equals("onDestroy")) privateActivities.remove(activity);
                    }
                });
            }
            for (Method method : liveMute) hooks.apply(method).intercept(chain -> {
                // The private VOD activity directly mutes the global live controller in
                // onCreate, before its media-manager callbacks. It has no foreground authority.
                if (privateLifecycle.get() > 0) {
                    Log.i(TAG, "private VOD lifecycle live mute change suppressed");
                    return null;
                }
                return chain.proceed();
            });
            for (Method method : new Method[]{mediaRegister, mediaRemove, mediaMute})
                hooks.apply(method).intercept(chain -> {
                    if (!owns(mediaActivity.get(chain.getThisObject()))) return chain.proceed();
                    // The VOD page normally claims global sound ownership and mutes live playback.
                    // Our private page uses player-local audio only, even when its mute switch is off.
                    Log.i(TAG, "owned global media action suppressed: " + method.getName());
                    return null;
                });
            for (Method method : audio) hooks.apply(method).intercept(chain -> {
                if (restoringAudio.get()) return chain.proceed();
                if (!owns(chain.getThisObject())) {
                    restorePlayerAudio(chain.getThisObject());
                    Object result = chain.proceed();
                    foregroundAudioSet(chain.getThisObject(), method.getName());
                    return result;
                }
                try {
                    Object target = chain.getThisObject();
                    Object player = target instanceof View ? call(target, "getIVideoPlayer") : target;
                    if (player != null && call(player, "getContainer") == null && !owns(player)) return chain.proceed();
                    if (player != null && !checkPlayerOwner(player, chain.getThisObject(), method.getName())) return null;
                    if (!BackgroundGameAudio.muteEnabled()) { restoreAudio(); return chain.proceed(); }
                    // Before a player exists, preserve native configuration. init/startInner
                    // will silence the newly created player before it loads any source.
                    if (player == null) return chain.proceed();
                    remember(player);
                } catch (ReflectiveOperationException | RuntimeException ignored) {
                    stop("后台视频音频状态无法保存，已停止任务");
                    return null;
                }
                Object[] args = chain.getArgs().toArray();
                args[0] = method.getName().equals("setVolume") ? (Object) 0 : Boolean.TRUE;
                return chain.proceed(args);
            });
            hooks.apply(init).intercept(chain -> {
                Object view = chain.getThisObject();
                boolean owned = owns(view);
                Object previous = owned ? call(view, "getIVideoPlayer") : null;
                Object result = chain.proceed();
                if (owned && owns(view)) {
                    Object created = call(view, "getIVideoPlayer");
                    // This base initializer constructs a new VOD proxy. Its render layout
                    // does not exist yet; bind the fresh proxy to its private caller only.
                    if (created != null && created != previous && call(created, "getContainer") == null)
                        initializingPlayers.put(created, new WeakReference<>(view));
                    silence(view, "初始化", false);
                }
                return result;
            });
            hooks.apply(source).intercept(chain -> {
                if (!owns(chain.getArg(1))) return chain.proceed();
                return lowest(chain.getArg(0));
            });
            hooks.apply(start).intercept(chain -> {
                if (!owns(chain.getThisObject())) return chain.proceed();
                Object low = lowest(chain.getArg(0));
                if (low == null) return null;
                // start() creates/reuses its player before entering startInner().
                return chain.proceed(new Object[]{chain.getArg(0), low});
            });
            hooks.apply(startInner).intercept(chain -> {
                if (!owns(chain.getThisObject())) return chain.proceed();
                if (deferUnboundStart(chain.getThisObject(), chain.getArg(0), startInner)) return null;
                if (!silence(chain.getThisObject(), "播放前", true)) return null;
                Object low = lowest(chain.getArg(0));
                if (low == null) return null;
                Object result = chain.proceed(new Object[]{chain.getArg(0), low});
                if (!silence(chain.getThisObject(), "播放后", true)) return result;
                currentView = new WeakReference<>(chain.getThisObject());
                currentSource = low;
                return result;
            });
            hooks.apply(preload).intercept(chain -> owns(chain.getThisObject()) ? null : chain.proceed());
            hooks.apply(proxyPreload).intercept(chain -> owns(chain.getThisObject()) ? null : chain.proceed());
            hooks.apply(proxyPreloadWithFlag).intercept(chain -> owns(chain.getThisObject()) ? null : chain.proceed());
            hooks.apply(focus).intercept(chain -> {
                if (owns(chain.getThisObject())) {
                    Log.i(TAG, "owned audio focus request suppressed");
                    return null;
                }
                restorePlayerAudio(chain.getThisObject());
                return chain.proceed();
            });
            hooks.apply(configure).intercept(chain -> {
                Object result = chain.proceed();
                synchronized (BackgroundVideoPolicy.class) {
                    boolean owned = false;
                    try {
                        for (Object player : videoPlayers.keySet())
                            if (proxyCore.get(player) == chain.getThisObject() && owns(player)) {
                                owned = true;
                                break;
                            }
                        if (!owned && bufferStates.isEmpty()) return result;
                        Object settings = call(nativeCore.get(chain.getThisObject()), "getStreamConfig");
                        // The renderer/config may return to Huya's pool before our page closes.
                        if (!owned) {
                            Integer original = bufferStates.get(settings);
                            if (original != null) {
                                setCache.invoke(settings, original);
                                bufferStates.remove(settings);
                            }
                            return result;
                        }
                        int previous = ((Number) getCache.invoke(settings)).intValue();
                        if (!bufferStates.containsKey(settings)) bufferStates.put(settings, previous);
                        int maximum = previous > 0 ? Math.min(previous, 3000) : 3000;
                        setCache.invoke(settings, maximum);
                        Log.i(TAG, "owned vod cache_max_ms=" + maximum);
                    } catch (ReflectiveOperationException | RuntimeException ignored) {
                        if (owned) stop("后台视频缓冲限制未生效，已停止任务");
                    }
                }
                return result;
            });
            urlType = url;
            installed = true;
        } catch (ReflectiveOperationException failure) {
            throw new IllegalStateException("background video media interface mismatch: "
                    + failureSummary(failure), failure);
        }
    }

    private static String failureSummary(Throwable failure) {
        String reason = failure.getClass().getSimpleName();
        String member = failure.getMessage();
        if (member != null) {
            int space = member.indexOf(' ');
            if (space >= 0) member = member.substring(0, space);
            if (member.length() < 200 && member.matches("[A-Za-z_$][A-Za-z0-9_.$]*"))
                reason += " · " + member;
        }
        return reason;
    }

    private static Class<?> liveController(ClassLoader loader) throws ClassNotFoundException {
        for (String name : new String[]{"ryxq.gg6", "ryxq.li6", "ryxq.oi6", "ryxq.cg6"}) {
            try {
                Class<?> candidate = loader.loadClass(name);
                if (candidate.isInterface()) continue;
                boolean mute = false, start = false, stop = false;
                for (Method method : candidate.getDeclaredMethods()) {
                    if (method.getName().equals("setMute") && method.getReturnType() == void.class
                            && method.getParameterCount() > 0
                            && method.getParameterTypes()[0] == boolean.class) mute = true;
                    else if (method.getName().equals("startMedia")) start = true;
                    else if (method.getName().equals("stopMedia")) stop = true;
                }
                if (mute && start && stop) return candidate;
            } catch (ClassNotFoundException ignored) { }
        }
        throw new ClassNotFoundException("live controller");
    }

    private static synchronized boolean deferUnboundStart(Object view, Object item, Method start) {
        pendingStarts.remove(view);
        try {
            Object player = call(view, "getIVideoPlayer");
            if (player == null || call(player, "getContainer") != null || owns(player)) return false;
            PendingStart pending = new PendingStart(view, player, item, start);
            pendingStarts.put(view, pending);
            main.postDelayed(pending, 100);
            Log.i(TAG, "owned VOD container binding pending; defer start without touching player audio");
            return true;
        } catch (ReflectiveOperationException | RuntimeException ignored) { return false; }
    }

    private static final class PendingStart implements Runnable {
        final WeakReference<Object> view, player;
        final Object item;
        final Method start;
        final int display = displayId;
        final long deadline = SystemClock.elapsedRealtime() + 3000;
        PendingStart(Object view, Object player, Object item, Method start) {
            this.view = new WeakReference<>(view); this.player = new WeakReference<>(player);
            this.item = item; this.start = start;
        }
        public void run() {
            synchronized (BackgroundVideoPolicy.class) {
                Object target = view.get(), expectedPlayer = player.get();
                if (target == null || pendingStarts.get(target) != this) return;
                if (display != displayId || !owns(target)) { pendingStarts.remove(target); return; }
                try {
                    if (expectedPlayer == null || call(target, "getIVideoPlayer") != expectedPlayer) {
                        pendingStarts.remove(target);
                        return;
                    }
                    if (call(expectedPlayer, "getContainer") == null) {
                        if (SystemClock.elapsedRealtime() < deadline) {
                            main.postDelayed(this, 100);
                            return;
                        }
                        pendingStarts.remove(target);
                        stop("后台视频播放器容器未就绪（播放前等待3秒），已停止任务");
                        return;
                    }
                    pendingStarts.remove(target);
                    // Re-enter the hook: ownership and mute must pass before the delayed start.
                    if (!silence(target, "延后播放前", true)) return;
                    Object low = lowest(item);
                    if (low != null) start.invoke(target, item, low);
                } catch (ReflectiveOperationException | RuntimeException failure) {
                    pendingStarts.remove(target);
                    stop("后台视频延后启动失败（" + failure.getClass().getSimpleName() + "），已停止任务");
                }
            }
        }
    }

    private static boolean privateActivity(Object target) {
        for (int depth = 0; depth < 8; depth++) {
            if (target instanceof Activity) {
                Activity activity = (Activity) target;
                int actual = activity.getWindowManager().getDefaultDisplay().getDisplayId();
                Integer previous = privateActivities.get(activity);
                return actual > 0 && (GAME.equals(activity.getClass().getName())
                        || owns(activity) || previous != null && previous == actual);
            }
            if (!(target instanceof ContextWrapper)) return false;
            target = ((ContextWrapper) target).getBaseContext();
        }
        return false;
    }

    private static boolean owns(Object target) {
        int expected = displayId;
        if (expected <= 0 || target == null) return false;
        try {
            Object value = target;
            if (!(value instanceof Context) && !(value instanceof View)) {
                value = call(value, "getContainer");
                if (value == null) {
                    WeakReference<Object> reference = initializingPlayers.get(target);
                    Object creator = reference == null ? null : reference.get();
                    return creator instanceof View && owns(creator)
                            && call(creator, "getIVideoPlayer") == target;
                }
                // Native attachment is authoritative from this point onward.
                initializingPlayers.remove(target);
            }
            if (value instanceof View) {
                View view = (View) value;
                // Pooled renderers can use application or stale Activity contexts.
                // Once attached, the real display determines ownership in both directions.
                android.view.Display attached = view.getDisplay();
                if (attached != null) return attached.getDisplayId() == expected;
                value = view.getContext();
            }
            for (int depth = 0; depth < 8; depth++) {
                if (value instanceof Activity) {
                    Activity activity = (Activity) value;
                    return VIDEO.equals(activity.getClass().getName())
                            && activity.getWindowManager().getDefaultDisplay().getDisplayId() == expected;
                }
                if (!(value instanceof ContextWrapper)) return false;
                value = ((ContextWrapper) value).getBaseContext();
            }
        } catch (ReflectiveOperationException | RuntimeException ignored) { }
        return false;
    }

    private static synchronized boolean silence(Object view, String phase, boolean requirePlayer) {
        if (!owns(view)) return false;
        String operation = "getIVideoPlayer";
        try {
            Object player = call(view, "getIVideoPlayer");
            if (player != null && !requirePlayer && call(player, "getContainer") == null && !owns(player)) {
                Log.i(TAG, "owned player container pending during " + phase);
                return true;
            }
            if (player != null && !checkPlayerOwner(player, view, phase)) return false;
            if (player != null) videoPlayers.put(player, Boolean.TRUE);
            if (!BackgroundGameAudio.muteEnabled()) { restoreAudio(); return true; }
            if (player == null) {
                // Init and audits may see the native pool between players. Playback still
                // requires a real, muted player at the startInner boundary above.
                if (!requirePlayer) {
                    Log.i(TAG, "owned player pending during " + phase);
                    return true;
                }
                stop("后台视频静音校验失败（" + phase + "/播放器未创建），已阻止播放");
                return false;
            }
            operation = "saveAudio";
            remember(player);
            operation = "mute";
            player.getClass().getMethod("mute", boolean.class).invoke(player, true);
            operation = "setVolume";
            player.getClass().getMethod("setVolume", int.class).invoke(player, 0);
            operation = "isMute";
            boolean muted = Boolean.TRUE.equals(call(player, "isMute"));
            if (muted) Log.i(TAG, "owned player muted; volume=0");
            else stop("后台视频静音校验失败（" + phase + "/isMute=false），已停止任务");
            return muted;
        } catch (ReflectiveOperationException | RuntimeException failure) {
            Throwable cause = failure instanceof java.lang.reflect.InvocationTargetException
                    && failure.getCause() != null ? failure.getCause() : failure;
            stop("后台视频静音校验失败（" + phase + "/" + operation + "/"
                    + cause.getClass().getSimpleName() + "），已停止任务");
            return false;
        }
    }
    private static synchronized boolean checkPlayerOwner(Object player, Object requester, String phase) {
        if (owns(player)) return true;
        // A hidden view may retain a pooled player after its container moves to the main display.
        // Never forward a mute/volume/start through that stale view into the foreground player.
        restorePlayerAudio(player);
        videoPlayers.remove(player);
        Log.i(TAG, "stale background player reference rejected; foreground audio preserved");
        stop("后台视频播放器归属已变化，停止后台任务以保护前台声音（阶段=" + phase
                + "；任务屏=" + displayId + "；调用=" + ownerDescription(requester)
                + "；播放器=" + ownerDescription(player) + "）");
        return false;
    }
    private static String ownerDescription(Object target) {
        if (target == null) return "null";
        String result = target.getClass().getSimpleName();
        try {
            Object container = target instanceof View || target instanceof Context ? target : call(target, "getContainer");
            if (container == null) return result + "/container=null";
            if (container instanceof View) {
                View view = (View) container;
                android.view.Display attached = view.getDisplay();
                result += "/" + view.getClass().getSimpleName() + "/display="
                        + (attached == null ? "pending" : attached.getDisplayId());
                container = view.getContext();
            }
            for (int depth = 0; depth < 8 && container != null; depth++) {
                result += "/" + container.getClass().getSimpleName();
                if (container instanceof Activity) {
                    result += "@" + ((Activity) container).getWindowManager().getDefaultDisplay().getDisplayId();
                    break;
                }
                if (!(container instanceof ContextWrapper)) break;
                container = ((ContextWrapper) container).getBaseContext();
            }
        } catch (ReflectiveOperationException | RuntimeException failure) {
            result += "/" + failure.getClass().getSimpleName();
        }
        return result;
    }
    private static synchronized void remember(Object player) throws ReflectiveOperationException {
        if (!audioStates.containsKey(player)) {
            Field volume = volumeField(player.getClass());
            audioStates.put(player, new AudioState(Boolean.TRUE.equals(call(player, "isMute")),
                    volume.getInt(player)));
        }
    }

    private static Object lowest(Object item) {
        try {
            if (item == null) throw new IllegalStateException();
            long vid = ((Number) item.getClass().getField("vid").get(item)).longValue();
            Object value = item.getClass().getField("mVideoDefinitions").get(item);
            if (vid <= 0 || !(value instanceof List)) throw new IllegalStateException();
            Object best = null;
            long bestRate = Long.MAX_VALUE, bestDefinition = Long.MAX_VALUE;
            for (Object candidate : (List<?>) value) {
                if (candidate == null) continue;
                Class<?> type = candidate.getClass();
                long definition = positive(type.getField("sDefinition").get(candidate));
                // 1 is Huya's automatic/ABR option, not its smallest fixed representation.
                if (definition <= 1) continue;
                candidate = lowestStream(candidate);
                if (candidate == null) continue;
                String direct = (String) type.getField("sUrl").get(candidate);
                String playlist = (String) type.getField("sM3u8").get(candidate);
                if ((direct == null || direct.isEmpty()) && (playlist == null || playlist.isEmpty())) continue;
                long rate = ((Number) type.getField("iBitRate").get(candidate)).longValue();
                if (best == null || (rate > 0 && bestRate > 0 ? rate < bestRate
                        || rate == bestRate && definition < bestDefinition : definition < bestDefinition)) {
                    best = candidate; bestRate = rate; bestDefinition = definition;
                }
            }
            if (best == null) throw new IllegalStateException();
            ClassLoader loader = item.getClass().getClassLoader();
            Class<?> wrapper = urlType;
            if (wrapper == null) throw new IllegalStateException();
            Object result = wrapper.getConstructor(List.class,
                    loader.loadClass("com.duowan.HUYA.VideoDefinition"), long.class)
                    .newInstance(Collections.singletonList(best), best, vid);
            Log.i(TAG, "lowest fixed source definition=" + bestDefinition
                    + "; bitrate=" + bestRate + "; representations=1");
            return result;
        } catch (ReflectiveOperationException | RuntimeException ignored) {
            stop("未找到可用的最低固定画质，已阻止后台视频播放");
            return null;
        }
    }
    private static Object lowestStream(Object definition) throws ReflectiveOperationException {
        Class<?> type = definition.getClass();
        List<?> streams = (List<?>) type.getField("vStreamInfo").get(definition);
        // Older catalogs have only the outer representation.
        if (streams == null || streams.isEmpty()) return definition;
        Object best = null;
        long bestRate = Long.MAX_VALUE, bestSize = Long.MAX_VALUE;
        for (Object stream : streams) {
            if (stream == null) continue;
            Class<?> streamType = stream.getClass();
            long rate = ((Number) streamType.getField("iBitRate").get(stream)).longValue();
            String direct = (String) streamType.getField("sUrl").get(stream);
            String playlist = (String) streamType.getField("sM3u8").get(stream);
            if (rate <= 0 || ((direct == null || direct.isEmpty())
                    && (playlist == null || playlist.isEmpty())) || !decodable(stream)) continue;
            long size = positive(streamType.getField("sSize").get(stream));
            if (size <= 0) size = Long.MAX_VALUE;
            if (best == null || rate < bestRate || rate == bestRate && size < bestSize) {
                best = stream; bestRate = rate; bestSize = size;
            }
        }
        if (best == null) return null;
        // clone() is shallow: replace the stream list and never mutate the shared catalog.
        Object copy = type.getMethod("clone").invoke(definition);
        if (copy == null || copy == definition) return null;
        for (String name : new String[]{"iBitRate", "iLineIndex", "iM3u8LineIndex", "mpExtraParam",
                "sCodec", "sFormat", "sWidth", "sHeight", "sSize", "sUrl", "sM3u8", "sTs1Url", "sTs1Offset"})
            type.getField(name).set(copy, best.getClass().getField(name).get(best));
        type.getField("vStreamInfo").set(copy, new ArrayList<>(Collections.singletonList(best)));
        return copy;
    }
    private static boolean decodable(Object stream) throws ReflectiveOperationException {
        Class<?> type = stream.getClass();
        String codec = (String) type.getField("sCodec").get(stream);
        if ("h264".equalsIgnoreCase(codec)) return true;
        if (!"h265".equalsIgnoreCase(codec)) return false;
        long width = positive(type.getField("sWidth").get(stream));
        long height = positive(type.getField("sHeight").get(stream));
        if (width <= 0 || height <= 0 || width > Integer.MAX_VALUE || height > Integer.MAX_VALUE) return false;
        try {
            MediaFormat format = MediaFormat.createVideoFormat("video/hevc", (int) width, (int) height);
            for (MediaCodecInfo info : new MediaCodecList(MediaCodecList.REGULAR_CODECS).getCodecInfos()) {
                if (info.isEncoder()) continue;
                String name = info.getName();
                if (Build.VERSION.SDK_INT >= 29 ? !info.isHardwareAccelerated()
                        : name.startsWith("OMX.google.") || name.startsWith("c2.android.")) continue;
                for (String mime : info.getSupportedTypes())
                    if ("video/hevc".equalsIgnoreCase(mime)
                            && info.getCapabilitiesForType(mime).isFormatSupported(format)) return true;
            }
        } catch (RuntimeException ignored) { }
        return false;
    }
    static synchronized void audit(int id) {
        Object view = currentView.get(), source = currentSource;
        if (id <= 0 || id != displayId || source == null || !owns(view)) return;
        if (!silence(view, "定时检查", false)) return;
        try {
            Object player = call(view, "getIVideoPlayer");
            String actual = (String) call(player, "getSourceUrl");
            String selected = (String) call(source, "getPlayUrl");
            Log.i(TAG, "player source_matches_lowest=" + (actual != null && !actual.isEmpty()
                    && actual.equals(selected)) + "; muted=" + call(player, "isMute")
                    + "; decoded=" + call(player, "getVideoWidth") + "x" + call(player, "getVideoHeight"));
        } catch (ReflectiveOperationException | RuntimeException ignored) { }
    }
    private static Field volumeField(Class<?> type) throws ReflectiveOperationException {
        for (Class<?> current = type; current != null; current = current.getSuperclass()) {
            try {
                Field volume = current.getDeclaredField("i0");
                if (volume.getType() != int.class) throw new IllegalStateException();
                volume.setAccessible(true);
                return volume;
            } catch (NoSuchFieldException ignored) { }
        }
        throw new NoSuchFieldException();
    }
    private static long positive(Object value) {
        try { return value instanceof String ? Long.parseLong((String) value) : -1; }
        catch (NumberFormatException ignored) { return -1; }
    }
    private static Object call(Object target, String method) throws ReflectiveOperationException {
        return target.getClass().getMethod(method).invoke(target);
    }
    private static void stop(String reason) {
        Consumer<String> callback = failure;
        if (callback != null) callback.accept(reason);
    }
}
