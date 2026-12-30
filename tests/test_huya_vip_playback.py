"""Exercise VIP ad filtering and the local 4K playback branch."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_huya_display_ads import DISPLAY_SOURCES
from test_huya_loader_lifecycle import JDK, ROOT, SDK


VIP_SOURCES = dict(DISPLAY_SOURCES)
VIP_SOURCES.update({
    "com/duowan/HUYA/LiveRoomPopupWindowSummary.java": """
package com.duowan.HUYA;
public class LiveRoomPopupWindowSummary {
 public int iIsNoShowForPlatformVip;
}
""",
    "com/duowan/kiwi/popup/api/PopupItem.java": """
package com.duowan.kiwi.popup.api;
import com.duowan.HUYA.LiveRoomPopupWindowSummary;
public class PopupItem {
 public LiveRoomPopupWindowSummary summary=new LiveRoomPopupWindowSummary();
 public String getBusinessKey(){return "manual";}
 public LiveRoomPopupWindowSummary getSummary(){return summary;}
}
""",
    "com/duowan/kiwi/popup/impl/pubscreen/PopupStrategyConditionHelper.java": """
package com.duowan.kiwi.popup.impl.pubscreen;
import com.duowan.kiwi.popup.api.PopupItem;
public class PopupStrategyConditionHelper {
 public int checks;
 public boolean checkPlatformVipFilter(PopupItem item){
  checks++;
  if(item==null)throw new IllegalArgumentException("popupItem");
  return true;
 }
}
""",
    "com/duowan/kiwi/platformvip/impl/PlatformVIPModule.java": """
package com.duowan.kiwi.platformvip.impl;
public class PlatformVIPModule {
 public boolean isActive(){return false;}
 public boolean isActive(int scene){return false;}
 public boolean isActiveInLiveRoom(){return false;}
 public boolean isEnabled(){return false;}
 public boolean isLiveRoomSupportVIP(){return false;}
 public boolean isExperimentEnabled(){return false;}
 public boolean isReplayAuthRequired(){return true;}
}
""",
    "com/duowan/kiwi/platformvip/api/PlatformVIPState.java": """
package com.duowan.kiwi.platformvip.api;
public class PlatformVIPState {
 public int badgeType;
 public boolean isActive(){return false;}
 public boolean isActiveInLiveRoom(){return false;}
 public boolean isLiveRoomSupportVIP(){return false;}
 public boolean isPidWhite(){return false;}
 public boolean getNeedAuthForReplay(){return true;}
 public long getExpireTimestamp(){return 0L;}
}
""",
    "com/duowan/kiwi/platformvip/impl/PlatformVIPComponent.java": """
package com.duowan.kiwi.platformvip.impl;
public class PlatformVIPComponent {
 private boolean isVIPExperimentEnabled(){return false;}
}
""",
    "com/duowan/kiwi/my/myrecorditem/UserInfoItemNative.java": """
package com.duowan.kiwi.my.myrecorditem;
import com.duowan.kiwi.platformvip.api.PlatformVIPState;
public class UserInfoItemNative {
 public boolean loggedIn=true;
 public int queries,clicks;
 private int mapVipType(PlatformVIPState state){
  queries++;return !loggedIn||state==null?-1:state.badgeType;
 }
 public int mapVipType(String other){return 0;}
 public void clickVip(){clicks++;}
}
""",
    "com/duowan/kiwi/my/myrecorditem/UserInfoItem.java": """
package com.duowan.kiwi.my.myrecorditem;
import com.duowan.kiwi.platformvip.api.PlatformVIPState;
public class UserInfoItem {
 public boolean loggedIn=true;
 public int queries,clicks;
 private int mapVipType(PlatformVIPState state){
  queries++;return !loggedIn||state==null?-1:state.badgeType;
 }
 public int mapVipType(String other){return 0;}
 public void clickVip(){clicks++;}
}
""",
    "com/duowan/kiwi/my/mypage/MyPageHeaderCardView.java": """
