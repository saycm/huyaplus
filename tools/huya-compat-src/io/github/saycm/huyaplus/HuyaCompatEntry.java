package io.github.saycm.huyaplus;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;

import java.lang.reflect.Field;
import java.lang.reflect.Method;

import io.github.libxposed.api.XposedModule;

public final class HuyaCompatEntry extends XposedModule {
    static final String TAG = "FuckAD";
    private static final String TARGET_PACKAGE = HuyaVersion.PACKAGE_NAME;
    private static Handler mainHandler;
    private final ViewVisibility visibility = new ViewVisibility();
    private final HomeHooks homeHooks = new HomeHooks(this, visibility);
    private final MineHooks mineHooks = new MineHooks(this, visibility);
    private final LiveMenuHooks liveMenuHooks = new LiveMenuHooks(this, visibility);
    private final QualityHooks qualityHooks = new QualityHooks(this);
    private final LiveRoomHooks liveRoomHooks = new LiveRoomHooks(this);
    private final DisplayAdHooks displayAdHooks = new DisplayAdHooks(this);
    private final TaskCenterHooks taskCenterHooks = new TaskCenterHooks(this);
    private final RewardHooks rewardHooks = new RewardHooks(this);
    private final GiftPanelHooks giftPanelHooks = new GiftPanelHooks(this);
    private final AppUpdateHooks appUpdateHooks = new AppUpdateHooks(this);
    private boolean hooksInitialized;
    private boolean interfaceOnly;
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
                    boolean authorized = HuyaVersion.supports(version) && hasRiskConsent(context) && isRootAuthorized();
                    if (authorized && !HuyaVersion.interfaceOnly(version)) NativeP2pGuard.start(prefs);
                    if (HuyaVersion.interfaceOnly(version)) return result;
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
                    logInfo("installed Huya version=" + version);
                    if (!HuyaVersion.supports(version)) {
                        HookStatus.record("activation", HookStatus.FAILED, "虎牙版本未匹配：" + version);
                        logInfo("unsupported Huya version; requires " + HuyaVersion.SUPPORTED);
                    } else if (!hasRiskConsent((Activity) activity)) {
                        HookStatus.record("activation", HookStatus.DISABLED, "请先打开模块并确认本版本风险提示，再重新启动虎牙");
                        logInfo("current module version has not been confirmed; features disabled");
                    } else if (isRootAuthorized()) {
                        logInfo("module Root verified");
                        HuyaWupTypes.configure(((Activity) activity).getPackageCodePath());
                        giftPanelHooks.setContext((Activity) activity);
                        interfaceOnly = HuyaVersion.interfaceOnly(version);
                        if (interfaceOnly) initializeInterfaceHooks(activity.getClass().getClassLoader());
                        else initializeHooks(activity.getClass().getClassLoader());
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
                        && (VideoCoinAutomation.isSecondaryVideo((Activity) chain.getThisObject())
                            || FreeGiftBackgroundTask.isSecondaryTask((Activity) chain.getThisObject()))) return result;
                HookStatus.retryPending();
                if (hooksInitialized && chain.getThisObject() instanceof Activity) {
                    NativeP2pGuard.onResume((Activity) chain.getThisObject());
                }
                if (hooksInitialized && !interfaceOnly && TARGET_PACKAGE.equals(android.app.Application.getProcessName())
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
                        && (VideoCoinAutomation.isSecondaryVideo((Activity) chain.getThisObject())
                            || FreeGiftBackgroundTask.isSecondaryTask((Activity) chain.getThisObject()))) return result;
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

