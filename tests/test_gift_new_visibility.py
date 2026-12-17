"""Exercise the activity's toggle entry against real gift preference filtering."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_interval_settings import method
from test_settings_disconnect import SOURCES

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'


class NewGiftVisibilityTests(unittest.TestCase):
    def test_enabling_hide_new_preserves_known_gifts_and_manual_choices(self):
        save = method((APP / 'GiftSettingsActivity.java').read_text(encoding='utf8'),
                      'private void save(String key, boolean value)')
        harness = '''package io.github.saycm.huyaplus;
import android.content.SharedPreferences;
import java.util.*;
public class GiftToggleProbe {
 SharedPreferences local=Fixtures.local("gifts").prefs;
 SharedPreferences remote=new Fixtures.Prefs().prefs;
 Map<String,String> currentCatalog=new LinkedHashMap<>();
 static class Status {String text;void setText(String s){text=s;}}
 Status status=new Status();
 void updateStatus(boolean synced){status.setText(synced?"synced":"pending");}
 void refreshControls(){}
''' + save + '''
 static void check(boolean ok,String why){if(!ok)throw new AssertionError(why);}
 public static void main(String[] args){
  GiftToggleProbe p=new GiftToggleProbe();
  for(String id:List.of("1","2","3","ai/30052301","ai/3000000001"))p.currentCatalog.put(id,id);
  p.local.edit().putBoolean(GiftVisibility.key("2"),true).putBoolean(GiftVisibility.key("3"),false).commit();
  List<String> known=new ArrayList<>(p.currentCatalog.keySet());
  List<String> visible=GiftVisibility.filterCatalog(known,id->id,p.local);
  p.save(GiftVisibility.HIDE_NEW,true);
  check(GiftVisibility.filterCatalog(known,id->id,p.remote).equals(visible),"enabling hide-new hid known gifts");
  for(String id:List.of("9000","ai/3000000002"))check(GiftVisibility.hidden(p.remote,id),"future gift visible");
  p.save(GiftVisibility.key("9000"),false);
  check(!GiftVisibility.hidden(p.remote,"9000"),"manual exception lost");
  p.save(GiftVisibility.HIDE_NEW,false);
  check(!GiftVisibility.hidden(p.remote,"ai/3000000002"),"disabled policy still hides new gifts");
  check(GiftVisibility.hidden(p.remote,"2"),"manual hidden choice lost");
  p.save(GiftVisibility.HIDE_NEW,true);
  check(!GiftVisibility.hidden(p.remote,"9000"),"re-enable overwrote manual exception");
  check(GiftVisibility.filterCatalog(known,id->id,p.remote).equals(visible),"re-enable changed known gifts");
  check(GiftVisibility.selectAll(p.local,known),"select-all save failed");
  check(GiftVisibility.sync(p.local,p.remote),"select-all sync failed");
  check(GiftVisibility.filterCatalog(known,id->id,p.remote).isEmpty(),"select-all failed after snapshot");
  p.save(GiftVisibility.HIDE_NEW,false);
  Fixtures.local("gifts").fail=true;
  p.save(GiftVisibility.HIDE_NEW,true);
  check(!p.remote.getBoolean(GiftVisibility.HIDE_NEW,false),"failed local save published policy");
  check(p.status.text.contains("失败"),"local save failure not shown");
 }
}'''
        fixtures = {name: source for name, source in SOURCES.items()
                    if name.startswith('android/') or name.endswith('/Fixtures.java')
                    or name.endswith('/GiftHeaderHooks.java')}
        fixtures['io/github/saycm/huyaplus/GiftToggleProbe.java'] = harness
        java = Path(os.environ['JAVA_HOME']) / 'bin'
        android = Path(os.environ['ANDROID_HOME']) / 'platforms/android-36/android.jar'
        with tempfile.TemporaryDirectory(prefix='gift-new-visibility-') as folder:
            folder = Path(folder)
            files = []
            for name, source in fixtures.items():
                target = folder / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(source, encoding='utf8')
                files.append(str(target))
            cp = os.pathsep.join((str(folder), str(android)))
            result = subprocess.run([java / 'javac.exe', '-encoding', 'UTF-8', '-cp', cp,
                                     '-d', folder, *files, APP / 'GiftVisibility.java'],
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = subprocess.run([java / 'java.exe', '-cp', cp,
                                     'io.github.saycm.huyaplus.GiftToggleProbe'],
                                    capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
