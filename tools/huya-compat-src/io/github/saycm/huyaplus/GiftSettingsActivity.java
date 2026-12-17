package io.github.saycm.huyaplus;

import android.content.SharedPreferences;
import android.content.Intent;
import android.database.ContentObserver;
import android.os.Handler;
import android.os.Looper;
import android.os.Bundle;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.View;
import android.widget.EditText;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.Switch;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.LinkedHashMap;
import java.util.Map;

public final class GiftSettingsActivity extends ModuleActivity {
    private final List<Map.Entry<String, String>> gifts = new ArrayList<>();
    private final Map<String, Switch> giftSwitches = new LinkedHashMap<>();
    private final Map<String, Switch> headerSwitches = new LinkedHashMap<>();
    private final Map<String, String> currentCatalog = new LinkedHashMap<>();
    private SharedPreferences local;
    private SharedPreferences remote;
    private TextView status;
    private TextView count;
    private Switch enabled;
    private EditText search;
    private LinearLayout giftRows;
    private Button selectAllButton;
    private boolean syncing;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final ContentObserver catalogObserver = new ContentObserver(handler) {
        @Override public void onChange(boolean selfChange) { loadCatalog(); }
    };

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        local = getSharedPreferences(GiftVisibility.SETTINGS, MODE_PRIVATE);
        setContentView(R.layout.activity_gift_settings);
        SystemBarInsets.apply(findViewById(android.R.id.content));
        findViewById(R.id.gift_settings_back).setOnClickListener(view -> finish());
        findViewById(R.id.gift_settings_refresh).setOnClickListener(view -> requestCatalog());
        LinearLayout controls = findViewById(R.id.gift_settings_controls);
        enabled = new Switch(this);
        enabled.setText("启用礼物屏蔽");
        enabled.setTextColor(getColor(R.color.glass_text));
        enabled.setMinHeight(dp(54));
        enabled.setChecked(local.getBoolean(GiftVisibility.ENABLED, true));
        enabled.setOnCheckedChangeListener((button, checked) -> {
            if (!syncing) save(GiftVisibility.ENABLED, checked);
        });
        controls.addView(enabled);
        addHeaderSwitch(controls, GiftVisibility.HIDE_NEW, "自动屏蔽新增礼物");
        TextView hint = label("全选后自动屏蔽后续新增的普通及AI礼物；单项关闭仍会显示。重新打开礼物面板生效。", 13);
        hint.setTextColor(getColor(R.color.glass_secondary));
        controls.addView(hint);
        status = label("正在连接框架…", 13);
        status.setTextColor(getColor(R.color.glass_secondary));
        status.setPadding(0, dp(8), 0, dp(8));
        controls.addView(status);
        controls.addView(label("礼物面板顶部入口", 16));
        for (String[] entry : GiftHeaderHooks.ENTRIES) {
            addHeaderSwitch(controls, GiftHeaderHooks.key(entry[0]), "隐藏「" + entry[0] + "」页签");
        }
        addHeaderSwitch(controls, GiftHeaderHooks.MEDAL, "隐藏消费等级入口（菱形数字）");
        controls.addView(label("打开开关隐藏对应入口，关闭恢复；重新打开礼物面板生效。", 13));
        controls.addView(label("逐项礼物屏蔽", 16));
        search = findViewById(R.id.gift_settings_search);
        count = findViewById(R.id.gift_settings_count);
        giftRows = findViewById(R.id.gift_settings_list);
        selectAllButton = findViewById(R.id.gift_settings_select_all);
        selectAllButton.setEnabled(false);
        selectAllButton.setOnClickListener(view -> selectAll());
        search.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence s, int start, int before, int count) { filter(); }
            @Override public void afterTextChanged(Editable value) {}
        });
    }

    @Override protected void onResume() {
        super.onResume();
        getContentResolver().registerContentObserver(TaskLogProvider.URI, false, catalogObserver);
        loadCatalog();
        requestCatalog();
        connectSettings(prefs -> {
            remote = prefs;
            updateStatus(GiftVisibility.sync(local, remote));
            refreshControls();
        });

    }

    @Override protected void onPause() {
        getContentResolver().unregisterContentObserver(catalogObserver);
        handler.removeCallbacksAndMessages(null);
        remote = null;
        super.onPause();
    }

    private void requestCatalog() {
        loadCatalog();
        sendBroadcast(new Intent(GiftVisibility.SYNC).setPackage(HuyaVersion.PACKAGE_NAME));
    }

    private void loadCatalog() {
        Map<String, String> catalog = GiftCatalogDefaults.load(this);
        for (Map.Entry<String, ?> entry : getSharedPreferences(GiftVisibility.CATALOG, MODE_PRIVATE).getAll().entrySet()) {
            if (GiftVisibility.validId(entry.getKey()) && entry.getValue() instanceof String) {
                catalog.put(entry.getKey(), (String) entry.getValue());
            }
        }
        for (String id : new ArrayList<>(catalog.keySet())) {
            if (id.startsWith("ai/") && catalog.get(id).equals(catalog.get(id.substring(3)))) {
                catalog.remove(id.substring(3));
            }
        }
        if (catalog.equals(currentCatalog)) return;
        currentCatalog.clear();
        currentCatalog.putAll(catalog);
        gifts.clear();
        gifts.addAll(catalog.entrySet());
        selectAllButton.setEnabled(!gifts.isEmpty());
        gifts.sort(Comparator.comparing((Map.Entry<String, String> entry) -> entry.getValue())
                .thenComparingInt(entry -> GiftVisibility.giftId(entry.getKey()))
                .thenComparing(Map.Entry::getKey));
        giftRows.removeAllViews();
        giftSwitches.clear();
        for (Map.Entry<String, String> gift : gifts) {
            String key = GiftVisibility.key(gift.getKey());
            Switch row = new Switch(this);
            String title = (gift.getKey().startsWith("ai/") ? "AI · " : "") + gift.getValue();
            row.setText(title);
            row.setContentDescription(title + "，打开屏蔽，关闭显示");
            row.setMinHeight(dp(54));
            row.setChecked(GiftVisibility.hidden(local, gift.getKey()));
            row.setOnCheckedChangeListener((button, hidden) -> {
                if (!syncing) save(key, hidden);
            });
            giftRows.addView(row);
            giftSwitches.put(gift.getKey(), row);
        }
        filter();
    }

    private void filter() {
        String query = search.getText().toString().trim().toLowerCase(Locale.ROOT);
        int shown = 0;
        for (Map.Entry<String, String> gift : gifts) {
            boolean matches = gift.getValue().toLowerCase(Locale.ROOT).contains(query) || gift.getKey().contains(query);
            giftSwitches.get(gift.getKey()).setVisibility(matches ? View.VISIBLE : View.GONE);
            if (matches) shown++;
        }
        count.setText(gifts.isEmpty() ? "正在读取虎牙礼物目录…"
                : "共 " + gifts.size() + " 种礼物 · 当前显示 " + shown + " 种");
    }

    private void selectAll() {
        if (!GiftVisibility.selectAll(local, currentCatalog.keySet())) {
            status.setText("设置保存失败，请重试");
        } else {
            updateStatus(GiftVisibility.sync(local, remote));
        }
        refreshControls();
    }

    private void addHeaderSwitch(LinearLayout controls, String key, String title) {
        Switch row = new Switch(this);
        row.setText(title);
        row.setTextColor(getColor(R.color.glass_text));
        row.setMinHeight(dp(54));
        row.setChecked(local.getBoolean(key, false));
        row.setOnCheckedChangeListener((button, hidden) -> {
            if (!syncing) save(key, hidden);
        });
        controls.addView(row);
        headerSwitches.put(key, row);
    }

    private void save(String key, boolean value) {
        boolean saved = GiftVisibility.HIDE_NEW.equals(key)
                ? GiftVisibility.setHideNew(local, currentCatalog.keySet(), value)
                : local.edit().putBoolean(key, value).commit();
        if (!saved) {
            status.setText("设置保存失败，请重试");
        } else {
            updateStatus(GiftVisibility.sync(local, remote));
        }
        refreshControls();
    }

    private void refreshControls() {
        syncing = true;
        enabled.setChecked(local.getBoolean(GiftVisibility.ENABLED, true));
        for (Map.Entry<String, Switch> entry : headerSwitches.entrySet()) {
            entry.getValue().setChecked(local.getBoolean(entry.getKey(), false));
        }
        for (Map.Entry<String, Switch> entry : giftSwitches.entrySet()) {
            entry.getValue().setChecked(GiftVisibility.hidden(local, entry.getKey()));
        }
        syncing = false;
    }

    private void updateStatus(boolean synced) {
        status.setText(synced ? "设置已同步" : "设置保存在本地，等待框架连接后同步");
    }

    private TextView label(String text, int size) {
        TextView view = new TextView(this);
        view.setText(text);
        view.setTextSize(size);
        view.setTextColor(getColor(R.color.glass_text));
        view.setLineSpacing(0, 1.16f);
        return view;
    }

    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }
}
