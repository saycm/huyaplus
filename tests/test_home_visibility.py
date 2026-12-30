"""Exercise homepage switches through the real hooks and APK-derived signatures."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_huya_loader_lifecycle import EXE, JDK, ROOT, SDK, SOURCES
from test_navigation_visibility import FIXTURES as NAVIGATION_FIXTURES


FIXTURES = {
    "com/duowan/HUYA/MSectionInfoLocal.java": """
package com.duowan.HUYA;
public class MSectionInfoLocal {
 public String sName,sGameNameShort;
 public MSectionInfoLocal(String name,String shortName){sName=name;sGameNameShort=shortName;}
}
""",
    "com/duowan/kiwi/list/homepage/tab/HotLiveAdapter.java": """
package com.duowan.kiwi.list.homepage.tab;
import java.util.List;
import com.duowan.HUYA.MSectionInfoLocal;
public class HotLiveAdapter {
 public List<MSectionInfoLocal> received;
 public void updateTopGame(List<MSectionInfoLocal> data){received=data;}
}
""",
    "com/duowan/HUYA/HomePageEntranceItem.java": """
package com.duowan.HUYA;
public class HomePageEntranceItem {
 public int iHomePageEntranceType,iIndex;
 public boolean enabled=true;
 public HomePageEntranceItem(int type,int index){iHomePageEntranceType=type;iIndex=index;}
}
""",
    "com/duowan/kiwi/list/view/EntranceItemView.java": """
package com.duowan.kiwi.list.view;
import android.view.View;
import com.duowan.HUYA.HomePageEntranceItem;
import io.github.libxposed.api.XposedModule;
public class EntranceItemView extends View {
 public HomePageEntranceItem mHomePageEntranceItem;
 public boolean isDissimilationActive;
 public boolean enableShowEntry(HomePageEntranceItem item){return item.enabled;}
 public void setHomePageEntranceItem(HomePageEntranceItem item)throws Throwable{
  mHomePageEntranceItem=item;
  isDissimilationActive=false;
  boolean show=item!=null&&(Boolean)XposedModule.call(this,"enableShowEntry",
    new Class<?>[]{HomePageEntranceItem.class},item);
  setVisibility(show?VISIBLE:GONE);
  if(show)isDissimilationActive=true;
 }
}
""",
    "com/duowan/kiwi/listframe/RefreshListener.java": """
package com.duowan.kiwi.listframe;
public interface RefreshListener { enum RefreshMode { REPLACE_ALL,ADD_TO_TAIL } }
""",
    "com/duowan/HUYA/GetMobileSubscribeTabRcmdFlowRsp.java": """
package com.duowan.HUYA;
import java.util.*;
public class GetMobileSubscribeTabRcmdFlowRsp implements Cloneable {
 public ArrayList<String> vMainItem=new ArrayList<>(List.of("live"));
 public ArrayList<String> vMixItem=new ArrayList<>(List.of("video-1","video-2"));
 public ArrayList<String> vTopItem=new ArrayList<>(List.of("avatar"));
 public ArrayList<String> vRecentlyViewedItem=new ArrayList<>(List.of("recent"));
 public ArrayList<String> vLiveReplayItem=new ArrayList<>(List.of("replay"));
 public int iMainHasMore=1,iMixHasMore=1;
 public Object clone(){try{return super.clone();}catch(CloneNotSupportedException e){throw new AssertionError(e);}}
}
""",
    "com/duowan/biz/subscribe/impl/tab/newsubscribe/LoginSubscribeDataPresenter.java": """
package com.duowan.biz.subscribe.impl.tab.newsubscribe;
import com.duowan.HUYA.GetMobileSubscribeTabRcmdFlowRsp;
import com.duowan.kiwi.listframe.RefreshListener.RefreshMode;
public class LoginSubscribeDataPresenter {
 public GetMobileSubscribeTabRcmdFlowRsp received;
 public boolean relatedTitle,hasMore;
 public void handleSubThreeResponse(RefreshMode mode,GetMobileSubscribeTabRcmdFlowRsp rsp,boolean main){
  received=rsp;
  relatedTitle=rsp!=null&&!rsp.vMixItem.isEmpty();
  hasMore=rsp!=null&&(main?rsp.iMainHasMore:rsp.iMixHasMore)==1;
 }
}
""",
    "HomeVisibilityTest.java": """
import android.content.SharedPreferences;
import android.view.View;
import com.duowan.HUYA.*;
import com.duowan.kiwi.list.homepage.tab.HotLiveAdapter;
import com.duowan.kiwi.list.view.EntranceItemView;
import com.duowan.kiwi.listframe.RefreshListener.RefreshMode;
import com.duowan.biz.subscribe.impl.tab.newsubscribe.LoginSubscribeDataPresenter;
import io.github.libxposed.api.XposedModule;
import io.github.saycm.huyaplus.HuyaCompatEntry;
import java.lang.reflect.*;
import java.util.*;

