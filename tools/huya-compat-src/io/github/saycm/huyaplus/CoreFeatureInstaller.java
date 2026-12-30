package io.github.saycm.huyaplus;

final class CoreFeatureInstaller {
    private final FeatureContext context;

    CoreFeatureInstaller(FeatureContext context) {
        this.context = context;
    }

    void install(ClassLoader loader) {
        HuyaCompatEntry owner = context.owner;
        owner.logInfo("initializing with activity loader " + loader);
        NativeP2pGuard.start(owner.preferences());
        owner.registerFeature("background_media_audio", true,
                () -> BackgroundGameAudio.install(owner::trackedHook, owner.preferences()));
        owner.registerFeature("quality", true, () -> context.qualityHooks.hookDefaultQuality(loader));
        owner.registerFeature("background_display_layout", true,
                () -> BackgroundVideoPolicy.installDisplayIsolation(owner::trackedHook, loader));
        owner.registerFeature("background_video_media", true,
                () -> BackgroundVideoPolicy.install(owner::trackedHook, loader));
        owner.registerFeature("p2p_control", true,
                () -> P2pCdnControl.install(owner::trackedHook, loader));
    }
}
