package io.github.saycm.huyaplus;

import java.util.function.Consumer;

/** The daily earned-coins milestone has its own query and server-owned ready status. */
final class CumulativeGoldRunner {
    private static final String TITLE = NativeTaskCatalog.CUMULATIVE_GOLD;
    private final NativeTaskRunner.Host host;
    private final NativeTaskCatalog.Task expected;
    private final long interval, account;
    private final String day;
    private final Consumer<NativeTaskCatalog.Task> published;
    private final Runnable finished;
    private boolean stopped, waiting, confirmed;
    private int requestId;

    CumulativeGoldRunner(NativeTaskRunner.Host host, long interval, NativeTaskCatalog.Task task,
                         long account, String day, Consumer<NativeTaskCatalog.Task> published, Runnable finished) {
        this.host = host; this.interval = interval; this.expected = task;
        this.account = account; this.day = day; this.published = published; this.finished = finished;
    }

    void start() { read(false); }
    void cancel() { stop("停止", "累计奖励检查已取消"); }
    boolean confirmed() { return confirmed; }

    private boolean active() {
        if (stopped) return false;
        try {
            if (host.enabled() && host.uid() == account && host.taskEnabled(expected)) return true;
        } catch (RuntimeException failure) {
            stop("停止", "读取配置失败，停止累计奖励检查");
            return false;
        }
        stop("停止", "开关关闭、账号或日期变化，停止累计奖励检查");
        return false;
    }

    private void read(boolean afterClaim) {
        send("wupui", "getGoldCoinCumulativeTask", new TaskWire.Struct(), null, (body, code) -> {
            if (code != 0) { stop("结果未确认", "累计金币查询失败：" + TaskWire.requestFailure(code)); return; }
            NativeTaskCatalog.Task current = NativeTaskCatalog.cumulative(body);
            if (current.id != expected.id || current.target != expected.target) {
                stop("结果未确认", "累计任务编号或目标发生变化，等待重新读取任务清单"); return;
            }
            published.accept(current);
            if (current.received != 0) {
                confirmed = true;
                stop(afterClaim ? "成功" : "已领取", afterClaim
                        ? "服务端回执及新查询确认累计奖励已领取，奖励 " + body.number(2) + " 金币"
                        : "服务端已标记累计奖励领取，不重复提交");
            } else if (afterClaim) {
                stop("结果未确认", "领奖已提交，但新查询未确认已领取，未重复提交");
            } else if (current.canComplete == 1) {
                if (current.progress < current.target) {
                    stop("结果未确认", "累计进度与可领取状态不一致，未提交领奖"); return;
                }
                String key = "cumulative-gold/" + account + "/" + day + "/" + current.id + "/" + current.target;
                send("commui", "receiveUserLevelTaskPrize", current.request(), key, (receipt, rc) -> {
                    if (rc != 0 || receipt.number(0) != 1 || receipt.number(3) != 0) {
                        stop("结果未确认", "累计奖励未获成功回执，保留提交记录且不重复领取"); return;
                    }
                    host.log(TITLE, "已提交", "累计奖励请求已获回执，重新查询领取状态");
                    read(true);
                });
            } else {
                long delay = Math.max(30000L, interval);
                host.log(TITLE, "等待", "今日已赚 " + current.progress + "/" + current.target
                        + " 金币，" + delay / 1000 + " 秒后复查达标状态");
                host.later(delay, () -> { if (active()) read(false); });
            }
        });
    }

    private void send(String servant, String function, TaskWire.Struct body, String claimKey,
                      NativeTaskRunner.Reply reply) {
        if (!active()) return;
        host.later(interval, () -> {
            if (!active()) return;
            if (claimKey != null && !host.claim(claimKey)) {
                stop("结果未确认", "本档累计奖励已有提交记录，未重复领取"); return;
            }
            int id = ++requestId;
            waiting = true;
            host.later(20000L, () -> {
                if (active() && waiting && id == requestId)
                    stop("结果未确认", "累计奖励请求超时，未重复提交");
            });
            try {
                host.send(servant, function, body, (result, code) -> {
                    if (!active() || !waiting || id != requestId) return;
                    waiting = false;
                    try { reply.complete(result, code); }
                    catch (RuntimeException failure) { stop("结果未确认", "累计奖励状态无法复核，未继续提交"); }
                });
            } catch (RuntimeException failure) { stop("结果未确认", "累计奖励接口不可用，未重复提交"); }
        });
    }

    private void stop(String state, String detail) {
        if (stopped) return;
        stopped = true; waiting = false; ++requestId;
        host.log(TITLE, state, detail);
        finished.run();
    }
}