package com.duowan.kiwi.my.mypage;
public class MyPageHeaderCardView {
 public int identity,calls;
 public void setIdentity(int value){identity=value;calls++;}
}
""",
    "com/duowan/kiwi/live/model/MultiBitrateInfo.java": """
package com.duowan.kiwi.live.model;
public class MultiBitrateInfo {
 public int bitrate;
 public int iEnable=0;
 public int iEnableMethod=5;
 public long lTrialViewTime;
 public MultiBitrateInfo(int bitrate){this.bitrate=bitrate;}
}
""",
    "com/duowan/kiwi/live/vip4k/Vip4KPlayHelper.java": """
package com.duowan.kiwi.live.vip4k;
import com.duowan.kiwi.live.model.MultiBitrateInfo;
import io.github.libxposed.api.XposedModule;
public class Vip4KPlayHelper {
 public boolean loggedIn=true;
 public int loginPanels,trialTimers,vipWaits;
 public boolean vipEnterPending;
 public boolean isPlatformVipActive(){return false;}
 public boolean handleVip4KClick(MultiBitrateInfo rateItem)throws Throwable {
  if(rateItem==null)throw new IllegalArgumentException("rateItem");
  if(!loggedIn){loginPanels++;return true;}
  boolean vip=(Boolean)XposedModule.call(this,"isPlatformVipActive",new Class<?>[0]);
  if(vip){vipWaits++;vipEnterPending=true;return false;}
  if(rateItem.lTrialViewTime<=0)return true;
  trialTimers++;return false;
 }
}
""",
    "VipPlaybackTest.java": """
