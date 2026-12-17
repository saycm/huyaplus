package io.github.saycm.huyaplus;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.widget.Toast;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.TextView;

public abstract class ModuleActivity extends Activity {
    private AlertDialog riskNotice;
    private GlassSettingsBridge.Connected settingsConnection;
    private Object connectionToken;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        GlassSettingsBridge.prepare(getApplicationContext());
    }

    protected final void connectSettings(GlassSettingsBridge.Connected listener) {
        disconnectSettings();
        Object token = new Object();
        connectionToken = token;
        settingsConnection = prefs -> runOnUiThread(() -> {
            if (connectionToken == token && !isFinishing() && !isDestroyed()) listener.onConnected(prefs);
        });
        GlassSettingsBridge.connect(settingsConnection);
    }

    private void disconnectSettings() {
        GlassSettingsBridge.disconnect(settingsConnection);
        settingsConnection = null;
        connectionToken = null;
    }

    @Override protected void onPause() {
        disconnectSettings();
        super.onPause();
    }

    @Override protected void onResume() {
        super.onResume();
        SharedPreferences consent = getSharedPreferences(RiskConsent.PREFS, MODE_PRIVATE);
        long version;
        try { version = getPackageManager().getPackageInfo(getPackageName(), 0).getLongVersionCode(); }
        catch (PackageManager.NameNotFoundException unavailable) { finish(); return; }
        if (RiskConsent.accepted(consent, version)) {
            if (riskNotice != null) riskNotice.dismiss();
            return;
        }
        if (riskNotice != null && riskNotice.isShowing()) return;
        View content = getLayoutInflater().inflate(R.layout.dialog_risk_notice, null);
        EditText input = content.findViewById(R.id.risk_notice_input);
        Button confirm = content.findViewById(R.id.risk_notice_confirm);
        TextView error = content.findViewById(R.id.risk_notice_error);
        riskNotice = new AlertDialog.Builder(this, R.style.LogDialog)
                .setView(content).setCancelable(false).create();
        riskNotice.setCanceledOnTouchOutside(false);
        content.findViewById(R.id.risk_notice_exit).setOnClickListener(view -> finishAffinity());
        input.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence s, int start, int before, int count) {
                boolean matches = RiskConsent.PHRASE.contentEquals(s);
                confirm.setEnabled(matches);
                confirm.setAlpha(matches ? 1f : 0.45f);
                error.setVisibility(View.GONE);
            }
            @Override public void afterTextChanged(Editable value) {}
        });
        confirm.setOnClickListener(view -> {
            if (RiskConsent.confirm(consent, version, input.getText().toString())) {
                boolean synced = GlassSettingsBridge.syncConsent();
                Toast.makeText(this, synced ? "确认已同步，请重新启动虎牙"
                        : "确认已保存，等待框架连接后同步；同步后请重新启动虎牙", Toast.LENGTH_LONG).show();
                riskNotice.dismiss();
            }
            else error.setVisibility(View.VISIBLE);
        });
        riskNotice.show();
    }

    @Override protected void onDestroy() {
        disconnectSettings();
        if (riskNotice != null) riskNotice.dismiss();
        super.onDestroy();
    }
}
