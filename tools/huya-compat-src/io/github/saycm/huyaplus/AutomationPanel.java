package io.github.saycm.huyaplus;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.SharedPreferences;
import android.content.Intent;
import android.database.ContentObserver;
import android.graphics.Typeface;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;

import java.util.LinkedHashMap;
import java.util.ArrayList;
import java.util.Map;

final class AutomationPanel {
    private final Activity activity;
    private final TaskSettingsStore settings;
    private SharedPreferences prefs;
    private LinearLayout roomList;
    private Switch sign;
    private Switch gift;
    private Switch nativeTasks;
    private Switch backgroundGames;
    private Switch dailyGames;
    private Switch redPackets;
    private Switch freeGiftClicks;
    private Switch videoCoins;
    private Switch videoCoinButton;
    private Switch backgroundMediaMute;
    private Switch taskReminder;
    private Switch dice;
    private Switch diceMissions;
    private Switch welfareSign;
    private final boolean dicePage;
    private LinearLayout taskList;
    private TextView taskSummary;
    private Button interval;
    private Button add;
    private Button refreshTasks;
    private boolean syncing;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private ContentObserver taskObserver;

    AutomationPanel(Activity activity, LinearLayout root) {
        this(activity, root, null);
    }

    AutomationPanel(Activity activity, LinearLayout root, String taskGroup) {
        this.activity = activity;
        settings = new TaskSettingsStore(activity.getSharedPreferences(TaskSettingsStore.PREFS, 0));
        dicePage = TaskSettingsActivity.DICE.equals(taskGroup);
        if (TaskSettingsActivity.DICE.equals(taskGroup)) {
            dice = toggle(root, "每日自动投骰子", GlassSettings.KEY_AUTO_DICE);
            label(root, "每天首次打开虎牙后，按执行间隔使用已有免费骰子，不购买次数。", 13);
            diceMissions = toggle(root, "执行骰子任务及领取奖励", GlassSettings.KEY_DICE_MISSIONS);
            welfareSign = toggle(root, "任务中心每日签到", GlassSettings.KEY_DICE_WELFARE_SIGN);
            label(root, "开启要自动执行的任务。修改后强制停止虎牙再打开。", 13);
            label(root, "送虎粮任务共用每日自动任务里的自定义赠送。配置允许时拆成 3 笔，每个直播间每日总量按原配置。", 13);
            taskSummary = label(root, "骰子任务 · 等待虎牙同步", 14);
            refreshTasks = button(root, "刷新任务列表", view -> syncTasks());
            refreshTasks.setEnabled(false);
            taskList = column();
            root.addView(taskList);
            return;
        }
        if (TaskSettingsActivity.DAILY.equals(taskGroup)) {
            backgroundMediaMute = toggle(root, "后台视频与小游戏静音", GlassSettings.KEY_BACKGROUND_MEDIA_MUTE);
            label(root, "只静音独立后台窗口，直播和前台播放保留声音。修改后立即生效。", 13);
            nativeTasks = toggle(root, "每日赚金币自动任务", GlassSettings.KEY_NATIVE_TASKS);
            label(root, "打开虎牙后按整点复核金币任务；预约按活动状态处理，跨日继续查询。", 13);
            backgroundGames = toggle(root, "小游戏后台运行（实验）", GlassSettings.KEY_BACKGROUND_GAMES);
            label(root, "手动打开的内置游戏可尝试在后台运行，每次限一款、最多 5 分钟。部分游戏需要交互，请在任务中心核对并领奖。重启虎牙生效。", 13);
            dailyGames = toggle(root, "每日小游戏金币任务（实验）", GlassSettings.KEY_DAILY_GAMES);
            label(root, "试玩任务列表中全部可完成的虎牙内置游戏，达标后领取累计奖励。跳过微信和其他应用。重启虎牙生效。", 13);
            freeGiftClicks = toggle(root, "每日免费礼物后台任务", GlassSettings.KEY_FREE_GIFT_CLICKS);
            label(root, "每天登录后在独立后台窗口执行，无需停留任务页面。依次点击 4 个观看入口，点击后等待 15 秒复核进度；未确认时停止。需要 Root，奖励以虎牙到账记录为准。修改后重启虎牙。", 13);
            redPackets = toggle(root, "广告红包自动领取（实验）", GlassSettings.KEY_AUTO_RED_PACKETS);
            label(root, "跳过视频，调用原生领奖接口后复核红包状态。确认领取后至少间隔10秒处理下一包；失败或待确认时停止，不重复提交。修改后重启虎牙。", 13);
            videoCoins = toggle(root, "视频金币后台自动领取", GlassSettings.KEY_VIDEO_COINS);
            label(root, "需要 Root，会消耗流量。后台以最低固定画质每 15 秒切换视频，按服务端进度逐档领奖。窗口每 5 分钟重建，当日最多运行 8 小时。网络、省电和锁屏可能影响执行。强制停止并重开虎牙生效。", 13);
            videoCoinButton = toggle(root, "视频金币悬浮按钮", GlassSettings.KEY_VIDEO_COIN_BUTTON);
            label(root, "默认关闭。开启后在虎牙前台显示可拖动的测试按钮，点击可手动启动视频金币任务。关闭只隐藏按钮，不停止后台任务；返回虎牙后生效。", 13);
            taskSummary = label(root, "任务列表 · 等待虎牙同步", 14);
            refreshTasks = button(root, "刷新任务列表", view -> syncTasks());
            refreshTasks.setEnabled(false);
            taskList = column();
            root.addView(taskList);
            label(root, "普通金币任务可逐项开启；小游戏任务由上方独立开关控制。达标后才会领取奖励。", 13);
            return;
        }
        LinearLayout center = section(root, "任务中心");
        link(center, R.drawable.ic_coin, "每日赚金币", view -> openTasks(TaskSettingsActivity.DAILY));
        center.addView(divider());
        link(center, R.drawable.ic_dice, "骰子任务", view -> openTasks(TaskSettingsActivity.DICE));

        LinearLayout daily = section(root, "每日自动任务");
        label(daily, "每天首次登录后在后台执行，不切换直播间。", 13);
        sign = toggle(daily, "粉丝牌自动打卡和领虎粮", GlassSettings.KEY_AUTO_SIGN);
        daily.addView(divider());
        gift = toggle(daily, "指定直播间赠送免费虎粮", GlassSettings.KEY_AUTO_GIFT);
        label(daily, "仅使用免费库存，不足时跳过。修改后请强制停止虎牙再打开。", 13);
        roomList = column();
        daily.addView(roomList);
        add = button(daily, "添加直播间", view -> editRoom(null, null));
        add.setEnabled(false);
        LinearLayout preferences = section(root, "执行设置");
        taskReminder = toggle(preferences, "任务执行提醒", GlassSettings.KEY_TASK_REMINDER);
        label(preferences, "在屏幕底部显示进度和结果。关闭提醒后任务仍会执行。", 13);
        interval = button(preferences, "任务执行间隔 · 30 秒", view -> editInterval());
        interval.setEnabled(false);
        label(preferences, "收到回执后等待设定间隔，再执行下一项。遇到超时或安全校验时停止本轮。", 13);
    }

