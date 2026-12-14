package io.github.saycm.huyaplus;

import android.app.ActivityManager;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.text.TextUtils;
import android.view.Gravity;
import android.widget.TextView;
import android.widget.Toast;

import java.util.LinkedHashMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Compact task feedback. Only task titles and explicitly extracted counters leave the journal. */
final class TaskReminder {
    private final Context context;
    private final SharedPreferences prefs;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final LinkedHashMap<String, String> pending = new LinkedHashMap<>();
    private final LinkedHashMap<String, Long> recent = new LinkedHashMap<>();
    private final Runnable drain = this::showNext;
    private Toast current;
    private long shownAt = -1;

    TaskReminder(Context context, SharedPreferences prefs) {
        this.context = context.getApplicationContext();
        this.prefs = prefs;
    }

    void event(String task, String target, String state, String detail) {
        String status = status(state);
        if (status.isEmpty() || task == null || task.trim().isEmpty()) return;
        String title = task;
        // Only these producers use target as a public task title. Gift/badge targets contain identities.
        if (("每日赚金币".equals(task) || "骰子任务".equals(task) || "小游戏任务".equals(task))
                && target != null && !target.trim().isEmpty()
                && !Pattern.compile("(?i)https?://|uid|token|直播间|账号|\\d{5,}|[@=]").matcher(target).find()) {
            title = target;
        }
        if ("视频金币后台自动领取".equals(title)) title = "视频金币";
        title = title.trim().replaceAll("[\\r\\n\\t]+", " ");
        int end = title.offsetByCodePoints(0, Math.min(16, title.codePointCount(0, title.length())));
        String label = title.substring(0, end);
        String progress = "";
        if (detail != null) {
            // Never display raw diagnostics, URLs, room numbers or account data.
            Matcher count = Pattern.compile("第\\s*(\\d{1,3})\\s*(?:/\\s*(\\d{1,3})\\s*)?(个红包|档|次)").matcher(detail);
            if (count.find()) progress = "第" + count.group(1)
                    + (count.group(2) == null ? "" : "/" + count.group(2))
                    + ("个红包".equals(count.group(3)) ? "个" : count.group(3)) + " · ";
            if ("等待".equals(state)) {
                Matcher wait = Pattern.compile("等待\\s*(\\d{1,5})\\s*秒").matcher(detail);
                if (wait.find()) status = "等待" + wait.group(1) + "秒";
            }
        }
        String message = label + " · " + progress + status;
        try { main.post(() -> enqueue(task + "/" + label, message)); }
        catch (RuntimeException | LinkageError ignored) { }
    }

    private String status(String state) {
        if (state == null) return "";
        switch (state) {
            case "启动": return "启动中";
            case "运行": case "执行": return "执行中";
            case "复核": return "核对进度";
            case "计时中": return "后台计时";
            case "切换视频": case "已换片": return "切换视频";
            case "开始": case "等待": case "等待视频": case "更新窗口": case "已提交":
            case "收到回执": case "候选不足": case "全部处理": case "已达标": case "已复核": case "已领取": case "已打卡": case "成功":
            case "全部完成": case "结束": case "失败": case "停止": case "未执行":
            case "未完成": case "未确认": case "结果未确认": case "取消": return state;
            default: return "";
        }
    }

    private boolean enabled() {
        try {
            if (prefs != null && prefs.getBoolean(GlassSettings.KEY_TASK_REMINDER, true)) return true;
        } catch (RuntimeException | LinkageError ignored) {
            // An unavailable remote preference must also discard queued reminders and their timer.
        }
        pending.clear();
        main.removeCallbacks(drain);
        if (current != null) { current.cancel(); current = null; }
        return false;
    }

    private void enqueue(String title, String message) {
        try {
            if (!enabled()) return;
            Long last = recent.get(message);
            if (last != null && SystemClock.elapsedRealtime() - last < 12000) return;
            // Keep the newest pending phase per task while preserving order between different tasks.
            pending.put(title, message);
            if (pending.size() > 12) pending.remove(pending.keySet().iterator().next());
            main.removeCallbacks(drain);
            main.postDelayed(drain, shownAt < 0 ? 0
                    : Math.max(0, 1800 - (SystemClock.elapsedRealtime() - shownAt)));
        } catch (RuntimeException | LinkageError ignored) { }
    }

    private void showNext() {
        try {
            if (!enabled() || pending.isEmpty()) return;
            String message = pending.remove(pending.keySet().iterator().next());
            if (current != null) { current.cancel(); current = null; }
            current = toast(message);
            current.setGravity(Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL, 0, dp(60));
            current.show();
            shownAt = SystemClock.elapsedRealtime();
            recent.put(message, shownAt);
            if (recent.size() > 64) recent.remove(recent.keySet().iterator().next());
        } catch (RuntimeException | LinkageError ignored) {
            // A rejected window must never interrupt the underlying automatic task.
        } finally {
            if (!pending.isEmpty()) main.postDelayed(drain, 1800);
        }
    }

    @SuppressWarnings("deprecation")
    private Toast toast(String message) {
        if (Build.VERSION.SDK_INT >= 30) {
            ActivityManager.RunningAppProcessInfo process = new ActivityManager.RunningAppProcessInfo();
            ActivityManager.getMyMemoryState(process);
            // Android 11+ blocks custom Toasts from background apps. Retain visible system feedback there.
            if (process.importance > ActivityManager.RunningAppProcessInfo.IMPORTANCE_FOREGROUND)
                return Toast.makeText(context, message, Toast.LENGTH_SHORT);
        }
        TextView text = new TextView(context);
        text.setText(message);
        text.setTextSize(11);
        text.setTextColor(0xFFF5F1FF);
        text.setSingleLine(true);
        text.setEllipsize(TextUtils.TruncateAt.MIDDLE);
        text.setMaxWidth(dp(260));
        text.setIncludeFontPadding(false);
        text.setPadding(dp(8), dp(4), dp(8), dp(4));
        GradientDrawable background = new GradientDrawable();
        background.setColor(0xEB282335);
        background.setCornerRadius(dp(16));
        text.setBackground(background);
        Toast toast = new Toast(context);
        toast.setView(text);
        toast.setDuration(Toast.LENGTH_SHORT);
        return toast;
    }

    private int dp(int value) {
        return Math.round(value * context.getResources().getDisplayMetrics().density);
    }
}
