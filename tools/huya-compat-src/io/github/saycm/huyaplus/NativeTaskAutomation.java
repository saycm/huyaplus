package io.github.saycm.huyaplus;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;

import java.text.SimpleDateFormat;
import java.lang.ref.WeakReference;
import java.util.ArrayDeque;
import java.util.Collections;
import java.util.Date;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.TimeZone;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.LongSupplier;

import io.github.libxposed.api.XposedModule;

final class NativeTaskAutomation {
    private static final long DICE_CHECK_INTERVAL = 15 * 60 * 1000L;
    private static final long COIN_CHECK_INTERVAL = 60 * 60 * 1000L;
    private final XposedModule module;
    private final SharedPreferences prefs;
    private final LocalTaskStore store;
    private final HuyaTaskClient client;
    private final ClassLoader loader;
    private FreeGiftBackgroundTask freeGiftTask;
    private final Set<String> freeGiftRuns = new HashSet<>();
    private final DailyAutomation gifts;
    private final LongSupplier clock;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Set<String> seen = new HashSet<>();
    private final Set<String> diceListsRead = new HashSet<>();
    private final Set<String> coinListsRead = new HashSet<>();
    private final Set<String> pendingGrainChecks = new HashSet<>();
    private final Set<String> gameRuns = new HashSet<>();
    private WeakReference<Activity> mainActivity = new WeakReference<>(null);
    private GameTaskRunner gameRunner;
    private VideoCoinAutomation videoRunner;
    private CumulativeGoldRunner cumulativeRunner;
    private final Set<String> cumulativeCompleted = new HashSet<>();
    private final Set<String> videoRuns = new HashSet<>();
    private int gameGeneration;
    private Object context;
    private static final String DICE = "dice", COINS = "coins", RED_PACKETS = "red-packets", MEDIA = "media", CUMULATIVE = "cumulative";
    private final Set<String> runningTrees = new HashSet<>();
    private String diceMonitor;
    private String coinMonitor, coinTaskScope, coinAttemptSlot;
    private Runnable coinCheck;
    private List<NativeTaskCatalog.Task> coinTasks = Collections.emptyList();

    NativeTaskAutomation(XposedModule module, SharedPreferences prefs, ClassLoader loader,
                         LocalTaskStore store, DailyAutomation gifts) {
        this(module, prefs, loader, store, gifts, System::currentTimeMillis);
    }

    NativeTaskAutomation(XposedModule module, SharedPreferences prefs, ClassLoader loader,
                         LocalTaskStore store, DailyAutomation gifts, LongSupplier clock) {
        this.module = module; this.prefs = prefs; this.store = store;
        this.clock = clock;
        this.loader = loader;
        this.gifts = gifts; client = new HuyaTaskClient(loader,
                detail -> log("任务诊断", "", "失败", detail));
    }

    void onActivity(Object current) {
        if (current instanceof Context) context = ((Context) current).getApplicationContext();
        if (current instanceof Activity) {
            Activity activity = (Activity) current;
            if (!activity.isFinishing() && !activity.isDestroyed()
                    && !BackgroundGameDisplay.isSecondaryGameActivity(activity)
                    && !VideoCoinAutomation.isSecondaryVideo(activity)
                    && !FreeGiftBackgroundTask.isSecondaryTask(activity)) {
                mainActivity = new WeakReference<>(activity);
            }
        }
    }

    void invalidateTaskLists() {
        diceListsRead.clear();
        coinListsRead.clear();
        ++gameGeneration;
        if (gameRunner != null) gameRunner.cancel();
        if (videoRunner != null) videoRunner.cancel();
        if (cumulativeRunner != null) cumulativeRunner.cancel();
        if (freeGiftTask != null) freeGiftTask.cancel();
    }

    void onReady(long account) {
        onReady(account, () -> {});
    }

    void onReady(long account, Runnable finished) {
        if (prefs == null) { finished.run(); return; }
        if (!isIdle()) return;
        String date = currentDate();
        int seconds;
        try { seconds = NativeTaskCatalog.configuredIntervalSeconds(prefs.getAll().get(GlassSettings.KEY_TASK_INTERVAL)); }
        catch (IllegalArgumentException failure) {
            log("配置", "", "失败", "执行间隔无效，本轮未执行");
            finished.run();
            return;
        }
        long interval = seconds * 1000L;
        String dayKey = account + "/" + date;
        boolean first = seen.add(dayKey);
        // Register all branches before any synchronous completion can resume a pending login.
        Collections.addAll(runningTrees, DICE, COINS, RED_PACKETS, MEDIA);
        int[] remaining = {4};
        Runnable complete = () -> { if (--remaining[0] == 0) finished.run(); };
        startTree(DICE, done -> runDiceTree(account, date, interval, first, done), () -> {
            monitorDice(account, date, interval);
            complete.run();
        });
        startTree(COINS, done -> runCoins(account, date, interval, done), () -> {
            monitorCoins(account, date, interval);
            complete.run();
        });
        startTree(RED_PACKETS, done -> RedPacketAutomation.run(account, date, interval, client, prefs, store,
                () -> date.equals(currentDate()), done), complete);
        startTree(MEDIA, done -> runFreeGift(account, date,
                () -> runGames(account, date, interval,
                        () -> runVideoCoins(account, date, done))), complete);
    }

