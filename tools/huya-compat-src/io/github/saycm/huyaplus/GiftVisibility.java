package io.github.saycm.huyaplus;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Bundle;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.function.ToIntFunction;
import java.util.function.Function;

final class GiftVisibility {
    static final String CATALOG = "gift_panel_catalog";
    static final String SETTINGS = "gift_panel_visibility";
    static final String REGISTER = "register_gift_catalog";
    static final String SYNC = "io.github.saycm.huyaplus.SYNC_GIFTS";
    static final String PREFIX = "gift_panel_filter/";
    static final String ENABLED = PREFIX + "enabled";
    static final String HIDE_NEW = PREFIX + "hide_new";
    static final int BATCH_SIZE = 300;
    static final int MAX_NAME_LENGTH = 80;

    static String key(int id) { return PREFIX + "hidden/" + id; }
    static String key(String id) {
        if (id.startsWith("ai/") && giftId(id.substring(3)) > 0) id = id.substring(3);
        return PREFIX + "hidden/" + id;
    }

    static boolean validId(String id) {
        return id != null && (giftId(id) > 0
                || (id.startsWith("ai/") && id.substring(3).matches("[0-9]{1,64}")));
    }

    static int giftId(String value) {
        try {
            int id = Integer.parseInt(value);
            return id > 0 && Integer.toString(id).equals(value) ? id : 0;
        } catch (NumberFormatException failure) { return 0; }
    }

    static boolean setting(String key) {
        return ENABLED.equals(key) || HIDE_NEW.equals(key) || GiftHeaderHooks.setting(key) || (key.startsWith(PREFIX + "hidden/")
                && validId(key.substring((PREFIX + "hidden/").length())));
    }

    static boolean selectAll(SharedPreferences prefs, Iterable<String> ids) {
        SharedPreferences.Editor update = prefs.edit().putBoolean(HIDE_NEW, true);
        for (String id : ids) {
            if (validId(id)) update.putBoolean(key(id), true);
        }
        return update.commit();
    }

    static boolean hidden(SharedPreferences prefs, String id) {
        return prefs.getBoolean(key(id), prefs.getBoolean(HIDE_NEW, false));
    }

    static boolean setHideNew(SharedPreferences prefs, Iterable<String> knownIds, boolean enabled) {
        SharedPreferences.Editor update = prefs.edit();
        if (enabled && !prefs.getBoolean(HIDE_NEW, false)) {
            for (String id : knownIds) {
                if (validId(id)) update.putBoolean(key(id), hidden(prefs, id));
            }
        }
        return update.putBoolean(HIDE_NEW, enabled).commit();
    }

    static <T> List<T> filter(List<T> items, ToIntFunction<T> idOf, SharedPreferences prefs) {
        return filterCatalog(items, item -> {
            int id = idOf.applyAsInt(item);
            return id > 0 ? Integer.toString(id) : null;
        }, prefs);
    }

    static <T> List<T> filterCatalog(List<T> items, Function<T, String> idOf, SharedPreferences prefs) {
        if (prefs == null || !prefs.getBoolean(ENABLED, true)) return items;
        List<T> visible = new ArrayList<>(items.size());
        for (T item : items) {
            String id = idOf.apply(item);
            if (!validId(id) || !hidden(prefs, id)) visible.add(item);
        }
        return visible.size() == items.size() ? items : visible;
    }

    static void saveCatalog(Context context, Bundle entries) {
        if (entries == null || entries.size() > BATCH_SIZE) {
            throw new IllegalArgumentException("Invalid gift catalog batch");
        }
        SharedPreferences.Editor update = context.getSharedPreferences(CATALOG, Context.MODE_PRIVATE).edit();
        for (String id : entries.keySet()) {
            if (!validId(id)) continue;
            String raw;
            try { raw = entries.getString(id, ""); }
            catch (ClassCastException invalid) { continue; }
            if (raw == null) continue;
            String name = raw.trim();
            if (!name.isEmpty() && name.length() <= MAX_NAME_LENGTH) update.putString(id, name);
        }
        if (!update.commit()) throw new IllegalStateException("Gift catalog could not be saved");
    }

    static boolean sync(SharedPreferences local, SharedPreferences remote) {
        if (remote == null) return false;
        try {
            Map<String, ?> saved = local.getAll();
            SharedPreferences.Editor imported = local.edit();
            boolean changed = false;
            for (Map.Entry<String, ?> entry : remote.getAll().entrySet()) {
                if (setting(entry.getKey()) && entry.getValue() instanceof Boolean
                        && !saved.containsKey(entry.getKey())) {
                    imported.putBoolean(entry.getKey(), (Boolean) entry.getValue());
                    changed = true;
                }
            }
            if (changed && !imported.commit()) return false;
            SharedPreferences.Editor update = remote.edit();
            boolean pending = false;
            for (Map.Entry<String, ?> entry : local.getAll().entrySet()) {
                if (setting(entry.getKey()) && entry.getValue() instanceof Boolean) {
                    update.putBoolean(entry.getKey(), (Boolean) entry.getValue());
                    pending = true;
                }
            }
            return !pending || update.commit();
        } catch (RuntimeException unavailable) { return false; }
    }

    private GiftVisibility() {}
}
