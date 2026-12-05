package io.github.saycm.huyaplus;

import android.content.ComponentName;
import android.content.Context;
import android.content.pm.PackageManager;

final class LauncherIcon {
    private static ComponentName component(Context context) {
        return new ComponentName(context, context.getPackageName() + ".Launcher");
    }

    static boolean hidden(Context context) {
        int state = context.getPackageManager().getComponentEnabledSetting(component(context));
        return state == PackageManager.COMPONENT_ENABLED_STATE_DISABLED
                || state == PackageManager.COMPONENT_ENABLED_STATE_DISABLED_USER;
    }

    static void setHidden(Context context, boolean hidden) {
        if (hidden(context) == hidden) return;
        context.getPackageManager().setComponentEnabledSetting(component(context),
                hidden ? PackageManager.COMPONENT_ENABLED_STATE_DISABLED
                        : PackageManager.COMPONENT_ENABLED_STATE_DEFAULT,
                PackageManager.DONT_KILL_APP);
    }
}
