package io.github.saycm.huyaplus;

import android.app.Activity;
import android.app.Application;
import android.hardware.display.DisplayManager;
import android.util.DisplayMetrics;
import android.view.Display;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.TimeZone;
import java.util.function.LongSupplier;

/** Default-off full-catalog automation; each short-lived private display is service-owned. */
final class VideoCoinAutomation implements Application.ActivityLifecycleCallbacks {
    private static final String VIDEO = "com.duowan.kiwi.immersepage.impl.ImmersePageActivity";
    private final Application application;
    private final SharedPreferences prefs;
    private final HuyaTaskClient client;
    private final LocalTaskStore store;
    private final long account;
    private final String day;
    private final LongSupplier clock;
    private final Runnable finished;
    private final boolean manualTest;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final long cutoff = SystemClock.elapsedRealtime() + 8 * 60 * 60 * 1000L;
    private VideoCoinTaskRunner runner;
    private RootGameSession root;
    private Activity videoActivity;
    private RootGameSession observing;
    private NativeVideoPlayback.Sample previousSample;
    private long nativeProgressAt, clipStartedAt, nextAt, beforeNext;
    private boolean awaitingNext;
    private int readFailures;
    private VideoCoinTaskRunner.StartReply startReply;
    private Runnable release;
    private int displayId;
    private boolean registered, completed, stoppingVideo, releasePending;

