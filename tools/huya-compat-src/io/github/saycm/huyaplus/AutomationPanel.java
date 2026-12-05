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
    private SharedPreferences prefs;
    private LinearLayout roomList;
    private Switch sign;
    private Switch gift;
    private Switch nativeTasks;
    private Switch backgroundGames;
    private Switch dailyGames;
    private Switch redPackets;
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
            label(root, "只静音模块独立后台窗口里的视频和小游戏，不影响直播及前台手动播放。默认开启；运行中的任务也会同步开关。", 13);
            nativeTasks = toggle(root, "每日赚金币自动任务", GlassSettings.KEY_NATIVE_TASKS);
            label(root, "打开虎牙后按整点复核金币任务；预约按活动状态处理，跨日继续查询。", 13);
            backgroundGames = toggle(root, "小游戏后台运行（实验）", GlassSettings.KEY_BACKGROUND_GAMES);
            label(root, "开启后，从虎牙正常入口打开的内置小游戏尝试在独立后台窗口运行，单次最多5分钟。修改后重启虎牙；完成情况请回任务中心核对，当前不自动领奖。游戏可能需要交互，声音由上方静音开关控制。已有后台小游戏运行时，不再打开第二个。", 13);
            dailyGames = toggle(root, "每日小游戏金币任务（实验）", GlassSettings.KEY_DAILY_GAMES);
            label(root, "自动试玩已适配的虎牙内置游戏，补足服务端累计目标（通常8款），确认达标后领取奖励。微信小游戏和其他App跳过，声音由上方静音开关控制。修改后重启虎牙生效。", 13);
            redPackets = toggle(root, "广告红包自动领取（实验）", GlassSettings.KEY_AUTO_RED_PACKETS);
            label(root, "跳过视频，调用原生领奖接口后复核红包状态。确认领取后至少间隔10秒处理下一包；失败或待确认时停止，不重复提交。修改后重启虎牙。", 13);
            videoCoins = toggle(root, "视频金币后台自动领取", GlassSettings.KEY_VIDEO_COINS);
            label(root, "开启后在隐藏窗口以最低固定画质播放，每条视频15秒后切换下一条，按服务端进度逐档领取，直到全部宝箱完成。需要Root并消耗流量，声音由上方静音开关控制；每个窗口最多5分钟，释放后自动重建，全流程最多8小时且限当日。网络、省电和锁屏可能影响执行；修改后强制停止并重开虎牙。", 13);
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
        label(root, "每日自动任务", 19);
        label(root, "每天首次打开虎牙、登录就绪后在后台执行，不切换直播间。", 14);
        taskReminder = toggle(root, "任务执行提醒", GlassSettings.KEY_TASK_REMINDER);
        label(root, "默认开启。底部小气泡显示当前任务、执行进度和结果，自动消失；关闭仅隐藏提示，任务仍正常运行。", 13);
        sign = toggle(root, "已有粉丝牌自动打卡和领虎粮", GlassSettings.KEY_AUTO_SIGN);
        gift = toggle(root, "指定直播间赠送免费虎粮", GlassSettings.KEY_AUTO_GIFT);
        label(root, "只使用免费库存；不足时跳过，不购买。修改后请强制停止虎牙再打开。", 13);
        roomList = column();
        root.addView(roomList);
        add = button(root, "添加直播间", view -> editRoom(null, null));
        add.setEnabled(false);
        label(root, "虎牙任务中心", 19);
        button(root, "骰子任务", view -> openTasks(TaskSettingsActivity.DICE));
        button(root, "每日赚金币", view -> openTasks(TaskSettingsActivity.DAILY));
        interval = button(root, "任务执行间隔 · 30 秒", view -> editInterval());
        interval.setEnabled(false);
        label(root, "任务中心串行处理，收到回执后再等待设定间隔；超时或安全校验时停止本轮。", 13);
        button(root, "查看任务日志", view ->
                activity.startActivity(new Intent(activity, TaskLogActivity.class)));
    }

    private void openTasks(String group) {
        activity.startActivity(new Intent(activity, TaskSettingsActivity.class)
                .putExtra(TaskSettingsActivity.GROUP, group));
    }

    void onRemoteConnected(SharedPreferences remote) {
            prefs = remote;
            if (remote == null) {
                for (View control : new View[]{sign, gift, nativeTasks, dice, diceMissions,
                        welfareSign, backgroundGames, dailyGames, redPackets, videoCoins, videoCoinButton, backgroundMediaMute, taskReminder, add, interval, refreshTasks}) {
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
            if (videoCoins != null) videoCoins.setEnabled(true);
            if (videoCoinButton != null) videoCoinButton.setEnabled(true);
            if (backgroundMediaMute != null) backgroundMediaMute.setEnabled(true);
            if (taskReminder != null) taskReminder.setEnabled(true);
            if (dice != null) dice.setEnabled(true);
            if (diceMissions != null) diceMissions.setEnabled(true);
            if (welfareSign != null) welfareSign.setEnabled(true);
            if (interval != null) { interval.setEnabled(true); showInterval(); }
            if (refreshTasks != null) { refreshTasks.setEnabled(true); syncTasks(); }
            if (roomList != null) renderRooms();
    }

    void destroy() {
        if (taskObserver != null) activity.getContentResolver().unregisterContentObserver(taskObserver);
        handler.removeCallbacksAndMessages(null);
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
            String setting = dicePage ? DiceTaskCatalog.switchKey(key) : NativeTaskCatalog.switchKey(key);
            boolean unsupported = !dicePage && "暂不支持".equals(status);
            toggle.setChecked(!unsupported && prefs.getBoolean(setting, !dicePage));
            toggle.setEnabled(!unsupported);
            toggle.setOnCheckedChangeListener((button, enabled) -> {
                if (prefs != null) prefs.edit().putBoolean(setting, enabled).apply();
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
        divider.setBackgroundColor(0x1F7C6AF0);
        divider.setLayoutParams(new LinearLayout.LayoutParams(-1, dp(1)));
        return divider;
    }

    private void showInterval() {
        interval.setText("任务执行间隔 · " + prefs.getString(GlassSettings.KEY_TASK_INTERVAL, "30") + " 秒");
    }

    private void editInterval() {
        EditText input = new EditText(activity);
        input.setInputType(InputType.TYPE_CLASS_NUMBER);
        input.setTextColor(activity.getColor(R.color.glass_text));
        input.setText(prefs.getString(GlassSettings.KEY_TASK_INTERVAL, "30"));
        input.setSelectAllOnFocus(true);
        int pad = dp(20);
        input.setPadding(pad, pad, pad, pad);
        AlertDialog dialog = new AlertDialog.Builder(activity, android.R.style.Theme_Material_Light_Dialog_Alert)
                .setTitle("任务执行间隔（5–600 秒）").setView(input)
                .setNegativeButton("取消", null).setPositiveButton("保存", null).create();
        dialog.setOnShowListener(ignored -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(view -> {
            if (prefs == null) { dialog.dismiss(); return; }
            try {
                int seconds = NativeTaskCatalog.intervalSeconds(input.getText().toString());
                prefs.edit().putString(GlassSettings.KEY_TASK_INTERVAL, Integer.toString(seconds)).apply();
                showInterval(); dialog.dismiss();
            } catch (IllegalArgumentException failure) { input.setError("请填写 5–600 之间的整数秒数"); }
        }));
        dialog.show();
    }

    private Switch toggle(LinearLayout root, String title, String key) {
        Switch view = new Switch(activity);
        view.setText(title);
        view.setTextColor(activity.getColor(R.color.glass_text));
        view.setTextSize(15);
        view.setPadding(0, dp(16), 0, dp(16));
        view.setEnabled(false);
        view.setOnCheckedChangeListener((button, enabled) -> {
            if (!syncing && prefs != null) {
                SharedPreferences.Editor editor = prefs.edit().putBoolean(key, enabled);
                if (GlassSettings.KEY_DAILY_GAMES.equals(key) && prefs.getBoolean(key, false) != enabled) {
                    editor.putString(GlassSettings.KEY_DAILY_GAMES_EPOCH, java.util.UUID.randomUUID().toString());
                }
                editor.apply();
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
        AlertDialog dialog = new AlertDialog.Builder(activity,
                android.R.style.Theme_Material_Light_Dialog_Alert).setTitle("免费虎粮赠送")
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
                        saveRooms(values);
                        dialog.dismiss();
                    } catch (IllegalArgumentException failure) {
                        Toast.makeText(activity, "请填写有效且不重复的房间号和正整数数量", Toast.LENGTH_SHORT).show();
                    }
                }));
        dialog.show();
    }

    private void saveRooms(Map<Long, Integer> values) {
        if (prefs == null) return;
        StringBuilder text = new StringBuilder();
        for (Map.Entry<Long, Integer> room : values.entrySet()) {
            text.append(room.getKey()).append('=').append(AutomationRules.savedCount(room.getValue())).append('\n');
        }
        prefs.edit().putString(GlassSettings.KEY_GIFT_ROOMS, text.toString()).apply();
        renderRooms();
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
        view.setTextColor(activity.getColor(R.color.glass_text));
        view.setPadding(0, dp(10), 0, dp(10));
        parent.addView(view);
        return view;
    }

    private Button button(LinearLayout parent, String text, View.OnClickListener listener) {
        Button view = new Button(activity);
        view.setText(text);
        view.setTextSize(14);
        view.setAllCaps(false);
        boolean delete = "删除".equals(text);
        view.setBackgroundResource(delete ? R.drawable.glass_card : R.drawable.accent_button);
        view.setTextColor(activity.getColor(delete ? R.color.glass_secondary : R.color.hero_text));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, dp(46));
        params.topMargin = dp(10);
        view.setLayoutParams(params);
        view.setOnClickListener(listener);
        parent.addView(view);
        return view;
    }

    private int dp(int value) { return Math.round(value * activity.getResources().getDisplayMetrics().density); }
}
