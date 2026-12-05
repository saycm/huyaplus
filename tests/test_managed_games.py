"""Exercise real managed display ownership and lifecycle against Android API fakes."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_background_games import FIXTURES
from test_huya_loader_lifecycle import EXE, JDK, ROOT, SDK, SOURCES


MANAGED_FIXTURES = dict(FIXTURES)
MANAGED_FIXTURES["io/github/saycm/huyaplus/ManagedGameTest.java"] = """
package io.github.saycm.huyaplus;
import android.app.*;import android.content.*;import android.os.*;import android.hardware.display.*;
import android.media.*;import java.lang.reflect.*;import java.util.function.*;
import io.github.libxposed.api.XposedModule;
import com.duowan.kiwi.hyextgame.impl.MiniGameHostActivity;
public class ManagedGameTest {
 static boolean manual,automatic=true,allowed=true;static int resumed,failed,released;static Object result;
 static void check(boolean yes,String message){if(!yes)throw new AssertionError(message);}
 static SharedPreferences prefs(){return (SharedPreferences)Proxy.newProxyInstance(ManagedGameTest.class.getClassLoader(),
  new Class<?>[]{SharedPreferences.class},(p,m,a)->"background_games".equals(a[0])?manual:automatic);}
 static Object controller()throws Throwable {
  BackgroundGameDisplay.install(new XposedModule(){}::hook,prefs());
  try{Method m=BackgroundGameDisplay.class.getDeclaredMethod("current");m.setAccessible(true);return m.invoke(null);}
  catch(NoSuchMethodException missing){throw new AssertionError("Managed game display controller is missing");}}
 static Intent target(){return new Intent().setComponent(new ComponentName("com.duowan.kiwi",
  "com.duowan.kiwi.hyextgame.impl.MiniGameHostActivity")).putExtra("mini_game_action_url","original-route");}
 static void play(Object controller,Activity host,Object owner)throws Throwable {
  try{Method m=BackgroundGameDisplay.class.getDeclaredMethod("play",Activity.class,Intent.class,Object.class,
   BooleanSupplier.class,Consumer.class);m.setAccessible(true);m.invoke(controller,host,target(),owner,
   (BooleanSupplier)()->allowed,(Consumer<Object>)value->{result=value;
    if("READY".equals(String.valueOf(value)))resumed++;else failed++;});}
  catch(NoSuchMethodException missing){throw new AssertionError("Managed display play interface is missing");}}
 static void stop(Object controller,Object owner)throws Throwable {
  Method m=BackgroundGameDisplay.class.getDeclaredMethod("stop",Object.class,Runnable.class);m.setAccessible(true);
  m.invoke(controller,owner,(Runnable)()->{check(VirtualDisplay.live==0&&ImageReader.live==0,"release callback follows resources");released++;});}
 static MiniGameHostActivity game(){MiniGameHostActivity g=new MiniGameHostActivity();g.displayId=7;
  Application.INSTANCE.created(g);return g;}
 static void resume(Activity g){for(Application.ActivityLifecycleCallbacks c:new java.util.ArrayList<>(Application.INSTANCE.callbacks))c.onActivityResumed(g);}
 static void clean(){Handler.advance(0);check(VirtualDisplay.live==0&&ImageReader.live==0&&HandlerThread.live==0,"no leaked display");
  check(Application.INSTANCE.callbacks.isEmpty()&&Handler.pending()==0,"no retained lifecycle or timers");}
 public static void main(String[] args)throws Throwable {
  String test=args[0];Object owner=new Object();Activity host=new Activity();
  if(test.equals("default")){check(!GlassSettings.defaultEnabled("daily_games"),"daily automation must default off");return;}
  if(test.equals("manual-busy")||test.equals("manual-root"))manual=true;
  Object c=controller();check(c!=null,"automatic-only enable installs a shared controller");
  if(test.equals("manual-root")){
   ActivityManager.allowed=false;RootGameSession.available=true;
   XposedModule.call(host,"startActivityForResult",new Class<?>[]{Intent.class,int.class,Bundle.class},target(),-1,null);
   Handler.advance(0);check(RootGameSession.goes==1,"manual root fallback starts");
   MiniGameHostActivity g=new MiniGameHostActivity();g.displayId=9;Application.INSTANCE.created(g);resume(g);
   Handler.advance(16000);check(!g.finished&&RootGameSession.stops==0,"manual root game must survive managed startup deadline");
   manual=false;Handler.advance(1000);check(g.finished,"manual switch off closes trusted game");clean();return;
  }
  if(test.equals("root-fallback")||test.equals("root-cancel")||test.equals("root-death")){
   ActivityManager.allowed=false;RootGameSession.available=true;
   if(test.equals("root-cancel"))RootGameSession.readyDelay=500;
   play(c,host,owner);Handler.advance(0);
   check(RootGameSession.starts==1&&host.starts==0&&resumed==0&&failed==0,
    "denied local launch must release then bind root, without claiming resumed or launching on main display");
   if(test.equals("root-cancel")){
    allowed=false;Handler.advance(500);
    check(RootGameSession.goes==0&&RootGameSession.stops==1&&failed==1,"cancelled root binding launched a late game");clean();return;
   }
   check(RootGameSession.goes==1&&resumed==0,"root start call must wait for true game lifecycle");
   MiniGameHostActivity g=new MiniGameHostActivity();g.displayId=9;Application.INSTANCE.created(g);resume(g);resume(g);
   check(resumed==1&&failed==0,"trusted display game must acknowledge a real resume once");
   if(test.equals("root-death")){
    RootGameSession.lost=true;stop(c,owner);Handler.advance(0);
    play(c,new Activity(),new Object());check("BUSY".equals(String.valueOf(result))&&RootGameSession.starts==1,"lost service must quarantine possible live helper");
    Handler.advance(300000);clean();return;
   }
   stop(c,owner);check(g.finished&&released==0,"root session must wait for service release acknowledgment");
   Handler.advance(0);check(released==1&&RootGameSession.stops==1,"root session cleanup missing or duplicated");clean();return;
  }
  if(test.equals("unsupported")||test.equals("denied")||test.equals("frames")||test.equals("display")||test.equals("launch")){
   if(test.equals("unsupported"))android.content.pm.PackageManager.secondary=false;
   if(test.equals("denied"))ActivityManager.allowed=false;
   if(test.equals("frames"))ImageReader.failCreate=true;
   if(test.equals("display"))DisplayManager.failCreate=true;
   if(test.equals("launch"))Activity.failStart=true;
   play(c,host,owner);Handler.advance(0);
   String expected=test.equals("unsupported")?"SECONDARY_UNSUPPORTED":test.equals("denied")?"LAUNCH_DENIED":
    test.equals("frames")?"FRAMES_UNAVAILABLE":test.equals("display")?"DISPLAY_UNAVAILABLE":"START_FAILED";
   check(expected.equals(String.valueOf(result)),"specific startup cause lost: expected "+expected+", got "+result);
   check(failed==1&&resumed==0,"one rejected startup callback required");clean();return;
  }
  if(test.equals("manual-busy")){
   XposedModule.call(host,"startActivityForResult",new Class<?>[]{Intent.class,int.class,Bundle.class},target(),-1,null);
   MiniGameHostActivity g=game();play(c,new Activity(),owner);check(failed==1&&ImageReader.created==1,"do not replace manual session");
   check("BUSY".equals(String.valueOf(result)),"manual occupancy must have a specific reason");
   Method stop=BackgroundGameDisplay.class.getDeclaredMethod("stop",Object.class,Runnable.class);stop.setAccessible(true);
   stop.invoke(c,owner,(Runnable)()->{});Handler.advance(0);check(!g.finished&&VirtualDisplay.live==1,"automatic cancel preserves manual");
   manual=false;Handler.advance(1000);clean();return;
  }
  if(test.equals("source-destroyed"))host.finished=true;
  play(c,host,owner);
  if(test.equals("source-destroyed")){check(host.starts==0&&failed==1,"no launch from dead source");clean();return;}
  check(host.starts==1&&host.options.getInt("display")==7,"managed launch stays off primary display");
  check(resumed==0&&failed==0,"launch request is not Activity resumed");
  if(test.equals("no-activity")){Handler.advance(15000);check(failed==1&&resumed==0,"startup without activity fails once");
   check("START_TIMEOUT".equals(String.valueOf(result)),"startup timeout must be distinct from immediate rejection");clean();return;}
  MiniGameHostActivity g=game();
  if(test.equals("not-resumed")){Handler.advance(15000);check(failed==1&&resumed==0&&g.finished,"created but not resumed is not running");clean();return;}
  resume(g);resume(g);check(resumed==1&&failed==0,"only real resumed acknowledges play once");
  if(test.equals("wrong-owner")){Method m=BackgroundGameDisplay.class.getDeclaredMethod("stop",Object.class,Runnable.class);m.setAccessible(true);
   m.invoke(c,new Object(),(Runnable)()->released++);Handler.advance(0);check(released==1&&!g.finished&&VirtualDisplay.live==1,"wrong owner cannot close session");released=0;}
  if(test.equals("cancel")){allowed=false;Handler.advance(1000);check(g.finished,"external account/day/epoch cancellation ends real game");clean();return;}
  if(test.equals("destroy")){Application.INSTANCE.destroyed(g);Handler.advance(0);clean();return;}
  if(test.equals("limit")){Handler.advance(300000);check(g.finished,"managed game obeys hard limit");clean();return;}
  stop(c,owner);check(g.finished&&released==0,"release completion is asynchronous");
  if(test.equals("closing-busy")){play(c,new Activity(),new Object());check(failed==1&&ImageReader.created==1,"no second session during frame cleanup");}
  if(test.equals("double-stop"))stop(c,owner);
  Handler.advance(0);check(released==(test.equals("double-stop")?2:1),"each release waiter completes once");clean();
  play(c,new Activity(),new Object());check(ImageReader.created==2,"next session starts after actual release");allowed=false;Handler.advance(1000);clean();
 }
}
"""


class ManagedGamesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory(prefix="managed-game-")
        cls.addClassCleanup(cls.directory.cleanup)
        work = Path(cls.directory.name)
        fixtures = {"io/github/libxposed/api/XposedModule.java": SOURCES["io/github/libxposed/api/XposedModule.java"],
                    **MANAGED_FIXTURES}
        files = []
        for name, source in fixtures.items():
            path = work / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding="utf-8")
            files.append(path)
        folder = ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus"
        files.extend(folder / name for name in ("GlassSettings.java", "GameStartResult.java", "BackgroundGameDisplay.java"))
        cls.classpath = os.pathsep.join(map(str, (work, SDK / "platforms/android-36/android.jar")))
        result = subprocess.run([JDK / "bin" / ("javac" + EXE), "-encoding", "UTF-8", "-cp", cls.classpath,
                                 "-d", work, *files], capture_output=True, text=True)
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)

    def test_owned_display_lifecycle(self):
        for case in ("default", "automatic", "no-activity", "not-resumed", "wrong-owner", "manual-busy",
                     "source-destroyed", "cancel", "destroy", "limit", "closing-busy", "double-stop", "root-fallback", "root-cancel", "manual-root", "root-death"):
            with self.subTest(case=case):
                result = subprocess.run([JDK / "bin" / ("java" + EXE), "-cp", self.classpath,
                                         "io.github.saycm.huyaplus.ManagedGameTest", case], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_startup_failures_report_the_specific_stage(self):
        for case in ("unsupported", "denied", "frames", "display", "launch"):
            with self.subTest(case=case):
                result = subprocess.run([JDK / "bin" / ("java" + EXE), "-cp", self.classpath,
                                         "io.github.saycm.huyaplus.ManagedGameTest", case], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
