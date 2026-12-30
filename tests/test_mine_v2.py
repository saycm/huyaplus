"""Exercise the native Mine V2 payload without modifying shared server models."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_huya_loader_lifecycle import SOURCES, ROOT, JDK, SDK, EXE
from test_mine_page import FIXTURES as MINE


FIXTURES = {
    'com/duowan/HUYA/MyTabV2TaskCenter.java': 'package com.duowan.HUYA;public class MyTabV2TaskCenter {}',
    'com/duowan/HUYA/MyTabV2Module.java': '''package com.duowan.HUYA;
public class MyTabV2Module implements Cloneable {
 public int iModuleId,iModuleType;public String sTitle="";
 public java.util.ArrayList<Object> vEntrances=new java.util.ArrayList<>();
 public Object tExtra;
 public Object clone()throws CloneNotSupportedException{return super.clone();}
}''',
    'com/duowan/HUYA/MyTabV2Entrance.java': '''package com.duowan.HUYA;
public class MyTabV2Entrance {
 public String sName,sJumpUrl;public int iEntranceId;
 public MyTabV2Entrance(String name){sName=name;sJumpUrl="route:"+name;}
}''',
    'com/duowan/kiwi/my/mypage/MyPageNewContentView.java': '''package com.duowan.kiwi.my.mypage;
import java.util.List;import com.duowan.HUYA.*;
public class MyPageNewContentView {
 public List<?> rendered;public MyTabV2TaskCenter taskCenter;
 public android.widget.LinearLayout mModuleContainer;
 public void render(List<?> modules,MyTabV2TaskCenter task){rendered=modules;taskCenter=task;}
}''',
    'MineV2Test.java': '''import java.util.*;import java.lang.reflect.*;
import android.content.SharedPreferences;
import com.duowan.HUYA.*;
import com.duowan.kiwi.my.mypage.MyPageNewContentView;
import io.github.libxposed.api.XposedModule;
import io.github.saycm.huyaplus.*;
public class MineV2Test {
 static void check(boolean ok,String why){if(!ok)throw new AssertionError(why);}
 public static void main(String[] args)throws Throwable {
  Set<String> hidden=new HashSet<>();HuyaCompatEntry owner=new HuyaCompatEntry();
  Field prefs=HuyaCompatEntry.class.getDeclaredField("prefs");prefs.setAccessible(true);
  prefs.set(owner,Proxy.newProxyInstance(MineV2Test.class.getClassLoader(),new Class<?>[]{SharedPreferences.class},
   (p,m,v)->m.getName().equals("getBoolean")?hidden.contains(v[0])||Boolean.TRUE.equals(v[1]):null));
  Method init=HuyaCompatEntry.class.getDeclaredMethod("initializeHooks",ClassLoader.class);
  init.setAccessible(true);init.invoke(owner,MineV2Test.class.getClassLoader());
  MyPageNewContentView view=new MyPageNewContentView();
  MyTabV2TaskCenter task=new MyTabV2TaskCenter();
  MyTabV2Module grid=new MyTabV2Module();grid.iModuleId=101;grid.iModuleType=5;
  MyTabV2Entrance keep=new MyTabV2Entrance("我的关注"),drop=new MyTabV2Entrance("我的订单");
  grid.vEntrances.add(keep);grid.vEntrances.add(drop);
  MyTabV2Module unknown=new MyTabV2Module();unknown.iModuleId=102;unknown.iModuleType=99;
  unknown.vEntrances.add(drop);
  List<MyTabV2Module> original=new ArrayList<>(Arrays.asList(grid,unknown));
  Class<?>[] types={List.class,MyTabV2TaskCenter.class};
  hidden.add("mine_hidden/orders");
  XposedModule.call(view,"render",types,original,task);
  MyTabV2Module filtered=(MyTabV2Module)view.rendered.get(0);
  check(filtered!=grid&&filtered.vEntrances.equals(Arrays.asList(keep)),
   "The new Mine grid did not apply the selected entry filter");
  check(view.rendered.get(1)==unknown,"Unknown module types must stay intact");
  check(grid.vEntrances.equals(Arrays.asList(keep,drop))&&view.taskCenter==task,
   "Keep server models, click payloads and task progress unchanged");
  hidden.add("mine_hidden/following");
  XposedModule.call(view,"render",types,original,task);
  check(view.rendered.equals(Arrays.asList(unknown)),"An empty supported grid must not leave a card");
  hidden.clear();
  for(int type:new int[]{3,4,6}){
   MyTabV2Module card=new MyTabV2Module();card.iModuleId=type;card.iModuleType=type;
   String key=type==3?"task_center":type==4?"wallet":"games";
   hidden.add("mine_card_hidden/"+key);
   XposedModule.call(view,"render",types,Arrays.asList(card,unknown),task);
   check(view.rendered.equals(Arrays.asList(unknown)),"New Mine card switch was ignored: "+key);
   hidden.clear();
  }
  XposedModule.call(view,"render",types,original,task);
  check(view.rendered==original,"Turning off all filters must restore the original payload");
 }
}''',
}


class MineV2Test(unittest.TestCase):
    def test_new_native_modules_follow_preferences_and_preserve_payloads(self):
        with tempfile.TemporaryDirectory(prefix='mine-v2-') as directory:
            root = Path(directory)
            sources = []
            for name, content in {**SOURCES, **MINE, **FIXTURES}.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding='utf8')
                sources.append(str(path))
            package = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'
            for name in ('HuyaCompatEntry', 'GlassSettings', 'FeatureContext', 'FeatureRegistry',
                         'CoreFeatureInstaller', 'PageFeatureInstaller', 'ContentFeatureInstaller', 'TaskFeatureInstaller'):
                sources.append(str(package / (name + '.java')))
            cp = os.pathsep.join((str(root), str(SDK / 'platforms/android-36/android.jar')))
            result = subprocess.run([JDK / 'bin' / ('javac' + EXE), '-encoding', 'UTF-8',
                                     '-cp', cp, '-d', root, *sources], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = subprocess.run([JDK / 'bin' / ('java' + EXE), '-cp', cp, 'MineV2Test'],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
