"""Verify that both Mine page renderers receive only the selected removals."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_huya_loader_lifecycle import EXE, JDK, ROOT, SDK, SOURCES


FIXTURES = {
    "com/duowan/HUYA/MyTabBottomItem.java": """
package com.duowan.HUYA;
public class MyTabBottomItem {
 public String sContent,sAction,sIcon="";
 public MyTabBottomItem(String content,String action){sContent=content;sAction=action;}
}
""",
    "com/duowan/HUYA/MyTabLeftItem.java": """
package com.duowan.HUYA;
public class MyTabLeftItem {
 public String sTitle="",sIcon="",sDarkIcon="",sAction="";
}
""",
    "com/duowan/HUYA/GamePlayInfoModule.java": """
package com.duowan.HUYA;
public class GamePlayInfoModule {
 public java.util.ArrayList<Object> vGamePlayInfo;
 public String sHuyaAction="";
 public java.util.Map<String,String> mpExtInfo;
}
""",
    "android/util/Pair.java": """
package android.util;
public class Pair<F,S> {
 public final F first;
 public final S second;
 public Pair(F first,S second){this.first=first;this.second=second;}
}
""",
    "com/duowan/HUYA/MyTabModuleInfo.java": """
package com.duowan.HUYA;
import java.util.ArrayList;
public class MyTabModuleInfo implements Cloneable {
 public String sId="",sName="";
 public int iTemplateType;
 public Object tLeftItem,tGamePlayInfoModule;
 public ArrayList<Entry> vItems=new ArrayList<>();
 public ArrayList<MyTabBottomItem> vBottomItems=new ArrayList<>();
 public static class Entry {
  public String sId,sTitle,sAction;
  public Entry(String id,String title){sId=id;sTitle=title;sAction="route:"+id;}
 }
 public Object clone() throws CloneNotSupportedException {return super.clone();}
}
""",
    "com/duowan/HUYA/DynamicItem.java": """
package com.duowan.HUYA;
import java.util.*;
public class DynamicItem implements Cloneable {
 public String sTemplateUrl="?_name=MyTabNewFourEachLineModule";
 public Value tData=new Value();
 public Object clone() throws CloneNotSupportedException {return super.clone();}
 public static class Value implements Cloneable {
  public long lIntegar;
  public String sString="";
  public Map<String,Value> mpObject=new HashMap<>();
  public ArrayList<Value> vArray=new ArrayList<>();
  public Object clone() throws CloneNotSupportedException {return super.clone();}
 }
}
""",
    "com/duowan/kiwi/my/utils/MyTabModuleViewCreator.java": """
package com.duowan.kiwi.my.utils;
import android.content.Context;
import android.util.Pair;
import com.duowan.HUYA.MyTabModuleInfo;
public class MyTabModuleViewCreator {
 public MyTabModuleInfo rendered;
 private Pair<Boolean,Object> createByTemplateType(Context context,MyTabModuleInfo module) {
  int count=module.vItems.size();
  if(module.iTemplateType==3&&count!=4&&count!=5
    ||module.iTemplateType==7&&count!=3||module.iTemplateType==8&&count!=6)
   throw new IllegalStateException("fixed layout no longer matches its item count");
  for(MyTabModuleInfo.Entry entry:module.vItems){if(entry==null)throw new AssertionError("null item");}
  rendered=module;
  return new Pair<>(true,null);
 }
 public String click(int index){return rendered.vItems.get(index).sAction;}
 public String clickBottom(int index){return rendered.vBottomItems.get(index).sAction;}
}
""",
    "com/duowan/kiwi/my/MyRecordNew.java": """
package com.duowan.kiwi.my;
import android.content.Context;
import android.view.View;
import com.duowan.HUYA.DynamicItem;
public class MyRecordNew {
 public DynamicItem rendered;
 private View createLizardModuleView(Context context,DynamicItem module) {
  rendered=module;
  return null;
 }
}
""",
    "io/github/saycm/huyaplus/MinePageTest.java": """
