"""Exercise the real update hooks without making requests or downloading an APK."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from test_huya_loader_lifecycle import ROOT,JDK,SDK,SOURCES

P="io/github/saycm/huyaplus/"
FIXTURES={
 "android/content/SharedPreferences.java":"package android.content; public interface SharedPreferences {}",
 "androidx/fragment/app/FragmentActivity.java":"package androidx.fragment.app; public class FragmentActivity {}",
 "com/duowan/HUYA/GetMobileUpdateInfoRsp.java":"package com.duowan.HUYA; public class GetMobileUpdateInfoRsp {}",
 "com/duowan/HUYA/GetMarketVersionInfoRsp.java":"package com.duowan.HUYA; public class GetMarketVersionInfoRsp {}",
 "com/duowan/biz/upgrade/api/UpgradeInterface.java":"package com.duowan.biz.upgrade.api; public class UpgradeInterface {public static class CheckUpgradeEvent {}}",
 "com/duowan/biz/upgrade/api/UpgradeCallback.java":"package com.duowan.biz.upgrade.api; public interface UpgradeCallback {void onNoUpdate();void onSuccess();}",
 "com/duowan/biz/upgrade/api/INewUpgradeModule.java":"package com.duowan.biz.upgrade.api; public interface INewUpgradeModule {interface CheckMarketVersionCallback {void onCheckMarketVersionInfo(com.duowan.HUYA.GetMarketVersionInfoRsp rsp);}}",
 "com/duowan/biz/upgrade/NewUpgradeModule.java":r'''package com.duowan.biz.upgrade;
import com.duowan.HUYA.*;import com.duowan.biz.upgrade.api.*;import androidx.fragment.app.FragmentActivity;
public class NewUpgradeModule {
 public int checks,dialogs,downloads,installs,completed,other;
 public void checkUpgradeInfo(UpgradeInterface.CheckUpgradeEvent event){checks++;}
 private void onError(UpgradeInterface.CheckUpgradeEvent event){completed++;}
 public void checkMarketVersionInfo(INewUpgradeModule.CheckMarketVersionCallback cb){checks++;if(cb!=null)cb.onCheckMarketVersionInfo(new GetMarketVersionInfoRsp());}
 public void showUpgradeDialogFromExternal(FragmentActivity activity,UpgradeCallback cb){dialogs++;if(cb!=null)cb.onSuccess();}
 public void showNewUpgradeDialog(FragmentActivity activity){dialogs++;}
 public void showUpgradeDialog(GetMobileUpdateInfoRsp rsp){dialogs++;}
 public boolean needToUpdate(GetMarketVersionInfoRsp rsp){return true;}
 public boolean getShowUpgradeDialog(){return true;}
 public void downloadAppImplicit(GetMobileUpdateInfoRsp rsp){downloads++;}
 public void downloadApp(GetMobileUpdateInfoRsp rsp,boolean explicit,boolean wifi){downloads++;}
 public void installUpgradeApk(GetMobileUpdateInfoRsp rsp){installs++;}
 public void unrelated(){other++;}
}
''',
 "com/duowan/biz/upgrade/NewUpgradeDialog.java":r'''package com.duowan.biz.upgrade;
public class NewUpgradeDialog {public static int shown;
 public static void showInstance(androidx.fragment.app.FragmentActivity activity){shown++;}
 public static void showInstanceInner(androidx.fragment.app.FragmentActivity activity){shown++;}}
''',
 P+"HuyaCompatEntry.java":r'''package io.github.saycm.huyaplus;
public class HuyaCompatEntry extends io.github.libxposed.api.XposedModule {
 boolean enabled=true;int failures;
 boolean isEnabled(String key){if(!GlassSettings.KEY_BLOCK_UPDATES.equals(key))throw new AssertionError(key);return enabled;}
 HookBuilder trackedHook(java.lang.reflect.Executable method){return hook(method);}
 void logFailure(Throwable error){failures++;}void logInfo(String message){}
}
''',
 P+"AppUpdateTest.java":r'''package io.github.saycm.huyaplus;
import com.duowan.biz.upgrade.*;import com.duowan.biz.upgrade.api.*;import com.duowan.HUYA.*;
import io.github.libxposed.api.XposedModule;import androidx.fragment.app.FragmentActivity;
public class AppUpdateTest {
 static void check(boolean value,String reason){if(!value)throw new AssertionError(reason);}
 static Object call(Object target,String name,Class<?>[] types,Object...args)throws Throwable{return XposedModule.call(target,name,types,args);}
 public static void main(String[] args)throws Throwable {
  HuyaCompatEntry owner=new HuyaCompatEntry();ClassLoader loader=AppUpdateTest.class.getClassLoader();
  if(args[0].equals("missing-dialog"))loader=new ClassLoader(loader){
   @Override public Class<?> loadClass(String name)throws ClassNotFoundException {
    if(name.equals("com.duowan.biz.upgrade.NewUpgradeDialog"))throw new ClassNotFoundException(name);
    return super.loadClass(name);}};
  new AppUpdateHooks(owner).install(loader);
  NewUpgradeModule module=new NewUpgradeModule();
  UpgradeInterface.CheckUpgradeEvent event=new UpgradeInterface.CheckUpgradeEvent();
  FragmentActivity activity=new FragmentActivity();GetMobileUpdateInfoRsp rsp=new GetMobileUpdateInfoRsp();
  int[] market={0},manual={0};
  INewUpgradeModule.CheckMarketVersionCallback callback=value->{market[0]++;check(value==null,"blocked market check returned an update");};
  UpgradeCallback external=new UpgradeCallback(){public void onNoUpdate(){manual[0]++;}public void onSuccess(){manual[0]+=100;}};
  check(GlassSettings.defaultEnabled(GlassSettings.KEY_BLOCK_UPDATES),"update shielding is not enabled by default");
  call(module,"checkUpgradeInfo",new Class<?>[]{UpgradeInterface.CheckUpgradeEvent.class},event);
  check(module.checks==0&&module.completed==1,"automatic check was sent or completion state was left pending");
  call(module,"checkMarketVersionInfo",new Class<?>[]{INewUpgradeModule.CheckMarketVersionCallback.class},callback);
  check(module.checks==0&&market[0]==1,"market check was sent or callback was not completed");
  call(module,"showUpgradeDialogFromExternal",new Class<?>[]{FragmentActivity.class,UpgradeCallback.class},activity,external);
  check(module.dialogs==0&&manual[0]==1,"manual check was blocked without finishing its callback");
  call(module,"showUpgradeDialogFromExternal",new Class<?>[]{FragmentActivity.class,UpgradeCallback.class},activity,null);
  call(module,"showNewUpgradeDialog",new Class<?>[]{FragmentActivity.class},activity);
  call(module,"showUpgradeDialog",new Class<?>[]{GetMobileUpdateInfoRsp.class},rsp);
  call(module,"downloadAppImplicit",new Class<?>[]{GetMobileUpdateInfoRsp.class},rsp);
  call(module,"downloadApp",new Class<?>[]{GetMobileUpdateInfoRsp.class,boolean.class,boolean.class},rsp,false,true);
  call(module,"installUpgradeApk",new Class<?>[]{GetMobileUpdateInfoRsp.class},rsp);
  check(module.dialogs==0&&module.downloads==0&&module.installs==0,"in-flight upgrade results bypassed the switch");
  check(Boolean.FALSE.equals(call(module,"needToUpdate",new Class<?>[]{GetMarketVersionInfoRsp.class},new GetMarketVersionInfoRsp())),"upgrade badge remains enabled");
  call(module,"unrelated",new Class<?>[0]);check(module.other==1,"unrelated behavior was blocked");
  if(!args[0].equals("missing-dialog")){
   call(new NewUpgradeDialog(),"showInstance",new Class<?>[]{FragmentActivity.class},activity);
   call(new NewUpgradeDialog(),"showInstanceInner",new Class<?>[]{FragmentActivity.class},activity);
   check(NewUpgradeDialog.shown==0,"direct or queued dialog bypassed blocking");
  }
  owner.enabled=false;
  call(module,"checkUpgradeInfo",new Class<?>[]{UpgradeInterface.CheckUpgradeEvent.class},event);
  call(module,"showNewUpgradeDialog",new Class<?>[]{FragmentActivity.class},activity);
  call(module,"downloadAppImplicit",new Class<?>[]{GetMobileUpdateInfoRsp.class},rsp);
  call(module,"installUpgradeApk",new Class<?>[]{GetMobileUpdateInfoRsp.class},rsp);
  check(module.checks==1&&module.dialogs==1&&module.downloads==1&&module.installs==1,"turning off the switch did not restore original behavior");
  check(Boolean.TRUE.equals(call(module,"needToUpdate",new Class<?>[]{GetMarketVersionInfoRsp.class},new GetMarketVersionInfoRsp())),"turning off left the update result filtered");
  owner.enabled=true;call(module,"checkUpgradeInfo",new Class<?>[]{UpgradeInterface.CheckUpgradeEvent.class},event);
  check(module.checks==1&&module.completed==2,"re-enabling did not block checks dynamically");
 }
}
''',
}

class AppUpdateTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory(prefix="huya-update-");cls.addClassCleanup(cls.temp.cleanup)
  folder=Path(cls.temp.name);files=[]
  inputs={k:SOURCES[k] for k in ("io/github/libxposed/api/XposedModule.java","android/util/Log.java")}
  for name,source in {**inputs,**FIXTURES}.items():
   target=folder/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_text(source,encoding="utf8");files.append(str(target))
  app=ROOT/"tools/huya-compat-src"/P
  cls.cp=os.pathsep.join((str(folder),str(SDK/"platforms/android-36/android.jar")))
  result=subprocess.run([str(JDK/"bin/javac.exe"),"-encoding","UTF-8","-cp",cls.cp,"-d",str(folder),*files,str(app/"AppUpdateHooks.java"),str(app/"GlassSettings.java")],capture_output=True,text=True)
  if result.returncode:raise AssertionError(result.stdout+result.stderr)
 def case(self,name):
  result=subprocess.run([str(JDK/"bin/java.exe"),"-cp",self.cp,"io.github.saycm.huyaplus.AppUpdateTest",name],capture_output=True,text=True,timeout=20)
  self.assertEqual(result.returncode,0,result.stdout+result.stderr)
 def test_blocking_completes_checks_and_restores_original_behavior_when_disabled(self):self.case("normal")
 def test_missing_dialog_class_does_not_disable_module_entry_guards(self):self.case("missing-dialog")