    private void runFreeGift(long account, String date, Runnable finished) {
        if (!prefs.getBoolean(GlassSettings.KEY_FREE_GIFT_CLICKS, false)
                || !(context instanceof Context) || !freeGiftRuns.add(account + "/" + date)) {
            finished.run();
            return;
        }
        try {
            String claimKey = "free-gift-background-clicks/" + account + "/" + date;
            if (store.hasClaim(claimKey)) {
                log("每日免费领礼物", "后台", "跳过", "今天已有本轮记录，不重复点击");
                finished.run();
                return;
            }
            boolean[] clickRecorded = {false};
            freeGiftTask = new FreeGiftBackgroundTask((Context) context, loader, () -> {
                try {
                    return date.equals(currentDate()) && client.loggedInUid() == account
                            && prefs.getBoolean(GlassSettings.KEY_FREE_GIFT_CLICKS, false);
                } catch (ReflectiveOperationException | RuntimeException failure) { return false; }
            }, (state, detail) -> {
                if ("已点击".equals(state) && !clickRecorded[0]) {
                    if (!store.claim(claimKey)) throw new IllegalStateException("Free gift click could not be recorded");
                    clickRecorded[0] = true;
                }
                log("每日免费领礼物", "后台", state, detail);
            }, finished);
            freeGiftTask.start();
        } catch (RuntimeException failure) {
            log("每日免费领礼物", "后台", "未执行", "后台任务接口不可用，其他任务继续执行");
            finished.run();
        }
    }

    private void startTree(String tree, java.util.function.Consumer<Runnable> start, Runnable finished) {
        runningTrees.add(tree);
        AtomicBoolean completed = new AtomicBoolean();
        Runnable done = () -> { if (completed.compareAndSet(false, true)) finishTree(tree, finished); };
        try { start.accept(done); }
        catch (RuntimeException failure) {
            log("任务调度", tree, "未执行", "本任务树启动失败，其他任务树继续执行");
            done.run();
        }
    }

    private void finishTree(String tree, Runnable finished) {
        if (!runningTrees.remove(tree)) return;
        finished.run();
        if (isIdle()) gifts.resumePendingLogin();
    }

    private void runDiceTree(long account, String date, long interval, boolean first, Runnable finished) {
        String dayKey = account + "/" + date;
        if (!first && diceListsRead.contains(dayKey)) {
            if (shouldRecheckGrain(dayKey)) {
                handler.postDelayed(() -> runDiceMissions(account, date, interval, true, finished), interval);
            } else finished.run();
            return;
        }
        Runnable tasks = () -> runDiceMissions(account, date, interval, false, () -> {
            if (first && prefs.getBoolean(GlassSettings.KEY_AUTO_DICE, false)) {
                handler.postDelayed(() -> rollDice(account, date, interval, finished), interval);
            } else finished.run();
        });
        if (first && prefs.getBoolean(GlassSettings.KEY_DICE_WELFARE_SIGN, false)) {
            new WelfareSignRunner(new WelfareSignRunner.Host() {
                @Override public boolean active() {
                    try {
                        return date.equals(currentDate())
                                && prefs.getBoolean(GlassSettings.KEY_DICE_WELFARE_SIGN, false)
                                && client.loggedInUid() == account;
                    } catch (ReflectiveOperationException | RuntimeException failure) { return false; }
                }
                @Override public boolean claim() {
                    try { return store.claim("dice-welfare-sign/" + account + "/" + date); }
                    catch (RuntimeException failure) { return false; }
                }
                @Override public void log(String state, String detail) {
                    NativeTaskAutomation.this.log("任务中心签到", "", state, detail);
                }
                @Override public void send(TaskWire.Struct request, NativeTaskRunner.Reply reply) {
                    client.send(account, "wupui", "executeUserSign", request,
                            (body, code) -> handler.post(() -> reply.complete(body, code)));
                }
                @Override public void later(long delay, Runnable run) { handler.postDelayed(run, delay); }
            }, () -> handler.postDelayed(tasks, interval)).start();
        } else tasks.run();
    }

