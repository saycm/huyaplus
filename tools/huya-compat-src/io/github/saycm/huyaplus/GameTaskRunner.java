package io.github.saycm.huyaplus;

import java.util.HashSet;
import java.util.Set;
import java.util.function.BooleanSupplier;

/** Runs real native trials serially; the host delivers callbacks on one thread. */
final class GameTaskRunner {
    interface Host {
        boolean active(long uid, String day);
        boolean enabled();
        boolean playable(GameTaskCatalog.Task task);
        boolean rewardAllowed(GameTaskCatalog.Task task);
        boolean hasClaim(String key);
        boolean claim(String key);
        void readSnapshot(NativeTaskRunner.Reply reply);
        void claimReward(GameTaskCatalog.Task task, NativeTaskRunner.ActionReply reply);
        /** A successful reply means the owned game Activity actually resumed. */
        void play(GameTaskCatalog.Task task, BooleanSupplier allowed, java.util.function.Consumer<GameStartResult> reply);
        /** Never closes a manual session; replies only after the owned resources are released. */
        void stopOwned(Runnable released);
        void later(long millis, Runnable run);
        void publish(GameTaskCatalog.Snapshot snapshot);
        void log(String title, String state, String detail);
    }

    private static final long REQUEST_TIMEOUT = 20000L;
    private static final long FIRST_CHECK = 90000L;
    private static final long CHECK_INTERVAL = 30000L;
    private static final long PLAY_LIMIT = 180000L;
    private final Host host;
    private final long interval;
    private final Runnable finished;
    private final Set<String> attempted = new HashSet<>();
    private final Set<String> rewards = new HashSet<>();
    private long account;
    private String day;
    private boolean started, stopped, completed, executing, owned, closing;
    private int generation, playGeneration;
    private Runnable afterClose;
    private GameTaskCatalog.Snapshot snapshot;
    private GameTaskCatalog.Task current;

    GameTaskRunner(Host host, long interval, Runnable finished) {
        if (interval < 5000 || interval > 600000) throw new IllegalArgumentException("Invalid task interval");
        this.host = host; this.interval = interval; this.finished = finished;
    }

    void start(long uid, String date) {
        if (started) return;
        started = true; account = uid; day = date;
        executing = host.enabled();
        if (!active()) return;
        watch();
        read(() -> {
            if (!executing) {
                host.log("小游戏任务", "审计", "已读取服务端任务；自动开关关闭，未启动或领取");
                finish();
            } else next();
        });
    }

    void cancel() { stop("本轮已取消，停止所属后台游戏"); }

    private boolean active() {
        if (stopped) return false;
        try {
            if (account > 0 && host.active(account, day) && (!executing || host.enabled())) return true;
        } catch (RuntimeException failure) {
            stop("账号或配置不可用，本轮停止");
            return false;
        }
        stop("账号、日期或开关发生变化，本轮停止");
        return false;
    }

    private void watch() {
        host.later(1000L, () -> { if (active()) watch(); });
    }

    private void read(Runnable next) {
        if (!active()) return;
        int token = ++generation;
        host.later(REQUEST_TIMEOUT, () -> {
            if (!stopped && token == generation) stop("服务端任务查询超时，未确认结果");
        });
        try {
            host.readSnapshot((body, code) -> {
                if (token != generation || !active()) return;
                ++generation;
                if (code != 0) { stop("服务端任务查询返回异常或认证校验，本轮停止"); return; }
                try {
                    snapshot = GameTaskCatalog.read(body);
                    host.publish(snapshot);
                    next.run();
                } catch (RuntimeException failure) {
                    stop("服务端任务结构不匹配，本轮停止");
                }
            });
        } catch (RuntimeException failure) { stop("任务查询接口不可用，本轮停止"); }
    }

    private void next() {
        if (!active()) return;
        for (GameTaskCatalog.Task task : snapshot.tasks) {
            if (task.isTrial() && task.claimable() && host.rewardAllowed(task) && !rewards.contains(task.key())) {
                reward(task);
                return;
            }
        }
        GameTaskCatalog.Task cumulative = snapshot.cumulative;
        if (targetReached()) {
            if (cumulative.claimable() && host.rewardAllowed(cumulative) && !rewards.contains(cumulative.key())) {
                reward(cumulative);
            } else finish();
            return;
        }
        Set<String> done = new HashSet<>();
        for (GameTaskCatalog.Task task : snapshot.tasks) {
            if (task.isTrial() && (task.complete() || task.received != 0)) done.add(task.gameId);
        }
        for (GameTaskCatalog.Task task : snapshot.tasks) {
            if (!task.isTrial() || task.gameId.isEmpty() || task.complete() || task.received != 0
                    || done.contains(task.gameId) || attempted.contains(task.gameId) || !host.playable(task)) continue;
            attempted.add(task.gameId);
            if (host.hasClaim("game-attempt/" + account + "/" + day + "/" + task.gameId)) {
                host.log(task.title, "跳过", "本账号今日已尝试该游戏，不重复打开");
                continue;
            }
            play(task);
            return;
        }
        host.log("小游戏任务", "候选不足", cumulative == null
                ? "可用内置游戏已检查完；服务端未返回累计目标，未推定完成"
                : "可用内置游戏已检查完；服务端累计进度 " + cumulative.progress + "/" + cumulative.target
                        + "，未推定达标或领取累计奖励");
        finish();
    }

