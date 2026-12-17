package io.github.saycm.huyaplus;

import android.util.Log;
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.List;

final class AppUpdateHooks {
    private static final String UPGRADE = "com.duowan.biz.upgrade.";
    private static final List<String> BLOCKED_ACTIONS = Arrays.asList(
            "showNewUpgradeDialog", "showUpgradeDialog", "downloadAppImplicit", "downloadAppExplicit",
            "downloadApp", "downloadUpgradeApk", "installUpgrade", "installUpgradeApk");
    private final HuyaCompatEntry owner;

    AppUpdateHooks(HuyaCompatEntry owner) { this.owner = owner; }

    void install(ClassLoader loader) {
        try {
            Class<?> module = loader.loadClass(UPGRADE + "NewUpgradeModule");
            for (Method method : module.getDeclaredMethods()) {
                try { installModuleMethod(method); }
                catch (ReflectiveOperationException | RuntimeException | LinkageError failure) { owner.logFailure(failure); }
            }
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
        }
        try {
            for (Method method : loader.loadClass(UPGRADE + "NewUpgradeDialog").getDeclaredMethods()) {
                if (method.getReturnType() == void.class
                        && ("showInstance".equals(method.getName()) || "showInstanceInner".equals(method.getName()))) {
                    block(method, null, -1);
                }
            }
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
        }
    }

    private void installModuleMethod(Method method) throws ReflectiveOperationException {
        String name = method.getName();
        Class<?>[] params = method.getParameterTypes();
        if (("needToUpdate".equals(name) || "getShowUpgradeDialog".equals(name))
                && method.getReturnType() == boolean.class) {
            owner.trackedHook(method).intercept(chain -> {
                if (!owner.isEnabled(GlassSettings.KEY_BLOCK_UPDATES)) return chain.proceed();
                return false;
            });
        } else if (method.getReturnType() == void.class) {
            if ("checkUpgradeInfo".equals(name) && params.length == 1) {
                Method complete = method.getDeclaringClass().getDeclaredMethod("onError", params[0]);
                complete.setAccessible(true);
                block(method, complete, -2);
            } else if ("checkMarketVersionInfo".equals(name) && params.length == 1) {
                Class<?> response = method.getDeclaringClass().getClassLoader()
                        .loadClass("com.duowan.HUYA.GetMarketVersionInfoRsp");
                block(method, params[0].getMethod("onCheckMarketVersionInfo", response), 0);
            } else if ("showUpgradeDialogFromExternal".equals(name) && params.length == 2) {
                block(method, params[1].getMethod("onNoUpdate"), 1);
            } else if (BLOCKED_ACTIONS.contains(name)) {
                block(method, null, -1);
            }
        }
    }

    private void block(Method method, Method complete, int callbackIndex) {
        owner.trackedHook(method).intercept(chain -> {
            if (!owner.isEnabled(GlassSettings.KEY_BLOCK_UPDATES)) return chain.proceed();
            try {
                if (callbackIndex == -2 && chain.getArg(0) != null) {
                    complete.invoke(chain.getThisObject(), chain.getArg(0));
                } else if (callbackIndex >= 0 && chain.getArg(callbackIndex) != null) {
                    Object callback = chain.getArg(callbackIndex);
                    if (complete.getParameterTypes().length == 0) complete.invoke(callback);
                    else complete.invoke(callback, new Object[]{null});
                }
            } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
                owner.logFailure(failure);
            }
            Log.i("HuyaPlusUpdate", "blocked " + method.getName());
            return null;
        });
    }
}