    String startVideoTest() {
        if (runningTrees.contains(MEDIA) || gameRunner != null || videoRunner != null)
            return "后台视频或小游戏正在运行，请结束后再测试";
        try {
            long account = client.loggedInUid();
            if (!(context instanceof Context) || prefs == null || account <= 0)
                return "请先登录虎牙后再测试";
            String date = currentDate();
            log("视频金币手动测试", "全部宝箱", "开始", "前台按钮触发，仅执行视频金币任务");
            startTree(MEDIA, done -> {
                videoRunner = new VideoCoinAutomation((Context) context, prefs, client, store,
                        account, date, clock, () -> { videoRunner = null; done.run(); }, true);
                videoRunner.start();
            }, () -> log("视频金币手动测试", "全部宝箱", "结束", "本次视频金币测试结束，具体结果请查看视频金币日志"));
            return "已触发视频金币，请查看任务日志";
        } catch (ReflectiveOperationException | RuntimeException failure) {
            log("视频金币手动测试", "全部宝箱", "未执行", "账号或后台任务入口未就绪");
            return "账号或后台任务入口未就绪";
        }
    }

    boolean videoTestRunning() { return videoRunner != null; }

    private void runVideoCoins(long account, String date, Runnable finished) {
        try {
            if (!(context instanceof Context) || !date.equals(currentDate())
                    || client.loggedInUid() != account || !prefs.getBoolean(GlassSettings.KEY_VIDEO_COINS, false)
                    || !videoRuns.add(account + "/" + date)) { finished.run(); return; }
            videoRunner = new VideoCoinAutomation((Context) context, prefs, client, store,
                    account, date, clock, () -> { videoRunner = null; finished.run(); });
            videoRunner.start();
        } catch (ReflectiveOperationException | RuntimeException failure) {
            log("视频金币后台自动领取", "全部宝箱", "未执行", "后台计时配置或入口不可用，未继续操作");
            finished.run();
        }
    }

