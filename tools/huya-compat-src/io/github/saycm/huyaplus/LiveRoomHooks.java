package io.github.saycm.huyaplus;

import android.content.res.Configuration;
import android.view.View;

import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
import java.net.URI;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.WeakHashMap;
import java.util.function.BiPredicate;

import static io.github.libxposed.api.XposedModule.PRIORITY_HIGHEST;

final class LiveRoomHooks {
    private static final String[] LIVE_REWARD_FLOAT_CLASSES = {
            "com.duowan.kiwi.adlivefloat.impl.view.livereward.HyLiveRewardFloatViewV2",
            "com.duowan.kiwi.livead.impl.adfloat.view.livereward.HyLiveRewardFloatViewV2"};
    private final HuyaCompatEntry owner;
    private final Map<View, Integer> hiddenHighlightMarks = new WeakHashMap<>();
    private final Set<View> trackedRightSidebarRoots =
            Collections.newSetFromMap(new WeakHashMap<>());
    private final Map<View, Integer> hiddenRightSidebars = new WeakHashMap<>();

    LiveRoomHooks(HuyaCompatEntry owner) {
        this.owner = owner;
    }

    void hookNativeLiveAdBanner(ClassLoader loader) {
        try {
            Class<?> type = loader.loadClass("com.duowan.kiwi.livead.api.adbanner.view.AdLiveBannerView");
            Method show = type.getDeclaredMethod("showAd", List.class, Map.class);
            Method hide = type.getMethod("hideAd");
            owner.trackedHook(show).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                hide.invoke(chain.getThisObject());
                owner.logInfo("blocked native live-room banner");
                return false;
            });
            owner.logInfo("hooked native live-room banner");
        } catch (Throwable failure) {
            owner.logFailure(failure);
        }
    }

    void hookNativeLiveAdFloat(ClassLoader loader) {
        try {
            Class<?> type;
            Class<?> ad;
            try {
                type = loader.loadClass("com.duowan.kiwi.livead.impl.adfloat.module.RevenueModule");
                ad = loader.loadClass("com.duowan.kiwi.livead.api.adfloat.data.Advertisement");
            } catch (ClassNotFoundException missing) {
                type = loader.loadClass("com.duowan.kiwi.adlivefloat.impl.module.AdLiveFloatModule");
                ad = loader.loadClass("com.duowan.kiwi.adlivefloat.api.data.Advertisement");
            }
            Class<?> liveAd = loader.loadClass("com.duowan.HUYA.LiveRoomAdvertise");
            Method display = type.getDeclaredMethod("displayAdByMethod", liveAd, ad, long.class, Map.class);
            owner.trackedHook(display).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                owner.logInfo("blocked native live-room floating promotion");
                return null;
            });
            owner.logInfo("hooked native live-room floating promotion");
        } catch (Throwable failure) {
            owner.logFailure(failure);
        }
        try {
            Class<?> type = loader.loadClass("com.duowan.kiwi.universal.live.pubscreen.biz.UniversalLiveAdFloat");
            Method visibility = type.getDeclaredMethod("changeFloatAdVisibilityIfNeed", boolean.class);
            owner.trackedHook(visibility).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                if (Boolean.TRUE.equals(chain.getArg(0))) {
                    owner.logInfo("hid live-room floating ad");
                    return chain.proceed(new Object[]{false});
                }
                return chain.proceed();
            });
            owner.logInfo("hooked live-room floating ad visibility");
        } catch (Throwable failure) {
            owner.logFailure(failure);
        }
    }

    void hookLiveRoomCards(ClassLoader classLoader, boolean campaigns, boolean cart,
            boolean landscapeSidebar) {
        if (campaigns) {
            try {
                Class<?> type = classLoader.loadClass(
                        "com.duowan.kiwi.universal.live.activitybar.banner.UniversalLiveBannerView");
                Method setData = type.getDeclaredMethod("setData", List.class);
                owner.trackedHook(setData).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                    Object data = chain.getArg(0);
                    if (data instanceof List && !((List<?>) data).isEmpty()) {
                        owner.logInfo("cleared live-room promotion banner");
                        return chain.proceed(new Object[]{new ArrayList<>()});
                    }
                    return chain.proceed();
                });
                owner.logInfo("hooked live-room promotion banner data");
            } catch (Throwable throwable) {
                owner.logFailure(throwable);
            }
        }
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.interaction.impl.view.UniversalComponentNavigationView");
            Class<?> itemType = classLoader.loadClass(
                    "com.duowan.kiwi.interaction.api.data.ComponentPanelItemInfo");
            Method setData = type.getDeclaredMethod("setAllTimeLimitComps", List.class);
            Method componentId = itemType.getMethod("getComponentId");
            Method componentName = itemType.getMethod("getComponentName");
            Method jumpUrl = itemType.getMethod("getJumpUrl", boolean.class);
            Method interactiveInfo = owner.findMethod(itemType, "getInteractiveComInfo", 0);
            hookCampaignShortcuts(setData, (item, view) -> {
                if (!itemType.isInstance(item)) {
                    return false;
                }
                try {
                    Object name = componentName.invoke(item);
                    if (cart && isShoppingShortcutName(name)) {
                        return true;
                    }
                    return (landscapeSidebar && interactiveInfo != null && isLandscape(view)
                            && isRewardShortcut(item, interactiveInfo))
                            || (campaigns && (Integer.valueOf(36305).equals(componentId.invoke(item))
                            || isCampaignShortcutName(name)
                            || isCampaignShortcutRoute(jumpUrl.invoke(item, false))
                            || isCampaignShortcutRoute(jumpUrl.invoke(item, true))));
                } catch (ReflectiveOperationException ignored) {
                    return false;
                }
            });
            owner.logInfo("hooked live-room campaign shortcuts");
        } catch (Throwable throwable) {
            owner.logFailure(throwable);
        }
        try {
            Class<?> bar = classLoader.loadClass(
                    "com.duowan.kiwi.inputbar.api.view.entryview.base.BottomBarEntryListView");
            Class<?> itemType = classLoader.loadClass(
                    "com.duowan.kiwi.inputbar.api.view.InputEntryData");
            Method entryType = itemType.getMethod("getType");
            Method title = itemType.getMethod("getTitle");
            Method actionUrl = itemType.getMethod("getActionUrl");
            Method portrait = actionUrl.getReturnType().getMethod("getPortrait");
            Method landscape = actionUrl.getReturnType().getMethod("getLandscape");
            hookCampaignShortcuts(bar.getDeclaredMethod("refreshAllEntryView", List.class),
                    (item, view) -> {
                if (!itemType.isInstance(item)) {
                    return false;
                }
                try {
                    int type = (int) entryType.invoke(item);
                    Object name = title.invoke(item);
                    if (cart && (type == 6 || isShoppingShortcutName(name))) {
                        return true;
                    }
                    if (!campaigns) {
                        return false;
                    }
                    // InputEntryType.Commercial, Game and HotPlay.
                    if (type == 3 || type == 4 || type == 10) {
                        return true;
                    }
                    Object route = actionUrl.invoke(item);
                    return isCampaignShortcutName(name)
                            || (route != null && (isCampaignShortcutRoute(portrait.invoke(route))
                                    || isCampaignShortcutRoute(landscape.invoke(route))));
                } catch (ReflectiveOperationException ignored) {
                    return false;
                }
            });
            owner.logInfo("hooked live-room input bar campaign shortcuts");
        } catch (Throwable throwable) {
            owner.logFailure(throwable);
        }
        if (campaigns) {
            try {
                Class<?> type = classLoader.loadClass("com.duowan.kiwi.popup.impl.PopupModule");
                Class<?> itemType = classLoader.loadClass("com.duowan.kiwi.popup.api.PopupItem");
                Method businessKey = itemType.getMethod("getBusinessKey");
                for (String name : new String[]{"tryShowPopup", "tryPlaceholderPopup"}) {
                    Method show = type.getDeclaredMethod(name, itemType);
                    owner.trackedHook(show).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                        Object item = chain.getArg(0);
                        Object key = item == null ? null : businessKey.invoke(item);
                        if ("cardcollectionactivity_streamertrigger".equals(key)) {
                            owner.logInfo("blocked card collection promotion before queueing");
                            return false;
                        }
                        if (key instanceof String && ((String) key).endsWith("_autotrigger")) {
                            owner.logInfo("blocked automatic live-room card before queueing");
                            return false;
                        }
                        return chain.proceed();
                    });
                }
                owner.logInfo("hooked automatic live-room cards");
            } catch (Throwable throwable) {
                owner.logFailure(throwable);
            }
        }
        if (campaigns || landscapeSidebar) {
            try {
                Class<?> type = classLoader.loadClass(
                        "com.huya.kiwi.hyext.delegate.api.HYExtRightTopWindowModeManager");
                Method create = owner.findMethod(type, "createFloatWindowItemView", 5);
                if (create != null) {
                    owner.trackedHook(create).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                        Object fragment = chain.getArg(1);
                        String promotionId = promotionMiniAppId(fragment);
                        if ((fragment == null || promotionId != null) && chain.getArg(2) != null
                                && (campaigns || (landscapeSidebar && Boolean.TRUE.equals(chain.getArg(4))))) {
                            owner.logInfo(promotionId != null ? "blocked promotion miniapp window app=" + promotionId
                                    : "blocked server-pushed live-room activity window");
                            return null;
                        }
                        return chain.proceed();
                    });
                    owner.logInfo("hooked promotional live-room window creation");
                }
            } catch (Throwable throwable) {
                owner.logFailure(throwable);
            }
        }
        if (campaigns) {
            try {
                Class<?> type = classLoader.loadClass(
                        "com.duowan.kiwi.livebizpopup.impl.AbsLiveRoomPopup");
                Method enqueue = type.getDeclaredMethod("enqueue", String.class, String.class,
                        classLoader.loadClass("com.duowan.kiwi.livebizpopup.api."
                                + "IHYRoomPopupPlugin$IHYChannelAvailabilityCheckCallback"));
                if (enqueue == null) {
                    return;
                }
                owner.trackedHook(enqueue).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                    Object id = chain.getArg(0);
                    if (id instanceof String && ((String) id).startsWith("floatball_ad_")) {
                        owner.logInfo("blocked live-room floating ad before queueing");
                        return null;
                    }
                    return chain.proceed();
                });
                owner.logInfo("hooked live-room floating ad queue");
            } catch (Throwable throwable) {
                owner.logFailure(throwable);
            }
        }
        if (cart) {
            try {
                Class<?> type = classLoader.loadClass(
                        "com.duowan.kiwi.inputbar.api.view.entryview.ShoppingEntryView");
                for (Constructor<?> constructor : type.getDeclaredConstructors()) {
                    owner.trackedHook(constructor).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                        Object result = chain.proceed();
                        Object target = chain.getThisObject();
                        if (target instanceof View) {
                            ((View) target).addOnAttachStateChangeListener(
                                    new View.OnAttachStateChangeListener() {
                                        @Override
                                        public void onViewAttachedToWindow(View view) {
                                            view.setVisibility(View.GONE);
                                        view.post(() -> view.setVisibility(View.GONE));
                                            owner.logInfo("hid live-room shopping entry");
                                        }

                                        @Override
                                        public void onViewDetachedFromWindow(View view) {
                                        }
                                    });
                        ((View) target).addOnLayoutChangeListener(
                                (changed, left, top, right, bottom,
                                        oldLeft, oldTop, oldRight, oldBottom) ->
                                        changed.setVisibility(View.GONE));
                        }
                        return result;
                    });
                }
                owner.logInfo("hooked live-room shopping entry");
            } catch (Throwable throwable) {
                owner.logFailure(throwable);
            }
        }
    }

    void hookLiveRedPacket(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.redpacket.impl.entity.RedPacketEntryView");
            hookRewardEntry(type);
            owner.logInfo("hooked live-room red packet entry");
        } catch (Throwable failure) {
            owner.logFailure(failure);
        }
        for (String name : LIVE_REWARD_FLOAT_CLASSES) {
            try {
                Class<?> type = classLoader.loadClass(name);
                hookRewardEntry(type);
                owner.logInfo("hooked live-room reward float " + name);
                break;
            } catch (ClassNotFoundException missing) {
                // Try the class location used by the other supported Huya version.
            } catch (Throwable failure) {
                owner.logFailure(failure);
                break;
            }
        }
    }

    private void hookRewardEntry(Class<?> type) {
        for (Constructor<?> constructor : type.getDeclaredConstructors()) {
            owner.trackedHook(constructor).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                Object result = chain.proceed();
                Object target = chain.getThisObject();
                if (target instanceof View) {
                    View view = (View) target;
                    hideRedPacketEntry(view);
                    view.addOnLayoutChangeListener(
                            (changed, left, top, right, bottom,
                                    oldLeft, oldTop, oldRight, oldBottom) ->
                                    hideRedPacketEntry((View) changed));
                }
                return result;
            });
        }
    }

    private void hideRedPacketEntry(View view) {
        if (view.getVisibility() != View.GONE) {
            view.setVisibility(View.GONE);
            owner.logInfo("hid live-room red packet entry");
        }
    }

    void hookWeekStarBanner(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.universal.live.activitybar.banner.UniversalTaskBannerView");
            for (Constructor<?> constructor : type.getDeclaredConstructors()) {
                owner.trackedHook(constructor).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                    Object result = chain.proceed();
                    Object target = chain.getThisObject();
                    if (target instanceof View) {
                        View view = (View) target;
                        hideWeekStarBanner(view);
                        view.addOnLayoutChangeListener(
                                (changed, left, top, right, bottom,
                                        oldLeft, oldTop, oldRight, oldBottom) ->
                                        hideWeekStarBanner((View) changed));
                    }
                    return result;
                });
            }
            owner.logInfo("hooked live-room task banner");
        } catch (Throwable failure) {
            owner.logFailure(failure);
        }
    }

    private void hideWeekStarBanner(View view) {
        if (view.getVisibility() != View.GONE) {
            view.setVisibility(View.GONE);
            owner.logInfo("hid live-room week star component");
        }
    }

    void hookLandscapeHighlightMark(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.livehighlightmark.impl.view.HighlightMarkView");
            Method setVisible = type.getDeclaredMethod("setVisible", boolean.class);
            owner.trackedHook(setVisible).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                Object result = chain.proceed();
                if (chain.getThisObject() instanceof View) {
                    updateHighlightMarkVisibility((View) chain.getThisObject());
                }
                return result;
            });
            for (Constructor<?> constructor : type.getDeclaredConstructors()) {
                owner.trackedHook(constructor).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                    Object result = chain.proceed();
                    Object target = chain.getThisObject();
                    if (target instanceof View) {
                        View view = (View) target;
                        updateHighlightMarkVisibility(view);
                        view.addOnLayoutChangeListener(
                                (changed, left, top, right, bottom,
                                        oldLeft, oldTop, oldRight, oldBottom) ->
                                        updateHighlightMarkVisibility((View) changed));
                    }
                    return result;
                });
            }
            owner.logInfo("hooked live-room highlight mark visibility");
        } catch (Throwable failure) {
            owner.logFailure(failure);
        }
    }

    private void updateHighlightMarkVisibility(View view) {
        updateLandscapeVisibility(view, isLandscape(view), hiddenHighlightMarks,
                "hid live-room highlight mark in landscape");
    }

    void hookLandscapeRewardShortcuts(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.interaction.impl.view.UniversalComponentNavigationView");
            Class<?> itemType = classLoader.loadClass(
                    "com.duowan.kiwi.interaction.api.data.ComponentPanelItemInfo");
            Method reminder = owner.findMethod(itemType, "getInteractiveComInfo", 0);
            Method setData = owner.findMethod(type, "setComponentData", 1);
            if (reminder == null || setData == null) {
                return;
            }
            owner.trackedHook(setData).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                Object data = chain.getArg(0);
                if (!(data instanceof List) || !isLandscape(chain.getThisObject())) {
                    return chain.proceed();
                }
                List<Object> filtered = new ArrayList<>((List<?>) data);
                if (!filtered.removeIf(item -> itemType.isInstance(item)
                        && isRewardShortcut(item, reminder))) {
                    return chain.proceed();
                }
                owner.logInfo("filtered landscape live-room reward shortcuts");
                return chain.proceed(new Object[]{filtered});
            });
            owner.logInfo("hooked landscape live-room reward shortcuts");
        } catch (Throwable failure) {
            owner.logFailure(failure);
        }
    }

    void hookLandscapeRightSidebar(ClassLoader classLoader) {
        hookLandscapeSidebarChild(classLoader,
                "com.duowan.kiwi.interaction.impl.view.ComponentNavigationV2");
        for (String name : LIVE_REWARD_FLOAT_CLASSES) {
            try {
                hookLandscapeSidebarView(classLoader.loadClass(name));
                break;
            } catch (ClassNotFoundException missing) {
                continue;
            }
        }
    }

    private void hookLandscapeSidebarChild(ClassLoader classLoader, String className) {
        try {
            hookLandscapeSidebarView(classLoader.loadClass(className));
        } catch (Throwable failure) {
            owner.logFailure(failure);
        }
    }

    private void hookLandscapeSidebarView(Class<?> type) {
        try {
            for (Constructor<?> constructor : type.getDeclaredConstructors()) {
                owner.trackedHook(constructor).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                    Object result = chain.proceed();
                    Object target = chain.getThisObject();
                    if (target instanceof View) {
                        ((View) target).addOnAttachStateChangeListener(
                                new View.OnAttachStateChangeListener() {
                                    @Override
                                    public void onViewAttachedToWindow(View view) {
                                        View root = view.getRootView();
                                        if (root == null) {
                                            return;
                                        }
                                        if (trackedRightSidebarRoots.add(root)) {
                                            root.getViewTreeObserver().addOnGlobalLayoutListener(
                                                    () -> updateRightSidebarVisibility(root));
                                        }
                                        updateRightSidebarVisibility(root);
                                    }

                                    @Override
                                    public void onViewDetachedFromWindow(View view) {
                                    }
                                });
                    }
                    return result;
                });
            }
            owner.logInfo("hooked landscape right sidebar " + type.getName());
        } catch (Throwable failure) {
            owner.logFailure(failure);
        }
    }

    private void updateRightSidebarVisibility(View root) {
        int id = root.getResources().getIdentifier(
                "fl_right_sidebar_container", "id", HuyaVersion.PACKAGE_NAME);
        if (id == 0) {
            return;
        }
        View sidebar = root.findViewById(id);
        if (sidebar == null) {
            return;
        }
        updateLandscapeVisibility(sidebar, isLandscape(root), hiddenRightSidebars,
                "hid live-room right sidebar in landscape");
    }

    private void updateLandscapeVisibility(View view, boolean landscape,
            Map<View, Integer> hidden, String message) {
        int visibility = view.getVisibility();
        if (landscape) {
            if (visibility != View.GONE) {
                hidden.put(view, visibility);
                view.setVisibility(View.GONE);
                owner.logInfo(message);
            }
        } else {
            Integer previous = hidden.remove(view);
            if (previous != null && visibility == View.GONE) {
                view.setVisibility(previous);
            }
        }
    }

    private static boolean isRewardShortcut(Object item, Method reminder) {
        try {
            Object button = HuyaCompatEntry.field(HuyaCompatEntry.field(reminder.invoke(item), "tReminderInfo"), "sButton");
            return button instanceof String && ((String) button).contains("领取");
        } catch (ReflectiveOperationException ignored) {
            return false;
        }
    }

    private static boolean isLandscape(Object target) {
        if (target == null) {
            return false;
        }
        if (target instanceof View) {
            return ((View) target).getResources().getConfiguration().orientation
                    == Configuration.ORIENTATION_LANDSCAPE;
        }
        try {
            Object value = target.getClass().getMethod("isLandscape").invoke(target);
            if (value instanceof Boolean) {
                return (Boolean) value;
            }
        } catch (ReflectiveOperationException ignored) {
            // Not every host type exposes its orientation.
        }
        return false;
    }

    private void hookCampaignShortcuts(Method refresh, BiPredicate<Object, Object> isCampaign) {
        owner.trackedHook(refresh).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
            Object data = chain.getArg(0);
            if (!(data instanceof List)) {
                return chain.proceed();
            }
            List<?> items = (List<?>) data;
            Object target = chain.getThisObject();
            List<Object> filtered = new ArrayList<>(items);
            if (!filtered.removeIf(item -> isCampaign.test(item, target))) {
                return chain.proceed();
            }
            owner.logInfo("filtered live-room promotion entries via " + refresh.getName());
            return chain.proceed(new Object[]{filtered});
        });
    }

    private static String promotionMiniAppId(Object fragment) {
        if (fragment == null) return null;
        try {
            Object info = fragment.getClass().getMethod("getMiniAppInfo").invoke(fragment);
            if (info == null) return null;
            Object uuid = info.getClass().getMethod("getExtUuid").invoke(info);
            return "sbn47atc".equals(uuid) || "v35epxya".equals(uuid) ? (String) uuid : null;
        } catch (ReflectiveOperationException | RuntimeException | LinkageError ignored) {
            return null;
        }
    }

    private static boolean isCampaignShortcutName(Object name) {
        return "抽手机".equals(name) || "集卡".equals(name) || "集卡领虎牙币".equals(name)
                || "集五卡·瓜分10万奖金".equals(name) || "守护幸运抽".equals(name);
    }

    private static boolean isShoppingShortcutName(Object name) {
        return name instanceof String && ((String) name).contains("小黄车");
    }

    private static boolean isCampaignShortcutRoute(Object value) {
        return isCardCollectionRoute(value)
                || isRoute(value, "zt.huya.com", "/688005a6/mobile/index.html");
    }

    private static boolean isCardCollectionRoute(Object value) {
        return isRoute(value, "hd.huya.com", "/hyfe/revenue-business/cards-pot.html")
                || isRoute(value, "zt.huya.com", "/31bf1210/mobile/index.html");
    }

    private static boolean isRoute(Object value, String host, String path) {
        if (!(value instanceof String)) {
            return false;
        }
        try {
            URI route = URI.create((String) value);
            return host.equalsIgnoreCase(route.getHost()) && path.equals(route.getPath());
        } catch (IllegalArgumentException ignored) {
            return false;
        }
    }
}
