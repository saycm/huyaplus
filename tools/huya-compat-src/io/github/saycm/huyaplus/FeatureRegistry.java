package io.github.saycm.huyaplus;

final class FeatureRegistry {
    private final FeatureContext context;
    private final CoreFeatureInstaller core;
    private final PageFeatureInstaller pages;
    private final ContentFeatureInstaller content;

    FeatureRegistry(FeatureContext context) {
        this.context = context;
        core = new CoreFeatureInstaller(context);
        pages = new PageFeatureInstaller(context);
        content = new ContentFeatureInstaller(context);
    }

    void initializeInterfaceHooks(ClassLoader loader) {
        HuyaCompatEntry owner = context.owner;
        owner.registerFeature("quality", true, () -> context.qualityHooks.hookDefaultQuality(loader));
        owner.registerFeature("mine", true, () -> context.mineHooks.hookMinePage(loader));
        owner.registerFeature("gift_panel", true, () -> context.giftPanelHooks.install(loader));
        owner.registerFeature("app_updates", true, () -> context.appUpdateHooks.install(loader));
        HookStatus.record("activation", HookStatus.PARTIAL,
                "虎牙13.6.11已接入清晰度、我的页面、礼物设置及更新提示；其余接口尚未验证");
    }

    void initializeHooks(ClassLoader loader) {
        core.install(loader);
        pages.install(loader);
        content.install(loader);
    }
}