    VideoCoinAutomation(Context context, SharedPreferences prefs, HuyaTaskClient client,
                        LocalTaskStore store, long account, String day, LongSupplier clock, Runnable finished) {
        this(context, prefs, client, store, account, day, clock, finished, false);
    }
    VideoCoinAutomation(Context context, SharedPreferences prefs, HuyaTaskClient client,
                        LocalTaskStore store, long account, String day, LongSupplier clock,
                        Runnable finished, boolean manualTest) {
        Context app = context.getApplicationContext();
        this.application = app instanceof Application ? (Application) app : null;
        this.prefs = prefs; this.client = client; this.store = store;
        this.account = account; this.day = day; this.clock = clock; this.finished = finished;
        this.manualTest = manualTest;
    }
    static boolean isSecondaryVideo(Activity activity) {
        return VIDEO.equals(activity.getClass().getName())
                && activity.getWindowManager().getDefaultDisplay().getDisplayId() != 0;
    }
    void start() {
        if (runner != null || completed) return;
        if (application == null || !active()) { complete(); return; }
        runner = new VideoCoinTaskRunner(new VideoCoinTaskRunner.Host() {
            public boolean active() { return VideoCoinAutomation.this.active(); }
            public long uid() {
                try { return client.loggedInUid(); }
                catch (ReflectiveOperationException | RuntimeException failure) { return 0; }
            }
            public long now() { return clock.getAsLong(); }
            public boolean validRoute(String action) { return NativeVideoRoute.valid(action); }
            public boolean claim(String key) {
                try { return store.claim(key); }
                catch (RuntimeException failure) { return false; }
            }
            public void later(long delay, Runnable run) { main.postDelayed(run, delay); }
            public void log(String state, String detail) { VideoCoinAutomation.this.log(state, detail); }
            public void send(String function, TaskWire.Struct body, VideoCoinFirstClaim.Reply reply) {
                client.send(account, "wupui", function, body,
                        (response, code) -> main.post(() -> reply.complete(response, code)));
            }
            public void startVideo(String action, VideoCoinTaskRunner.StartReply reply) {
                VideoCoinAutomation.this.startVideo(action, reply);
            }
            public void stopVideo(Runnable released) { VideoCoinAutomation.this.stopVideo(released); }
            public void finished() { complete(); }
        }, account, day);
        runner.start();
    }
    void cancel() { if (runner != null) runner.cancel(); }
    private boolean active() {
        try {
            SimpleDateFormat format = new SimpleDateFormat("yyyy-MM-dd", Locale.ROOT);
            format.setTimeZone(TimeZone.getTimeZone("Asia/Shanghai"));
            return !completed && SystemClock.elapsedRealtime() < cutoff
                    && (manualTest || prefs.getBoolean(GlassSettings.KEY_VIDEO_COINS, false))
                    && client.loggedInUid() == account && day.equals(format.format(new Date(clock.getAsLong())));
        } catch (ReflectiveOperationException | RuntimeException failure) { return false; }
    }
    private void startVideo(String action, VideoCoinTaskRunner.StartReply reply) {
        if (!BackgroundVideoPolicy.ready()) {
            log("未执行", "后台视频静音和最低画质接口未就绪，已阻止播放");
            reply.complete(false);
            return;
        }
        if (!active() || root != null || !NativeVideoRoute.valid(action)) { reply.complete(false); return; }
        if (releasePending) { reply.complete(false); return; }
        log("声音设置", BackgroundGameAudio.muteEnabled()
                ? "后台视频静音开启，不影响直播声音" : "后台视频静音关闭，保持原有声音");
        stoppingVideo = false;
        displayId = 0;
        videoActivity = null;
        observing = null;
        previousSample = null;
        awaitingNext = false;
        readFailures = 0;
        nativeProgressAt = clipStartedAt = SystemClock.elapsedRealtime();
        startReply = reply;
        try {
            application.registerActivityLifecycleCallbacks(this);
            registered = true;
            final RootGameSession[] owner = new RootGameSession[1];
            RootGameSession next = new RootGameSession(application, new RootGameSession.Listener() {
                public void display(int id) {
                    if (root != owner[0] || stoppingVideo) return;
                    if (!active()) { deliverStart(false); return; }
                    displayId = id;
                    BackgroundVideoPolicy.arm(id, reason -> main.post(() -> {
                        if (root == owner[0]) stopPlayback(reason);
                    }));
                    root.go();
                }
                public void failed(GameStartResult reason) {
                    if (root != owner[0]) return;
                    log("未执行", "后台视频服务未就绪：" + reason.name()
                            + (reason == GameStartResult.SERVICE_UNAVAILABLE ? "，" + reason.detail : ""));
                    deliverStart(false);
                }
                public void closed() {
                    if (root != owner[0]) return;
                    RootGameSession previous = root;
                    root = null;
                    observing = null;
                    unregister();
                    videoActivity = null;
                    if (!previous.releaseConfirmed()) {
                        releasePending = true;
                        log("等待清理", "后台服务连接断开，停止任务并等待原会话硬截止");
                        if (runner != null) runner.cancel();
                        main.postDelayed(VideoCoinAutomation.this::resourceReleased, 300000);
                    } else resourceReleased();
                }
            });
            owner[0] = next;
            root = next;
            // Huya mixes system and Activity pixel conversions in the same process.
            // Keep the private video display in primary-display units; source bitrate is limited separately.
            DisplayMetrics metrics = new DisplayMetrics();
            application.getSystemService(DisplayManager.class).getDisplay(Display.DEFAULT_DISPLAY).getRealMetrics(metrics);
            root.start(action, metrics.widthPixels, metrics.heightPixels, metrics.densityDpi);
        } catch (RuntimeException failure) {
            deliverStart(false);
        }
    }
    private void deliverStart(boolean ok) {
        VideoCoinTaskRunner.StartReply reply = startReply;
        startReply = null;
        if (reply != null) reply.complete(ok);
    }
    private void stopVideo(Runnable released) {
        stoppingVideo = true;
        observing = null;
        startReply = null;
        release = released;
        if (root == null) {
            unregister();
            if (!releasePending) resourceReleased();
            return;
        }
        if (videoActivity != null) {
            try { videoActivity.finishAndRemoveTask(); }
            catch (RuntimeException failure) { log("等待清理", "视频页关闭失败，继续等待副屏销毁"); }
        }
        root.stop();
    }
    private void resourceReleased() {
        BackgroundVideoPolicy.disarm(displayId);
        releasePending = false;
        Runnable released = release;
        release = null;
        if (released != null) released.run();
        else if (runner != null) runner.videoStopped();
    }
    private void unregister() {
        if (!registered) return;
        registered = false;
        application.unregisterActivityLifecycleCallbacks(this);
    }
    private void complete() {
        if (completed) return;
        completed = true;
        unregister();
        main.removeCallbacksAndMessages(null);
        finished.run();
    }
    private void log(String state, String detail) { store.append("视频金币后台自动领取", "全部宝箱", state, detail); }
    private boolean matches(Activity activity) {
        return isSecondaryVideo(activity)
                && activity.getWindowManager().getDefaultDisplay().getDisplayId() == displayId;
    }
    private void observe(RootGameSession owner) {
        if (completed || stoppingVideo || root != owner || observing != owner) return;
        if (!active()) { if (runner != null) runner.cancel(); return; }
        long now = SystemClock.elapsedRealtime();
        try {
            BackgroundVideoPolicy.audit(displayId);
            NativeVideoPlayback playback = new NativeVideoPlayback(videoActivity, displayId);
            NativeVideoPlayback.Sample sample = playback.read();
            readFailures = 0;
            boolean progressed = previousSample != null && !sample.roundKey.isEmpty()
                    && (!sample.roundKey.equals(previousSample.roundKey)
                    || sample.remaining < previousSample.remaining || sample.finished != previousSample.finished);
            if (progressed) nativeProgressAt = now;
            if (sample.videoId > 0 && (previousSample == null || sample.videoId != previousSample.videoId)) {
                clipStartedAt = now;
            }
            if (now - nativeProgressAt >= 180000) {
                stopPlayback("原生计时连续三分钟无进展，已停止且不提交未达标奖励"); return;
            }
            if (awaitingNext) {
                if (sample.videoId > 0 && sample.videoId != beforeNext) {
                    awaitingNext = false;
                    clipStartedAt = now;
                    log("已换片", "已确认切换到下一条原生视频，继续累计有效时间");
                } else if (now - nextAt >= 15000) {
                    stopPlayback("换片请求后未确认视频切换，已停止且不继续领奖"); return;
                }
            } else if (sample.videoId > 0 && now - clipStartedAt >= 15000) {
                boolean accepted;
                try { accepted = sample.videoId > 0 && playback.next(); }
                catch (RuntimeException failure) {
                    stopPlayback("原生换片接口异常，已停止且不重复未知换片请求"); return;
                }
                if (!accepted) {
                    stopPlayback("当前原生页面未接受下一条视频，已停止且不回退主屏操作"); return;
                }
                awaitingNext = true; beforeNext = sample.videoId; nextAt = now;
                log("切换视频", "当前视频已停留15秒，切换下一条并等待原生视频确认");
            }
            previousSample = sample;
        } catch (RuntimeException failure) {
            if (awaitingNext && now - nextAt >= 15000) {
                stopPlayback("换片后无法确认新视频，已达十五秒确认上限并停止"); return;
            }
            if (++readFailures >= 6 && !awaitingNext) {
                stopPlayback("原生播放或计时接口连续不可用，已停止后台视频任务"); return;
            }
            if (readFailures == 1) log("等待视频", "等待原生视频与计时组件就绪");
        }
        if (!completed && !stoppingVideo && root == owner && observing == owner)
            main.postDelayed(() -> observe(owner), awaitingNext ? 1000 : 5000);
    }
    private void stopPlayback(String reason) {
        log("停止", reason);
        if (runner != null) runner.cancel();
    }
    @Override public void onActivityCreated(Activity activity, Bundle state) {
        if (matches(activity)) videoActivity = activity;
    }
    @Override public void onActivityResumed(Activity activity) {
        if (matches(activity) && !stoppingVideo && active()) {
            videoActivity = activity;
            deliverStart(true);
            if (root != null && observing != root && !stoppingVideo) {
                observing = root;
                RootGameSession owner = root;
                main.post(() -> observe(owner));
            }
        }
    }
    @Override public void onActivityDestroyed(Activity activity) {
        if (activity == videoActivity) {
            videoActivity = null;
            if (!stoppingVideo && runner != null) runner.videoStopped();
        }
    }
    @Override public void onActivityStarted(Activity activity) { }
    @Override public void onActivityPaused(Activity activity) { }
    @Override public void onActivityStopped(Activity activity) { }
    @Override public void onActivitySaveInstanceState(Activity activity, Bundle state) { }
}
