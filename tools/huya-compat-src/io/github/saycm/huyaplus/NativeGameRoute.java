package io.github.saycm.huyaplus;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Intent;

import java.net.URI;
import java.net.URLDecoder;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;

/** Only the native hyextgame route observed in the supported client and catalog. */
final class NativeGameRoute {
    private static Map<String, String> parameters(String action) {
        Map<String, String> query = new HashMap<>();
        try {
            URI uri = new URI(action);
            if (!"https".equals(uri.getScheme()) || !"m.huya.com".equals(uri.getHost())
                    || uri.getRawUserInfo() != null || uri.getPort() != -1 || uri.getRawFragment() != null
                    || !"/".equals(uri.getRawPath()) || uri.getRawQuery() == null) return query;
            for (String part : uri.getRawQuery().split("&")) {
                String[] pair = part.split("=", 2);
                String key = URLDecoder.decode(pair[0], "UTF-8");
                String value = pair.length == 2 ? URLDecoder.decode(pair[1], "UTF-8") : "";
                if (!Arrays.asList("hyaction", "extuuid", "gamecenterid", "gamename", "gameicon", "ageimg",
                        "screenorientation", "channelid", "fromid", "openSetting").contains(key)
                        || query.put(key, value) != null) return new HashMap<>();
            }
            if (!"hyextgame".equals(query.get("hyaction"))
                    || !query.getOrDefault("extuuid", "").matches("[A-Za-z0-9_-]{1,128}")
                    || !query.getOrDefault("gamecenterid", "").matches("[0-9]{1,20}")) return new HashMap<>();
            return query;
        } catch (Exception failure) { return new HashMap<>(); }
    }

    static String gameKey(String action) { return parameters(action).getOrDefault("extuuid", ""); }

    static Intent intent(Activity source, String action) {
        if (source == null) throw new IllegalArgumentException("Unknown native game route");
        return intent(action);
    }

    static Intent intent(String action) {
        Map<String, String> query = parameters(action);
        if (!query.containsKey("extuuid")) throw new IllegalArgumentException("Unknown native game route");
        return new Intent().setComponent(new ComponentName("com.duowan.kiwi",
                "com.duowan.kiwi.hyextgame.impl.MiniGameHostActivity"))
                .addFlags(335544320)
                .putExtra("mini_game_action_url", action)
                .putExtra("key_trigger_more_icon_clicked", "1".equals(query.get("openSetting")));
    }
}
