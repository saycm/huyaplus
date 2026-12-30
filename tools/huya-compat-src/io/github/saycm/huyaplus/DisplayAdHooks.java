package io.github.saycm.huyaplus;

import android.util.Log;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;

import static io.github.libxposed.api.XposedModule.PRIORITY_HIGHEST;
import static io.github.saycm.huyaplus.HuyaCompatEntry.TAG;

final class DisplayAdHooks {
    private static final String AD_SPLASH_FRAGMENT_CLASS =
            "com.duowan.kiwi.adsplash.view.AdSplashFragment";
    private final HuyaCompatEntry owner;
    private final ViewVisibility categoryBannerVisibility = new ViewVisibility();

    DisplayAdHooks(HuyaCompatEntry owner) {
        this.owner = owner;
    }

    void hookVipAdFilter(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.popup.impl.pubscreen.PopupStrategyConditionHelper");
            Class<?> itemType = classLoader.loadClass("com.duowan.kiwi.popup.api.PopupItem");
            Method summary = itemType.getMethod("getSummary");
            Method filter = type.getDeclaredMethod("checkPlatformVipFilter", itemType);
            owner.trackedHook(filter).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                Object item = chain.getArg(0);
                Object flag = item == null ? null
                        : HuyaCompatEntry.field(summary.invoke(item), "iIsNoShowForPlatformVip");
                if (flag instanceof Number && ((Number) flag).intValue() == 1) {
                    owner.logInfo("blocked VIP-exempt live-room ad");
                    return false;
                }
                return chain.proceed();
            });
            owner.logInfo("hooked VIP-exempt live-room ad filter");
        } catch (Throwable throwable) {
            owner.logFailure(throwable);
        }
    }

    void hookVip4KPlayback(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.live.vip4k.Vip4KPlayHelper");
            Method active = type.getDeclaredMethod("isPlatformVipActive");
            // Use the existing member playback branch only inside the 4K helper.
            // Stream availability and CDN authentication still use Huya's data.
            owner.trackedHook(active).setPriority(PRIORITY_HIGHEST).intercept(chain -> true);
            owner.logInfo("hooked experimental 4K playback branch");
        } catch (Throwable throwable) {
            owner.logFailure(throwable);
        }
    }

    void hookImmerseFeedAds(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.immersepage.impl.data.ImmerseDataManagerImpl");
            Method filterList = owner.findMethod(type, "filterList", 3);
            if (filterList == null) {
                return;
            }
            owner.trackedHook(filterList).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                return filterImmerseAds(chain.proceed(), "immersive feed");
            });
            owner.logInfo("hooked immersive recommendation feed ads");

            Class<?> callback = classLoader.loadClass(
                    "com.duowan.kiwi.immersepage.impl.data.IImmerseDataManager$InertItemCallback");
            Method insertAd = type.getDeclaredMethod(
                    "insertAdIfNeed", int.class, ArrayList.class, List.class, callback);
            owner.trackedHook(insertAd).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                if (((List<?>) chain.getArg(1)).isEmpty()) return chain.proceed();
                // Huya leaves the list and its callback untouched when there is no ad to insert.
                owner.logInfo("blocked immersive swipe ad insertion");
                return null;
            });
            owner.logInfo("hooked immersive swipe ad insertion");
        } catch (Throwable throwable) {
            owner.logFailure(throwable);
        }
        try {
            Class<?> adapter = classLoader.loadClass(
                    "com.duowan.kiwi.universalslide.impl.adapter.UniversalSlideAdapter");
            Method filter = adapter.getDeclaredMethod("filterSupportedItems", List.class);
            owner.trackedHook(filter).setPriority(PRIORITY_HIGHEST).intercept(chain ->
                    filterImmerseAds(chain.proceed(), "swipe list"));
            owner.logInfo("hooked swipe list ad filter");
        } catch (Throwable throwable) {
            owner.logFailure(throwable);
        }
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.list.homepage.tab.recommend.BaseRecommendPresenter");
            Method gridItems = owner.findMethod(type, "getGridGameCardItemList", 3);
            if (gridItems != null) {
                owner.trackedHook(gridItems).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                    Object result = chain.proceed();
                    if (!(result instanceof List)) {
                        return result;
                    }
                    List<?> original = (List<?>) result;
                    List<Object> filtered = new ArrayList<>(original.size());
                    for (Object item : original) {
                        if (!isAdLineItem(item)) {
                            filtered.add(item);
                        }
                    }
                    int removed = original.size() - filtered.size();
                    if (removed > 0) {
                        owner.logInfo("filtered " + removed + " recommendation grid ads");
                        return filtered;
                    }
                    return result;
                });
                owner.logInfo("hooked recommendation grid ads");
            }
        } catch (Throwable throwable) {
            owner.logFailure(throwable);
        }
    }

    private Object filterImmerseAds(Object result, String source) {
        if (!(result instanceof List)) return result;
        List<?> original = (List<?>) result;
        List<Object> filtered = new ArrayList<>(original.size());
        for (Object item : original) {
            if (!isImmerseAdItem(item)) filtered.add(item);
        }
        int removed = original.size() - filtered.size();
        if (removed == 0) return result;
        owner.logInfo("filtered " + removed + " ads from " + source);
        return filtered;
    }

    private static boolean isImmerseAdItem(Object item) {
        if (item == null) {
            return false;
        }
        if ("com.duowan.HUYA.UserRecItem".equals(item.getClass().getName())) {
            Object ads = HuyaCompatEntry.field(HuyaCompatEntry.field(item, "tMCard"), "vAdCard");
            return ads instanceof List && !((List<?>) ads).isEmpty();
        }
        try {
            Object itemType = item.getClass().getMethod("getItemType").invoke(item);
            String name = String.valueOf(itemType);
            return "AD_VIDEO".equals(name)
                    || "HOME_NATIVE_AD".equals(name)
                    || "HOT_LIVE_AD_VIDEO".equals(name)
                    || "LIVE_LIST_AD_VIDEO".equals(name);
        } catch (Throwable throwable) {
            return false;
        }
    }

    void hookDisplayAds(ClassLoader classLoader) {
        hookHomepageSignPopup(classLoader);
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.adsplash.controller.AdRouter");
            Method route = owner.findMethod(type, "isNeedShowAdSplash", 4);
            if (route != null) {
                owner.trackedHook(route).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                    // 6 is Huya's own "splash disabled" result. The caller still
                    // completes its normal NO_AD callbacks and opens the homepage.
                    owner.logInfo("blocked splash before display");
                    return 6;
                });
                owner.logInfo("hooked splash display decision");
            }
        } catch (Throwable throwable) {
            owner.logFailure(throwable);
        }
        try {
            Class<?> type = classLoader.loadClass("com.duowan.kiwi.ad.impl.HyAdModule");
            Method shield = owner.findMethod(type, "isNeedShieldAdOutLivingRoom", 0);
            if (shield != null) {
                owner.trackedHook(shield).setPriority(PRIORITY_HIGHEST).intercept(chain -> true);
                // The in-room shield also guards rewarded-ad requests, so leave it alone.
                owner.logInfo("enabled ordinary ad request shield");
            }
        } catch (Throwable throwable) {
            owner.logFailure(throwable);
        }
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.list.patface.chain.PatFaceInterceptorChain");
            Method proceed = type.getDeclaredMethod("proceed", int.class);
            owner.trackedHook(proceed).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                // Stop before constructing or enqueuing the promotional dialog.
                owner.logInfo("blocked automatic promotion location=" + chain.getArg(0));
                return false;
            });
            owner.logInfo("hooked automatic promotion decision");
        } catch (Throwable throwable) {
            owner.logFailure(throwable);
        }
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.list.homepage.tab.recommend.BaseRecommendPresenter");
            Method callback = owner.findMethod(type, "onLiveListAdBack", 4);
            if (callback != null) {
                owner.trackedHook(callback).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                    owner.logInfo("blocked recommendation ad injection ad="
                            + HuyaCompatEntry.field(chain.getArg(0), "iId"));
                    return null;
                });
                owner.logInfo("hooked recommendation ad injection");
            }
            Class<?> themeType = classLoader.loadClass("com.duowan.HUYA.MHotRecTheme");
            Method insertGrid = null;
            for (String name : new String[]{"n0", "o0"}) {
                try {
                    insertGrid = type.getDeclaredMethod(name, List.class, themeType, Map.class);
                    break;
                } catch (NoSuchMethodException missing) {
                    continue;
                }
            }
            if (insertGrid == null) {
                throw new NoSuchMethodException(
                        type.getName() + ".n0/o0(List,MHotRecTheme,Map)");
            }
            owner.trackedHook(insertGrid).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                Object result = chain.proceed();
                Object output = chain.getArg(0);
                if (!(output instanceof List)) {
                    return result;
                }
                List<?> items = (List<?>) output;
                int removed = 0;
                for (int index = items.size() - 1; index >= 0; index--) {
                    if (isAdLineItem(items.get(index))) {
                        items.remove(index);
                        removed++;
                    }
                }
                if (removed > 0) {
                    owner.logInfo("filtered " + removed
                            + " ads after recommendation grid insertion");
                }
                return result;
            });
            owner.logInfo("hooked recommendation grid insertion");
        } catch (Throwable throwable) {
            owner.logFailure(throwable);
        }
    }

    void hookOfflineRoomAd(ClassLoader loader) {
        try {
            Class<?> view = loader.loadClass("com.duowan.kiwi.liveend.impl.views.NotLivingView");
            Class<?> event = loader.loadClass(
                    "com.duowan.kiwi.livead.api.adplugin.event.IPresenterAdEvent$ShowNotLiveAdEvent");
            Method show = view.getDeclaredMethod("onShowStopLiveAdEvent", event);
            owner.trackedHook(show).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                owner.applied("已阻止下播页自动播放广告");
                owner.logInfo("blocked offline-room autoplay ad");
                return null;
            });
        } catch (Throwable failure) {
            owner.logFailure(failure);
        }
    }

    private void hookHomepageSignPopup(ClassLoader loader) {
        try {
            Class<?> type = loader.loadClass("com.duowan.kiwi.base.homepage.coinsigntask.CoinSignTaskDialogHelper");
            Method delay = type.getDeclaredMethod("needDelayInitOther", String.class);
            Method show = type.getDeclaredMethod("tryShow", String.class, boolean.class);
            Method recover = type.getDeclaredMethod("recoveryDelayActionIfNeed");
            if (delay.getReturnType() != boolean.class || show.getReturnType() != void.class
                    || recover.getReturnType() != void.class) {
                throw new NoSuchMethodException("Homepage sign popup interfaces");
            }
            recover.setAccessible(true);
            owner.trackedHook(delay).intercept(chain ->
                    owner.isEnabled(GlassSettings.KEY_ADS) ? false : chain.proceed());
            owner.trackedHook(show).intercept(chain -> {
                if (!owner.isEnabled(GlassSettings.KEY_ADS)) return chain.proceed();
                recover.invoke(chain.getThisObject());
                owner.logInfo("blocked homepage sign promotion before queueing");
                return null;
            });
            owner.logInfo("hooked homepage sign promotion");
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
        }
    }

    void hookCategoryBannerAds(ClassLoader loader) {
        try {
            Class<?> type = loader.loadClass("com.duowan.kiwi.list.component.BannerComponent$BannerViewObject");
            java.lang.reflect.Field items = type.getField("mBannerItems");
            for (java.lang.reflect.Constructor<?> constructor : type.getDeclaredConstructors()) {
                owner.trackedHook(constructor).intercept(chain -> {
                    Object result = chain.proceed();
                    if (!owner.isEnabled(GlassSettings.KEY_ADS)) return result;
                    Object value = items.get(chain.getThisObject());
                    if (!(value instanceof List)) return result;
                    List<?> original = (List<?>) value;
                    List<Object> visible = new ArrayList<>();
                    for (Object banner : original) if (!isCategoryBannerAd(banner)) visible.add(banner);
                    if (visible.size() != original.size()) {
                        // Set the new model's list, preserving caller-owned input and normal banners.
                        items.set(chain.getThisObject(), visible);
                        owner.applied("已过滤分类广告横幅");
                        owner.logInfo("filtered category banner ads count=" + (original.size() - visible.size()));
                    }
                    return result;
                });
            }
            owner.logInfo("hooked category carousel commercial banners");
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
        }
        try {
            Class<?> banner = loader.loadClass("com.duowan.kiwi.ui.widget.BannerView");
            Class<?> clearType = loader.loadClass("com.duowan.kiwi.ui.widget.BannerView$OnBannerClearListener");
            Method clear = clearType.getMethod("onBannerCleared");
            Method init = banner.getDeclaredMethod("init", List.class);
            owner.trackedHook(init).intercept(chain -> {
                boolean hideCategory = owner.preferences() != null && owner.preferences().getBoolean(
                        GlassSettings.NavigationEntry.HOME_CATEGORY_BANNER.key, false);
                if ((!hideCategory && !owner.isEnabled(GlassSettings.KEY_ADS))
                        || !(chain.getArg(0) instanceof List)) return chain.proceed();
                List<?> original = (List<?>) chain.getArg(0);
                List<Object> visible = new ArrayList<>();
                StringBuilder types = new StringBuilder();
                for (Object item : original) {
                    types.append(HuyaCompatEntry.field(item, "iType")).append(',');
                    if (!isCategoryBannerAd(item)) visible.add(item);
                }
                Log.i("HuyaPlusBanner", "category banner bind count=" + original.size() + " types=" + types);
                Object view = chain.getThisObject();
                if (!hideCategory && visible.size() == original.size()) {
                    if (!visible.isEmpty() && view instanceof android.view.View)
                        categoryBannerVisibility.setHidden((android.view.View) view, false);
                    return chain.proceed();
                }
                if (hideCategory || visible.isEmpty()) {
                    if (view instanceof android.view.View)
                        categoryBannerVisibility.setHidden((android.view.View) view, true);
                    Object callback = HuyaCompatEntry.field(view, "mOnBannerClearListener");
                    if (clearType.isInstance(callback)) HuyaCompatEntry.getMainHandler().post(() -> {
                        // Defer row removal until RecyclerView finishes binding; ignore a recycled view.
                        if (!categoryBannerVisibility.isHidden(view)
                                || HuyaCompatEntry.field(view, "mOnBannerClearListener") != callback) return;
                        try { clear.invoke(callback); }
                        catch (ReflectiveOperationException | RuntimeException failure) { owner.logFailure(failure); }
                    });
                    Log.i("HuyaPlusBanner", "removed category carousel and its placeholder");
                    return null;
                }
                if (view instanceof android.view.View)
                    categoryBannerVisibility.setHidden((android.view.View) view, false);
                Object[] args = chain.getArgs().toArray();
                args[0] = visible;
                return chain.proceed(args);
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
        }
    }

    private static boolean isCategoryBannerAd(Object banner) {
        if (banner == null || !"com.duowan.HUYA.BannerItem".equals(banner.getClass().getName())) return false;
        Object type = HuyaCompatEntry.field(banner, "iType");
        // BannerView uses type 6 for its local advertising branch; type 8 is an activity banner.
        return type instanceof Number && ((Number) type).intValue() == 6;
    }

    void hookListAds(ClassLoader classLoader) {
        List<String> mutations = Arrays.asList(
                "replace", "replaceAndNotify", "replaceData", "add", "addAndNotify",
                "insert", "insertAndNotify", "insertList", "insertListAndNotify",
                "insertItemAndNotify", "insertItemDataOnly",
                "insertItemListAndNotify", "insertItemListDataOnly");
        for (String name : new String[]{
                "com.duowan.kiwi.listframe.adapter.ListLineRecyclerViewAdapter",
                "com.duowan.kiwi.listframe.adapter.HeaderFooterListLineAdapter",
                "com.duowan.kiwi.listline.ListLineAdapter"}) {
            try {
                Class<?> type = classLoader.loadClass(name);
                int count = 0;
                for (Method method : type.getDeclaredMethods()) {
                    if (!mutations.contains(method.getName())
                            || method.getReturnType() != void.class
                            || method.getParameterCount() == 0) {
                        continue;
                    }
                    Class<?> first = method.getParameterTypes()[0];
                    if (first != List.class && !"com.duowan.kiwi.listframe.component.LineItem"
                            .equals(first.getName())) {
                        continue;
                    }
                    owner.trackedHook(method).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                        Object input = chain.getArg(0);
                        if (input instanceof List) {
                            List<?> original = (List<?>) input;
                            List<Object> filtered = new ArrayList<>(original.size());
                            for (Object item : original) {
                                if (!isAdLineItem(item)) {
                                    filtered.add(item);
                                }
                            }
                            int removed = original.size() - filtered.size();
                            if (removed > 0) {
                                Object[] args = chain.getArgs().toArray();
                                args[0] = filtered;
                                owner.logInfo("filtered " + removed
                                        + " list ads via " + chain.getExecutable().getName());
                                return chain.proceed(args);
                            }
                        } else if (isAdLineItem(input)) {
                            // Skip the notification as well as the insertion.
                            owner.logInfo("blocked single list ad");
                            return null;
                        }
                        return chain.proceed();
                    });
                    count++;
                }
                if (count == 0) {
                    owner.logFailure(new NoSuchMethodException(name + " list mutation interfaces"));
                }
                owner.logInfo("hooked " + name + " mutations=" + count);
            } catch (Throwable throwable) {
                owner.logFailure(throwable);
            }
        }
    }

    private static boolean isAdLineItem(Object item) {
        if (item == null) {
            return false;
        }
        try {
            Object view = item.getClass().getMethod("getLineItem").invoke(item);
            if (view == null) {
                return false;
            }
            String name = view.getClass().getName();
            if ("com.duowan.kiwi.list.component.BannerComponent$BannerViewObject".equals(name)) {
                Object data = HuyaCompatEntry.field(view, "mBannerItems");
                if (!(data instanceof List)) return false;
                for (Object banner : (List<?>) data) if (!isCategoryBannerAd(banner)) return false;
                // Empty or wholly commercial carousel rows must not reserve screen height.
                return true;
            }
            if ("com.duowan.kiwi.list.component.RecommendAdComponent$ViewObject".equals(name)
                    || "com.duowan.kiwi.ad.ui.BigPicAdComponentViewObject".equals(name)
                    || "com.duowan.kiwi.ad.ui.SmallPicAdComponentViewObject".equals(name)) {
                return true;
            }
            if (HuyaCompatEntry.field(view, "liveListAdInfo") != null
                    || HuyaCompatEntry.field(view, "mLiveListAdInfo") != null) {
                return true;
            }
            Object user = "com.duowan.HUYA.UserRecItem".equals(name)
                    ? view : HuyaCompatEntry.field(view, "userRecItem");
            if (user == null) {
                user = HuyaCompatEntry.field(view, "mUserRecItem");
            }
            Object card = HuyaCompatEntry.field(user, "tMCard");
            Object kind = HuyaCompatEntry.field(card, "iCardType");
            Object ads = HuyaCompatEntry.field(card, "vAdCard");
            return kind instanceof Number && ((Number) kind).intValue() == 4
                    && ads instanceof List && !((List<?>) ads).isEmpty();
        } catch (Throwable throwable) {
            // Unknown rows keep their original behavior.
            return false;
        }
    }

    void hookStartupGuide(ClassLoader classLoader) {
        ReflectiveOperationException missing = null;
        for (String name : new String[]{"ryxq.weg", "ryxq.uzb", "ryxq.q2c", "ryxq.n2c", "ryxq.a0c"}) {
            try {
                Class<?> type = classLoader.loadClass(name);
                Method setVisibility = type.getDeclaredMethod("shouldShowGuideDialog", boolean.class);
                Method shouldShow = type.getDeclaredMethod("shouldShowGuideDialog");
                owner.trackedHook(setVisibility).intercept(chain -> chain.proceed(new Object[]{false}));
                owner.trackedHook(shouldShow).intercept(chain -> false);
                owner.logInfo("hooked startup guide display " + name);
                return;
            } catch (ClassNotFoundException | NoSuchMethodException failure) {
                missing = failure;
            } catch (Throwable failure) {
                owner.logFailure(failure);
                return;
            }
        }
        if (missing != null) owner.logFailure(missing);
    }

    void hookSplash(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass(AD_SPLASH_FRAGMENT_CLASS);
            Method visible = owner.findMethod(type, "onVisibleToUser", 0);
            if (visible == null) {
                Log.w(TAG, "AdSplashFragment.onVisibleToUser not found");
                return;
            }

            owner.trackedHook(visible).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                Object result = chain.proceed();
                Object fragment = chain.getThisObject();
                if (fragment == null) {
                    return result;
                }
                HuyaCompatEntry.getMainHandler().post(() -> {
                    try {
                        Method dismiss = fragment.getClass().getMethod(
                                "dismissWhenError", String.class);
                        dismiss.invoke(fragment, "module_skip_splash");
                        Log.i(TAG, "skipped splash ad");
                    } catch (Throwable throwable) {
                        Log.w(TAG, "splash dismiss failed", throwable);
                    }
                });
                return result;
            });
            Log.i(TAG, "hooked " + AD_SPLASH_FRAGMENT_CLASS + ".onVisibleToUser/0");
        } catch (Throwable throwable) {
            Log.w(TAG, "splash init failed", throwable);
            owner.logFailure(throwable);
        }
    }
}
