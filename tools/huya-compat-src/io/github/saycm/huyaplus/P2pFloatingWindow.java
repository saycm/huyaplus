package io.github.saycm.huyaplus;

import android.app.Activity;
import android.app.Application;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.TrafficStats;
import android.os.Handler;
import android.os.Looper;
import android.os.Process;
import android.os.SystemClock;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import java.lang.ref.WeakReference;
import java.util.Locale;

final class P2pFloatingWindow {
    private static final P2pFloatingWindow INSTANCE = new P2pFloatingWindow();
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final P2pReadout readout = new P2pReadout();
    private final P2pReadout appReadout = new P2pReadout();
    private WeakReference<Activity> owner = new WeakReference<>(null);
    private FrameLayout parent;
    private LinearLayout panel;
    private TextView status;
    private TextView rate;
    private TextView total;
    private TextView sdkRate;
    private TextView sdkTotal;
    private Button toggle;
    private float horizontal = 1f;
    private float vertical = 0.16f;
    private final Runnable tick = new Runnable() {
        public void run() {
            if (panel == null) return;
            update();
            position();
            handler.postDelayed(this, 1000);
        }
    };

    static void onResume(Activity activity) {
        if ("com.duowan.kiwi".equals(Application.getProcessName())) INSTANCE.show(activity);
    }

    static void onPause(Activity activity) {
        if (INSTANCE.owner.get() == activity) INSTANCE.hide();
    }

    private void show(Activity activity) {
        if (owner.get() == activity && panel != null) return;
        hide();
        owner = new WeakReference<>(activity);
        activity.getWindow().getDecorView().post(() -> {
            if (owner.get() != activity || panel != null || activity.isFinishing() || activity.isDestroyed()) return;
            View content = activity.findViewById(android.R.id.content);
            if (!(content instanceof FrameLayout)) return;
            parent = (FrameLayout) content;
            panel = new LinearLayout(activity);
            panel.setOrientation(LinearLayout.VERTICAL);
            panel.setPadding(dp(8), dp(4), dp(8), dp(6));
            GradientDrawable background = new GradientDrawable();
            background.setColor(0xF21E2130);
            background.setCornerRadius(dp(10));
            background.setStroke(dp(1), 0xFF596078);
            panel.setBackground(background);
            panel.setContentDescription("上传观察悬浮窗。虎牙总上行来自系统 UID 计数，包含同 UID 的各进程、普通请求和回环等流量，不代表全部手机流量或纯 P2P。适配 P2P 只统计已接入的 SDK 提交字节，零值不能证明没有其他 P2P 上传。");

            LinearLayout title = new LinearLayout(activity);
            title.setGravity(Gravity.CENTER_VERTICAL);
            TextView name = text(activity, "上传观察", 11, 0xFFF7F8FC);
            name.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
            title.addView(name, new LinearLayout.LayoutParams(0, dp(24), 1));
            status = text(activity, "等待播放器", 10, 0xFFCCD0DD);
            title.addView(status);
            title.setContentDescription("拖动 P2P 悬浮窗");
            title.setOnTouchListener(new View.OnTouchListener() {
                float downX, downY, startX, startY;
                public boolean onTouch(View view, MotionEvent event) {
                    if (panel == null || parent == null) return false;
                    if (event.getActionMasked() == MotionEvent.ACTION_DOWN) {
                        downX = event.getRawX(); downY = event.getRawY();
                        startX = panel.getX(); startY = panel.getY();
                        parent.requestDisallowInterceptTouchEvent(true);
                    } else if (event.getActionMasked() == MotionEvent.ACTION_MOVE) {
                        float rangeX = Math.max(1, parent.getWidth() - panel.getWidth());
                        float rangeY = Math.max(1, parent.getHeight() - panel.getHeight());
                        horizontal = clamp((startX + event.getRawX() - downX) / rangeX);
                        vertical = clamp((startY + event.getRawY() - downY) / rangeY);
                        position();
                    } else if (event.getActionMasked() == MotionEvent.ACTION_UP
                            || event.getActionMasked() == MotionEvent.ACTION_CANCEL) {
                        parent.requestDisallowInterceptTouchEvent(false);
                    }
                    return true;
                }
            });
            panel.addView(title);
            rate = text(activity, "总上行 — KiB/s", 13, 0xFFF7F8FC);
            rate.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
            panel.addView(rate);
            total = text(activity, "本次监测：—", 10, 0xFFCCD0DD);
            panel.addView(total);
            sdkRate = text(activity, "适配P2P — KiB/s", 11, 0xFFF7F8FC);
            panel.addView(sdkRate);
            sdkTotal = text(activity, "SDK 累计：—", 10, 0xFFCCD0DD);
            LinearLayout.LayoutParams totalLayout = new LinearLayout.LayoutParams(-1, -2);
            totalLayout.bottomMargin = dp(4);
            panel.addView(sdkTotal, totalLayout);
            toggle = new Button(activity);
            toggle.setAllCaps(false);
            toggle.setTextSize(11);
            toggle.setPadding(0, 0, 0, 0);
            toggle.setMinHeight(0);
            toggle.setMinimumHeight(0);
            toggle.setTextColor(0xFF202234);
            GradientDrawable action = new GradientDrawable();
            action.setColor(0xFFC2B5FF);
            action.setCornerRadius(dp(6));
            toggle.setBackground(action);
            toggle.setOnClickListener(view -> {
                long[] before = NativeP2pGuard.read();
                if (!NativeP2pGuard.setBlocked(before[1] == 0)) {
                    Toast.makeText(activity, "P2P 接口未就绪，未切换", Toast.LENGTH_SHORT).show();
                }
                long[] after = NativeP2pGuard.read();
                readout.resetWindow(bytes(after), SystemClock.elapsedRealtime());
                update();
            });
            panel.addView(toggle, new LinearLayout.LayoutParams(-1, dp(36)));
            parent.addView(panel, new FrameLayout.LayoutParams(dp(148), -2, Gravity.TOP | Gravity.LEFT));
            panel.bringToFront();
            panel.addOnLayoutChangeListener((view, l, t, r, b, oldL, oldT, oldR, oldB) -> {
                if (panel == view) position();
            });
            readout.resetWindow(-1, SystemClock.elapsedRealtime());
            handler.post(tick);
        });
    }

