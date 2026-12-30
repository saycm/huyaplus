package io.github.saycm.huyaplus;

import android.app.AlertDialog;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Bundle;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.widget.Button;
import android.widget.TextView;

public final class GlassDashboardActivity extends ModuleActivity {
    private static final long DETECT_TIMEOUT_MS = 4000L;
    private Handler handler;
    private boolean frameworkLoaded;
    private boolean requestingRoot;
    private boolean supportedVersion;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (HuyaVersion.PACKAGE_NAME.equals(getCallingPackage())) {
            TaskLogProvider.saveLiveMenuCatalog(this, getIntent().getBundleExtra(LiveMenu.CATALOG));
        }
        setContentView(R.layout.activity_glass_dashboard);
        SystemBarInsets.apply(findViewById(android.R.id.content));
        DashboardGlass.apply(this);
        findViewById(R.id.hero_avatar).setClipToOutline(true);
        findViewById(R.id.app_avatar).setClipToOutline(true);

        TextView moduleVersion = findViewById(R.id.dashboard_version);
        try {
            String version = getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
            if (version == null || version.isEmpty()) moduleVersion.setVisibility(View.GONE);
            else moduleVersion.setText(getString(R.string.dashboard_version, version));
        } catch (PackageManager.NameNotFoundException failure) {
            moduleVersion.setVisibility(View.GONE);
        }

