package io.github.saycm.huyaplus;

import android.app.Activity;
import android.app.Application;
import android.content.Context;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.webkit.ValueCallback;
import java.lang.reflect.Method;
import java.util.function.BiConsumer;
import java.util.function.BooleanSupplier;

/** Owns a real Huya activity on a private display, independent of the user's current page. */
final class FreeGiftBackgroundTask implements Application.ActivityLifecycleCallbacks {
    private static FreeGiftBackgroundTask activeTask;
    private final Application application;
    private final ClassLoader loader;
    private final BooleanSupplier allowed;
    private final BiConsumer<String, String> logger;
    private final Runnable finished;
    private final Handler main = new Handler(Looper.getMainLooper());
    private RootGameSession root;
    private FreeGiftClickRunner runner;
    private Activity activity;
    private Object page;
    private Method evaluate;
    private int display;
    private long fragmentId;
    private boolean registered, stopping, completed;

    FreeGiftBackgroundTask(Context context, ClassLoader loader, BooleanSupplier allowed,
                           BiConsumer<String, String> logger, Runnable finished) {
        Context app = context == null ? null : context.getApplicationContext();
        this.application = app instanceof Application ? (Application) app : null;
        this.loader = loader; this.allowed = allowed; this.logger = logger; this.finished = finished;
    }

    void start() {
        if (root != null || completed) return;
        if (application == null || !permitted() || activeTask != null) {
            log("未执行", "后台礼物任务未就绪或已有任务运行");
            complete();
            return;
        }
        activeTask = this;
        try {
            Class<?> router = loader.loadClass("com.huya.hybrid.webview.router.HYWebRouter");
            Class<?> fragmentType = loader.loadClass("com.huya.hybrid.webview.fragment.HYWebFragment");
            Object fragment = router.getMethod("createFragmentWithUrl", String.class).invoke(null, NativeFreeGiftRoute.URL);
            Class<?> mapType = loader.loadClass("com.huya.hybrid.webview.router.HYWebMapManager");
            Object map = mapType.getMethod("get").invoke(null);
            fragmentId = System.nanoTime() & Long.MAX_VALUE;
            if (fragmentId == 0) fragmentId = 1;
            mapType.getMethod("putFragment", long.class, fragmentType).invoke(map, fragmentId, fragment);
            application.registerActivityLifecycleCallbacks(this);
            registered = true;
            root = new RootGameSession(application, new RootGameSession.Listener() {
                @Override public void display(int id) {
                    if (stopping || completed) return;
                    if (!permitted()) { cancel(); return; }
                    display = id;
                    log("开始", "独立后台窗口已创建，加载每日免费礼物活动");
                    root.go();
                }
                @Override public void failed(GameStartResult reason) {
                    log("未执行", "后台礼物窗口启动失败：" + reason.name());
                    cancel();
                }
                @Override public void closed() {
                    if (root != null && !root.releaseConfirmed()) {
                        log("等待清理", "窗口释放尚未确认，等待后台会话截止后再运行其他媒体任务");
                        main.postDelayed(FreeGiftBackgroundTask.this::complete, 300000);
                    } else complete();
                }
            });
            // Fixed portrait dimensions. No orientation change or task move on the primary display.
            root.start(NativeFreeGiftRoute.action(fragmentId), 540, 960, 240);
            main.postDelayed(() -> {
                if (runner == null && !stopping) {
                    log("结果未确认", "后台活动页 45 秒内未就绪，结束本轮");
                    cancel();
                }
            }, 45000);
            main.postDelayed(() -> {
                if (!stopping) { log("结果未确认", "后台礼物任务超过 2 分钟，结束本轮"); cancel(); }
            }, 120000);
            monitor();
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            log("未执行", "虎牙活动页接口不可用：" + failure.getClass().getSimpleName());
            cancel();
        }
    }

    private void monitor() {
        if (stopping || completed) return;
        if (!permitted()) { cancel(); return; }
        main.postDelayed(this::monitor, 1000);
    }

    private boolean permitted() {
        try { return allowed.getAsBoolean(); }
        catch (RuntimeException failure) { return false; }
    }