    private LinearLayout section(LinearLayout root, String text) {
        TextView heading = new TextView(activity, null, 0, R.style.Label_Section);
        heading.setText(text);
        heading.setPadding(dp(4), dp(20), 0, dp(10));
        root.addView(heading);
        LinearLayout card = column();
        card.setPadding(dp(18), dp(8), dp(18), dp(12));
        card.setBackgroundResource(R.drawable.glass_card);
        root.addView(card);
        return card;
    }

    private void link(LinearLayout parent, int icon, String title, View.OnClickListener listener) {
        TextView view = new TextView(activity, null, 0, R.style.Label_Link);
        android.graphics.drawable.Drawable start = activity.getDrawable(icon);
        start.setBounds(0, 0, dp(32), dp(32));
        view.setCompoundDrawablesRelative(start, null, view.getCompoundDrawablesRelative()[2], null);
        view.setText(title);
        view.setOnClickListener(listener);
        parent.addView(view);
    }

    private void openTasks(String group) {
        activity.startActivity(new Intent(activity, TaskSettingsActivity.class)
                .putExtra(TaskSettingsActivity.GROUP, group));
    }

    void onRemoteConnected(SharedPreferences remote) {
            if (remote != null && !settings.publish(remote)) {
                showSaveFailure();
                remote = null;
            }
            prefs = remote;
            if (remote == null) {
                for (View control : new View[]{sign, gift, nativeTasks, dice, diceMissions,
                        welfareSign, backgroundGames, dailyGames, redPackets, freeGiftClicks, videoCoins, videoCoinButton, backgroundMediaMute, taskReminder, add, interval, refreshTasks}) {
                    if (control != null) control.setEnabled(false);
                }
                if (taskList != null) taskList.removeAllViews();
                if (roomList != null) roomList.removeAllViews();
                if (taskSummary != null) taskSummary.setText("框架已断开，等待重新连接");
                return;
            }
            syncing = true;
            if (sign != null) sign.setChecked(remote.getBoolean(GlassSettings.KEY_AUTO_SIGN, false));
            if (gift != null) gift.setChecked(remote.getBoolean(GlassSettings.KEY_AUTO_GIFT, false));
            if (nativeTasks != null) nativeTasks.setChecked(remote.getBoolean(GlassSettings.KEY_NATIVE_TASKS, false));
            if (backgroundGames != null) backgroundGames.setChecked(remote.getBoolean(GlassSettings.KEY_BACKGROUND_GAMES, false));
            if (dailyGames != null) dailyGames.setChecked(remote.getBoolean(GlassSettings.KEY_DAILY_GAMES, false));
            if (redPackets != null) redPackets.setChecked(remote.getBoolean(GlassSettings.KEY_AUTO_RED_PACKETS, false));
            if (freeGiftClicks != null) freeGiftClicks.setChecked(remote.getBoolean(GlassSettings.KEY_FREE_GIFT_CLICKS, false));
            if (videoCoins != null) videoCoins.setChecked(remote.getBoolean(GlassSettings.KEY_VIDEO_COINS, false));
            if (videoCoinButton != null) videoCoinButton.setChecked(remote.getBoolean(GlassSettings.KEY_VIDEO_COIN_BUTTON, false));
            if (backgroundMediaMute != null) backgroundMediaMute.setChecked(remote.getBoolean(GlassSettings.KEY_BACKGROUND_MEDIA_MUTE, true));
            if (taskReminder != null) taskReminder.setChecked(remote.getBoolean(GlassSettings.KEY_TASK_REMINDER, true));
            if (dice != null) dice.setChecked(remote.getBoolean(GlassSettings.KEY_AUTO_DICE, false));
            if (diceMissions != null) diceMissions.setChecked(remote.getBoolean(GlassSettings.KEY_DICE_MISSIONS, false));
            if (welfareSign != null) welfareSign.setChecked(remote.getBoolean(GlassSettings.KEY_DICE_WELFARE_SIGN, false));
            syncing = false;
            if (sign != null) sign.setEnabled(true);
            if (gift != null) gift.setEnabled(true);
            if (add != null) add.setEnabled(true);
            if (nativeTasks != null) nativeTasks.setEnabled(true);
            if (backgroundGames != null) backgroundGames.setEnabled(true);
            if (dailyGames != null) dailyGames.setEnabled(true);
            if (redPackets != null) redPackets.setEnabled(true);
            if (freeGiftClicks != null) freeGiftClicks.setEnabled(true);
            if (videoCoins != null) videoCoins.setEnabled(true);
            if (videoCoinButton != null) videoCoinButton.setEnabled(true);
            if (backgroundMediaMute != null) backgroundMediaMute.setEnabled(true);
            if (taskReminder != null) taskReminder.setEnabled(true);
            if (dice != null) dice.setEnabled(true);
            if (diceMissions != null) diceMissions.setEnabled(true);
            if (welfareSign != null) welfareSign.setEnabled(true);
            if (interval != null) { interval.setEnabled(true); if (!showInterval()) return; }
            if (refreshTasks != null) { refreshTasks.setEnabled(true); syncTasks(); }
            if (roomList != null) renderRooms();
    }

