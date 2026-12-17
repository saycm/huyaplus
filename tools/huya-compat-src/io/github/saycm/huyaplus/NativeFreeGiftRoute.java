package io.github.saycm.huyaplus;

import android.content.ComponentName;
import android.content.Intent;

/** The trusted helper can launch only Huya's registered, in-process activity fragment. */
final class NativeFreeGiftRoute {
    static final String URL = "https://hd.huya.com/h5/welfare_center/free_gift_daily.html?hideBar=1";
    static final String ACTIVITY = "com.huya.hybrid.webview.activity.impl.OAKWebViewHostActivity";
    private static final String PREFIX = "huyaplus-free-gift://activity/";

    static boolean valid(String action) { return fragmentId(action) > 0; }

    private static long fragmentId(String action) {
        if (action == null || !action.startsWith(PREFIX)) return 0;
        String value = action.substring(PREFIX.length());
        if (!value.matches("[1-9][0-9]{0,18}")) return 0;
        try { return Long.parseLong(value); }
        catch (NumberFormatException ignored) { return 0; }
    }

    static String action(long fragment) {
        if (fragment <= 0) throw new IllegalArgumentException("Invalid fragment identifier");
        return PREFIX + fragment;
    }

    static Intent intent(String action) {
        long fragment = fragmentId(action);
        if (fragment <= 0) throw new IllegalArgumentException("Unknown free-gift route");
        return new Intent().setComponent(new ComponentName("com.duowan.kiwi", ACTIVITY))
                .putExtra("hyWebFragment", fragment);
    }
}
