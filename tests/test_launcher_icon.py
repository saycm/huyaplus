"""Launcher visibility must leave the module settings activity available."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'
ANDROID = '{http://schemas.android.com/apk/res/android}'
FIXTURES = {
    'android/content/ComponentName.java': '''package android.content;
public class ComponentName {
 public final String name;
 public ComponentName(Context context,String name){this.name=name;}
}''',
    'android/content/Context.java': '''package android.content;
public class Context {
 public final android.content.pm.PackageManager manager=new android.content.pm.PackageManager();
 public String getPackageName(){return "io.github.saycm.huyaplus";}
 public android.content.pm.PackageManager getPackageManager(){return manager;}
}''',
    'android/content/pm/PackageManager.java': '''package android.content.pm;
public class PackageManager {
 public static final int COMPONENT_ENABLED_STATE_DEFAULT=0,COMPONENT_ENABLED_STATE_ENABLED=1,
  COMPONENT_ENABLED_STATE_DISABLED=2,COMPONENT_ENABLED_STATE_DISABLED_USER=3,DONT_KILL_APP=1;
 public int state=0,calls,flags;public String changed;public boolean fail;
 public int getComponentEnabledSetting(android.content.ComponentName name){return state;}
 public void setComponentEnabledSetting(android.content.ComponentName name,int next,int flags){
  if(fail)throw new SecurityException();this.state=next;this.flags=flags;changed=name.name;calls++;
 }
}''',
    'io/github/saycm/huyaplus/LauncherIconTest.java': '''package io.github.saycm.huyaplus;
import android.content.*;import android.content.pm.PackageManager;
public class LauncherIconTest {
 static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
 public static void main(String[] args){
  Context context=new Context();PackageManager pm=context.manager;
  check(!LauncherIcon.hidden(context),"Default install must show launcher");
  LauncherIcon.setHidden(context,true);
  check(LauncherIcon.hidden(context)&&pm.state==PackageManager.COMPONENT_ENABLED_STATE_DISABLED,"Hide must disable the alias");
  check("io.github.saycm.huyaplus.Launcher".equals(pm.changed),"Must never disable the real settings activity");
  check(pm.flags==PackageManager.DONT_KILL_APP,"Hiding icon must preserve the app process");
  int calls=pm.calls;LauncherIcon.setHidden(context,true);
  check(pm.calls==calls,"Repeated hide must not rewrite package state");
  LauncherIcon.setHidden(context,false);
  check(!LauncherIcon.hidden(context)&&pm.state!=PackageManager.COMPONENT_ENABLED_STATE_DISABLED,"Restore launcher");
  pm.state=PackageManager.COMPONENT_ENABLED_STATE_DISABLED_USER;
  check(LauncherIcon.hidden(context),"Read the actual system override, not stale preferences");
  LauncherIcon.setHidden(context,false);check(!LauncherIcon.hidden(context),"Restore a user-disabled alias");
  pm.fail=true;try{LauncherIcon.setHidden(context,true);throw new AssertionError("Failure was hidden");}
  catch(SecurityException expected){}
  check(!LauncherIcon.hidden(context),"Failed toggle must retain system state");
 }
}''',
}


class LauncherIconTests(unittest.TestCase):
    def test_launcher_alias_and_framework_settings_entry_are_independent(self):
        root = ET.parse(ROOT / 'tools/huya-module-src/AndroidManifest.xml').getroot()
        app = root.find('application')
        alias = next((a for a in app.findall('activity-alias')
                      if a.get(ANDROID + 'name') == '.Launcher'), None)
        self.assertIsNotNone(alias, 'A separate launcher alias is required')
        self.assertEqual('.GlassDashboardActivity', alias.get(ANDROID + 'targetActivity'))
        self.assertEqual('true', alias.get(ANDROID + 'enabled'))
        self.assertEqual('true', alias.get(ANDROID + 'exported'))
        launcher = 'android.intent.category.LAUNCHER'
        settings = 'de.robv.android.xposed.category.MODULE_SETTINGS'
        categories = lambda a: [c.get(ANDROID + 'name') for c in a.findall('intent-filter/category')]
        self.assertIn(launcher, categories(alias))
        activity = next(a for a in app.findall('activity')
                        if a.get(ANDROID + 'name') == '.GlassDashboardActivity')
        self.assertNotIn(launcher, categories(activity))
        self.assertIn(settings, categories(activity))
        self.assertIn('android.intent.category.DEFAULT', categories(activity),
                      'Implicit settings launch must match Android default resolution')
        self.assertEqual('true', activity.get(ANDROID + 'exported'))

    def test_system_component_state_controls_hiding_and_restoration(self):
        with tempfile.TemporaryDirectory(prefix='launcher-') as folder:
            folder = Path(folder)
            files = []
            for name, content in FIXTURES.items():
                path = folder / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding='utf8')
                files.append(str(path))
            java = Path(os.environ['JAVA_HOME']) / 'bin'
            for command in ([str(java / 'javac.exe'), '-encoding', 'UTF-8', '-d', str(folder),
                             str(APP / 'LauncherIcon.java'), *files],
                            [str(java / 'java.exe'), '-cp', str(folder),
                             'io.github.saycm.huyaplus.LauncherIconTest']):
                result = subprocess.run(command, capture_output=True, text=True,
                                        creationflags=subprocess.CREATE_NO_WINDOW)
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)
