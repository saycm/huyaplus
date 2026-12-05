package io.github.saycm.huyaplus;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.TimeZone;

/** Claim one freshly eligible video box, once, and verify its server state. */
final class VideoCoinFirstClaim {
    interface Reply { void complete(TaskWire.Struct body, int code); }
    interface Host {
        boolean enabled();
        long uid();
        long now();
        boolean claim(String key);
        void later(long millis, Runnable run);
        void log(String state, String detail);
        void send(String function, TaskWire.Struct request, Reply reply);
        default boolean validPage(VideoCoinCatalog.Snapshot snapshot) { return true; }
        void finished();
    }
    private final Host host;
    private final long account, deadline;
    private final String day, firstId, action;
    private boolean started, stopped, waiting, sent, confirmed;
    private int requestId, receiptCoins;
    VideoCoinFirstClaim(Host host, long account, String day, String firstId, String action) {
        this.host = host; this.account = account; this.day = day;
        this.firstId = firstId; this.action = action; deadline = host.now() + 180000;
    }
    boolean confirmed() { return confirmed; }
    void start() {
        if (started) return;
        started = true;
        if (firstId == null || firstId.isEmpty() || action == null || action.isEmpty()) {
            stop("未执行", "缺少先前验证的宝箱目录"); return;
        }
        query(false);
    }
    private boolean active() {
        if (stopped) return false;
        SimpleDateFormat format = new SimpleDateFormat("yyyy-MM-dd", Locale.ROOT);
        format.setTimeZone(TimeZone.getTimeZone("Asia/Shanghai"));
        if (!host.enabled() || account <= 0 || host.uid() != account || host.now() >= deadline
                || !day.equals(format.format(new Date(host.now())))) {
            stop("停止", "实验已关闭、超时、账号或日期改变，未继续操作"); return false;
        }
        return true;
    }
    private void query(boolean afterClaim) {
        send("getLiveBoxUserGrowthPage", new TaskWire.Struct().field(1, 11).field(2, 0)
                .field(3, "").field(4, new LinkedHashMap<>()), null, (body, code) -> {
            if (code != 0) { stop("结果未确认", "目录查询失败，未继续提交"); return; }
            VideoCoinCatalog.Snapshot snapshot = VideoCoinCatalog.readPage(body);
            if (snapshot == null || snapshot.uiType != 1 || snapshot.boxes.isEmpty() || snapshot.autoReceive != 0
                    || !action.equals(snapshot.action) || !host.validPage(snapshot)) {
                stop("结果未确认", "目录缺失、模式或入口改变，未继续提交"); return;
            }
            VideoCoinCatalog.Box box = null;
            for (VideoCoinCatalog.Box candidate : snapshot.boxes) {
                if (firstId.equals(candidate.id)) box = candidate;
            }
            if (box == null || box.status < 0 || box.status > 2) {
                stop("结果未确认", "宝箱编号或状态不匹配，未继续提交"); return;
            }
            if (afterClaim) {
                confirmed = box.status == 2;
                stop(box.status == 2 ? "已复核" : "结果未确认", box.status == 2
                        ? "服务端宝箱已领取；奖励回执金币=" + receiptCoins + "；未独立核对账户余额"
                        : "领取已提交，但新查询未确认已领，不重试"); return;
            }
            if (box.status != 1) {
                confirmed = box.status == 2;
                stop("未执行", box.status == 2 ? "宝箱已领取" : "宝箱尚未达标"); return;
            }
            host.log("可领取", "最新目录确认宝箱可领，只提交此档");
            send("receiveGoldCoinWatchVideoReward", new TaskWire.Struct().field(1, 1)
                    .field(3, firstId).field(4, firstId),
                    "video-first/" + account + "/" + day + "/" + firstId, (receipt, rc) -> {
                if (rc != 0 || receipt == null || !(receipt.get(1) instanceof TaskWire.Struct)
                        || receipt.containsKey(0) && !(receipt.get(0) instanceof String)) {
                    stop("结果未确认", "领取回执失败或结构异常，保留提交记录且不重试"); return;
                }
                Object coins = ((TaskWire.Struct) receipt.get(1)).get(0);
                if (!(coins instanceof Byte || coins instanceof Short || coins instanceof Integer || coins instanceof Long)
                        || ((Number) coins).longValue() <= 0 || ((Number) coins).longValue() > Integer.MAX_VALUE) {
                    stop("结果未确认", "领取金币字段异常，保留提交记录且不重试"); return;
                }
                receiptCoins = ((Number) coins).intValue();
                host.log("收到回执", "奖励金币=" + receiptCoins + "，等待重新查询宝箱");
                query(true);
            });
        });
    }
    private void send(String function, TaskWire.Struct body, String key, Reply reply) {
        if (!active()) return;
        host.later(sent ? 30000 : 0, () -> {
            if (!active()) return;
            if (key != null && !host.claim(key)) {
                stop("结果未确认", "宝箱已提交过，不重复领取"); return;
            }
            int id = ++requestId;
            sent = true; waiting = true;
            host.later(20000, () -> {
                if (active() && waiting && id == requestId) stop("结果未确认", "请求超时，不重试");
            });
            try {
                host.send(function, body, (response, code) -> {
                    if (!active() || !waiting || id != requestId) return;
                    waiting = false;
                    try { reply.complete(response, code); }
                    catch (RuntimeException failure) { stop("结果未确认", "响应结构异常，未继续操作"); }
                });
            } catch (RuntimeException failure) { stop("结果未确认", "接口异常，不重试"); }
        });
    }
    private void stop(String state, String detail) {
        if (stopped) return;
        stopped = true; waiting = false;
        host.log(state, detail); host.finished();
    }
}