    void destroy() {
        if (taskObserver != null) activity.getContentResolver().unregisterContentObserver(taskObserver);
        handler.removeCallbacksAndMessages(null);
    }

    private boolean saveSetting(String key, Object value) {
        if (prefs != null && settings.save(prefs, key, value)) return true;
        showSaveFailure();
        onRemoteConnected(null);
        return false;
    }

    private void showSaveFailure() {
        Toast.makeText(activity, "设置尚未确认同步，请重新打开此页重试；虎牙可能仍使用原配置。",
                Toast.LENGTH_LONG).show();
    }

    private void syncTasks() {
        if (taskObserver == null) {
            taskObserver = new ContentObserver(handler) {
                @Override public void onChange(boolean selfChange) { renderTasks(); }
            };
            activity.getContentResolver().registerContentObserver(TaskLogProvider.TASKS_URI, false, taskObserver);
        }
        renderTasks();
        try {
            activity.sendBroadcast(new Intent(DailyAutomation.SYNC_LOGS)
                    .setPackage("com.duowan.kiwi"));
        } catch (RuntimeException ignored) {
        }
    }

    private void renderTasks() {
        if (prefs == null || taskList == null) return;
        Bundle result;
        try {
            result = activity.getContentResolver().call(
                    TaskLogProvider.URI, "read_tasks", null, null);
        } catch (RuntimeException failure) {
            taskList.removeAllViews();
            taskSummary.setText("任务列表 · 读取失败");
            return;
        }
        ArrayList<Bundle> tasks = result == null ? null : result.getParcelableArrayList("tasks");
        taskList.removeAllViews();
        if (tasks == null || tasks.isEmpty()) {
            taskSummary.setText("任务列表 · 尚未同步");
            TextView empty = label(taskList,
                    "先打开虎牙并保持登录，任务中心读取完成后会自动同步到这里。", 13);
            empty.setTextColor(activity.getColor(R.color.glass_secondary));
            return;
        }
        int visible = 0;
        for (Bundle task : tasks) {
            String key = task.getString("key", "");
            if (key.isEmpty()) continue;
            if (dicePage != key.startsWith("dice/")) continue;
            if (!dicePage && !key.startsWith("game/")
                    && !NativeTaskCatalog.isDailyGoldTask(task.getString("title", ""))) continue;
            if (taskList.getChildCount() > 0) taskList.addView(divider());
            taskList.addView(taskRow(task, key));
            visible++;
        }
        taskSummary.setText((dicePage ? "骰子任务" : "每日赚金币") + " · 共 " + visible + " 项");
        if (visible == 0) label(taskList, "暂无任务，请打开虎牙后刷新。", 13);
    }

