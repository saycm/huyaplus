package io.github.saycm.huyaplus;

final class TaskFeatureInstaller {
    private final FeatureContext context;

    TaskFeatureInstaller(FeatureContext context) {
        this.context = context;
    }

    void installRewardFeatures(ClassLoader loader, boolean ads, boolean rewards) {
        HuyaCompatEntry owner = context.owner;
        owner.registerFeature("miniapp_ads", ads || rewards,
                () -> context.rewardHooks.hookMiniappAds(loader, ads, rewards));
        owner.registerFeature(GlassSettings.KEY_REWARDS, rewards, () -> {
            context.rewardHooks.hookAmsReward(loader);
            context.taskCenterHooks.hookTaskCenterRewards(loader);
        });
    }

    void installPromotions(ClassLoader loader) {
        context.owner.registerFeature("task_center_promotions", true,
                () -> context.taskCenterHooks.hookTaskCenterPromotions(loader));
    }

    void finish() {
        HookStatus.record("daily_automation", HookStatus.WAITING,
                "等待虎牙主界面恢复后创建每日任务调度");
    }
}