    private void update() {
        long[] state = NativeP2pGuard.read();
        boolean ready = state[0] == 2;
        boolean blocking = ready && state[2] != 0;
        status.setText(!ready ? (state[0] < 0 ? "接口未匹配" : "等待播放器")
                : blocking ? "停用模式" : "原始模式");
        status.setTextColor(blocking ? 0xFF75E1AD : 0xFFCCD0DD);
        toggle.setEnabled(ready);
        toggle.setAlpha(ready ? 1f : 0.5f);
        toggle.setText(blocking ? "恢复P2P" : "停用P2P");
        long sent = bytes(state);
        long now = SystemClock.elapsedRealtime();
        appReadout.sample(TrafficStats.getUidTxBytes(Process.myUid()), now);
        double appSpeed = appReadout.bytesPerSecond();
        rate.setText(Double.isNaN(appSpeed) ? "总上行 — KiB/s"
                : String.format(Locale.ROOT, "总上行 %.2f KiB/s", appSpeed / 1024));
        long appSent = appReadout.bytesSinceReset();
        total.setText(appSent < 0 ? "本次监测：不可用"
                : String.format(Locale.ROOT, "本次监测：%.2f MiB", appSent / 1048576.0));
        readout.sample(sent, now);
        double speed = readout.bytesPerSecond();
        sdkRate.setText(Double.isNaN(speed) ? "适配P2P — KiB/s"
                : String.format(Locale.ROOT, "适配P2P %.2f KiB/s", speed / 1024));
        sdkTotal.setText(sent < 0 ? "SDK 累计：未就绪"
                : String.format(Locale.ROOT, "SDK 累计：%.2f MiB", sent / 1048576.0));
    }

    private static long bytes(long[] state) {
        return state.length > 20 && state[0] == 2
                ? state[8] + state[11] + state[14] + state[17] + state[20] : -1;
    }

    private void position() {
        if (panel == null || parent == null) return;
        panel.setX(horizontal * Math.max(0, parent.getWidth() - panel.getWidth()));
        panel.setY(vertical * Math.max(0, parent.getHeight() - panel.getHeight()));
    }

    private void hide() {
        handler.removeCallbacks(tick);
        if (panel != null && panel.getParent() instanceof ViewGroup)
            ((ViewGroup) panel.getParent()).removeView(panel);
        owner.clear();
        parent = null;
        panel = null;
        status = null;
        rate = null;
        total = null;
        sdkRate = null;
        sdkTotal = null;
        toggle = null;
    }

    private TextView text(Activity activity, String value, int size, int color) {
        TextView view = new TextView(activity);
        view.setText(value);
        view.setTextSize(size);
        view.setTextColor(color);
        view.setGravity(Gravity.CENTER_VERTICAL);
        view.setSingleLine(true);
        return view;
    }

    private int dp(int value) {
        Activity activity = owner.get();
        return Math.round(value * (activity == null ? 1 : activity.getResources().getDisplayMetrics().density));
    }

    private static float clamp(float value) { return Math.max(0, Math.min(1, value)); }
}
