package io.github.saycm.huyaplus;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.os.SystemClock;
import android.util.Log;
import android.view.View;

import java.lang.reflect.Method;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import static io.github.saycm.huyaplus.HuyaCompatEntry.TAG;

final class LiveMenuHooks {
    private final HuyaCompatEntry owner;
    private final ViewVisibility visibility;
    private final ExecutorService liveMenuCatalogWriter = Executors.newSingleThreadExecutor();
    private final Map<String, String> publishedLiveMenuCatalog = new HashMap<>();
    private long nextLiveMenuCatalogSync;

    LiveMenuHooks(HuyaCompatEntry owner, ViewVisibility visibility) {
        this.owner = owner;
        this.visibility = visibility;
    }

    void hookLiveMenu(ClassLoader loader) {
        String setting = "com.duowan.kiwi.universal.live.setting.";
        try {
            Class<?> helper = loader.loadClass(setting + "UniversalSettingHelper");
            Class<?> itemType = loader.loadClass(setting + "UniversalSettingItemEntity");
            Method type = itemType.getMethod("getType");
            Method items = helper.getDeclaredMethod("getSettingItem",
                    loader.loadClass("androidx.fragment.app.FragmentActivity"));
            owner.trackedHook(items).intercept(chain -> {
                Object result = chain.proceed();
                if (!(result instanceof List)) return result;
                return LiveMenu.filter((List<?>) result, item -> {
                    try {
                        Object value = type.invoke(item);
                        return value instanceof Enum ? LiveMenu.toolKey(((Enum<?>) value).name()) : null;
                    } catch (ReflectiveOperationException ignored) {
                        return null;
                    }
                }, this::isLiveMenuHidden);
            });
            owner.logInfo("hooked live-room menu tools");
        } catch (Throwable failure) {
            owner.logFailure(failure);
        }
        try {
            Class<?> fragment = loader.loadClass(setting + "UniversalSettingFragment");
            Class<?> itemType = loader.loadClass(setting + "UniversalSettingInteractData");
            Method activity = fragment.getSuperclass().getDeclaredMethod("getActivity");
            activity.setAccessible(true);
            Method componentId = itemType.getMethod("getComponentId");
            Method title = itemType.getMethod("getTitle");
            Method combine = fragment.getDeclaredMethod("combineCompsDataWithInsertData", List.class);
            owner.trackedHook(combine).intercept(chain -> {
                Object result = chain.proceed();
                if (!(result instanceof List)) return result;
                Map<String, String> catalog = new LinkedHashMap<>();
                List<?> visible = LiveMenu.filter((List<?>) result, item -> {
                    try {
                        int id = (int) componentId.invoke(item);
                        String label = HuyaCompatEntry.text(title.invoke(item)).trim();
                        String key = LiveMenu.activityKey(id, label);
                        if (key == null) return null;
                        String displayedTitle = label.isEmpty() ? "组件 " + id : label;
                        String titleKey = LiveMenu.activityTitleKey(displayedTitle);
                        catalog.put(key, displayedTitle);
                        catalog.put(titleKey, displayedTitle);
                        return LiveMenu.resolveActivitySetting(key, displayedTitle,
                                settingKey -> owner.preferences() != null && owner.preferences().contains(settingKey));
                    } catch (ReflectiveOperationException ignored) {
                        return null;
                    }
                }, this::isLiveMenuHidden);
                if (!catalog.isEmpty()) {
                    try {
                        Object host = activity.invoke(chain.getThisObject());
                        if (host instanceof Activity) {
                            registerLiveMenu(((Activity) host).getApplicationContext(), catalog);
                        }
                    } catch (ReflectiveOperationException failure) {
                        owner.logFailure(failure);
                    }
                }
                boolean hideAll = isLiveMenuHidden(LiveMenu.HIDE_ALL_ACTIVITIES);
                Object pager = HuyaCompatEntry.field(chain.getThisObject(), "viewPagerInteract");
                if (pager instanceof View) visibility.setHidden((View) pager, hideAll);
                return hideAll ? Collections.emptyList() : visible;
            });
            owner.logInfo("hooked live-room menu activities");
        } catch (Throwable failure) {
            owner.logFailure(failure);
        }
    }

    private boolean isLiveMenuHidden(String key) {
        return owner.preferences() != null && owner.preferences().getBoolean(key, false);
    }

    private void registerLiveMenu(Context context, Map<String, String> catalog) {
        liveMenuCatalogWriter.execute(() -> {
            SharedPreferences local = context.getSharedPreferences(LiveMenu.CATALOG, Context.MODE_PRIVATE);
            Bundle changes = new Bundle();
            for (Map.Entry<String, String> entry : catalog.entrySet()) {
                String label = entry.getValue();
                label = label.substring(0, Math.min(label.length(), LiveMenu.MAX_TITLE_LENGTH));
                if (!label.equals(local.getString(entry.getKey(), ""))) {
                    changes.putString(entry.getKey(), label);
                }
            }
            TaskLogProvider.saveLiveMenuCatalog(context, changes);
            long now = SystemClock.elapsedRealtime();
            if (now < nextLiveMenuCatalogSync) return;
            Bundle pending = new Bundle();
            for (Map.Entry<String, ?> entry : local.getAll().entrySet()) {
                if (!(entry.getValue() instanceof String)) continue;
                String label = (String) entry.getValue();
                if (!label.equals(publishedLiveMenuCatalog.get(entry.getKey()))) {
                    pending.putString(entry.getKey(), label);
                    if (pending.size() == 300) break;
                }
            }
            if (pending.isEmpty()) return;
            try {
                Bundle result = context.getContentResolver().call(TaskLogProvider.URI, LiveMenu.REGISTER, null, pending);
                if (result != null) {
                    for (String key : pending.keySet()) publishedLiveMenuCatalog.put(key, pending.getString(key));
                    return;
                }
            } catch (RuntimeException failure) {
                Log.i(TAG, "Live-room menu catalog saved for the Huya Plus settings shortcut");
            }
            nextLiveMenuCatalogSync = now + TimeUnit.SECONDS.toMillis(15);
        });
    }
}
