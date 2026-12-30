"""Exercise gift panel filtering, full catalog transport, and durable settings."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_huya_loader_lifecycle import ROOT, JDK, SDK, EXE, SOURCES

FIXTURES = {
    "com/duowan/HUYA/AIPropsBaseInfo.java": """package com.duowan.HUYA;
public class AIPropsBaseInfo {public com.duowan.kiwi.props.api.bean.PropItem item;}
""",
    "com/duowan/kiwi/props/impl/impl/AIPropsConverter.java": """package com.duowan.kiwi.props.impl.impl;
public class AIPropsConverter {public com.duowan.kiwi.props.api.bean.PropItem convertSingle(
 com.duowan.HUYA.AIPropsBaseInfo info,int weight,int tab){return info.item;}}
""",
    "android/content/BroadcastReceiver.java": """package android.content;
public abstract class BroadcastReceiver {public abstract void onReceive(Context context,Intent intent);}
""",
    "android/content/IntentFilter.java": """package android.content;
public class IntentFilter {public IntentFilter(String action){}}
""",
    "com/duowan/kiwi/props/api/bean/PropTab.java": """package com.duowan.kiwi.props.api.bean;
public class PropTab {public final int id;public PropTab(int id){this.id=id;}}
""",
    "com/duowan/kiwi/props/api/component/IPropsComponent.java": """package com.duowan.kiwi.props.api.component;
public interface IPropsComponent {IPropsModule getPropsModule();}
""",
    "com/duowan/kiwi/props/api/component/IPropsModule.java": """package com.duowan.kiwi.props.api.component;
import java.util.List;import com.duowan.kiwi.props.api.bean.PropTab;
public interface IPropsModule {List<PropTab> getPropTabs();List<?> getPackagePropsList();List<?> getTabPropsList(PropTab tab,boolean flag);}
""",
    "ryxq/axa.java": """package ryxq;
import java.util.*;import com.duowan.kiwi.props.api.component.*;import com.duowan.kiwi.props.api.bean.*;
public class axa {
 public static final Map<PropTab,List<?>> tabs=new LinkedHashMap<>();
 public static final List<PropItem> backpack=new ArrayList<>();
 public static Object i(Class<?> type){return (IPropsComponent)()->new IPropsModule(){
  public List<PropTab> getPropTabs(){return new ArrayList<>(tabs.keySet());}
  public List<?> getPackagePropsList(){return backpack;}
  public List<?> getTabPropsList(PropTab tab,boolean flag){if(flag)throw new AssertionError("unexpected mode");return tabs.get(tab);}
 };}
}
""",
    "com/duowan/kiwi/props/api/bean/PropItem.java": """package com.duowan.kiwi.props.api.bean;
public class PropItem {
 public final int id; public String name; public boolean broken,ai;public String strId="";
 public PropItem(int id,String name){this.id=id;this.name=name;}
 public boolean isAIProp(){return ai;}public String getStrId(){return strId;}
 public PropItem ai(String token){ai=true;strId=token;return this;}
 public int getItemId(){if(broken)throw new IllegalStateException("bad item");return id;}
 public String getItemName(){return name;}
}""",
    "com/duowan/kiwi/props/api/bean/SinglePageData.java": """package com.duowan.kiwi.props.api.bean;
public class SinglePageData {
 public java.util.List<?> items;
 public void setPropItems(java.util.List<?> value){items=value;}
}""",
    "com/duowan/kiwi/props/impl/view/BaseSinglePage.java": """package com.duowan.kiwi.props.impl.view;
public class BaseSinglePage {
 public java.util.List<?> items;
 public java.util.List<?> getPropItems(){return items;}
}""",
    "io/github/saycm/huyaplus/GiftPanelTest.java": """package io.github.saycm.huyaplus;
