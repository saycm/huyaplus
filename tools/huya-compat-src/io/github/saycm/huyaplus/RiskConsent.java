package io.github.saycm.huyaplus;

import android.content.SharedPreferences;

final class RiskConsent {
    static final String PREFS = "risk_notice";
    static final String VERSION = "accepted_version";
    static final String PHRASE = "我同意使用该模块";

    static boolean accepted(SharedPreferences prefs, long version) {
        try { return prefs != null && version >= 0 && prefs.getLong(VERSION, -1L) == version; }
        catch (RuntimeException unavailable) { return false; }
    }

    static boolean confirm(SharedPreferences prefs, long version, String input) {
        if (version < 0 || !PHRASE.equals(input)) return false;
        return prefs.edit().putLong(VERSION, version).commit();
    }

    static boolean sync(SharedPreferences local, SharedPreferences remote, long version) {
        if (remote == null) return false;
        try {
            boolean confirmed = accepted(local, version);
            if (!remote.edit().putLong(VERSION, confirmed ? version : -1L).commit()) return false;
            return confirmed;
        } catch (RuntimeException unavailable) { return false; }
    }

    private RiskConsent() {}
}
