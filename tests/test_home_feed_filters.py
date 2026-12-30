"""Exercise category VOD and subscription recommendations through the real hooks."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_huya_loader_lifecycle import EXE, JDK, ROOT, SDK, SOURCES
from test_home_visibility import FIXTURES as HOME
from test_navigation_visibility import FIXTURES as NAVIGATION


FIXTURES = {
    "com/duowan/biz/subscribe/impl/tab/newsubscribe/component/SubscribeNewVideoComponent.java": """
package com.duowan.biz.subscribe.impl.tab.newsubscribe.component;
public class SubscribeNewVideoComponent { public static class ViewObject {} }
""",
    "com/duowan/kiwi/listframe/component/LineItem.java": """
package com.duowan.kiwi.listframe.component;
public class LineItem {
 private final Object row;
 public LineItem(Object row){this.row=row;}
 public Object getLineItem(){return row;}
}
""",
    "com/duowan/kiwi/list/vo/lizard/LZCategoryViewObject.java": """
package com.duowan.kiwi.list.vo.lizard;
public class LZCategoryViewObject {
 private final Object item;
 public LZCategoryViewObject(Object item){this.item=item;}
 public Object getUserRecItem(){return item;}
}
""",
    "com/duowan/kiwi/list/vo/LiveGridViewObject.java": """
package com.duowan.kiwi.list.vo;
public class LiveGridViewObject {
 public final Object userRecItem;
 public LiveGridViewObject(Object item){userRecItem=item;}
}
""",
    "com/duowan/kiwi/listframe/BaseFeatureConfigFragment.java": """
package com.duowan.kiwi.listframe;
import java.util.List;
import com.duowan.kiwi.listframe.RefreshListener.RefreshMode;
public class BaseFeatureConfigFragment {
 protected Object mPresenter;
 public List<?> received;
 public boolean endRefresh(List<?> data,RefreshMode mode){received=data;return true;}
}
""",
    "com/duowan/kiwi/list/homepage/tab/classification/ClassificationFragment.java": """
package com.duowan.kiwi.list.homepage.tab.classification;
public class ClassificationFragment extends com.duowan.kiwi.listframe.BaseFeatureConfigFragment {}
""",
    "com/duowan/kiwi/list/homepage/tab/classification/HotChildFragment.java": """
package com.duowan.kiwi.list.homepage.tab.classification;
public class HotChildFragment extends com.duowan.kiwi.listframe.BaseFeatureConfigFragment {}
""",
    "com/duowan/biz/subscribe/impl/tab/newsubscribe/component/SubscribeRecommendAnchorListComponent.java": """
package com.duowan.biz.subscribe.impl.tab.newsubscribe.component;
public class SubscribeRecommendAnchorListComponent { public static class ViewObject {} }
""",
    "com/duowan/biz/subscribe/impl/tab/newsubscribe/LoginSubscribeFragment.java": """
package com.duowan.biz.subscribe.impl.tab.newsubscribe;
import java.util.List;
import com.duowan.kiwi.listframe.RefreshListener.RefreshMode;
public class LoginSubscribeFragment extends com.duowan.kiwi.listframe.BaseFeatureConfigFragment {
 public boolean force;
 public boolean visible=true;
 public final java.util.ArrayList<Object> cache=new java.util.ArrayList<>();
 public LoginSubscribeFragment(Object presenter){mPresenter=presenter;}
 private boolean endRefresh(List<?> data,RefreshMode mode,boolean needForceRender)throws Throwable{
  force=needForceRender;
  if(!visible&&!needForceRender){
   if(mode==RefreshMode.REPLACE_ALL)cache.clear();
   if(data!=null)cache.addAll(data);
   return false;
  }
  if(mode==RefreshMode.ADD_TO_TAIL&&!cache.isEmpty()){
   java.util.ArrayList<Object> merged=new java.util.ArrayList<>(cache);
   if(data!=null)merged.addAll(data);
   data=merged;mode=RefreshMode.REPLACE_ALL;
  }
  boolean result=(Boolean)io.github.libxposed.api.XposedModule.call(this,"endRefresh",
    new Class<?>[]{List.class,RefreshMode.class},data,mode);
  cache.clear();return result;
 }
}
""",
    "HomeFeedFiltersTest.java": """