    private LinearLayout taskRow(Bundle task, String key) {
        LinearLayout row = column();
        row.setPadding(0, dp(8), 0, dp(8));
        LinearLayout heading = new LinearLayout(activity);
        heading.setGravity(Gravity.CENTER_VERTICAL);
        heading.setOrientation(LinearLayout.HORIZONTAL);
        TextView title = new TextView(activity);
        title.setText(task.getString("title", "未命名任务"));
        title.setTextSize(15);
        title.setTextColor(activity.getColor(R.color.glass_text));
        title.setTypeface(null, Typeface.BOLD);
        title.setPadding(0, dp(6), dp(8), dp(6));
        heading.addView(title, new LinearLayout.LayoutParams(0, -2, 1));
        String status = task.getString("status", "");
        if (!key.startsWith("game/")) {
            Switch toggle = new Switch(activity);
            toggle.setContentDescription(title.getText());
            String setting = dicePage ? DiceTaskCatalog.switchKey(key) : NativeTaskCatalog.switchKey(key);
            boolean unsupported = !dicePage && "暂不支持".equals(status);
            toggle.setChecked(!unsupported && prefs.getBoolean(setting, !dicePage));
            toggle.setEnabled(!unsupported);
            toggle.setOnCheckedChangeListener((button, enabled) -> {
                if (prefs != null) saveSetting(setting, enabled);
            });
            heading.addView(toggle);
        }
        row.addView(heading);

        int color = ("已领取".equals(status) || "可领奖".equals(status))
                ? R.color.success_green
                : ("可自动执行".equals(status) ? R.color.huya_accent : R.color.glass_secondary);
        TextView statusView = label(row, status, 12);
        statusView.setTextColor(activity.getColor(color));
        statusView.setTypeface(null, Typeface.BOLD);
        TextView detail = label(row, task.getString("detail", ""), 13);
        detail.setTextColor(activity.getColor(R.color.glass_secondary));
        return row;
    }