public class HomeVisibilityTest {
 static void check(boolean value,String message){if(!value)throw new AssertionError(message);}
 public static void main(String[] args)throws Throwable{
  Set<String> hidden=new HashSet<>();
  String[] keys=args[0].equals("tabs")
    ?new String[]{"navigation_hidden/home_hot_tab","navigation_hidden/home_entertainment_tab",
      "navigation_hidden/home_annual_team_tab","navigation_hidden/home_annual_finals_tab"}
    :new String[]{"navigation_hidden/home_hot_tab","navigation_hidden/home_game_entry",
      "navigation_hidden/follow_related_video"};
  int mask=Integer.parseInt(args[1]);
  for(int i=0;i<keys.length;i++)if((mask&(1<<i))!=0)hidden.add(keys[i]);
  HuyaCompatEntry hook=new HuyaCompatEntry();
  Field prefs=HuyaCompatEntry.class.getDeclaredField("prefs");prefs.setAccessible(true);
  prefs.set(hook,Proxy.newProxyInstance(HomeVisibilityTest.class.getClassLoader(),
   new Class<?>[]{SharedPreferences.class},
   (proxy,method,a)->hidden.contains(a[0])||Boolean.TRUE.equals(a[1])));
  Method init=HuyaCompatEntry.class.getDeclaredMethod("initializeHooks",ClassLoader.class);
  init.setAccessible(true);init.invoke(hook,HomeVisibilityTest.class.getClassLoader());
  if(args[0].equals("tabs")){
   MSectionInfoLocal follow=new MSectionInfoLocal("关注","");
   MSectionInfoLocal hot=new MSectionInfoLocal("推荐频道","热门");
   MSectionInfoLocal entertainment=new MSectionInfoLocal("娱乐",null);
   MSectionInfoLocal entertainmentShort=new MSectionInfoLocal("频道分类","娱乐");
   MSectionInfoLocal annual=new MSectionInfoLocal("年度团队赛","");
   MSectionInfoLocal annualShort=new MSectionInfoLocal("年度活动","年度团队赛");
   MSectionInfoLocal finals=new MSectionInfoLocal("年度总决选","年度总决选");
   MSectionInfoLocal finalsFull=new MSectionInfoLocal("年度总决赛","");
   MSectionInfoLocal other=new MSectionInfoLocal("年度团队赛预告","其他活动");
   MSectionInfoLocal preview=new MSectionInfoLocal("年度总决选预告","");
   MSectionInfoLocal game=new MSectionInfoLocal("娱乐推荐","游戏");
   List<MSectionInfoLocal> data=List.of(follow,hot,entertainment,entertainmentShort,
     annual,annualShort,finals,finalsFull,other,preview,game);
   List<MSectionInfoLocal> expected=new ArrayList<>();expected.add(follow);
   if((mask&1)==0)expected.add(hot);
   if((mask&2)==0){expected.add(entertainment);expected.add(entertainmentShort);}
   if((mask&4)==0){expected.add(annual);expected.add(annualShort);}
   if((mask&8)==0){expected.add(finals);expected.add(finalsFull);}
   expected.add(other);expected.add(preview);expected.add(game);
   HotLiveAdapter adapter=new HotLiveAdapter();Class<?>[] types={List.class};
   XposedModule.call(adapter,"updateTopGame",types,data);
   check(adapter.received.equals(expected),"Top tab switches must be independent and match exact displayed titles");
   check(data.size()==11&&data.get(2)==entertainment&&annual.sName.equals("年度团队赛"),
     "Keep original immutable data and model fields unchanged");
   hidden.clear();XposedModule.call(adapter,"updateTopGame",types,data);
   check(adapter.received==data,"All switches off must restore the original host list");
   hidden.add(keys[1]);hidden.add(keys[2]);hidden.add(keys[3]);
   MSectionInfoLocal refreshed=new MSectionInfoLocal("新活动", "年度团队赛");
   XposedModule.call(adapter,"updateTopGame",types,List.of(follow,refreshed,
     new MSectionInfoLocal("年度活动", "年度总决选"),new MSectionInfoLocal("娱乐", ""),game));
   check(adapter.received.equals(List.of(follow,game)),"New server tab objects must remain filtered after refresh");
   XposedModule.call(adapter,"updateTopGame",types,new Object[]{null});
   check(adapter.received==null,"Preserve null input");
  }else if(args[0].equals("hot")){
   MSectionInfoLocal follow=new MSectionInfoLocal("关注","");
   MSectionInfoLocal hot=new MSectionInfoLocal("推荐频道","热门");
   MSectionInfoLocal other=new MSectionInfoLocal("热门游戏","娱乐");
   List<MSectionInfoLocal> data=List.of(follow,hot,other);
   HotLiveAdapter adapter=new HotLiveAdapter();
   Class<?>[] types={List.class};
   XposedModule.call(adapter,"updateTopGame",types,data);
   check(adapter.received.equals((mask&1)!=0?List.of(follow,other):data),
     "Only the enabled Hot tab switch may remove the Hot page from the adapter");
   check(data.size()==3&&data.get(1)==hot,"Keep the original immutable tab data");
   hidden.clear();XposedModule.call(adapter,"updateTopGame",types,data);
   check(adapter.received==data,"Switch off must restore the original pages");
   List<MSectionInfoLocal> fallback=List.of(follow,new MSectionInfoLocal("热门",null),other);
   hidden.add(keys[0]);XposedModule.call(adapter,"updateTopGame",types,fallback);
   check(adapter.received.equals(List.of(follow,other)),"Use the full name when short name is absent");
   XposedModule.call(adapter,"updateTopGame",types,new Object[]{null});
   check(adapter.received==null,"Keep null host input unchanged");
  }else if(args[0].equals("game")){
   EntranceItemView entry=new EntranceItemView();
   for(int position:new int[]{1,2,3})for(int type:new int[]{0,1,2,99}){
    HomePageEntranceItem item=new HomePageEntranceItem(type,position);
    entry.setHomePageEntranceItem(item);
    boolean hide=(mask&2)!=0&&type==0;
    check(entry.getVisibility()==(hide?View.GONE:View.VISIBLE),
      "Hide only game-center entries, independent of server-assigned slot");
    check(entry.isDissimilationActive==!hide,"Hidden game entrance must not activate its promo bubble");
   }
   hidden.clear();entry.setHomePageEntranceItem(new HomePageEntranceItem(0,2));
   check(entry.getVisibility()==View.VISIBLE,"Switch off must restore the game entry");
   HomePageEntranceItem disabled=new HomePageEntranceItem(0,1);disabled.enabled=false;
   entry.setHomePageEntranceItem(disabled);
   check(entry.getVisibility()==View.GONE,"Preserve the host's own disabled state");
  }else if(args[0].equals("related")){
   LoginSubscribeDataPresenter presenter=new LoginSubscribeDataPresenter();
   GetMobileSubscribeTabRcmdFlowRsp rsp=new GetMobileSubscribeTabRcmdFlowRsp();
   Class<?>[] types={RefreshMode.class,GetMobileSubscribeTabRcmdFlowRsp.class,boolean.class};
   for(RefreshMode mode:RefreshMode.values()){
    XposedModule.call(presenter,"handleSubThreeResponse",types,mode,rsp,false);
    boolean hide=(mask&4)!=0;
    check(presenter.relatedTitle==!hide,"Related video switch must hide both its title and cards");
    check(presenter.hasMore==!hide,"A hidden video section must not keep requesting empty pages");
    check(presenter.received.vMainItem==rsp.vMainItem&&presenter.received.iMainHasMore==1,
      "Keep followed live rooms and their pagination");
    check(presenter.received.vTopItem==rsp.vTopItem
      &&presenter.received.vRecentlyViewedItem==rsp.vRecentlyViewedItem
      &&presenter.received.vLiveReplayItem==rsp.vLiveReplayItem,
      "Keep avatars, recently watched entries and live replays");
    check(rsp.vMixItem.size()==2&&rsp.iMixHasMore==1,"Do not mutate the shared response or cached videos");
   }
   hidden.clear();XposedModule.call(presenter,"handleSubThreeResponse",types,RefreshMode.REPLACE_ALL,rsp,false);
   check(presenter.received==rsp&&presenter.relatedTitle&&presenter.hasMore,
     "Switch off must restore the original related video response");
   XposedModule.call(presenter,"handleSubThreeResponse",types,RefreshMode.REPLACE_ALL,null,false);
   check(presenter.received==null,"Preserve an empty host response");
  }
 }
}
""",
}


class HomeVisibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory(dir=Path(os.environ.get('HUYA_TEST_TMP', str(ROOT / 'build/test-tmp'))), prefix="home-")
        cls.addClassCleanup(cls.directory.cleanup)
        work = Path(cls.directory.name)
        paths = []
        for name, source in {**SOURCES, **NAVIGATION_FIXTURES, **FIXTURES}.items():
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
        for mask in range(16 if case == "tabs" else 8):
            with self.subTest(switches=mask):
                result = subprocess.run([
                    JDK / "bin" / ("java" + EXE), "-cp", self.classpath,
                    "HomeVisibilityTest", case, str(mask),
                ], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_hot_tab_independent_and_restorable(self):
        self.run_case("hot")

    def test_entertainment_and_annual_tabs_independent_and_restorable(self):
        self.run_case("tabs")

    def test_game_entry_keeps_tasks_publish_and_unknown_entries(self):
        self.run_case("game")

    def test_related_videos_keep_live_rooms_and_other_sections(self):
        self.run_case("related")