import android.content.SharedPreferences;
import com.duowan.kiwi.listframe.*;
import com.duowan.kiwi.listframe.RefreshListener.RefreshMode;
import com.duowan.kiwi.listframe.component.LineItem;
import com.duowan.kiwi.list.homepage.tab.classification.*;
import com.duowan.kiwi.list.vo.*;
import com.duowan.kiwi.list.vo.lizard.*;
import com.duowan.biz.subscribe.impl.tab.newsubscribe.*;
import com.duowan.biz.subscribe.impl.tab.newsubscribe.component.SubscribeRecommendAnchorListComponent;
import com.duowan.biz.subscribe.impl.tab.newsubscribe.component.SubscribeNewVideoComponent;
import io.github.libxposed.api.XposedModule;
import io.github.saycm.huyaplus.HuyaCompatEntry;
import java.lang.reflect.*;
import java.util.*;

public class HomeFeedFiltersTest {
 public static class User { public int iViewType=7;public Card tMCard=new Card(); }
 public static class Card { public int iCardType=1;public List<Moment> vMomentCard=List.of(new Moment()); }
 public static class Moment { public Object tVideoInfo=new Object(); }
 public static class Presenter {
  public List<?> oldRecLineItemList;
  public Object oldTitleItem,oldCheckAllLabel;
 }
 static void check(boolean value,String message){if(!value)throw new AssertionError(message);}
 static Object call(Object target,Class<?> owner,Class<?>[] types,Object...args)throws Throwable{
  return XposedModule.call(target,"endRefresh",types,args);
 }
 public static void main(String[] args)throws Throwable{
  Set<String> hidden=new HashSet<>();
  String[] keys={"navigation_hidden/category_video","navigation_hidden/follow_recommend_anchor",
    "navigation_hidden/follow_hot_live","navigation_hidden/follow_related_video"};
  int mask=Integer.parseInt(args[1]);
  for(int i=0;i<keys.length;i++)if((mask&(1<<i))!=0)hidden.add(keys[i]);
  HuyaCompatEntry hook=new HuyaCompatEntry();
  Field prefs=HuyaCompatEntry.class.getDeclaredField("prefs");prefs.setAccessible(true);
  prefs.set(hook,Proxy.newProxyInstance(HomeFeedFiltersTest.class.getClassLoader(),
   new Class<?>[]{SharedPreferences.class},(p,m,a)->hidden.contains(a[0])||Boolean.TRUE.equals(a[1])));
  Method init=HuyaCompatEntry.class.getDeclaredMethod("initializeHooks",ClassLoader.class);
  init.setAccessible(true);init.invoke(hook,HomeFeedFiltersTest.class.getClassLoader());
  if(args[0].equals("follow-video")){
   Presenter presenter=new Presenter();
   Object live=new LineItem(new Object()),replay=new LineItem(new Object());
   Object video=new LineItem(new SubscribeNewVideoComponent.ViewObject());
   Object unknown=new LineItem(new Object());
   List<?> input=Collections.unmodifiableList(Arrays.asList(live,video,null,replay,unknown));
   LoginSubscribeFragment page=new LoginSubscribeFragment(presenter);
   Class<?>[] types={List.class,RefreshMode.class,boolean.class};
   hidden.clear();hidden.add(keys[3]);
   for(RefreshMode mode:RefreshMode.values())for(boolean force:new boolean[]{false,true}){
    call(page,LoginSubscribeFragment.class,types,input,mode,force);
    check(page.received.equals(Arrays.asList(live,null,replay,unknown)),"Follow main-list video must be hidden while live and unknown rows survive");
    check(page.force==force&&input.size()==5,"Preserve flags and host list");
   }
   hidden.clear();call(page,LoginSubscribeFragment.class,types,input,RefreshMode.REPLACE_ALL,false);
   check(page.received==input,"Disabled video filter must restore original list");
   page.visible=false;
   call(page,LoginSubscribeFragment.class,types,input,RefreshMode.REPLACE_ALL,false);
   check(page.cache.equals(input),"Keep videos in the original lazy cache");
   hidden.add(keys[3]);page.visible=true;
   call(page,LoginSubscribeFragment.class,types,List.of(live),RefreshMode.ADD_TO_TAIL,false);
   check(page.received.equals(Arrays.asList(live,null,replay,unknown,live)),"Cached main-list videos leaked at final render");
   Object newVideo=new LineItem(new SubscribeNewVideoComponent.ViewObject());
   call(page,LoginSubscribeFragment.class,types,List.of(newVideo),RefreshMode.ADD_TO_TAIL,false);
   check(page.received.isEmpty(),"New page videos leaked");
   BaseFeatureConfigFragment other=new BaseFeatureConfigFragment();
   call(other,BaseFeatureConfigFragment.class,new Class<?>[]{List.class,RefreshMode.class},input,RefreshMode.REPLACE_ALL);
   check(other.received==input,"Follow filter changed an unrelated page");
   hidden.clear();page.visible=false;
   call(page,LoginSubscribeFragment.class,types,input,RefreshMode.REPLACE_ALL,false);
   page.visible=true;
   call(page,LoginSubscribeFragment.class,types,List.of(live),RefreshMode.ADD_TO_TAIL,false);
   check(page.received.contains(video),"Disabled filter failed to restore cached video");
  }else if(args[0].equals("category")){
   User vod=new User(),live=new User(),empty=new User();
   live.tMCard.iCardType=0;empty.tMCard.vMomentCard=List.of();
   Object first=new LineItem(new LZCategoryViewObject(live));
   Object video=new LineItem(new LZCategoryViewObject(vod));
   Object gridVideo=new LineItem(new LiveGridViewObject(vod));
   Object unknown=new LineItem(new Object());
   Object noVideo=new LineItem(new LZCategoryViewObject(empty));
   List<?> input=List.of(first,video,unknown,gridVideo,noVideo);
   Class<?>[] types={List.class,RefreshMode.class};
   for(BaseFeatureConfigFragment page:List.of(new ClassificationFragment(),new HotChildFragment(),
      new BaseFeatureConfigFragment()))for(RefreshMode mode:RefreshMode.values()){
    Object result=call(page,BaseFeatureConfigFragment.class,types,input,mode);
    boolean hide=(mask&1)!=0&&page.getClass()!=BaseFeatureConfigFragment.class;
    check(Boolean.TRUE.equals(result),"Preserve the host refresh result");
    check(page.received.equals(hide?List.of(first,unknown,noVideo):input),
      "Category VOD switch must hide inserted videos while retaining live and unknown rows");
    check(input.size()==5,"Keep the original cached/immutable category list");
   }
   hidden.clear();BaseFeatureConfigFragment page=new ClassificationFragment();
   call(page,BaseFeatureConfigFragment.class,types,input,RefreshMode.REPLACE_ALL);
   check(page.received==input,"Switch off restores the original category response");
   call(page,BaseFeatureConfigFragment.class,types,null,RefreshMode.REPLACE_ALL);
   check(page.received==null,"Keep null host responses unchanged");
  }else{
   Presenter presenter=new Presenter();
   Object followed=new LineItem(new Object());
   Object anchor=new LineItem(new SubscribeRecommendAnchorListComponent.ViewObject());
   Object title=new LineItem(new Object()),hot=new LineItem(new Object()),footer=new LineItem(new Object());
   Object replay=new LineItem(new Object());
   presenter.oldTitleItem=title;presenter.oldRecLineItemList=List.of(hot);presenter.oldCheckAllLabel=footer;
   List<?> input=List.of(followed,anchor,title,hot,footer,replay);
   LoginSubscribeFragment page=new LoginSubscribeFragment(presenter);
   Class<?>[] types={List.class,RefreshMode.class,boolean.class};
   if(args[0].equals("cache")){
    Object next=new LineItem(new Object());
    hidden.clear();page.visible=false;
    call(page,LoginSubscribeFragment.class,types,input,RefreshMode.REPLACE_ALL,false);
    check(page.cache.equals(input),"Lazy cache must retain the original host response");
    hidden.addAll(Arrays.asList(keys));page.visible=true;
    // A later response can replace the presenter's references before cached rows render.
    presenter.oldTitleItem=new LineItem(new Object());
    presenter.oldRecLineItemList=List.of(new LineItem(new Object()));
    presenter.oldCheckAllLabel=new LineItem(new Object());
    call(page,LoginSubscribeFragment.class,types,List.of(next),RefreshMode.ADD_TO_TAIL,false);
    check(page.received.equals(List.of(followed,replay,next)),
      "Cached recommendations must not leak back when the switches are enabled");
    page.visible=false;
    presenter.oldTitleItem=title;presenter.oldRecLineItemList=List.of(hot);presenter.oldCheckAllLabel=footer;
    call(page,LoginSubscribeFragment.class,types,input,RefreshMode.REPLACE_ALL,false);
    check(page.cache.equals(input),"Enabled filtering must not remove rows from the lazy cache");
    hidden.clear();page.visible=true;
    call(page,LoginSubscribeFragment.class,types,List.of(next),RefreshMode.ADD_TO_TAIL,false);
    List<Object> restored=new ArrayList<>(input);restored.add(next);
    check(page.received.equals(restored),"Disabling switches must restore cached recommendations");
    return;
   }
   for(RefreshMode mode:RefreshMode.values())for(boolean force:new boolean[]{false,true}){
    check(Boolean.TRUE.equals(call(page,LoginSubscribeFragment.class,types,input,mode,force)),
      "Keep the host refresh result");
    List<Object> expected=new ArrayList<>(input);
    if((mask&2)!=0)expected.remove(anchor);
    if((mask&4)!=0)expected.removeAll(List.of(title,hot,footer));
    check(page.received.equals(expected),"Follow switches must independently remove complete sections");
    check(page.force==force,"Keep lazy/forced rendering flags");
    check(input.size()==6&&presenter.oldRecLineItemList.size()==1,"Do not mutate presenter caches");
   }
   hidden.clear();call(page,LoginSubscribeFragment.class,types,input,RefreshMode.REPLACE_ALL,false);
   check(page.received==input,"Switch off restores the original follow response");
   hidden.addAll(Arrays.asList(keys));
   call(page,LoginSubscribeFragment.class,types,null,RefreshMode.REPLACE_ALL,false);
   check(page.received==null,"Null follow responses must not be replaced");
   LoginSubscribeFragment noPresenter=new LoginSubscribeFragment(null);
   Object unknownHot=new LineItem(new Object());
   call(noPresenter,LoginSubscribeFragment.class,types,List.of(followed,anchor,unknownHot,replay),
     RefreshMode.REPLACE_ALL,false);
   check(noPresenter.received.equals(List.of(followed,unknownHot,replay)),
     "Missing hot-section metadata must preserve unrelated live cards");
  }
 }
}
""",
}


class HomeFeedFiltersTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory(prefix="home-feed-", ignore_cleanup_errors=True)
        cls.addClassCleanup(cls.folder.cleanup)
        work = Path(cls.folder.name)
        paths = []
        for name, source in {**SOURCES, **NAVIGATION, **HOME, **FIXTURES}.items():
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
        for mask in range(8):
            with self.subTest(switches=mask):
                result = subprocess.run([
                    JDK / "bin" / ("java" + EXE), "-cp", self.classpath,
                    "HomeFeedFiltersTest", case, str(mask),
                ], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_category_video_filter_preserves_live_rooms_and_other_pages(self):
        self.run_case("category")

    def test_follow_recommendations_are_independent_and_restorable(self):
        self.run_case("follow")

    def test_follow_lazy_cache_is_preserved_across_switch_changes(self):
        self.run_case("cache")

    def test_follow_main_video_refresh_pagination_and_lazy_cache(self):
        self.run_case("follow-video")


if __name__ == "__main__":
    unittest.main()
