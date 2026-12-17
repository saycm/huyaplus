package io.github.saycm.huyaplus;

import android.app.Activity;
import android.os.Handler;
import android.util.Pair;
import android.widget.Toast;

import java.lang.ref.WeakReference;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

final class QualityHooks {
    private final HuyaCompatEntry owner;
    private final QualitySession qualitySession = new QualitySession();
    private Toast qualityNotice;

    QualityHooks(HuyaCompatEntry owner) {
        this.owner = owner;
    }

    void hookDefaultQuality(ClassLoader classLoader) {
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
                    owner.trackedHook(click).intercept(chain -> {
                        if (!isSelectedQualityRow(chain.getThisObject(), chain.getArg(0), infoType)) {
                            qualitySession.manualSelection();
                            owner.logInfo("manual quality selection; automatic selection cancelled");
                        }
                        return chain.proceed();
                    });
                } catch (ClassNotFoundException | NoSuchMethodException ignored) {
                    // A panel may be absent in a particular Huya version.
                }
            }

            Class<?> channelType = classLoader.loadClass(
                    "com.duowan.kiwi.liveroom.ChannelPage");
            owner.trackedHook(channelType.getDeclaredMethod("onCreate", android.os.Bundle.class))
                    .intercept(chain -> {
                        onQualityRoomEntered(chain.getThisObject(), classLoader);
                        return chain.proceed();
                    });
            owner.trackedHook(channelType.getDeclaredMethod("onNewIntent", android.content.Intent.class))
                    .intercept(chain -> {
                        onQualityRoomEntered(chain.getThisObject(), classLoader);
                        return chain.proceed();
                    });
            Class<?> lineDataType = classLoader.loadClass(
                    "com.duowan.kiwi.live.multiline.data.MultiLineData");
            Method setLineInfo = owner.findMethod(lineDataType, "setMultiLineInfo", 3);
            if (setLineInfo != null) {
                owner.trackedHook(setLineInfo).intercept(chain -> {
                    int token = qualitySession.current();
                    Object result = chain.proceed();
                    scheduleQualityApply(classLoader, token);
                    return result;
                });
            }
            owner.logInfo("hooked default live quality");
            hookSwipeRoomQuality(classLoader, channelType);
        } catch (Throwable throwable) {
            owner.logFailure(throwable);
        }
    }

    private static boolean isSelectedQualityRow(Object panel, Object rate, Class<?> infoType) {
        Object adapter = HuyaCompatEntry.field(panel, "mRateAdapter");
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
        owner.trackedHook(enter).intercept(chain -> {
            try {
                Object reference = HuyaCompatEntry.field(chain.getThisObject(), "fragment");
                Object fragment = reference instanceof WeakReference
                        ? ((WeakReference<?>) reference).get() : null;
                Object activity = fragment == null ? null
                        : fragment.getClass().getMethod("getActivity").invoke(fragment);
                Object uid = HuyaCompatEntry.field(chain.getArg(2), "lUid");
                if (channelType.isInstance(activity) && uid instanceof Number) {
                    int token = qualitySession.enterRoom(((Number) uid).longValue());
                    if (token != 0) {
                        scheduleRoomQualityNotice((Activity) activity, loader, token);
                        scheduleQualityApply(loader, token);
                        owner.logInfo("started quality session for selected live room");
                    }
                }
            } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
                owner.logFailure(failure);
            }
            return chain.proceed();
        });
        owner.logInfo("hooked swipe room quality");
    }

    private void scheduleQualityApply(ClassLoader classLoader, int token) {
        if (!qualitySession.queue(token)) return;
        HuyaCompatEntry.getMainHandler().postDelayed(() -> {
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
        HuyaCompatEntry.getMainHandler().postDelayed(() -> showRoomQuality(room, loader, token, 20), 2200L);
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
                owner.logFailure(failure);
                return;
            }
        }
        if (attemptsLeft > 1) {
            HuyaCompatEntry.getMainHandler().postDelayed(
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
            String label = HuyaCompatEntry.text(getDisplayName.invoke(item)).trim();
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
        int preferred = owner.preferences() == null ? LiveQuality.FOLLOW
                : owner.preferences().getInt(GlassSettings.KEY_LIVE_QUALITY, LiveQuality.FOLLOW);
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
            owner.logInfo("requested default quality line=" + lineIndex
                    + " selected=" + selected + " available=" + rates);
            return true;
        } catch (Throwable throwable) {
            owner.logFailure(throwable);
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
        Handler handler = HuyaCompatEntry.getMainHandler();
        AtomicBoolean done = new AtomicBoolean();
        Object[] listener = new Object[1];
        Runnable timeout = () -> {
            if (!done.compareAndSet(false, true)) return;
            removeQualityListener(remove, module, listener[0]);
            if (qualitySession.claim(token)) owner.logInfo("default quality result unavailable; leaving playback to Huya");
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
        catch (ReflectiveOperationException | RuntimeException failure) { owner.logFailure(failure); }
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
}
