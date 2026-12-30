"""Gift-header switches hide complete entries while retaining pager indexes."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_huya_loader_lifecycle import ROOT, JDK, SDK, EXE, SOURCES
from test_navigation_visibility import FIXTURES as VIEWS

PACKAGE = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'
FIXTURES = {name: VIEWS[name] for name in (
    'android/view/View.java', 'android/view/ViewGroup.java', 'android/view/ViewParent.java',
    'android/content/res/Resources.java', 'android/content/res/Configuration.java')}
FIXTURES['io/github/saycm/huyaplus/HeaderTest.java'] = '''package io.github.saycm.huyaplus;
import android.view.*;import android.content.*;import java.util.*;import java.lang.reflect.*;
import io.github.libxposed.api.XposedModule;
import com.duowan.kiwi.props.api.bean.PropTab;
import com.duowan.kiwi.props.impl.view.*;
public class HeaderTest {
 static void check(boolean ok,String why){if(!ok)throw new AssertionError(why);}
 public static void main(String[] args)throws Throwable {
  Map<String,Boolean> choices=new HashMap<>();
  SharedPreferences prefs=(SharedPreferences)Proxy.newProxyInstance(HeaderTest.class.getClassLoader(),new Class<?>[]{SharedPreferences.class},
   (p,m,a)->m.getName().equals("getBoolean")?choices.getOrDefault(a[0],(Boolean)a[1]):null);
  HuyaCompatEntry owner=new HuyaCompatEntry();owner.prefs=prefs;
  new GiftHeaderHooks(owner).install(HeaderTest.class.getClassLoader());
  PropertyContainerViewV2 panel=new PropertyContainerViewV2();
  List<PropTab> tabs=new ArrayList<>();
  for(String title:List.of("礼物","年度","活动","AI工坊","互动","粉丝团","特权","包裹","未知活动"))tabs.add(new PropTab(title));
  PropsViewPager pager=new PropsViewPager();pager.updatePropTabs(tabs);panel.mTabView=pager.mPropTabLayout;panel.allTabs=tabs;
  panel.mTabView.attach(panel.header);panel.mConsumptionMedalContainer.attach(panel.header);
  for(String title:List.of("礼物","年度","活动","AI工坊","互动","粉丝团","特权","包裹")) {
   choices.clear();String key=GiftHeaderHooks.key(title);
   check(key!=null&&GiftVisibility.setting(key),"header setting not synchronized: "+title);
   choices.put(key,true);
   XposedModule.call(pager,"updatePropTabs",new Class<?>[]{List.class},tabs);
   for(int i=0;i<tabs.size();i++)check(pager.cells.get(i).getVisibility()==(tabs.get(i).name.equals(title)?View.GONE:View.VISIBLE),"wrong header entry hidden: "+title);
   check(pager.tabs==tabs&&tabs.size()==9,"pager indexes or caller list changed");
   choices.put(GiftVisibility.ENABLED,false);
   XposedModule.call(pager,"updatePropTabs",new Class<?>[]{List.class},tabs);
   check(pager.cells.stream().allMatch(v->v.getVisibility()==View.VISIBLE),"master off did not restore header");
  }
  choices.clear();choices.put(GiftHeaderHooks.MEDAL,true);
  XposedModule.call(panel,"M",new Class<?>[0]);
  check(panel.mConsumptionMedalContainer.getVisibility()==View.GONE&&panel.mConsumptionMedalGradientOverlay.getVisibility()==View.GONE,"level badge or its touch overlay remains");
  XposedModule.call(panel,"updateConsumptionMedal",new Class<?>[]{com.duowan.HUYA.UserConsumeLevelInfo.class},new com.duowan.HUYA.UserConsumeLevelInfo());
  check(panel.mConsumptionMedalContainer.getVisibility()==View.GONE,"asynchronous level result restored the hidden entry");
  XposedModule.call(panel,"H",new Class<?>[0]);
  check(panel.mConsumptionMedalGradientOverlay.getVisibility()==View.GONE,"posted layout update restored the hidden overlay");
  choices.put(GiftHeaderHooks.MEDAL,false);XposedModule.call(panel,"M",new Class<?>[0]);
  check(panel.mConsumptionMedalContainer.getVisibility()==View.VISIBLE,"level badge did not restore");
  choices.put(GiftHeaderHooks.MEDAL,true);for(PropTab tab:tabs){String key=GiftHeaderHooks.key(tab.name);if(key!=null)choices.put(key,true);}
  XposedModule.call(panel,"M",new Class<?>[0]);check(panel.header.getVisibility()==View.VISIBLE,"unknown entry was hidden");
  tabs.remove(tabs.size()-1);pager.updatePropTabs(tabs);panel.mTabView=pager.mPropTabLayout;
  XposedModule.call(panel,"M",new Class<?>[0]);check(panel.header.getVisibility()==View.GONE,"empty header left a gap");
  choices.clear();XposedModule.call(panel,"M",new Class<?>[0]);
  check(panel.header.getVisibility()==View.VISIBLE,"header cannot be restored");
  check(GiftHeaderHooks.key("包裹").equals(GiftHeaderHooks.key("背包")),"package title alias lost");
  check(!GiftVisibility.setting(GiftVisibility.PREFIX+"header/unknown"),"unknown setting accepted");
 }
}'''
FIXTURES.update({
    'android/content/Context.java': '''package android.content;
public class Context {public static final int MODE_PRIVATE=0;
 public SharedPreferences getSharedPreferences(String name,int mode){return null;}}''',
    'io/github/saycm/huyaplus/TaskLogProvider.java': '''package io.github.saycm.huyaplus;
class TaskLogProvider {static final android.net.Uri URI=null;}''',
    'io/github/saycm/huyaplus/HuyaCompatEntry.java': '''package io.github.saycm.huyaplus;
class HuyaCompatEntry extends io.github.libxposed.api.XposedModule {
 android.content.SharedPreferences prefs;android.content.SharedPreferences preferences(){return prefs;}
 HookBuilder trackedHook(java.lang.reflect.Executable e){return hook(e);}
 void logFailure(Throwable t){throw new AssertionError(t);}void logInfo(String text){}}''',
    'com/duowan/kiwi/props/api/bean/PropTab.java': '''package com.duowan.kiwi.props.api.bean;
public class PropTab {public String name;public PropTab(String name){this.name=name;}}''',
    'com/duowan/kiwi/props/impl/view/PropsViewPager.java': '''package com.duowan.kiwi.props.impl.view;
import android.view.*;import java.util.*;
public class PropsViewPager {
 public List<?> tabs;public final List<View> cells=new ArrayList<>();
 public final ViewGroup strip=new ViewGroup(){public int getChildCount(){return cells.size();}public View getChildAt(int i){return cells.get(i);}};
 public final ViewGroup mPropTabLayout=new ViewGroup(){public int getChildCount(){return 1;}public View getChildAt(int i){return strip;}};
 public void updatePropTabs(List<?> list){tabs=list;while(cells.size()<list.size())cells.add(new View());while(cells.size()>list.size())cells.remove(cells.size()-1);}
}''',
    'com/duowan/kiwi/props/impl/view/PropertyContainerViewV2.java': '''package com.duowan.kiwi.props.impl.view;
import android.view.*;import java.util.*;
public class PropertyContainerViewV2 extends View {
 public ViewGroup mTabView;public List<?> allTabs;
 public final View mConsumptionMedalContainer=new View(),mConsumptionMedalGradientOverlay=new View();public final ViewGroup header=new ViewGroup();
 public PropertyContainerViewV2(){child=header;}
 public void M(){mConsumptionMedalContainer.setVisibility(View.VISIBLE);mConsumptionMedalGradientOverlay.setVisibility(View.VISIBLE);}
 public void H(){mConsumptionMedalGradientOverlay.setVisibility(View.VISIBLE);}
 public void updateConsumptionMedal(com.duowan.HUYA.UserConsumeLevelInfo info){mConsumptionMedalContainer.setVisibility(View.VISIBLE);}
 public void onViewCreated(android.content.Context c){}public void onFrameShow(com.duowan.kiwi.props.api.PropItemFrame.Style s){}
}''',
    'com/duowan/kiwi/props/api/PropItemFrame.java': '''package com.duowan.kiwi.props.api;public class PropItemFrame {public enum Style {PORTRAIT}}''',
    'com/duowan/HUYA/UserConsumeLevelInfo.java': 'package com.duowan.HUYA;public class UserConsumeLevelInfo {}',
    'io/github/libxposed/api/XposedModule.java': SOURCES['io/github/libxposed/api/XposedModule.java'],
})

class GiftHeaderTests(unittest.TestCase):
    def test_each_header_switch_restores_views_without_changing_pager_data(self):
        self.run_header_probe()

    def test_13622_renamed_medal_and_overlay_updates(self):
        self.run_header_probe(modern=True)

    def run_header_probe(self, modern=False):
        self.assertTrue((PACKAGE / 'GiftHeaderHooks.java').exists(), 'Gift header switches are not implemented')
        with tempfile.TemporaryDirectory(prefix='gift-header-') as temp:
            folder=Path(temp);files=[]
            for name,code in FIXTURES.items():
                if modern and name.endswith('PropertyContainerViewV2.java'):
                    code = code.replace('void M()', 'void F()').replace('void H()', 'void A()')
                if modern and name.endswith('HeaderTest.java'):
                    code = code.replace('\"M\"', '\"F\"').replace('\"H\"', '\"A\"')
                path=folder/name;path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text(code,encoding='utf8');files.append(str(path))
            cp=os.pathsep.join((str(folder),str(SDK/'platforms/android-36/android.jar')))
            result=subprocess.run([str(JDK/'bin'/('javac'+EXE)),'-encoding','UTF-8','-cp',cp,'-d',str(folder),*files,
                                   *[str(PACKAGE/(name+'.java')) for name in ('GiftHeaderHooks','GiftVisibility','ViewVisibility')]],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            result=subprocess.run([str(JDK/'bin'/('java'+EXE)),'-cp',cp,'io.github.saycm.huyaplus.HeaderTest'],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
