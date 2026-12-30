package io.github.saycm.huyaplus;

import android.content.Context;
import android.content.SharedPreferences;
import android.view.View;
import android.view.ViewGroup;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.List;

final class GiftHeaderHooks {
    static final String MEDAL = GiftVisibility.PREFIX + "header/level";
    static final String[][] ENTRIES = {
        {"礼物", "gifts"}, {"年度", "annual"}, {"活动", "events"}, {"AI工坊", "ai"},
        {"互动", "interaction"}, {"粉丝团", "fans"}, {"特权", "privileges"}, {"包裹", "package"}
    };
    private final HuyaCompatEntry owner;
    private final ViewVisibility visibility = new ViewVisibility();
    private boolean reported;

    GiftHeaderHooks(HuyaCompatEntry owner) { this.owner = owner; }

    static String key(String title) {
        if ("背包".equals(title)) title = "包裹";
        for (String[] entry : ENTRIES) {
            if (entry[0].equals(title)) return GiftVisibility.PREFIX + "header/" + entry[1];
        }
        return null;
    }

    static boolean setting(String key) {
        if (MEDAL.equals(key)) return true;
        for (String[] entry : ENTRIES) if (key(entry[0]).equals(key)) return true;
        return false;
    }

    void install(ClassLoader loader) {
        try {
            Class<?> pager = loader.loadClass("com.duowan.kiwi.props.impl.view.PropsViewPager");
            owner.trackedHook(pager.getDeclaredMethod("updatePropTabs", List.class)).intercept(chain -> {
                Object result = chain.proceed();
                try {
                    Object layout = field(chain.getThisObject(), "mPropTabLayout");
                    if (layout instanceof ViewGroup && chain.getArg(0) instanceof List) {
                        applyTabs((ViewGroup) layout, (List<?>) chain.getArg(0));
                    }
                } catch (ReflectiveOperationException | RuntimeException failure) { owner.logFailure(failure); }
                return result;
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) { owner.logFailure(failure); }
        try {
            Class<?> container = loader.loadClass("com.duowan.kiwi.props.impl.view.PropertyContainerViewV2");
            Method medal;
            boolean renamed = false;
            try { medal = container.getDeclaredMethod("M"); }
            catch (NoSuchMethodException missing) {
                medal = container.getDeclaredMethod("F");
                renamed = true;
            }
            Method[] updates = {
                container.getDeclaredMethod("onViewCreated", Context.class),
                container.getDeclaredMethod("onFrameShow", loader.loadClass("com.duowan.kiwi.props.api.PropItemFrame$Style")),
                medal,
                container.getDeclaredMethod(renamed ? "A" : "H"),
                container.getDeclaredMethod("updateConsumptionMedal", loader.loadClass("com.duowan.HUYA.UserConsumeLevelInfo"))
            };
            for (Method update : updates) owner.trackedHook(update).intercept(chain -> {
                Object result = chain.proceed();
                try { applyContainer(chain.getThisObject()); }
                catch (ReflectiveOperationException | RuntimeException failure) { owner.logFailure(failure); }
                return result;
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) { owner.logFailure(failure); }
    }

    private boolean hidden(String key) {
        SharedPreferences prefs = owner.preferences();
        return key != null && prefs != null && prefs.getBoolean(GiftVisibility.ENABLED, true)
                && prefs.getBoolean(key, false);
    }

    private void applyTabs(ViewGroup layout, List<?> tabs) throws ReflectiveOperationException {
        if (layout.getChildCount() == 0 || !(layout.getChildAt(0) instanceof ViewGroup)) return;
        ViewGroup strip = (ViewGroup) layout.getChildAt(0);
        if (strip.getChildCount() != tabs.size()) return;
        boolean anyVisible = false;
        StringBuilder report = new StringBuilder();
        for (int i = 0; i < tabs.size(); i++) {
            Object title = field(tabs.get(i), "name");
            View entry = strip.getChildAt(i);
            visibility.setHidden(entry, hidden(title instanceof String ? key((String) title) : null));
            if (!reported) report.append(title).append('=').append(entry.getVisibility()).append(' ');
            if (entry.getVisibility() != View.GONE) anyVisible = true;
        }
        if (!reported && !tabs.isEmpty()) {
            owner.logInfo("gift header entries " + report + "levelHidden=" + hidden(MEDAL));
            reported = true;
        }
        visibility.setHidden(layout, !tabs.isEmpty() && !anyVisible);
    }

    private void applyContainer(Object container) throws ReflectiveOperationException {
        Object layout = field(container, "mTabView");
        Object tabs = field(container, "allTabs");
        if (layout instanceof ViewGroup && tabs instanceof List) applyTabs((ViewGroup) layout, (List<?>) tabs);
        View medal = (View) field(container, "mConsumptionMedalContainer");
        View overlay = (View) field(container, "mConsumptionMedalGradientOverlay");
        if (medal != null) visibility.setHidden(medal, hidden(MEDAL));
        if (overlay != null) visibility.setHidden(overlay, hidden(MEDAL));
        if (!(layout instanceof View) || medal == null) return;
        Object parent = ((View) layout).getParent();
        if (parent instanceof View && medal.getParent() == parent) {
            visibility.setHidden((View) parent, ((View) layout).getVisibility() == View.GONE
                    && medal.getVisibility() == View.GONE);
        }
    }

    private static Object field(Object target, String name) throws ReflectiveOperationException {
        if (target == null) return null;
        Class<?> type = target.getClass();
        while (type != null) {
            try {
                Field value = type.getDeclaredField(name);
                value.setAccessible(true);
                return value.get(target);
            } catch (NoSuchFieldException missing) { type = type.getSuperclass(); }
        }
        throw new NoSuchFieldException(name);
    }
}
