package io.github.saycm.huyaplus;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.res.Configuration;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.util.Pair;
import android.util.TypedValue;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewParent;
import android.view.ViewTreeObserver;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import java.lang.ref.WeakReference;
import java.lang.reflect.Method;
import java.net.URI;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.WeakHashMap;
import java.util.concurrent.atomic.AtomicBoolean;

final class MineHooks {
    private static final String SETTINGS_ENTRY_TAG = "虎牙 Plus 设置";
    private final HuyaCompatEntry owner;
    private final ViewVisibility visibility;
    private final Set<View> observedMineRoots = Collections.newSetFromMap(new WeakHashMap<>());
    private volatile WeakReference<View> mineNavigationRoot = new WeakReference<>(null);
    private volatile WeakReference<Object> minePage = new WeakReference<>(null);
    private final Map<View, Map<String, Boolean>> mineSnapshots = new WeakHashMap<>();
    private final Map<Object, Object[]> mineV2Renders = new WeakHashMap<>();
    private final Map<android.content.res.Resources, Map<String, Integer>> mineResourceIds = new WeakHashMap<>();
    private Method mineV2Render;
    private final AtomicBoolean mineRefreshQueued = new AtomicBoolean();
    private final ThreadLocal<Activity> mineClickActivity = new ThreadLocal<>();
    private final SharedPreferences.OnSharedPreferenceChangeListener minePreferencesListener = (preferences, key) -> {
        if (key == null || key.startsWith("mine_hidden/") || key.startsWith("mine_card_hidden/")) requestMineRefresh();
    };

    MineHooks(HuyaCompatEntry owner, ViewVisibility visibility) {
        this.owner = owner;
        this.visibility = visibility;
    }

