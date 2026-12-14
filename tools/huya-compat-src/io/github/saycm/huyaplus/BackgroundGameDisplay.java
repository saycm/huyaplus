package io.github.saycm.huyaplus;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.ActivityOptions;
import android.app.Application;
import android.content.ComponentName;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.PixelFormat;
import android.hardware.display.DisplayManager;
import android.hardware.display.VirtualDisplay;
import android.media.Image;
import android.media.ImageReader;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.Looper;
import android.util.DisplayMetrics;
import android.util.Log;
import android.view.Display;

import java.lang.reflect.Executable;
import java.util.ArrayList;
import java.util.Objects;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;
import java.util.function.Function;

import io.github.libxposed.api.XposedModule;

final class BackgroundGameDisplay {
    private static final String PACKAGE = "com.duowan.kiwi";
    private static final String GAME = "com.duowan.kiwi.hyextgame.impl.MiniGameHostActivity";
    private static final String TAG = "HuyaBackgroundGame";
    private static final long LIMIT_MS = 5 * 60 * 1000L;
    private static BackgroundGameDisplay installed;
    private final SharedPreferences prefs;
    private final Handler main = new Handler(Looper.getMainLooper());
    private Session session;
    private boolean trustedCooldown;

    private BackgroundGameDisplay(SharedPreferences prefs) {
        this.prefs = prefs;
    }

    static BackgroundGameDisplay current() { return installed; }

    static boolean isSecondaryGameActivity(Activity activity) {
        return GAME.equals(activity.getClass().getName())
                && activity.getWindowManager().getDefaultDisplay().getDisplayId() != Display.DEFAULT_DISPLAY;
    }

    static void install(Function<Executable, XposedModule.HookBuilder> hooks, SharedPreferences prefs) {
        if (prefs == null || (!prefs.getBoolean(GlassSettings.KEY_BACKGROUND_GAMES, false)
                && !prefs.getBoolean(GlassSettings.KEY_DAILY_GAMES, false))) return;
        BackgroundGameDisplay host = new BackgroundGameDisplay(prefs);
        try {
            hooks.apply(Activity.class.getDeclaredMethod("startActivityForResult",
                    Intent.class, int.class, Bundle.class))
                    .setExceptionMode(XposedModule.ExceptionMode.PASSTHROUGH)
                    .intercept(host::start);
            installed = host;
        } catch (ReflectiveOperationException failure) {
            throw new IllegalStateException("background game launch interface unavailable");
        }
    }

    private synchronized Object start(XposedModule.Chain chain) throws Throwable {
        Activity source = (Activity) chain.getThisObject();
        Intent original = (Intent) chain.getArg(0);
        // A managed start re-enters the Activity hook with this exact cloned Intent.
        if (session != null && session.owner != null && original == session.launchIntent) return chain.proceed();
        ComponentName component = original == null ? null : original.getComponent();
        if (component == null || !PACKAGE.equals(component.getPackageName())
                || !GAME.equals(component.getClassName()) || (Integer) chain.getArg(1) != -1
                || source.getWindowManager().getDefaultDisplay().getDisplayId() != Display.DEFAULT_DISPLAY) {
            return chain.proceed();
        }
        if (!manualEnabled()) {
            if (session != null && session.owner == null) close(session, GameStartResult.CANCELLED);
            return chain.proceed();
        }
        // Keep the current session, including its asynchronous frame-resource cleanup.
        if (session != null || trustedCooldown) {
            Log.i(TAG, "busy");
            return null;
        }
        Session current = new Session(source.getApplication(), null, null, null);
        session = current;
        return launch(source, original, (Bundle) chain.getArg(2), current,
                (intent, options) -> chain.proceed(new Object[]{intent, -1, options}));
    }

    synchronized void play(Activity source, Intent original, Object owner,
                           BooleanSupplier allowed, Consumer<GameStartResult> ready) {
        ComponentName component = original == null ? null : original.getComponent();
        if (session != null || trustedCooldown) { ready.accept(GameStartResult.BUSY); return; }
        if (owner == null || source == null || source.isFinishing() || source.isDestroyed()
                || source.getWindowManager().getDefaultDisplay().getDisplayId() != Display.DEFAULT_DISPLAY) {
            ready.accept(GameStartResult.HOST_UNAVAILABLE); return;
        }
        if (component == null || !PACKAGE.equals(component.getPackageName()) || !GAME.equals(component.getClassName())) {
            ready.accept(GameStartResult.ROUTE_INVALID); return;
        }
        if (!permitted(allowed)) { ready.accept(GameStartResult.CANCELLED); return; }
        Session current = new Session(source.getApplication(), owner, allowed, ready);
        session = current;
        launch(source, original, null, current, (intent, options) -> {
            source.startActivity(intent, options);
            return null;
        });
    }

