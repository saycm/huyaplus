package io.github.saycm.huyaplus;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Read-only directory from getLiveBoxUserGrowthPage; reward state stays server-owned. */
final class RedPacketCatalog {
    static final class Snapshot {
        final String title, key;
        final int received, total, active;
        final List<Packet> packets;

        private Snapshot(String title, int received, int total, String key, int active, List<Packet> packets) {
            this.title = title;
            this.received = received;
            this.total = total;
            this.key = key;
            this.active = active;
            this.packets = Collections.unmodifiableList(new ArrayList<>(packets));
        }

        Packet next() {
            if (key.isEmpty() || active != 1 || received >= total) return null;
            for (Packet packet : packets) if (packet.status == 0) return packet;
            return null;
        }
    }

    static final class Packet {
        final int no, status, mode;
        final long coins;

        private Packet(TaskWire.Struct raw) {
            no = integer(raw, 0);
            coins = number(raw, 1);
            status = integer(raw, 2);
            mode = integer(raw, 3);
        }
    }

    static Snapshot read(TaskWire.Struct page) {
        if (page == null) throw invalid("红包目录响应缺失");
        Snapshot result = null;
        for (Object entry : list(page.get(1))) {
            TaskWire.Struct module = structure(entry);
            if (integer(module, 0) != 14) continue;
            TaskWire.Struct groups = data(module.get(1));
            for (Object groupEntry : list(groups.get(0))) {
                TaskWire.Struct group = structure(groupEntry);
                if (integer(group, 2) != 6) continue;
                for (Object mixedEntry : list(group.get(4))) {
                    TaskWire.Struct mixed = structure(mixedEntry);
                    if (integer(mixed, 0) != 4) continue;
                    if (result != null) throw invalid("红包目录模块冲突");
                    result = readModule(data(mixed.get(1)));
                }
            }
        }
        return result == null ? new Snapshot("", 0, 0, "", 0, Collections.emptyList()) : result;
    }

    private static Snapshot readModule(TaskWire.Struct raw) {
        String title = text(raw, 0);
        int received = integer(raw, 1);
        int total = integer(raw, 2);
        String key = text(raw, 4);
        int active = integer(raw, 5);
        List<Packet> packets = new ArrayList<>();
        Set<Integer> numbers = new HashSet<>();
        for (Object entry : list(raw.get(3))) {
            Packet packet = new Packet(structure(entry));
            if (!numbers.add(packet.no)) throw invalid("红包编号重复");
            packets.add(packet);
        }
        return new Snapshot(title, received, total, key, active, packets);
    }

    private static int integer(TaskWire.Struct raw, int tag) {
        long value = number(raw, tag);
        if (value > Integer.MAX_VALUE) throw invalid("红包整数字段越界");
        return (int) value;
    }

    private static long number(TaskWire.Struct raw, int tag) {
        Object value = raw.get(tag);
        if (!(value instanceof Byte || value instanceof Short || value instanceof Integer || value instanceof Long)) {
            throw invalid("红包数字字段不匹配");
        }
        long number = ((Number) value).longValue();
        if (number < 0) throw invalid("红包数字字段为负值");
        return number;
    }

    private static String text(TaskWire.Struct raw, int tag) {
        Object value = raw.get(tag);
        if (!(value instanceof String)) throw invalid("红包文本字段不匹配");
        return (String) value;
    }

    private static TaskWire.Struct data(Object value) {
        if (!(value instanceof byte[])) throw invalid("红包数据封装不匹配");
        return TaskWire.decode((byte[]) value);
    }

    private static TaskWire.Struct structure(Object value) {
        if (!(value instanceof TaskWire.Struct)) throw invalid("红包结构不匹配");
        return (TaskWire.Struct) value;
    }

    private static List<?> list(Object value) {
        if (!(value instanceof List)) throw invalid("红包列表不匹配");
        return (List<?>) value;
    }

    private static IllegalArgumentException invalid(String reason) {
        return new IllegalArgumentException(reason);
    }
}