    private void runGames(long account, String date, long interval, Runnable finished) {
        String epoch;
        final String slot;
        try {
            if (!date.equals(currentDate()) || client.loggedInUid() != account) { finished.run(); return; }
            epoch = prefs.getString(GlassSettings.KEY_DAILY_GAMES_EPOCH, "");
            slot = account + "/" + date + (prefs.getBoolean(GlassSettings.KEY_DAILY_GAMES, false)
                    ? "/enabled/" + epoch : "/audit");
            if (gameRuns.contains(slot)) { finished.run(); return; }
        } catch (ReflectiveOperationException | RuntimeException failure) {
            log("小游戏任务", "", "停止", "游戏配置不可用，未启动或领取");
            finished.run();
            return;
        }
        int generation = ++gameGeneration;
        class Games implements GameTaskRunner.Host {
            final Object owner = new Object();
            final BackgroundGameDisplay display = BackgroundGameDisplay.current();
            GameTaskCatalog.Snapshot snapshot;
            GameTaskRunner runner;
            boolean attemptedStart, resumed;

            @Override public boolean active(long uid, String day) {
                try {
                    return generation == gameGeneration && day.equals(currentDate())
                            && epoch.equals(prefs.getString(GlassSettings.KEY_DAILY_GAMES_EPOCH, ""))
                            && client.loggedInUid() == uid;
                } catch (ReflectiveOperationException | RuntimeException failure) { return false; }
            }
            @Override public boolean enabled() { return prefs.getBoolean(GlassSettings.KEY_DAILY_GAMES, false); }
            private String action(GameTaskCatalog.Task task) {
                if (!task.isTrial() || !task.blocked.isEmpty() || task.gameId.isEmpty()) return "";
                if (task.gameId.equals(NativeGameRoute.gameKey(task.action))) return task.action;
                if (snapshot != null) for (GameTaskCatalog.Entrance entrance : snapshot.entrances) {
                    if (task.gameId.equals(entrance.id) && entrance.blocked.isEmpty()
                            && task.gameId.equals(NativeGameRoute.gameKey(entrance.action))) return entrance.action;
                }
                return "";
            }
            @Override public boolean playable(GameTaskCatalog.Task task) { return !action(task).isEmpty(); }
            @Override public boolean rewardAllowed(GameTaskCatalog.Task task) {
                return task.isCumulative() ? task.claimable() : playable(task);
            }
            @Override public boolean hasClaim(String key) {
                try { return store.hasClaim(key); }
                catch (RuntimeException failure) { log("去重", "失败", "记录不可用，未启动游戏"); return true; }
            }
            @Override public boolean claim(String key) {
                try { return store.claim(key); }
                catch (RuntimeException failure) { log("去重", "失败", "记录不可用，停止游戏任务"); return false; }
            }
            @Override public void readSnapshot(NativeTaskRunner.Reply reply) {
                client.send(account, "wupui", "getMiniGameTaskList", new TaskWire.Struct()
                        .field(1, 1).field(2, new java.util.LinkedHashMap<>()),
                        (body, code) -> handler.post(() -> reply.complete(body, code)));
            }
            @Override public void claimReward(GameTaskCatalog.Task task, NativeTaskRunner.ActionReply reply) {
                client.send(account, "wupui", "receiveRewardTaskPrize", task.request(1),
                        (body, code) -> handler.post(() -> {
                            boolean success = code == 0 && body.number(0) == 1 && body.number(3) == 0;
                            reply.complete(success, success ? "服务端接收领奖，等待重新查询确认"
                                    : "领奖返回异常或认证校验，未确认到账");
                        }));
            }
            @Override public void play(GameTaskCatalog.Task task, java.util.function.BooleanSupplier allowed,
                                       java.util.function.Consumer<GameStartResult> reply) {
                attemptedStart = true;
                Activity activity = mainActivity.get();
                String route = action(task);
                if (display == null || activity == null || activity.isFinishing() || activity.isDestroyed()) {
                    reply.accept(GameStartResult.HOST_UNAVAILABLE); return;
                }
                if (route.isEmpty()) { reply.accept(GameStartResult.ROUTE_INVALID); return; }
                if (!allowed.getAsBoolean()) { reply.accept(GameStartResult.CANCELLED); return; }
                log("后台声音", "设置", BackgroundGameAudio.muteEnabled()
                        ? "小游戏静音开启，仅处理本次后台窗口" : "小游戏静音关闭，保持原有声音");
                try {
                    display.play(activity, NativeGameRoute.intent(activity, route), owner, allowed,
                            result -> handler.post(() -> {
                                if (result == GameStartResult.READY) resumed = true;
                                reply.accept(result);
                            }));
                } catch (IllegalArgumentException failure) { reply.accept(GameStartResult.ROUTE_INVALID); }
            }
            @Override public void stopOwned(Runnable released) {
                if (display == null) handler.post(released);
                else display.stop(owner, () -> handler.post(released));
            }
            @Override public void later(long millis, Runnable run) { handler.postDelayed(run, millis); }
            @Override public void publish(GameTaskCatalog.Snapshot tasks) {
                snapshot = tasks;
                store.replaceGameTasks(account + "/" + date, tasks);
                gameRuns.add(slot);
            }
            @Override public void log(String title, String state, String detail) {
                NativeTaskAutomation.this.log("小游戏任务", title, state, detail);
            }
        }
        Games host = new Games();
        host.runner = new GameTaskRunner(host, interval, () -> {
            if (host.attemptedStart && !host.resumed) gameRuns.remove(slot);
            if (gameRunner == host.runner) gameRunner = null;
            finished.run();
        });
        gameRunner = host.runner;
        gameRunner.start(account, date);
    }

    private NativeTaskRunner coinRunner(long account, String date, long interval, Runnable finished) {
        return new NativeTaskRunner(coinHost(account, date, interval), interval, finished);
    }

    private NativeTaskRunner.Host coinHost(long account, String date, long interval) {
        String slot = coinListKey(account, date);
        return new NativeTaskRunner.Host() {
            @Override public boolean enabled() { return prefs.getBoolean(GlassSettings.KEY_NATIVE_TASKS, false); }
            @Override public long now() { return clock.getAsLong(); }
            @Override public long uid() {
                try { return date.equals(currentDate()) ? client.loggedInUid() : 0; }
                catch (ReflectiveOperationException | RuntimeException failure) { return 0; }
            }
            @Override public boolean claim(String key) {
                try { return store.claim(key); }
                catch (RuntimeException failure) { log("去重", "失败", "记录不可用，未执行任务"); return false; }
            }
            @Override public boolean taskEnabled(NativeTaskCatalog.Task task) {
                try { return prefs.getBoolean(task.settingsKey(), true); }
                catch (RuntimeException failure) {
                    log(task.title, "失败", "读取任务开关失败，本轮不执行该任务");
                    return false;
                }
            }
            @Override public void publish(List<NativeTaskCatalog.Task> tasks) {
                coinListsRead.add(slot);
                coinTaskScope = account + "/" + date;
                coinTasks = tasks;
                try { store.replaceTasks(account + "/" + date, tasks); }
                catch (RuntimeException failure) {
                    log("任务列表", "失败", "任务清单保存失败，仍按当前开关执行");
                }
                for (NativeTaskCatalog.Task task : tasks) {
                    if (task.isCumulativeReward()) watchCumulative(account, date, interval, task);
                }
            }
            @Override public void log(String title, String state, String detail) {
                NativeTaskAutomation.this.log("每日赚金币", title, state, detail);
            }
            @Override public void later(long millis, Runnable run) { handler.postDelayed(run, millis); }
            @Override public void perform(NativeTaskCatalog.Task task,
                                          NativeTaskRunner.ActionReply reply) {
                performTask(account, task,
                        (accepted, detail) -> handler.post(() -> reply.complete(accepted, detail)));
            }
            @Override public void send(String servant, String function, TaskWire.Struct body, NativeTaskRunner.Reply reply) {
                client.send(account, servant, function, body,
                        (result, code) -> handler.post(() -> reply.complete(result, code)));
            }
        };
    }

