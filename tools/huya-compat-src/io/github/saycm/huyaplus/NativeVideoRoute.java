package io.github.saycm.huyaplus;

import android.content.ComponentName;
import android.content.Intent;
import java.net.URI;
import java.net.URLDecoder;
import java.util.HashMap;
import java.util.Map;

/** Only the reward-video route returned by this supported client's live task module. */
final class NativeVideoRoute {
    static boolean valid(String action) {
        try {
            URI uri = new URI(action);
            if (!"https".equals(uri.getScheme()) || !"m.huya.com".equals(uri.getHost())
                    || uri.getRawUserInfo() != null || uri.getPort() != -1 || uri.getRawFragment() != null
                    || !("".equals(uri.getRawPath()) || "/".equals(uri.getRawPath()))
                    || uri.getRawQuery() == null) return false;
            Map<String, String> query = new HashMap<>();
            for (String part : uri.getRawQuery().split("&")) {
                String[] pair = part.split("=", 2);
                if (pair.length != 2) return false;
                String key = URLDecoder.decode(pair[0], "UTF-8");
                if (!("hyaction".equals(key) || "from_type".equals(key))
                        || query.put(key, URLDecoder.decode(pair[1], "UTF-8")) != null) return false;
            }
            return "immersepage".equals(query.get("hyaction")) && "67".equals(query.get("from_type"));
        } catch (Exception failure) { return false; }
    }

    static Intent intent(String action) {
        if (!valid(action)) throw new IllegalArgumentException("Unknown video reward route");
        return new Intent().setComponent(new ComponentName("com.duowan.kiwi",
                "com.duowan.kiwi.immersepage.impl.ImmersePageActivity"))
                .putExtra("key_from_type", 67);
    }
}