    void hookMinePage(ClassLoader loader) {
        boolean nativeV2 = hookMineV2(loader);
        hookMineEntry(loader);
        try {
            Class<?> creator = loader.loadClass("com.duowan.kiwi.my.utils.MyTabModuleViewCreator");
            Method render = creator.getDeclaredMethod("createByTemplateType", Context.class,
                    loader.loadClass("com.duowan.HUYA.MyTabModuleInfo"));
            owner.trackedHook(render).intercept(chain -> {
                Object module = chain.getArg(1);
                Object filtered = filterNativeMineModule(module);
                if (filtered == null) return new Pair<>(false, null);
                return filtered == module ? chain.proceed()
                        : chain.proceed(new Object[]{chain.getArg(0), filtered});
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
        }
        try {
            Class<?> page = loader.loadClass("com.duowan.kiwi.my.MyRecordNew");
            Method render = page.getDeclaredMethod("createLizardModuleView", Context.class,
                    loader.loadClass("com.duowan.HUYA.DynamicItem"));
            owner.trackedHook(render).intercept(chain -> {
                Object module = chain.getArg(1);
                if (module == null) return chain.proceed();
                Object filtered = filterLizardMineModule(module);
                if (filtered == null) return null;
                return filtered == module ? chain.proceed()
                        : chain.proceed(new Object[]{chain.getArg(0), filtered});
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            if (nativeV2 && failure instanceof NoSuchMethodException) return;
            owner.logFailure(failure);
        }
    }

    private boolean hookMineV2(ClassLoader loader) {
        Class<?> content;
        try { content = loader.loadClass("com.duowan.kiwi.my.mypage.MyPageNewContentView"); }
        catch (ClassNotFoundException legacyPage) { return false; }
        try {
            mineV2Render = content.getDeclaredMethod("render", List.class,
                    loader.loadClass("com.duowan.HUYA.MyTabV2TaskCenter"));
            if (mineV2Render.getReturnType() != void.class)
                throw new NoSuchMethodException("Mine V2 render");
            owner.trackedHook(mineV2Render).intercept(chain -> {
                Object original = chain.getArg(0);
                Object task = chain.getArg(1);
                mineV2Renders.put(chain.getThisObject(), new Object[]{original, task});
                Object filtered = original instanceof List ? filterMineV2Modules((List<?>) original) : original;
                Object result = filtered == original ? chain.proceed()
                        : chain.proceed(new Object[]{filtered, task});
                Object container = HuyaCompatEntry.field(chain.getThisObject(), "mModuleContainer");
                if (container instanceof LinearLayout) {
                    LinearLayout list = (LinearLayout) container;
                    if (list.getContext() instanceof Activity) list.post(() -> {
                        if (list.isAttachedToWindow()) addMineEntry(list, 0, (Activity) list.getContext());
                    });
                }
                return result;
            });
            return true;
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
            return false;
        }
    }

    private List<?> filterMineV2Modules(List<?> modules) {
        if (owner.preferences() == null) return modules;
        ArrayList<Object> kept = new ArrayList<>(modules.size());
        for (Object module : modules) {
            Object kind = HuyaCompatEntry.field(module, "iModuleType");
            int type = kind instanceof Number ? ((Number) kind).intValue() : -1;
            GlassSettings.MineCard card = type == 3 ? GlassSettings.MineCard.TASK_CENTER
                    : type == 4 ? GlassSettings.MineCard.WALLET
                    : type == 6 ? GlassSettings.MineCard.GAMES : null;
            if (card != null && owner.preferences().getBoolean(card.key, false)) continue;
            Object rows = HuyaCompatEntry.field(module, "vEntrances");
            if ((type == 2 || type == 5 || type == 7) && rows instanceof List) {
                ArrayList<Object> entries = new ArrayList<>();
                for (Object row : (List<?>) rows) {
                    String title = HuyaCompatEntry.text(HuyaCompatEntry.field(row, "sName")).trim();
                    boolean hide = false;
                    for (GlassSettings.MineEntry entry : GlassSettings.MineEntry.values()) {
                        if (entry.title.equals(title) && owner.preferences().getBoolean(entry.key, false)) {
                            hide = true;
                            break;
                        }
                    }
                    if (!hide) entries.add(row);
                }
                if (entries.size() != ((List<?>) rows).size()) {
                    if (entries.isEmpty()) continue;
                    try {
                        Object copy = copyMineModel(module);
                        module.getClass().getField("vEntrances").set(copy, entries);
                        kept.add(copy);
                        continue;
                    } catch (ReflectiveOperationException | RuntimeException failure) {
                        owner.logFailure(failure);
                    }
                }
            }
            kept.add(module);
        }
        return kept.equals(modules) ? modules : kept;
    }

    private void hookMineEntry(ClassLoader loader) {
        hookMineNavigation();
        if (owner.preferences() != null) {
            try {
                SharedPreferences preferences = owner.preferences();
                preferences.registerOnSharedPreferenceChangeListener(minePreferencesListener);
                owner.onFeatureCleanup(() -> preferences.unregisterOnSharedPreferenceChangeListener(minePreferencesListener));
            } catch (RuntimeException | LinkageError failure) {
                owner.logFailure(failure);
            }
        }
        for (String callback : new String[]{"onViewCreated", "onResume", "onVisibleToUser", "refreshModuleList"}) {
            try {
                Class<?> page = loader.loadClass("com.duowan.kiwi.my.MyRecordNew");
                Method method = "onViewCreated".equals(callback)
                        ? page.getDeclaredMethod(callback, View.class, Bundle.class)
                        : page.getDeclaredMethod(callback);
                owner.trackedHook(method).intercept(chain -> {
                    Map<String, Boolean> rendered = "refreshModuleList".equals(callback) ? mineSnapshot() : null;
                    Object result = chain.proceed();
                    try {
                        Object hostPage = chain.getThisObject();
                        View root = "onViewCreated".equals(callback) ? (View) chain.getArg(0)
                                : (View) page.getMethod("getView").invoke(chain.getThisObject());
                        java.util.function.Consumer<Runnable> cleanup = owner.featureCleanup();
                        if (root != null) root.post(() -> {
                            if (!root.isAttachedToWindow()) return;
                            try {
                                if (!"refreshModuleList".equals(callback) && root.isShown()) {
                                    mineNavigationRoot = new WeakReference<>(root);
                                    minePage = new WeakReference<>(hostPage);
                                }
                                if (observedMineRoots.add(root)) {
                                    MineObserver observer = new MineObserver(root);
                                    observer.onViewAttachedToWindow(root);
                                    root.addOnAttachStateChangeListener(observer);
                                    cleanup.accept(() -> HuyaCompatEntry.getMainHandler().post(observer::close));
                                }
                                updateMinePage(hostPage, root, rendered);
                            } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
                                owner.logFailure(failure);
                            }
                        });
                    } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
                        owner.logFailure(failure);
                    }
                    return result;
                });
            } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
                owner.logFailure(failure);
            }
        }
    }

    private void hookMineNavigation() {
        try {
            Method click = View.class.getDeclaredMethod("performClick");
            owner.trackedHook(click).intercept(chain -> {
                View root = mineNavigationRoot.get();
                View clicked = (View) chain.getThisObject();
                boolean inside = false;
                if (root != null && root.isAttachedToWindow() && root.isShown()) {
                    for (View current = clicked; current != null;) {
                        if (current == root) { inside = true; break; }
                        ViewParent parent = current.getParent();
                        current = parent instanceof View ? (View) parent : null;
                    }
                }
                if (!inside || !(root.getContext() instanceof Activity)) return chain.proceed();
                Activity previous = mineClickActivity.get();
                mineClickActivity.set((Activity) root.getContext());
                try { return chain.proceed(); }
                finally {
                    if (previous == null) mineClickActivity.remove();
                    else mineClickActivity.set(previous);
                }
            });
            Method launch = Activity.class.getDeclaredMethod("startActivityForResult", Intent.class, int.class, Bundle.class);
            owner.trackedHook(launch).intercept(chain -> {
                Intent intent = (Intent) chain.getArg(0);
                ComponentName target = intent == null ? null : intent.getComponent();
                Activity source = (Activity) chain.getThisObject();
                if (target == null || !HuyaVersion.PACKAGE_NAME.equals(target.getPackageName())
                        || !VideoCoinAutomation.isSecondaryVideo(source)) return chain.proceed();
                Activity foreground = mineClickActivity.get();
                if (foreground == null && !"com.duowan.biz.subscribe.impl.tab.SingleSubscribe".equals(target.getClassName())) {
                    return chain.proceed();
                }
                View root = mineNavigationRoot.get();
                if (root == null || !root.isAttachedToWindow() || !root.isShown()
                        || !(root.getContext() instanceof Activity)) return chain.proceed();
                if (foreground == null) foreground = (Activity) root.getContext();
                if (foreground.isFinishing() || foreground.isDestroyed()) return chain.proceed();
                foreground.startActivityForResult(intent, (Integer) chain.getArg(1), (Bundle) chain.getArg(2));
                owner.logInfo("mine shortcut navigation returned from background session to visible Mine");
                return null;
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
        }
    }

    private Map<String, Boolean> mineSnapshot() {
        Map<String, Boolean> snapshot = new LinkedHashMap<>();
        if (owner.preferences() != null) {
            for (GlassSettings.MineEntry entry : GlassSettings.MineEntry.values()) {
                snapshot.put(entry.key, owner.preferences().getBoolean(entry.key, false));
            }
            for (GlassSettings.MineCard card : GlassSettings.MineCard.values()) {
                snapshot.put(card.key, owner.preferences().getBoolean(card.key, false));
            }
        }
        return snapshot;
    }

    private void requestMineRefresh() {
        if (!mineRefreshQueued.compareAndSet(false, true)) return;
        if (!HuyaCompatEntry.getMainHandler().post(() -> {
            mineRefreshQueued.set(false);
            View root = mineNavigationRoot.get();
            Object page = minePage.get();
            if (root == null || page == null || !root.isAttachedToWindow()) return;
            try {
                updateMinePage(page, root, null);
            } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
                owner.logFailure(failure);
            }
        })) mineRefreshQueued.set(false);
    }

    private void updateMinePage(Object page, View root, Map<String, Boolean> rendered) throws ReflectiveOperationException {
        Map<String, Boolean> current = mineSnapshot();
        Map<String, Boolean> previous = rendered == null ? mineSnapshots.get(root) : rendered;
        if (previous != null && !previous.equals(current)) {
            Object content = HuyaCompatEntry.field(page, "mNewPageContentView");
            Object[] source = mineV2Renders.get(content);
            if (source != null && mineV2Render != null) mineV2Render.invoke(content, source);
            else {
                Method refresh = page.getClass().getDeclaredMethod("refreshModuleList");
                refresh.setAccessible(true);
                refresh.invoke(page);
            }
            owner.logInfo("mine grid rebuilt after visibility preferences changed");
        }
        mineSnapshots.put(root, current);
        updateMineCards(root);
        if (HuyaCompatEntry.field(page, "mNewPageContentView") == null) addMineEntry(root);
    }

    private View mineView(View root, String name) {
        android.content.res.Resources resources = root.getResources();
        Map<String, Integer> ids = mineResourceIds.computeIfAbsent(resources, ignored -> new LinkedHashMap<>());
        Integer cached = ids.get(name);
        int id = cached == null ? resources.getIdentifier(name, "id", HuyaVersion.PACKAGE_NAME) : cached;
        if (id != 0 && cached == null) ids.put(name, id);
        return id == 0 ? null : root.findViewById(id);
    }

    private final class MineObserver implements View.OnAttachStateChangeListener {
        private final WeakReference<View> root;
        private final ViewTreeObserver.OnGlobalLayoutListener layout;
        private ViewTreeObserver observer;
        private boolean closed;

        MineObserver(View view) {
            root = new WeakReference<>(view);
            layout = () -> {
                View attached = root.get();
                if (!closed && attached != null && attached.isAttachedToWindow()) updateMineCards(attached);
            };
        }

        @Override public void onViewAttachedToWindow(View view) {
            if (closed) return;
            observer = view.getViewTreeObserver();
            observer.addOnGlobalLayoutListener(layout);
            if (mineNavigationRoot.get() == view) requestMineRefresh();
        }

        @Override public void onViewDetachedFromWindow(View view) {
            if (observer != null && observer.isAlive()) observer.removeOnGlobalLayoutListener(layout);
            observer = null;
        }

        void close() {
            closed = true;
            View view = root.get();
            onViewDetachedFromWindow(view);
            if (view != null) {
                view.removeOnAttachStateChangeListener(this);
                observedMineRoots.remove(view);
            }
        }
    }

    private void updateMineCards(View root) {
        if (owner.preferences() == null) return;
        View wallet = mineView(root, "wallet_container");
        if (wallet != null) visibility.setHidden(wallet, owner.preferences().getBoolean(GlassSettings.MineCard.WALLET.key, false));
        View task = mineView(root, "single_line_container");
        View title = task == null ? null : mineView(task, "sl_title");
        if (title instanceof TextView && "任务中心".contentEquals(((TextView) title).getText())) {
            visibility.setHidden(task, owner.preferences().getBoolean(GlassSettings.MineCard.TASK_CENTER.key, false));
        }
        View modules = mineView(root, "my_tab_modules_list");
        if (!(modules instanceof ViewGroup)) return;
        ViewGroup cards = (ViewGroup) modules;
        for (int index = 0; index < cards.getChildCount(); index++) {
            View card = cards.getChildAt(index);
            View heading = mineView(card, "title_view");
            if (heading instanceof TextView && "我的游戏".contentEquals(((TextView) heading).getText())) {
                visibility.setHidden(card, owner.preferences().getBoolean(GlassSettings.MineCard.GAMES.key, false));
            }
        }
    }

    private void addMineEntry(View root) {
        View panel = mineView(root, "user_info_panel");
        if (panel == null || !(panel.getParent() instanceof LinearLayout)
                || !(root.getContext() instanceof Activity)) return;
        LinearLayout list = (LinearLayout) panel.getParent();
        View reminder = mineView(root, "improve_reminder");
        int index = reminder != null && reminder.getParent() == list
                ? list.indexOfChild(reminder) : list.indexOfChild(panel);
        addMineEntry(list, index + 1, (Activity) root.getContext());
    }

    private void addMineEntry(LinearLayout list, int index, Activity activity) {
        if (list.getOrientation() != LinearLayout.VERTICAL
                || list.findViewWithTag(SETTINGS_ENTRY_TAG) != null) return;
        float density = list.getResources().getDisplayMetrics().density;
        boolean dark = (list.getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK)
                == Configuration.UI_MODE_NIGHT_YES;
        LinearLayout entry = new LinearLayout(activity);
        entry.setTag(SETTINGS_ENTRY_TAG);
        entry.setOrientation(LinearLayout.HORIZONTAL);
        entry.setPadding(Math.round(12 * density), 0, Math.round(16 * density), 0);
        GradientDrawable background = new GradientDrawable();
        background.setColor(dark ? 0xFF202020 : 0xFFFFFFFF);
        background.setCornerRadius(4 * density);
        entry.setBackground(background);
        TextView label = new TextView(activity);
        label.setText(SETTINGS_ENTRY_TAG);
        label.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
        label.setTextColor(dark ? 0xFFF0F0F0 : 0xFF222222);
        label.setGravity(16);
        entry.addView(label, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1));
        TextView arrow = new TextView(activity);
        arrow.setText("›");
        arrow.setTextSize(TypedValue.COMPLEX_UNIT_SP, 24);
        arrow.setTextColor(0xFF999999);
        arrow.setGravity(16);
        entry.addView(arrow, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.MATCH_PARENT));
        entry.setOnClickListener(view -> openModuleSettings(activity));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, Math.round(44 * density));
        params.leftMargin = params.rightMargin = Math.round(12 * density);
        params.topMargin = params.bottomMargin = Math.round(8 * density);
        list.addView(entry, index, params);
    }

    private void openModuleSettings(Activity activity) {
        Intent intent = new Intent().setClassName("io.github.saycm.huyaplus",
                "io.github.saycm.huyaplus.GlassDashboardActivity");
        try {
            Bundle catalog = new Bundle();
            for (Map.Entry<String, ?> item :
                    activity.getSharedPreferences(LiveMenu.CATALOG, Context.MODE_PRIVATE).getAll().entrySet()) {
                if (item.getValue() instanceof String) {
                    catalog.putString(item.getKey(), (String) item.getValue());
                }
            }
            intent.putExtra(LiveMenu.CATALOG, catalog);
            activity.startActivityForResult(intent, 0);
        } catch (android.content.ActivityNotFoundException | SecurityException failure) {
            Toast.makeText(activity, "无法打开虎牙 Plus 设置", Toast.LENGTH_SHORT).show();
            owner.logFailure(failure);
        }
    }

    private Object filterNativeMineModule(Object module) {
        int group = GlassSettings.MineEntry.groupOf(HuyaCompatEntry.text(HuyaCompatEntry.field(module, "sId")), HuyaCompatEntry.text(HuyaCompatEntry.field(module, "sName")));
        if (group < 0 || owner.preferences() == null) return module;
        try {
            List<?> primary = mineRows(HuyaCompatEntry.field(module, "vItems"));
            List<?> bottom = mineRows(HuyaCompatEntry.field(module, "vBottomItems"));
            List<?> keptPrimary = filterMineRows(primary, group, false);
            if (primary == keptPrimary) return module;
            int template = module.getClass().getField("iTemplateType").getInt(module);
            boolean leftContent = mineHasSpecialContent(HuyaCompatEntry.field(module, "tLeftItem"));
            boolean gameplayContent = mineHasSpecialContent(HuyaCompatEntry.field(module, "tGamePlayInfoModule"));
            if ((template != 4 && (leftContent || gameplayContent))
                    || !Arrays.asList(0, 1, 3, 4, 6, 7, 8).contains(template)) {
                owner.logInfo("mine filtering skipped: native template=" + template
                        + " leftContent=" + leftContent + " gameplayContent=" + gameplayContent);
                return module;
            }
            owner.logInfo("mine entries filtered: native template=" + template
                    + " remaining=" + keptPrimary.size());
            if (keptPrimary.isEmpty() && bottom.isEmpty() && !leftContent && !gameplayContent) return null;
            Object filtered = copyMineModel(module);
            // Bottom scroll entries have a distinct host type and click handler.
            module.getClass().getField("vItems").set(filtered, keptPrimary);
            module.getClass().getField("vBottomItems").set(filtered, new ArrayList<>(bottom));
            module.getClass().getField("iTemplateType").setInt(filtered, template == 4 ? 4 : 0);
            return filtered;
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
            return module;
        }
    }

    private Object filterLizardMineModule(Object module) {
        if (owner.preferences() == null) return module;
        Object data = HuyaCompatEntry.field(module, "tData");
        Object payload = HuyaCompatEntry.field(data, "mpObject");
        if (!(payload instanceof Map)) return module;
        Map<?, ?> values = (Map<?, ?>) payload;
        int group = GlassSettings.MineEntry.groupOf(mineDynamicId(values.get("id")),
                HuyaCompatEntry.text(HuyaCompatEntry.field(values.get("name"), "sString")));
        if (group < 0) return module;
        try {
            Object items = values.get("items");
            List<?> primary = mineRows(HuyaCompatEntry.field(items, "vArray"));
            List<?> kept = filterMineRows(primary, group, true);
            if (primary == kept) return module;
            String template = HuyaCompatEntry.text(HuyaCompatEntry.field(module, "sTemplateUrl")).trim();
            String query = URI.create(template).getRawQuery();
            String templateName = "";
            int templateNameOffset = template.indexOf('?') + 1;
            if (query != null) {
                for (String parameter : query.split("&")) {
                    if (parameter.startsWith("_name=")) {
                        templateName = parameter.substring(6);
                        templateNameOffset += 6;
                        break;
                    }
                    templateNameOffset += parameter.length() + 1;
                }
            }
            if ("MyTabSevenModule".equals(templateName)) return module;
            if (!"MyTabNewFourEachLineModule".equals(templateName)
                    && !"MyTabNewFourAndTwoModule".equals(templateName)
                    && !"MyTabNewFourOrFiveModule".equals(templateName)
                    && !"MyTabNewFiveEachLineModule".equals(templateName)) {
                owner.logInfo("mine filtering skipped: Lizard group=" + group + " template=" + templateName);
                return module;
            }
            if (kept.isEmpty()) {
                owner.logInfo("mine entries filtered: Lizard group=" + group
                        + " template=" + templateName + " remaining=0");
                return null;
            }
            Object copiedItems = copyMineModel(items);
            items.getClass().getField("vArray").set(copiedItems, kept);
            Map<Object, Object> copiedValues = new LinkedHashMap<>(values);
            copiedValues.put("items", copiedItems);
            Object copiedData = copyMineModel(data);
            data.getClass().getField("mpObject").set(copiedData, copiedValues);
            Object filtered = copyMineModel(module);
            module.getClass().getField("tData").set(filtered, copiedData);
            module.getClass().getField("sTemplateUrl").set(filtered,
                    template.substring(0, templateNameOffset) + "MyTabNewFourEachLineModule"
                            + template.substring(templateNameOffset + templateName.length()));
            owner.logInfo("mine entries filtered: Lizard group=" + group
                    + " template=" + templateName + " remaining=" + kept.size());
            return filtered;
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
            return module;
        }
    }

    private List<?> filterMineRows(List<?> rows, int group, boolean lizard) {
        ArrayList<Object> kept = new ArrayList<>(rows.size());
        GlassSettings.MineEntry[] entries = GlassSettings.MineEntry.values();
        for (Object row : rows) {
            Object payload = lizard ? HuyaCompatEntry.field(row, "mpObject") : null;
            Map<?, ?> item = payload instanceof Map ? (Map<?, ?>) payload : Collections.emptyMap();
            String id = lizard ? mineDynamicId(item.get("id")) : HuyaCompatEntry.text(HuyaCompatEntry.field(row, "sId"));
            String title = HuyaCompatEntry.text(lizard ? HuyaCompatEntry.field(item.get("title"), "sString") : HuyaCompatEntry.field(row, "sTitle")).trim();
            boolean hide = false;
            for (GlassSettings.MineEntry entry : entries) {
                if (entry.matches(group, id, title) && owner.preferences().getBoolean(entry.key, false)) {
                    hide = true;
                    break;
                }
            }
            if (!hide) kept.add(row);
        }
        return kept.size() == rows.size() ? rows : kept;
    }

    private static List<?> mineRows(Object rows) {
        return rows instanceof List ? (List<?>) rows : Collections.emptyList();
    }

    private static boolean mineHasSpecialContent(Object value) throws ReflectiveOperationException {
        if (value == null) return false;
        String[] keys;
        switch (value.getClass().getName()) {
            case "com.duowan.HUYA.MyTabLeftItem":
                keys = new String[]{"sTitle", "sIcon", "sDarkIcon", "sAction"};
                break;
            case "com.duowan.HUYA.GamePlayInfoModule":
                keys = new String[]{"vGamePlayInfo", "sHuyaAction", "mpExtInfo"};
                break;
            default:
                return true;
        }
        for (String key : keys) {
            Object content = value.getClass().getField(key).get(value);
            if (content == null) continue;
            if (content instanceof String && ((String) content).trim().isEmpty()) continue;
            if (content instanceof List && ((List<?>) content).isEmpty()) continue;
            if (content instanceof Map && ((Map<?, ?>) content).isEmpty()) continue;
            return true;
        }
        return false;
    }

    private static String mineDynamicId(Object value) {
        String id = HuyaCompatEntry.text(HuyaCompatEntry.field(value, "sString"));
        return id.isEmpty() ? HuyaCompatEntry.text(HuyaCompatEntry.field(value, "lIntegar")) : id;
    }

    private static Object copyMineModel(Object model) throws ReflectiveOperationException {
        Object copy = model.getClass().getMethod("clone").invoke(model);
        if (copy == null || copy == model) throw new IllegalStateException("Cannot copy Mine page data");
        return copy;
    }
}
