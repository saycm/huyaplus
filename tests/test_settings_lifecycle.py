"""Closed and paused settings pages must release callbacks and ignore queued work."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SettingsLifecycleTests(unittest.TestCase):
    def test_paused_and_destroyed_pages_cannot_receive_stale_connections(self):
        sources = {
            'android/content/Context.java': '''package android.content;
public class Context {
 public static final int MODE_PRIVATE=0;
 public Context getApplicationContext(){return this;}
 public SharedPreferences getSharedPreferences(String n,int m){return null;}
 public android.content.pm.PackageManager getPackageManager(){return null;}
 public String getPackageName(){return "io.github.saycm.huyaplus";}
}''',
            'android/app/Activity.java': '''package android.app;
public class Activity extends android.content.Context {
 public static final java.util.Queue<Runnable> queue=new java.util.ArrayDeque<>();
 protected void onCreate(android.os.Bundle b){} protected void onResume(){}
 protected void onPause(){} protected void onDestroy(){}
 public void runOnUiThread(Runnable r){queue.add(r);}
 public boolean isFinishing(){return false;}public boolean isDestroyed(){return false;}
 public void finish(){}public void finishAffinity(){}
 public android.view.LayoutInflater getLayoutInflater(){return null;}
}''',
            'io/github/saycm/huyaplus/GlassSettingsBridge.java': '''package io.github.saycm.huyaplus;
class GlassSettingsBridge {
 interface Connected {void onConnected(android.content.SharedPreferences p);}
 static Connected callback;
 static void prepare(android.content.Context c){}static boolean syncConsent(){return true;}
 static void connect(Connected c){callback=c;}
 static void disconnect(Connected c){if(callback==c)callback=null;}
}''',
            'io/github/saycm/huyaplus/R.java': '''package io.github.saycm.huyaplus;
class R {
 static class style {static int LogDialog=1;}static class layout {static int dialog_risk_notice=1;}
 static class id {static int risk_notice_input=1,risk_notice_confirm=2,risk_notice_error=3,risk_notice_exit=4;}
}''',
            'io/github/saycm/huyaplus/LifecycleTest.java': '''package io.github.saycm.huyaplus;
class LifecycleTest {
 static class Page extends ModuleActivity {int calls;void bind(){connectSettings(p->calls++);}}
 static void check(boolean b,String why){if(!b)throw new AssertionError(why);}
 static void drain(){while(!android.app.Activity.queue.isEmpty())android.app.Activity.queue.remove().run();}
 public static void main(String[] args){
  Page first=new Page();first.bind();
  GlassSettingsBridge.Connected old=GlassSettingsBridge.callback;old.onConnected(null);
  first.onPause();check(GlassSettingsBridge.callback==null,"paused page retained by bridge");
  drain();check(first.calls==0,"queued work updated paused page");
  first.bind();old.onConnected(null);drain();check(first.calls==0,"old callback updated resumed page");
  GlassSettingsBridge.callback.onConnected(null);drain();check(first.calls==1,"active page missed update");
  first.onPause();Page second=new Page();second.bind();
  first.onDestroy();check(GlassSettingsBridge.callback!=null,"old page detached active page");
  GlassSettingsBridge.callback.onConnected(null);drain();check(second.calls==1,"new page missed update");
  second.onDestroy();check(GlassSettingsBridge.callback==null,"destroyed page retained by bridge");
 }
}''',
        }
        with tempfile.TemporaryDirectory(prefix='settings-lifecycle-') as folder:
            folder = Path(folder)
            files = []
            for name, text in sources.items():
                path = folder / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding='utf8')
                files.append(str(path))
            app = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'
            files += [str(app / (name + '.java')) for name in ('ModuleActivity', 'RiskConsent')]
            java = Path(os.environ['JAVA_HOME']) / 'bin'
            android = Path(os.environ['ANDROID_HOME']) / 'platforms/android-36/android.jar'
            cp = os.pathsep.join((str(folder), str(android)))
            result = subprocess.run([java / 'javac.exe', '-encoding', 'UTF-8', '-cp', cp,
                                     '-d', folder, *files], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = subprocess.run([java / 'java.exe', '-cp', cp, 'io.github.saycm.huyaplus.LifecycleTest'],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