    private void watchCumulative(long account, String date, long interval, NativeTaskCatalog.Task task) {
        String scope = account + "/" + date + "/" + task.id + "/" + task.target;
        if (runningTrees.contains(CUMULATIVE) || cumulativeCompleted.contains(scope)) return;
        if (!prefs.getBoolean(GlassSettings.KEY_NATIVE_TASKS, false)
                || !prefs.getBoolean(task.settingsKey(), true)) {
            log("每日赚金币", task.title, "已关闭", "累计奖励开关已关闭，不检查或领取");
            return;
        }
        if (task.received != 0) {
            cumulativeCompleted.add(scope);
            log("每日赚金币", task.title, "已领取", "服务端目录已标记累计奖励领取");
            return;
        }
        startTree(CUMULATIVE, done -> {
            CumulativeGoldRunner[] owner = new CumulativeGoldRunner[1];
            owner[0] = new CumulativeGoldRunner(coinHost(account, date, interval), interval, task, account, date,
                    updated -> {
                        if (!(account + "/" + date).equals(coinTaskScope)) return;
                        java.util.ArrayList<NativeTaskCatalog.Task> next = new java.util.ArrayList<>(coinTasks);
                        for (int i = 0; i < next.size(); i++) {
                            if (next.get(i).key().equals(updated.key())) next.set(i, updated);
                        }
                        coinTasks = next;
                        store.replaceTasks(coinTaskScope, next);
                    }, () -> {
                        if (owner[0].confirmed()) cumulativeCompleted.add(scope);
                        if (cumulativeRunner == owner[0]) cumulativeRunner = null;
                        done.run();
                    });
            cumulativeRunner = owner[0];
            cumulativeRunner.start();
        }, () -> {});
    }

    private void runCoins(long account, String date, long interval, Runnable finished) {
        try {
            if (!coinListsRead.contains(coinListKey(account, date))
                    && prefs.getBoolean(GlassSettings.KEY_NATIVE_TASKS, false)) {
                handler.postDelayed(() -> {
                    coinAttemptSlot = coinListKey(account, date);
                    coinRunner(account, date, interval, finished).start(account, date);
                }, interval);
                return;
            }
        } catch (RuntimeException failure) {
            log("每日赚金币", "任务中心", "失败", "读取配置失败，本轮未执行");
        }
        finished.run();
    }

