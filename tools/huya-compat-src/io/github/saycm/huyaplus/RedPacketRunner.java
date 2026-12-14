package io.github.saycm.huyaplus;

import java.util.HashSet;
import java.util.Set;
import java.util.function.BooleanSupplier;

/** Shares the existing native award path; only a fresh server directory confirms receipt. */
final class RedPacketRunner {
    interface Host {
        boolean active();
        void read(NativeTaskRunner.Reply reply);
        void claim(RedPacketCatalog.Snapshot snapshot, RedPacketCatalog.Packet packet,
                  BooleanSupplier allowed, NativeTaskRunner.ActionReply reply);
        void later(long delay, Runnable run);
        void log(String state, String detail);
    }

    private final Host host;
    private final Runnable finished;
    private final long interval;
    private final Set<Integer> attempted = new HashSet<>();
    private int generation;
    private boolean started, stopped;
    private RedPacketCatalog.Snapshot before;
    private RedPacketCatalog.Packet current;
    private int checks;

    RedPacketRunner(Host host, long interval, Runnable finished) {
        this.host = host;
        this.interval = Math.max(10000L, interval);
        this.finished = finished;
    }

    void start() {
        if (started) return;
        started = true;
        if (!active()) return;
        watch();
        read(snapshot -> next(snapshot));
    }

    void cancel() { stop("停止", "后台红包任务已取消"); }

    private boolean active() {
        if (stopped) return false;
        try { if (host.active()) return true; }
        catch (RuntimeException ignored) { }
        stop("停止", "账号、日期或开关已变化，未继续领取");
        return false;
    }

    private void watch() {
        host.later(1000L, () -> { if (active()) watch(); });
    }

    private void read(java.util.function.Consumer<RedPacketCatalog.Snapshot> result) {
        if (!active()) return;
        int token = ++generation;
        host.later(20000L, () -> {
            if (!stopped && token == generation) stop("待确认", "红包目录查询超时，未重复请求");
        });
        try {
            host.read((body, code) -> {
                if (token != generation || !active()) return;
                ++generation;
                if (code != 0) { stop("失败", "红包目录请求失败：" + TaskWire.requestFailure(code)); return; }
                try { result.accept(RedPacketCatalog.read(body)); }
                catch (RuntimeException failure) { stop("失败", "红包目录结构不匹配，未继续领取"); }
            });
        } catch (RuntimeException failure) { stop("失败", "红包目录接口不可用"); }
    }

    private void next(RedPacketCatalog.Snapshot snapshot) {
        if (!active()) return;
        before = snapshot;
        current = snapshot.next();
        if (current == null) { stop("完成", "当前没有可领取的广告红包"); return; }
        if (!attempted.add(current.no)) { stop("待确认", "红包状态未推进，未重复启动广告"); return; }
        host.log("运行", "第 " + current.no + " 个红包，跳过视频并请求原生领奖");
        int token = ++generation;
        host.later(180000L, () -> {
            if (!stopped && token == generation) stop("待确认", "红包领奖回执超时，未确认奖励到账");
        });
        try {
            host.claim(before, current, this::active, (accepted, detail) -> {
                if (token != generation || !active()) return;
                ++generation;
                if (!accepted) { stop("待确认", detail); return; }
                // The native receipt is a reason to re-query, never proof of packet completion.
                host.log("检查", "收到原生广告回执，正在复核红包领取状态");
                checks = 0;
                host.later(2000L, this::verify);
            });
        } catch (RuntimeException failure) { stop("失败", "原生红包领奖入口不可用"); }
    }

    private void verify() {
        read(snapshot -> {
            if (!before.key.equals(snapshot.key) || before.total != snapshot.total) {
                stop("待确认", "红包批次已变化，未继续领取"); return;
            }
            RedPacketCatalog.Packet match = null;
            for (RedPacketCatalog.Packet packet : snapshot.packets) if (packet.no == current.no) match = packet;
            if (match != null && match.status == 1 && snapshot.received > before.received) {
                host.log("成功", "第 " + current.no + " 个红包已由服务端确认领取");
                host.log("等待", "等待 " + interval / 1000 + " 秒后处理下一包");
                host.later(interval, () -> read(this::next));
            } else if (++checks < 5) host.later(2000L, this::verify);
            else stop("待确认", "广告回执后红包未显示已领取，停止且不重复提交");
        });
    }

    private void stop(String state, String detail) {
        if (stopped) return;
        stopped = true;
        ++generation;
        host.log(state, detail);
        finished.run();
    }
}
