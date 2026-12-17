package io.github.saycm.huyaplus;

/** Each stage needs progress confirmation before the next normal click is issued. */
final class FreeGiftClickRunner {
    interface Reply { void complete(String result); }
    interface Host {
        boolean active();
        void later(long delay, Runnable run);
        void check(int stage, Reply reply);
        void click(int stage, Reply reply);
        void log(String state, String detail);
        void finished();
    }
    private final Host host;
    private boolean started, stopped, waiting, submitted;
    private int stage, attempts, request, clicks;
    private String lastReason = "";

    FreeGiftClickRunner(Host host) { this.host = host; }

    void start() {
        if (started) return;
        started = true;
        step();
    }

    void cancel() { stop("停止", "页面已离开，停止本轮点击"); }

    private void step() {
        if (stopped) return;
        if (!host.active()) { stop("停止", "开关已关闭或任务页面已离开"); return; }
        if (stage == 4) {
            stop("结束", "四个阶段已确认完成，本轮实际点击 " + clicks + " 次；奖励以虎牙到账记录为准");
            return;
        }
        if (++attempts > 30) {
            stop("结果未确认", "第 " + (stage + 1) + (submitted ? " 阶段进度未确认，不重复点击或进入下一阶段"
                    : " 个按钮未就绪，结束本轮"));
            return;
        }
        dispatch(false);
    }

    private void dispatch(boolean clicking) {
        int id = ++request;
        waiting = true;
        host.later(5000, () -> {
            if (!stopped && waiting && request == id) stop("结果未确认", "阶段操作回执超时，未继续点击");
        });
        try {
            Reply reply = result -> {
                try {
                    if (stopped || !waiting || request != id) return;
                    waiting = false;
                    if (!host.active()) { stop("停止", "回执到达时任务已关闭或页面离开"); return; }
                    if (clicking && "clicked".equals(result)) {
                        clicks++;
                        submitted = true;
                        host.log("已点击", "第 " + (stage + 1) + " 个；尚未确认奖励到账");
                        attempts = 0;
                        lastReason = "";
                        host.log("等待", "15 秒后复核当前阶段，确认完成后再点击下一阶段");
                        host.later(15000, this::step);
                    } else if ("done".equals(result)) {
                        host.log("已完成", "页面确认第 " + (stage + 1) + " 阶段完成");
                        stage++;
                        submitted = false;
                        attempts = 0;
                        lastReason = "";
                        host.later(0, this::step);
                    } else if (!clicking && "ready".equals(result) && !submitted) {
                        dispatch(true);
                    } else if ("wait".equals(result) || !clicking && "ready".equals(result)
                            || result != null && result.startsWith("wait:")) {
                        if (result != null && result.startsWith("wait:") && !result.equals(lastReason)) {
                            lastReason = result;
                            host.log("诊断", result.substring(5));
                        }
                        host.later(1000, this::step);
                    } else {
                        stop("未执行", "页面不可见、已离开或按钮结构未匹配");
                    }
                } catch (RuntimeException failure) {
                    stop("结果未确认", "阶段回执处理或记录失败，未继续点击");
                }
            };
            if (clicking) host.click(stage, reply);
            else host.check(stage, reply);
        } catch (RuntimeException failure) {
            stop("结果未确认", "阶段操作接口不可用，未继续点击");
        }
    }

    private void stop(String state, String detail) {
        if (stopped) return;
        stopped = true;
        waiting = false;
        try {
            host.log(state, detail);
        } catch (RuntimeException unavailable) {
            // Cleanup must still run when the journal is unavailable.
        } finally {
            host.finished();
        }
    }
}
