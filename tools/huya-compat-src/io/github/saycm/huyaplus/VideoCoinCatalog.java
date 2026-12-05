package io.github.saycm.huyaplus;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Read-only video coin directory for the isolated background experiment. */
final class VideoCoinCatalog {
    static final class Snapshot {
        final String action, title;
        final int autoReceive, uiType;
        final List<Box> boxes;

        private Snapshot(String action, String title, int autoReceive, int uiType, List<Box> boxes) {
            this.action = action;
            this.title = title;
            this.autoReceive = autoReceive;
            this.uiType = uiType;
            this.boxes = Collections.unmodifiableList(new ArrayList<>(boxes));
        }
    }

    static final class Box {
        final String id;
        final int status;
        final List<Round> rounds;

        private Box(String id, int status, List<Round> rounds) {
            this.id = id;
            this.status = status;
            this.rounds = Collections.unmodifiableList(new ArrayList<>(rounds));
        }
    }

    static final class Round {
        final String id;
        final int seconds, coins;

        private Round(TaskWire.Struct raw) {
            id = text(raw, 0);
            seconds = integer(raw, 1);
            coins = integer(raw, 2);
        }
    }

    static Snapshot readPage(TaskWire.Struct page) {
        if (page == null) throw invalid("视频目录响应缺失");
        Snapshot result = null;
        for (Object entry : list(page, 1)) {
            TaskWire.Struct module = structure(entry);
            if (integer(module, 0) != 14) continue;
            TaskWire.Struct groups = data(module, 1);
            for (Object groupEntry : list(groups, 0)) {
                TaskWire.Struct group = structure(groupEntry);
                if (integer(group, 2) != 6) continue;
                for (Object mixedEntry : list(group, 4)) {
                    TaskWire.Struct mixed = structure(mixedEntry);
                    if (integer(mixed, 0) != 6) continue;
                    if (result != null) throw invalid("视频目录模块冲突");
                    result = readModule(data(mixed, 1));
                }
            }
        }
        return result;
    }

    static Snapshot readModule(TaskWire.Struct rsp) {
        if (rsp == null) throw invalid("视频模块响应缺失");
        TaskWire.Struct module = nested(rsp, 0);
        String title = text(module, 0);
        text(module, 1);
        integer(module, 2);
        int uiType = integer(module, 3);
        if (uiType != 1 && uiType != 2) throw invalid("视频模块UI类型不支持");
        TaskWire.Struct content = data(module, 4);
        int autoReceive = integer(module, 5);
        String action = text(module, 6);
        if (uiType == 1) integer(content, 1);
        List<Box> boxes = new ArrayList<>();
        Set<String> boxIds = new HashSet<>(), roundIds = new HashSet<>();
        for (Object entry : list(content, 0)) {
            TaskWire.Struct raw = structure(entry);
            List<Round> rounds = new ArrayList<>();
            String id;
            int status;
            if (uiType == 1) {
                id = text(raw, 0);
                status = integer(raw, 2);
                for (Object roundEntry : list(raw, 1)) rounds.add(new Round(structure(roundEntry)));
            } else {
                Round round = new Round(nested(raw, 0));
                id = round.id;
                status = integer(raw, 1);
                rounds.add(round);
            }
            if (!boxIds.add(id)) throw invalid("视频宝箱编号重复");
            for (Round round : rounds) {
                if (!roundIds.add(round.id)) throw invalid("视频轮次编号重复");
            }
            boxes.add(new Box(id, status, rounds));
        }
        return new Snapshot(action, title, autoReceive, uiType, boxes);
    }

    private static int integer(TaskWire.Struct raw, int tag) {
        if (!raw.containsKey(tag)) return 0;
        Object value = raw.get(tag);
        if (!(value instanceof Byte || value instanceof Short || value instanceof Integer || value instanceof Long)) {
            throw invalid("视频数字字段不匹配");
        }
        long number = ((Number) value).longValue();
        if (number < 0 || number > Integer.MAX_VALUE) throw invalid("视频整数字段越界");
        return (int) number;
    }

    private static String text(TaskWire.Struct raw, int tag) {
        if (!raw.containsKey(tag)) return "";
        Object value = raw.get(tag);
        if (!(value instanceof String)) throw invalid("视频文本字段不匹配");
        return (String) value;
    }

    private static TaskWire.Struct nested(TaskWire.Struct raw, int tag) {
        return raw.containsKey(tag) ? structure(raw.get(tag)) : new TaskWire.Struct();
    }

    private static TaskWire.Struct data(TaskWire.Struct raw, int tag) {
        if (!raw.containsKey(tag)) return new TaskWire.Struct();
        Object value = raw.get(tag);
        if (!(value instanceof byte[])) throw invalid("视频数据封装不匹配");
        return TaskWire.decode((byte[]) value);
    }

    private static TaskWire.Struct structure(Object value) {
        if (!(value instanceof TaskWire.Struct)) throw invalid("视频结构不匹配");
        return (TaskWire.Struct) value;
    }

    private static List<?> list(TaskWire.Struct raw, int tag) {
        if (!raw.containsKey(tag)) return Collections.emptyList();
        Object value = raw.get(tag);
        if (!(value instanceof List)) throw invalid("视频列表不匹配");
        return (List<?>) value;
    }

    private static IllegalArgumentException invalid(String reason) {
        return new IllegalArgumentException(reason);
    }
}
