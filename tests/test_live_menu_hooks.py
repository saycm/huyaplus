"""Exercise universal menu hooks with unseen server entries and inserted activities."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_huya_loader_lifecycle import EXE, JDK, ROOT, SDK, SOURCES
from test_navigation_visibility import FIXTURES as VIEW_FIXTURES


FIXTURES = {
    "androidx/fragment/app/FragmentActivity.java": """
package androidx.fragment.app;
public class FragmentActivity extends android.app.Activity {}
""",
    "androidx/fragment/app/Fragment.java": """
package androidx.fragment.app;
public class Fragment { public FragmentActivity getActivity(){return null;} }
""",
    "com/duowan/kiwi/universal/live/setting/SettingType.java": """
package com.duowan.kiwi.universal.live.setting;
public enum SettingType { SHARE,BITRATE,BARRAGE_SETTING,TV_SCREEN,FUTURE_TOOL }
""",
    "com/duowan/kiwi/universal/live/setting/UniversalSettingItemEntity.java": """
package com.duowan.kiwi.universal.live.setting;
public class UniversalSettingItemEntity {
 private final SettingType type;
 public UniversalSettingItemEntity(SettingType type){this.type=type;}
 public SettingType getType(){return type;}
}
""",
    "com/duowan/kiwi/universal/live/setting/UniversalSettingHelper.java": """
package com.duowan.kiwi.universal.live.setting;
import java.util.*;
import androidx.fragment.app.FragmentActivity;
public class UniversalSettingHelper {
 public final List<UniversalSettingItemEntity> tools=List.of(
  new UniversalSettingItemEntity(SettingType.SHARE),
  new UniversalSettingItemEntity(SettingType.BITRATE),
  new UniversalSettingItemEntity(SettingType.BARRAGE_SETTING),
  new UniversalSettingItemEntity(SettingType.TV_SCREEN),
  new UniversalSettingItemEntity(SettingType.FUTURE_TOOL));
 public List<UniversalSettingItemEntity> getSettingItem(FragmentActivity activity){return tools;}
}
""",
    "com/duowan/kiwi/universal/live/setting/UniversalSettingInteractData.java": """
package com.duowan.kiwi.universal.live.setting;
public class UniversalSettingInteractData {
 private final int id;
 private final String title;
 public boolean broken;
 public UniversalSettingInteractData(int id,String title){this.id=id;this.title=title;}
 public int getComponentId(){if(broken)throw new IllegalStateException("unreadable");return id;}
 public String getTitle(){return title;}
}
""",
    "com/duowan/kiwi/universal/live/setting/UniversalSettingFragment.java": """
package com.duowan.kiwi.universal.live.setting;
import java.util.*;
import io.github.libxposed.api.XposedModule;
public class UniversalSettingFragment extends androidx.fragment.app.Fragment {
 public final android.view.View viewPagerInteract=new android.view.View();
 public List<UniversalSettingInteractData> inserted=List.of(
  new UniversalSettingInteractData(-1,"本地插入的新活动"));
 public List<UniversalSettingInteractData> supplied=List.of(
  new UniversalSettingInteractData(78100,"服务端新活动"));
 public List<?> displayed;
 public List<UniversalSettingInteractData> combineCompsDataWithInsertData(List<UniversalSettingInteractData> data){
  List<UniversalSettingInteractData> combined=new ArrayList<>(inserted);
  combined.addAll(data==null?supplied:data);
  return combined;
 }
 public void initInteractView(List<UniversalSettingInteractData> data)throws Throwable{
  displayed=(List<?>)XposedModule.call(this,"combineCompsDataWithInsertData",new Class<?>[]{List.class},data);
 }
 public void changeInteractionComponent(List<UniversalSettingInteractData> data)throws Throwable{
  initInteractView(data);
 }
}
""",
    "LiveMenuHooksTest.java": """
