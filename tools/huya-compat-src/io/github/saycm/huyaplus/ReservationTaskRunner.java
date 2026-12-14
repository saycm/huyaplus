package io.github.saycm.huyaplus;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TimeZone;
import java.util.UUID;

/** Base reservation only: fresh server state selects the legacy or current protocol. */
final class ReservationTaskRunner {
    private final NativeTaskRunner.Host host;
    private final long interval, account;
    private final NativeTaskCatalog.Task task;
    private final String day;
    private final Runnable finished;
    private boolean started, stopped, sent, waiting, awarded, reserved, signed;
    private int requestId;

    ReservationTaskRunner(NativeTaskRunner.Host host, long interval,
                          NativeTaskCatalog.Task task, long uid, String day, Runnable finished) {
        if (interval < 5000 || interval > 600000) throw new IllegalArgumentException("Invalid task interval");
        this.host = host; this.interval = interval; this.task = task;
        this.account = uid; this.day = day; this.finished = finished;
    }

    void start() {
        if (started) return;
        started = true;
        if (active()) queryLegacy(false);
    }

    private boolean active() {
        if (stopped) return false;
        SimpleDateFormat format = new SimpleDateFormat("yyyy-MM-dd", Locale.ROOT);
        format.setTimeZone(TimeZone.getTimeZone("Asia/Shanghai"));
        if (!host.enabled() || !host.taskEnabled(task) || account <= 0 || host.uid() != account
                || !format.format(new Date(host.now())).equals(day)) {
            stop("停止", "开关关闭、账号或上海日期发生变化，停止预约任务");
            return false;
        }
        return true;
    }

    private void queryLegacy(boolean afterSign) {
        send("webActUI", "getUserContinueSignAwards", new TaskWire.Struct().field(1, 1289), (body, code) -> {
            if (code != 0) {
                stop("结果未确认", "旧版预约查询失败：" + TaskWire.requestFailure(code)); return;
            }
            if (!validLegacy(body)) {
                validation("legacy-query", code, body, 0, 3, 4, 5, 6, 7, 8);
                stop("结果未确认", "旧版预约查询失败或字段不匹配，未继续提交"); return;
            }
            long status = body.number(3), days = body.number(4), round = body.number(5), max = body.number(6);
            boolean newVersion = round >= max && status == 1 || days == 0 || status == 0 && round == 1;
            if (afterSign) {
                if (status != 1) {
                    stop("结果未确认", "签到已提交，但新查询未确认进入等待状态，未重复提交"); return;
                }
                host.log(task.title, "已复核", "旧版签到已提交，新查询已进入等待或版本转换状态");
            }
            if (newVersion) { queryNew("", true, 0); return; }
            boolean firstDay = days == 0 || round == 1;
            if (status == 1 || firstDay && status == 2) {
                stop("等待", "服务端仍在预约等待状态，下一轮重新查询"); return;
            }
            // The shipped UI also offers receipt for signStatus 2 on a later day.
            if (!afterSign && (status == 0 || status == 2 && !firstDay)) {
                if (signed) { stop("结果未确认", "本轮签到已提交，未重复操作"); return; }
                signed = true;
                sendMutation("legacy-1289", round, "signIn", "webActUI", "signIn",
                        new TaskWire.Struct().field(1, 1289).field(2, ""), (result, rc) -> {
                        if (rc != 0 || !validLegacyReceipt(result)) {
                            validation("legacy-signIn", rc, result, 0, 3);
                            stop("结果未确认", "旧版签到回执异常，保留提交记录且不重试"); return;
                        }
                        queryLegacy(true);
                });
            } else stop("结果未确认", "旧版状态未匹配允许的操作，未提交");
        });
    }