    private void play(GameTaskCatalog.Task task) {
        if (!active()) return;
        current = task; owned = true;
        int play = ++playGeneration;
        int token = ++generation;
        BooleanSupplier allowed = () -> !stopped && owned && !closing && play == playGeneration && active();
        host.log(task.title, "启动", "等待真实内置游戏 Activity 恢复，不以启动请求计为完成");
        host.later(REQUEST_TIMEOUT, () -> {
            if (!stopped && token == generation) {
                host.log(task.title, "未确认", "真实游戏启动超时，释放后检查下一款");
                closeTrial();
            }
        });
        try {
            host.play(task, allowed, result -> {
                if (token != generation || !active()) return;
                ++generation;
                if (result != GameStartResult.READY) {
                    host.log(task.title, "未执行", result.detail);
                    if (result.stopQueue) stop(result.detail);
                    else closeTrial();
                    return;
                }
                boolean recorded;
                try { recorded = host.claim("game-attempt/" + account + "/" + day + "/" + task.gameId); }
                catch (RuntimeException failure) { recorded = false; }
                if (!recorded) {
                    stop("真实游戏已恢复，但尝试记录写入失败，释放所属会话后停止本轮");
                    return;
                }
                host.log(task.title, "运行", "真实游戏已恢复，90 秒后复核服务端进度");
                host.later(FIRST_CHECK, () -> { if (allowed.getAsBoolean()) checkTrial(play); });
                host.later(PLAY_LIMIT, () -> {
                    if (allowed.getAsBoolean()) {
                        host.log(task.title, "复核", "已达单款运行上限，释放后查询最终服务端状态");
                        closeTrial();
                    }
                });
            });
        } catch (RuntimeException failure) {
            host.log(task.title, "未执行", "游戏启动接口不可用，释放后检查下一款");
            closeTrial();
        }
    }

    private void checkTrial(int play) {
        if (!active() || play != playGeneration || closing) return;
        read(() -> {
            boolean done = targetReached();
            for (GameTaskCatalog.Task task : snapshot.tasks) {
                if (task.isTrial() && task.gameId.equals(current.gameId)
                        && (task.complete() || task.received != 0)) done = true;
            }
            if (done) closeTrial();
            else host.later(CHECK_INTERVAL, () -> checkTrial(play));
        });
    }

    private boolean targetReached() {
        GameTaskCatalog.Task task = snapshot.cumulative;
        return task != null && task.isCumulative() && (task.received != 0
                || task.target > 0 && task.progress >= task.target);
    }

    private void closeTrial() {
        ++generation; ++playGeneration;
        closeThen(() -> host.later(interval, () -> read(this::next)));
    }

    private void closeThen(Runnable next) {
        afterClose = next;
        if (closing) return;
        if (!owned) { afterClose = null; next.run(); return; }
        closing = true;
        try {
            host.stopOwned(() -> {
                if (!closing) return;
                closing = false; owned = false; current = null;
                Runnable released = afterClose;
                afterClose = null;
                released.run();
            });
        } catch (RuntimeException failure) {
            stopped = true; ++generation; ++playGeneration;
            host.log("小游戏任务", "未确认", "后台游戏释放接口异常，不再启动其他游戏");
            complete();
        }
    }

    private void reward(GameTaskCatalog.Task task) {
        rewards.add(task.key());
        host.later(interval, () -> {
            if (!active()) return;
            if (!host.rewardAllowed(task)) { next(); return; }
            if (!host.claim("game-reward/" + account + "/" + day + "/" + task.id)) {
                host.log(task.title, "未确认", "今日已有领取提交记录，未重复提交");
                next();
                return;
            }
            int token = ++generation;
            host.later(REQUEST_TIMEOUT, () -> {
                if (!stopped && token == generation) stop("领奖请求超时，未确认到账且不重复提交");
            });
            try {
                host.claimReward(task, (accepted, detail) -> {
                    if (token != generation || !active()) return;
                    ++generation;
                    if (!accepted) { stop("领奖返回异常或认证校验，未确认到账且不重复提交"); return; }
                    host.later(interval, () -> read(() -> {
                        GameTaskCatalog.Task fresh = snapshot.cumulative != null
                                && snapshot.cumulative.key().equals(task.key()) ? snapshot.cumulative : null;
                        for (GameTaskCatalog.Task value : snapshot.tasks) {
                            if (value.key().equals(task.key())) fresh = value;
                        }
                        boolean confirmed = fresh != null && fresh.received != 0;
                        host.log(task.title, confirmed ? "成功" : "未确认", confirmed
                                ? "重新查询确认服务端已标记领取" : "重新查询尚未确认领取，不重复提交");
                        next();
                    }));
                });
            } catch (RuntimeException failure) { stop("领奖接口不可用，未确认到账且不重复提交"); }
        });
    }

    private void finish() {
        stopped = true; ++generation; ++playGeneration;
        host.log("小游戏任务", "结束", "本轮已结束，完成和领取情况以服务端记录为准");
        closeThen(this::complete);
    }

    private void stop(String reason) {
        if (stopped) return;
        stopped = true; ++generation; ++playGeneration;
        host.log("小游戏任务", "停止", reason);
        closeThen(this::complete);
    }

    private void complete() {
        if (completed) return;
        completed = true;
        finished.run();
    }
}