package io.github.saycm.huyaplus;
import android.content.SharedPreferences;
import androidx.fragment.app.FragmentActivity;
import com.duowan.kiwi.universal.live.setting.*;
import io.github.libxposed.api.XposedModule;
import java.lang.reflect.*;
import java.util.*;
public class LiveMenuHooksTest {
 static void check(boolean value,String message){if(!value)throw new AssertionError(message);}
 public static void main(String[] args)throws Throwable{
  Map<String,Boolean> values=new HashMap<>();
  String all="live_menu_hidden/all_activities";
  HuyaCompatEntry entry=new HuyaCompatEntry();
  Field prefs=HuyaCompatEntry.class.getDeclaredField("prefs");prefs.setAccessible(true);
  prefs.set(entry,Proxy.newProxyInstance(LiveMenuHooksTest.class.getClassLoader(),
   new Class<?>[]{SharedPreferences.class},(proxy,method,a)->{
    if(method.getName().equals("contains"))return values.containsKey(a[0]);
    return values.getOrDefault(a[0],(Boolean)a[1]);
   }));
  var featureField=HuyaCompatEntry.class.getDeclaredField("liveMenuHooks");featureField.setAccessible(true);
  Object installedHooks=featureField.get(entry);
  Method install=installedHooks.getClass().getDeclaredMethod("hookLiveMenu",ClassLoader.class);
  install.setAccessible(true);install.invoke(installedHooks,LiveMenuHooksTest.class.getClassLoader());
  UniversalSettingFragment fragment=new UniversalSettingFragment();
  UniversalSettingInteractData a=new UniversalSettingInteractData(81001,"娱乐新星赛");
  UniversalSettingInteractData b=new UniversalSettingInteractData(81002,"从未出现的下一场活动");
  List<UniversalSettingInteractData> source=List.of(a,b);
  if(args[0].equals("unseen")){
   values.put(all,true);
   fragment.initInteractView(source);
   check(fragment.displayed.isEmpty(),"Master switch must hide all activities, including unseen and inserted entries");
   check(source.size()==2&&fragment.inserted.size()==1,"Keep the host's source data intact");
   values.put(all,false);fragment.initInteractView(source);
   check(fragment.displayed.size()==3,"Master off must restore entries not individually hidden");
  }else if(args[0].equals("unknown")){
   values.put(all,true);
   UniversalSettingInteractData broken=new UniversalSettingInteractData(0,"");broken.broken=true;
   fragment.initInteractView(List.of(new UniversalSettingInteractData(0,""),broken));
   check(fragment.displayed.isEmpty(),"Master must cover unnamed and unreadable activity metadata too");
   values.put(all,false);fragment.initInteractView(List.of(broken));
   check(fragment.displayed.contains(broken),"Without master keep unidentifiable host entries");
  }else if(args[0].equals("refresh")){
   values.put(all,true);fragment.initInteractView(null);
   check(fragment.displayed.isEmpty(),"Initial menu must not expose its cached server entries");
   fragment.changeInteractionComponent(source);
   check(fragment.displayed.isEmpty(),"Late server updates must stay hidden");
   values.put(LiveMenu.activityTitleKey("娱乐新星赛"),false);
   fragment.changeInteractionComponent(source);
   check(fragment.displayed.isEmpty(),"Master must override an older explicit Show preference");
   values.put(all,false);
   values.put(LiveMenu.activityTitleKey("娱乐新星赛"),true);
   fragment.changeInteractionComponent(source);
   check(fragment.displayed.size()==2&&!fragment.displayed.contains(a)&&fragment.displayed.contains(b),
    "Turning master off must preserve the user's individual selections");
  }else if(args[0].equals("tools")){
   values.put(all,true);
   UniversalSettingHelper helper=new UniversalSettingHelper();
   Class<?>[] types={FragmentActivity.class};
   List<?> tools=(List<?>)XposedModule.call(helper,"getSettingItem",types,new Object[]{null});
   check(tools==helper.tools,"Activity master must preserve quality, other tools and future tool types");
   values.put(LiveMenu.Tool.SHARE.key,true);
   tools=(List<?>)XposedModule.call(helper,"getSettingItem",types,new Object[]{null});
   check(tools.size()==4&&!tools.contains(helper.tools.get(0)),"Existing per-tool switches must continue to work");
  }else if(args[0].equals("row")){
   values.put(all,true);fragment.initInteractView(source);
   check(fragment.viewPagerInteract.getVisibility()==android.view.View.GONE,
    "Hide the activity row instead of leaving an empty strip");
   fragment.changeInteractionComponent(source);
   check(fragment.viewPagerInteract.getVisibility()==android.view.View.GONE,
    "Refreshing a hidden row must keep it collapsed");
   values.put(all,false);fragment.initInteractView(source);
   check(fragment.viewPagerInteract.getVisibility()==android.view.View.VISIBLE,
    "Turning master off must restore the activity row");
   fragment.viewPagerInteract.setVisibility(android.view.View.INVISIBLE);
   values.put(all,true);fragment.initInteractView(source);
   values.put(all,false);fragment.initInteractView(source);
   check(fragment.viewPagerInteract.getVisibility()==android.view.View.INVISIBLE,
    "Restore the host's original visibility rather than forcing a row visible");
  }else if(args[0].equals("catalog")){
   Set<String> catalog=LiveMenu.activityGroups(Collections.emptyMap()).keySet();
   check(catalog.containsAll(List.of("娱乐新星赛","传奇电竞经理","时光嘉年华")),
    "Known screenshot activities must have switches before visiting their rooms");
  }
 }
}
""",
}


class LiveMenuHooksTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory(dir=ROOT / "build/test-tmp", prefix="live-menu-")
        cls.addClassCleanup(cls.directory.cleanup)
        work = Path(cls.directory.name)
        paths = []
        for name, source in {**SOURCES, **VIEW_FIXTURES, **FIXTURES}.items():
            path = work / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding="utf-8")
            paths.append(path)
        module = ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus"
        cls.classpath = os.pathsep.join(map(str, (work, SDK / "platforms/android-36/android.jar")))
        result = subprocess.run([
            JDK / "bin" / ("javac" + EXE), "-encoding", "UTF-8", "-cp", cls.classpath,
            "-d", work, *paths, module / "HuyaCompatEntry.java", module / "FeatureContext.java", module / "FeatureRegistry.java", module / "CoreFeatureInstaller.java", module / "PageFeatureInstaller.java", module / "ContentFeatureInstaller.java", module / "TaskFeatureInstaller.java", module / "GlassSettings.java",
        ], capture_output=True, text=True)
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)

    def run_case(self, case):
        result = subprocess.run([
            JDK / "bin" / ("java" + EXE), "-cp", self.classpath,
            "io.github.saycm.huyaplus.LiveMenuHooksTest", case,
        ], capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_master_hides_unseen_server_and_inserted_entries(self):
        self.run_case("unseen")

    def test_master_hides_unidentifiable_entries(self):
        self.run_case("unknown")

    def test_initial_and_refreshed_lists_obey_master_and_individual_switches(self):
        self.run_case("refresh")

    def test_activity_master_preserves_quality_and_other_tools(self):
        self.run_case("tools")

    def test_activity_row_collapses_and_restores_with_master(self):
        self.run_case("row")

    def test_screenshot_entries_have_predefined_switches(self):
        self.run_case("catalog")
