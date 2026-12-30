"""Following navigation must not open inside the background video task."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_huya_loader_lifecycle import EXE, JDK, ROOT, SDK, SOURCES
from test_mine_entry_insertion import FIXTURES as MINE_FIXTURES


FIXTURES = {**SOURCES, **MINE_FIXTURES}
FIXTURES['android/app/Activity.java'] = SOURCES['android/app/Activity.java'].replace(
    'public void startActivityForResult(android.content.Intent intent,int requestCode){}',
    '''public android.content.Intent launched;public android.os.Bundle options;public int request,launches;
 public void startActivityForResult(android.content.Intent intent,int requestCode){
  startActivityForResult(intent,requestCode,null);
 }
 public void startActivityForResult(android.content.Intent intent,int requestCode,android.os.Bundle bundle){
  launched=intent;request=requestCode;options=bundle;launches++;
 }''').replace(
    'public void startActivityForResult(android.content.Intent intent,int requestCode,android.os.Bundle options){}', '')
FIXTURES['android/content/ComponentName.java'] = '''package android.content;
public class ComponentName {
 private final String pkg,name;
 public ComponentName(String pkg,String name){this.pkg=pkg;this.name=name;}
 public String getPackageName(){return pkg;}public String getClassName(){return name;}
}'''
FIXTURES['com/duowan/kiwi/immersepage/impl/ImmersePageActivity.java'] = '''package com.duowan.kiwi.immersepage.impl;
public class ImmersePageActivity extends android.app.Activity {}'''
FIXTURES['com/duowan/kiwi/hyextgame/impl/MiniGameHostActivity.java'] = '''package com.duowan.kiwi.hyextgame.impl;
public class MiniGameHostActivity extends android.app.Activity {}'''
FIXTURES['io/github/saycm/huyaplus/MineNavigationProbe.java'] = '''package io.github.saycm.huyaplus;
import android.app.Activity;
import android.content.Intent;
import android.content.res.Resources;
import android.os.Bundle;
import android.view.View;
import android.widget.LinearLayout;
import com.duowan.kiwi.my.MyRecordNew;
import com.duowan.kiwi.immersepage.impl.ImmersePageActivity;
import io.github.libxposed.api.XposedModule;
import java.lang.reflect.Method;

public class MineNavigationProbe {
 static void check(boolean value,String message){if(!value)throw new AssertionError(message);}
 public static class Host extends Activity {
  public Resources getResources(){return new Resources();}
 }
 public static void main(String[] args)throws Throwable{
  HuyaCompatEntry module=new HuyaCompatEntry();
  var featureField=HuyaCompatEntry.class.getDeclaredField("mineHooks");featureField.setAccessible(true);
  Object installedHooks=featureField.get(module);
  Method install=installedHooks.getClass().getDeclaredMethod("hookMinePage",ClassLoader.class);
  install.setAccessible(true);install.invoke(installedHooks,MineNavigationProbe.class.getClassLoader());
  MyRecordNew previous=null;
  if(args[0].startsWith("stale-")){
   LinearLayout previousRoot=new LinearLayout(new Host());previousRoot.setAttached(true);
   previous=new MyRecordNew();
   XposedModule.call(previous,"onViewCreated",new Class<?>[]{View.class,Bundle.class},previousRoot,null);View.drain();
   previousRoot.setVisibility(View.GONE);
  }
  Host foreground=new Host();LinearLayout root=new LinearLayout(foreground);
  root.setAttached(true);
  MyRecordNew page=new MyRecordNew();
  XposedModule.call(page,"onViewCreated",new Class<?>[]{View.class,Bundle.class},root,null);View.drain();
  if(previous!=null){XposedModule.call(previous,"refreshModuleList",new Class<?>[0]);View.drain();}
  ImmersePageActivity background=new ImmersePageActivity();background.displayId=7;
  Activity game=new com.duowan.kiwi.hyextgame.impl.MiniGameHostActivity();game.displayId=9;
  Intent intent=new Intent().setClassName("com.duowan.kiwi","com.duowan.biz.subscribe.impl.tab.SingleSubscribe");
  Bundle extras=new Bundle();extras.putString("probe","native following parameters");intent.putExtra("native",extras);
  Bundle options=new Bundle();options.putString("transition","original");
  Activity source=background;
  boolean redirected=true;
  boolean clickScoped=false;
  switch(args[0].replace("stale-","")){
   case "secondary":break;
   case "secondary-game":source=game;break;
   case "grid-history-game":source=game;intent.setClassName("com.duowan.kiwi","com.duowan.kiwi.history.HistoryActivity");clickScoped=true;break;
   case "grid-orders-game":source=game;intent.setClassName("com.duowan.kiwi","com.duowan.kiwi.orders.OrdersActivity");clickScoped=true;break;
   case "grid-history":intent.setClassName("com.duowan.kiwi","com.duowan.kiwi.history.HistoryActivity");clickScoped=true;break;
   case "grid-orders":intent.setClassName("com.duowan.kiwi","com.duowan.kiwi.orders.OrdersActivity");clickScoped=true;break;
   case "grid-foreign":intent.setClassName("other.app","ExternalActivity");clickScoped=true;redirected=false;break;
   case "primary":source=foreground;redirected=false;break;
   case "other-target":intent.setClassName("com.duowan.kiwi","com.duowan.kiwi.settings.Setting");redirected=false;break;
   case "foreign-target":intent.setClassName("other.app","com.duowan.biz.subscribe.impl.tab.SingleSubscribe");redirected=false;break;
   case "hidden-mine":root.setVisibility(View.GONE);redirected=false;break;
   case "detached-mine":root.setAttached(false);redirected=false;break;
   case "video-on-main":background.displayId=0;redirected=false;break;
   default:throw new AssertionError(args[0]);
  }
  if(clickScoped){
   View shortcut=new View(foreground);root.addView(shortcut);
   Activity originalSource=source;
   shortcut.setOnClickListener(view->{
    try{XposedModule.call(originalSource,"startActivityForResult",new Class<?>[]{Intent.class,int.class,Bundle.class},intent,42,options);}
    catch(Throwable failure){throw new AssertionError(failure);}
   });
   XposedModule.call(shortcut,"performClick",new Class<?>[0]);
   if(redirected){
    check(foreground.launches==1&&source.launches==0,"Native grid clicks must launch on their visible Activity");
    check(shortcut.performClick(),"Keep the native listener installed");
    check(source.launches==1,"Clear click routing state after native performClick returns");
    source.launches=0;
   }
  }else XposedModule.call(source,"startActivityForResult",new Class<?>[]{Intent.class,int.class,Bundle.class},intent,42,options);
  Activity expected=redirected?foreground:source;
  check(expected.launches==1,"Launch exactly once from the correct Activity");
  check(!redirected||source.launches==0,"Following must not remain in the secondary task");
  check(expected.launched==intent&&expected.options==options&&expected.request==42,
   "Preserve the original Intent, extras, request code and options");
  check(expected.launched.getBundleExtra("native")==extras,"Preserve native following parameters");
 }
}'''


class MineNavigationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='mine-navigation-')
        cls.addClassCleanup(cls.temporary.cleanup)
        work = Path(cls.temporary.name)
        files = []
        for name, content in FIXTURES.items():
            file = work / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(content, encoding='utf-8')
            files.append(file)
        cls.classes = work / 'classes'
        cls.android = SDK / 'platforms/android-36/android.jar'
        module = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'
        result = subprocess.run([
            JDK / 'bin' / ('javac' + EXE), '-J-Duser.language=en', '-encoding', 'UTF-8',
            '-cp', cls.android, '-d', cls.classes, *files,
            module / 'HuyaCompatEntry.java', module / 'FeatureContext.java', module / 'FeatureRegistry.java', module / 'TaskFeatureInstaller.java', module / 'CoreFeatureInstaller.java', module / 'PageFeatureInstaller.java', module / 'ContentFeatureInstaller.java', module / 'GlassSettings.java',
        ], capture_output=True, text=True, encoding='utf-8', errors='replace')
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)

    def test_following_routes_to_visible_mine_without_changing_other_navigation(self):
        for scenario in ('secondary',
                         'grid-history', 'grid-orders', 'grid-foreign', 'primary', 'other-target', 'foreign-target',
                         'hidden-mine', 'detached-mine', 'video-on-main'):
            with self.subTest(scenario=scenario):
                result = subprocess.run([
                    JDK / 'bin' / ('java' + EXE), '-Duser.language=en', '-Dfile.encoding=UTF-8',
                    '-cp', os.pathsep.join(map(str, (self.classes, self.android))),
                    'io.github.saycm.huyaplus.MineNavigationProbe', scenario,
                ], capture_output=True, text=True, encoding='utf-8')
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_old_page_callbacks_cannot_disable_foreground_navigation(self):
        for scenario in ('secondary', 'grid-history', 'grid-orders'):
            with self.subTest(scenario=scenario):
                result = subprocess.run([
                    JDK / 'bin' / ('java' + EXE), '-Duser.language=en', '-Dfile.encoding=UTF-8',
                    '-cp', os.pathsep.join(map(str, (self.classes, self.android))),
                    'io.github.saycm.huyaplus.MineNavigationProbe', 'stale-' + scenario,
                ], capture_output=True, text=True, encoding='utf-8')
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