    private boolean hasRiskConsent(Context context) {
        try {
            android.content.pm.PackageInfo module = context.getPackageManager().getPackageArchiveInfo(
                    getModuleApplicationInfo().sourceDir, 0);
            return module != null && RiskConsent.accepted(getRemotePreferences(RiskConsent.PREFS), module.getLongVersionCode());
        } catch (RuntimeException | LinkageError failure) {
            logInfo("current module risk confirmation unavailable; features disabled");
            return false;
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

    private synchronized void initializeInterfaceHooks(ClassLoader loader) {
        if (hooksInitialized || loader == null) return;
        hooksInitialized = true;
        registerFeature("quality", true, () -> qualityHooks.hookDefaultQuality(loader));
        registerFeature("mine", true, () -> mineHooks.hookMinePage(loader));
        registerFeature("gift_panel", true, () -> giftPanelHooks.install(loader));
        registerFeature("app_updates", true, () -> appUpdateHooks.install(loader));
        HookStatus.record("activation", HookStatus.PARTIAL, "虎牙13.6.11已接入清晰度、我的页面、礼物设置及更新提示；其余接口尚未验证");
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
        registerFeature("quality", true, () -> qualityHooks.hookDefaultQuality(classLoader));
        registerFeature("background_video_media", true,
                () -> BackgroundVideoPolicy.install(this::trackedHook, classLoader));
        registerFeature("p2p_control", true, () -> P2pCdnControl.install(this::trackedHook, classLoader));
        backgroundGamesEnabledAtStart = isEnabled(GlassSettings.KEY_BACKGROUND_GAMES)
                || isEnabled(GlassSettings.KEY_DAILY_GAMES);
        registerFeature(GlassSettings.KEY_BACKGROUND_GAMES, backgroundGamesEnabledAtStart,
                () -> BackgroundGameDisplay.install(this::trackedHook, prefs));
        registerFeature("mine", true, () -> mineHooks.hookMinePage(classLoader));
        registerFeature("navigation", true, () -> {
            homeHooks.hookNavigationVisibility(classLoader);
            homeHooks.hookHomeHotTab(classLoader);
            homeHooks.hookHomeGameEntry(classLoader);
            homeHooks.hookFollowRelatedVideos(classLoader);
            homeHooks.hookHomeFeedFilters(classLoader);
            homeHooks.hookFollowRecommendationRows(classLoader);
        });
        registerFeature("mall_ai_float", true, () -> homeHooks.hookMallAiFloat(classLoader));
        registerFeature("live_menu", true, () -> liveMenuHooks.hookLiveMenu(classLoader));
        registerFeature("gift_panel", true, () -> giftPanelHooks.install(classLoader));
        registerFeature("app_updates", true, () -> appUpdateHooks.install(classLoader));
        boolean ads = isEnabled(GlassSettings.KEY_ADS);
        boolean liveCards = isEnabled(GlassSettings.KEY_LIVE_CARDS);
        boolean liveCart = isEnabled(GlassSettings.KEY_LIVE_CART);
        boolean liveLandscapeMark = isEnabled(GlassSettings.KEY_LIVE_LANDSCAPE_MARK);
        boolean liveLandscapeSidebar = isEnabled(GlassSettings.KEY_LIVE_LANDSCAPE_SIDEBAR);
        boolean liveRedPacket = isEnabled(GlassSettings.KEY_LIVE_RED_PACKET);
        boolean hideWeekStarEntries = isEnabled(GlassSettings.KEY_LIVE_WEEK_STAR);
        boolean rewards = isEnabled(GlassSettings.KEY_REWARDS);
        boolean vipAds = isEnabled(GlassSettings.KEY_VIP_ADS);
        boolean vip4k = isEnabled(GlassSettings.KEY_VIP_4K);
        registerFeature("miniapp_ads", ads || rewards, () -> rewardHooks.hookMiniappAds(classLoader, ads, rewards));
        registerFeature(GlassSettings.KEY_REWARDS, rewards, () -> {
            rewardHooks.hookAmsReward(classLoader);
            taskCenterHooks.hookTaskCenterRewards(classLoader);
        });
        registerFeature(GlassSettings.KEY_ADS, ads, () -> {
            displayAdHooks.hookStartupGuide(classLoader);
            displayAdHooks.hookDisplayAds(classLoader);
            displayAdHooks.hookImmerseFeedAds(classLoader);
            displayAdHooks.hookOfflineRoomAd(classLoader);
            displayAdHooks.hookListAds(classLoader);
            displayAdHooks.hookSplash(classLoader);
        });
        registerFeature(GlassSettings.KEY_RECOMMEND_VIDEO, isEnabled(GlassSettings.KEY_RECOMMEND_VIDEO),
                () -> homeHooks.hookRecommendVideos(classLoader));
        registerFeature("category_banners", true, () -> displayAdHooks.hookCategoryBannerAds(classLoader));
        registerFeature("task_center_promotions", true, () -> taskCenterHooks.hookTaskCenterPromotions(classLoader));
        registerFeature("live_room_cards", liveCards || liveCart || liveLandscapeSidebar,
                () -> liveRoomHooks.hookLiveRoomCards(classLoader, liveCards, liveCart, liveLandscapeSidebar));
        registerFeature(GlassSettings.KEY_LIVE_LANDSCAPE_MARK, liveLandscapeMark,
                () -> liveRoomHooks.hookLandscapeHighlightMark(classLoader));
        registerFeature(GlassSettings.KEY_LIVE_LANDSCAPE_SIDEBAR, liveLandscapeSidebar, () -> {
            liveRoomHooks.hookLandscapeRewardShortcuts(classLoader);
            liveRoomHooks.hookLandscapeRightSidebar(classLoader);
        });
        registerFeature(GlassSettings.KEY_LIVE_RED_PACKET, liveRedPacket, () -> liveRoomHooks.hookLiveRedPacket(classLoader));
        registerFeature(GlassSettings.KEY_LIVE_WEEK_STAR, hideWeekStarEntries, () -> liveRoomHooks.hookWeekStarBanner(classLoader));
        registerFeature(GlassSettings.KEY_LIVE_AD_BANNER, isEnabled(GlassSettings.KEY_LIVE_AD_BANNER),
                () -> liveRoomHooks.hookNativeLiveAdBanner(classLoader));
        registerFeature(GlassSettings.KEY_LIVE_AD_FLOAT, isEnabled(GlassSettings.KEY_LIVE_AD_FLOAT),
                () -> liveRoomHooks.hookNativeLiveAdFloat(classLoader));
        registerFeature(GlassSettings.KEY_VIP_ADS, vipAds, () -> displayAdHooks.hookVipAdFilter(classLoader));
        registerFeature(GlassSettings.KEY_VIP_4K, vip4k, () -> displayAdHooks.hookVip4KPlayback(classLoader));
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

    HookBuilder trackedHook(java.lang.reflect.Executable target) {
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

    static String text(Object value) {
        return value == null ? "" : value.toString();
    }

    SharedPreferences preferences() {
        return prefs;
    }

    boolean isEnabled(String key) {
        boolean defaultValue = GlassSettings.defaultEnabled(key);
        return prefs == null ? defaultValue : prefs.getBoolean(key, defaultValue);
    }

    Method findMethod(Class<?> type, String name, int parameterCount) {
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

    static Object field(Object target, String name) {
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

    void logInfo(String message) {
        log(Log.INFO, TAG, message);
    }

    void logFailure(Throwable throwable) {
        HookRegistration registration = hookRegistration.get();
        if (registration != null) {
            registration.failed++;
            registration.reason = throwable.getClass().getSimpleName() + ": " + throwable.getMessage();
        }
        log(Log.ERROR, TAG, "hook failure", throwable);
    }

    static synchronized Handler getMainHandler() {
        if (mainHandler == null) {
            mainHandler = new Handler(Looper.getMainLooper());
        }
        return mainHandler;
    }
}
