import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

PREFERENCES = '''package android.content;
import java.util.Map;
public interface SharedPreferences {
 Map<String,?> getAll();
 Editor edit();
 interface Editor {
  Editor putBoolean(String key,boolean value);
  Editor putString(String key,String value);
  Editor clear();
  boolean commit();
 }
}'''

HARNESS = '''package io.github.saycm.huyaplus;
import android.content.SharedPreferences;
import java.util.*;
public class TaskSettingsStoreTest {
 static class Prefs implements SharedPreferences {
  final Map<String,Object> cache=new HashMap<>(),persisted=new HashMap<>();
  boolean fail,throwsError;int commits;
  public Map<String,?> getAll(){return new HashMap<>(cache);}
  public Editor edit(){return new Editor(){
   final Map<String,Object> changes=new HashMap<>();boolean cleared;
   public Editor putBoolean(String key,boolean value){changes.put(key,value);return this;}
   public Editor putString(String key,String value){changes.put(key,value);return this;}
   public Editor clear(){cleared=true;return this;}
   public boolean commit(){
    commits++;if(cleared)cache.clear();cache.putAll(changes);
    if(throwsError)throw new IllegalStateException("disconnected");
    if(fail)return false;
    if(cleared)persisted.clear();persisted.putAll(changes);return true;
   }
  };}
 }
 static void check(boolean value,String reason){if(!value)throw new AssertionError(reason);}
 public static void main(String[] args){
  Prefs pending=new Prefs(),remote=new Prefs();
  TaskSettingsStore store=new TaskSettingsStore(pending);
  remote.cache.put(GlassSettings.KEY_VIDEO_COINS,true);
  remote.persisted.put(GlassSettings.KEY_VIDEO_COINS,true);
  remote.fail=true;
  check(!store.save(remote,GlassSettings.KEY_VIDEO_COINS,false),"failed save reported as confirmed");
  check(Boolean.FALSE.equals(remote.cache.get(GlassSettings.KEY_VIDEO_COINS)),"missing failed-commit cache mutation");
  check(Boolean.TRUE.equals(remote.persisted.get(GlassSettings.KEY_VIDEO_COINS)),"failed write persisted");
  check(Boolean.FALSE.equals(pending.persisted.get(GlassSettings.KEY_VIDEO_COINS)),"pending disable not durable");
  pending.cache.clear();pending.cache.putAll(pending.persisted);
  store=new TaskSettingsStore(pending);
  remote.fail=false;
  check(store.publish(remote),"reconnection did not retry durable settings");
  check(Boolean.FALSE.equals(remote.persisted.get(GlassSettings.KEY_VIDEO_COINS)),"stale local cache suppressed retry");
  check(pending.persisted.isEmpty(),"confirmed change still pending");
  int before=remote.commits;
  check(store.publish(remote)&&remote.commits==before,"empty retry touched remote configuration");
  remote.throwsError=true;
  check(!store.save(remote,GlassSettings.KEY_DAILY_GAMES,true),"exception not reported");
  String epoch=(String)pending.persisted.get(GlassSettings.KEY_DAILY_GAMES_EPOCH);
  check(epoch!=null&&!epoch.isEmpty(),"game switch and epoch not persisted together");
  check(!store.publish(null)&&epoch.equals(pending.persisted.get(GlassSettings.KEY_DAILY_GAMES_EPOCH)),"disconnect lost pending epoch");
  remote.throwsError=false;
  check(store.publish(remote)&&epoch.equals(remote.persisted.get(GlassSettings.KEY_DAILY_GAMES_EPOCH)),"retry regenerated game epoch");
  remote.fail=true;
  check(!store.save(remote,GlassSettings.KEY_TASK_INTERVAL,"15"),"interval failure not reported");
  check(!store.save(remote,GlassSettings.KEY_GIFT_ROOMS,"123=2"),"room failure not reported");
  check(!store.save(remote,GlassSettings.KEY_TASK_INTERVAL,"30"),"updated pending interval confirmed prematurely");
  remote.fail=false;
  check(store.publish(remote),"string settings retry failed");
  check("30".equals(remote.persisted.get(GlassSettings.KEY_TASK_INTERVAL))
   &&"123=2".equals(remote.persisted.get(GlassSettings.KEY_GIFT_ROOMS)),"latest configuration lost on retry");
  pending.fail=true;before=remote.commits;
  check(!store.save(remote,GlassSettings.KEY_VIDEO_COINS,true)&&remote.commits==before,
   "remote write attempted without durable pending record");
 }
}'''