    synchronized void stop(Object owner, Runnable released) {
        Session current = session;
        if (current == null || current.owner != owner || owner == null) {
            main.post(released);
            return;
        }
        current.released.add(released);
        close(current, GameStartResult.CANCELLED);
    }

    private interface Starter { Object start(Intent intent, Bundle options) throws Throwable; }

    private Object launch(Activity source, Intent original, Bundle originalOptions, Session current, Starter starter) {
        GameStartResult failureStage = GameStartResult.SECONDARY_UNSUPPORTED;
        try {
            if (!source.getPackageManager().hasSystemFeature(
                    PackageManager.FEATURE_ACTIVITIES_ON_SECONDARY_DISPLAYS)) {
                throw new IllegalStateException();
            }
            failureStage = GameStartResult.FRAMES_UNAVAILABLE;
            DisplayMetrics metrics = new DisplayMetrics();
            source.getWindowManager().getDefaultDisplay().getRealMetrics(metrics);
            int width = metrics.widthPixels;
            int height = metrics.heightPixels;
            int density = metrics.densityDpi;
            current.width = width; current.height = height; current.density = density;
            current.thread = new HandlerThread("HuyaBackgroundFrames");
            current.thread.start();
            current.frames = new Handler(current.thread.getLooper());
            current.reader = frameReader(width, height);
            current.reader.setOnImageAvailableListener(reader -> {
                try (Image image = reader.acquireLatestImage()) {
                    // Render the real game while continually releasing its output frames.
                } catch (IllegalStateException ignored) {
                    // A frame callback can already be queued when the session closes.
                }
            }, current.frames);
            failureStage = GameStartResult.DISPLAY_UNAVAILABLE;
            DisplayManager displays = source.getSystemService(DisplayManager.class);
            current.display = displays.createVirtualDisplay("HuyaBackgroundGame", width, height, density,
                    current.reader.getSurface(), DisplayManager.VIRTUAL_DISPLAY_FLAG_OWN_CONTENT_ONLY
                            | DisplayManager.VIRTUAL_DISPLAY_FLAG_PRESENTATION);
            if (current.display == null || current.display.getDisplay() == null) {
                throw new IllegalStateException();
            }
            current.displayId = current.display.getDisplay().getDisplayId();
            BackgroundGameAudio.arm(current.displayId,
                    () -> main.post(() -> close(current, GameStartResult.START_FAILED)));
            Intent redirected = new Intent(original);
            current.launchIntent = redirected;
            redirected.setFlags((original.getFlags() & ~(Intent.FLAG_ACTIVITY_CLEAR_TOP
                    | Intent.FLAG_ACTIVITY_CLEAR_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP
                    | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_NEW_DOCUMENT
                    | Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED | Intent.FLAG_ACTIVITY_LAUNCH_ADJACENT
                    | Intent.FLAG_ACTIVITY_TASK_ON_HOME))
                    | Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_MULTIPLE_TASK);
            failureStage = GameStartResult.LAUNCH_DENIED;
            ActivityManager activities = source.getSystemService(ActivityManager.class);
            if (!activities.isActivityStartAllowedOnDisplay(source, current.displayId, redirected)) {
                throw new SecurityException();
            }
            failureStage = GameStartResult.LIFECYCLE_UNAVAILABLE;
            current.application.registerActivityLifecycleCallbacks(current);
            current.registered = true;
            main.postDelayed(current.timeout, LIMIT_MS);
            main.postDelayed(current.poll, 1000);
            if (current.owner != null) main.postDelayed(current.startTimeout, 15000);
            failureStage = GameStartResult.START_FAILED;
            Object result = starter.start(redirected, options(originalOptions, current.displayId));
            Log.i(TAG, "started");
            return result;
        } catch (Throwable failure) {
            if (failureStage == GameStartResult.START_FAILED && failure instanceof SecurityException) {
                failureStage = GameStartResult.LAUNCH_DENIED;
            }
            Log.w(TAG, "start_failed " + failureStage + " " + failure.getClass().getSimpleName());
            if (failureStage == GameStartResult.LAUNCH_DENIED) {
                current.rootFallback = () -> launchTrusted(source, original, current);
            }
            close(current, failureStage);
            return null;
        }
    }

