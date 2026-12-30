package io.github.saycm.huyaplus;

/** Shared dependencies for feature modules. The entry point owns the context lifetime. */
final class FeatureContext {
    final HuyaCompatEntry owner;
    final ViewVisibility visibility = new ViewVisibility();
    final HomeHooks homeHooks;
    final MineHooks mineHooks;
    final LiveMenuHooks liveMenuHooks;
    final QualityHooks qualityHooks;
    final LiveRoomHooks liveRoomHooks;
    final DisplayAdHooks displayAdHooks;
    final TaskCenterHooks taskCenterHooks;
    final RewardHooks rewardHooks;
    final GiftPanelHooks giftPanelHooks;
    final AppUpdateHooks appUpdateHooks;
    final TaskFeatureInstaller taskFeatures;

    FeatureContext(HuyaCompatEntry owner) {
        this.owner = owner;
        homeHooks = new HomeHooks(owner, visibility);
        mineHooks = new MineHooks(owner, visibility);
        liveMenuHooks = new LiveMenuHooks(owner, visibility);
        qualityHooks = new QualityHooks(owner);
        liveRoomHooks = new LiveRoomHooks(owner);
        displayAdHooks = new DisplayAdHooks(owner);
        taskCenterHooks = new TaskCenterHooks(owner);
        rewardHooks = new RewardHooks(owner);
        giftPanelHooks = new GiftPanelHooks(owner);
        appUpdateHooks = new AppUpdateHooks(owner);
        taskFeatures = new TaskFeatureInstaller(this);
    }
}

/** Installs host hooks in a stable order without making the Xposed entry point a feature catalog. */