    private void runDiceMissions(long account, String date, long interval, boolean grainOnly, Runnable finished) {
        String dayKey = account + "/" + date;
        class DiceMissions implements DiceMissionRunner.Host {
            private final ArrayDeque<AutomationRules.GrainPart> grainPlan = new ArrayDeque<>();
            private DiceTaskCatalog.Task grainTask;
            private boolean grainTaskComplete;
            private boolean listRead;

            @Override public long uid() {
                try { return date.equals(currentDate()) ? client.loggedInUid() : 0; }
                catch (ReflectiveOperationException | RuntimeException failure) { return 0; }
            }
            @Override public boolean taskEnabled(DiceTaskCatalog.Task task) {
                return prefs.getBoolean(GlassSettings.KEY_DICE_MISSIONS, false)
                        && date.equals(currentDate())
                        && prefs.getBoolean(task.settingsKey(), false);
            }
            @Override public boolean claim(String key) {
                try { return store.claim(key); }
                catch (RuntimeException failure) { return false; }
            }
            @Override public void publish(List<DiceTaskCatalog.Task> tasks) {
                listRead = true;
                diceListsRead.add(dayKey);
                store.replaceDiceTasks(dayKey, tasks);
                if (grainTask == null && prefs.getBoolean(GlassSettings.KEY_AUTO_GIFT, false)) {
                    for (DiceTaskCatalog.Task task : tasks) {
                        if (task.freeGrain() && taskEnabled(task)) {
                            List<AutomationRules.GrainPart> saved = store.diceGrainPlan(dayKey);
                            if (saved != null) loadGrainPlan(task, saved);
                            break;
                        }
                    }
                }
                if (grainTask == null) return;
                grainTaskComplete = false;
                for (DiceTaskCatalog.Task task : tasks) {
                    if (task.id.equals(grainTask.id)) {
                        grainTaskComplete = task.status == 2 || task.claimed >= task.total;
                        return;
                    }
                }
            }
            @Override public void log(String title, String state, String detail) {
                NativeTaskAutomation.this.log("骰子任务", title, state, detail);
            }
            @Override public void later(long delay, Runnable run) { handler.postDelayed(run, delay); }
            @Override public void send(String endpoint, TaskWire.Struct request, NativeTaskRunner.Reply reply) {
                client.send(account, "wupui", endpoint, request,
                        (body, code) -> handler.post(() -> reply.complete(body, code)));
            }
            @Override public void perform(DiceTaskCatalog.Task task,
                                          java.util.function.BooleanSupplier allowed,
                                          NativeTaskRunner.ActionReply reply) {
                if (task.freeGrain()) {
                    try {
                        if (grainTask == null && prefs.getBoolean(GlassSettings.KEY_AUTO_GIFT, false)) {
                            List<AutomationRules.GrainPart> planned = AutomationRules.planDiceGrain(AutomationRules.parse(
                                    prefs.getString(GlassSettings.KEY_GIFT_ROOMS, "")),
                                    bound -> java.util.concurrent.ThreadLocalRandom.current().nextInt(bound));
                            loadGrainPlan(task, store.saveDiceGrainPlan(dayKey, planned));
                        }
                        sendNextGrain(allowed, reply);
                    } catch (IllegalArgumentException failure) {
                        reply.complete(false, "自定义赠送的直播间配置无效，未送礼");
                    }
                    return;
                }
                if (task.type == 6 && prefs.getBoolean(GlassSettings.KEY_REWARDS, true)) {
                    client.claimDiceVideo(account, task.action, allowed,
                            (accepted, detail) -> handler.post(() -> reply.complete(accepted, detail)),
                            interval, run -> handler.postDelayed(run, interval));
                    return;
                }
                if (task.marketVisit()) {
                    int taskId;
                    try { taskId = Integer.parseInt(task.id); }
                    catch (NumberFormatException failure) {
                        reply.complete(false, "商城任务 ID 无效，未执行"); return;
                    }
                    client.send(account, "wupui", "reportUserTaskClickEvent",
                            new TaskWire.Struct().field(1, taskId).field(2, task.action),
                            (body, code) -> handler.post(() -> reply.complete(code == 0,
                                    code == 0 ? "商城任务事件已提交，等待服务端复核"
                                            : "商城任务事件未获确认，未领奖")));
                    return;
                }
                reply.complete(false, "奖励跳过开关关闭，或该任务尚无静默动作");
            }

            private void loadGrainPlan(DiceTaskCatalog.Task task, List<AutomationRules.GrainPart> plan) {
                if (!AutomationRules.matchesGrainPlan(plan, AutomationRules.parse(
                        prefs.getString(GlassSettings.KEY_GIFT_ROOMS, "")))) return;
                grainTask = task;
                for (AutomationRules.GrainPart part : plan) {
                    if (!store.hasClaim(AutomationRules.confirmedGrainPart(dayKey, part.room, part.number))) {
                        grainPlan.add(part);
                    }
                }
            }

            private void sendNextGrain(java.util.function.BooleanSupplier allowed,
                                       NativeTaskRunner.ActionReply reply) {
                AutomationRules.GrainPart part = grainPlan.poll();
                if (part == null) {
                    boolean started = grainTask != null && store.hasClaim("dice-grain-started/" + dayKey);
                    reply.complete(false, started ? "已无待发送的计划笔数，等待虎牙更新进度"
                            : "未开启自定义赠送，或当前配置不支持三笔赠送");
                    return;
                }
                gifts.sendDiceGrain(account, date, part,
                        () -> prefs.getBoolean(GlassSettings.KEY_AUTO_GIFT, false) && allowed.getAsBoolean(),
                        (accepted, detail) -> {
                            if (!accepted) grainPlan.clear();
                            reply.complete(accepted, detail);
                        });
            }

            private void finish() {
                // If today's task had prior progress, send the rest of the already configured allotment.
                if (grainTaskComplete && !grainPlan.isEmpty() && uid() == account && taskEnabled(grainTask)) {
                    sendNextGrain(() -> uid() == account && taskEnabled(grainTask),
                            (accepted, detail) -> {
                                log(grainTask.title, accepted ? "已提交" : "未执行", detail);
                                handler.postDelayed(this::finish, interval);
                            });
                    return;
                }
                try {
                    if (grainTask != null && !grainTaskComplete && taskEnabled(grainTask)
                            && store.hasClaim("dice-grain-started/" + dayKey)) {
                        pendingGrainChecks.add(dayKey);
                    } else if (listRead) {
                        pendingGrainChecks.remove(dayKey);
                    }
                } catch (RuntimeException failure) {
                    log("虎粮赠送", "未确认", "赠送记录读取失败");
                }
                finished.run();
            }
        }
        DiceMissions missions = new DiceMissions();
        new DiceMissionRunner(missions, interval, missions::finish).start(account, date, grainOnly);
    }