    private View divider() {
        View divider = new View(activity);
        divider.setBackgroundColor(activity.getColor(R.color.glass_card_stroke));
        divider.setLayoutParams(new LinearLayout.LayoutParams(-1, dp(1)));
        return divider;
    }

    private boolean showInterval() {
        String saved;
        try { saved = prefs.getString(GlassSettings.KEY_TASK_INTERVAL, "30"); }
        catch (ClassCastException invalid) { saved = ""; }
        String seconds = Integer.toString(NativeTaskCatalog.configuredIntervalSeconds(prefs.getAll().get(GlassSettings.KEY_TASK_INTERVAL)));
        if (!seconds.equals(saved) && !saveSetting(GlassSettings.KEY_TASK_INTERVAL, seconds)) return false;
        interval.setText("任务执行间隔 · " + seconds + " 秒");
        return true;
    }

    private void editInterval() {
        EditText input = new EditText(activity);
        input.setInputType(InputType.TYPE_CLASS_NUMBER);
        input.setTextColor(activity.getColor(R.color.glass_text));
        if (prefs == null) return;
        input.setText(Integer.toString(NativeTaskCatalog.configuredIntervalSeconds(prefs.getAll().get(GlassSettings.KEY_TASK_INTERVAL))));
        input.setSelectAllOnFocus(true);
        int pad = dp(20);
        input.setPadding(pad, pad, pad, pad);
        AlertDialog dialog = new AlertDialog.Builder(activity)
                .setTitle("任务执行间隔（20–600 秒）").setView(input)
                .setNegativeButton("取消", null).setPositiveButton("保存", null).create();
        dialog.setOnShowListener(ignored -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(view -> {
            if (prefs == null) { dialog.dismiss(); return; }
            try {
                int seconds = NativeTaskCatalog.intervalSeconds(input.getText().toString());
                if (saveSetting(GlassSettings.KEY_TASK_INTERVAL, Integer.toString(seconds))) {
                    showInterval(); dialog.dismiss();
                }
            } catch (IllegalArgumentException failure) { input.setError("请填写 20–600 之间的整数秒数"); }
        }));
        dialog.show();
    }

    private Switch toggle(LinearLayout root, String title, String key) {
        Switch view = new Switch(activity);
        view.setText(title);
        view.setPadding(0, dp(10), 0, dp(10));
        view.setEnabled(false);
        view.setOnCheckedChangeListener((button, enabled) -> {
            if (!syncing && prefs != null) {
                if (!saveSetting(key, enabled)) {
                    syncing = true;
                    try { view.setChecked(!enabled); }
                    finally { syncing = false; }
                }
            }
        });
        root.addView(view);
        return view;
    }

    private Map<Long, Integer> rooms() {
        return new LinkedHashMap<>(AutomationRules.parse(
                prefs.getString(GlassSettings.KEY_GIFT_ROOMS, "")));
    }

    private void renderRooms() {
        roomList.removeAllViews();
        for (Map.Entry<Long, Integer> room : rooms().entrySet()) {
            LinearLayout row = column();
            String amount = room.getValue() == AutomationRules.ALL_FREE_GRAIN
                    ? "赠送剩余免费虎粮" : "每天 " + room.getValue() + " 个免费虎粮";
            label(row, "直播间 " + room.getKey() + " · " + amount, 15);
            button(row, "修改", view -> editRoom(room.getKey(), room.getValue()));
            button(row, "删除", view -> {
                Map<Long, Integer> values = rooms();
                values.remove(room.getKey());
                saveRooms(values);
            });
            roomList.addView(row);
        }
    }

