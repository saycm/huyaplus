package io.github.saycm.huyaplus;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

final class GameTaskCatalog {
    static final class Snapshot {
        final List<Task> tasks;
        final Task cumulative;
        final List<Entrance> entrances;
        Snapshot(List<Task> tasks, Task cumulative, List<Entrance> entrances) {
            this.tasks = Collections.unmodifiableList(new ArrayList<>(tasks));
            this.cumulative = cumulative;
            this.entrances = Collections.unmodifiableList(new ArrayList<>(entrances));
        }
    }

    static final class Entrance {
        final String id, title, icon, action, blocked;
        final int type;
        final TaskWire.Struct adTaskInfo;
        Entrance(TaskWire.Struct raw) {
            id = text(raw, 0);
            title = text(raw, 1);
            icon = text(raw, 2);
            action = text(raw, 3);
            type = integer(raw, 4, 0);
            adTaskInfo = raw.containsKey(5) ? structure(raw.get(5)) : new TaskWire.Struct();
            blocked = type == 2 ? "广告入口需独立适配"
                    : type != 1 ? "未知游戏入口类型"
                    : id.isEmpty() || action.isEmpty() ? "游戏入口标识或动作缺失" : "";
        }
    }

    static final class Task {
        final long id, gold;
        final String title, gameId, action, blocked;
        final int type, target, progress, received, canComplete, dataType;
        final Map<String, String> extra;
        private final boolean trial, cumulative;
        private final byte[] record;

        Task(TaskWire.Struct raw, boolean trial, boolean cumulative) {
            id = number(raw, 0, true, 0);
            if (id <= 0) throw invalid("任务标识无效");
            dataType = integer(raw, 1, -1);
            if (dataType < 0 || !(raw.get(2) instanceof byte[])) throw invalid("任务封装不匹配");
            record = TaskWire.encode(raw);
            this.trial = trial;
            this.cumulative = cumulative;
            if (dataType != 1 && dataType != 2) {
                title = "未适配任务 · 类型 " + dataType;
                gameId = action = "";
                type = target = progress = received = canComplete = 0;
                gold = 0;
                extra = Collections.emptyMap();
                blocked = "此任务数据类型尚未适配";
                return;
            }
            TaskWire.Struct data = TaskWire.decode((byte[]) raw.get(2));
            if (dataType == 2) {
                title = text(data, 2);
                gameId = text(data, 0);
                action = "";
                type = 0;
                target = requiredInteger(data, 6);
                progress = requiredInteger(data, 7);
                received = flag(data, 8, true, 0);
                canComplete = 1;
                extra = strings(data.get(10));
                gold = gold(data.get(4));
                blocked = "1".equals(extra.get("wechat_minigame"))
                        ? "微信小游戏已跳过" : "广告游戏任务需独立适配";
            } else {
                title = text(data, 1);
                gameId = text(data, 19);
                action = text(data, 7);
                type = integer(data, 4, 0);
                target = requiredInteger(data, 11);
                progress = requiredInteger(data, 12);
                received = flag(data, 13, true, 0);
                canComplete = flag(data, 20, false, 1);
                if (data.containsKey(14) && number(data, 14, true, 0) != id) {
                    throw invalid("任务内外标识冲突");
                }
                extra = strings(data.get(17));
                gold = gold(data.get(6));
                if (cumulative && type != 54) blocked = "累计任务类型不匹配";
                else if (!cumulative && type == 54) blocked = "累计类型出现在普通任务列表";
                else if (type == 42 || type == 43) blocked = "下载或安装任务已跳过";
                else if (type == 61 || type == 62) blocked = "预约任务已跳过";
                else if (type == 46) blocked = "需要真实游戏操作或满足指定条件，暂不自动执行";
                else if (type != 47 && type != 53 && type != 54) blocked = "此小游戏任务类型尚未适配";
                else if (target <= 0) blocked = "任务目标无效";
                else if (gold <= 0) blocked = "任务未返回金币奖励";
                else blocked = "";
            }
            if (target < 0 || progress < 0) throw invalid("任务进度无效");
        }

        boolean isTrial() { return trial && dataType == 1 && (type == 47 || type == 53); }
        boolean isCumulative() { return cumulative && dataType == 1 && type == 54; }
        boolean complete() { return target > 0 && progress >= target && canComplete == 1; }
        boolean claimable() { return complete() && received == 0 && blocked.isEmpty(); }
        String key() { return "game/" + id; }
        String statusLabel() {
            if (canComplete == 0) return "条件未满足";
            if (received == 1) return "已领取";
            if (!blocked.isEmpty()) return "暂不支持";
            if (complete()) return "可领奖";
            return isTrial() ? "待试玩" : "待完成";
        }
        String statusDetail() {
            String state = "进度 " + progress + "/" + target;
            return (gold > 0 ? gold + " 金币 · " : "") + state + " · " + (blocked.isEmpty() ? statusLabel() : blocked);
        }
        TaskWire.Struct request(int source) {
            // The current consumer passes only lTaskId; normalData.mpExt is not forwarded.
            return new TaskWire.Struct().field(1, id).field(2, source).field(3, "")
                    .field(4, Collections.emptyMap());
        }
    }