    private void rollDice(long account, String date, long interval, Runnable finished) {
        new DiceTaskRunner(new DiceTaskRunner.Host() {
            @Override public boolean enabled() {
                return date.equals(currentDate()) && prefs.getBoolean(GlassSettings.KEY_AUTO_DICE, false);
            }
            @Override public long uid() {
                try { return client.loggedInUid(); }
                catch (ReflectiveOperationException | RuntimeException failure) { return 0; }
            }
            @Override public boolean claim(String key) {
                try { return store.claim(key); }
                catch (RuntimeException failure) { return false; }
            }
            @Override public void log(String state, String detail) {
                NativeTaskAutomation.this.log("每日投骰子", "", state, detail);
            }
            @Override public void later(long delay, Runnable run) { handler.postDelayed(run, delay); }
            @Override public void send(String function, TaskWire.Struct body, NativeTaskRunner.Reply reply) {
                client.send(account, "wupui", function, body,
                        (result, code) -> handler.post(() -> reply.complete(result, code)));
            }
        }, interval, finished).start(account, date);
    }

    private void monitorDice(long account, String date, long interval) {
        String key = account + "/" + date;
        if (key.equals(diceMonitor) || !diceMonitoringNeeded(key)) return;
        diceMonitor = key;
        Runnable check = new Runnable() {
            @Override public void run() {
                if (!key.equals(diceMonitor)) return;
                try {
                    if (!date.equals(currentDate()) || client.loggedInUid() != account || !diceMonitoringNeeded(key)) {
                        diceMonitor = null;
                        return;
                    }
                    if (!runningTrees.contains(DICE) && gifts.isIdle()) {
                        startTree(DICE, done -> {
                            Runnable roll = () -> {
                                if (prefs.getBoolean(GlassSettings.KEY_AUTO_DICE, false)) {
                                    rollDice(account, date, interval, done);
                                } else done.run();
                            };
                            if (shouldRecheckGrain(key)) runDiceMissions(account, date, interval, true, roll);
                            else roll.run();
                        }, () -> {
                            if (!key.equals(diceMonitor)) return;
                            if (diceMonitoringNeeded(key)) handler.postDelayed(this, DICE_CHECK_INTERVAL);
                            else diceMonitor = null;
                        });
                        return;
                    }
                } catch (ReflectiveOperationException | RuntimeException failure) {
                    log("每日投骰子", "", "未确认", "库存复核失败，本轮未投骰");
                }
                handler.postDelayed(this, DICE_CHECK_INTERVAL);
            }
        };
        handler.postDelayed(check, DICE_CHECK_INTERVAL);
    }

    private boolean diceMonitoringNeeded(String dayKey) {
        return prefs.getBoolean(GlassSettings.KEY_AUTO_DICE, false) || shouldRecheckGrain(dayKey);
    }

    private boolean shouldRecheckGrain(String dayKey) {
        return pendingGrainChecks.contains(dayKey)
                && prefs.getBoolean(GlassSettings.KEY_DICE_MISSIONS, false)
                && prefs.getBoolean(GlassSettings.KEY_AUTO_GIFT, false);
    }

    private String coinListKey(long account, String date) {
        return account + "/" + date + "/" + clock.getAsLong() / COIN_CHECK_INTERVAL;
    }

    private boolean coinMonitoringNeeded(String dayKey) {
        if (!prefs.getBoolean(GlassSettings.KEY_NATIVE_TASKS, false)) return false;
        if (!dayKey.equals(coinTaskScope)) return true;
        for (NativeTaskCatalog.Task task : coinTasks) {
            if (prefs.getBoolean(task.settingsKey(), true)) return true;
        }
        return false;
    }