UPGRADE_HARNESS = HARNESS.split(' public static void main(String[] args){', 1)[0] + '''
 public static void main(String[] args)throws Exception{
  java.lang.reflect.Method reset=null;
  try { reset=TaskSettingsStore.class.getDeclaredMethod("resetGamesForHiddenEntry",SharedPreferences.class); }
  catch(NoSuchMethodException missing){}
  check(reset!=null,"one-time game settings reset is missing");
  String marker="game_tasks_hidden_reset_v1";
  for(String mode:Arrays.asList("success","remote-failure","restart","local-failure")){
   Prefs pending=new Prefs(),remote=new Prefs();
   TaskSettingsStore store=new TaskSettingsStore(pending);
   for(String key:Arrays.asList(GlassSettings.KEY_BACKGROUND_GAMES,GlassSettings.KEY_DAILY_GAMES)){
    remote.cache.put(key,true);remote.persisted.put(key,true);
    pending.cache.put(key,true);pending.persisted.put(key,true);
   }
   remote.cache.put(GlassSettings.KEY_VIDEO_COINS,true);remote.persisted.put(GlassSettings.KEY_VIDEO_COINS,true);
   pending.cache.put(GlassSettings.KEY_TASK_INTERVAL,"45");pending.persisted.put(GlassSettings.KEY_TASK_INTERVAL,"45");
   if(mode.equals("remote-failure")||mode.equals("restart")){
    remote.fail=true;
    check(Boolean.FALSE.equals(reset.invoke(store,remote)),"remote failure reported reset completion");
    check(Boolean.FALSE.equals(pending.persisted.get(GlassSettings.KEY_DAILY_GAMES)),"reset was not journaled before remote write");
    if(mode.equals("restart")){
     pending.cache.clear();pending.cache.putAll(pending.persisted);
     remote.cache.clear();remote.cache.putAll(remote.persisted);store=new TaskSettingsStore(pending);
    }
    remote.fail=false;
   }else if(mode.equals("local-failure")){
    pending.fail=true;
    check(Boolean.FALSE.equals(reset.invoke(store,remote))&&remote.commits==0,"reset wrote remotely before durable local journal");
    pending.fail=false;
   }
   check(Boolean.TRUE.equals(reset.invoke(store,remote)),"reset did not complete or retry");
   check(Boolean.TRUE.equals(remote.persisted.get(marker)),"migration marker not committed");
   check(Boolean.FALSE.equals(remote.persisted.get(GlassSettings.KEY_BACKGROUND_GAMES))
    &&Boolean.FALSE.equals(remote.persisted.get(GlassSettings.KEY_DAILY_GAMES)),"old game switches remained enabled");
   check(Boolean.TRUE.equals(remote.persisted.get(GlassSettings.KEY_VIDEO_COINS))
    &&"45".equals(remote.persisted.get(GlassSettings.KEY_TASK_INTERVAL)),"reset modified unrelated settings");
   check(pending.persisted.isEmpty(),"confirmed migration remains pending");
   check(store.save(remote,GlassSettings.KEY_DAILY_GAMES,true)
    &&store.save(remote,GlassSettings.KEY_BACKGROUND_GAMES,true),"manual re-enable failed");
   Object epoch=remote.persisted.get(GlassSettings.KEY_DAILY_GAMES_EPOCH);int commits=remote.commits;
   check(Boolean.TRUE.equals(reset.invoke(new TaskSettingsStore(pending),remote)),"completed migration failed");
   check(remote.commits==commits&&Boolean.TRUE.equals(remote.persisted.get(GlassSettings.KEY_DAILY_GAMES))
    &&Boolean.TRUE.equals(remote.persisted.get(GlassSettings.KEY_BACKGROUND_GAMES))
    &&epoch.equals(remote.persisted.get(GlassSettings.KEY_DAILY_GAMES_EPOCH)),"migration repeated after manual re-enable");
  }
 }
}'''


class TaskSettingsStoreTests(unittest.TestCase):
    def test_game_settings_upgrade_runs_once_and_retries_failed_sync(self):
        self._run_harness(UPGRADE_HARNESS)

    def test_failed_remote_writes_remain_durable_and_retry_after_reconnection(self):
        self._run_harness(HARNESS)

    def _run_harness(self, harness):
        with tempfile.TemporaryDirectory(prefix="huya-task-settings-") as directory:
            folder = Path(directory)
            files = []
            for name, text in {
                "android/content/SharedPreferences.java": PREFERENCES,
                "io/github/saycm/huyaplus/TaskSettingsStoreTest.java": harness,
            }.items():
                destination = folder / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text(text, encoding="utf-8")
                files.append(str(destination))
            package = ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus"
            files.extend(str(package / (name + ".java")) for name in ("TaskSettingsStore", "GlassSettings"))
            java = Path(os.environ["JAVA_HOME"]) / "bin"
            compiled = subprocess.run(
                [str(java / "javac.exe"), "-encoding", "UTF-8", "-d", directory, *files],
                capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW,
            )
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run(
                [str(java / "java.exe"), "-cp", directory, "io.github.saycm.huyaplus.TaskSettingsStoreTest"],
                capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
