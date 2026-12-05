package io.github.saycm.huyaplus;

import android.app.Activity;
import android.app.Application;
import android.content.SharedPreferences;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewConfiguration;
import android.widget.FrameLayout;
import android.widget.TextView;
import android.widget.Toast;
import java.lang.ref.WeakReference;

/** Local-test control attached only to Huya's primary foreground window. */
final class VideoCoinTestButton {
    private static final VideoCoinTestButton INSTANCE = new VideoCoinTestButton();
    private final Handler main = new Handler(Looper.getMainLooper());
    private WeakReference<Activity> owner = new WeakReference<>(null);
    private FrameLayout parent;
    private TextView button;
    private NativeTaskAutomation tasks;
    private SharedPreferences prefs;
    private float horizontal = 1f, vertical = 0.58f;
    private final Runnable tick = new Runnable() {
        public void run() {
            if (button == null) return;
            if (!enabled()) { hide(); return; }
            update();
            position();
            main.postDelayed(this, 1000);
        }
    };

    static void onResume(Activity activity, NativeTaskAutomation tasks, SharedPreferences prefs) {
        if ("com.duowan.kiwi".equals(Application.getProcessName())
                && activity.getWindowManager().getDefaultDisplay().getDisplayId() == 0) {
            INSTANCE.prefs = prefs;
            if (INSTANCE.enabled()) INSTANCE.show(activity, tasks);
            else INSTANCE.hide();
        }
    }

    static void onPause(Activity activity) {
        if (INSTANCE.owner.get() == activity) INSTANCE.hide();
    }

    private void show(Activity activity, NativeTaskAutomation automation) {
        if (owner.get() == activity && button != null) return;
        hide();
        owner = new WeakReference<>(activity);
        tasks = automation;
        activity.getWindow().getDecorView().post(() -> {
            if (owner.get() != activity || button != null || !enabled()
                    || activity.isFinishing() || activity.isDestroyed()) return;
            View content = activity.findViewById(android.R.id.content);
            if (!(content instanceof FrameLayout)) return;
            parent = (FrameLayout) content;
            button = new TextView(activity);
            button.setTextSize(11);
            button.setTextColor(0xFFF7F8FC);
            button.setGravity(Gravity.CENTER);
            button.setSingleLine(true);
            button.setIncludeFontPadding(false);
            button.setPadding(dp(8), 0, dp(8), 0);
            GradientDrawable background = new GradientDrawable();
            background.setColor(0xED292539);
            background.setCornerRadius(dp(20));
            background.setStroke(dp(1), 0xFFBFAAFF);
            button.setBackground(background);
            button.setElevation(dp(6));
            button.setContentDescription("视频金币测试：点击开始，可拖动位置");
            button.setOnClickListener(view -> {
                if (!enabled() || tasks == null || tasks.videoTestRunning()) return;
                String result = tasks.startVideoTest();
                update();
                Toast.makeText(activity, result, Toast.LENGTH_SHORT).show();
            });
            int slop = ViewConfiguration.get(activity).getScaledTouchSlop();
            button.setOnTouchListener(new View.OnTouchListener() {
                float downX, downY, startX, startY;
                boolean dragged;
                public boolean onTouch(View view, MotionEvent event) {
                    if (parent == null || button == null) return false;
                    int action = event.getActionMasked();
                    if (action == MotionEvent.ACTION_DOWN) {
                        downX = event.getRawX(); downY = event.getRawY();
                        startX = button.getX(); startY = button.getY(); dragged = false;
                        parent.requestDisallowInterceptTouchEvent(true);
                    } else if (action == MotionEvent.ACTION_MOVE) {
                        float dx = event.getRawX() - downX, dy = event.getRawY() - downY;
                        dragged |= dx * dx + dy * dy > slop * slop;
                        if (dragged) {
                            horizontal = clamp((startX + dx) / Math.max(1, parent.getWidth() - button.getWidth()));
                            vertical = clamp((startY + dy) / Math.max(1, parent.getHeight() - button.getHeight()));
                            position();
                        }
                    } else if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
                        parent.requestDisallowInterceptTouchEvent(false);
                        if (action == MotionEvent.ACTION_UP && !dragged) button.performClick();
                    }
                    return true;
                }
            });
            parent.addView(button, new FrameLayout.LayoutParams(dp(112), dp(40), Gravity.TOP | Gravity.LEFT));
            button.bringToFront();
            main.post(tick);
        });
    }

    private void update() {
        if (button == null) return;
        boolean running = tasks != null && tasks.videoTestRunning();
        button.setText(running ? "视频金币运行中" : "测试视频金币");
        button.setEnabled(!running);
        button.setAlpha(running ? 0.65f : 1f);
    }

    private void position() {
        if (parent == null || button == null) return;
        button.setX(Math.max(0, parent.getWidth() - button.getWidth()) * horizontal);
        button.setY(Math.max(0, parent.getHeight() - button.getHeight()) * vertical);
    }

    private int dp(int value) {
        Activity activity = owner.get();
        return Math.round(value * (activity == null ? 1f : activity.getResources().getDisplayMetrics().density));
    }

    private static float clamp(float value) { return Math.max(0, Math.min(1, value)); }

    private boolean enabled() {
        try { return prefs != null && prefs.getBoolean(GlassSettings.KEY_VIDEO_COIN_BUTTON, false); }
        catch (RuntimeException failure) { return false; }
    }

    private void hide() {
        main.removeCallbacks(tick);
        if (parent != null && button != null) parent.removeView(button);
        button = null; parent = null; tasks = null;
        owner.clear();
    }
}
