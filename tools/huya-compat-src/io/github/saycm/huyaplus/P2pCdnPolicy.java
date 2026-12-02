package io.github.saycm.huyaplus;

import java.lang.ref.WeakReference;
import java.util.Map;
import java.util.WeakHashMap;

final class P2pCdnPolicy {
    private static final Map<Object, WeakReference<Object>> players = new WeakHashMap<>();

    static void bind(Object player) throws ReflectiveOperationException {
        Object config = P2pPlayback.field(player, "mStreamConfig");
        if (config != null) synchronized (players) { players.put(config, new WeakReference<>(player)); }
    }

    static boolean forceFlv(Object config, boolean original, boolean blocked) throws ReflectiveOperationException {
        if (original || !blocked) return original;
        WeakReference<Object> reference;
        synchronized (players) { reference = players.get(config); }
        Object player = reference == null ? null : reference.get();
        if (player == null || P2pPlayback.field(player, "mStreamConfig") != config) return false;
        Map<?, ?> messages = (Map<?, ?>) P2pPlayback.field(player, "mStreamMsgsMap");
        Object line = P2pPlayback.method(config, "getLineId").invoke(config);
        Object message = messages == null ? null : messages.get(line);
        if (message == null) return false;
        Map<?, ?> formats = (Map<?, ?>) P2pPlayback.field(message, "formatInfos");
        Object flv = formats == null ? null : formats.get("flv");
        return flv != null && (Boolean) P2pPlayback.method(player, "checkFormatAvailable", flv.getClass()).invoke(player, flv);
    }
}