    private void editRoom(Long oldRoom, Integer oldCount) {
        LinearLayout fields = column();
        fields.setPadding(dp(24), dp(12), dp(24), 0);
        EditText room = new EditText(activity);
        room.setHint("直播间房间号");
        room.setTextColor(activity.getColor(R.color.glass_text));
        room.setHintTextColor(activity.getColor(R.color.glass_secondary));
        room.setInputType(InputType.TYPE_CLASS_NUMBER);
        EditText count = new EditText(activity);
        count.setHint("每天赠送数量");
        count.setTextColor(activity.getColor(R.color.glass_text));
        count.setHintTextColor(activity.getColor(R.color.glass_secondary));
        count.setInputType(InputType.TYPE_CLASS_NUMBER);
        if (oldRoom != null) room.setText(oldRoom.toString());
        if (oldCount != null && oldCount != AutomationRules.ALL_FREE_GRAIN) count.setText(oldCount.toString());
        CheckBox all = new CheckBox(activity);
        all.setText("赠送剩余免费虎粮");
        all.setTextColor(activity.getColor(R.color.glass_text));
        all.setChecked(oldCount != null && oldCount == AutomationRules.ALL_FREE_GRAIN);
        count.setVisibility(all.isChecked() ? View.GONE : View.VISIBLE);
        all.setOnCheckedChangeListener((button, checked) -> count.setVisibility(checked ? View.GONE : View.VISIBLE));
        fields.addView(room);
        fields.addView(all);
        fields.addView(count);
        label(fields, "仅可为一个直播间启用。固定数量的房间先执行，剩余免费虎粮最后送出。", 13);
        AlertDialog dialog = new AlertDialog.Builder(activity).setTitle("免费虎粮赠送")
                .setView(fields).setNegativeButton("取消", null)
                .setPositiveButton("保存", null).create();
        dialog.setOnShowListener(ignored -> dialog.getButton(AlertDialog.BUTTON_POSITIVE)
                .setOnClickListener(view -> {
                    if (prefs == null) { dialog.dismiss(); return; }
                    try {
                        Map<Long, Integer> values = rooms();
                        Map<Long, Integer> single = AutomationRules.parse(
                                room.getText().toString() + "=" + (all.isChecked() ? "all" : count.getText()));
                        long id = single.keySet().iterator().next();
                        if (values.containsKey(id) && !Long.valueOf(id).equals(oldRoom)) {
                            throw new IllegalArgumentException("该直播间已添加");
                        }
                        if (oldRoom != null) values.remove(oldRoom);
                        if (all.isChecked() && values.containsValue(AutomationRules.ALL_FREE_GRAIN)) {
                            Toast.makeText(activity, "已有直播间设置赠送剩余免费虎粮", Toast.LENGTH_SHORT).show();
                            return;
                        }
                        values.putAll(single);
                        if (saveRooms(values)) dialog.dismiss();
                    } catch (IllegalArgumentException failure) {
                        Toast.makeText(activity, "请填写有效且不重复的房间号和正整数数量", Toast.LENGTH_SHORT).show();
                    }
                }));
        dialog.show();
    }

    private boolean saveRooms(Map<Long, Integer> values) {
        if (prefs == null) return false;
        StringBuilder text = new StringBuilder();
        for (Map.Entry<Long, Integer> room : values.entrySet()) {
            text.append(room.getKey()).append('=').append(AutomationRules.savedCount(room.getValue())).append('\n');
        }
        if (!saveSetting(GlassSettings.KEY_GIFT_ROOMS, text.toString())) return false;
        renderRooms();
        return true;
    }

    private LinearLayout column() {
        LinearLayout view = new LinearLayout(activity);
        view.setOrientation(LinearLayout.VERTICAL);
        return view;
    }

    private TextView label(LinearLayout parent, String text, int size) {
        TextView view = new TextView(activity);
        view.setText(text);
        view.setTextSize(size);
        view.setTextColor(activity.getColor(size <= 13 ? R.color.glass_secondary : R.color.glass_text));
        view.setLineSpacing(dp(2), 1f);
        view.setPadding(0, dp(4), 0, dp(10));
        parent.addView(view);
        return view;
    }

    private Button button(LinearLayout parent, String text, View.OnClickListener listener) {
        Button view = new Button(activity, null, 0, R.style.Label_Action);
        view.setText(text);
        view.setTextSize(14);
        view.setAllCaps(false);
        boolean delete = "删除".equals(text);
        view.setBackgroundResource(delete ? R.drawable.glass_card : R.drawable.soft_button);
        view.setTextColor(activity.getColor(delete ? R.color.glass_secondary : R.color.huya_accent));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2);
        params.topMargin = dp(6);
        params.bottomMargin = dp(4);
        view.setLayoutParams(params);
        view.setOnClickListener(listener);
        parent.addView(view);
        return view;
    }

    private int dp(int value) { return Math.round(value * activity.getResources().getDisplayMetrics().density); }
}
