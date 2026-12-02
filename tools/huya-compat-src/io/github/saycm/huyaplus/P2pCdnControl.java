package io.github.saycm.huyaplus;

import android.os.Handler;
import android.util.Log;
import io.github.libxposed.api.XposedModule;
import java.lang.reflect.Constructor;
import java.lang.reflect.Executable;
import java.lang.reflect.Method;
import java.util.Collections;
import java.util.Set;
import java.util.WeakHashMap;
import java.util.function.Function;

final class P2pCdnControl {
    private static final String TAG = "HuyaP2PControl";
    private static final Set<Object> hosts = Collections.newSetFromMap(new WeakHashMap<>());
    private static final ThreadLocal<Boolean> applyingFile = ThreadLocal.withInitial(() -> false);
    private static Method fileUpload;
    private static volatile Boolean requestedFileUpload;

    static void install(Function<Executable, XposedModule.HookBuilder> hooks, ClassLoader loader) {
        try { installHooks(hooks, loader); }
        catch (ReflectiveOperationException failure) { throw new IllegalStateException("P2P control interface mismatch", failure); }
    }

    private static void installHooks(Function<Executable, XposedModule.HookBuilder> hooks, ClassLoader loader) throws ReflectiveOperationException {
        Class<?> media = loader.loadClass("com.huya.sdk.live.HYMedia");
        hooks.apply(media.getDeclaredMethod("getConfigP2pSupportType",
                boolean.class, boolean.class, boolean.class, long.class)).intercept(chain ->
                NativeP2pGuard.isBlocked() ? 0L : chain.proceed());

        Class<?> player = loader.loadClass("com.huya.sdk.newapi.internal.HYLivePlayerImp");
        Method generate = player.getDeclaredMethod("generateStreamType");
        generate.setAccessible(true);
        hooks.apply(generate).intercept(chain -> {
            P2pCdnPolicy.bind(chain.getThisObject());
            return chain.proceed();
        });
        Class<?> streamConfig = loader.loadClass("com.huya.sdk.newapi.HYPlayer.HYLiveStreamConfig");
        hooks.apply(streamConfig.getDeclaredMethod("isForceFlv")).intercept(chain -> {
            boolean original = (Boolean) chain.proceed();
            return P2pCdnPolicy.forceFlv(chain.getThisObject(), original, NativeP2pGuard.isBlocked());
        });

        Class<?> owner = loader.loadClass("com.duowan.kiwi.player.MultiVideoPlayer");
        for (Constructor<?> constructor : owner.getDeclaredConstructors()) {
            hooks.apply(constructor).intercept(chain -> {
                Object result = chain.proceed();
                synchronized (hosts) { hosts.add(chain.getThisObject()); }
                return result;
            });
        }

        Class<?> download = loader.loadClass("com.huya.sdk.newapi.HYFileDownload");
        fileUpload = download.getDeclaredMethod("setFileDownloadEnableUpload", boolean.class);
        hooks.apply(fileUpload).intercept(chain -> {
            if (!applyingFile.get()) requestedFileUpload = (Boolean) chain.getArg(0);
            return NativeP2pGuard.isBlocked() ? chain.proceed(new Object[]{false}) : chain.proceed();
        });
        applyFilePolicy();
        Log.i(TAG, "CDN selection, player queue and resource upload hooks registered");
    }

    private static void applyFilePolicy() {
        Boolean enabled = NativeP2pGuard.isBlocked() ? Boolean.FALSE : requestedFileUpload;
        if (fileUpload == null || enabled == null) return;
        applyingFile.set(true);
        try { fileUpload.invoke(null, enabled); }
        catch (ReflectiveOperationException | RuntimeException failure) {
            Log.w(TAG, "resource upload policy unavailable", failure);
        } finally { applyingFile.remove(); }
    }

    static void changed() {
        applyFilePolicy();
        Object[] owners;
        synchronized (hosts) { owners = hosts.toArray(); }
        for (Object owner : owners) {
            try {
                Handler handler = (Handler) P2pPlayback.field(owner, "mHandler");
                if (handler == null) continue;
                handler.post(() -> {
                    try {
                        if (P2pPlayback.refresh(owner)) {
                            Log.i(TAG, "live player rebuilding blocked=" + NativeP2pGuard.isBlocked());
                        }
                    } catch (ReflectiveOperationException | RuntimeException failure) {
                        Log.w(TAG, "live player rebuild unavailable", failure);
                    }
                });
            } catch (ReflectiveOperationException | RuntimeException failure) {
                Log.w(TAG, "player queue unavailable", failure);
            }
        }
    }
}
