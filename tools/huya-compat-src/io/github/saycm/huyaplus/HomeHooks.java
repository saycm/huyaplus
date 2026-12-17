package io.github.saycm.huyaplus;

import android.content.res.ColorStateList;
import android.view.View;
import android.view.ViewParent;
import android.widget.LinearLayout;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.WeakHashMap;

import static io.github.libxposed.api.XposedModule.PRIORITY_HIGHEST;

final class HomeHooks {
    private final HuyaCompatEntry owner;
    private final ViewVisibility visibility;
    private final Map<Object, GlassSettings.NavigationEntry> navigationItems = new WeakHashMap<>();
    private final Set<Object> followHotRows = Collections.synchronizedSet(
            Collections.newSetFromMap(new WeakHashMap<>()));

    HomeHooks(HuyaCompatEntry owner, ViewVisibility visibility) {
        this.owner = owner;
        this.visibility = visibility;
    }

    void hookNavigationVisibility(ClassLoader loader) {
        try {
            Class<?> helper = loader.loadClass("com.duowan.kiwi.list.homepage.HomepageTabHelper");
            Class<?> tab = loader.loadClass("com.duowan.kiwi.homepage.IHomepageFragmentContainer$c");
            Class<?> bar = loader.loadClass("com.duowan.kiwi.homepage.CustomBar");
            Class<?> skin = loader.loadClass("com.duowan.yyprotocol.ResFile");
            Method toBarItem = helper.getDeclaredMethod("k", tab);
            Method init = bar.getDeclaredMethod("init", List.class, skin, ColorStateList.class, boolean.class);
            Method update = bar.getDeclaredMethod("updateBarItem", List.class, int.class);
            owner.trackedHook(toBarItem).intercept(chain -> {
                Object item = chain.proceed();
                // The helper sets h from HomeTab.getValue() before building the visual item.
                GlassSettings.NavigationEntry entry = GlassSettings.NavigationEntry.forTab(
                        HuyaCompatEntry.field(chain.getArg(0), "h"));
                if (item != null && entry != null) navigationItems.put(item, entry);
                return item;
            });
            for (Method method : new Method[]{init, update}) {
                owner.trackedHook(method).intercept(chain -> {
                    Object result = chain.proceed();
                    updateNavigationBar(chain.getThisObject(), chain.getArg(0));
                    return result;
                });
            }
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
        }
    }

