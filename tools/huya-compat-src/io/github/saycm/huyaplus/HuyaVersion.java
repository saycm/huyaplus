package io.github.saycm.huyaplus;

import android.app.Activity;
import android.content.pm.PackageManager;

final class HuyaVersion {
    static final String PACKAGE_NAME = "com.duowan.kiwi";
    static final String SUPPORTED = "13.6.1 / 13.6.3 / 13.6.11 / 13.6.22";

    private HuyaVersion() {}

    static String installed(Activity activity) {
        try {
            String version = activity.getPackageManager().getPackageInfo(PACKAGE_NAME, 0).versionName;
            return version == null ? "" : version;
        } catch (PackageManager.NameNotFoundException | RuntimeException unavailable) {
            return null;
        }
    }

    static boolean interfaceOnly(String version) { return false; }

    static boolean supports(String version) {
        return "13.6.1".equals(version) || "13.6.3".equals(version)
                || "13.6.11".equals(version) || "13.6.22".equals(version);
    }
}
