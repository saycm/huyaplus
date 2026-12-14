package io.github.saycm.huyaplus;

import android.app.Activity;
import android.os.Bundle;
import android.widget.Switch;
import android.widget.Toast;

public final class ModulePreferencesActivity extends Activity {
    private Switch hideIcon;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        setContentView(R.layout.activity_module_preferences);
        SystemBarInsets.apply(findViewById(android.R.id.content));
        findViewById(R.id.module_preferences_back).setOnClickListener(view -> finish());
        hideIcon = findViewById(R.id.switch_hide_launcher_icon);
        hideIcon.setChecked(LauncherIcon.hidden(this));
        hideIcon.setOnCheckedChangeListener((button, hidden) -> {
            try {
                LauncherIcon.setHidden(this, hidden);
            } catch (RuntimeException failure) {
                hideIcon.setChecked(LauncherIcon.hidden(this));
                Toast.makeText(this, R.string.hide_launcher_icon_failed, Toast.LENGTH_SHORT).show();
            }
        });
    }

    @Override protected void onResume() {
        super.onResume();
        hideIcon.setChecked(LauncherIcon.hidden(this));
    }
}
