package io.github.saycm.huyaplus;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.res.ColorStateList;
import android.content.res.Configuration;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Log;
import android.util.Pair;
import android.util.TypedValue;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewParent;
import android.view.ViewTreeObserver;
import android.webkit.ValueCallback;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONObject;

import java.lang.ref.WeakReference;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.net.URI;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.WeakHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.BiPredicate;

import io.github.libxposed.api.XposedModule;

public final class HuyaCompatEntry extends XposedModule {
    private static final String TAG = "FuckAD";
    private static final String TARGET_PACKAGE = HuyaVersion.PACKAGE_NAME;
    private static final String TARGET_CLASS =
            "com.huya.kiwi.hyext.impl.modules.internal.HyExtAd";
    private static final String SETTINGS_ENTRY_TAG = "虎牙 Plus 设置";
    private static final String AMS_HELPER_CLASS =
            "com.duowan.kiwi.adthirdbiz.impl.ams.AmsAdHelper";
    private static final String REWARD_RESULT_CLASS =
            "com.qq.e.tg.rewardAD.RewardResult";
    private static final String AD_SPLASH_FRAGMENT_CLASS =
            "com.duowan.kiwi.adsplash.view.AdSplashFragment";
    private static final String AWARD_MANAGER_CLASS =
            "com.duowan.biz.videoad.impl.HyLotteryAdAwardManager";
    private static final String[] LIVE_REWARD_FLOAT_CLASSES = {
            "com.duowan.kiwi.adlivefloat.impl.view.livereward.HyLiveRewardFloatViewV2",
            "com.duowan.kiwi.livead.impl.adfloat.view.livereward.HyLiveRewardFloatViewV2"};
    private static final String TASK_CENTER_URL =
            "https://hd.huya.com/h5/welfare_center/index.html";
    private static final String TASK_CENTER_AD_SCRIPT =
            "(function(){"
            + "if(location.origin+location.pathname!=='" + TASK_CENTER_URL + "'||!document.head)return;"
            + "var existing=document.getElementById('huyaplus-task-center-ad-style');"
            + "if(existing){"
            + "var retry=existing.huyaplusInstallPopupFilter;"
            + "return retry?retry():false;"
            + "}"
            + "var style=document.createElement('style');"
            + "style.id='huyaplus-task-center-ad-style';"
            + "style.textContent='.sign-popup .sign-popup-wrap-srcoll > .suggest,"
            + ".sign-popup .sign-popup-wrap-srcoll > .suggest-static,"
            + ".app-intermodal-task.huyaplus-hide-download-zone,.intermodal-tab.huyaplus-hide-download-tab,"
            + ".app-intermodal-task.huyaplus-switch-download-tab > .intermodal-content{display:none!important}';"
            + "document.head.appendChild(style);"
            + "function hideDownloadZone(){"
            + "document.querySelectorAll('section.app-intermodal-task').forEach(function(section){"
            + "var downloadActive=false,firstOther=null,hidden=0;"
            + "section.querySelectorAll('.intermodal-tabs > .intermodal-tab').forEach(function(tab){"
            + "var icon=tab.querySelector('img.tab-icon');"
            + "var name=tab.textContent.trim()||(icon&&icon.alt.trim());"
            + "var download=name==='下载专区'||name==='下载试玩';"
            + "tab.classList.toggle('huyaplus-hide-download-tab',download);"
            + "if(download){hidden++;if(tab.getAttribute('aria-selected')==='true')downloadActive=true;}"
            + "else if(!firstOther)firstOther=tab;"
            + "});"
            + "section.classList.toggle('huyaplus-hide-download-zone',hidden>0&&!firstOther);"
            + "var waiting=section.classList.contains('huyaplus-switch-download-tab');"
            + "section.classList.toggle('huyaplus-switch-download-tab',downloadActive&&!!firstOther);"
            + "if(downloadActive&&firstOther&&!waiting){"
            + "firstOther.click();"
            + "if(firstOther.getAttribute('aria-selected')==='true')"
            + "section.classList.toggle('huyaplus-switch-download-tab',false);"
            + "}"
            + "});"
            + "}"
            + "var dismissVisiblePromotion;"
            + "new MutationObserver(function(){"
            + "hideDownloadZone();if(dismissVisiblePromotion)dismissVisiblePromotion();"
            + "}).observe(document.documentElement,"
            + "{childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:['aria-selected','alt']});"
            + "hideDownloadZone();"
            // Wait for the popup queue and the last deferred task-center bundle to register.
            + "var chunks=window.rspackChunkwelfare_center=window.rspackChunkwelfare_center||[];"
            + "chunks.push([['huyaplus-task-center-ads'],{},function(require){"
            + "function installPopupFilter(){"
            + "if(style.hasAttribute('data-popup-filter'))return true;"
            + "if(!require.m[75015])return false;"
            + "var queue;"
            + "try{queue=require(75015).A;}catch(error){return false;}"
            + "if(!queue||typeof queue.enqueue!=='function')return false;"
            + "function fromTaskCenter(task){"
            + "return task&&task.source==='gold-coin'&&task.latestKey==='gold-coin:index';"
            + "}"
            + "function isPromotion(task,payload){return fromTaskCenter(task)&&payload&&payload.iWindowType===4;}"
            + "var enqueue=queue.enqueue;"
            + "queue.enqueue=function(task){"
            + "if(task&&isPromotion(task,task.payload))return;"
            + "return enqueue.apply(this,arguments);"
            + "};"
            + "if(typeof queue.runPresent==='function'&&typeof queue.complete==='function'){"
            + "var present=queue.runPresent;"
            + "queue.runPresent=function(runtime){"
            + "if(runtime&&isPromotion(runtime.meta,runtime.payload)){queue.complete(runtime.meta.id);return;}"
            + "return present.apply(this,arguments);"
            + "};"
            + "}"
            // A promotion already active in the queue can finish loading its modal after installation.
            + "try{"
            + "var modal=require.m[90486]&&require(90486).Ay;"
            + "if(modal&&typeof modal.show==='function'){"
            + "function promotionComponent(){"
            + "try{return require.m[16205]&&require(16205).default;}catch(error){return null;}"
            + "}"
            + "var show=modal.show;"
            + "modal.show=function(component,options){"
            + "if(queue.state&&options&&isPromotion(queue.state.currentTask,options.dataSource)"
            + "&&component===promotionComponent()"
            + "&&typeof options.onAfterClose==='function'){options.onAfterClose();return Promise.resolve();}"
            + "return show.apply(this,arguments);"
            + "};"
            + "if(typeof modal.hide==='function'){"
            + "var dismissed;"
            + "dismissVisiblePromotion=function(){"
            + "var task=queue.state&&queue.state.currentTask;"
            + "if(!fromTaskCenter(task)||task.id===dismissed||!document.querySelector('.layer-general-wrap'))return;"
            + "var component=promotionComponent();"
            + "if(component){try{modal.hide(component);dismissed=task.id;}catch(error){}}"
            + "};"
            + "dismissVisiblePromotion();"
            + "}"
            + "}"
            + "}catch(error){}"
            + "style.setAttribute('data-popup-filter','ready');"
            + "return true;"
            + "}"
            + "style.huyaplusInstallPopupFilter=installPopupFilter;"
            + "require.O(undefined,['6097','4418'],function(){installPopupFilter();});"
            + "}]);"
            + "return style.hasAttribute('data-popup-filter');"
            + "})()";

    private static final AtomicInteger AMS_REQUESTS = new AtomicInteger();
    private static final AtomicInteger AMS_SESSIONS = new AtomicInteger();

    private static Handler mainHandler;
    private final QualitySession qualitySession = new QualitySession();
    private Toast qualityNotice;
    private final Map<Object, GlassSettings.NavigationEntry> navigationItems = new WeakHashMap<>();
    private final Set<Object> followHotRows = Collections.synchronizedSet(
            Collections.newSetFromMap(new WeakHashMap<>()));
    private final Map<View, Integer> hiddenNavigationViews = new WeakHashMap<>();
    private final Set<View> observedMineRoots = Collections.newSetFromMap(new WeakHashMap<>());
    private volatile WeakReference<View> mineNavigationRoot = new WeakReference<>(null);
    private volatile WeakReference<Object> minePage = new WeakReference<>(null);
    private final Map<View, Map<String, Boolean>> mineSnapshots = new WeakHashMap<>();
    private final AtomicBoolean mineRefreshQueued = new AtomicBoolean();
    private final ThreadLocal<Activity> mineClickActivity = new ThreadLocal<>();
    private final SharedPreferences.OnSharedPreferenceChangeListener minePreferencesListener = (preferences, key) -> {
        if (key == null || key.startsWith("mine_hidden/") || key.startsWith("mine_card_hidden/")) requestMineRefresh();
    };
    private final Map<Object, String> webViewUrls =
            Collections.synchronizedMap(new WeakHashMap<>());
    private final Map<View, Integer> hiddenHighlightMarks = new WeakHashMap<>();
    private final Set<View> trackedRightSidebarRoots =
            Collections.newSetFromMap(new WeakHashMap<>());
    private final Map<View, Integer> hiddenRightSidebars = new WeakHashMap<>();
    private boolean hideWeekStarEntries;
    private final ExecutorService liveMenuCatalogWriter = Executors.newSingleThreadExecutor();
    private final Map<String, String> publishedLiveMenuCatalog = new HashMap<>();
    private long nextLiveMenuCatalogSync;
    private boolean hooksInitialized;
    private boolean backgroundGamesEnabledAtStart;
    private boolean activityLoaderHookInstalled;
    private boolean activationChecked;
    private SharedPreferences prefs;
    private DailyAutomation dailyAutomation;
    private final ThreadLocal<HookRegistration> hookRegistration = new ThreadLocal<>();

    private static final class HookRegistration {
        int registered;
        int failed;
        String reason = "";
    }

    @Override
    public void onModuleLoaded(ModuleLoadedParam param) {
        logInfo("loaded process=" + param.getProcessName() + " api=" + getApiVersion());
    }

    @Override
    public void onPackageReady(PackageReadyParam param) {
        if (param == null
                || !TARGET_PACKAGE.equals(param.getPackageName())
                || !param.isFirstPackage()) {
            return;
        }

        if (!isSupportedFramework()) {
            logInfo("unsupported framework; hooks disabled");
            return;
        }

        logInfo("package ready " + param.getPackageName());
        prefs = getRemotePreferences(GlassSettings.PREFS);
        installUploadControlsEarly(param.getClassLoader());
        installActivityLoaderHook(param.getClassLoader());
    }

    private boolean isSupportedFramework() {
        try {
            return "LSPosed".equals(getFrameworkName())
                    && (getFrameworkProperties() & PROP_CAP_SYSTEM) != 0;
        } catch (RuntimeException | LinkageError failure) {
            return false;
        }
    }

    @Override
    public boolean onHotReloading(HotReloadingParam param) {
        logInfo("hot reload rejected");
        return false;
    }

    private void installUploadControlsEarly(ClassLoader classLoader) {
        boolean monitorEnabled = isEnabled(GlassSettings.KEY_MONITOR_UPLOAD);
        if (!monitorEnabled) {
            HookStatus.record(GlassSettings.KEY_MONITOR_UPLOAD, HookStatus.DISABLED, "本次启动时功能开关关闭");
        }
        try {
            Method attach = classLoader.loadClass("android.app.Application")
                    .getDeclaredMethod("attach", Context.class);
            trackedHook(attach).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                Context context = (Context) chain.getArg(0);
                Object result = chain.proceed();
                try {
                    String version = context.getPackageManager().getPackageInfo(TARGET_PACKAGE, 0).versionName;
                    boolean authorized = HuyaVersion.supports(version) && isRootAuthorized();
                    if (authorized) NativeP2pGuard.start(prefs);
                    if (!monitorEnabled) return result;
                    if (authorized) {
                        registerFeature(GlassSettings.KEY_MONITOR_UPLOAD, true, () ->
                                MonitorUploadControl.install(this::trackedHook, context.getClassLoader(), true));
                        logInfo("monitor upload control checked after attach before onCreate loader="
                                + context.getClassLoader().getClass().getName());
                    } else {
                        HookStatus.record(GlassSettings.KEY_MONITOR_UPLOAD, HookStatus.FAILED,
                                "仅适配虎牙 " + HuyaVersion.SUPPORTED + "，且需要模块 Root 已授权");
                    }
                } catch (android.content.pm.PackageManager.NameNotFoundException | RuntimeException | LinkageError failure) {
                    logFailure(failure);
                    if (monitorEnabled)
                        HookStatus.record(GlassSettings.KEY_MONITOR_UPLOAD, HookStatus.FAILED, "启动前校验失败");
                }
                return result;
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            logFailure(failure);
            if (monitorEnabled)
                HookStatus.record(GlassSettings.KEY_MONITOR_UPLOAD, HookStatus.FAILED, "未找到启动前安装接口");
        }
    }