import android.content.SharedPreferences;
import java.lang.reflect.*;
import com.duowan.kiwi.live.model.MultiBitrateInfo;
import com.duowan.kiwi.live.vip4k.Vip4KPlayHelper;
import com.duowan.kiwi.platformvip.impl.PlatformVIPModule;
import com.duowan.kiwi.popup.api.PopupItem;
import com.duowan.kiwi.popup.impl.pubscreen.PopupStrategyConditionHelper;
import io.github.libxposed.api.XposedModule;
import io.github.saycm.huyaplus.GlassSettings;
import io.github.saycm.huyaplus.HuyaCompatEntry;
public class VipPlaybackTest {
 public static class WrongComponent {
  public String isVIPExperimentEnabled(){return "unchanged";}
 }
 public static class WrongBadge {
  private String mapVipType(com.duowan.kiwi.platformvip.api.PlatformVIPState state){return "unchanged";}
 }
 static void check(boolean value,String message){
  if(!value)throw new AssertionError(message);
 }
 static Object call(Object target,String name,Class<?>[] types,Object... args)throws Throwable {
  return XposedModule.call(target,name,types,args);
 }
 public static void main(String[] args)throws Throwable {
  ClassLoader loader=VipPlaybackTest.class.getClassLoader();
  if(args[0].equals("badge-missing")||args[0].equals("badge-wrong-type")){
   loader=new ClassLoader(loader){
    public Class<?> loadClass(String name)throws ClassNotFoundException {
     if(name.equals("com.duowan.kiwi.my.myrecorditem.UserInfoItemNative")){
      if(args[0].equals("badge-missing"))throw new ClassNotFoundException(name);
      return WrongBadge.class;
     }
     return super.loadClass(name);
    }
   };
  }
  if(args[0].equals("platform-missing")||args[0].equals("platform-wrong-type")){
   loader=new ClassLoader(loader){
    public Class<?> loadClass(String name)throws ClassNotFoundException {
     if(name.equals("com.duowan.kiwi.platformvip.impl.PlatformVIPComponent")){
      if(args[0].equals("platform-missing"))throw new ClassNotFoundException(name);
      return WrongComponent.class;
     }
     return super.loadClass(name);
    }
   };
  }
  if(args[0].equals("missing-4k")){
   loader=new ClassLoader(loader){
    public Class<?> loadClass(String name)throws ClassNotFoundException {
     if(name.equals("com.duowan.kiwi.live.vip4k.Vip4KPlayHelper"))
      throw new ClassNotFoundException(name);
     return super.loadClass(name);
    }
   };
  }
  Method init=HuyaCompatEntry.class.getDeclaredMethod("initializeHooks",ClassLoader.class);
  HuyaCompatEntry entry=new HuyaCompatEntry();
  if(!args[0].equals("no-preferences")){
   Boolean vip4k=switch(args[0]){
    case "4k","login","missing-4k" -> true;
    case "disabled-4k" -> false;
    default -> null;
   };
   Field prefs=HuyaCompatEntry.class.getDeclaredField("prefs");
   prefs.setAccessible(true);
   prefs.set(entry,Proxy.newProxyInstance(loader,new Class<?>[]{SharedPreferences.class},
    (proxy,method,values)->
     "vip_local_state".equals(values[0])?
      (args[0].startsWith("platform-")||args[0].startsWith("badge-")||args[0].startsWith("header-"))
       &&!args[0].equals("platform-disabled")&&!args[0].equals("badge-disabled"):
     GlassSettings.KEY_VIP_4K.equals(values[0])&&vip4k!=null?vip4k:values[1]));
  }
  init.setAccessible(true);init.invoke(entry,loader);
  if(args[0].equals("header-13622")){
   var header=new com.duowan.kiwi.my.mypage.MyPageHeaderCardView();
   for(int value:new int[]{0,1,2,3,4,5,6,7}){
    call(header,"setIdentity",new Class<?>[]{int.class},value);
    check(header.identity==(value==2?5:value),
     "Only the logged-in non-member header identity should use the local VIP visual");
   }
   check(header.calls==8,"Run the original header renderer once for every update");
  }else if(args[0].startsWith("badge-")){
   boolean enabled=args[0].equals("badge-enabled");
   Class<?> stateType=com.duowan.kiwi.platformvip.api.PlatformVIPState.class;
   for(Object item:new Object[]{new com.duowan.kiwi.my.myrecorditem.UserInfoItemNative(),
     new com.duowan.kiwi.my.myrecorditem.UserInfoItem()}){
    com.duowan.kiwi.platformvip.api.PlatformVIPState state=
     new com.duowan.kiwi.platformvip.api.PlatformVIPState();
    for(int original:new int[]{0,1,-1}){
     state.badgeType=original;
     Object result=call(item,"mapVipType",new Class<?>[]{stateType},state);
     check(Integer.valueOf(enabled&&original==0?1:original).equals(result),
      "Mine badge must use the opened icon only for a known inactive state with opt-in");
     check(state.badgeType==original,"Do not change the shared account state");
    }
    check(Integer.valueOf(-1).equals(call(item,"mapVipType",new Class<?>[]{stateType},new Object[]{null})),
     "Missing state must keep the badge hidden");
    item.getClass().getField("loggedIn").set(item,false);
    check(Integer.valueOf(-1).equals(call(item,"mapVipType",new Class<?>[]{stateType},state)),
     "Logged-out presentation must remain hidden");
    check(item.getClass().getField("queries").getInt(item)==5,
     "Run the host's original validation exactly once");
    check(Integer.valueOf(0).equals(call(item,"mapVipType",new Class<?>[]{String.class},"other")),
     "Do not intercept unrelated badge overloads");
    call(item,"clickVip",new Class<?>[0]);
    check(item.getClass().getField("clicks").getInt(item)==1,
     "Keep the original VIP entry action");
   }
  }else if(args[0].startsWith("platform-")){
   boolean enabled=args[0].equals("platform-enabled");
   Object module=new PlatformVIPModule();
   Object state=new com.duowan.kiwi.platformvip.api.PlatformVIPState();
   for(Object target:new Object[]{module,state}){
    for(String name:new String[]{"isActive","isActiveInLiveRoom","isLiveRoomSupportVIP"})
     check(Boolean.valueOf(enabled).equals(call(target,name,new Class<?>[0])),
      "Platform VIP local state must follow the switch after complete signature validation: "+name);
   }
   for(String name:new String[]{"isEnabled","isExperimentEnabled"})
    check(Boolean.valueOf(enabled).equals(call(module,name,new Class<?>[0])),
     "VIP module switches must follow explicit opt-in");
   check(Boolean.valueOf(!enabled).equals(call(module,"isReplayAuthRequired",new Class<?>[0])),
    "Replay query must follow the local switch");
   check(Boolean.valueOf(!enabled).equals(call(state,"getNeedAuthForReplay",new Class<?>[0])),
    "Replay state must follow the local switch");
   check(Boolean.valueOf(enabled).equals(call(state,"isPidWhite",new Class<?>[0])),
    "PID query must follow the local switch");
   check(Long.valueOf(enabled?4102444800000L:0L).equals(call(state,"getExpireTimestamp",new Class<?>[0])),
    "Local expiration must use the verified long return type");
   if(enabled){
    Object component=new com.duowan.kiwi.platformvip.impl.PlatformVIPComponent();
    check(Boolean.TRUE.equals(call(component,"isVIPExperimentEnabled",new Class<?>[0])),
     "Private experiment query must be supported");
   }
   check(Boolean.FALSE.equals(call(module,"isActive",new Class<?>[]{int.class},1)),
    "Do not intercept unverified overloads");
   check(Boolean.FALSE.equals(call(new Vip4KPlayHelper(),"isPlatformVipActive",new Class<?>[0])),
    "Platform state must not enable the separate 4K hook");
  }else if(args[0].equals("vip-ads")||args[0].equals("missing-4k")){
   PopupStrategyConditionHelper helper=new PopupStrategyConditionHelper();
   PopupItem item=new PopupItem();item.summary.iIsNoShowForPlatformVip=1;
   check(Boolean.FALSE.equals(call(helper,"checkPlatformVipFilter",
    new Class<?>[]{PopupItem.class},item)),
    "VIP-exempt advertisements must be rejected for a non-member");
   check(helper.checks==0,"Reject the advertisement before the original display filter");
   check(item.summary.iIsNoShowForPlatformVip==1,"Do not alter the server's popup data");
  }else if(args[0].equals("ordinary-popups")){
   PopupStrategyConditionHelper helper=new PopupStrategyConditionHelper();
   for(int flag:new int[]{0,2,-1}){
    PopupItem item=new PopupItem();item.summary.iIsNoShowForPlatformVip=flag;
    check(Boolean.TRUE.equals(call(helper,"checkPlatformVipFilter",
     new Class<?>[]{PopupItem.class},item)),"Unknown flags must use the original filter");
   }
   PopupItem item=new PopupItem();item.summary=null;
   check(Boolean.TRUE.equals(call(helper,"checkPlatformVipFilter",
    new Class<?>[]{PopupItem.class},item)),"Missing summary must retain original handling");
   boolean threw=false;
   try{call(helper,"checkPlatformVipFilter",new Class<?>[]{PopupItem.class},new Object[]{null});}
   catch(Throwable expected){threw=true;}
   check(threw&&helper.checks==5,"Null input must reach the original validation");
  }else if(args[0].equals("4k")){
   Vip4KPlayHelper helper=new Vip4KPlayHelper();
   for(long seconds:new long[]{0,30}){
    MultiBitrateInfo item=new MultiBitrateInfo(20000);item.lTrialViewTime=seconds;
    check(Boolean.FALSE.equals(call(helper,"handleVip4KClick",
     new Class<?>[]{MultiBitrateInfo.class},item)),
     "An existing 4K stream must remain selectable with no trial allowance");
    check(helper.vipEnterPending,"The member branch must wait for the actual stream switch");
    check(item.iEnable==0&&item.iEnableMethod==5&&item.lTrialViewTime==seconds,
     "Do not rewrite stream metadata or trial allowance");
   }
   check(helper.vipWaits==2&&helper.trialTimers==0,
    "4K selection must enter the member branch without scheduling a trial timer");
  }else if(args[0].equals("login")){
   Vip4KPlayHelper helper=new Vip4KPlayHelper();helper.loggedIn=false;
   check(Boolean.TRUE.equals(call(helper,"handleVip4KClick",
    new Class<?>[]{MultiBitrateInfo.class},new MultiBitrateInfo(20000))),
    "Logged-out selection must retain the login prompt");
   check(helper.loginPanels==1&&helper.vipWaits==0&&helper.trialTimers==0,
    "Do not bypass login or start playback while logged out");
  }else if(args[0].equals("account")){
   PlatformVIPModule account=new PlatformVIPModule();
   check(Boolean.FALSE.equals(call(account,"isActive",new Class<?>[0])),
    "The account's global membership must remain unchanged");
   check(Boolean.FALSE.equals(call(account,"isActiveInLiveRoom",new Class<?>[0])),
    "The shared membership service must remain unchanged");
  }else{
   check(Boolean.FALSE.equals(call(new Vip4KPlayHelper(),"isPlatformVipActive",new Class<?>[0])),
    "Experimental 4K must be disabled without an explicit opt-in");
  }
  System.out.println("PASS: "+args[0]);
 }
}
""",
})


class HuyaVipPlaybackTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory(prefix="huya-vip-")
        cls.root = Path(cls.folder.name)
        sources = []
        for name, content in VIP_SOURCES.items():
            if name in ("LoaderLifecycleTest.java", "DisplayAdsTest.java"):
                continue
            path = cls.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            sources.append(str(path))
        sources.append(str(
            ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus/HuyaCompatEntry.java"
        ))
        sources.append(str(
            ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus/GlassSettings.java"
        ))
        for name in ("FeatureContext", "FeatureRegistry", "CoreFeatureInstaller",
                     "PageFeatureInstaller", "ContentFeatureInstaller", "TaskFeatureInstaller"):
            sources.append(str(ROOT / ("tools/huya-compat-src/io/github/saycm/huyaplus/" + name + ".java")))
        cls.classpath = os.pathsep.join([
            str(cls.root / "classes"), str(SDK / "platforms/android-36/android.jar")
        ])
        result = subprocess.run([
            str(JDK / "bin/javac.exe"), "-encoding", "UTF-8", "-cp", cls.classpath,
            "-d", str(cls.root / "classes"), *sources,
        ], capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:
            cls.folder.cleanup()
            raise RuntimeError(result.stdout + result.stderr)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def run_case(self, name):
        result = subprocess.run([
            str(JDK / "bin/java.exe"), "-cp", self.classpath, "VipPlaybackTest", name,
        ], capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_vip_exempt_ad_is_filtered_for_a_non_member(self):
        self.run_case("vip-ads")


    def test_ordinary_popup_and_null_validation_retain_original_behavior(self):
        self.run_case("ordinary-popups")

    def test_4k_selection_uses_member_branch_without_a_trial_timer(self):
        self.run_case("4k")

    def test_4k_selection_preserves_login_validation(self):
        self.run_case("login")

    def test_shared_membership_state_is_not_changed(self):
        self.run_case("account")

    def test_missing_4k_class_does_not_disable_ad_filtering(self):
        self.run_case("missing-4k")

    def test_experimental_4k_requires_an_explicit_opt_in(self):
        for name in ("default-4k", "no-preferences", "disabled-4k"):
            with self.subTest(preferences=name):
                self.run_case(name)


if __name__ == "__main__":
    unittest.main()