    private synchronized void launchTrusted(Activity source, Intent original, Session previous) {
        Session current = new Session(previous.application, previous.owner, previous.allowed, previous.ready);
        session = current;
        try {
            if (source.isFinishing() || source.isDestroyed()) {
                close(current, GameStartResult.HOST_UNAVAILABLE); return;
            }
            current.root = new RootGameSession(source, new RootGameSession.Listener() {
                @Override public void display(int id) {
                    if (session != current || current.closing) return;
                    if (!(current.owner == null ? manualEnabled() : permitted(current.allowed))) {
                        close(current, GameStartResult.CANCELLED); return;
                    }
                    current.displayId = id;
                    BackgroundGameAudio.arm(id,
                            () -> main.post(() -> close(current, GameStartResult.START_FAILED)));
                    try {
                        current.application.registerActivityLifecycleCallbacks(current);
                        current.registered = true;
                        current.root.go();
                    } catch (RuntimeException failure) { close(current, GameStartResult.LIFECYCLE_UNAVAILABLE); }
                }
                @Override public void failed(GameStartResult reason) {
                    if (session == current && !current.closing) close(current, reason);
                }
                @Override public void closed() {
                    if (session != current) return;
                    if (!current.root.releaseConfirmed()) {
                        // A lost Binder cannot prove helper exit. Keep new sessions out until its hard limit.
                        trustedCooldown = true;
                        main.postDelayed(() -> trustedCooldown = false, LIMIT_MS);
                    }
                    current.rootReleased = true;
                    if (current.closing) completeClose(current, current.closeResult);
                    else close(current, GameStartResult.SESSION_STOPPED);
                }
            });
            main.postDelayed(current.timeout, LIMIT_MS);
            main.postDelayed(current.poll, 1000);
            if (current.owner != null) main.postDelayed(current.startTimeout, 15000);
            current.root.start(original.getStringExtra("mini_game_action_url"),
                    previous.width, previous.height, previous.density);
            Log.i(TAG, "trusted_service_requested");
        } catch (RuntimeException failure) { close(current, GameStartResult.ROOT_UNAVAILABLE); }
    }

    private static Bundle options(Bundle original, int displayId) {
        Bundle basic = ActivityOptions.makeBasic().toBundle();
        Bundle display = ActivityOptions.makeBasic().setLaunchDisplayId(displayId).toBundle();
        // fromBundle is hidden. Merge only the fields changed by the public display setter.
        for (String key : new ArrayList<>(display.keySet())) {
            if (Objects.deepEquals(display.get(key), basic.get(key))) display.remove(key);
        }
        Bundle copy = original == null ? new Bundle() : new Bundle(original);
        copy.putAll(display);
        return copy;
    }

    private static ImageReader frameReader(int width, int height) {
        // Keep full logical metrics for Huya layout and scale only the discarded output frames.
        int frameWidth = Math.max(1, (width + 1) / 2);
        int frameHeight = Math.max(1, (height + 1) / 2);
        return ImageReader.newInstance(frameWidth, frameHeight, PixelFormat.RGBA_8888, 1);
    }

    private boolean manualEnabled() {
        try {
            return prefs.getBoolean(GlassSettings.KEY_BACKGROUND_GAMES, false);
        } catch (RuntimeException | LinkageError failure) {
            Log.w(TAG, "preferences_unavailable " + failure.getClass().getSimpleName());
            return false;
        }
    }

    private boolean permitted(BooleanSupplier allowed) {
        try { return prefs.getBoolean(GlassSettings.KEY_DAILY_GAMES, false) && allowed != null && allowed.getAsBoolean(); }
        catch (RuntimeException | LinkageError failure) { return false; }
    }