    private synchronized void installActivityLoaderHook(ClassLoader classLoader) {
        if (activityLoaderHookInstalled) {
            return;
        }
        try {
            Class<?> type = classLoader.loadClass("android.app.Activity");
            Method onCreate = type.getDeclaredMethod("onCreate", android.os.Bundle.class);
            trackedHook(onCreate).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                Object activity = chain.getThisObject();
                if (!activationChecked && activity instanceof Activity) {
                    activationChecked = true;
                    HookStatus.start((Activity) activity, android.app.Application.getProcessName());
                    String version = HuyaVersion.installed((Activity) activity);
                    if (!HuyaVersion.supports(version)) {
                        HookStatus.record("activation", HookStatus.FAILED, "虎牙版本未匹配：" + version);
                        logInfo("unsupported Huya version; requires " + HuyaVersion.SUPPORTED);
                    } else if (isRootAuthorized()) {
                        logInfo("module Root verified");
                        HuyaWupTypes.configure(((Activity) activity).getPackageCodePath());
                        initializeHooks(activity.getClass().getClassLoader());
                    } else {
                        HookStatus.record("activation", HookStatus.FAILED, "模块 Root 尚未授权");
                        logInfo("module Root unavailable; features disabled");
                    }
                }
                return chain.proceed();
            });
            Method onResume = type.getDeclaredMethod("onResume");
            trackedHook(onResume).intercept(chain -> {
                Object result = chain.proceed();
                if (backgroundGamesEnabledAtStart && chain.getThisObject() instanceof Activity
                        && BackgroundGameDisplay.isSecondaryGameActivity((Activity) chain.getThisObject())) return result;
                if (chain.getThisObject() instanceof Activity
                        && VideoCoinAutomation.isSecondaryVideo((Activity) chain.getThisObject())) return result;
                HookStatus.retryPending();
                if (hooksInitialized && chain.getThisObject() instanceof Activity) {
                    NativeP2pGuard.onResume((Activity) chain.getThisObject());
                }
                if (hooksInitialized && TARGET_PACKAGE.equals(android.app.Application.getProcessName())
                        && chain.getThisObject() instanceof android.content.Context) {
                    android.content.Context context = (android.content.Context) chain.getThisObject();
                    if (dailyAutomation == null) {
                        dailyAutomation = new DailyAutomation(this, prefs,
                                chain.getThisObject().getClass().getClassLoader());
                        HookStatus.record("daily_automation", HookStatus.REGISTERED, "每日任务调度已创建；按任务开关执行");
                    }
                    dailyAutomation.onOpen(context);
                }
                return result;
            });
            Method onPause = type.getDeclaredMethod("onPause");
            trackedHook(onPause).intercept(chain -> {
                Object result = chain.proceed();
                if (backgroundGamesEnabledAtStart && chain.getThisObject() instanceof Activity
                        && BackgroundGameDisplay.isSecondaryGameActivity((Activity) chain.getThisObject())) return result;
                if (chain.getThisObject() instanceof Activity
                        && VideoCoinAutomation.isSecondaryVideo((Activity) chain.getThisObject())) return result;
                if (hooksInitialized && chain.getThisObject() instanceof Activity) {
                    NativeP2pGuard.onPause((Activity) chain.getThisObject());
                    VideoCoinTestButton.onPause((Activity) chain.getThisObject());
                }
                return result;
            });
            activityLoaderHookInstalled = true;
            logInfo("hooked activity ClassLoader initialization");
        } catch (Throwable throwable) {
            logFailure(throwable);
        }
    }

    private boolean isRootAuthorized() {
        try {
            SharedPreferences root = getRemotePreferences(GlassSettings.ROOT_PREFS);
            return root != null && root.getBoolean(GlassSettings.ROOT_GRANTED, false);
        } catch (RuntimeException | LinkageError failure) {
            logInfo("LSPosed Root authorization preferences unavailable");
            return false;
        }
    }

    private synchronized void initializeHooks(ClassLoader classLoader) {
        if (hooksInitialized || classLoader == null) {
            return;
        }
        hooksInitialized = true;
        logInfo("initializing with activity loader " + classLoader);
        NativeP2pGuard.start(prefs);
        registerFeature("background_media_audio", true,
                () -> BackgroundGameAudio.install(this::trackedHook, prefs));
        registerFeature("quality", true, () -> hookDefaultQuality(classLoader));
        registerFeature("background_video_media", true,
                () -> BackgroundVideoPolicy.install(this::trackedHook, classLoader));
        registerFeature("p2p_control", true, () -> P2pCdnControl.install(this::trackedHook, classLoader));
        backgroundGamesEnabledAtStart = isEnabled(GlassSettings.KEY_BACKGROUND_GAMES)
                || isEnabled(GlassSettings.KEY_DAILY_GAMES);
        registerFeature(GlassSettings.KEY_BACKGROUND_GAMES, backgroundGamesEnabledAtStart,
                () -> BackgroundGameDisplay.install(this::trackedHook, prefs));
        registerFeature("mine", true, () -> hookMinePage(classLoader));
        registerFeature("navigation", true, () -> {
            hookNavigationVisibility(classLoader);
            hookHomeHotTab(classLoader);
            hookHomeGameEntry(classLoader);
            hookFollowRelatedVideos(classLoader);
            hookHomeFeedFilters(classLoader);
            hookFollowRecommendationRows(classLoader);
        });
        registerFeature("mall_ai_float", true, () -> hookMallAiFloat(classLoader));
        registerFeature("live_menu", true, () -> hookLiveMenu(classLoader));
        boolean ads = isEnabled(GlassSettings.KEY_ADS);
        boolean liveCards = isEnabled(GlassSettings.KEY_LIVE_CARDS);
        boolean liveCart = isEnabled(GlassSettings.KEY_LIVE_CART);
        boolean liveLandscapeMark = isEnabled(GlassSettings.KEY_LIVE_LANDSCAPE_MARK);
        boolean liveLandscapeSidebar = isEnabled(GlassSettings.KEY_LIVE_LANDSCAPE_SIDEBAR);
        boolean liveRedPacket = isEnabled(GlassSettings.KEY_LIVE_RED_PACKET);
        hideWeekStarEntries = isEnabled(GlassSettings.KEY_LIVE_WEEK_STAR);
        boolean rewards = isEnabled(GlassSettings.KEY_REWARDS);
        boolean vipAds = isEnabled(GlassSettings.KEY_VIP_ADS);
        boolean vip4k = isEnabled(GlassSettings.KEY_VIP_4K);
        registerFeature("miniapp_ads", ads || rewards, () -> hookMiniappAds(classLoader, ads, rewards));
        registerFeature(GlassSettings.KEY_REWARDS, rewards, () -> {
            hookAmsReward(classLoader);
            hookTaskCenterRewards(classLoader);
        });
        registerFeature(GlassSettings.KEY_ADS, ads, () -> {
            hookStartupGuide(classLoader);
            hookDisplayAds(classLoader);
            hookImmerseFeedAds(classLoader);
            hookOfflineRoomAd(classLoader);
            hookListAds(classLoader);
            hookSplash(classLoader);
        });
        registerFeature(GlassSettings.KEY_RECOMMEND_VIDEO, isEnabled(GlassSettings.KEY_RECOMMEND_VIDEO),
                () -> hookRecommendVideos(classLoader));
        registerFeature("task_center_promotions", true, () -> hookTaskCenterPromotions(classLoader));
        registerFeature("live_room_cards", liveCards || liveCart || liveLandscapeSidebar,
                () -> hookLiveRoomCards(classLoader, liveCards, liveCart, liveLandscapeSidebar));
        registerFeature(GlassSettings.KEY_LIVE_LANDSCAPE_MARK, liveLandscapeMark,
                () -> hookLandscapeHighlightMark(classLoader));
        registerFeature(GlassSettings.KEY_LIVE_LANDSCAPE_SIDEBAR, liveLandscapeSidebar, () -> {
            hookLandscapeRewardShortcuts(classLoader);
            hookLandscapeRightSidebar(classLoader);
        });
        registerFeature(GlassSettings.KEY_LIVE_RED_PACKET, liveRedPacket, () -> hookLiveRedPacket(classLoader));
        registerFeature(GlassSettings.KEY_LIVE_WEEK_STAR, hideWeekStarEntries, () -> hookWeekStarBanner(classLoader));
        registerFeature(GlassSettings.KEY_LIVE_AD_BANNER, isEnabled(GlassSettings.KEY_LIVE_AD_BANNER),
                () -> hookNativeLiveAdBanner(classLoader));
        registerFeature(GlassSettings.KEY_LIVE_AD_FLOAT, isEnabled(GlassSettings.KEY_LIVE_AD_FLOAT),
                () -> hookNativeLiveAdFloat(classLoader));
        registerFeature(GlassSettings.KEY_VIP_ADS, vipAds, () -> hookVipAdFilter(classLoader));
        registerFeature(GlassSettings.KEY_VIP_4K, vip4k, () -> hookVip4KPlayback(classLoader));
        HookStatus.record("daily_automation", HookStatus.WAITING, "等待虎牙主界面恢复后创建每日任务调度");
    }

    private void registerFeature(String feature, boolean enabled, Runnable install) {
        if (!enabled) {
            HookStatus.record(feature, HookStatus.DISABLED, "本次启动时功能开关关闭");
            return;
        }
        HookRegistration registration = new HookRegistration();
        hookRegistration.set(registration);
        try { install.run(); }
        catch (Throwable failure) { logFailure(failure); }
        finally { hookRegistration.remove(); }
        String state = registration.registered == 0 ? HookStatus.FAILED
                : registration.failed == 0 ? HookStatus.REGISTERED : HookStatus.PARTIAL;
        String reason = "已注册 " + registration.registered + " 个接口";
        if (!registration.reason.isEmpty()) reason += "；" + registration.reason;
        else if (registration.registered == 0) reason += "；未找到可注册的宿主接口";
        HookStatus.record(feature, state, reason);
    }

    private HookBuilder trackedHook(java.lang.reflect.Executable target) {
        HookBuilder delegate = hook(target);
        return new HookBuilder() {
            @Override public HookBuilder setPriority(int priority) { delegate.setPriority(priority); return this; }
            @Override public HookBuilder setExceptionMode(ExceptionMode mode) { delegate.setExceptionMode(mode); return this; }
            @Override public HookBuilder setId(String id) { delegate.setId(id); return this; }
            @Override public HookHandle intercept(Hooker interceptor) {
                HookHandle handle = delegate.intercept(interceptor);
                HookRegistration registration = hookRegistration.get();
                if (registration != null) registration.registered++;
                return handle;
            }
        };
    }

    private void hookLiveMenu(ClassLoader loader) {
        String setting = "com.duowan.kiwi.universal.live.setting.";
        try {
            Class<?> helper = loader.loadClass(setting + "UniversalSettingHelper");
            Class<?> itemType = loader.loadClass(setting + "UniversalSettingItemEntity");
            Method type = itemType.getMethod("getType");
            Method items = helper.getDeclaredMethod("getSettingItem",
                    loader.loadClass("androidx.fragment.app.FragmentActivity"));
            trackedHook(items).intercept(chain -> {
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
            logInfo("hooked live-room menu tools");
        } catch (Throwable failure) {
            logFailure(failure);
        }
        try {
            Class<?> fragment = loader.loadClass(setting + "UniversalSettingFragment");
            Class<?> itemType = loader.loadClass(setting + "UniversalSettingInteractData");
            Method activity = fragment.getSuperclass().getDeclaredMethod("getActivity");
            activity.setAccessible(true);
            Method componentId = itemType.getMethod("getComponentId");
            Method title = itemType.getMethod("getTitle");
            Method combine = fragment.getDeclaredMethod("combineCompsDataWithInsertData", List.class);
            trackedHook(combine).intercept(chain -> {
                Object result = chain.proceed();
                if (!(result instanceof List)) return result;
                Map<String, String> catalog = new LinkedHashMap<>();
                List<?> visible = LiveMenu.filter((List<?>) result, item -> {
                    try {
                        int id = (int) componentId.invoke(item);
                        String label = text(title.invoke(item)).trim();
                        String key = LiveMenu.activityKey(id, label);
                        if (key == null) return null;
                        String displayedTitle = label.isEmpty() ? "组件 " + id : label;
                        String titleKey = LiveMenu.activityTitleKey(displayedTitle);
                        catalog.put(key, displayedTitle);
                        catalog.put(titleKey, displayedTitle);
                        return LiveMenu.resolveActivitySetting(key, displayedTitle,
                                settingKey -> prefs != null && prefs.contains(settingKey));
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
                        logFailure(failure);
                    }
                }
                boolean hideAll = isLiveMenuHidden(LiveMenu.HIDE_ALL_ACTIVITIES);
                Object pager = field(chain.getThisObject(), "viewPagerInteract");
                if (pager instanceof View) setNavigationHidden((View) pager, hideAll);
                return hideAll ? Collections.emptyList() : visible;
            });
            logInfo("hooked live-room menu activities");
        } catch (Throwable failure) {
            logFailure(failure);
        }
    }

    private boolean isLiveMenuHidden(String key) {
        return prefs != null && prefs.getBoolean(key, false);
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

    private void hookTaskCenterPromotions(ClassLoader loader) {
        try {
            Class<?> webView = loader.loadClass("com.duowan.kiwi.crossplatform.base.webview.KiwiWebView");
            Method onPageFinished = webView.getDeclaredMethod("onPageFinished", String.class);
            Method evaluateJavascript = webView.getMethod(
                    "evaluateJavascript", String.class, ValueCallback.class);
            ValueCallback<String> applied = value -> {
                if ("true".equals(value)) logInfo("task center promotion filter ready");
            };
            Hooker applyFilter = chain -> {
                Object result = chain.proceed();
                String url = (String) chain.getArg(0);
                if (url != null) {
                    webViewUrls.put(chain.getThisObject(), url);
                }
                if (webView.isInstance(chain.getThisObject())
                        && url != null && TASK_CENTER_URL.equals(url.split("[?#]", 2)[0])
                        && isEnabled(GlassSettings.KEY_ADS)) {
                    try {
                        evaluateJavascript.invoke(chain.getThisObject(), TASK_CENTER_AD_SCRIPT, applied);
                    } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
                        logFailure(failure);
                    }
                }
                return result;
            };
            trackedHook(onPageFinished).intercept(applyFilter);
            Method onPageCommitVisible = loader.loadClass("com.huya.hybrid.webview.HYWebView")
                    .getDeclaredMethod("onPageCommitVisible", String.class);
            trackedHook(onPageCommitVisible).intercept(applyFilter);
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            logFailure(failure);
        }
    }

    private void hookNavigationVisibility(ClassLoader loader) {
        try {
            Class<?> helper = loader.loadClass("com.duowan.kiwi.list.homepage.HomepageTabHelper");
            Class<?> tab = loader.loadClass("com.duowan.kiwi.homepage.IHomepageFragmentContainer$c");
            Class<?> bar = loader.loadClass("com.duowan.kiwi.homepage.CustomBar");
            Class<?> skin = loader.loadClass("com.duowan.yyprotocol.ResFile");
            Method toBarItem = helper.getDeclaredMethod("k", tab);
            Method init = bar.getDeclaredMethod("init", List.class, skin, ColorStateList.class, boolean.class);
            Method update = bar.getDeclaredMethod("updateBarItem", List.class, int.class);
            trackedHook(toBarItem).intercept(chain -> {
                Object item = chain.proceed();
                // The helper sets h from HomeTab.getValue() before building the visual item.
                GlassSettings.NavigationEntry entry = GlassSettings.NavigationEntry.forTab(
                        field(chain.getArg(0), "h"));
                if (item != null && entry != null) navigationItems.put(item, entry);
                return item;
            });
            for (Method method : new Method[]{init, update}) {
                trackedHook(method).intercept(chain -> {
                    Object result = chain.proceed();
                    updateNavigationBar(chain.getThisObject(), chain.getArg(0));
                    return result;
                });
            }
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            logFailure(failure);
        }
    }

    private void hookHomeHotTab(ClassLoader loader) {
        try {
            Method update = loader.loadClass("com.duowan.kiwi.list.homepage.tab.HotLiveAdapter")
                    .getDeclaredMethod("updateTopGame", List.class);
            trackedHook(update).intercept(chain -> {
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
                    Object shortName = field(tab, "sGameNameShort");
                    Object title = shortName instanceof String && !((String) shortName).isEmpty()
                            ? shortName : field(tab, "sName");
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
            logFailure(failure);
        }
    }

    private void hookHomeGameEntry(ClassLoader loader) {
        try {
            Class<?> item = loader.loadClass("com.duowan.HUYA.HomePageEntranceItem");
            Method enabled = loader.loadClass("com.duowan.kiwi.list.view.EntranceItemView")
                    .getDeclaredMethod("enableShowEntry", item);
            trackedHook(enabled).intercept(chain ->
                    shouldHide(GlassSettings.NavigationEntry.HOME_GAME_ENTRY)
                            && Integer.valueOf(0).equals(field(chain.getArg(0), "iHomePageEntranceType"))
                            ? false : chain.proceed());
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            logFailure(failure);
        }
    }

    private void hookFollowRelatedVideos(ClassLoader loader) {
        try {
            Class<?> response = loader.loadClass("com.duowan.HUYA.GetMobileSubscribeTabRcmdFlowRsp");
            Class<?> mode = loader.loadClass("com.duowan.kiwi.listframe.RefreshListener$RefreshMode");
            Method handle = loader.loadClass(
                    "com.duowan.biz.subscribe.impl.tab.newsubscribe.LoginSubscribeDataPresenter")
                    .getDeclaredMethod("handleSubThreeResponse", mode, response, boolean.class);
            Method clone = response.getMethod("clone");
            Field videos = response.getField("vMixItem");
            Field hasMore = response.getField("iMixHasMore");
            trackedHook(handle).intercept(chain -> {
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
                    logFailure(failure);
                    return chain.proceed();
                }
                return chain.proceed(new Object[]{chain.getArg(0), filtered, chain.getArg(2)});
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            logFailure(failure);
        }
    }

    private void hookHomeFeedFilters(ClassLoader loader) {
        try {
            Class<?> category = loader.loadClass(
                    "com.duowan.kiwi.list.homepage.tab.classification.ClassificationFragment");
            Class<?> child = loader.loadClass(
                    "com.duowan.kiwi.list.homepage.tab.classification.HotChildFragment");
            Class<?> follow = loader.loadClass("com.duowan.biz.subscribe.impl.tab.newsubscribe.LoginSubscribeFragment");
            Class<?> mode = loader.loadClass("com.duowan.kiwi.listframe.RefreshListener$RefreshMode");
            Method refresh = loader.loadClass("com.duowan.kiwi.listframe.BaseFeatureConfigFragment")
                    .getDeclaredMethod("endRefresh", List.class, mode);
            trackedHook(refresh).intercept(chain -> {
                if (!(chain.getArg(0) instanceof List)) return chain.proceed();
                List<?> original = (List<?>) chain.getArg(0);
                List<?> visible = original;
                if (follow.isInstance(chain.getThisObject())) {
                    visible = filterFollowRecommendations(original);
                } else if (shouldHide(GlassSettings.NavigationEntry.CATEGORY_VIDEO)
                        && (category.isInstance(chain.getThisObject()) || child.isInstance(chain.getThisObject()))) {
                    List<Object> filtered = new ArrayList<>(original);
                    if (filtered.removeIf(HuyaCompatEntry::isRecommendVideo)) {
                        visible = filtered;
                        logInfo("filtered videos from live category list");
                    }
                }
                if (visible == original) return chain.proceed();
                return chain.proceed(new Object[]{visible, chain.getArg(1)});
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            logFailure(failure);
        }
    }

    private void hookFollowRecommendationRows(ClassLoader loader) {
        try {
            Class<?> mode = loader.loadClass("com.duowan.kiwi.listframe.RefreshListener$RefreshMode");
            Method refresh = loader.loadClass("com.duowan.biz.subscribe.impl.tab.newsubscribe.LoginSubscribeFragment")
                    .getDeclaredMethod("endRefresh", List.class, mode, boolean.class);
            trackedHook(refresh).intercept(chain -> {
                // Remember recommendations even when hidden pages cache them or later responses replace metadata.
                // Filtering runs at the base renderer after the host has merged its unchanged lazy cache.
                Object presenter = field(chain.getThisObject(), "mPresenter");
                Object cards = field(presenter, "oldRecLineItemList");
                if (cards instanceof List) followHotRows.addAll((List<?>) cards);
                Object title = field(presenter, "oldTitleItem");
                Object footer = field(presenter, "oldCheckAllLabel");
                if (title != null) followHotRows.add(title);
                if (footer != null) followHotRows.add(footer);
                return chain.proceed();
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            logFailure(failure);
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
        logInfo("filtered follow recommendations anchors=" + anchors + " hot=" + hot + " videos=" + videos);
        return visible;
    }

    private void updateNavigationBar(Object bar, Object data) {
        Object container = field(bar, "mTabContainer");
        if (!(container instanceof LinearLayout) || !(data instanceof List)) return;
        LinearLayout layout = (LinearLayout) container;
        List<?> items = (List<?>) data;
        if (layout.getChildCount() != items.size()) return;
        boolean affected = false;
        int visible = 0;
        for (int index = 0; index < items.size(); index++) {
            View child = layout.getChildAt(index);
            GlassSettings.NavigationEntry entry = navigationItems.get(items.get(index));
            affected |= setNavigationHidden(child, shouldHide(entry));
            if (child.getVisibility() != View.GONE) visible++;
        }
        if (affected && visible > 0) layout.setWeightSum(visible);
    }

    private void hookMallAiFloat(ClassLoader loader) {
        try {
            Class<?> manager = loader.loadClass("com.facebook.react.uimanager.BaseViewManager");
            Class<?> reactGroup = loader.loadClass("com.facebook.react.views.view.ReactViewGroup");
            Class<?> reactRoot = loader.loadClass("com.facebook.react.ReactRootView");
            Method moduleName = reactRoot.getMethod("getJSModuleName");
            Method setNativeId = manager.getDeclaredMethod("setNativeId", View.class, String.class);
            Method pointerEvents = reactGroup.getDeclaredMethod("getPointerEvents");
            Object noPointerEvents = pointerEvents.getReturnType().getField("NONE").get(null);
            trackedHook(pointerEvents).intercept(chain -> hiddenNavigationViews.containsKey(chain.getThisObject())
                    ? noPointerEvents : chain.proceed());
            View.OnAttachStateChangeListener attach = new View.OnAttachStateChangeListener() {
                @Override public void onViewAttachedToWindow(View view) {
                    view.removeOnAttachStateChangeListener(this);
                    updateMallAiFloat(view, reactRoot, moduleName);
                }

                @Override public void onViewDetachedFromWindow(View view) {
                }
            };
            trackedHook(setNativeId).intercept(chain -> {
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
                } else if (hiddenNavigationViews.containsKey(view)) {
                    setNavigationHidden(view, false);
                } else if (!view.isAttachedToWindow()) {
                    view.removeOnAttachStateChangeListener(attach);
                }
                return result;
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            logFailure(failure);
        }
    }

    private void updateMallAiFloat(View view, Class<?> reactRoot, Method moduleName) {
        try {
            for (ViewParent parent = view.getParent(); parent instanceof View; parent = parent.getParent()) {
                if (reactRoot.isInstance(parent)) {
                    setNavigationHidden(view, "MallTab".equals(moduleName.invoke(parent))
                            && shouldHide(GlassSettings.NavigationEntry.MALL_AI_FLOAT));
                    return;
                }
            }
        } catch (ReflectiveOperationException | RuntimeException failure) {
            logFailure(failure);
        }
    }

    private boolean shouldHide(GlassSettings.NavigationEntry entry) {
        return entry != null && prefs != null && prefs.getBoolean(entry.key, false);
    }

    private boolean setNavigationHidden(View view, boolean hidden) {
        if (hidden) {
            if (view.getVisibility() != View.GONE) {
                hiddenNavigationViews.put(view, view.getVisibility());
            }
            view.setVisibility(View.GONE);
            return true;
        }
        Integer original = hiddenNavigationViews.remove(view);
        if (original == null) return false;
        view.setVisibility(original);
        return true;
    }

    private void hookMinePage(ClassLoader loader) {
        hookMineEntry(loader);
        try {
            Class<?> creator = loader.loadClass("com.duowan.kiwi.my.utils.MyTabModuleViewCreator");
            Method render = creator.getDeclaredMethod("createByTemplateType", Context.class,
                    loader.loadClass("com.duowan.HUYA.MyTabModuleInfo"));
            trackedHook(render).intercept(chain -> {
                Object module = chain.getArg(1);
                Object filtered = filterNativeMineModule(module);
                if (filtered == null) return new Pair<>(false, null);
                return filtered == module ? chain.proceed()
                        : chain.proceed(new Object[]{chain.getArg(0), filtered});
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            logFailure(failure);
        }
        try {
            Class<?> page = loader.loadClass("com.duowan.kiwi.my.MyRecordNew");
            Method render = page.getDeclaredMethod("createLizardModuleView", Context.class,
                    loader.loadClass("com.duowan.HUYA.DynamicItem"));
            trackedHook(render).intercept(chain -> {
                Object module = chain.getArg(1);
                if (module == null) return chain.proceed();
                Object filtered = filterLizardMineModule(module);
                if (filtered == null) return null;
                return filtered == module ? chain.proceed()
                        : chain.proceed(new Object[]{chain.getArg(0), filtered});
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            logFailure(failure);
        }
    }

    private void hookMineEntry(ClassLoader loader) {
        hookMineNavigation();
        if (prefs != null) {
            try {
                prefs.registerOnSharedPreferenceChangeListener(minePreferencesListener);
            } catch (RuntimeException | LinkageError failure) {
                logFailure(failure);
            }
        }
        for (String callback : new String[]{"onViewCreated", "onResume", "onVisibleToUser", "refreshModuleList"}) {
            try {
                Class<?> page = loader.loadClass("com.duowan.kiwi.my.MyRecordNew");
                Method method = "onViewCreated".equals(callback)
                        ? page.getDeclaredMethod(callback, View.class, Bundle.class)
                        : page.getDeclaredMethod(callback);
                trackedHook(method).intercept(chain -> {
                    Map<String, Boolean> rendered = "refreshModuleList".equals(callback) ? mineSnapshot() : null;
                    Object result = chain.proceed();
                    try {
                        Object hostPage = chain.getThisObject();
                        View root = "onViewCreated".equals(callback) ? (View) chain.getArg(0)
                                : (View) page.getMethod("getView").invoke(chain.getThisObject());
                        if (root != null) root.post(() -> {
                            if (!root.isAttachedToWindow()) return;
                            try {
                                if (!"refreshModuleList".equals(callback) && root.isShown()) {
                                    mineNavigationRoot = new WeakReference<>(root);
                                    minePage = new WeakReference<>(hostPage);
                                }
                                if (observedMineRoots.add(root)) {
                                    WeakReference<View> reference = new WeakReference<>(root);
                                    ViewTreeObserver.OnGlobalLayoutListener layout = () -> {
                                        View attached = reference.get();
                                        if (attached != null && attached.isAttachedToWindow()) updateMineCards(attached);
                                    };
                                    root.getViewTreeObserver().addOnGlobalLayoutListener(layout);
                                    root.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener() {
                                        private ViewTreeObserver observer = root.getViewTreeObserver();

                                        @Override public void onViewAttachedToWindow(View view) {
                                            observer = view.getViewTreeObserver();
                                            observer.addOnGlobalLayoutListener(layout);
                                            if (mineNavigationRoot.get() == view) requestMineRefresh();
                                        }

                                        @Override public void onViewDetachedFromWindow(View view) {
                                            if (observer != null && observer.isAlive()) {
                                                observer.removeOnGlobalLayoutListener(layout);
                                            }
                                            observer = null;
                                        }
                                    });
                                }
                                updateMinePage(hostPage, root, rendered);
                            } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
                                logFailure(failure);
                            }
                        });
                    } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
                        logFailure(failure);
                    }
                    return result;
                });
            } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
                logFailure(failure);
            }
        }
    }

    private void hookMineNavigation() {
        try {
            Method click = View.class.getDeclaredMethod("performClick");
            trackedHook(click).intercept(chain -> {
                View root = mineNavigationRoot.get();
                View clicked = (View) chain.getThisObject();
                boolean inside = false;
                if (root != null && root.isAttachedToWindow() && root.isShown()) {
                    for (View current = clicked; current != null;) {
                        if (current == root) { inside = true; break; }
                        ViewParent parent = current.getParent();
                        current = parent instanceof View ? (View) parent : null;
                    }
                }
                if (!inside || !(root.getContext() instanceof Activity)) return chain.proceed();
                Activity previous = mineClickActivity.get();
                mineClickActivity.set((Activity) root.getContext());
                try { return chain.proceed(); }
                finally {
                    if (previous == null) mineClickActivity.remove();
                    else mineClickActivity.set(previous);
                }
            });
            Method launch = Activity.class.getDeclaredMethod("startActivityForResult", Intent.class, int.class, Bundle.class);
            trackedHook(launch).intercept(chain -> {
                Intent intent = (Intent) chain.getArg(0);
                ComponentName target = intent == null ? null : intent.getComponent();
                Activity source = (Activity) chain.getThisObject();
                if (target == null || !TARGET_PACKAGE.equals(target.getPackageName())
                        || (!VideoCoinAutomation.isSecondaryVideo(source)
                        && !BackgroundGameDisplay.isSecondaryGameActivity(source))) return chain.proceed();
                Activity foreground = mineClickActivity.get();
                if (foreground == null && !"com.duowan.biz.subscribe.impl.tab.SingleSubscribe".equals(target.getClassName())) {
                    return chain.proceed();
                }
                View root = mineNavigationRoot.get();
                if (root == null || !root.isAttachedToWindow() || !root.isShown()
                        || !(root.getContext() instanceof Activity)) return chain.proceed();
                if (foreground == null) foreground = (Activity) root.getContext();
                if (foreground.isFinishing() || foreground.isDestroyed()) return chain.proceed();
                foreground.startActivityForResult(intent, (Integer) chain.getArg(1), (Bundle) chain.getArg(2));
                logInfo("mine shortcut navigation returned from background session to visible Mine");
                return null;
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            logFailure(failure);
        }
    }

    private Map<String, Boolean> mineSnapshot() {
        Map<String, Boolean> snapshot = new LinkedHashMap<>();
        if (prefs != null) {
            for (GlassSettings.MineEntry entry : GlassSettings.MineEntry.values()) {
                snapshot.put(entry.key, prefs.getBoolean(entry.key, false));
            }
            for (GlassSettings.MineCard card : GlassSettings.MineCard.values()) {
                snapshot.put(card.key, prefs.getBoolean(card.key, false));
            }
        }
        return snapshot;
    }

    private void requestMineRefresh() {
        if (!mineRefreshQueued.compareAndSet(false, true)) return;
        if (!getMainHandler().post(() -> {
            mineRefreshQueued.set(false);
            View root = mineNavigationRoot.get();
            Object page = minePage.get();
            if (root == null || page == null || !root.isAttachedToWindow()) return;
            try {
                updateMinePage(page, root, null);
            } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
                logFailure(failure);
            }
        })) mineRefreshQueued.set(false);
    }

    private void updateMinePage(Object page, View root, Map<String, Boolean> rendered) throws ReflectiveOperationException {
        Map<String, Boolean> current = mineSnapshot();
        Map<String, Boolean> previous = rendered == null ? mineSnapshots.get(root) : rendered;
        if (previous != null && !previous.equals(current)) {
            Method refresh = page.getClass().getDeclaredMethod("refreshModuleList");
            refresh.setAccessible(true);
            refresh.invoke(page);
            logInfo("mine grid rebuilt after visibility preferences changed");
        }
        mineSnapshots.put(root, current);
        updateMineCards(root);
        addMineEntry(root);
    }

    private View mineView(View root, String name) {
        int id = root.getResources().getIdentifier(name, "id", TARGET_PACKAGE);
        return id == 0 ? null : root.findViewById(id);
    }

    private void updateMineCards(View root) {
        if (prefs == null) return;
        View wallet = mineView(root, "wallet_container");
        if (wallet != null) setNavigationHidden(wallet, prefs.getBoolean(GlassSettings.MineCard.WALLET.key, false));
        View task = mineView(root, "single_line_container");
        View title = task == null ? null : mineView(task, "sl_title");
        if (title instanceof TextView && "任务中心".contentEquals(((TextView) title).getText())) {
            setNavigationHidden(task, prefs.getBoolean(GlassSettings.MineCard.TASK_CENTER.key, false));
        }
        View modules = mineView(root, "my_tab_modules_list");
        if (!(modules instanceof ViewGroup)) return;
        ViewGroup cards = (ViewGroup) modules;
        for (int index = 0; index < cards.getChildCount(); index++) {
            View card = cards.getChildAt(index);
            View heading = mineView(card, "title_view");
            if (heading instanceof TextView && "我的游戏".contentEquals(((TextView) heading).getText())) {
                setNavigationHidden(card, prefs.getBoolean(GlassSettings.MineCard.GAMES.key, false));
            }
        }
    }

    private void addMineEntry(View root) {
        View panel = mineView(root, "user_info_panel");
        if (panel == null || !(panel.getParent() instanceof LinearLayout)
                || !(root.getContext() instanceof Activity)) return;
        LinearLayout list = (LinearLayout) panel.getParent();
        if (list.getOrientation() != LinearLayout.VERTICAL
                || list.findViewWithTag(SETTINGS_ENTRY_TAG) != null) return;
        Activity activity = (Activity) root.getContext();
        float density = root.getResources().getDisplayMetrics().density;
        boolean dark = (root.getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK)
                == Configuration.UI_MODE_NIGHT_YES;
        LinearLayout entry = new LinearLayout(activity);
        entry.setTag(SETTINGS_ENTRY_TAG);
        entry.setOrientation(LinearLayout.HORIZONTAL);
        entry.setPadding(Math.round(12 * density), 0, Math.round(16 * density), 0);
        GradientDrawable background = new GradientDrawable();
        background.setColor(dark ? 0xFF202020 : 0xFFFFFFFF);
        background.setCornerRadius(4 * density);
        entry.setBackground(background);
        TextView label = new TextView(activity);
        label.setText(SETTINGS_ENTRY_TAG);
        label.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
        label.setTextColor(dark ? 0xFFF0F0F0 : 0xFF222222);
        label.setGravity(16);
        entry.addView(label, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1));
        TextView arrow = new TextView(activity);
        arrow.setText("›");
        arrow.setTextSize(TypedValue.COMPLEX_UNIT_SP, 24);
        arrow.setTextColor(0xFF999999);
        arrow.setGravity(16);
        entry.addView(arrow, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.MATCH_PARENT));
        entry.setOnClickListener(view -> openModuleSettings(activity));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, Math.round(44 * density));
        params.leftMargin = params.rightMargin = Math.round(12 * density);
        params.topMargin = params.bottomMargin = Math.round(8 * density);
        View reminder = mineView(root, "improve_reminder");
        int index = reminder != null && reminder.getParent() == list
                ? list.indexOfChild(reminder) : list.indexOfChild(panel);
        list.addView(entry, index + 1, params);
    }

    private void openModuleSettings(Activity activity) {
        Intent intent = new Intent().setClassName("io.github.saycm.huyaplus",
                "io.github.saycm.huyaplus.GlassDashboardActivity");
        try {
            Bundle catalog = new Bundle();
            for (Map.Entry<String, ?> item :
                    activity.getSharedPreferences(LiveMenu.CATALOG, Context.MODE_PRIVATE).getAll().entrySet()) {
                if (item.getValue() instanceof String) {
                    catalog.putString(item.getKey(), (String) item.getValue());
                }
            }
            intent.putExtra(LiveMenu.CATALOG, catalog);
            activity.startActivityForResult(intent, 0);
        } catch (android.content.ActivityNotFoundException | SecurityException failure) {
            Toast.makeText(activity, "无法打开虎牙 Plus 设置", Toast.LENGTH_SHORT).show();
            logFailure(failure);
        }
    }

    private Object filterNativeMineModule(Object module) {
        int group = GlassSettings.MineEntry.groupOf(text(field(module, "sId")), text(field(module, "sName")));
        if (group < 0 || prefs == null) return module;
        try {
            List<?> primary = mineRows(field(module, "vItems"));
            List<?> bottom = mineRows(field(module, "vBottomItems"));
            List<?> keptPrimary = filterMineRows(primary, group, false);
            if (primary == keptPrimary) return module;
            int template = module.getClass().getField("iTemplateType").getInt(module);
            boolean leftContent = mineHasSpecialContent(field(module, "tLeftItem"));
            boolean gameplayContent = mineHasSpecialContent(field(module, "tGamePlayInfoModule"));
            if ((template != 4 && (leftContent || gameplayContent))
                    || !Arrays.asList(0, 1, 3, 4, 6, 7, 8).contains(template)) {
                logInfo("mine filtering skipped: native template=" + template
                        + " leftContent=" + leftContent + " gameplayContent=" + gameplayContent);
                return module;
            }
            logInfo("mine entries filtered: native template=" + template
                    + " remaining=" + keptPrimary.size());
            if (keptPrimary.isEmpty() && bottom.isEmpty() && !leftContent && !gameplayContent) return null;
            Object filtered = copyMineModel(module);
            // Bottom scroll entries have a distinct host type and click handler.
            module.getClass().getField("vItems").set(filtered, keptPrimary);
            module.getClass().getField("vBottomItems").set(filtered, new ArrayList<>(bottom));
            module.getClass().getField("iTemplateType").setInt(filtered, template == 4 ? 4 : 0);
            return filtered;
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            logFailure(failure);
            return module;
        }
    }

    private Object filterLizardMineModule(Object module) {
        if (prefs == null) return module;
        Object data = field(module, "tData");
        Object payload = field(data, "mpObject");
        if (!(payload instanceof Map)) return module;
        Map<?, ?> values = (Map<?, ?>) payload;
        int group = GlassSettings.MineEntry.groupOf(mineDynamicId(values.get("id")),
                text(field(values.get("name"), "sString")));
        if (group < 0) return module;
        try {
            Object items = values.get("items");
            List<?> primary = mineRows(field(items, "vArray"));
            List<?> kept = filterMineRows(primary, group, true);
            if (primary == kept) return module;
            String template = text(field(module, "sTemplateUrl")).trim();
            String query = URI.create(template).getRawQuery();
            String templateName = "";
            int templateNameOffset = template.indexOf('?') + 1;
            if (query != null) {
                for (String parameter : query.split("&")) {
                    if (parameter.startsWith("_name=")) {
                        templateName = parameter.substring(6);
                        templateNameOffset += 6;
                        break;
                    }
                    templateNameOffset += parameter.length() + 1;
                }
            }
            if ("MyTabSevenModule".equals(templateName)) return module;
            if (!"MyTabNewFourEachLineModule".equals(templateName)
                    && !"MyTabNewFourAndTwoModule".equals(templateName)
                    && !"MyTabNewFourOrFiveModule".equals(templateName)
                    && !"MyTabNewFiveEachLineModule".equals(templateName)) {
                logInfo("mine filtering skipped: Lizard group=" + group + " template=" + templateName);
                return module;
            }
            if (kept.isEmpty()) {
                logInfo("mine entries filtered: Lizard group=" + group
                        + " template=" + templateName + " remaining=0");
                return null;
            }
            Object copiedItems = copyMineModel(items);
            items.getClass().getField("vArray").set(copiedItems, kept);
            Map<Object, Object> copiedValues = new LinkedHashMap<>(values);
            copiedValues.put("items", copiedItems);
            Object copiedData = copyMineModel(data);
            data.getClass().getField("mpObject").set(copiedData, copiedValues);
            Object filtered = copyMineModel(module);
            module.getClass().getField("tData").set(filtered, copiedData);
            module.getClass().getField("sTemplateUrl").set(filtered,
                    template.substring(0, templateNameOffset) + "MyTabNewFourEachLineModule"
                            + template.substring(templateNameOffset + templateName.length()));
            logInfo("mine entries filtered: Lizard group=" + group
                    + " template=" + templateName + " remaining=" + kept.size());
            return filtered;
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            logFailure(failure);
            return module;
        }
    }

    private List<?> filterMineRows(List<?> rows, int group, boolean lizard) {
        ArrayList<Object> kept = new ArrayList<>(rows.size());
        GlassSettings.MineEntry[] entries = GlassSettings.MineEntry.values();
        for (Object row : rows) {
            Object payload = lizard ? field(row, "mpObject") : null;
            Map<?, ?> item = payload instanceof Map ? (Map<?, ?>) payload : Collections.emptyMap();
            String id = lizard ? mineDynamicId(item.get("id")) : text(field(row, "sId"));
            String title = text(lizard ? field(item.get("title"), "sString") : field(row, "sTitle")).trim();
            boolean hide = false;
            for (GlassSettings.MineEntry entry : entries) {
                if (entry.matches(group, id, title) && prefs.getBoolean(entry.key, false)) {
                    hide = true;
                    break;
                }
            }
            if (!hide) kept.add(row);
        }
        return kept.size() == rows.size() ? rows : kept;
    }

    private static List<?> mineRows(Object rows) {
        return rows instanceof List ? (List<?>) rows : Collections.emptyList();
    }

    private static boolean mineHasSpecialContent(Object value) throws ReflectiveOperationException {
        if (value == null) return false;
        String[] keys;
        switch (value.getClass().getName()) {
            case "com.duowan.HUYA.MyTabLeftItem":
                keys = new String[]{"sTitle", "sIcon", "sDarkIcon", "sAction"};
                break;
            case "com.duowan.HUYA.GamePlayInfoModule":
                keys = new String[]{"vGamePlayInfo", "sHuyaAction", "mpExtInfo"};
                break;
            default:
                return true;
        }
        for (String key : keys) {
            Object content = value.getClass().getField(key).get(value);
            if (content == null) continue;
            if (content instanceof String && ((String) content).trim().isEmpty()) continue;
            if (content instanceof List && ((List<?>) content).isEmpty()) continue;
            if (content instanceof Map && ((Map<?, ?>) content).isEmpty()) continue;
            return true;
        }
        return false;
    }

    private static String mineDynamicId(Object value) {
        String id = text(field(value, "sString"));
        return id.isEmpty() ? text(field(value, "lIntegar")) : id;
    }

    private static Object copyMineModel(Object model) throws ReflectiveOperationException {
        Object copy = model.getClass().getMethod("clone").invoke(model);
        if (copy == null || copy == model) throw new IllegalStateException("Cannot copy Mine page data");
        return copy;
    }

    private static String text(Object value) {
        return value == null ? "" : value.toString();
    }

    private boolean isEnabled(String key) {
        boolean defaultValue = GlassSettings.defaultEnabled(key);
        return prefs == null ? defaultValue : prefs.getBoolean(key, defaultValue);
    }

    private void hookDefaultQuality(ClassLoader classLoader) {
        try {
            Class<?> infoType = classLoader.loadClass(
                    "com.duowan.kiwi.live.model.MultiBitrateInfo");
            for (String name : new String[]{
                    "com.duowan.kiwi.live.panel.recyclerview.BasePortraitMultiStreamPanel",
                    "com.duowan.kiwi.live.panel.BaseMultiStreamPanel",
                    "com.duowan.kiwi.live.panel.test.NewBaseMultiStreamPanel",
                    "com.duowan.kiwi.live.panel.BeautyMultiStreamPanel",
                    "com.duowan.kiwi.live.panel.ImmerseMultiStreamPanel"}) {
                try {
                    Method click = classLoader.loadClass(name)
                            .getDeclaredMethod("onClickRateItem", infoType);
                    trackedHook(click).intercept(chain -> {
                        if (!isSelectedQualityRow(chain.getThisObject(), chain.getArg(0), infoType)) {
                            qualitySession.manualSelection();
                            logInfo("manual quality selection; automatic selection cancelled");
                        }
                        return chain.proceed();
                    });
                } catch (ClassNotFoundException | NoSuchMethodException ignored) {
                    // A panel may be absent in a particular Huya version.
                }
            }

            Class<?> channelType = classLoader.loadClass(
                    "com.duowan.kiwi.liveroom.ChannelPage");
            trackedHook(channelType.getDeclaredMethod("onCreate", android.os.Bundle.class))
                    .intercept(chain -> {
                        onQualityRoomEntered(chain.getThisObject(), classLoader);
                        return chain.proceed();
                    });
            trackedHook(channelType.getDeclaredMethod("onNewIntent", android.content.Intent.class))
                    .intercept(chain -> {
                        onQualityRoomEntered(chain.getThisObject(), classLoader);
                        return chain.proceed();
                    });
            Class<?> lineDataType = classLoader.loadClass(
                    "com.duowan.kiwi.live.multiline.data.MultiLineData");
            Method setLineInfo = findMethod(lineDataType, "setMultiLineInfo", 3);
            if (setLineInfo != null) {
                trackedHook(setLineInfo).intercept(chain -> {
                    int token = qualitySession.current();
                    Object result = chain.proceed();
                    scheduleQualityApply(classLoader, token);
                    return result;
                });
            }
            logInfo("hooked default live quality");
            hookSwipeRoomQuality(classLoader, channelType);
        } catch (Throwable throwable) {
            logFailure(throwable);
        }
    }

    private static boolean isSelectedQualityRow(Object panel, Object rate, Class<?> infoType) {
        Object adapter = field(panel, "mRateAdapter");
        if (adapter == null || !infoType.isInstance(rate)) return false;
        try {
            Method selected;
            try { selected = adapter.getClass().getMethod("getSelectedId"); }
            catch (NoSuchMethodException missing) { selected = adapter.getClass().getMethod("c"); }
            long current = ((Number) selected.invoke(adapter)).longValue();
            return current == ((Number) infoType.getMethod("getBitrate").invoke(rate)).intValue();
        } catch (ReflectiveOperationException | RuntimeException ignored) {
            return false;
        }
    }

    private void hookSwipeRoomQuality(ClassLoader loader, Class<?> channelType)
            throws ReflectiveOperationException {
        Class<?> binder = null;
        Class<?> holder = null;
        for (String livePackage : new String[]{
                "com.duowan.kiwi.liveroomslide.item.live.",
                "com.duowan.kiwi.universal.item.live."}) {
            try {
                binder = loader.loadClass(livePackage + "UniversalRoomItemViewBinder");
                holder = loader.loadClass(livePackage + "UniversalRoomItemViewHolder");
                break;
            } catch (ClassNotFoundException missing) {
                binder = null;
                holder = null;
            }
        }
        if (binder == null || holder == null) {
            throw new ClassNotFoundException(
                    "UniversalRoomItemViewBinder/UniversalRoomItemViewHolder");
        }
        Class<?> item = loader.loadClass("com.duowan.HUYA.UserRecItem");
        Method enter = binder.getDeclaredMethod("onPageEnter", int.class, holder, item, boolean.class);
        trackedHook(enter).intercept(chain -> {
            try {
                Object reference = field(chain.getThisObject(), "fragment");
                Object fragment = reference instanceof WeakReference
                        ? ((WeakReference<?>) reference).get() : null;
                Object activity = fragment == null ? null
                        : fragment.getClass().getMethod("getActivity").invoke(fragment);
                Object uid = field(chain.getArg(2), "lUid");
                if (channelType.isInstance(activity) && uid instanceof Number) {
                    int token = qualitySession.enterRoom(((Number) uid).longValue());
                    if (token != 0) {
                        scheduleRoomQualityNotice((Activity) activity, loader, token);
                        scheduleQualityApply(loader, token);
                        logInfo("started quality session for selected live room");
                    }
                }
            } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
                logFailure(failure);
            }
            return chain.proceed();
        });
        logInfo("hooked swipe room quality");
    }

    private void scheduleQualityApply(ClassLoader classLoader, int token) {
        if (!qualitySession.queue(token)) return;
        getMainHandler().postDelayed(() -> {
            boolean retry;
            try {
                retry = qualitySession.pending(token) && !applyConfiguredQuality(classLoader, token);
            } finally {
                qualitySession.dequeue(token);
            }
            if (retry) scheduleQualityApply(classLoader, token);
        }, 1800L);
    }

    private void onQualityRoomEntered(Object activity, ClassLoader loader) {
        int token = qualitySession.enter();
        if (activity instanceof Activity) {
            scheduleRoomQualityNotice((Activity) activity, loader, token);
        }
    }

    private void scheduleRoomQualityNotice(Activity activity, ClassLoader loader, int token) {
        if (qualityNotice != null) {
            qualityNotice.cancel();
            qualityNotice = null;
        }
        WeakReference<Activity> room = new WeakReference<>(activity);
        getMainHandler().postDelayed(() -> showRoomQuality(room, loader, token, 20), 2200L);
    }

    private void showRoomQuality(WeakReference<Activity> room, ClassLoader loader,
                                 int token, int attemptsLeft) {
        Activity activity = room.get();
        if (!qualitySession.noticePending(token) || activity == null
                || activity.isFinishing() || activity.isDestroyed()) return;
        if (activity.hasWindowFocus() && qualitySession.noticeReady(token, qualityNoticeTime())) {
            try {
                String label = playingQualityLabel(loader, token);
                if (!label.isEmpty() && qualitySession.claimNotice(token, qualityNoticeTime())) {
                    qualityNotice = Toast.makeText(activity.getApplicationContext(),
                            "当前画质：" + label, Toast.LENGTH_SHORT);
                    qualityNotice.show();
                    return;
                }
            } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
                logFailure(failure);
                return;
            }
        }
        if (attemptsLeft > 1) {
            getMainHandler().postDelayed(
                    () -> showRoomQuality(room, loader, token, attemptsLeft - 1), 500L);
        }
    }

    private String playingQualityLabel(ClassLoader loader, int token)
            throws ReflectiveOperationException {
        Class<?> moduleType = loader.loadClass("com.duowan.kiwi.live.api.multiline.IMultiLineModule");
        Object module = findMultiLineModule(loader, moduleType, token);
        if (module == null || !Boolean.TRUE.equals(moduleType.getMethod("isInChannel").invoke(module))) {
            return "";
        }
        long playId = ((Number) moduleType.getMethod("getPlayId").invoke(module)).longValue();
        Class<?> componentType = loader.loadClass("com.duowan.kiwi.player.ILivePlayerComponent");
        Object component = HuyaComponents.get(loader, componentType);
        if (component == null) return "";
        Object players = componentType.getMethod("getLivePlayerModule").invoke(component);
        if (players == null) return "";
        Class<?> playersType = loader.loadClass("com.duowan.kiwi.player.ILivePlayerModule");
        Object player = playersType.getMethod("getMultiVideoPlayer", long.class).invoke(players, playId);
        Class<?> playerType = loader.loadClass("com.duowan.kiwi.player.ILivePlayer");
        if (player == null || !Boolean.TRUE.equals(playerType.getMethod("isVideoPlaying").invoke(player))) {
            return "";
        }
        int bitrate = ((Number) playerType.getMethod("getCurrentBitrate").invoke(player)).intValue();
        int lineIndex = ((Number) moduleType.getMethod("getLineIndex").invoke(module)).intValue();
        Class<?> infoType = loader.loadClass("com.duowan.kiwi.live.model.MultiBitrateInfo");
        Method getBitrate = infoType.getMethod("getBitrate");
        Method getDisplayName = infoType.getMethod("getDisplayName");
        Method getHevcBitrate = infoType.getMethod("getHEVCBitRate");
        String hevcLabel = "";
        String originalLabel = "";
        for (Object item : currentLineBitrates(loader, moduleType, module, lineIndex)) {
            if (!infoType.isInstance(item)) continue;
            String label = text(getDisplayName.invoke(item)).trim();
            if (label.isEmpty()) continue;
            int tierBitrate = ((Number) getBitrate.invoke(item)).intValue();
            if (tierBitrate == bitrate) return label;
            if (tierBitrate == 0) originalLabel = label;
            if (bitrate > 0 && ((Number) getHevcBitrate.invoke(item)).intValue() == bitrate) {
                hevcLabel = label;
            }
        }
        if (!hevcLabel.isEmpty()) return hevcLabel;
        if (bitrate <= 0 || originalLabel.isEmpty()) return "";
        int originalBitrate = ((Number) moduleType.getMethod("getOriginalBitrate", long.class)
                .invoke(module, playId)).intValue();
        return bitrate == originalBitrate ? originalLabel : "";
    }

    private boolean applyConfiguredQuality(ClassLoader classLoader, int token) {
        int preferred = prefs == null ? LiveQuality.FOLLOW
                : prefs.getInt(GlassSettings.KEY_LIVE_QUALITY, LiveQuality.FOLLOW);
        if (preferred == LiveQuality.FOLLOW || !qualitySession.beginAttempt(token)) return true;
        try {
            Class<?> moduleType = classLoader.loadClass(
                    "com.duowan.kiwi.live.api.multiline.IMultiLineModule");
            Object module = findMultiLineModule(classLoader, moduleType, token);
            if (module == null
                    || !Boolean.TRUE.equals(moduleType.getMethod("isInChannel").invoke(module))
                    || !Boolean.TRUE.equals(moduleType.getMethod("hasValidLine").invoke(module))) {
                return false;
            }
            int lineIndex = ((Number) moduleType.getMethod("getLineIndex")
                    .invoke(module)).intValue();
            Class<?> infoType = classLoader.loadClass(
                    "com.duowan.kiwi.live.model.MultiBitrateInfo");
            Method getBitrate = infoType.getMethod("getBitrate");
            Method getDisplayName = infoType.getMethod("getDisplayName");
            Field enabled = infoType.getField("iEnable");
            Map<Integer, String> rates = new LinkedHashMap<>();
            for (Object item : currentLineBitrates(classLoader, moduleType, module, lineIndex)) {
                if (!infoType.isInstance(item) || enabled.getInt(item) != 1) continue;
                int bitrate = ((Number) getBitrate.invoke(item)).intValue();
                if (qualitySession.rejected(token, bitrate)) continue;
                Object name = getDisplayName.invoke(item);
                rates.put(bitrate, name == null ? null : String.valueOf(name));
            }
            if (rates.isEmpty()) return false;
            int selected = LiveQuality.select(preferred, -1, rates);
            if (selected < 0) return false;
            if (!qualitySession.pending(token)) return true;
            requestDefaultQuality(classLoader, moduleType, module, token, lineIndex, selected);
            logInfo("requested default quality line=" + lineIndex
                    + " selected=" + selected + " available=" + rates);
            return true;
        } catch (Throwable throwable) {
            logFailure(throwable);
            return false;
        }
    }

    private void requestDefaultQuality(ClassLoader loader, Class<?> moduleType, Object module,
                                       int token, int lineIndex, int bitrate)
            throws ReflectiveOperationException {
        Class<?> listenerType = loader.loadClass(
                "com.duowan.kiwi.live.api.multiline.IMultiStreamSwitchListener");
        Method add = moduleType.getMethod("addMultiStreamSwitchListener", listenerType);
        Method remove = moduleType.getMethod("releaseMultiStreamSwitchListener", listenerType);
        Method switchLine = moduleType.getMethod("switchLineTo", int.class, int.class, boolean.class);
        Handler handler = getMainHandler();
        AtomicBoolean done = new AtomicBoolean();
        Object[] listener = new Object[1];
        Runnable timeout = () -> {
            if (!done.compareAndSet(false, true)) return;
            removeQualityListener(remove, module, listener[0]);
            if (qualitySession.claim(token)) logInfo("default quality result unavailable; leaving playback to Huya");
        };
        listener[0] = Proxy.newProxyInstance(loader, new Class<?>[]{listenerType}, (proxy, method, args) -> {
            switch (method.getName()) {
                case "equals": return proxy == args[0];
                case "hashCode": return System.identityHashCode(proxy);
                case "toString": return "HuyaPlusQualitySwitchListener";
                case "onLineSwitchResult":
                case "onSwitchStreamResult":
                    boolean success = Boolean.TRUE.equals(args[0]);
                    // Huya iterates its listener list while delivering the result.
                    handler.post(() -> {
                        if (!done.compareAndSet(false, true)) return;
                        handler.removeCallbacks(timeout);
                        removeQualityListener(remove, module, proxy);
                        if (!qualitySession.pending(token)) return;
                        if (success) {
                            qualitySession.claim(token);
                            qualitySession.deferNotice(token, qualityNoticeTime() + 1000L);
                        } else {
                            qualitySession.endSwitch(token, bitrate);
                            scheduleQualityApply(loader, token);
                        }
                    });
                    return null;
                default: return method.getReturnType() == boolean.class ? Boolean.FALSE : null;
            }
        });
        qualitySession.startSwitch(token);
        try {
            add.invoke(module, listener[0]);
            switchLine.invoke(module, lineIndex, bitrate, true);
            handler.postDelayed(timeout, 5000L);
        } catch (ReflectiveOperationException | RuntimeException failure) {
            done.set(true);
            removeQualityListener(remove, module, listener[0]);
            qualitySession.endSwitch(token, -1);
            throw failure;
        }
    }

    private void removeQualityListener(Method remove, Object module, Object listener) {
        try { remove.invoke(module, listener); }
        catch (ReflectiveOperationException | RuntimeException failure) { logFailure(failure); }
    }

    private Object findMultiLineModule(ClassLoader loader, Class<?> moduleType, int token)
            throws ReflectiveOperationException {
        long roomId = qualitySession.roomId(token);
        if (roomId < 0L) return null;
        Class<?> componentType = loader.loadClass("com.duowan.kiwi.live.api.ILiveComponent");
        Object component = HuyaComponents.get(loader, componentType);
        if (component == null) return null;
        // Creating a room entry here can mask the active line module during Huya's auto-slide check.
        Object module = componentType.getMethod("tryGetMultiLineModule", long.class)
                .invoke(component, roomId);
        if (module == null) return null;
        long playId = ((Number) moduleType.getMethod("getPlayId").invoke(module)).longValue();
        if (qualitySession.matchesRoom(token, playId)) return module;
        if (playId != 0L) return null;
        // Huya promotes the active player to slot 0 and retains its room ID as the previous ID.
        long previousId = ((Number) moduleType.getMethod("getPrePlayerId").invoke(module)).longValue();
        return qualitySession.matchesRoom(token, previousId) ? module : null;
    }

    private static long qualityNoticeTime() {
        return TimeUnit.NANOSECONDS.toMillis(System.nanoTime());
    }

    private static List<?> currentLineBitrates(ClassLoader loader, Class<?> moduleType,
                                               Object module, int lineIndex)
            throws ReflectiveOperationException {
        Object raw = moduleType.getMethod("getLines").invoke(module);
        if (!(raw instanceof Pair)) return Collections.emptyList();
        Pair<?, ?> lines = (Pair<?, ?>) raw;
        Class<?> lineType = loader.loadClass("com.duowan.kiwi.live.model.ABSLine");
        Method getLineIndex = lineType.getMethod("getLineIndex");
        for (Object group : new Object[]{lines.first, lines.second}) {
            if (!(group instanceof List)) continue;
            for (Object line : (List<?>) group) {
                if (lineType.isInstance(line) && ((Number) getLineIndex.invoke(line)).intValue() == lineIndex) {
                    Object rates = lineType.getMethod("getBitrateInfoList").invoke(line);
                    return rates instanceof List ? (List<?>) rates : Collections.emptyList();
                }
            }
        }
        return Collections.emptyList();
    }

    private void hookVipAdFilter(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.popup.impl.pubscreen.PopupStrategyConditionHelper");
            Class<?> itemType = classLoader.loadClass("com.duowan.kiwi.popup.api.PopupItem");
            Method summary = itemType.getMethod("getSummary");
            Method filter = type.getDeclaredMethod("checkPlatformVipFilter", itemType);
            trackedHook(filter).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                Object item = chain.getArg(0);
                Object flag = item == null ? null
                        : field(summary.invoke(item), "iIsNoShowForPlatformVip");
                if (flag instanceof Number && ((Number) flag).intValue() == 1) {
                    logInfo("blocked VIP-exempt live-room ad");
                    return false;
                }
                return chain.proceed();
            });
            logInfo("hooked VIP-exempt live-room ad filter");
        } catch (Throwable throwable) {
            logFailure(throwable);
        }
    }

    private void hookVip4KPlayback(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.live.vip4k.Vip4KPlayHelper");
            Method active = type.getDeclaredMethod("isPlatformVipActive");
            // Use the existing member playback branch only inside the 4K helper.
            // Stream availability and CDN authentication still use Huya's data.
            trackedHook(active).setPriority(PRIORITY_HIGHEST).intercept(chain -> true);
            logInfo("hooked experimental 4K playback branch");
        } catch (Throwable throwable) {
            logFailure(throwable);
        }
    }

    private void hookImmerseFeedAds(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.immersepage.impl.data.ImmerseDataManagerImpl");
            Method filterList = findMethod(type, "filterList", 3);
            if (filterList == null) {
                return;
            }
            trackedHook(filterList).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                return filterImmerseAds(chain.proceed(), "immersive feed");
            });
            logInfo("hooked immersive recommendation feed ads");

            Class<?> callback = classLoader.loadClass(
                    "com.duowan.kiwi.immersepage.impl.data.IImmerseDataManager$InertItemCallback");
            Method insertAd = type.getDeclaredMethod(
                    "insertAdIfNeed", int.class, ArrayList.class, List.class, callback);
            trackedHook(insertAd).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                if (((List<?>) chain.getArg(1)).isEmpty()) return chain.proceed();
                // Huya leaves the list and its callback untouched when there is no ad to insert.
                logInfo("blocked immersive swipe ad insertion");
                return null;
            });
            logInfo("hooked immersive swipe ad insertion");
        } catch (Throwable throwable) {
            logFailure(throwable);
        }
        try {
            Class<?> adapter = classLoader.loadClass(
                    "com.duowan.kiwi.universalslide.impl.adapter.UniversalSlideAdapter");
            Method filter = adapter.getDeclaredMethod("filterSupportedItems", List.class);
            trackedHook(filter).setPriority(PRIORITY_HIGHEST).intercept(chain ->
                    filterImmerseAds(chain.proceed(), "swipe list"));
            logInfo("hooked swipe list ad filter");
        } catch (Throwable throwable) {
            logFailure(throwable);
        }
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.list.homepage.tab.recommend.BaseRecommendPresenter");
            Method gridItems = findMethod(type, "getGridGameCardItemList", 3);
            if (gridItems != null) {
                trackedHook(gridItems).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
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
                        logInfo("filtered " + removed + " recommendation grid ads");
                        return filtered;
                    }
                    return result;
                });
                logInfo("hooked recommendation grid ads");
            }
        } catch (Throwable throwable) {
            logFailure(throwable);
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
        logInfo("filtered " + removed + " ads from " + source);
        return filtered;
    }

    private static boolean isImmerseAdItem(Object item) {
        if (item == null) {
            return false;
        }
        if ("com.duowan.HUYA.UserRecItem".equals(item.getClass().getName())) {
            Object ads = field(field(item, "tMCard"), "vAdCard");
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

    private void hookDisplayAds(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.adsplash.controller.AdRouter");
            Method route = findMethod(type, "isNeedShowAdSplash", 4);
            if (route != null) {
                trackedHook(route).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                    // 6 is Huya's own "splash disabled" result. The caller still
                    // completes its normal NO_AD callbacks and opens the homepage.
                    logInfo("blocked splash before display");
                    return 6;
                });
                logInfo("hooked splash display decision");
            }
        } catch (Throwable throwable) {
            logFailure(throwable);
        }
        try {
            Class<?> type = classLoader.loadClass("com.duowan.kiwi.ad.impl.HyAdModule");
            Method shield = findMethod(type, "isNeedShieldAdOutLivingRoom", 0);
            if (shield != null) {
                trackedHook(shield).setPriority(PRIORITY_HIGHEST).intercept(chain -> true);
                // The in-room shield also guards rewarded-ad requests, so leave it alone.
                logInfo("enabled ordinary ad request shield");
            }
        } catch (Throwable throwable) {
            logFailure(throwable);
        }
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.list.patface.chain.PatFaceInterceptorChain");
            Method proceed = type.getDeclaredMethod("proceed", int.class);
            trackedHook(proceed).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                // Stop before constructing or enqueuing the promotional dialog.
                logInfo("blocked automatic promotion location=" + chain.getArg(0));
                return false;
            });
            logInfo("hooked automatic promotion decision");
        } catch (Throwable throwable) {
            logFailure(throwable);
        }
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.list.homepage.tab.recommend.BaseRecommendPresenter");
            Method callback = findMethod(type, "onLiveListAdBack", 4);
            if (callback != null) {
                trackedHook(callback).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                    logInfo("blocked recommendation ad injection ad="
                            + field(chain.getArg(0), "iId"));
                    return null;
                });
                logInfo("hooked recommendation ad injection");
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
            trackedHook(insertGrid).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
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
                    logInfo("filtered " + removed
                            + " ads after recommendation grid insertion");
                }
                return result;
            });
            logInfo("hooked recommendation grid insertion");
        } catch (Throwable throwable) {
            logFailure(throwable);
        }
    }

    private void hookOfflineRoomAd(ClassLoader loader) {
        try {
            Class<?> view = loader.loadClass("com.duowan.kiwi.liveend.impl.views.NotLivingView");
            Class<?> event = loader.loadClass(
                    "com.duowan.kiwi.livead.api.adplugin.event.IPresenterAdEvent$ShowNotLiveAdEvent");
            Method show = view.getDeclaredMethod("onShowStopLiveAdEvent", event);
            trackedHook(show).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                logInfo("blocked offline-room autoplay ad");
                return null;
            });
        } catch (Throwable failure) {
            logFailure(failure);
        }
    }

    private void hookRecommendVideos(ClassLoader loader) {
        try {
            Class<?> fragment = loader.loadClass(
                    "com.duowan.kiwi.list.homepage.tab.recommend.GameRecommendFragment");
            Class<?> mode = loader.loadClass("com.duowan.kiwi.listframe.RefreshListener$RefreshMode");
            Method endRefresh = fragment.getDeclaredMethod("endRefresh", List.class, mode, int.class);
            trackedHook(endRefresh).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                Object data = chain.getArg(0);
                if (data instanceof List) {
                    List<Object> filtered = new ArrayList<>((List<?>) data);
                    if (filtered.removeIf(HuyaCompatEntry::isRecommendVideo)) {
                        logInfo("filtered videos from homepage recommendations");
                        return chain.proceed(new Object[]{filtered, chain.getArg(1), chain.getArg(2)});
                    }
                }
                return chain.proceed();
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            logFailure(failure);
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
                    user = field(row, "userRecItem");
                    if (!Integer.valueOf(7).equals(field(user, "iViewType"))) return false;
                    break;
                default:
                    return false;
            }
            Object card = field(user, "tMCard");
            if (!Integer.valueOf(1).equals(field(card, "iCardType"))) return false;
            Object moments = field(card, "vMomentCard");
            return moments instanceof List && !((List<?>) moments).isEmpty()
                    && field(((List<?>) moments).get(0), "tVideoInfo") != null;
        } catch (ReflectiveOperationException | RuntimeException | LinkageError ignored) {
            return false;
        }
    }

    private void hookNativeLiveAdBanner(ClassLoader loader) {
        try {
            Class<?> type = loader.loadClass("com.duowan.kiwi.livead.api.adbanner.view.AdLiveBannerView");
            Method show = type.getDeclaredMethod("showAd", List.class, Map.class);
            Method hide = type.getMethod("hideAd");
            trackedHook(show).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                hide.invoke(chain.getThisObject());
                logInfo("blocked native live-room banner");
                return false;
            });
            logInfo("hooked native live-room banner");
        } catch (Throwable failure) {
            logFailure(failure);
        }
    }

    private void hookNativeLiveAdFloat(ClassLoader loader) {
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
            trackedHook(display).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                logInfo("blocked native live-room floating promotion");
                return null;
            });
            logInfo("hooked native live-room floating promotion");
        } catch (Throwable failure) {
            logFailure(failure);
        }
        try {
            Class<?> type = loader.loadClass("com.duowan.kiwi.universal.live.pubscreen.biz.UniversalLiveAdFloat");
            Method visibility = type.getDeclaredMethod("changeFloatAdVisibilityIfNeed", boolean.class);
            trackedHook(visibility).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                if (Boolean.TRUE.equals(chain.getArg(0))) {
                    logInfo("hid live-room floating ad");
                    return chain.proceed(new Object[]{false});
                }
                return chain.proceed();
            });
            logInfo("hooked live-room floating ad visibility");
        } catch (Throwable failure) {
            logFailure(failure);
        }
    }

    private void hookLiveRoomCards(ClassLoader classLoader, boolean campaigns, boolean cart,
            boolean landscapeSidebar) {
        if (campaigns) {
            try {
                Class<?> type = classLoader.loadClass(
                        "com.duowan.kiwi.universal.live.activitybar.banner.UniversalLiveBannerView");
                Method setData = type.getDeclaredMethod("setData", List.class);
                trackedHook(setData).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                    Object data = chain.getArg(0);
                    if (data instanceof List && !((List<?>) data).isEmpty()) {
                        logInfo("cleared live-room promotion banner");
                        return chain.proceed(new Object[]{new ArrayList<>()});
                    }
                    return chain.proceed();
                });
                logInfo("hooked live-room promotion banner data");
            } catch (Throwable throwable) {
                logFailure(throwable);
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
            Method interactiveInfo = findMethod(itemType, "getInteractiveComInfo", 0);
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
            logInfo("hooked live-room campaign shortcuts");
        } catch (Throwable throwable) {
            logFailure(throwable);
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
            logInfo("hooked live-room input bar campaign shortcuts");
        } catch (Throwable throwable) {
            logFailure(throwable);
        }
        if (campaigns) {
            try {
                Class<?> type = classLoader.loadClass("com.duowan.kiwi.popup.impl.PopupModule");
                Class<?> itemType = classLoader.loadClass("com.duowan.kiwi.popup.api.PopupItem");
                Method businessKey = itemType.getMethod("getBusinessKey");
                for (String name : new String[]{"tryShowPopup", "tryPlaceholderPopup"}) {
                    Method show = type.getDeclaredMethod(name, itemType);
                    trackedHook(show).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                        Object item = chain.getArg(0);
                        Object key = item == null ? null : businessKey.invoke(item);
                        if ("cardcollectionactivity_streamertrigger".equals(key)) {
                            logInfo("blocked card collection promotion before queueing");
                            return false;
                        }
                        if (key instanceof String && ((String) key).endsWith("_autotrigger")) {
                            logInfo("blocked automatic live-room card before queueing");
                            return false;
                        }
                        return chain.proceed();
                    });
                }
                logInfo("hooked automatic live-room cards");
            } catch (Throwable throwable) {
                logFailure(throwable);
            }
        }
        if (campaigns || landscapeSidebar) {
            try {
                Class<?> type = classLoader.loadClass(
                        "com.huya.kiwi.hyext.delegate.api.HYExtRightTopWindowModeManager");
                Method create = findMethod(type, "createFloatWindowItemView", 5);
                if (create != null) {
                    trackedHook(create).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                        Object fragment = chain.getArg(1);
                        String promotionId = promotionMiniAppId(fragment);
                        if ((fragment == null || promotionId != null) && chain.getArg(2) != null
                                && (campaigns || (landscapeSidebar && Boolean.TRUE.equals(chain.getArg(4))))) {
                            logInfo(promotionId != null ? "blocked promotion miniapp window app=" + promotionId
                                    : "blocked server-pushed live-room activity window");
                            return null;
                        }
                        return chain.proceed();
                    });
                    logInfo("hooked promotional live-room window creation");
                }
            } catch (Throwable throwable) {
                logFailure(throwable);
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
                trackedHook(enqueue).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                    Object id = chain.getArg(0);
                    if (id instanceof String && ((String) id).startsWith("floatball_ad_")) {
                        logInfo("blocked live-room floating ad before queueing");
                        return null;
                    }
                    return chain.proceed();
                });
                logInfo("hooked live-room floating ad queue");
            } catch (Throwable throwable) {
                logFailure(throwable);
            }
        }
        if (cart) {
            try {
                Class<?> type = classLoader.loadClass(
                        "com.duowan.kiwi.inputbar.api.view.entryview.ShoppingEntryView");
                for (Constructor<?> constructor : type.getDeclaredConstructors()) {
                    trackedHook(constructor).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                        Object result = chain.proceed();
                        Object target = chain.getThisObject();
                        if (target instanceof View) {
                            ((View) target).addOnAttachStateChangeListener(
                                    new View.OnAttachStateChangeListener() {
                                        @Override
                                        public void onViewAttachedToWindow(View view) {
                                            view.setVisibility(View.GONE);
                                        view.post(() -> view.setVisibility(View.GONE));
                                            logInfo("hid live-room shopping entry");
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
                logInfo("hooked live-room shopping entry");
            } catch (Throwable throwable) {
                logFailure(throwable);
            }
        }
    }

    private void hookLiveRedPacket(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.redpacket.impl.entity.RedPacketEntryView");
            hookRewardEntry(type);
            logInfo("hooked live-room red packet entry");
        } catch (Throwable failure) {
            logFailure(failure);
        }
        for (String name : LIVE_REWARD_FLOAT_CLASSES) {
            try {
                Class<?> type = classLoader.loadClass(name);
                hookRewardEntry(type);
                logInfo("hooked live-room reward float " + name);
                break;
            } catch (ClassNotFoundException missing) {
                // Try the class location used by the other supported Huya version.
            } catch (Throwable failure) {
                logFailure(failure);
                break;
            }
        }
    }

    private void hookRewardEntry(Class<?> type) {
        for (Constructor<?> constructor : type.getDeclaredConstructors()) {
            trackedHook(constructor).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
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
            logInfo("hid live-room red packet entry");
        }
    }

    private void hookWeekStarBanner(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.universal.live.activitybar.banner.UniversalTaskBannerView");
            for (Constructor<?> constructor : type.getDeclaredConstructors()) {
                trackedHook(constructor).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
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
            logInfo("hooked live-room task banner");
        } catch (Throwable failure) {
            logFailure(failure);
        }
    }

    private void hideWeekStarBanner(View view) {
        if (view.getVisibility() != View.GONE) {
            view.setVisibility(View.GONE);
            logInfo("hid live-room week star component");
        }
    }

    private void hookLandscapeHighlightMark(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.livehighlightmark.impl.view.HighlightMarkView");
            Method setVisible = type.getDeclaredMethod("setVisible", boolean.class);
            trackedHook(setVisible).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                Object result = chain.proceed();
                if (chain.getThisObject() instanceof View) {
                    updateHighlightMarkVisibility((View) chain.getThisObject());
                }
                return result;
            });
            for (Constructor<?> constructor : type.getDeclaredConstructors()) {
                trackedHook(constructor).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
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
            logInfo("hooked live-room highlight mark visibility");
        } catch (Throwable failure) {
            logFailure(failure);
        }
    }

    private void updateHighlightMarkVisibility(View view) {
        updateLandscapeVisibility(view, isLandscape(view), hiddenHighlightMarks,
                "hid live-room highlight mark in landscape");
    }

    private void hookLandscapeRewardShortcuts(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass(
                    "com.duowan.kiwi.interaction.impl.view.UniversalComponentNavigationView");
            Class<?> itemType = classLoader.loadClass(
                    "com.duowan.kiwi.interaction.api.data.ComponentPanelItemInfo");
            Method reminder = findMethod(itemType, "getInteractiveComInfo", 0);
            Method setData = findMethod(type, "setComponentData", 1);
            if (reminder == null || setData == null) {
                return;
            }
            trackedHook(setData).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                Object data = chain.getArg(0);
                if (!(data instanceof List) || !isLandscape(chain.getThisObject())) {
                    return chain.proceed();
                }
                List<Object> filtered = new ArrayList<>((List<?>) data);
                if (!filtered.removeIf(item -> itemType.isInstance(item)
                        && isRewardShortcut(item, reminder))) {
                    return chain.proceed();
                }
                logInfo("filtered landscape live-room reward shortcuts");
                return chain.proceed(new Object[]{filtered});
            });
            logInfo("hooked landscape live-room reward shortcuts");
        } catch (Throwable failure) {
            logFailure(failure);
        }
    }

    private void hookLandscapeRightSidebar(ClassLoader classLoader) {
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
            logFailure(failure);
        }
    }

    private void hookLandscapeSidebarView(Class<?> type) {
        try {
            for (Constructor<?> constructor : type.getDeclaredConstructors()) {
                trackedHook(constructor).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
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
            logInfo("hooked landscape right sidebar " + type.getName());
        } catch (Throwable failure) {
            logFailure(failure);
        }
    }

    private void updateRightSidebarVisibility(View root) {
        int id = root.getResources().getIdentifier(
                "fl_right_sidebar_container", "id", TARGET_PACKAGE);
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
                logInfo(message);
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
            Object button = field(field(reminder.invoke(item), "tReminderInfo"), "sButton");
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
        trackedHook(refresh).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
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
            logInfo("filtered live-room promotion entries via " + refresh.getName());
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

    private void hookListAds(ClassLoader classLoader) {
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
                    trackedHook(method).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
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
                                logInfo("filtered " + removed
                                        + " list ads via " + chain.getExecutable().getName());
                                return chain.proceed(args);
                            }
                        } else if (isAdLineItem(input)) {
                            // Skip the notification as well as the insertion.
                            logInfo("blocked single list ad");
                            return null;
                        }
                        return chain.proceed();
                    });
                    count++;
                }
                if (count == 0) {
                    logFailure(new NoSuchMethodException(name + " list mutation interfaces"));
                }
                logInfo("hooked " + name + " mutations=" + count);
            } catch (Throwable throwable) {
                logFailure(throwable);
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
            if ("com.duowan.kiwi.list.component.RecommendAdComponent$ViewObject".equals(name)
                    || "com.duowan.kiwi.ad.ui.BigPicAdComponentViewObject".equals(name)
                    || "com.duowan.kiwi.ad.ui.SmallPicAdComponentViewObject".equals(name)) {
                return true;
            }
            if (field(view, "liveListAdInfo") != null
                    || field(view, "mLiveListAdInfo") != null) {
                return true;
            }
            Object user = "com.duowan.HUYA.UserRecItem".equals(name)
                    ? view : field(view, "userRecItem");
            if (user == null) {
                user = field(view, "mUserRecItem");
            }
            Object card = field(user, "tMCard");
            Object kind = field(card, "iCardType");
            Object ads = field(card, "vAdCard");
            return kind instanceof Number && ((Number) kind).intValue() == 4
                    && ads instanceof List && !((List<?>) ads).isEmpty();
        } catch (Throwable throwable) {
            // Unknown rows keep their original behavior.
            return false;
        }
    }

    private void hookMiniappAds(ClassLoader classLoader, boolean ads, boolean rewards) {
        try {
            Class<?> type = classLoader.loadClass(TARGET_CLASS);
            for (String name : new String[]{
                    "showRewardedVideoAd", "showCustomAd", "openCustomAd"}) {
                boolean banner = "showCustomAd".equals(name);
                if (banner ? !ads : !rewards) {
                    continue;
                }
                Method show = findMethod(type, name, 2);
                if (show == null) {
                    Log.w(TAG, name + " not found");
                    continue;
                }

                boolean custom = "openCustomAd".equals(name);
                trackedHook(show).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                    String adId = readAdId(
                            chain.getArg(0),
                            custom || banner ? "customAdId" : "rewardedVideoAdId");
                    if (adId == null || adId.isEmpty()) {
                        return chain.proceed();
                    }

                    Object callback = chain.getArg(1);
                    if (banner) {
                        callSuccess(callback);
                        logInfo("skipped miniapp banner");
                        return null;
                    }

                    Object module = chain.getThisObject();
                    callSuccess(callback);
                    getMainHandler().postDelayed(
                            () -> emitMiniappReward(module, adId, custom), 100L);
                    logInfo("skipped miniapp " + name);
                    return null;
                });
                logInfo("hooked " + TARGET_CLASS + "." + name + "/2");
            }
        } catch (Throwable throwable) {
            Log.w(TAG, "init failed", throwable);
            logFailure(throwable);
        }
    }

    private void hookStartupGuide(ClassLoader classLoader) {
        ReflectiveOperationException missing = null;
        for (String name : new String[]{"ryxq.uzb", "ryxq.q2c", "ryxq.n2c"}) {
            try {
                Class<?> type = classLoader.loadClass(name);
                Method setVisibility = type.getDeclaredMethod("shouldShowGuideDialog", boolean.class);
                Method shouldShow = type.getDeclaredMethod("shouldShowGuideDialog");
                trackedHook(setVisibility).intercept(chain -> chain.proceed(new Object[]{false}));
                trackedHook(shouldShow).intercept(chain -> false);
                logInfo("hooked startup guide display " + name);
                return;
            } catch (ClassNotFoundException | NoSuchMethodException failure) {
                missing = failure;
            } catch (Throwable failure) {
                logFailure(failure);
                return;
            }
        }
        if (missing != null) logFailure(missing);
    }

    private void hookTaskCenterRewards(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass("com.huya.kiwi.hyweb.modules.HYWebAd");
            Method click = findMethod(type, "realClick", 6);
            if (click == null) return;
            Method getWebView = type.getMethod("getWebView");
            Class<?> react = classLoader.loadClass("com.huya.hybrid.react.utils.ReactHelper");
            Method parseBoolean = react.getMethod(
                    "webSafelyParseBoolean", Object.class, String.class, boolean.class);
            Method parseInt = react.getMethod(
                    "webSafelyParseInt", Object.class, String.class, int.class);
            Class<?> gsonType = classLoader.loadClass("com.google.gson.Gson");
            Object gson = gsonType.getConstructor().newInstance();
            Method toJson = gsonType.getMethod("toJson", Object.class);
            Class<?> managerType;
            try {
                managerType = classLoader.loadClass(
                        "com.duowan.biz.adreward.impl.HyLotteryAdAwardManager");
            } catch (ClassNotFoundException moved) {
                managerType = classLoader.loadClass(AWARD_MANAGER_CLASS);
            }
            Object companion = managerType.getField("Companion").get(null);
            Object manager = companion.getClass().getMethod("getInstance").invoke(companion);
            Class<?> listenerType = classLoader.loadClass(
                    "com.duowan.kiwi.ad.api.IHyLotteryAdHelper$HyRewardAdListener");
            Method award = managerType.getMethod("onAwardCommonRewardAdTask", String.class,
                    Map.class, int.class, String.class, String.class, listenerType);
            Constructor<?> event = classLoader.loadClass(
                    "com.duowan.kiwi.crossplatform.base.webview.event.WebNativeEventEntity")
                    .getConstructor(String.class, Object.class);
            Method send = classLoader.loadClass("com.duowan.ark.ArkUtils")
                    .getMethod("send", Object.class);
            Set<String> pending = Collections.synchronizedSet(new HashSet<>());

            // realClick runs only after Huya accepts the original server click check.
            trackedHook(click).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                Object params = chain.getArg(0);
                String taskId = readAdId(params, "adTaskId");
                String uniqId = readAdId(params, "adTaskUniqId");
                int duration;
                String extras;
                try {
                    Object webView = getWebView.invoke(chain.getThisObject());
                    String url = webViewUrls.get(webView);
                    if (url == null && webView != null) {
                        try {
                            url = (String) webView.getClass().getMethod("getUrl").invoke(webView);
                        } catch (Throwable ignored) {
                            // WebView.getUrl() must run on the main thread. The cached URL
                            // above is the normal path; this fallback keeps older hosts working.
                        }
                    }
                    duration = (Integer) parseInt.invoke(null, params, "adTaskDuration", 0);
                    logInfo("task-center ad click url=" + url + " task=" + taskId
                            + " uniq=" + uniqId + " duration=" + duration
                            + " native=" + parseInt.invoke(null, params, "adTaskCalcUseNative", 0)
                            + " click=" + parseInt.invoke(null, params, "adTaskRewardClickCheck", 0)
                            + " req=" + parseInt.invoke(null, params, "adTaskRewardReqType", 0)
                            + " notify=" + parseInt.invoke(null, params, "adTaskRewardedNotify", 0));
                    if (!isEnabled(GlassSettings.KEY_REWARDS)
                            || url == null || !TASK_CENTER_URL.equals(url.split("[?#]", 2)[0])
                            || !Boolean.TRUE.equals(parseBoolean.invoke(
                                    null, params, "adTaskCalcUseNative", false))
                            || (Integer) parseInt.invoke(null, params, "adTaskRewardClickCheck", 0) != 1
                            || (Integer) parseInt.invoke(null, params, "adTaskRewardReqType", 0) != 2
                            || (Integer) parseInt.invoke(null, params, "adTaskRewardedNotify", 0) != 2
                            || taskId == null || taskId.isEmpty()
                            || uniqId == null || uniqId.isEmpty() || duration <= 0) {
                        return chain.proceed();
                    }
                    extras = (String) toJson.invoke(gson, chain.getArg(3));
                } catch (Throwable failure) {
                    logFailure(failure);
                    return chain.proceed();
                }
                callSuccess(chain.getArg(5));
                if (!pending.add(taskId)) return null;
                AtomicBoolean done = new AtomicBoolean();
                try {
                    Object listener = Proxy.newProxyInstance(classLoader,
                            new Class<?>[]{listenerType}, (proxy, method, args) -> {
                        switch (method.getName()) {
                            case "equals": return proxy == args[0];
                            case "hashCode": return System.identityHashCode(proxy);
                            case "toString": return "HuyaPlusTaskRewardListener";
                            case "onError":
                                if (done.compareAndSet(false, true)) {
                                    pending.remove(taskId);
                                    logInfo("task-center reward request failed");
                                }
                                return null;
                            case "onRewarded":
                                if (!done.compareAndSet(false, true)) return null;
                                if (!Boolean.TRUE.equals(args[0])) {
                                    pending.remove(taskId);
                                    logInfo("task-center reward rejected");
                                    return null;
                                }
                                // The receipt is the second argument; the third is only toast text.
                                getMainHandler().post(() -> {
                                    try {
                                        Map<String, Object> data = new HashMap<>();
                                        data.put("duration", duration);
                                        data.put("uniqId", uniqId);
                                        data.put("ext", toJson.invoke(gson, args[1]));
                                        send.invoke(null, event.newInstance("HYAdTaskDurationExceed", data));
                                        Map<String, Object> end = new HashMap<>();
                                        end.put("duration", duration);
                                        end.put("uniqId", uniqId);
                                        send.invoke(null, event.newInstance("HYAdTaskEnd", end));
                                        logInfo("task-center reward confirmed by server");
                                    } catch (Throwable failure) {
                                        logFailure(failure);
                                    } finally {
                                        pending.remove(taskId);
                                    }
                                });
                                return null;
                            default: return null;
                        }
                    });
                    award.invoke(manager, taskId, null, duration, extras, chain.getArg(4), listener);
                    logInfo("submitted task-center timed reward");
                } catch (Throwable failure) {
                    done.set(true);
                    pending.remove(taskId);
                    logFailure(failure);
                }
                return null;
            });
            logInfo("hooked task-center timed rewards after click validation");
            Method clickAd = findMethod(type, "clickAd", 2);
            if (clickAd != null) {
                trackedHook(clickAd).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                    Object params = chain.getArg(0);
                    logInfo("HYWebAd.clickAd task=" + readAdId(params, "adTaskId")
                            + " uniq=" + readAdId(params, "adTaskUniqId")
                            + " duration=" + parseInt.invoke(null, params, "adTaskDuration", 0)
                            + " click=" + parseInt.invoke(null, params, "adTaskRewardClickCheck", 0)
                            + " req=" + parseInt.invoke(null, params, "adTaskRewardReqType", 0)
                            + " notify=" + parseInt.invoke(null, params, "adTaskRewardedNotify", 0));
                    return chain.proceed();
                });
                logInfo("hooked HYWebAd.clickAd/2");
            }
        } catch (Throwable failure) {
            logFailure(failure);
        }
    }

    private void hookAmsReward(ClassLoader classLoader) {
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
            logFailure(new ClassNotFoundException(AMS_HELPER_CLASS));
            return;
        }
        try {
            Class<?> type = helper;
            Method request = findMethod(type, "onCallAmsRewardAd", 6);
            if (request == null) {
                Log.w(TAG, "onCallAmsRewardAd not found");
                return;
            }

            trackedHook(request).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                Object[] args = chain.getArgs().toArray();
                if (args.length < 6 || args[4] == null) {
                    return chain.proceed();
                }

                Object listener = args[4];
                int requestId = AMS_REQUESTS.incrementAndGet();
                logInfo("intercepted AMS reward request #" + requestId);
                Log.i(TAG, "AMS request #" + requestId + " " + summarizeAmsArgs(args));
                finishAmsReward(listener, requestId);
                Log.i(TAG, "skipped AMS rewarded video on user click #" + requestId);
                return null;
            });
            logInfo("hooked " + type.getName() + ".onCallAmsRewardAd/6");
        } catch (Throwable throwable) {
            Log.w(TAG, "AMS init failed", throwable);
            logFailure(throwable);
        }
    }

    private void hookSplash(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass(AD_SPLASH_FRAGMENT_CLASS);
            Method visible = findMethod(type, "onVisibleToUser", 0);
            if (visible == null) {
                Log.w(TAG, "AdSplashFragment.onVisibleToUser not found");
                return;
            }

            trackedHook(visible).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                Object result = chain.proceed();
                Object fragment = chain.getThisObject();
                if (fragment == null) {
                    return result;
                }
                try {
                    Method dismiss = fragment.getClass().getMethod(
                            "dismissWhenError", String.class);
                    dismiss.invoke(fragment, "module_skip_splash");
                    Log.i(TAG, "skipped splash ad");
                } catch (Throwable throwable) {
                    Log.w(TAG, "splash dismiss failed", throwable);
                }
                return result;
            });
            Log.i(TAG, "hooked " + AD_SPLASH_FRAGMENT_CLASS + ".onVisibleToUser/0");
        } catch (Throwable throwable) {
            Log.w(TAG, "splash init failed", throwable);
            logFailure(throwable);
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

        getMainHandler().postDelayed(() -> {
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

    private Method findMethod(Class<?> type, String name, int parameterCount) {
        for (Method method : type.getDeclaredMethods()) {
            if (name.equals(method.getName())
                    && method.getParameterCount() == parameterCount) {
                return method;
            }
        }
        if (hookRegistration.get() != null) {
            logFailure(new NoSuchMethodException(type.getName() + "." + name + "/" + parameterCount));
        }
        return null;
    }

    private static String readAdId(Object params, String key) {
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

    private static void callSuccess(Object callback) {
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
        value.append("ad=").append(field(args[1], "id"));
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

    private static Object field(Object target, String name) {
        if (target == null) {
            return null;
        }
        Class<?> type = target.getClass();
        while (type != null) {
            try {
                Field field = type.getDeclaredField(name);
                field.setAccessible(true);
                return field.get(target);
            } catch (Throwable ignored) {
                type = type.getSuperclass();
            }
        }
        return null;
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

    private void logInfo(String message) {
        log(Log.INFO, TAG, message);
    }

    private void logFailure(Throwable throwable) {
        HookRegistration registration = hookRegistration.get();
        if (registration != null) {
            registration.failed++;
            registration.reason = throwable.getClass().getSimpleName() + ": " + throwable.getMessage();
        }
        log(Log.ERROR, TAG, "hook failure", throwable);
    }

    private static synchronized Handler getMainHandler() {
        if (mainHandler == null) {
            mainHandler = new Handler(Looper.getMainLooper());
        }
        return mainHandler;
    }
}
