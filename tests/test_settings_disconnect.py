import os
from pathlib import Path
import subprocess,tempfile,unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
 'android/content/Context.java': '''package android.content;
public class Context {
 public static final int MODE_PRIVATE=0;
 public Context getApplicationContext(){return this;}
 public String getPackageName(){return "io.github.saycm.huyaplus";}
 public android.content.pm.PackageManager getPackageManager(){return new android.content.pm.PackageManager();}
 public SharedPreferences getSharedPreferences(String name,int mode){return io.github.saycm.huyaplus.Fixtures.local(name).prefs;}
}''',
 'android/content/pm/PackageInfo.java': '''package android.content.pm;
public class PackageInfo {public long getLongVersionCode(){return 66;}}''',
 'android/content/pm/PackageManager.java': '''package android.content.pm;
public class PackageManager {
 public static class NameNotFoundException extends Exception{}
 public PackageInfo getPackageInfo(String n,int f)throws NameNotFoundException{return new PackageInfo();}
}''',
 'android/util/Log.java': '''package android.util;
public class Log {public static int w(String a,String b,Throwable... t){return 0;}}''',
 'io/github/saycm/huyaplus/RootAccess.java': '''package io.github.saycm.huyaplus;
final class RootAccess {static int synced;static boolean syncTo(android.content.Context c,android.content.SharedPreferences p){synced++;return true;}}''',
 'io/github/saycm/huyaplus/GiftHeaderHooks.java': '''package io.github.saycm.huyaplus;
final class GiftHeaderHooks {static boolean setting(String s){return false;}}''',
 'io/github/libxposed/service/XposedService.java': '''package io.github.libxposed.service;
import io.github.saycm.huyaplus.Fixtures;
public class XposedService {
 public final java.util.Map<String,Fixtures.Prefs> stores=new java.util.HashMap<>();
 public Fixtures.Prefs store(String n){return stores.computeIfAbsent(n,k->new Fixtures.Prefs());}
 public android.content.SharedPreferences getRemotePreferences(String n){return store(n).prefs;}
}''',
 'io/github/libxposed/service/XposedServiceHelper.java': '''package io.github.libxposed.service;
public class XposedServiceHelper {
 public interface OnServiceListener {void onServiceBind(XposedService s);void onServiceDied(XposedService s);}
 public static OnServiceListener listener;
 public static void registerListener(OnServiceListener l){listener=l;}
}''',
 'io/github/saycm/huyaplus/Fixtures.java': '''package io.github.saycm.huyaplus;
import android.content.SharedPreferences;import java.lang.reflect.*;import java.util.*;
public class Fixtures {
 static final Map<String,Prefs> locals=new HashMap<>();
 public static Prefs local(String name){return locals.computeIfAbsent(name,k->new Prefs());}
 public static class Prefs {
  public final Map<String,Object> saved=new HashMap<>();public boolean fail;
  public final SharedPreferences prefs=(SharedPreferences)Proxy.newProxyInstance(getClass().getClassLoader(),new Class<?>[]{SharedPreferences.class},(p,m,a)->{
   switch(m.getName()){
    case "getAll":return new HashMap<>(saved);
    case "contains":return saved.containsKey(a[0]);
    case "getLong":case "getBoolean":return saved.getOrDefault(a[0],a[1]);
    case "edit":return Proxy.newProxyInstance(getClass().getClassLoader(),new Class<?>[]{SharedPreferences.Editor.class},new InvocationHandler(){
     final Map<String,Object> pending=new HashMap<>();boolean cleared;
     public Object invoke(Object p,Method m,Object[] a){
      if(m.getName().startsWith("put")){pending.put((String)a[0],a[1]);return p;}
      if(m.getName().equals("clear")){cleared=true;return p;}
      if(m.getName().equals("commit")){if(fail)return false;if(cleared)saved.clear();saved.putAll(pending);return true;}
      throw new AssertionError(m);
     }
    });
   }
   throw new AssertionError(m);
  });
 }
}''',
 'io/github/saycm/huyaplus/DisconnectTest.java': '''package io.github.saycm.huyaplus;
import io.github.libxposed.service.*;
public class DisconnectTest {
 static void check(boolean ok,String why){if(!ok)throw new AssertionError(why);}
 public static void main(String[] args){
  android.content.Context app=new android.content.Context();
  GlassSettingsBridge.prepare(app);
  int[] bound={0},lost={0};
  GlassSettingsBridge.Connected page=p->{if(p==null)lost[0]++;else bound[0]++;};
  GlassSettingsBridge.connect(page);
  XposedService first=new XposedService();
  first.store(GlassSettings.PREFS).saved.put(GlassSettings.KEY_BACKGROUND_GAMES,true);
  first.store(GlassSettings.PREFS).saved.put(GlassSettings.KEY_DAILY_GAMES,true);
  XposedServiceHelper.listener.onServiceBind(first);
  check(!first.getRemotePreferences(GlassSettings.PREFS).getBoolean(GlassSettings.KEY_BACKGROUND_GAMES,true)
    &&!first.getRemotePreferences(GlassSettings.PREFS).getBoolean(GlassSettings.KEY_DAILY_GAMES,true),"bridge did not close legacy game switches");
  check(first.getRemotePreferences(GlassSettings.PREFS).getBoolean(GlassSettings.KEY_GAME_TASKS_HIDDEN_RESET,false),"bridge did not finish game reset");
  first.store(GlassSettings.PREFS).saved.put(GlassSettings.KEY_DAILY_GAMES,true);
  check(!RiskConsent.accepted(first.getRemotePreferences(RiskConsent.PREFS),66),"fresh version was authorized");
  check(RiskConsent.confirm(Fixtures.local(RiskConsent.PREFS).prefs,66,RiskConsent.PHRASE),"local confirmation failed");
  first.store(RiskConsent.PREFS).fail=true;
  check(!GlassSettingsBridge.syncConsent(),"failed consent write reported success");
  first.store(RiskConsent.PREFS).fail=false;
  GlassSettingsBridge.disconnect(page);
  GlassSettingsBridge.connect(page);
  bound[0]--; // Keep subsequent connection-count assertions independent of this resume.
  check(first.getRemotePreferences(GlassSettings.PREFS).getBoolean(GlassSettings.KEY_DAILY_GAMES,false),"reconnect disabled manually re-enabled games");
  check(RiskConsent.accepted(first.getRemotePreferences(RiskConsent.PREFS),66),
    "page resume did not retry consent while the service stayed connected");
  check(RiskConsent.accepted(first.getRemotePreferences(RiskConsent.PREFS),66),"host cannot see current confirmation");
  GlassSettingsBridge.syncRootGrant(app);check(RootAccess.synced==1,"connected service did not sync Root");
  XposedServiceHelper.listener.onServiceDied(first);
  check(GlassSettingsBridge.get()==null&&lost[0]==1,"death did not invalidate page");
  GlassSettingsBridge.syncRootGrant(app);check(RootAccess.synced==1,"dead service received Root sync");
  check(!GlassSettingsBridge.syncConsent(),"disconnected consent reported success");
  GlassSettingsBridge.disconnect(page);
  Fixtures.local(GiftVisibility.SETTINGS).prefs.edit().putBoolean(GiftVisibility.key(4),true).commit();
  XposedService second=new XposedService();XposedServiceHelper.listener.onServiceBind(second);
  check(bound[0]==1,"closed page was retained and notified");
  check(second.getRemotePreferences(GlassSettings.PREFS).getBoolean(GiftVisibility.key(4),false),"gift choice was not published after leaving the page");
  check(RiskConsent.accepted(second.getRemotePreferences(RiskConsent.PREFS),66),"reconnect lost confirmation");
  XposedServiceHelper.listener.onServiceDied(first);check(GlassSettingsBridge.get()!=null,"stale service death cleared new service");
  XposedServiceHelper.listener.onServiceDied(second);
  Fixtures.local(GiftVisibility.SETTINGS).prefs.edit().putBoolean(GiftVisibility.key(4),false).commit();
  XposedService failed=new XposedService();failed.store(GlassSettings.PREFS).fail=true;
  XposedServiceHelper.listener.onServiceBind(failed);
  check(Boolean.FALSE.equals(Fixtures.local(GiftVisibility.SETTINGS).saved.get(GiftVisibility.key(4))),"failed publish lost local choice");
  XposedServiceHelper.listener.onServiceDied(failed);
  XposedService last=new XposedService();last.store(GlassSettings.PREFS).saved.put(GiftVisibility.key(4),true);
  XposedServiceHelper.listener.onServiceBind(last);
  check(!last.getRemotePreferences(GlassSettings.PREFS).getBoolean(GiftVisibility.key(4),true),"failed setting was not retried");
  GlassSettingsBridge.Connected next=p->bound[0]++;GlassSettingsBridge.connect(next);GlassSettingsBridge.disconnect(page);
  XposedServiceHelper.listener.onServiceDied(last);check(bound[0]==3,"old page detached the active callback");
  GlassSettingsBridge.disconnect(next);
 }
}'''
}

class SettingsDisconnectTest(unittest.TestCase):
 def test_death_reconnection_syncs_saved_choices_after_the_page_closes(self):
  with tempfile.TemporaryDirectory(prefix='settings-reconnect-') as temp:
   folder=Path(temp);files=[]
   for name,text in SOURCES.items():
    path=folder/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text,encoding='utf8');files.append(str(path))
   package=ROOT/'tools/huya-compat-src/io/github/saycm/huyaplus'
   files += [str(package/(name+'.java')) for name in ('GlassSettings','GlassSettingsBridge','TaskSettingsStore','RiskConsent','GiftVisibility')]
   java=Path(os.environ['JAVA_HOME'])/'bin';android=Path(os.environ['ANDROID_HOME'])/'platforms/android-36/android.jar'
   cp=os.pathsep.join((str(folder),str(android)))
   result=subprocess.run([java/'javac.exe','-encoding','UTF-8','-cp',cp,'-d',folder,*files],capture_output=True,text=True)
   self.assertEqual(result.returncode,0,result.stderr)
   result=subprocess.run([java/'java.exe','-cp',cp,'io.github.saycm.huyaplus.DisconnectTest'],capture_output=True,text=True)
   self.assertEqual(result.returncode,0,result.stderr)