import android.content.*;
import android.os.Bundle;
import com.duowan.kiwi.props.api.bean.*;
import com.duowan.kiwi.props.impl.view.BaseSinglePage;
import io.github.libxposed.api.XposedModule;
import java.lang.reflect.*;
import java.util.*;
import java.util.concurrent.*;
public class GiftPanelTest {
 static class Prefs {
  final Map<String,Object> values=new LinkedHashMap<>(),disk=new LinkedHashMap<>();
  boolean fail;int commits;
  final SharedPreferences remote=(SharedPreferences)Proxy.newProxyInstance(
   GiftPanelTest.class.getClassLoader(),new Class<?>[]{SharedPreferences.class},(p,m,a)->{
    switch(m.getName()){
     case "getAll":return new LinkedHashMap<>(values);
     case "getBoolean":case "getString":return values.getOrDefault(a[0],a[1]);
     case "contains":return values.containsKey(a[0]);
     case "edit":return Proxy.newProxyInstance(GiftPanelTest.class.getClassLoader(),
      new Class<?>[]{SharedPreferences.Editor.class},new InvocationHandler(){
       final Map<String,Object> changes=new LinkedHashMap<>();
       public Object invoke(Object proxy,Method method,Object[] args){
        if(method.getName().startsWith("put")){changes.put((String)args[0],args[1]);return proxy;}
        if(method.getName().equals("commit")){
         commits++;values.putAll(changes);if(fail)return false;disk.putAll(changes);return true;
        }
        throw new AssertionError(method);
       }
      });
     default:throw new AssertionError(m);
    }
   });
 }
 static class Resolver extends ContentResolver {
  final Map<String,String> catalog=new ConcurrentHashMap<>();
  final List<Integer> sizes=new CopyOnWriteArrayList<>();
  boolean fail;
  public Bundle call(android.net.Uri uri,String method,String arg,Bundle entries){
   check(GiftVisibility.REGISTER.equals(method),"unexpected catalog method");
   sizes.add(entries.size());if(fail)return null;
   for(String key:entries.keySet())catalog.put(key,entries.getString(key));
   return new Bundle();
  }
 }
 static class Host extends Context {
  final Resolver resolver=new Resolver();
  BroadcastReceiver receiver;
  public Intent registerReceiver(BroadcastReceiver current,IntentFilter filter){receiver=current;return null;}
  public Intent registerReceiver(BroadcastReceiver current,IntentFilter filter,int flags){receiver=current;return null;}
  public Context getApplicationContext(){return this;}
  public ContentResolver getContentResolver(){return resolver;}
 }
 static void check(boolean value,String message){if(!value)throw new AssertionError(message);}
 static void drain()throws Exception{
  for(Thread t:Thread.getAllStackTraces().keySet())if(t.getName().equals("HuyaPlus-gift-catalog")){
   t.join(5000);check(!t.isAlive(),"catalog worker hung");
  }
 }
 static List<?> shown(BaseSinglePage page)throws Throwable{
  return (List<?>)XposedModule.call(page,"getPropItems",new Class<?>[0]);
 }
 static void catalog(SinglePageData data,List<?> items)throws Throwable{
  XposedModule.call(data,"setPropItems",new Class<?>[]{List.class},items);
 }
 public static void main(String[] args)throws Throwable{
  Prefs prefs=new Prefs();HuyaCompatEntry owner=new HuyaCompatEntry();
  Field pf=HuyaCompatEntry.class.getDeclaredField("prefs");pf.setAccessible(true);pf.set(owner,prefs.remote);
  GiftPanelHooks hooks=new GiftPanelHooks(owner);
  hooks.install(GiftPanelTest.class.getClassLoader());
  if(args[0].equals("new-gifts")){
   Prefs local=new Prefs(),remote=new Prefs();
   check(GiftVisibility.selectAll(local.remote,List.of("1")),"select all failed");
   List<String> incoming=List.of("ai/30052301","ai/30053309","8000");
   check(GiftVisibility.filterCatalog(incoming,id->id,local.remote).isEmpty(),"new gifts bypassed select-all");
   local.remote.edit().putBoolean(GiftVisibility.key("ai/30052301"),false).commit();
   check(GiftVisibility.filterCatalog(incoming,id->id,local.remote).equals(List.of("ai/30052301")),"explicit per-gift exception was lost");
   check(GiftVisibility.sync(local.remote,remote.remote),"new gift policy failed to sync");
   check(GiftVisibility.filterCatalog(incoming,id->id,remote.remote).equals(List.of("ai/30052301")),"remote policy differs from local choices");
   local.remote.edit().putBoolean(GiftVisibility.ENABLED,false).commit();
   check(GiftVisibility.filterCatalog(incoming,id->id,local.remote)==incoming,"master off did not restore new gifts");
  }else if(args[0].equals("select-all")){
   Prefs local=new Prefs(),remote=new Prefs();
   local.remote.edit().putBoolean(GiftVisibility.ENABLED,false).putBoolean("ads",false).commit();
   remote.values.put("ads",true);int commits=local.commits;
   check(GiftVisibility.selectAll(local.remote,List.of("1","ai/30020587","ai/3000000001","bad","-1")),"bulk choice was not saved");
   check(local.commits==commits+1,"bulk selection must commit once instead of once per gift");
   for(String id:List.of("1","ai/30020587","ai/3000000001"))
    check(Boolean.TRUE.equals(local.disk.get(GiftVisibility.key(id))),"bulk selection missed an ordinary or AI gift");
   check(!local.disk.containsKey(GiftVisibility.key("bad"))&&!local.disk.containsKey(GiftVisibility.key(-1)),"invalid gifts were selected");
   check(Boolean.FALSE.equals(local.disk.get(GiftVisibility.ENABLED)),"bulk selection changed the master switch");
   check(Boolean.FALSE.equals(local.disk.get("ads")),"bulk selection changed another feature");
   remote.fail=true;check(!GiftVisibility.sync(local.remote,remote.remote),"failed synchronization was accepted");
   remote.fail=false;check(GiftVisibility.sync(local.remote,remote.remote),"bulk synchronization retry failed");
   for(String id:List.of("1","ai/30020587","ai/3000000001"))
    check(Boolean.TRUE.equals(remote.disk.get(GiftVisibility.key(id))),"selected choice was lost on synchronization retry");
   check(Boolean.TRUE.equals(remote.values.get("ads")),"bulk sync crossed preference namespaces");
   Prefs failed=new Prefs();failed.fail=true;
   check(!GiftVisibility.selectAll(failed.remote,List.of("1")),"failed local save was accepted");
   check(failed.disk.isEmpty(),"failed local save unexpectedly changed disk");
  }else if(args[0].equals("ai-positive")){
   BaseSinglePage page=new BaseSinglePage();PropItem ai=new PropItem(30020587,"same gift").ai("30020587");
   PropItem ordinary=new PropItem(42,"ordinary");page.items=List.of(ai,ordinary);
   prefs.values.put(GiftVisibility.key(30020587),true);
   check(shown(page).equals(List.of(ordinary)),"AI path lost the existing ordinary-cache hidden choice");
   check(GiftVisibility.key("ai/30020587").equals(GiftVisibility.key(30020587)),"duplicate AI catalog entry has a different setting");
  }else if(args[0].equals("ai-convert")){
   Host host=new Host();hooks.setContext(host);
   com.duowan.HUYA.AIPropsBaseInfo info=new com.duowan.HUYA.AIPropsBaseInfo();
   info.item=new PropItem(-123,"AI from unopened workshop").ai("3000000010");
   Object converted=XposedModule.call(new com.duowan.kiwi.props.impl.impl.AIPropsConverter(),"convertSingle",
    new Class<?>[]{com.duowan.HUYA.AIPropsBaseInfo.class,int.class,int.class},info,0,2048);
   drain();check(converted==info.item,"AI discovery changed the generated gift");
   check("AI from unopened workshop".equals(host.resolver.catalog.get("ai/3000000010")),"AI conversion bypassed catalog discovery");
  }else if(args[0].equals("ai")){
   BaseSinglePage page=new BaseSinglePage();
   PropItem monkey=new PropItem(-100,"AI monkey").ai("3000000001"),shark=new PropItem(-100,"AI shark").ai("3000000002");
   PropItem ordinary=new PropItem(42,"ordinary"),missing=new PropItem(-1,"unknown AI").ai("");
   List<PropItem> source=Collections.unmodifiableList(List.of(monkey,shark,ordinary,missing));page.items=source;
   String hidden=GiftVisibility.PREFIX+"hidden/ai/3000000001";prefs.values.put(hidden,true);
   check(shown(page).equals(List.of(shark,ordinary,missing)),"AI gifts with negative IDs are not filtered independently");
   check(page.items==source&&source.size()==4,"AI filtering changed host data");
   page.items=List.of(new PropItem(42,"renamed AI").ai("3000000001"),ordinary);
   check(shown(page).equals(List.of(ordinary)),"AI setting did not survive synthetic ID changes or affected an ordinary gift");
   prefs.values.put(GiftVisibility.ENABLED,false);check(shown(page)==page.items,"master off did not restore AI gifts");
   Prefs local=new Prefs();check(GiftVisibility.sync(local.remote,prefs.remote),"AI settings import failed");
   check(Boolean.TRUE.equals(local.disk.get(hidden)),"AI hidden choice not persisted");
   check(!GiftVisibility.setting(GiftVisibility.PREFIX+"hidden/ai/../bad"),"invalid AI key accepted");
   Host host=new Host();hooks.setContext(host);SinglePageData data=new SinglePageData();
   catalog(data,source);drain();
   check("AI monkey".equals(host.resolver.catalog.get("ai/3000000001")),"AI gift missing from settings catalog");
   check("AI shark".equals(host.resolver.catalog.get("ai/3000000002")),"colliding AI numeric IDs merged");
  }else if(args[0].equals("filter")){
   BaseSinglePage page=new BaseSinglePage();List<Object> source=new ArrayList<>();
   for(int i=1;i<=600;i++){source.add(new PropItem(i,"gift"+i));if(i%2==1)prefs.values.put(GiftVisibility.key(i),true);}
   PropItem fake=new PropItem(-1,"local entry"),bad=new PropItem(777,"broken");bad.broken=true;
   source.add(fake);source.add(bad);source.add(null);page.items=source;
   List<?> visible=shown(page);
   check(visible.size()==303,"individual switches did not cover all gift items");
   check(source.size()==603&&page.items==source,"filter mutated shared source data");
   for(int i=0;i<300;i++)check(((PropItem)visible.get(i)).id==(i+1)*2,"visible gift ordering or index shifted");
   check(visible.contains(fake)&&visible.contains(bad)&&visible.contains(null),"unknown local entries lost");
   prefs.values.put(GiftVisibility.ENABLED,false);check(shown(page)==source,"master off did not restore original list");
   prefs.values.put(GiftVisibility.ENABLED,true);check(shown(page).size()==303,"master reset individual choices");
   ((PropItem)source.get(0)).name="renamed";check(!shown(page).contains(source.get(0)),"rename lost stored choice");
   prefs.values.clear();check(shown(page)==source,"all enabled should preserve original list");
   for(int i=1;i<=600;i++)prefs.values.put(GiftVisibility.key(i),true);
   check(shown(page).size()==3,"all gifts hidden left visible gift placeholders");
  }else if(args[0].equals("catalog")||args[0].equals("retry")){
   Host host=new Host();hooks.setContext(host);SinglePageData data=new SinglePageData();
   List<PropItem> items=new ArrayList<>();for(int i=1;i<=700;i++)items.add(new PropItem(i,"gift"+i));
   if(args[0].equals("retry"))host.resolver.fail=true;
   catalog(data,items);drain();check(data.items==items,"discovery replaced host list");
   if(args[0].equals("retry")){
    check(host.resolver.catalog.isEmpty(),"failed transport was accepted");host.resolver.fail=false;
    Field retry=GiftPanelHooks.class.getDeclaredField("retryAfter");retry.setAccessible(true);retry.setLong(hooks,0);
    catalog(data,items);drain();
   }
   check(host.resolver.catalog.size()==700,"gift catalog was truncated");
   check(host.resolver.sizes.stream().allMatch(n->n<=300),"oversized provider batch");
   int calls=host.resolver.sizes.size();catalog(data,items);drain();
   check(host.resolver.sizes.size()==calls,"unchanged catalog was retransmitted");
   items.get(0).name="new name";catalog(data,items);drain();
   check(host.resolver.catalog.get("1").equals("new name"),"renamed gift not updated");
  }else if(args[0].equals("all-tabs")||args[0].equals("startup")){
   Host host=new Host();hooks.setContext(host);
   ryxq.axa.tabs.put(new PropTab(1),List.of(new PropItem(1,"first tab")));
   ryxq.axa.tabs.put(new PropTab(2),List.of(new PropItem(2,"unvisited tab")));
   ryxq.axa.backpack.add(new PropItem(3,"package tab"));
   BaseSinglePage page=new BaseSinglePage();page.items=ryxq.axa.tabs.values().iterator().next();
   if(args[0].equals("startup")){
    GiftPanelHooks startup=new GiftPanelHooks(owner);startup.setContext(host);startup.install(GiftPanelTest.class.getClassLoader());
    check(host.receiver!=null,"gift synchronization receiver not registered");
   }else shown(page);
   for(Thread t:Thread.getAllStackTraces().keySet())if(t.getName().equals("HuyaPlus-gift-catalog-scan"))t.join(5000);
   drain();
   check(host.resolver.catalog.size()==3&&host.resolver.catalog.containsKey("2"),"unvisited gift tabs missing from settings catalog");
  }else if(args[0].equals("settings")){
   Prefs local=new Prefs(),remote=new Prefs();String key=GiftVisibility.key(123);
   remote.values.put(key,true);remote.disk.put(key,true);remote.values.put("ads",false);
   check(GiftVisibility.sync(local.remote,remote.remote),"existing settings import failed");
   check(Boolean.TRUE.equals(local.disk.get(key))&&!local.values.containsKey("ads"),"import crossed setting namespaces");
   local.remote.edit().putBoolean(key,false).commit();remote.fail=true;
   check(!GiftVisibility.sync(local.remote,remote.remote),"failed write reported as success");
   check(Boolean.TRUE.equals(remote.disk.get(key))&&Boolean.FALSE.equals(local.disk.get(key)),"failed setting not durable");
   remote.fail=false;check(GiftVisibility.sync(local.remote,remote.remote),"retry failed");
   check(Boolean.FALSE.equals(remote.disk.get(key)),"failed cache mutation suppressed retry");
   check(!GiftVisibility.sync(local.remote,null),"disconnected connection confirmed");
   check(!GiftVisibility.setting("gift_panel_filter/hidden/-1")&&!GiftVisibility.setting("ads"),"invalid setting accepted");
  }
 }
}
""",
}


class GiftPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="gift-panel-")
        cls.addClassCleanup(cls.temp.cleanup)
        folder = Path(cls.temp.name)
        files = []
        for name, source in {**SOURCES, **FIXTURES}.items():
            target = folder / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source, encoding="utf-8")
            files.append(str(target))
        cls.classpath = os.pathsep.join((str(folder), str(SDK / "platforms/android-36/android.jar")))
        package = ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus"
        files.extend(str(package / (name + ".java")) for name in
                     ("FeatureContext", "FeatureRegistry", "CoreFeatureInstaller", "PageFeatureInstaller",
                      "ContentFeatureInstaller", "TaskFeatureInstaller"))
        result = subprocess.run([str(JDK / "bin" / ("javac" + EXE)), "-encoding", "UTF-8",
                                 "-cp", cls.classpath, "-d", str(folder), *files,
                                 str(package / "HuyaCompatEntry.java"), str(package / "GlassSettings.java")],
                                capture_output=True, text=True)
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)

    def run_case(self, case):
        result = subprocess.run([str(JDK / "bin" / ("java" + EXE)), "-cp", self.classpath,
                                 "io.github.saycm.huyaplus.GiftPanelTest", case],
                                capture_output=True, text=True, timeout=25)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_all_gifts_filter_independently_without_mutating_host_data(self):
        self.run_case("filter")

    def test_select_all_saves_every_gift_once_and_retries_sync_without_changing_other_choices(self):
        self.run_case("select-all")

    def test_select_all_covers_future_ordinary_and_ai_gifts_but_keeps_manual_exceptions(self):
        self.run_case("new-gifts")

    def test_ai_gifts_use_stable_namespaced_identity_for_filtering_and_catalog(self):
        self.run_case("ai")

    def test_ai_conversions_register_gifts_before_their_panel_is_opened(self):
        self.run_case("ai-convert")

    def test_ai_and_ordinary_cache_share_existing_gift_choice(self):
        self.run_case("ai-positive")

    def test_full_catalog_uses_bounded_batches_and_updates_renames(self):
        self.run_case("catalog")

    def test_failed_catalog_transport_retries_all_unacknowledged_gifts(self):
        self.run_case("retry")

    def test_settings_survive_failed_commits_and_retry_without_namespace_changes(self):
        self.run_case("settings")

    def test_catalog_includes_unvisited_gift_tabs_and_package(self):
        self.run_case("all-tabs")

    def test_gift_catalog_is_read_at_startup_without_opening_a_gift_panel(self):
        self.run_case("startup")
