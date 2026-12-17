package io.github.saycm.huyaplus;

import android.util.Log;

import org.json.JSONObject;

import java.lang.reflect.Method;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

import static io.github.libxposed.api.XposedModule.PRIORITY_HIGHEST;
import static io.github.saycm.huyaplus.HuyaCompatEntry.TAG;

final class RewardHooks {
    private static final String TARGET_CLASS =
            "com.huya.kiwi.hyext.impl.modules.internal.HyExtAd";
    private static final String AMS_HELPER_CLASS =
            "com.duowan.kiwi.adthirdbiz.impl.ams.AmsAdHelper";
    private static final String REWARD_RESULT_CLASS =
            "com.qq.e.tg.rewardAD.RewardResult";
    private final HuyaCompatEntry owner;
    private static final AtomicInteger AMS_REQUESTS = new AtomicInteger();
    private static final AtomicInteger AMS_SESSIONS = new AtomicInteger();


    RewardHooks(HuyaCompatEntry owner) {
        this.owner = owner;
    }

    void hookMiniappAds(ClassLoader classLoader, boolean ads, boolean rewards) {
        try {
            Class<?> type = classLoader.loadClass(TARGET_CLASS);
            for (String name : new String[]{
                    "showRewardedVideoAd", "showCustomAd", "openCustomAd"}) {
                boolean banner = "showCustomAd".equals(name);
                if (banner ? !ads : !rewards) {
                    continue;
                }
                Method show = owner.findMethod(type, name, 2);
                if (show == null) {
                    Log.w(TAG, name + " not found");
                    continue;
                }

                boolean custom = "openCustomAd".equals(name);
                owner.trackedHook(show).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                    String adId = readAdId(
                            chain.getArg(0),
                            custom || banner ? "customAdId" : "rewardedVideoAdId");
                    if (adId == null || adId.isEmpty()) {
                        return chain.proceed();
                    }

                    Object callback = chain.getArg(1);
                    if (banner) {
                        callSuccess(callback);
                        owner.logInfo("skipped miniapp banner");
                        return null;
                    }

                    Object module = chain.getThisObject();
                    callSuccess(callback);
                    HuyaCompatEntry.getMainHandler().postDelayed(
                            () -> emitMiniappReward(module, adId, custom), 100L);
                    owner.logInfo("skipped miniapp " + name);
                    return null;
                });
                owner.logInfo("hooked " + TARGET_CLASS + "." + name + "/2");
            }
        } catch (Throwable throwable) {
            Log.w(TAG, "init failed", throwable);
            owner.logFailure(throwable);
        }
    }

    void hookAmsReward(ClassLoader classLoader) {
        Class<?> helper = null;
        for (String name : new String[]{
                AMS_HELPER_CLASS,
                "com.duowan.kiwi.ad.helper.AmsAdHelper"}) {
            try {
                helper = classLoader.loadClass(name);
                break;
            } catch (ClassNotFoundException missing) {
                // 13.5.x keeps the helper under the legacy package.
            }
        }
        if (helper == null) {
            Log.w(TAG, "AmsAdHelper not found");
            owner.logFailure(new ClassNotFoundException(AMS_HELPER_CLASS));
            return;
        }
        try {
            Class<?> type = helper;
            Method request = owner.findMethod(type, "onCallAmsRewardAd", 6);
            if (request == null) {
                Log.w(TAG, "onCallAmsRewardAd not found");
                return;
            }

            owner.trackedHook(request).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                Object[] args = chain.getArgs().toArray();
                if (args.length < 6 || args[4] == null) {
                    return chain.proceed();
                }

                Object listener = args[4];
                int requestId = AMS_REQUESTS.incrementAndGet();
                owner.logInfo("intercepted AMS reward request #" + requestId);
                Log.i(TAG, "AMS request #" + requestId + " " + summarizeAmsArgs(args));
                finishAmsReward(listener, requestId);
                Log.i(TAG, "skipped AMS rewarded video on user click #" + requestId);
                return null;
            });
            owner.logInfo("hooked " + type.getName() + ".onCallAmsRewardAd/6");
        } catch (Throwable throwable) {
            Log.w(TAG, "AMS init failed", throwable);
            owner.logFailure(throwable);
        }
    }

    private static void finishAmsReward(Object listener, int requestId) {
        int sessionId = AMS_SESSIONS.incrementAndGet();
        Log.i(TAG, "AMS session #" + sessionId + " for request #" + requestId
                + " listener=" + identity(listener));
        invokeListener(listener, "onADShow", new Class<?>[0]);
        invokeListener(listener, "onADExpose", new Class<?>[0]);
        invokeListener(listener, "onADComplete", new Class<?>[0]);

        try {
            Class<?> resultType = listener.getClass().getClassLoader()
                    .loadClass(REWARD_RESULT_CLASS);
            Object rewardResult = resultType.getConstructor().newInstance();
            Method setPassthrough = resultType.getMethod("setPassthrough", String.class);
            setPassthrough.invoke(rewardResult, "");
            invokeListener(listener, "onReward", new Class<?>[]{resultType}, rewardResult);
        } catch (Throwable throwable) {
            Log.w(TAG, "AMS reward callback failed", throwable);
        }

        HuyaCompatEntry.getMainHandler().postDelayed(() -> {
            Log.i(TAG, "AMS session #" + sessionId + " close");
            invokeListener(listener, "onADClose", new Class<?>[0]);
        }, 100L);
    }

    private static void invokeListener(
            Object listener, String methodName, Class<?>[] parameterTypes, Object... args) {
        Log.i(TAG, "listener " + methodName + " " + identity(listener));
        try {
            Method method = listener.getClass().getMethod(methodName, parameterTypes);
            method.invoke(listener, args);
        } catch (Throwable throwable) {
            Log.w(TAG, "listener " + methodName + " failed", throwable);
        }
    }

    static String readAdId(Object params, String key) {
        if (params instanceof Map) {
            Object value = ((Map<?, ?>) params).get(key);
            return value instanceof String ? (String) value : null;
        }
        if (params instanceof JSONObject) {
            return ((JSONObject) params).optString(key, "");
        }
        if (params == null) {
            return null;
        }
        for (String name : new String[]{"optString", "getString", "get"}) {
            try {
                Method method = params.getClass().getMethod(name, String.class);
                Object value = method.invoke(params, key);
                return value == null ? null : value.toString();
            } catch (Throwable ignored) {
                // Try the next Map/JSON-compatible accessor.
            }
        }
        return null;
    }

    static void callSuccess(Object callback) {
        if (callback == null) {
            return;
        }
        try {
            Method success = callback.getClass().getMethod("onSuccess", Object.class);
            success.invoke(callback, new Object[]{null});
            Log.i(TAG, "show callback completed");
        } catch (Throwable throwable) {
            Log.w(TAG, "show callback failed", throwable);
        }
    }

    private static void emitMiniappReward(Object module, String adId, boolean custom) {
        if (module == null) {
            return;
        }
        Map<String, Object> data = new HashMap<>();
        data.put(custom ? "customAdId" : "rewardedVideoAdId", adId);
        data.put(custom ? "isSuccess" : "isEnded", Boolean.TRUE);
        String event = custom ? "customAdReward" : "rewardedVideoAdClose";
        try {
            Method dispatch = module.getClass().getMethod(
                    "dispatchEvent", String.class, Object.class);
            dispatch.invoke(module, event, data);
            Log.i(TAG, "emitted " + event + " success=true");
        } catch (Throwable throwable) {
            Log.w(TAG, "reward event dispatch failed", throwable);
        }
    }

    private static String summarizeAmsArgs(Object[] args) {
        StringBuilder value = new StringBuilder();
        value.append("ad=").append(HuyaCompatEntry.field(args[1], "id"));
        value.append(" map=").append(mapSummary(args[0]));
        value.append(" listener=").append(identity(args[4]));
        if (args[5] != null) {
            value.append(" arg5=").append(shortString(args[5]));
        }
        return value.toString();
    }

    private static String mapSummary(Object value) {
        if (!(value instanceof Map)) {
            return shortString(value);
        }
        Map<?, ?> map = (Map<?, ?>) value;
        StringBuilder summary = new StringBuilder("{size=").append(map.size());
        for (String key : new String[]{"currentTaskCenterId", "rewardtaskid", "taskId",
                "businessId", "scene", "adId", "consecutiveconfig"}) {
            if (map.containsKey(key)) {
                summary.append(", ").append(key).append("=").append(shortString(map.get(key)));
            }
        }
        return summary.append("}").toString();
    }

    private static String identity(Object value) {
        return value == null ? "null" : value.getClass().getSimpleName()
                + "@" + Integer.toHexString(System.identityHashCode(value));
    }

    private static String shortString(Object value) {
        if (value == null) {
            return "null";
        }
        String text = String.valueOf(value);
        return text.length() <= 240 ? text : text.substring(0, 240) + "...";
    }
}