    private synchronized void close(Session current, GameStartResult result) {
        if (session != current || current.closing) return;
        current.closing = true;
        current.closeResult = result;
        main.removeCallbacks(current.timeout);
        main.removeCallbacks(current.startTimeout);
        main.removeCallbacks(current.poll);
        try {
            if (current.registered) current.application.unregisterActivityLifecycleCallbacks(current);
        } catch (RuntimeException failure) {
            Log.w(TAG, "callback_remove_failed " + failure.getClass().getSimpleName());
        }
        try {
            if (current.activity != null) current.activity.finishAndRemoveTask();
        } catch (RuntimeException failure) {
            Log.w(TAG, "finish_failed " + failure.getClass().getSimpleName());
        } finally {
            current.activity = null;
            if (current.root != null) {
                if (current.rootReleased) completeClose(current, result);
                else current.root.stop();
                return;
            }
            try {
                if (current.display != null) current.display.release();
            } catch (RuntimeException failure) {
                Log.w(TAG, "display_release_failed " + failure.getClass().getSimpleName());
            }
            try {
                if (current.reader != null) current.reader.setOnImageAvailableListener(null, null);
            } catch (RuntimeException failure) {
                Log.w(TAG, "listener_remove_failed " + failure.getClass().getSimpleName());
            }
            Runnable release = () -> {
                try {
                    if (current.reader != null) current.reader.close();
                } catch (RuntimeException failure) {
                    Log.w(TAG, "reader_close_failed " + failure.getClass().getSimpleName());
                } finally {
                    try {
                        if (current.thread != null) current.thread.quitSafely();
                    } catch (RuntimeException failure) {
                        Log.w(TAG, "thread_quit_failed " + failure.getClass().getSimpleName());
                    } finally {
                        main.post(() -> completeClose(current, result));
                    }
                }
            };
            if (current.frames != null) current.frames.post(release);
            else release.run();
            Log.i(TAG, "stopped");
        }
    }

    private synchronized void completeClose(Session current, GameStartResult result) {
        if (current.cleanupCompleted) return;
        current.cleanupCompleted = true;
        if (current.root != null && !current.root.releaseConfirmed()) {
            // Binder loss cannot prove the game has exited; keep it silent through the helper's hard limit.
            main.postDelayed(() -> BackgroundGameAudio.release(current.displayId), LIMIT_MS);
        } else BackgroundGameAudio.release(current.displayId);
        boolean retry = current.rootFallback != null && current.released.isEmpty()
                && (current.owner == null ? manualEnabled() : permitted(current.allowed));
        // allowed() can synchronously cancel the runner and add a release waiter.
        retry = retry && current.released.isEmpty();
        if (session == current) session = null;
        if (retry) { current.rootFallback.run(); return; }
        current.reportReady(result);
        for (Runnable released : current.released) released.run();
        current.released.clear();
    }

    private final class Session implements Application.ActivityLifecycleCallbacks {
        final Application application;
        VirtualDisplay display;
        ImageReader reader;
        HandlerThread thread;
        Handler frames;
        Activity activity;
        Intent launchIntent;
        RootGameSession root;
        Runnable rootFallback;
        GameStartResult closeResult;
        boolean rootReleased, cleanupCompleted;
        int width, height, density;
        final Object owner;
        final BooleanSupplier allowed;
        final Consumer<GameStartResult> ready;
        final ArrayList<Runnable> released = new ArrayList<>();
        boolean reportedReady;
        int displayId = -1;
        boolean registered;
        boolean closing;
        final Runnable timeout = () -> close(this, GameStartResult.SESSION_STOPPED);
        final Runnable startTimeout = () -> close(this, GameStartResult.START_TIMEOUT);
        final Runnable poll = new Runnable() {
            @Override public void run() {
                BackgroundGameAudio.refresh(displayId);
                if (!(owner == null ? manualEnabled() : permitted(allowed))) close(Session.this, GameStartResult.CANCELLED);
                else if (!closing) main.postDelayed(this, 1000);
            }
        };

        Session(Application application, Object owner, BooleanSupplier allowed, Consumer<GameStartResult> ready) {
            this.application = application;
            this.owner = owner;
            this.allowed = allowed;
            this.ready = ready;
        }

        void reportReady(GameStartResult result) {
            if (ready == null || reportedReady) return;
            reportedReady = true;
            ready.accept(result);
        }

        private boolean matches(Activity candidate) {
            return GAME.equals(candidate.getClass().getName())
                    && candidate.getWindowManager().getDefaultDisplay().getDisplayId() == displayId;
        }

        @Override public void onActivityCreated(Activity candidate, Bundle state) {
            if (matches(candidate)) activity = candidate;
        }

        @Override public void onActivityDestroyed(Activity candidate) {
            if (candidate == activity) {
                activity = null;
                main.post(() -> close(this, GameStartResult.ACTIVITY_CLOSED));
            }
        }

        @Override public void onActivityStarted(Activity activity) {}
        @Override public void onActivityResumed(Activity candidate) {
            if (owner != null && !closing && candidate == activity && matches(candidate)) {
                main.removeCallbacks(startTimeout);
                reportReady(GameStartResult.READY);
            }
        }
        @Override public void onActivityPaused(Activity activity) {}
        @Override public void onActivityStopped(Activity activity) {}
        @Override public void onActivitySaveInstanceState(Activity activity, Bundle state) {}
    }
}
