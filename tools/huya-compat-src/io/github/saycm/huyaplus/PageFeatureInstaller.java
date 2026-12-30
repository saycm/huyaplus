package io.github.saycm.huyaplus;

final class PageFeatureInstaller {
    private final FeatureContext context;

    PageFeatureInstaller(FeatureContext context) {
        this.context = context;
    }

    void install(ClassLoader loader) {
        HuyaCompatEntry owner = context.owner;
        owner.registerFeature("mine", true, () -> context.mineHooks.hookMinePage(loader));
        owner.registerFeature("navigation", true, () -> {
            context.homeHooks.hookNavigationVisibility(loader);
            context.homeHooks.hookHomeHotTab(loader);
            context.homeHooks.hookHomeGameEntry(loader);
            context.homeHooks.hookFollowRelatedVideos(loader);
            context.homeHooks.hookHomeFeedFilters(loader);
            context.homeHooks.hookFollowRecommendationRows(loader);
        });
        owner.registerFeature("mall_ai_float", true,
                () -> context.homeHooks.hookMallAiFloat(loader));
        owner.registerFeature("live_menu", true,
                () -> context.liveMenuHooks.hookLiveMenu(loader));
        owner.registerFeature("gift_panel", true,
                () -> context.giftPanelHooks.install(loader));
        owner.registerFeature("app_updates", true,
                () -> context.appUpdateHooks.install(loader));
    }
}
