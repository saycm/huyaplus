package io.github.saycm.huyaplus;

final class ContentFeatureInstaller {
    private final FeatureContext context;

    ContentFeatureInstaller(FeatureContext context) {
        this.context = context;
    }

    void install(ClassLoader loader) {
        HuyaCompatEntry owner = context.owner;
        boolean ads = owner.isEnabled(GlassSettings.KEY_ADS);
        boolean liveCards = owner.isEnabled(GlassSettings.KEY_LIVE_CARDS);
        boolean liveCart = owner.isEnabled(GlassSettings.KEY_LIVE_CART);
        boolean liveLandscapeMark = owner.isEnabled(GlassSettings.KEY_LIVE_LANDSCAPE_MARK);
        boolean liveLandscapeSidebar = owner.isEnabled(GlassSettings.KEY_LIVE_LANDSCAPE_SIDEBAR);
        boolean liveRedPacket = owner.isEnabled(GlassSettings.KEY_LIVE_RED_PACKET);
        boolean hideWeekStarEntries = owner.isEnabled(GlassSettings.KEY_LIVE_WEEK_STAR);
        boolean rewards = owner.isEnabled(GlassSettings.KEY_REWARDS);
        boolean vipAds = owner.isEnabled(GlassSettings.KEY_VIP_ADS);
        boolean vip4k = owner.isEnabled(GlassSettings.KEY_VIP_4K);

        context.taskFeatures.installRewardFeatures(loader, ads, rewards);
        owner.registerFeature(GlassSettings.KEY_ADS, ads, () -> {
            context.displayAdHooks.hookStartupGuide(loader);
            context.displayAdHooks.hookDisplayAds(loader);
            context.displayAdHooks.hookImmerseFeedAds(loader);
            owner.tryCapability(() -> context.displayAdHooks.hookOfflineRoomAd(loader));
            context.displayAdHooks.hookListAds(loader);
            owner.tryCapability(() -> context.displayAdHooks.hookSplash(loader));
        });
        owner.registerFeature(GlassSettings.KEY_RECOMMEND_VIDEO,
                owner.isEnabled(GlassSettings.KEY_RECOMMEND_VIDEO),
                () -> context.homeHooks.hookRecommendVideos(loader));
        owner.registerFeature("category_banners", true,
                () -> context.displayAdHooks.hookCategoryBannerAds(loader));
        context.taskFeatures.installPromotions(loader);
        owner.registerFeature("live_room_cards", liveCards || liveCart || liveLandscapeSidebar,
                () -> context.liveRoomHooks.hookLiveRoomCards(
                        loader, liveCards, liveCart, liveLandscapeSidebar));
        owner.registerFeature(GlassSettings.KEY_LIVE_LANDSCAPE_MARK, liveLandscapeMark,
                () -> context.liveRoomHooks.hookLandscapeHighlightMark(loader));
        owner.registerFeature(GlassSettings.KEY_LIVE_LANDSCAPE_SIDEBAR, liveLandscapeSidebar, () -> {
            context.liveRoomHooks.hookLandscapeRewardShortcuts(loader);
            context.liveRoomHooks.hookLandscapeRightSidebar(loader);
        });
        owner.registerFeature(GlassSettings.KEY_LIVE_RED_PACKET, liveRedPacket,
                () -> context.liveRoomHooks.hookLiveRedPacket(loader));
        owner.registerFeature(GlassSettings.KEY_LIVE_WEEK_STAR, hideWeekStarEntries,
                () -> context.liveRoomHooks.hookWeekStarBanner(loader));
        owner.registerFeature(GlassSettings.KEY_LIVE_AD_BANNER,
                owner.isEnabled(GlassSettings.KEY_LIVE_AD_BANNER),
                () -> context.liveRoomHooks.hookNativeLiveAdBanner(loader));
        owner.registerFeature(GlassSettings.KEY_LIVE_AD_FLOAT,
                owner.isEnabled(GlassSettings.KEY_LIVE_AD_FLOAT),
                () -> context.liveRoomHooks.hookNativeLiveAdFloat(loader));
        owner.registerFeature(GlassSettings.KEY_VIP_ADS, vipAds,
                () -> context.displayAdHooks.hookVipAdFilter(loader));
        owner.registerFeature(GlassSettings.KEY_VIP_4K, vip4k,
                () -> context.displayAdHooks.hookVip4KPlayback(loader));
        context.taskFeatures.finish();
    }
}