    private void queryNew(String operation, boolean receiptValid, long expectedCenter) {
        send("wupui", "getGoldCoinReserveStatus", request(), (body, code) -> {
            if (code != 0) {
                stop("结果未确认", "预约状态查询失败：" + TaskWire.requestFailure(code)); return;
            }
            if (!validNew(body)) {
                validation("reserve-query", code, body, 0, 1, 2, 3, 4, 5);
                stop("结果未确认", "预约状态返回异常、未知状态或字段缺失，未继续提交"); return;
            }
            long reserve = body.number(0), prize = body.number(1), round = body.number(2), center = body.number(5);
            if (expectedCenter > 0 && center != expectedCenter) {
                stop("结果未确认", "操作已提交，但复核任务中心发生变化（expected="
                        + expectedCenter + ", actual=" + center + "），未确认或继续预约"); return;
            }
            if (!operation.isEmpty()) {
                if (!receiptValid) {
                    stop("结果未确认", "操作已提交并重新查询，但回执字段不匹配，未继续操作"); return;
                }
                if (operation.equals("reserve")) {
                    if (reserve == 1 && prize != 1) {
                        stop("已复核", "预约已提交，新查询确认进入等待状态");
                    } else stop("结果未确认", "预约已提交，但新查询未确认进入等待状态，未重复提交");
                    return;
                }
                if (prize == 1) {
                    stop("结果未确认", "领奖已提交，但新查询仍可领取，未重复提交"); return;
                }
                host.log(task.title, "已复核", "领奖已提交，新查询确认不再可领取；此状态不证明金币到账");
            }
            if (prize == 1) {
                if (awarded) { stop("结果未确认", "本轮领奖已提交，未重复操作"); return; }
                awarded = true;
                sendMutation(Long.toString(center), round, "award", "wupui", "awardGoldCoinReservePrize", request(), (result, rc) -> {
                        boolean valid = validAwardReceipt(result);
                        if (rc != 0 || !valid) validation("reserve-award", rc, result);
                        if (rc != 0) { stop("结果未确认", "领奖请求被拒绝，保留提交记录且不重试"); return; }
                        queryNew("award", valid, center);
                });
            } else if (reserve == 0) {
                if (reserved) { stop("结果未确认", "本轮预约已提交，未重复操作"); return; }
                reserved = true;
                sendMutation(Long.toString(center), round, "reserve", "wupui", "handleGoldCoinReserve",
                        request().field(2, new LinkedHashMap<String, String>()), (result, rc) -> {
                        boolean valid = validReserveReceipt(result);
                        if (rc != 0 || !valid) validation("reserve-handle", rc, result, 1);
                        if (rc != 0) { stop("结果未确认", "预约请求被拒绝，保留提交记录且不重试"); return; }
                        queryNew("reserve", valid, center);
                });
            } else stop("等待", "已预约，服务端尚未开放领取，下一轮重新查询");
        });
    }

    private void sendMutation(String center, long round, String operation, String servant,
                              String function, TaskWire.Struct request, NativeTaskRunner.Reply reply) {
        String key = "reservation/" + account + "/" + day + "/" + center + "/" + round + "/" + operation;
        send(servant, function, request, reply, key);
    }

    private static TaskWire.Struct request() {
        return new TaskWire.Struct().field(1, UUID.randomUUID().toString() + "_reserve_claim_coins");
    }

    private void schedule(Runnable run) {
        if (!active()) return;
        host.later(sent ? interval : 0, () -> { if (active()) run.run(); });
    }

    private void send(String servant, String function, TaskWire.Struct request, NativeTaskRunner.Reply reply) {
        send(servant, function, request, reply, null);
    }

    private void send(String servant, String function, TaskWire.Struct request,
                      NativeTaskRunner.Reply reply, String mutationKey) {
        schedule(() -> {
            if (mutationKey != null && !host.claim(mutationKey)) {
                stop("结果未确认", "该操作已提交过，服务端结果不明时不重复提交"); return;
            }
            int id = ++requestId;
            sent = true; waiting = true;
            host.log(task.title, "请求已发出", function + "；等待服务端回执，尚未确认结果");
            host.later(20000, () -> {
                if (!active() || !waiting || id != requestId) return;
                stop("结果未确认", "预约请求超时，保留已提交记录且不自动重试");
            });
            try {
                host.send(servant, function, request, (body, code) -> {
                    if (!active() || !waiting || id != requestId) return;
                    waiting = false;
                    try { reply.complete(body, code); }
                    catch (RuntimeException failure) { stop("结果未确认", "预约回执结构不匹配，未继续操作"); }
                });
            } catch (RuntimeException failure) {
                stop("结果未确认", "预约接口不可用，保留已提交记录且不自动重试");
            }
        });
    }

    private static boolean integer(Object value) {
        return value instanceof Byte || value instanceof Short || value instanceof Integer || value instanceof Long;
    }