    private long nextCoinCheckDelay(long account, String date, long interval) {
        if (!coinListKey(account, date).equals(coinAttemptSlot)) return interval;
        return COIN_CHECK_INTERVAL - Math.floorMod(clock.getAsLong(), COIN_CHECK_INTERVAL);
    }

    private void monitorCoins(long account, String date, long interval) {
        String key = account + "/" + date;
        try {
            if (client.loggedInUid() != account || !coinMonitoringNeeded(key)) return;
            String today = currentDate();
            if (!date.equals(today)) {
                store.selectTaskScope(account + "/" + today);
                monitorCoins(account, today, interval);
                return;
            }
            if (key.equals(coinMonitor)) return;
            if (coinCheck != null) handler.removeCallbacks(coinCheck);
            coinMonitor = key;
            coinCheck = new Runnable() {
                @Override public void run() {
                    if (this != coinCheck) return;
                    try {
                        if (client.loggedInUid() != account
                                || !coinMonitoringNeeded(key)) {
                            coinMonitor = null; coinCheck = null;
                            return;
                        }
                        if (runningTrees.contains(COINS)) {
                            handler.postDelayed(this, 60000L);
                            return;
                        }
                        String today = currentDate();
                        if (!date.equals(today)) {
                            store.selectTaskScope(account + "/" + today);
                            coinMonitor = null; coinCheck = null;
                            monitorCoins(account, today, interval);
                            return;
                        }
                        startTree(COINS, done -> runCoins(account, date, interval, done), () -> {
                            if (this == coinCheck) {
                                handler.postDelayed(this, nextCoinCheckDelay(account, date, interval));
                            }
                        });
                    } catch (ReflectiveOperationException | RuntimeException failure) {
                        coinMonitor = null; coinCheck = null;
                        log("每日赚金币", "", "未确认", "时段复核失败，本轮未继续查询");
                    }
                }
            };
            handler.postDelayed(coinCheck, nextCoinCheckDelay(account, date, interval));
        } catch (ReflectiveOperationException | RuntimeException failure) {
            log("每日赚金币", "", "未确认", "时段复核配置不可用，未启动定时查询");
        }
    }

    boolean isIdle() { return runningTrees.isEmpty(); }

    boolean grainIdle() { return !runningTrees.contains(DICE); }

    private String currentDate() {
        SimpleDateFormat format = new SimpleDateFormat("yyyy-MM-dd", Locale.ROOT);
        format.setTimeZone(TimeZone.getTimeZone("Asia/Shanghai"));
        return format.format(new Date(clock.getAsLong()));
    }

    private void performTask(long account, NativeTaskCatalog.Task task,
                             NativeTaskRunner.ActionReply reply) {
        try {
            switch (task.automationAction()) {
                case NOTIFICATION:
                    if (context == null || !client.notificationEnabled(context)) {
                        reply.complete(false, "系统通知未开启，未提交通知任务");
                        return;
                    }
                    client.send(account, "commui", "updateUserLevelTaskProgress",
                            task.progressRequest(),
                            (body, code) -> reply.complete(code == 0 && body.number(0) == 1,
                                    code == 0 && body.number(0) == 1
                                            ? "服务端已接收通知授权状态"
                                            : "服务端未接收通知任务进度"));
                    return;
                case DEEPLINK:
                    client.send(account, "commui", "updateUserLevelTaskProgress",
                            task.progressRequest(),
                            (body, code) -> reply.complete(code == 0 && body.number(0) == 1,
                                    code == 0 && body.number(0) == 1
                                            ? "服务端已接收跳转任务进度"
                                            : "服务端未接收跳转任务进度"));
                    return;
                case COOP:
                    client.send(account, "wupui", "reportCoopUserLevelTask",
                            new TaskWire.Struct().field(1, task.coopParams()),
                            (body, code) -> reply.complete(code == 0,
                                    code == 0
                                            ? "服务端已接收合作任务回流，等待进度复核"
                                            : "合作任务回流未获确认（返回代码 " + code + "），未领奖"));
                    return;
                default:
                    reply.complete(false, "该任务没有可用的静默动作");
            }
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            reply.complete(false, "原生动作不可用，未提交完成事件");
        }
    }

    private void log(String type, String title, String state, String detail) {
        try { store.append(type, title, state, detail); }
        catch (RuntimeException failure) { module.log(Log.WARN, "FuckAD", "Task center journal unavailable"); }
    }
}