    static Snapshot read(TaskWire.Struct body) {
        if (body == null) throw invalid("小游戏响应缺失");
        number(body, 0, false, 0);
        List<Entrance> entrances = new ArrayList<>();
        for (Object entry : list(body.get(1))) entrances.add(new Entrance(structure(entry)));
        Map<Long, Task> tasks = new LinkedHashMap<>();
        for (Object entry : list(body.get(2))) addRecord(tasks, structure(entry), false);
        Task cumulative = null;
        if (body.containsKey(3)) {
            TaskWire.Struct module = structure(body.get(3));
            text(module, 0);
            for (Object entry : list(module.get(2))) addRecord(tasks, structure(entry), true);
            if (module.containsKey(1)) {
                TaskWire.Struct raw = structure(module.get(1));
                long id = number(raw, 0, false, 0);
                if (id != 0) {
                    cumulative = new Task(raw, false, true);
                    if (tasks.containsKey(id)) throw invalid("累计与普通任务标识冲突");
                } else if (integer(raw, 1, 0) != 0
                        || raw.containsKey(2) && (!(raw.get(2) instanceof byte[]) || ((byte[]) raw.get(2)).length != 0)) {
                    throw invalid("累计任务标识缺失");
                }
            }
        }
        return new Snapshot(new ArrayList<>(tasks.values()), cumulative, entrances);
    }

    private static void addRecord(Map<Long, Task> tasks, TaskWire.Struct raw, boolean trial) {
        if (integer(raw, 1, -1) == 3) {
            if (number(raw, 0, true, 0) <= 0 || !(raw.get(2) instanceof byte[])) throw invalid("任务组封装不匹配");
            TaskWire.Struct group = TaskWire.decode((byte[]) raw.get(2));
            List<?> children = list(group.get(2));
            if (!children.isEmpty()) {
                for (Object entry : children) {
                    TaskWire.Struct child = structure(entry);
                    long id = number(child, 14, true, 0);
                    // The summary may combine targets; only child records describe each actual reward.
                    add(tasks, new Task(new TaskWire.Struct().field(0, id).field(1, 1)
                            .field(2, TaskWire.encode(child)), false, false));
                }
                return;
            }
        }
        add(tasks, new Task(raw, trial, false));
    }

    private static void add(Map<Long, Task> tasks, Task task) {
        Task old = tasks.get(task.id);
        if (old != null && !Arrays.equals(old.record, task.record)) throw invalid("重复任务标识内容冲突");
        if (old == null || task.trial) tasks.put(task.id, task);
    }

    private static long gold(Object value) {
        long amount = 0;
        boolean found = false;
        for (Object entry : list(value)) {
            TaskWire.Struct prize = structure(entry);
            int type = requiredInteger(prize, 0);
            long count = number(prize, 2, true, 0);
            if (count < 0) throw invalid("奖励数量无效");
            if (type == 7 && !found) { amount = count; found = true; }
        }
        return amount;
    }

    private static int flag(TaskWire.Struct data, int tag, boolean required, int fallback) {
        long value = number(data, tag, required, fallback);
        if (value != 0 && value != 1) throw invalid("任务状态标记无效");
        return (int) value;
    }

    private static int requiredInteger(TaskWire.Struct data, int tag) {
        long value = number(data, tag, true, 0);
        if (value < Integer.MIN_VALUE || value > Integer.MAX_VALUE) throw invalid("任务整数越界");
        return (int) value;
    }

    private static int integer(TaskWire.Struct data, int tag, int fallback) {
        if (!data.containsKey(tag)) return fallback;
        return requiredInteger(data, tag);
    }

    private static long number(TaskWire.Struct data, int tag, boolean required, long fallback) {
        if (!data.containsKey(tag) && !required) return fallback;
        Object value = data.get(tag);
        if (!(value instanceof Byte || value instanceof Short || value instanceof Integer || value instanceof Long)) {
            throw invalid("任务数字字段不匹配");
        }
        return ((Number) value).longValue();
    }

    private static String text(TaskWire.Struct data, int tag) {
        if (!data.containsKey(tag)) return "";
        Object value = data.get(tag);
        if (!(value instanceof String)) throw invalid("任务文本字段不匹配");
        return (String) value;
    }

    private static TaskWire.Struct structure(Object value) {
        if (!(value instanceof TaskWire.Struct)) throw invalid("任务结构不匹配");
        return (TaskWire.Struct) value;
    }

    private static List<?> list(Object value) {
        if (value == null) return Collections.emptyList();
        if (!(value instanceof List)) throw invalid("任务列表不匹配");
        return (List<?>) value;
    }

    private static Map<String, String> strings(Object value) {
        Map<String, String> out = new LinkedHashMap<>();
        if (value == null) return Collections.emptyMap();
        if (!(value instanceof Map) || value instanceof TaskWire.Struct) throw invalid("任务扩展数据不匹配");
        for (Map.Entry<?, ?> entry : ((Map<?, ?>) value).entrySet()) {
            if (!(entry.getKey() instanceof String) || !(entry.getValue() instanceof String)) {
                throw invalid("任务扩展字段不匹配");
            }
            out.put((String) entry.getKey(), (String) entry.getValue());
        }
        return Collections.unmodifiableMap(out);
    }

    private static IllegalArgumentException invalid(String reason) {
        return new IllegalArgumentException(reason);
    }
}
