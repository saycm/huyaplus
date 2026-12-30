package io.github.saycm.huyaplus;

import android.content.SharedPreferences;
import java.util.Map;
import java.util.UUID;

final class TaskSettingsStore {
    static final String PREFS = "task_settings_pending";
    private final SharedPreferences pending;

    TaskSettingsStore(SharedPreferences pending) { this.pending = pending; }

    synchronized boolean resetGamesForHiddenEntry(SharedPreferences remote) {
        if (remote == null) return false;
        try {
            if (!Boolean.TRUE.equals(remote.getAll().get(GlassSettings.KEY_GAME_TASKS_HIDDEN_RESET))) {
                if (!pending.edit()
                        .putBoolean(GlassSettings.KEY_BACKGROUND_GAMES, false)
                        .putBoolean(GlassSettings.KEY_DAILY_GAMES, false)
                        .putString(GlassSettings.KEY_DAILY_GAMES_EPOCH, UUID.randomUUID().toString())
                        .putBoolean(GlassSettings.KEY_GAME_TASKS_HIDDEN_RESET, true).commit()) return false;
            }
            return publish(remote);
        } catch (RuntimeException failure) { return false; }
    }

    synchronized boolean save(SharedPreferences remote, String key, Object value) {
        try {
            SharedPreferences.Editor update = pending.edit();
            put(update, key, value);
            if (GlassSettings.KEY_DAILY_GAMES.equals(key)) {
                update.putString(GlassSettings.KEY_DAILY_GAMES_EPOCH, UUID.randomUUID().toString());
            }
            if (!update.commit()) return false;
            return publish(remote);
        } catch (RuntimeException failure) { return false; }
    }

    synchronized boolean publish(SharedPreferences remote) {
        try {
            Map<String, ?> values = pending.getAll();
            if (values.isEmpty()) return true;
            if (remote == null) return false;
            SharedPreferences.Editor update = remote.edit();
            for (Map.Entry<String, ?> entry : values.entrySet()) {
                put(update, entry.getKey(), entry.getValue());
            }
            if (!update.commit()) return false;
            return pending.edit().clear().commit();
        } catch (RuntimeException failure) { return false; }
    }

    private static void put(SharedPreferences.Editor editor, String key, Object value) {
        if (value instanceof Boolean) editor.putBoolean(key, (Boolean) value);
        else if (value instanceof String) editor.putString(key, (String) value);
        else throw new IllegalArgumentException("Unsupported task setting");
    }
}
