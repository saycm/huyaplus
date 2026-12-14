package io.github.saycm.huyaplus;

import java.util.LinkedHashMap;

/** Complete the current video-coin catalog using real hidden playback and checked receipts. */
final class VideoCoinTaskRunner {
    interface StartReply { void complete(boolean started); }
    interface Host {
        boolean active();
        long uid();
        long now();
        boolean validRoute(String action);
        boolean claim(String key);
        void later(long delay, Runnable run);
        void log(String state, String detail);
        void send(String function, TaskWire.Struct body, VideoCoinFirstClaim.Reply reply);
        void startVideo(String action, StartReply reply);
        void stopVideo(Runnable released);
        void finished();
    }
    private static final long LIMIT = 8 * 60 * 60 * 1000L;
    private final Host host;
    private final long account;
    private final String day;
    private VideoCoinCatalog.Snapshot baseline;
    private VideoCoinFirstClaim claimRunner;
    private boolean started, stopping, stopped, video, closingVideo, starting, waiting;
    private int requestId, phase, closeSequence;
    private long deadline, lastReply = Long.MIN_VALUE, lastSent = Long.MIN_VALUE;
    VideoCoinTaskRunner(Host host, long account, String day) {
        this.host = host; this.account = account; this.day = day;
    }
    void start() {
        if (started) return;
        started = true;
        deadline = host.now() + LIMIT;
        host.later(LIMIT, () -> finish("停止", "已达八小时上限，停止后台视频任务"));
        pollActive();
        read();
    }
    void cancel() { finish("停止", "后台视频任务已取消"); }
    void videoStopped() {
        if (video && !closingVideo && !stopping && !stopped)
            finish("停止", "后台视频窗口提前关闭，未继续领奖");
    }
    private boolean active() {
        if (stopping || stopped) return false;
        if (host.now() >= deadline) {
            finish("停止", "已达八小时上限，停止后台视频任务"); return false;
        }
        if (!host.active() || account <= 0 || host.uid() != account) {
            finish("停止", "开关关闭、账号或日期变化，停止后台视频任务"); return false;
        }
        return true;
    }
    private void pollActive() {
        if (!active()) return;
        host.later(1000, this::pollActive);
    }
    private void laterRead(long minimum) {
        int generation = phase;
        long sentPacing = lastSent == Long.MIN_VALUE ? 0 : Math.max(0, 30000 - (host.now() - lastSent));
        long replyPacing = lastReply == Long.MIN_VALUE ? 0 : Math.max(0, 30000 - (host.now() - lastReply));
        long pacing = Math.max(sentPacing, replyPacing);
        host.later(Math.max(minimum, pacing), () -> {
            if (generation == phase && active() && !closingVideo && claimRunner == null) read();
        });
    }
    private boolean validPage(VideoCoinCatalog.Snapshot current) {
        if (current == null || current.uiType != 1 || current.autoReceive != 0
                || current.boxes.isEmpty() || !host.validRoute(current.action)) return false;
        for (VideoCoinCatalog.Box box : current.boxes) {
            if (box.id.isEmpty() || box.status < 0 || box.status > 2) return false;
        }
        if (baseline == null) return true;
        if (!baseline.action.equals(current.action) || baseline.boxes.size() != current.boxes.size()) return false;
        for (int i = 0; i < baseline.boxes.size(); i++) {
            if (!baseline.boxes.get(i).id.equals(current.boxes.get(i).id)) return false;
        }
        return true;
    }
    private void read() {
        if (!active() || waiting || closingVideo || claimRunner != null) return;
        int id = ++requestId;
        waiting = true;
        host.later(20000, () -> {
            if (active() && waiting && requestId == id) finish("结果未确认", "视频目录查询超时，未重复请求");
        });
        try {
            lastSent = host.now();
            host.send("getLiveBoxUserGrowthPage", new TaskWire.Struct().field(1, 11).field(2, 0)
                    .field(3, "").field(4, new LinkedHashMap<>()), (body, code) -> {
                if (!active() || !waiting || requestId != id) return;
                waiting = false;
                lastReply = host.now();
                try {
                    if (code != 0) { finish("结果未确认", "视频目录查询失败：" + TaskWire.requestFailure(code)); return; }
                    VideoCoinCatalog.Snapshot current = VideoCoinCatalog.readPage(body);
                    if (!validPage(current)) {
                        finish("结果未确认", "视频目录、宝箱编号或状态不匹配，未继续操作"); return;
                    }
                    if (baseline == null) baseline = current;
                    VideoCoinCatalog.Box ready = null;
                    boolean unfinished = false;
                    for (VideoCoinCatalog.Box box : current.boxes) {
                        if (box.status != 2) unfinished = true;
                        if (ready == null && box.status == 1) ready = box;
                    }
                    if (!unfinished) { finish("全部完成", "最新服务端目录确认全部 " + current.boxes.size() + " 档已领取"); return; }
                    if (ready != null) {
                        String target = ready.id;
                        host.log("已达标", "第 " + (current.boxes.indexOf(ready) + 1) + " / " + current.boxes.size()
                                + " 档可领取，关闭后台窗口后复核领奖");
                        closeVideo(() -> {
                            int generation = phase;
                            host.later(30000, () -> { if (generation == phase && active()) claim(target); });
                        });
                    } else if (!video) startVideo(current.action);
                    else {
                        host.log("计时中", "服务端仍有未达标宝箱，三十秒后复查");
                        laterRead(30000);
                    }
                } catch (RuntimeException failure) {
                    finish("结果未确认", "视频目录或启动接口异常，未继续操作");
                }
            });
        } catch (RuntimeException failure) { finish("结果未确认", "视频目录接口异常，未继续操作"); }
    }
    private void startVideo(String action) {
        video = true; starting = true;
        int generation = ++phase;
        host.log("开始", "在隐藏窗口真实播放视频并计时，持续处理剩余宝箱");
        host.later(20000, () -> {
            if (generation == phase && active() && starting) finish("未执行", "后台视频启动超时，未继续领奖");
        });
        host.startVideo(action, ok -> {
            if (generation != phase || !active() || !starting) return;
            starting = false;
            if (!ok) { finish("未执行", "后台视频启动失败，未切到主屏播放"); return; }
            host.log("计时中", "已确认原生视频页在副屏恢复，等待服务端达标");
            host.later(240000, () -> {
                if (generation != phase || !active() || !video || closingVideo || claimRunner != null) return;
                host.log("更新窗口", "主动释放后台窗口后继续，保留服务端累计进度");
                closeVideo(() -> laterRead(0));
            });
            laterRead(30000);
        });
    }
    private void claim(String target) {
        if (!active() || claimRunner != null) return;
        claimRunner = new VideoCoinFirstClaim(new VideoCoinFirstClaim.Host() {
            public boolean enabled() { return active(); }
            public long uid() { return host.uid(); }
            public long now() { return host.now(); }
            public boolean claim(String key) { return host.claim(key); }
            public boolean validPage(VideoCoinCatalog.Snapshot page) { return VideoCoinTaskRunner.this.validPage(page); }
            public void later(long delay, Runnable run) { host.later(delay, run); }
            public void log(String state, String detail) { if (!stopping && !stopped) host.log(state, detail); }
            public void send(String function, TaskWire.Struct body, VideoCoinFirstClaim.Reply reply) {
                lastSent = host.now();
                host.send(function, body, reply);
            }
            public void finished() {
                boolean confirmed = claimRunner.confirmed();
                claimRunner = null;
                lastReply = host.now();
                if (!active()) return;
                if (!confirmed) { finish("结果未确认", "宝箱领取未获服务端确认，停止本轮且不重复提交"); return; }
                laterRead(30000);
            }
        }, account, day, target, baseline.action);
        claimRunner.start();
    }
    private void closeVideo(Runnable released) {
        if (!video) { released.run(); return; }
        if (closingVideo) return;
        closingVideo = true; starting = false; waiting = false;
        ++phase; ++requestId;
        int closing = ++closeSequence;
        host.stopVideo(() -> {
            if (!closingVideo || closing != closeSequence) return;
            video = false; closingVideo = false;
            if (stopping) complete();
            else if (!stopped) released.run();
        });
    }
    private void finish(String state, String detail) {
        if (stopping || stopped) return;
        stopping = true; starting = false; waiting = false;
        ++phase; ++requestId;
        host.log(state, detail);
        if (closingVideo) return;
        closeVideo(this::complete);
    }
    private void complete() {
        if (stopped) return;
        stopped = true;
        host.finished();
    }
}