    void hookHomeHotTab(ClassLoader loader) {
        try {
            Method update = loader.loadClass("com.duowan.kiwi.list.homepage.tab.HotLiveAdapter")
                    .getDeclaredMethod("updateTopGame", List.class);
            owner.trackedHook(update).intercept(chain -> {
                Object data = chain.getArg(0);
                boolean hot = shouldHide(GlassSettings.NavigationEntry.HOME_HOT_TAB);
                boolean entertainment = shouldHide(GlassSettings.NavigationEntry.HOME_ENTERTAINMENT_TAB);
                boolean annualTeam = shouldHide(GlassSettings.NavigationEntry.HOME_ANNUAL_TEAM_TAB);
                boolean annualFinals = shouldHide(GlassSettings.NavigationEntry.HOME_ANNUAL_FINALS_TAB);
                if (!(data instanceof List) || (!hot && !entertainment && !annualTeam && !annualFinals)) {
                    return chain.proceed();
                }
                List<?> tabs = (List<?>) data;
                List<Object> visible = new ArrayList<>();
                for (Object tab : tabs) {
                    Object shortName = HuyaCompatEntry.field(tab, "sGameNameShort");
                    Object title = shortName instanceof String && !((String) shortName).isEmpty()
                            ? shortName : HuyaCompatEntry.field(tab, "sName");
                    if ((hot && "热门".equals(title))
                            || (entertainment && "娱乐".equals(title))
                            || (annualTeam && "年度团队赛".equals(title))
                            || (annualFinals && ("年度总决选".equals(title) || "年度总决赛".equals(title)))) continue;
                    visible.add(tab);
                }
                return visible.size() == tabs.size() ? chain.proceed()
                        : chain.proceed(new Object[]{visible});
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
        }
    }

    void hookHomeGameEntry(ClassLoader loader) {
        try {
            Class<?> item = loader.loadClass("com.duowan.HUYA.HomePageEntranceItem");
            Method enabled = loader.loadClass("com.duowan.kiwi.list.view.EntranceItemView")
                    .getDeclaredMethod("enableShowEntry", item);
            owner.trackedHook(enabled).intercept(chain ->
                    shouldHide(GlassSettings.NavigationEntry.HOME_GAME_ENTRY)
                            && Integer.valueOf(0).equals(HuyaCompatEntry.field(chain.getArg(0), "iHomePageEntranceType"))
                            ? false : chain.proceed());
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
        }
    }

    void hookFollowRelatedVideos(ClassLoader loader) {
        try {
            Class<?> response = loader.loadClass("com.duowan.HUYA.GetMobileSubscribeTabRcmdFlowRsp");
            Class<?> mode = loader.loadClass("com.duowan.kiwi.listframe.RefreshListener$RefreshMode");
            Method handle = loader.loadClass(
                    "com.duowan.biz.subscribe.impl.tab.newsubscribe.LoginSubscribeDataPresenter")
                    .getDeclaredMethod("handleSubThreeResponse", mode, response, boolean.class);
            Method clone = response.getMethod("clone");
            Field videos = response.getField("vMixItem");
            Field hasMore = response.getField("iMixHasMore");
            owner.trackedHook(handle).intercept(chain -> {
                Object original = chain.getArg(1);
                if (!shouldHide(GlassSettings.NavigationEntry.FOLLOW_RELATED_VIDEO) || original == null) {
                    return chain.proceed();
                }
                Object filtered;
                try {
                    // Module 4 renders the related-video heading and cards; retain the shared response.
                    filtered = clone.invoke(original);
                    videos.set(filtered, new ArrayList<>());
                    hasMore.setInt(filtered, 0);
                } catch (ReflectiveOperationException | RuntimeException failure) {
                    owner.logFailure(failure);
                    return chain.proceed();
                }
                return chain.proceed(new Object[]{chain.getArg(0), filtered, chain.getArg(2)});
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
        }
    }

    void hookHomeFeedFilters(ClassLoader loader) {
        try {
            Class<?> category = loader.loadClass(
                    "com.duowan.kiwi.list.homepage.tab.classification.ClassificationFragment");
            Class<?> child = loader.loadClass(
                    "com.duowan.kiwi.list.homepage.tab.classification.HotChildFragment");
            Class<?> follow = loader.loadClass("com.duowan.biz.subscribe.impl.tab.newsubscribe.LoginSubscribeFragment");
            Class<?> mode = loader.loadClass("com.duowan.kiwi.listframe.RefreshListener$RefreshMode");
            Method refresh = loader.loadClass("com.duowan.kiwi.listframe.BaseFeatureConfigFragment")
                    .getDeclaredMethod("endRefresh", List.class, mode);
            owner.trackedHook(refresh).intercept(chain -> {
                if (!(chain.getArg(0) instanceof List)) return chain.proceed();
                List<?> original = (List<?>) chain.getArg(0);
                List<?> visible = original;
                if (follow.isInstance(chain.getThisObject())) {
                    visible = filterFollowRecommendations(original);
                } else if (shouldHide(GlassSettings.NavigationEntry.CATEGORY_VIDEO)
                        && (category.isInstance(chain.getThisObject()) || child.isInstance(chain.getThisObject()))) {
                    List<Object> filtered = new ArrayList<>(original);
                    if (filtered.removeIf(HomeHooks::isRecommendVideo)) {
                        visible = filtered;
                        owner.logInfo("filtered videos from live category list");
                    }
                }
                if (visible == original) return chain.proceed();
                return chain.proceed(new Object[]{visible, chain.getArg(1)});
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
        }
    }

    void hookFollowRecommendationRows(ClassLoader loader) {
        try {
            Class<?> mode = loader.loadClass("com.duowan.kiwi.listframe.RefreshListener$RefreshMode");
            Method refresh = loader.loadClass("com.duowan.biz.subscribe.impl.tab.newsubscribe.LoginSubscribeFragment")
                    .getDeclaredMethod("endRefresh", List.class, mode, boolean.class);
            owner.trackedHook(refresh).intercept(chain -> {
                // Remember recommendations even when hidden pages cache them or later responses replace metadata.
                // Filtering runs at the base renderer after the host has merged its unchanged lazy cache.
                Object presenter = HuyaCompatEntry.field(chain.getThisObject(), "mPresenter");
                Object cards = HuyaCompatEntry.field(presenter, "oldRecLineItemList");
                if (cards instanceof List) followHotRows.addAll((List<?>) cards);
                Object title = HuyaCompatEntry.field(presenter, "oldTitleItem");
                Object footer = HuyaCompatEntry.field(presenter, "oldCheckAllLabel");
                if (title != null) followHotRows.add(title);
                if (footer != null) followHotRows.add(footer);
                return chain.proceed();
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
        }
    }

    private List<?> filterFollowRecommendations(List<?> original) {
        boolean anchors = shouldHide(GlassSettings.NavigationEntry.FOLLOW_RECOMMEND_ANCHOR);
        boolean hot = shouldHide(GlassSettings.NavigationEntry.FOLLOW_HOT_LIVE);
        boolean videos = shouldHide(GlassSettings.NavigationEntry.FOLLOW_RELATED_VIDEO);
        if (!anchors && !hot && !videos) return original;
        List<Object> visible = new ArrayList<>();
        for (Object line : original) {
            if (hot && followHotRows.contains(line)) continue;
            if ((anchors || videos) && line != null) {
                try {
                    Object row = line.getClass().getMethod("getLineItem").invoke(line);
                    if (row != null) {
                        String type = row.getClass().getName();
                        if (anchors && ("com.duowan.biz.subscribe.impl.tab.newsubscribe.component."
                                + "SubscribeRecommendAnchorListComponent$ViewObject").equals(type)) continue;
                        if (videos && ("com.duowan.biz.subscribe.impl.tab.newsubscribe.component."
                                + "SubscribeNewVideoComponent$ViewObject").equals(type)) continue;
                    }
                } catch (ReflectiveOperationException | RuntimeException ignored) {
                    // Keep unfamiliar rows supplied by the host.
                }
            }
            visible.add(line);
        }
        if (visible.size() == original.size()) return original;
        owner.logInfo("filtered follow recommendations anchors=" + anchors + " hot=" + hot + " videos=" + videos);
        return visible;
    }

    private void updateNavigationBar(Object bar, Object data) {
        Object container = HuyaCompatEntry.field(bar, "mTabContainer");
        if (!(container instanceof LinearLayout) || !(data instanceof List)) return;
        LinearLayout layout = (LinearLayout) container;
        List<?> items = (List<?>) data;
        if (layout.getChildCount() != items.size()) return;
        boolean affected = false;
        int visible = 0;
        for (int index = 0; index < items.size(); index++) {
            View child = layout.getChildAt(index);
            GlassSettings.NavigationEntry entry = navigationItems.get(items.get(index));
            affected |= visibility.setHidden(child, shouldHide(entry));
            if (child.getVisibility() != View.GONE) visible++;
        }
        if (affected && visible > 0) layout.setWeightSum(visible);
    }

    void hookMallAiFloat(ClassLoader loader) {
        try {
            Class<?> manager = loader.loadClass("com.facebook.react.uimanager.BaseViewManager");
            Class<?> reactGroup = loader.loadClass("com.facebook.react.views.view.ReactViewGroup");
            Class<?> reactRoot = loader.loadClass("com.facebook.react.ReactRootView");
            Method moduleName = reactRoot.getMethod("getJSModuleName");
            Method setNativeId = manager.getDeclaredMethod("setNativeId", View.class, String.class);
            Method pointerEvents = reactGroup.getDeclaredMethod("getPointerEvents");
            Object noPointerEvents = pointerEvents.getReturnType().getField("NONE").get(null);
            owner.trackedHook(pointerEvents).intercept(chain -> visibility.isHidden(chain.getThisObject())
                    ? noPointerEvents : chain.proceed());
            View.OnAttachStateChangeListener attach = new View.OnAttachStateChangeListener() {
                @Override public void onViewAttachedToWindow(View view) {
                    view.removeOnAttachStateChangeListener(this);
                    updateMallAiFloat(view, reactRoot, moduleName);
                }

                @Override public void onViewDetachedFromWindow(View view) {
                }
            };
            owner.trackedHook(setNativeId).intercept(chain -> {
                Object result = chain.proceed();
                if (!reactGroup.isInstance(chain.getArg(0))) return result;
                View view = (View) chain.getArg(0);
                // MallTab's FloatWindow renders its TouchableOpacity with a one-space nativeID.
                if (" ".equals(chain.getArg(1)) && shouldHide(GlassSettings.NavigationEntry.MALL_AI_FLOAT)) {
                    if (view.isAttachedToWindow()) updateMallAiFloat(view, reactRoot, moduleName);
                    else {
                        view.removeOnAttachStateChangeListener(attach);
                        view.addOnAttachStateChangeListener(attach);
                    }
                } else if (visibility.isHidden(view)) {
                    visibility.setHidden(view, false);
                } else if (!view.isAttachedToWindow()) {
                    view.removeOnAttachStateChangeListener(attach);
                }
                return result;
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
        }
    }

    private void updateMallAiFloat(View view, Class<?> reactRoot, Method moduleName) {
        try {
            for (ViewParent parent = view.getParent(); parent instanceof View; parent = parent.getParent()) {
                if (reactRoot.isInstance(parent)) {
                    visibility.setHidden(view, "MallTab".equals(moduleName.invoke(parent))
                            && shouldHide(GlassSettings.NavigationEntry.MALL_AI_FLOAT));
                    return;
                }
            }
        } catch (ReflectiveOperationException | RuntimeException failure) {
            owner.logFailure(failure);
        }
    }

    private boolean shouldHide(GlassSettings.NavigationEntry entry) {
        return entry != null && owner.preferences() != null && owner.preferences().getBoolean(entry.key, false);
    }

    void hookRecommendVideos(ClassLoader loader) {
        try {
            Class<?> fragment = loader.loadClass(
                    "com.duowan.kiwi.list.homepage.tab.recommend.GameRecommendFragment");
            Class<?> mode = loader.loadClass("com.duowan.kiwi.listframe.RefreshListener$RefreshMode");
            Method endRefresh = fragment.getDeclaredMethod("endRefresh", List.class, mode, int.class);
            owner.trackedHook(endRefresh).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                Object data = chain.getArg(0);
                if (data instanceof List) {
                    List<Object> filtered = new ArrayList<>((List<?>) data);
                    if (filtered.removeIf(HomeHooks::isRecommendVideo)) {
                        owner.logInfo("filtered videos from homepage recommendations");
                        return chain.proceed(new Object[]{filtered, chain.getArg(1), chain.getArg(2)});
                    }
                }
                return chain.proceed();
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
        }
    }

    private static boolean isRecommendVideo(Object line) {
        if (line == null) return false;
        try {
            Object row = line.getClass().getMethod("getLineItem").invoke(line);
            if (row == null) return false;
            Object user;
            switch (row.getClass().getName()) {
                case "com.duowan.kiwi.list.vo.lizard.LZCategoryViewObject":
                    user = row.getClass().getMethod("getUserRecItem").invoke(row);
                    break;
                case "com.duowan.kiwi.list.vo.LiveGridViewObject":
                    user = HuyaCompatEntry.field(row, "userRecItem");
                    if (!Integer.valueOf(7).equals(HuyaCompatEntry.field(user, "iViewType"))) return false;
                    break;
                default:
                    return false;
            }
            Object card = HuyaCompatEntry.field(user, "tMCard");
            if (!Integer.valueOf(1).equals(HuyaCompatEntry.field(card, "iCardType"))) return false;
            Object moments = HuyaCompatEntry.field(card, "vMomentCard");
            return moments instanceof List && !((List<?>) moments).isEmpty()
                    && HuyaCompatEntry.field(((List<?>) moments).get(0), "tVideoInfo") != null;
        } catch (ReflectiveOperationException | RuntimeException | LinkageError ignored) {
            return false;
        }
    }
}