package io.github.saycm.huyaplus;
import android.content.Context;
import android.content.SharedPreferences;
import android.util.Pair;
import com.duowan.HUYA.DynamicItem;
import com.duowan.HUYA.DynamicItem.Value;
import com.duowan.HUYA.MyTabModuleInfo;
import com.duowan.HUYA.MyTabModuleInfo.Entry;
import com.duowan.kiwi.my.MyRecordNew;
import com.duowan.kiwi.my.utils.MyTabModuleViewCreator;
import io.github.libxposed.api.XposedModule;
import java.lang.reflect.*;
import java.util.*;

public class MinePageTest {
 static void check(boolean condition,String message) {
  if(!condition) throw new AssertionError(message);
 }
 static Value number(long value) {Value v=new Value();v.lIntegar=value;return v;}
 static Value text(String value) {Value v=new Value();v.sString=value;return v;}
 static Value row(long id,String title) {
  Value v=new Value();
  v.mpObject.put("id",number(id));v.mpObject.put("title",text(title));
  return v;
 }
 static Object nativeRender(MyTabModuleViewCreator creator,MyTabModuleInfo module) throws Throwable {
  return XposedModule.call(creator,"createByTemplateType",
   new Class<?>[]{Context.class,MyTabModuleInfo.class},null,module);
 }
 static void lizardRender(MyRecordNew page,DynamicItem module) throws Throwable {
  XposedModule.call(page,"createLizardModuleView",
   new Class<?>[]{Context.class,DynamicItem.class},null,module);
 }
 public static void main(String[] args) throws Throwable {
  HuyaCompatEntry hook=new HuyaCompatEntry();
  Set<String> hidden=new HashSet<>();
  Field prefs=HuyaCompatEntry.class.getDeclaredField("prefs");
  prefs.setAccessible(true);
  prefs.set(hook,Proxy.newProxyInstance(MinePageTest.class.getClassLoader(),
   new Class<?>[]{SharedPreferences.class},
   (proxy,method,values)->hidden.contains(values[0])||Boolean.TRUE.equals(values[1])));
  Method initialize=HuyaCompatEntry.class.getDeclaredMethod("initializeHooks",ClassLoader.class);
  initialize.setAccessible(true);
  initialize.invoke(hook,MinePageTest.class.getClassLoader());
  MyTabModuleViewCreator creator=new MyTabModuleViewCreator();
  MyRecordNew page=new MyRecordNew();
  List<String> shortcuts=new ArrayList<>();
  for(GlassSettings.MineEntry entry:GlassSettings.MineEntry.values()){
   if(entry.group==0)shortcuts.add(entry.title);
  }
  check(shortcuts.equals(Arrays.asList("我的关注","历史/收藏","我的订单","我的预约",
    "粉丝徽章","我的守护","虎牙贵族","创作中心","佣金兑换")),
   "All shortcuts, including commission redemption, need individual switches");
  Set<String> keys=new HashSet<>();
  for(GlassSettings.MineEntry entry:GlassSettings.MineEntry.values()) {
   check(keys.add(entry.key),"Each switch must have its own key");
   MyTabModuleInfo module=new MyTabModuleInfo();
   module.sId=entry.group==0?"31":entry.group==1?"23":"7";
   Entry selected=new Entry("",entry.title);
   Entry untouched=new Entry("9900","未选中的入口");
   module.vItems.addAll(Arrays.asList(untouched,selected,untouched));
   DynamicItem item=new DynamicItem();
   item.tData.mpObject.put("id",number(entry.group==0?13:Long.parseLong(module.sId)));
   Value rows=new Value(),selectedRow=row(0,entry.title),untouchedRow=row(9900,"未选中的入口");
   rows.vArray.addAll(Arrays.asList(untouchedRow,selectedRow,untouchedRow));
   item.tData.mpObject.put("items",rows);
   nativeRender(creator,module);lizardRender(page,item);
   check(creator.rendered==module&&page.rendered==item,"Default must keep all rows");
   hidden.add(entry.key);
   nativeRender(creator,module);lizardRender(page,item);
   check(creator.rendered.vItems.equals(Arrays.asList(untouched,untouched))
     &&creator.rendered.vBottomItems.isEmpty(),"Native switch did not compact "+entry.title);
   check(page.rendered.tData.mpObject.get("items").vArray.equals(Arrays.asList(untouchedRow,untouchedRow)),
     "Lizard switch did not compact "+entry.title);
   check(module.vItems.size()==3&&module.vBottomItems.isEmpty()&&rows.vArray.size()==3,
     "Filtering changed the original page data");
   hidden.remove(entry.key);
   nativeRender(creator,module);lizardRender(page,item);
   check(creator.rendered==module&&page.rendered==item,"Disabling the switch must restore the row");
  }
  MyTabModuleInfo shortcutsGrid=new MyTabModuleInfo();
  shortcutsGrid.sId="31";
  shortcutsGrid.vItems.add(new Entry("607",""));
  shortcutsGrid.vItems.add(new Entry("575",""));
  shortcutsGrid.vItems.add(new Entry("581",""));
  hidden.addAll(Arrays.asList("mine_hidden/following","mine_hidden/history","mine_hidden/fan_badge"));
  check(Boolean.FALSE.equals(((Pair<?,?>)nativeRender(creator,shortcutsGrid)).first),
    "The new native shortcut IDs must be recognized and an empty grid must be omitted");
  hidden.clear();
  hidden.add(GlassSettings.MineEntry.GAMES.key);
  MyTabModuleInfo games=new MyTabModuleInfo();
  games.sName="游戏服务";
  games.vItems.add(new Entry("281","备用游戏标题"));
  check(Boolean.FALSE.equals(((Pair<?,?>)nativeRender(creator,games)).first),
    "A grid with all its rows hidden must be omitted");
  DynamicItem lizardGames=new DynamicItem();
  lizardGames.tData.mpObject.put("name",text("游戏服务"));
  Value rows=new Value();
  rows.vArray.add(row(281,"备用游戏标题"));
  lizardGames.tData.mpObject.put("items",rows);
  page.rendered=null;
  lizardRender(page,lizardGames);
  check(page.rendered==null,"A Lizard grid with all its rows hidden must be omitted");
  for(String specialTemplate:new String[]{"?_name=MyTabSevenModule",
    "lizard://mine/card?_name=MyTabSevenModule&version=2","MyTabSevenModule",
    "lizard://mine/MyTabSevenModule","?_name=UnknownFutureTemplate"}){
   lizardGames.sTemplateUrl=specialTemplate;
   Value specialContent=text("independent gameplay content");
   lizardGames.tData.mpObject.put("specialContent",specialContent);
   page.rendered=null;lizardRender(page,lizardGames);
   check(page.rendered==lizardGames,"Hiding shortcuts removed a special or unknown template: "+specialTemplate);
   check(page.rendered.tData.mpObject.get("specialContent")==specialContent&&rows.vArray.size()==1,
    "Special card data must remain unchanged");
  }
  games.sName="我的游戏";
  nativeRender(creator,games);
  check(creator.rendered==games,"An unrelated native module must keep its original data");
  hidden.clear();
  for(int template:new int[]{0,1,3,7,8}){
   hidden.clear();
   GlassSettings.MineEntry[] choices={GlassSettings.MineEntry.FOLLOWING,GlassSettings.MineEntry.HISTORY,
    GlassSettings.MineEntry.ORDERS,GlassSettings.MineEntry.RESERVATIONS,
    GlassSettings.MineEntry.FAN_BADGE,GlassSettings.MineEntry.GUARD};
   int count=template==3?5:template==7?3:6;
   MyTabModuleInfo fixed=new MyTabModuleInfo();fixed.sId="31";fixed.iTemplateType=template;
   for(int i=0;i<count;i++)fixed.vItems.add(new Entry(String.valueOf(i),choices[i].title));
   nativeRender(creator,fixed);
   check(creator.rendered==fixed,"Unfiltered templates must be preserved");
   for(int mask=1;mask<(1<<count);mask++){
    hidden.clear();List<Entry> expected=new ArrayList<>();
    for(int i=0;i<count;i++){
     if((mask&(1<<i))!=0)hidden.add(choices[i].key);else expected.add(fixed.vItems.get(i));
    }
    Pair<?,?> result=(Pair<?,?>)nativeRender(creator,fixed);
    if(expected.isEmpty())check(Boolean.FALSE.equals(result.first),"Empty fixed template must be omitted");
    else{
     check(creator.rendered.iTemplateType==0,"Filtered ordinary shortcuts must use the variable grid");
     check(creator.rendered.vItems.equals(expected),"Kept items must retain their objects and order");
     for(int i=0;i<expected.size();i++)check(creator.click(i).equals(expected.get(i).sAction),
       "Filtering shifted the native click target");
    }
    check(fixed.iTemplateType==template&&fixed.vItems.size()==count,"Host template data was mutated");
   }
  }
  hidden.clear();hidden.add(GlassSettings.MineEntry.ORDERS.key);
  MyTabModuleInfo bottom=new MyTabModuleInfo();bottom.sId="31";bottom.iTemplateType=4;
  Entry following=new Entry("607","我的关注"),history=new Entry("575","历史/收藏");
  bottom.vItems.addAll(Arrays.asList(following,new Entry("365","我的订单"),history));
  com.duowan.HUYA.MyTabBottomItem scroll=new com.duowan.HUYA.MyTabBottomItem("保留底部内容","bottom:route");
  bottom.vBottomItems.add(scroll);nativeRender(creator,bottom);
  check(creator.rendered.iTemplateType==4&&creator.rendered.vItems.equals(Arrays.asList(following,history))
    &&creator.rendered.vBottomItems.equals(Arrays.asList(scroll)),
    "Bottom items must keep their own type, list and original renderer");
  check(creator.click(0).equals(following.sAction)&&creator.click(1).equals(history.sAction),
    "Unhidden following/bottom routes changed");
  check(creator.clickBottom(0).equals(scroll.sAction),"Bottom route changed");
  bottom.iTemplateType=0;
  bottom.tLeftItem=new Object();nativeRender(creator,bottom);
  check(creator.rendered==bottom,"Unknown left content must not be discarded during normalization");
  bottom.tLeftItem=null;bottom.tGamePlayInfoModule=new Object();nativeRender(creator,bottom);
  check(creator.rendered==bottom,"Special gameplay module must retain its own renderer");
  for(int template:new int[]{0,1,3,4,6,7,8}){
   MyTabModuleInfo optional=new MyTabModuleInfo();optional.sId="31";optional.iTemplateType=template;
   optional.vItems.addAll(Arrays.asList(following,new Entry("365","我的订单"),history));
   int count=template==3?5:template==8?6:3;
   while(optional.vItems.size()<count)optional.vItems.add(new Entry("9900","保留入口"));
   List<Entry> expected=new ArrayList<>(optional.vItems);expected.remove(1);
   com.duowan.HUYA.MyTabLeftItem left=new com.duowan.HUYA.MyTabLeftItem();
   com.duowan.HUYA.GamePlayInfoModule gameplay=new com.duowan.HUYA.GamePlayInfoModule();
   gameplay.vGamePlayInfo=new ArrayList<>();gameplay.mpExtInfo=new HashMap<>();
   optional.tLeftItem=left;optional.tGamePlayInfoModule=gameplay;
   nativeRender(creator,optional);
   check(creator.rendered!=optional&&creator.rendered.iTemplateType==(template==4?4:0)
     &&creator.rendered.vItems.equals(expected),
    "Empty optional wire structs must not disable Mine filtering: template="+template);
   check(optional.tLeftItem==left&&optional.tGamePlayInfoModule==gameplay
     &&optional.vItems.size()==count,"Filtering mutated optional host structs");
   left.sTitle="special left content";nativeRender(creator,optional);
   check(template==4?creator.rendered.tLeftItem==left:creator.rendered==optional,
    "Nonempty left content must be preserved");
   left.sTitle="";gameplay.vGamePlayInfo.add(new Object());nativeRender(creator,optional);
   check(template==4?creator.rendered.tGamePlayInfoModule==gameplay:creator.rendered==optional,
    "Nonempty gameplay content must be preserved");
   gameplay.vGamePlayInfo.clear();gameplay.sHuyaAction="special gameplay route";
   nativeRender(creator,optional);
   check(template==4?creator.rendered.tGamePlayInfoModule==gameplay:creator.rendered==optional,
    "Gameplay action must be preserved");
   gameplay.sHuyaAction="";gameplay.mpExtInfo.put("future","value");
   nativeRender(creator,optional);
   check(template==4?creator.rendered.tGamePlayInfoModule==gameplay:creator.rendered==optional,
    "Gameplay metadata must be preserved");
  }
  if("gameplay-only".equals(args.length==0?"":args[0])){
   hidden.clear();hidden.add(GlassSettings.MineEntry.ORDERS.key);
   MyTabModuleInfo gameplayOnly=new MyTabModuleInfo();gameplayOnly.sId="31";gameplayOnly.iTemplateType=4;
   Entry order=new Entry("365","我的订单");gameplayOnly.vItems.add(order);
   com.duowan.HUYA.GamePlayInfoModule gameplay=new com.duowan.HUYA.GamePlayInfoModule();
   gameplay.vGamePlayInfo=new ArrayList<>();gameplay.mpExtInfo=new HashMap<>();
   gameplayOnly.tGamePlayInfoModule=gameplay;
   for(int content=0;content<3;content++){
    gameplay.vGamePlayInfo.clear();gameplay.sHuyaAction="";gameplay.mpExtInfo.clear();
    if(content==0)gameplay.vGamePlayInfo.add(new Object());
    else if(content==1)gameplay.sHuyaAction="special gameplay route";
    else gameplay.mpExtInfo.put("future","value");
    Pair<?,?> result=(Pair<?,?>)nativeRender(creator,gameplayOnly);
    check(Boolean.TRUE.equals(result.first),"Hiding all shortcuts removed nonempty gameplay content");
    check(creator.rendered.iTemplateType==4&&creator.rendered.vItems.isEmpty()
      &&creator.rendered.tGamePlayInfoModule==gameplay,"Gameplay content must keep its own renderer");
    check(gameplayOnly.vItems.equals(Arrays.asList(order)),"Hiding shortcuts mutated the original gameplay module");
   }
   gameplay.mpExtInfo.clear();
   check(Boolean.FALSE.equals(((Pair<?,?>)nativeRender(creator,gameplayOnly)).first),
    "A module without shortcuts or gameplay content must still be omitted");
   return;
  }
  DynamicItem fixedLizard=new DynamicItem();fixedLizard.sTemplateUrl="?_name=MyTabNewFourAndTwoModule";
  fixedLizard.tData.mpObject.put("id",number(13));Value fixedRows=new Value();
  fixedRows.vArray.addAll(Arrays.asList(row(607,"我的关注"),row(365,"我的订单"),row(575,"历史/收藏")));
  fixedLizard.tData.mpObject.put("items",fixedRows);lizardRender(page,fixedLizard);
  check(page.rendered.sTemplateUrl.equals("?_name=MyTabNewFourEachLineModule"),
    "Filtered Lizard shortcuts must select the host's variable grid");
  check(page.rendered.tData.mpObject.get("items").vArray.equals(Arrays.asList(fixedRows.vArray.get(0),fixedRows.vArray.get(2))),
    "Lizard click payloads must keep the original item objects");
  check(fixedLizard.sTemplateUrl.equals("?_name=MyTabNewFourAndTwoModule")&&fixedRows.vArray.size()==3,
    "Lizard normalization mutated the host payload");
  fixedLizard.sTemplateUrl="?_name=UnknownFutureTemplate";lizardRender(page,fixedLizard);
  check(page.rendered==fixedLizard,"Unknown templates must preserve native layout and data together");
  DynamicItem fiveGames=new DynamicItem();fiveGames.sTemplateUrl="?_name=MyTabNewFiveEachLineModule";
  fiveGames.tData.mpObject.put("id",number(23));fiveGames.tData.mpObject.put("name",text("游戏服务"));
  Value gameRows=new Value();fiveGames.tData.mpObject.put("items",gameRows);
  hidden.clear();
  for(GlassSettings.MineEntry entry:GlassSettings.MineEntry.values()){
   if(entry.group==1){gameRows.vArray.add(row(0,entry.title));hidden.add(entry.key);}
  }
  page.rendered=null;lizardRender(page,fiveGames);
  check(page.rendered==null,"All five selected game-service entries must omit the entire dynamic module");
  check(gameRows.vArray.size()==5,"Removing a dynamic module mutated its original rows");
  fiveGames.sTemplateUrl="?_name=MyTabNewFourOrFiveModule";
  if(args.length>0)fiveGames.sTemplateUrl=args[0];
  String originalTemplate=fiveGames.sTemplateUrl;
  String expectedTemplate=originalTemplate.replace("MyTabNewFiveEachLineModule","MyTabNewFourEachLineModule")
    .replace("MyTabNewFourOrFiveModule","MyTabNewFourEachLineModule");
  List<GlassSettings.MineEntry> gameEntries=new ArrayList<>();
  for(GlassSettings.MineEntry entry:GlassSettings.MineEntry.values())if(entry.group==1)gameEntries.add(entry);
  for(int mask=1;mask<32;mask++){
   hidden.clear();List<Value> expected=new ArrayList<>();
   for(int i=0;i<gameEntries.size();i++){
    if((mask&(1<<i))!=0)hidden.add(gameEntries.get(i).key);else expected.add(gameRows.vArray.get(i));
   }
   page.rendered=null;lizardRender(page,fiveGames);
   if(expected.isEmpty())check(page.rendered==null,"All hidden game-service rows must omit the module");
   else{
    check(page.rendered.sTemplateUrl.equals(expectedTemplate),
     "Partial game-service filtering must use the variable grid");
    check(page.rendered.tData.mpObject.get("items").vArray.equals(expected),
     "Each of the five game-service switches must keep unselected original rows");
   }
   check(gameRows.vArray.size()==5&&fiveGames.sTemplateUrl.equals(originalTemplate),
    "Partial game-service filtering mutated the original template or rows");
  }
 }
}
""",
}


class MinePageTest(unittest.TestCase):
    def test_individual_switches_filter_both_renderers_without_mutating_host_data(self):
        self.run_page_probe()

    def test_all_hidden_shortcuts_preserve_standalone_gameplay_content(self):
        self.run_page_probe("gameplay-only")

    def test_five_column_game_services_support_every_hide_combination(self):
        self.run_page_probe("?_name=MyTabNewFiveEachLineModule")

    def test_template_routing_parameters_survive_filtering(self):
        self.run_page_probe("lizard://mine/card?version=2&_name=MyTabNewFourOrFiveModule&source=mine#content")

    def run_page_probe(self, *args):
        with tempfile.TemporaryDirectory(prefix="huya-mine-") as folder:
            work = Path(folder)
            sources = []
            for name, content in {**SOURCES, **FIXTURES}.items():
                file = work / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(content, encoding="utf-8")
                sources.append(file)
            module = ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus"
            classes = work / "classes"
            android = SDK / "platforms/android-36/android.jar"
            result = subprocess.run([
                JDK / "bin" / ("javac" + EXE), "-encoding", "UTF-8", "-cp", android,
                "-d", classes, *sources, module / "HuyaCompatEntry.java",
                module / "FeatureContext.java",
                module / "FeatureRegistry.java", module / "TaskFeatureInstaller.java",
                module / "CoreFeatureInstaller.java",
                module / "PageFeatureInstaller.java",
                module / "ContentFeatureInstaller.java",
                module / "GlassSettings.java",
            ], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = subprocess.run([
                JDK / "bin" / ("java" + EXE), "-cp", os.pathsep.join(map(str, (classes, android))),
                "io.github.saycm.huyaplus.MinePageTest", *args,
            ], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
