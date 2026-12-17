"""Exercise the settings connection path when interval migration fails."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'


def method(source, signature):
    start = source.index(signature)
    position = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[position] == '{') - (source[position] == '}')
        position += 1
    return source[start:position]


class IntervalSettingsTests(unittest.TestCase):
    def test_legacy_migration_failure_and_invalid_values_remain_recoverable(self):
        panel = (APP / 'AutomationPanel.java').read_text(encoding='utf8')
        catalog = (APP / 'NativeTaskCatalog.java').read_text(encoding='utf8')
        source = '''import java.util.*;
class Probe {
 static class View {boolean enabled; String text; void setEnabled(boolean v){enabled=v;} void setChecked(boolean v){} void setText(String s){text=s;} void removeAllViews(){} void addView(View v){}}
 static class Switch extends View{} static class Button extends View{} static class TextView extends View{} static class LinearLayout extends View{}
 static class SharedPreferences {Object current; boolean writable; String getString(String k,String d){if(!GlassSettings.KEY_TASK_INTERVAL.equals(k))return d;if(!(current instanceof String))throw new ClassCastException();return (String)current;} Map<String,Object> getAll(){Map<String,Object> values=new HashMap<>();values.put(GlassSettings.KEY_TASK_INTERVAL,current);return values;} boolean getBoolean(String k,boolean d){return d;}}
 static class TaskSettingsStore {boolean publish(SharedPreferences p){return true;} boolean save(SharedPreferences p,String k,Object v){if(!p.writable)return false;p.current=v;return true;}}
 static class NativeTaskCatalog {
''' + '\n'.join(method(catalog, signature) for signature in (
            'static int configuredIntervalSeconds(Object', 'private static int parseInterval(')) + '''
 }
 static class AutomationRules {static int ALL_FREE_GRAIN=-1; static Map<Long,Integer> parse(String v){return new HashMap<>();}}
 TaskSettingsStore settings=new TaskSettingsStore();
 SharedPreferences prefs;
 Switch sign,gift,nativeTasks,dice,diceMissions,welfareSign,backgroundGames,dailyGames,redPackets,freeGiftClicks,videoCoins,videoCoinButton,backgroundMediaMute,taskReminder;
 Button add,interval,refreshTasks; LinearLayout taskList,roomList;TextView taskSummary; boolean syncing;
 void showSaveFailure(){} void syncTasks(){} LinearLayout column(){return new LinearLayout();}
 void label(View v,String t,int s){} void button(View v,String t,java.util.function.Consumer<View> action){} void editRoom(long r,int c){} void saveRooms(Map<Long,Integer> m){}
''' + '\n'.join(method(panel, signature) for signature in (
            'void onRemoteConnected(', 'private boolean saveSetting(',
            'private Map<Long, Integer> rooms(', 'private void renderRooms(')) + '''
''' + method(panel, 'private ' + ('boolean' if 'private boolean showInterval(' in panel else 'void') + ' showInterval(') + '''
 public static void main(String[] args) {
  for(Object value:new Object[]{"10","20","600","601","abc",Integer.valueOf(10)}) for(boolean writable:new boolean[]{true,false}) {
   Probe p=new Probe();p.roomList=new LinearLayout();p.interval=new Button();SharedPreferences prefs=new SharedPreferences();prefs.current=value;prefs.writable=writable;
   p.onRemoteConnected(prefs);
   if("10".equals(value)&&!writable&&p.prefs!=null)throw new AssertionError("failed migration kept live controls");
   if(writable&&!"20".equals(value)&&!"600".equals(value)&&!"10".equals(value)&&!"30".equals(prefs.current))throw new AssertionError("invalid setting was not repaired");
   prefs.current="20";prefs.writable=true;p.onRemoteConnected(prefs);
   if(!p.interval.enabled||!p.interval.text.contains("20"))throw new AssertionError("settings did not recover after reconnection");
  }
 }
}'''
        settings = (APP / 'GlassSettings.java').read_text(encoding='utf8').replace(
            'package io.github.saycm.huyaplus;', '')
        java = Path(os.environ['JAVA_HOME']) / 'bin'
        with tempfile.TemporaryDirectory(prefix='interval-settings-') as folder:
            folder = Path(folder)
            (folder / 'Probe.java').write_text(source, encoding='utf8')
            (folder / 'GlassSettings.java').write_text(settings, encoding='utf8')
            result = subprocess.run([java / 'javac.exe', '-encoding', 'UTF-8',
                                     'Probe.java', 'GlassSettings.java'], cwd=folder, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = subprocess.run([java / 'java.exe', 'Probe'], cwd=folder, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