    private static boolean numbers(TaskWire.Struct body, int... tags) {
        if (body == null) return false;
        for (int tag : tags) {
            if (body.containsKey(tag) && (!integer(body.get(tag)) || body.number(tag) < 0)) return false;
        }
        return true;
    }

    private static boolean strings(TaskWire.Struct body, int... tags) {
        if (body == null) return false;
        for (int tag : tags) if (body.containsKey(tag) && !(body.get(tag) instanceof String)) return false;
        return true;
    }

    private static boolean optionalStringMap(TaskWire.Struct body, int tag) {
        return !body.containsKey(tag) || stringMap(body.get(tag));
    }

    private static boolean optionalAwards(TaskWire.Struct body, int tag) {
        return !body.containsKey(tag) || awards(body.get(tag));
    }

    private static boolean stringMap(Object value) {
        if (!(value instanceof Map) || value instanceof TaskWire.Struct) return false;
        for (Map.Entry<?, ?> entry : ((Map<?, ?>) value).entrySet()) {
            if (!(entry.getKey() instanceof String) || !(entry.getValue() instanceof String)) return false;
        }
        return true;
    }

    private static boolean awards(Object value) {
        if (!(value instanceof List)) return false;
        for (Object award : (List<?>) value) {
            if (!(award instanceof TaskWire.Struct)) return false;
            TaskWire.Struct body = (TaskWire.Struct) award;
            if (!numbers(body, 0, 1, 4, 5, 7, 8) || !optionalStringMap(body, 6)
                    || !strings(body, 2, 3, 9, 10, 11, 12)) return false;
        }
        return true;
    }

    private static boolean validLegacy(TaskWire.Struct body) {
        if (!numbers(body, 0, 3, 4, 5, 6, 7, 8) || body.number(0) != 200
                || !strings(body, 1) || body.number(3) > 2 || body.number(8) == 0) return false;
        if (body.containsKey(2)) {
            if (!(body.get(2) instanceof Map) || body.get(2) instanceof TaskWire.Struct) return false;
            for (Map.Entry<?, ?> entry : ((Map<?, ?>) body.get(2)).entrySet()) {
                if (!integer(entry.getKey()) || ((Number) entry.getKey()).longValue() < 1 || !awards(entry.getValue())) return false;
            }
        }
        // Fresh/interrupted users route to the new protocol even with omitted cycle defaults.
        if (body.number(4) == 0 || body.number(3) == 0 && body.number(5) == 1) return true;
        return body.number(5) > 0 && body.number(6) > 0
                && (body.number(5) <= body.number(6) || body.number(3) == 1);
    }

    private static boolean validLegacyReceipt(TaskWire.Struct body) {
        return numbers(body, 0, 3) && body.number(0) == 200 && strings(body, 1) && optionalAwards(body, 2);
    }

    private static boolean validNew(TaskWire.Struct body) {
        // Prize 2 was observed after award; the official UI permits reserve when prize != 1.
        // This proves only that it is no longer claimable, not that coins were credited.
        return numbers(body, 0, 1, 2, 3, 4, 5) && body.number(0) <= 1 && body.number(1) <= 2
                && body.number(5) > 0 && strings(body, 6);
    }

    private static boolean validAwardReceipt(TaskWire.Struct body) {
        return strings(body, 0) && optionalStringMap(body, 1);
    }

    private static boolean validReserveReceipt(TaskWire.Struct body) {
        return numbers(body, 1) && strings(body, 0)
                && (!body.containsKey(2) || body.get(2) instanceof TaskWire.Struct);
    }

    private void validation(String operation, int code, TaskWire.Struct body, int... tags) {
        StringBuilder detail = new StringBuilder(operation).append(" rpcCode=").append(code).append(" keys=[");
        if (body != null) {
            for (Object key : body.keySet()) if (integer(key)) detail.append(((Number) key).longValue()).append(',');
        }
        detail.append(']');
        for (int tag : tags) {
            detail.append(" tag").append(tag).append('=');
            if (body == null || !body.containsKey(tag)) detail.append("0(default)");
            else if (integer(body.get(tag))) detail.append(body.number(tag));
            else detail.append("invalid");
        }
        host.log(task.title, "字段校验", detail.toString());
    }

    private void stop(String state, String detail) {
        if (stopped) return;
        stopped = true; waiting = false;
        host.log(task.title, state, detail);
        finished.run();
    }
}
