package io.github.saycm.huyaplus;

import android.content.SharedPreferences;
import android.os.Handler;
import android.os.Looper;

import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.Set;
import java.util.UUID;
import java.util.function.BooleanSupplier;

/** Ad red packets use the same server-issued task and native award manager as dice rewards. */
final class RedPacketAutomation {
    private static final Set<String> runs = new HashSet<>();

    static void run(long account, String date, long interval, HuyaTaskClient client,
                    SharedPreferences prefs, LocalTaskStore store, BooleanSupplier allowed, Runnable finished) {
        String scope = account + "/" + date;
        if (prefs == null || !prefs.getBoolean(GlassSettings.KEY_AUTO_RED_PACKETS, false)
                || !runs.add(scope)) { finished.run(); return; }
        Handler main = new Handler(Looper.getMainLooper());
        new RedPacketRunner(new RedPacketRunner.Host() {
            @Override public boolean active() {
                try { return allowed.getAsBoolean() && client.loggedInUid() == account
                        && prefs.getBoolean(GlassSettings.KEY_AUTO_RED_PACKETS, false); }
                catch (ReflectiveOperationException | RuntimeException failure) { return false; }
            }
            @Override public void read(NativeTaskRunner.Reply reply) {
                client.send(account, "wupui", "getLiveBoxUserGrowthPage", new TaskWire.Struct()
                        .field(1, 11).field(2, 0L).field(3, "").field(4, new LinkedHashMap<>()),
                        (body, code) -> main.post(() -> reply.complete(body, code)));
            }
            @Override public void claim(RedPacketCatalog.Snapshot snapshot, RedPacketCatalog.Packet packet,
                                        BooleanSupplier enabled, NativeTaskRunner.ActionReply reply) {
                if (!enabled.getAsBoolean()) { reply.complete(false, "任务已取消，未请求红包奖励"); return; }
                String claimKey = "ad-red-packet-v2/" + scope + "/" + snapshot.key + "/" + packet.no;
                if (!store.claim(claimKey)) {
                    reply.complete(false, "本红包已有提交记录且结果未确认，未重复请求"); return;
                }
                String action = "https://m.huya.com/?hyaction=lotteryad&businessid=13&rewardappid=12"
                        + "&rewardclickcheck=1&rewardpaneltype=4&rewardreqtype=2&rewardednotify=1"
                        + "&commonpanelreq=1&commonpanelsource=1&rewarduniqid=red-envelope&rewardreqid="
                        + UUID.randomUUID();
                client.claimDiceVideo(account, action, enabled,
                        (accepted, detail) -> main.post(() -> {
                            if (!accepted && detail != null && detail.startsWith("未提交：")) {
                                try { store.release(claimKey); }
                                catch (RuntimeException ignored) { }
                            }
                            reply.complete(accepted, accepted
                                    ? "收到原生领奖回执，等待红包目录复核" : detail);
                        }),
                        0L, Runnable::run);
            }
            @Override public void later(long delay, Runnable run) { main.postDelayed(run, delay); }
            @Override public void log(String state, String detail) {
                try { store.append("广告红包", "", state, detail); }
                catch (RuntimeException ignored) { }
            }
        }, interval, finished).start();
    }
}
