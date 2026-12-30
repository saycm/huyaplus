"""Changing Mine preferences must rebuild the cached grid without restarting Huya."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_huya_loader_lifecycle import EXE, JDK, ROOT, SDK, SOURCES
from test_mine_entry_insertion import FIXTURES as VIEW_FIXTURES
from test_mine_page import FIXTURES as MODEL_FIXTURES


FIXTURES = {name: content for name, content in {**SOURCES, **VIEW_FIXTURES, **MODEL_FIXTURES}.items()
            if not name.endswith(('MineEntryInsertionTest.java', 'MinePageTest.java'))}
FIXTURES['com/duowan/kiwi/my/MyRecordNew.java'] = '''package com.duowan.kiwi.my;
import android.view.View;import android.os.Bundle;import android.content.Context;
import com.duowan.HUYA.MyTabModuleInfo;import com.duowan.HUYA.DynamicItem;
import com.duowan.kiwi.my.utils.MyTabModuleViewCreator;
import io.github.libxposed.api.XposedModule;
public class MyRecordNew {
 public View view;public DynamicItem rendered;public int refreshes;
 public final MyTabModuleViewCreator creator=new MyTabModuleViewCreator();
 public final MyTabModuleInfo data=new MyTabModuleInfo();
 public View getView(){return view;}
 public void onViewCreated(View root,Bundle state)throws Throwable{
  view=root;root.hostCreated=true;refreshModuleList();
 }
 public void refreshModuleList()throws Throwable{
  refreshes++;
  XposedModule.call(creator,"createByTemplateType",new Class<?>[]{Context.class,MyTabModuleInfo.class},view.getContext(),data);
 }
 private View createLizardModuleView(Context context,DynamicItem module){rendered=module;return null;}
 public void onResume(){}public void onVisibleToUser(){}
}'''
FIXTURES['io/github/saycm/huyaplus/MineLiveProbe.java'] = '''package io.github.saycm.huyaplus;
import android.app.Activity;import android.content.SharedPreferences;import android.content.res.Resources;
import android.os.Bundle;import android.view.View;import android.widget.LinearLayout;
import com.duowan.HUYA.MyTabModuleInfo.Entry;import com.duowan.kiwi.my.MyRecordNew;
import io.github.libxposed.api.XposedModule;
import java.lang.reflect.*;import java.util.*;
public class MineLiveProbe {
 static void check(boolean value,String message){if(!value)throw new AssertionError(message);}
 public static class Host extends Activity {public Resources getResources(){return new Resources();}}
 public static void main(String[] args)throws Throwable{
  HuyaCompatEntry module=new HuyaCompatEntry();Set<String> hidden=new HashSet<>();
  List<SharedPreferences.OnSharedPreferenceChangeListener> listeners=new ArrayList<>();
  SharedPreferences prefs=(SharedPreferences)Proxy.newProxyInstance(MineLiveProbe.class.getClassLoader(),
   new Class<?>[]{SharedPreferences.class},(proxy,method,values)->{
    if(method.getName().equals("getBoolean"))return hidden.contains(values[0]);
    if(method.getName().equals("registerOnSharedPreferenceChangeListener")){listeners.add((SharedPreferences.OnSharedPreferenceChangeListener)values[0]);return null;}
    if(method.getName().equals("unregisterOnSharedPreferenceChangeListener")){listeners.remove(values[0]);return null;}
    throw new AssertionError(method.getName());
   });
  Field preferenceField=HuyaCompatEntry.class.getDeclaredField("prefs");preferenceField.setAccessible(true);preferenceField.set(module,prefs);
  var featureField=HuyaCompatEntry.class.getDeclaredField("mineHooks");featureField.setAccessible(true);
  Object installedHooks=featureField.get(module);
  Method install=installedHooks.getClass().getDeclaredMethod("hookMinePage",ClassLoader.class);install.setAccessible(true);
  Method register=HuyaCompatEntry.class.getDeclaredMethod("registerFeature",String.class,boolean.class,Runnable.class);
  register.setAccessible(true);
  Runnable installer=()->{try{install.invoke(installedHooks,MineLiveProbe.class.getClassLoader());}
    catch(ReflectiveOperationException e){throw new RuntimeException(e);}};
  register.invoke(module,"mine",true,installer);
  LinearLayout root=new LinearLayout(new Host());root.setAttached(true);
  MyRecordNew page=new MyRecordNew();page.data.sId="31";
  GlassSettings.MineEntry[] entries={GlassSettings.MineEntry.FOLLOWING,GlassSettings.MineEntry.HISTORY,
   GlassSettings.MineEntry.ORDERS,GlassSettings.MineEntry.RESERVATIONS,GlassSettings.MineEntry.FAN_BADGE,
   GlassSettings.MineEntry.GUARD,GlassSettings.MineEntry.NOBLE};
  for(GlassSettings.MineEntry entry:entries)page.data.vItems.add(new Entry("id-"+entry.name(),entry.title));
  XposedModule.call(page,"onViewCreated",new Class<?>[]{View.class,Bundle.class},root,null);View.drain();
  check(page.creator.rendered.vItems.size()==7,"Start with the native full grid");
  if(args[0].equals("cleanup")){
   check(!listeners.isEmpty()&&!root.observer.listeners.isEmpty(),"probe did not attach observers");
   register.invoke(module,"mine",false,installer);View.drain();
   check(listeners.isEmpty()&&root.observer.listeners.isEmpty(),"feature cleanup leaked Mine observers");
   root.setAttached(false);root.setAttached(true);View.drain();
   check(root.observer.listeners.isEmpty(),"disabled feature reattached an observer");return;
  }
  if(args[0].equals("recreated")||args[0].equals("reattached")){
   root.setAttached(false);
   for(SharedPreferences.OnSharedPreferenceChangeListener listener:listeners)
    listener.onSharedPreferenceChanged(prefs,GlassSettings.MineCard.WALLET.key);
   if(args[0].equals("recreated")){
    MyRecordNew replacement=new MyRecordNew();replacement.data.sId="31";
    replacement.data.vItems.addAll(page.data.vItems);page=replacement;
    root=new LinearLayout(new Host());root.setAttached(true);
    XposedModule.call(page,"onViewCreated",new Class<?>[]{View.class,Bundle.class},root,null);
   }else{
    hidden.add(GlassSettings.MineEntry.HISTORY.key);
    for(SharedPreferences.OnSharedPreferenceChangeListener listener:listeners)
     listener.onSharedPreferenceChanged(prefs,GlassSettings.MineEntry.HISTORY.key);
    int detachedRefreshes=page.refreshes;View.drain();
    check(page.refreshes==detachedRefreshes,"Do not rebuild a detached page");
    root.setAttached(true);
   }
   View.drain();
   if(args[0].equals("reattached")){
    check(page.creator.rendered.vItems.size()==6,"Apply detached preference changes when the page reattaches");
    hidden.clear();
    for(SharedPreferences.OnSharedPreferenceChangeListener listener:listeners)
     listener.onSharedPreferenceChanged(prefs,GlassSettings.MineEntry.HISTORY.key);
    View.drain();
    check(page.creator.rendered.vItems.size()==7,"Continue refreshing after reattachment");
   }
  }
  if(args[0].equals("stale-refresh")){
   MyRecordNew previous=page;root.setVisibility(View.GONE);
   MyRecordNew replacement=new MyRecordNew();replacement.data.sId="31";
   replacement.data.vItems.addAll(page.data.vItems);page=replacement;
   root=new LinearLayout(new Host());root.setAttached(true);
   XposedModule.call(page,"onViewCreated",new Class<?>[]{View.class,Bundle.class},root,null);View.drain();
   XposedModule.call(previous,"refreshModuleList",new Class<?>[0]);View.drain();
  }
  int initial=page.refreshes;
  for(GlassSettings.MineEntry entry:entries){
   if(entry==GlassSettings.MineEntry.FOLLOWING)continue;
   hidden.add(entry.key);
   if(!args[0].equals("resume"))for(SharedPreferences.OnSharedPreferenceChangeListener listener:listeners)listener.onSharedPreferenceChanged(prefs,entry.key);
  }
  if(args[0].equals("resume"))XposedModule.call(page,"onResume",new Class<?>[0]);
  View.drain();
  check(page.creator.rendered.vItems.size()==1&&page.creator.rendered.vItems.get(0)==page.data.vItems.get(0),
   "Saved hide switches must immediately rebuild the cached grid without a process restart");
  check(page.refreshes==initial+1,"Coalesce a batch of preference changes into one rebuild");
  check(page.creator.click(0).equals(page.data.vItems.get(0).sAction),"Remaining shortcut must keep its native route");
  hidden.remove(GlassSettings.MineEntry.HISTORY.key);
  for(SharedPreferences.OnSharedPreferenceChangeListener listener:listeners)listener.onSharedPreferenceChanged(prefs,GlassSettings.MineEntry.HISTORY.key);
  View.drain();
  check(page.creator.rendered.vItems.size()==2&&page.creator.click(1).equals(page.data.vItems.get(1).sAction),
   "Unhide must restore the original object, order and click route");
  int restored=page.refreshes;
  XposedModule.call(page,"onResume",new Class<?>[0]);View.drain();
  check(page.refreshes==restored,"Do not rebuild unchanged grids when returning to Mine");
  for(SharedPreferences.OnSharedPreferenceChangeListener listener:listeners)listener.onSharedPreferenceChanged(prefs,"unrelated_setting");
  View.drain();check(page.refreshes==restored,"Ignore unrelated preference changes");
  check(page.data.vItems.size()==7,"Never mutate the cached original host data");
  check(listeners.size()==1,"Keep exactly one strong preference listener");
 }
}'''


class MineLiveRefreshTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='mine-live-')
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

    def test_preference_changes_rebuild_and_restore_native_shortcuts(self):
        self.run_probe('notification')

    def test_return_to_mine_reconciles_changes_even_if_a_notification_was_missed(self):
        self.run_probe('resume')

    def test_detached_notifications_cannot_block_a_recreated_page(self):
        self.run_probe('recreated')

    def test_detached_notifications_continue_after_the_same_page_reattaches(self):
        self.run_probe('reattached')

    def test_old_page_refresh_cannot_replace_the_active_page(self):
        self.run_probe('stale-refresh')

    def test_disabling_feature_releases_preferences_and_view_observers(self):
        self.run_probe('cleanup')

    def run_probe(self, mode):
        result = subprocess.run([
            JDK / 'bin' / ('java' + EXE), '-Duser.language=en', '-Dfile.encoding=UTF-8',
            '-cp', os.pathsep.join(map(str, (self.classes, self.android))),
            'io.github.saycm.huyaplus.MineLiveProbe', mode,
        ], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