        Button details = (Button) findViewById(R.id.action_app);
        details.setText(R.string.action_detail);
        details.setOnClickListener(view ->
                startActivity(new Intent(this, AppDetailActivity.class)));
        findViewById(R.id.quick_customize).setOnClickListener(view -> openSettings(R.id.tab_customize));
        findViewById(R.id.quick_tasks).setOnClickListener(view -> openSettings(R.id.tab_tasks));
        findViewById(R.id.quick_daily).setOnClickListener(view -> startActivity(
                new Intent(this, TaskSettingsActivity.class)
                        .putExtra(TaskSettingsActivity.GROUP, TaskSettingsActivity.DAILY)));
        findViewById(R.id.quick_logs).setOnClickListener(view ->
                startActivity(new Intent(this, TaskLogActivity.class)));
        findViewById(R.id.guide_card).setOnClickListener(view -> new AlertDialog.Builder(this)
                .setTitle(R.string.guide_title)
                .setMessage(getString(R.string.guide_step_1) + "\n\n" + getString(R.string.guide_step_2)
                        + "\n\n" + getString(R.string.guide_step_3) + "\n\n" + getString(R.string.note_settings)
                        + "\n\n" + getString(R.string.note_playback))
                .setPositiveButton(android.R.string.ok, null).show());
        findViewById(R.id.action_authorize_root).setOnClickListener(view -> requestRoot());
        findViewById(R.id.appreciation_afdian).setOnClickListener(view ->
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(getString(R.string.afdian_url)))));
        findViewById(R.id.user_agreement_entry).setOnClickListener(view -> showUserAgreement());
        bindLink(R.id.community_channel_row, R.string.channel_url);
        bindLink(R.id.community_discussion_row, R.string.discussion_url);
    }

    private void showUserAgreement() {
        AlertDialog dialog = new AlertDialog.Builder(this, R.style.LogDialog)
                .setTitle(R.string.user_agreement_title)
                .setMessage(R.string.user_agreement_content)
                .setPositiveButton("关闭", null)
                .show();
        TextView message = dialog.findViewById(android.R.id.message);
        message.setTextSize(14);
        message.setTextColor(getColor(R.color.glass_secondary));
        message.setLineSpacing(getResources().getDisplayMetrics().density * 2, 1.12f);
        message.setTextIsSelectable(true);
    }

    private void openSettings(int tab) {
        startActivity(new Intent(this, AppDetailActivity.class).putExtra(AppDetailActivity.TAB, tab));
    }

    @Override protected void onResume() {
        super.onResume();
        try {
            Intent service = new Intent(this, TrustedGameService.class);
            if (Build.VERSION.SDK_INT >= 26) startForegroundService(service);
            else startService(service);
        } catch (RuntimeException ignored) { }
        if (handler != null) handler.removeCallbacksAndMessages(null);
        checkFrameworkState();
        String version = HuyaVersion.installed(this);
        supportedVersion = HuyaVersion.supports(version);
        TextView appStatus = findViewById(R.id.app_status);
        appStatus.setText(versionStatus(version));
        appStatus.setTextColor(getColor(supportedVersion ? R.color.success_green : R.color.glass_text));
        showRootStatus(false);
    }

    private void showRootStatus(boolean failed) {
        TextView status = findViewById(R.id.root_status);
        boolean authorized = RootAccess.verify(this);
        status.setText(!supportedVersion ? getString(R.string.root_version_required, HuyaVersion.SUPPORTED)
                : getString(requestingRoot ? R.string.root_checking
                : authorized ? R.string.root_configured
                : failed ? R.string.root_failed : R.string.root_required));
        Button action = findViewById(R.id.action_authorize_root);
        action.setText(requestingRoot ? R.string.root_waiting
                : authorized ? R.string.root_verify_again : R.string.root_authorize);
        action.setEnabled(supportedVersion && !requestingRoot);
        action.setAlpha(action.isEnabled() ? 1f : 0.5f);
    }

    private void requestRoot() {
        if (requestingRoot || !supportedVersion) return;
        requestingRoot = true;
        showRootStatus(false);
        new Thread(() -> {
            boolean granted = RootAccess.request(getApplicationContext());
            GlassSettingsBridge.syncRootGrant(getApplicationContext());
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed()) return;
                requestingRoot = false;
                showRootStatus(!granted);
            });
        }, "HuyaPlus-Root").start();
    }

    private void checkFrameworkState() {
        frameworkLoaded = false;
        setFrameworkStatus(false, false);
        connectSettings(remote -> runOnUiThread(() -> {
            if (isFinishing() || isDestroyed()) return;
            if (remote != null) GlassSettingsBridge.syncRootGrant(getApplicationContext());
            frameworkLoaded = remote != null;
            setFrameworkStatus(remote != null, remote == null);
        }));
        handler = new Handler(Looper.getMainLooper());
        handler.postDelayed(() -> runOnUiThread(
                () -> setFrameworkStatus(false, true)), DETECT_TIMEOUT_MS);
    }

    private void setFrameworkStatus(boolean loaded, boolean timedOut) {
        if (loaded) {
            frameworkLoaded = true;
        }
        if (timedOut && frameworkLoaded) {
            return;
        }
        TextView primary = (TextView) findViewById(R.id.status_primary);
        TextView secondary = (TextView) findViewById(R.id.status_secondary);
        View dot = findViewById(R.id.status_dot);
        if (loaded) {
            primary.setText(R.string.status_ok);
            secondary.setText(R.string.status_loaded);
            dot.setBackgroundResource(R.drawable.status_dot);
        } else if (timedOut) {
            primary.setText(R.string.status_not_loaded);
            secondary.setText(R.string.status_not_loaded_hint);
            dot.setBackgroundResource(R.drawable.status_dot_gray);
        } else {
            primary.setText(R.string.status_checking);
            secondary.setText(R.string.status_connecting);
            dot.setBackgroundResource(R.drawable.status_dot_gray);
        }
    }

    @Override protected void onPause() {
        if (handler != null) handler.removeCallbacksAndMessages(null);
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        if (handler != null) {
            handler.removeCallbacksAndMessages(null);
        }
        super.onDestroy();
    }

    private String versionStatus(String version) {
        if (version == null) return getString(R.string.app_missing);
        if (HuyaVersion.interfaceOnly(version)) return getString(R.string.app_partial_version, version);
        if (supportedVersion) return getString(R.string.app_supported_version, version);
        if (version.isEmpty()) return getString(R.string.app_unknown_version);
        return getString(R.string.app_unsupported_version, version);
    }

    private void bindLink(int id, int url) {
        TextView row = findViewById(id);
        android.graphics.drawable.Drawable[] icons = row.getCompoundDrawablesRelative();
        int size = Math.round(getResources().getDisplayMetrics().density * 28);
        icons[0].setBounds(0, 0, size, size);
        row.setCompoundDrawablesRelative(icons[0], null, icons[2], null);
        row.setOnClickListener(view -> {
            Intent intent = new Intent(Intent.ACTION_VIEW,
                    Uri.parse(getString(url)));
            startActivity(intent);
        });
    }
}
