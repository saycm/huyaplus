package io.github.saycm.huyaplus;

import android.app.Activity;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Set;

/** Observes and advances only the owned native video page on its private display. */
final class NativeVideoPlayback {
    private static final String ACTIVITY = "com.duowan.kiwi.immersepage.impl.ImmersePageActivity";
    private static final String FRAGMENT = "com.duowan.kiwi.immersepage.impl.ImmersePageFragment";
    private final Activity activity;
    private final int displayId;

    static final class Sample {
        final long videoId;
        final String roundKey;
        final int remaining, finished;
        Sample(long videoId, String roundKey, int remaining, int finished) {
            this.videoId = videoId; this.roundKey = roundKey;
            this.remaining = remaining; this.finished = finished;
        }
    }

    NativeVideoPlayback(Activity activity, int expectedDisplayId) {
        this.activity = activity;
        this.displayId = expectedDisplayId;
        validate();
    }

    Sample read() {
        try {
            Object fragment = fragment();
            Object video = call(fragment, "getCurrentVideoId");
            if (!integer(video) || ((Number) video).longValue() < 0) throw invalid();
            ClassLoader loader = activity.getClass().getClassLoader();
            Class<?> api = loader.loadClass("com.duowan.kiwi.baseimmerse.api.IBaseImmerseComponent");
            Object component = HuyaComponents.get(loader, api);
            Object module = api.getMethod("getImmersePageTreasureBoxModule").invoke(component);
            Class<?> moduleApi = loader.loadClass("com.duowan.kiwi.baseimmerse.api.IImmersePageTreasureBoxModule");
            Object countdown = moduleApi.getMethod("getRewardVideoCountdown").invoke(module);
            Object round = call(countdown, "component1");
            int remaining = number(call(countdown, "component3"));
            int finished = number(call(countdown, "component4"));
            if (!(round instanceof String) || finished > 1) throw invalid();
            return new Sample(((Number) video).longValue(), (String) round, remaining, finished);
        } catch (ReflectiveOperationException | RuntimeException failure) {
            throw invalid();
        }
    }

    /** True means the native scroll was accepted; a later read must confirm a new video ID. */
    boolean next() {
        try {
            Object accepted = call(fragment(), "scrollToNext");
            if (!(accepted instanceof Boolean)) throw invalid();
            return (Boolean) accepted;
        } catch (ReflectiveOperationException | RuntimeException failure) {
            throw invalid();
        }
    }

    private Object fragment() throws ReflectiveOperationException {
        validate();
        List<Object> matches = new ArrayList<>();
        Set<Object> seen = Collections.newSetFromMap(new IdentityHashMap<Object, Boolean>());
        visit(call(activity, "getSupportFragmentManager"), 0, seen, matches);
        if (matches.size() != 1) throw invalid();
        return matches.get(0);
    }

    private static void visit(Object manager, int depth, Set<Object> seen, List<Object> matches)
            throws ReflectiveOperationException {
        if (depth > 8) throw invalid();
        Object entries = call(manager, "getFragments");
        if (!(entries instanceof List)) throw invalid();
        for (Object fragment : (List<?>) entries) {
            if (fragment == null) continue;
            if (!seen.add(fragment) || seen.size() > 64) throw invalid();
            if (FRAGMENT.equals(fragment.getClass().getName())) {
                Object visible = call(fragment, "isVisibleToUser");
                if (!(visible instanceof Boolean)) throw invalid();
                if ((Boolean) visible) matches.add(fragment);
            } else {
                visit(call(fragment, "getChildFragmentManager"), depth + 1, seen, matches);
            }
        }
    }

    private void validate() {
        if (activity == null || displayId <= 0 || !ACTIVITY.equals(activity.getClass().getName())
                || activity.getWindowManager().getDefaultDisplay().getDisplayId() != displayId) {
            throw invalid();
        }
    }

    private static Object call(Object target, String name) throws ReflectiveOperationException {
        if (target == null) throw invalid();
        Class<?> type = target.getClass();
        while (type != null) {
            try {
                Method method = type.getDeclaredMethod(name);
                method.setAccessible(true);
                return method.invoke(target);
            } catch (NoSuchMethodException missing) { type = type.getSuperclass(); }
        }
        throw new NoSuchMethodException(name);
    }

    private static boolean integer(Object value) {
        return value instanceof Byte || value instanceof Short || value instanceof Integer || value instanceof Long;
    }
    private static int number(Object value) {
        if (!integer(value) || ((Number) value).longValue() < 0
                || ((Number) value).longValue() > Integer.MAX_VALUE) throw invalid();
        return ((Number) value).intValue();
    }
    private static IllegalStateException invalid() {
        return new IllegalStateException("Native video playback interface unavailable");
    }
}