    static boolean isSecondaryTask(Activity activity) {
        FreeGiftBackgroundTask task = activeTask;
        return task != null && task.display > 0 && activity != null
                && activity.getWindowManager().getDefaultDisplay().getDisplayId() == task.display;
    }

    static boolean offerPage(Object view, String url, Method evaluate) {
        FreeGiftBackgroundTask task = activeTask;
        if (task == null || task.completed || task.stopping || !(view instanceof View)) return false;
        View candidate = (View) view;
        if (task.display <= 0 || candidate.getDisplay() == null
                || candidate.getDisplay().getDisplayId() != task.display) return false;
        if (url == null || "about:blank".equals(url)) return true;
        if (!NativeFreeGiftRoute.URL.split("\\?", 2)[0].equals(url.split("[?#]", 2)[0])) {
            task.log("停止", "后台窗口离开指定礼物活动，未继续点击");
            task.cancel();
            return true;
        }
        task.page = view;
        task.evaluate = evaluate;
        if (task.runner == null) task.beginClicks();
        return true;
    }

    private void beginClicks() {
        log("已读取", "后台活动页已就绪；点击后等待 15 秒复核阶段进度");
        runner = new FreeGiftClickRunner(new FreeGiftClickRunner.Host() {
            @Override public boolean active() { return !stopping && !completed && permitted() && page != null; }
            @Override public void later(long delay, Runnable action) { main.postDelayed(action, delay); }
            @Override public void check(int stage, FreeGiftClickRunner.Reply reply) { evaluate(stage, true, reply); }
            @Override public void click(int stage, FreeGiftClickRunner.Reply reply) { evaluate(stage, false, reply); }
            private void evaluate(int stage, boolean probe, FreeGiftClickRunner.Reply reply) {
                try {
                    ValueCallback<String> callback = value -> reply.complete(value != null
                            && value.startsWith("\"") && value.endsWith("\"")
                            ? value.substring(1, value.length() - 1) : "error");
                    FreeGiftBackgroundTask.this.evaluate.invoke(page,
                            "(" + FreeGiftClickScript.STEP + ")(" + stage + "," + probe + ")", callback);
                } catch (ReflectiveOperationException | RuntimeException failure) { reply.complete("error"); }
            }
            @Override public void log(String state, String detail) { FreeGiftBackgroundTask.this.log(state, detail); }
            @Override public void finished() { cancel(); }
        });
        runner.start();
    }

    void cancel() {
        if (stopping || completed) return;
        stopping = true;
        main.removeCallbacksAndMessages(null);
        if (runner != null) runner.cancel();
        if (activity != null) {
            try { activity.finishAndRemoveTask(); }
            catch (RuntimeException ignored) { /* The private display will still be released. */ }
        }
        if (root != null) root.stop();
        else complete();
    }

    private void complete() {
        if (completed) return;
        completed = true;
        main.removeCallbacksAndMessages(null);
        if (registered) application.unregisterActivityLifecycleCallbacks(this);
        if (activeTask == this) activeTask = null;
        page = null; activity = null;
        if (fragmentId > 0) {
            try {
                Class<?> mapType = loader.loadClass("com.huya.hybrid.webview.router.HYWebMapManager");
                mapType.getMethod("getFragment", long.class).invoke(mapType.getMethod("get").invoke(null), fragmentId);
            } catch (ReflectiveOperationException | RuntimeException ignored) { }
        }
        finished.run();
    }

    private void log(String state, String detail) {
        android.util.Log.i("HuyaPlusFreeGift", state + " · " + detail);
        logger.accept(state, detail);
    }

    @Override public void onActivityCreated(Activity value, Bundle state) {
        if (isSecondaryTask(value) && NativeFreeGiftRoute.ACTIVITY.equals(value.getClass().getName())) activity = value;
    }
    @Override public void onActivityDestroyed(Activity value) {
        if (value == activity && !stopping) cancel();
    }
    @Override public void onActivityStarted(Activity value) { }
    @Override public void onActivityResumed(Activity value) { }
    @Override public void onActivityPaused(Activity value) { }
    @Override public void onActivityStopped(Activity value) { }
    @Override public void onActivitySaveInstanceState(Activity value, Bundle state) { }
}
