"""Run the real background-display router against deterministic Android public API fakes."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_huya_loader_lifecycle import EXE, JDK, ROOT, SDK, SOURCES


FIXTURES = {
    "io/github/saycm/huyaplus/BackgroundGameAudio.java": "package io.github.saycm.huyaplus;class BackgroundGameAudio {static void arm(int i,Runnable r){}static void refresh(int i){}static void release(int i){}}",
    "io/github/saycm/huyaplus/RootGameSession.java": """package io.github.saycm.huyaplus;
final class RootGameSession {
 interface Listener {void display(int id);void failed(GameStartResult reason);void closed();}
 static boolean available,lost;static int starts,goes,stops;static long readyDelay;final Listener listener;
 RootGameSession(android.content.Context c,Listener listener){this.listener=listener;}
 void start(String action,int w,int h,int density){
  if(android.hardware.display.VirtualDisplay.live!=0||android.media.ImageReader.live!=0||android.os.HandlerThread.live!=0)
   throw new AssertionError("root fallback before ordinary frame resources released");
  starts++;if(!available){listener.failed(GameStartResult.LAUNCH_DENIED);return;}
  new android.os.Handler(android.os.Looper.getMainLooper()).postDelayed(()->listener.display(9),readyDelay);}
 void go(){goes++;}void stop(){stops++;new android.os.Handler(android.os.Looper.getMainLooper()).post(listener::closed);}
 boolean releaseConfirmed(){return !lost;}
}
""",
    "android/os/Bundle.java": """
package android.os;
import java.util.*;
public class Bundle {
 final Map<String,Object> values=new HashMap<>();
 public Bundle(){} public Bundle(Bundle other){values.putAll(other.values);}
 public void putString(String key,String value){values.put(key,value);}
 public String getString(String key){return (String)values.get(key);}
 public void putInt(String key,int value){values.put(key,value);}
 public int getInt(String key){return values.containsKey(key)?(Integer)values.get(key):0;}
 public Object get(String key){return values.get(key);}
 public Set<String> keySet(){return new HashSet<>(values.keySet());}
 public void remove(String key){values.remove(key);}
 public void putAll(Bundle other){values.putAll(other.values);}
}
""",
    "android/os/Looper.java": """package android.os;
public class Looper {public static final Looper MAIN=new Looper();
 public static Looper getMainLooper(){return MAIN;}}
""",
    "android/os/Handler.java": """
package android.os;
import java.util.*;
public class Handler {
 static final class Work {Runnable run;long at;Handler handler;
  Work(Runnable r,long a,Handler h){run=r;at=a;handler=h;}}
 static final List<Work> tasks=new ArrayList<>();static long now;
 public final Looper looper;
 public Handler(Looper l){looper=l;}
 public boolean post(Runnable r){return postDelayed(r,0);}
 public boolean postDelayed(Runnable r,long delay){tasks.add(new Work(r,now+delay,this));return true;}
 public void removeCallbacks(Runnable r){tasks.removeIf(w->w.run==r&&w.handler==this);}
 public void removeCallbacksAndMessages(Object token){tasks.removeIf(w->w.handler==this);}
 public static void advance(long elapsed){long end=now+elapsed;int limit=10000;
  while(limit-->0){Work next=null;for(Work w:tasks)if(w.at<=end&&(next==null||w.at<next.at))next=w;
   if(next==null){now=end;return;}tasks.remove(next);now=next.at;next.run.run();}
  throw new AssertionError("unbounded callbacks");}
 public static int pending(){return tasks.size();}
}
""",
    "android/os/HandlerThread.java": """package android.os;
public class HandlerThread {public static int live,created;public static boolean failQuit;boolean running;
 final Looper looper=new Looper();public HandlerThread(String name){created++;}
 public void start(){running=true;live++;}public Looper getLooper(){return looper;}
 public boolean quitSafely(){if(running){running=false;live--;}if(failQuit)throw new IllegalStateException();return true;}}
""",
    "android/util/DisplayMetrics.java": """package android.util;
public class DisplayMetrics {public int widthPixels,heightPixels,densityDpi;}
""",
    "android/util/Log.java": """package android.util;
public class Log {public static final java.util.List<String> messages=new java.util.ArrayList<>();
 public static int i(String t,String m){messages.add(m);return 0;}
 public static int w(String t,String m){messages.add(m);return 0;}}
""",
    "android/graphics/PixelFormat.java": """package android.graphics;
public class PixelFormat {public static final int RGBA_8888=1;}
""",
    "android/view/Surface.java": "package android.view;public class Surface {}",
    "android/view/Display.java": """package android.view;
public class Display {public static final int DEFAULT_DISPLAY=0;final int id;
 public Display(int i){id=i;}public int getDisplayId(){return id;}
 public void getRealMetrics(android.util.DisplayMetrics m){m.widthPixels=1440;m.heightPixels=2560;m.densityDpi=640;}}
""",
    "android/view/WindowManager.java": """package android.view;
public class WindowManager {final Display display;public WindowManager(int i){display=new Display(i);}
 public Display getDefaultDisplay(){return display;}}
""",
    "android/content/ComponentName.java": """package android.content;
public class ComponentName {final String pkg,name;
 public ComponentName(String p,String n){pkg=p;name=n;}public String getPackageName(){return pkg;}
 public String getClassName(){return name;}}
""",
    "android/content/Intent.java": """package android.content;
public class Intent {
 public static final int FLAG_ACTIVITY_NEW_TASK=0x10000000,FLAG_ACTIVITY_MULTIPLE_TASK=0x08000000,
 FLAG_ACTIVITY_CLEAR_TOP=0x04000000,FLAG_ACTIVITY_CLEAR_TASK=0x8000,FLAG_ACTIVITY_SINGLE_TOP=0x20000000,
 FLAG_ACTIVITY_REORDER_TO_FRONT=0x20000,FLAG_ACTIVITY_NEW_DOCUMENT=0x80000,
 FLAG_ACTIVITY_LAUNCH_ADJACENT=0x1000,FLAG_ACTIVITY_RESET_TASK_IF_NEEDED=0x200000,
 FLAG_ACTIVITY_TASK_ON_HOME=0x4000;
 ComponentName component;int flags;String action;android.os.Bundle extras=new android.os.Bundle();
 public Intent(){}public Intent(Intent i){component=i.component;flags=i.flags;action=i.action;extras=new android.os.Bundle(i.extras);}
 public Intent setComponent(ComponentName c){component=c;return this;}public ComponentName getComponent(){return component;}
 public Intent setFlags(int f){flags=f;return this;}public Intent addFlags(int f){flags|=f;return this;}
 public int getFlags(){return flags;}public Intent setAction(String a){action=a;return this;}public String getAction(){return action;}
 public Intent putExtra(String k,String v){extras.putString(k,v);return this;}
 public String getStringExtra(String k){return extras.getString(k);}
}
""",
    "android/content/pm/PackageManager.java": """package android.content.pm;
public class PackageManager {public static final String FEATURE_ACTIVITIES_ON_SECONDARY_DISPLAYS="secondary";
 public static boolean secondary=true;public boolean hasSystemFeature(String f){return secondary;}}
""",
    "android/content/Context.java": """package android.content;
public class Context {
 public static final String DISPLAY_SERVICE="display",ACTIVITY_SERVICE="activity";
 public <T>T getSystemService(Class<T> type){return type.cast(type==android.app.ActivityManager.class
  ?android.app.ActivityManager.INSTANCE:android.hardware.display.DisplayManager.INSTANCE);}
 public Object getSystemService(String name){return DISPLAY_SERVICE.equals(name)
  ?android.hardware.display.DisplayManager.INSTANCE:android.app.ActivityManager.INSTANCE;}
 public String getPackageName(){return "com.duowan.kiwi";}
 public android.content.pm.PackageManager getPackageManager(){return new android.content.pm.PackageManager();}
 public Context getApplicationContext(){return android.app.Application.INSTANCE;}
}
""",
    "android/app/Application.java": """package android.app;
public class Application extends android.content.Context {
 public static final Application INSTANCE=new Application();
 public static boolean failUnregister;
 public final java.util.List<ActivityLifecycleCallbacks> callbacks=new java.util.ArrayList<>();
 public void registerActivityLifecycleCallbacks(ActivityLifecycleCallbacks c){callbacks.add(c);}
 public void unregisterActivityLifecycleCallbacks(ActivityLifecycleCallbacks c){callbacks.remove(c);if(failUnregister)throw new IllegalStateException();}
 public interface ActivityLifecycleCallbacks {
 void onActivityCreated(Activity a,android.os.Bundle b);void onActivityStarted(Activity a);
 void onActivityResumed(Activity a);void onActivityPaused(Activity a);void onActivityStopped(Activity a);
 void onActivitySaveInstanceState(Activity a,android.os.Bundle b);void onActivityDestroyed(Activity a);}
 public void created(Activity a){for(ActivityLifecycleCallbacks c:new java.util.ArrayList<>(callbacks))c.onActivityCreated(a,null);}
 public void destroyed(Activity a){for(ActivityLifecycleCallbacks c:new java.util.ArrayList<>(callbacks))c.onActivityDestroyed(a);}
}
""",
    "android/app/Activity.java": """package android.app;
public class Activity extends android.content.Context {
 public int displayId,starts;public android.content.Intent received;public android.os.Bundle options;
 public static boolean failStart;public boolean finished,displayUnavailable;
 public Application getApplication(){return Application.INSTANCE;}
 public android.view.WindowManager getWindowManager(){if(displayUnavailable)throw new IllegalStateException();return new android.view.WindowManager(displayId);}
 public void startActivityForResult(android.content.Intent i,int code,android.os.Bundle b){
  starts++;received=i;options=b;if(failStart)throw new IllegalStateException("private-secret-url");}
 public void startActivity(android.content.Intent i,android.os.Bundle b){
  try{io.github.libxposed.api.XposedModule.call(this,"startActivityForResult",
   new Class<?>[]{android.content.Intent.class,int.class,android.os.Bundle.class},i,-1,b);}
  catch(Throwable failure){throw new RuntimeException(failure);}}
 public void finish(){finished=true;Application.INSTANCE.destroyed(this);}
 public void finishAndRemoveTask(){finish();}
 public boolean isFinishing(){return finished;}public boolean isDestroyed(){return finished;}
}
""",
    "android/app/ActivityManager.java": """package android.app;
public class ActivityManager {public static final ActivityManager INSTANCE=new ActivityManager();
 public static boolean allowed=true;public static int checks;
 public boolean isActivityStartAllowedOnDisplay(android.content.Context c,int d,android.content.Intent i){checks++;return allowed;}}
""",
    "android/app/ActivityOptions.java": """package android.app;
public class ActivityOptions {int id=-1;public static ActivityOptions makeBasic(){return new ActivityOptions();}
 public ActivityOptions setLaunchDisplayId(int i){id=i;return this;}
 public android.os.Bundle toBundle(){android.os.Bundle b=new android.os.Bundle();b.putInt("animation",-1);b.putInt("display",id);return b;}}
""",
    "android/media/Image.java": """package android.media;
public class Image implements AutoCloseable {public static int closed;public void close(){closed++;}}
""",
    "android/media/ImageReader.java": """package android.media;
public class ImageReader implements AutoCloseable {
 public static int live,created;public static boolean failCreate,failClear,failClose;public static ImageReader latest;
 public final int width,height,format,maxImages;boolean closed;OnImageAvailableListener listener;android.os.Handler handler;
 private ImageReader(int w,int h,int f,int n){width=w;height=h;format=f;maxImages=n;live++;created++;latest=this;}
 public static ImageReader newInstance(int w,int h,int f,int n){if(failCreate)throw new IllegalStateException();return new ImageReader(w,h,f,n);}
 public android.view.Surface getSurface(){return new android.view.Surface();}
 public interface OnImageAvailableListener {void onImageAvailable(ImageReader r);}
 public void setOnImageAvailableListener(OnImageAvailableListener l,android.os.Handler h){listener=l;handler=h;if(l==null&&failClear)throw new IllegalStateException();}
 public Image acquireLatestImage(){if(closed)throw new IllegalStateException();return new Image();}
 public void frame(){OnImageAvailableListener l=listener;if(l!=null)handler.post(()->l.onImageAvailable(this));}
 public void close(){if(!closed){live--;closed=true;}if(failClose)throw new IllegalStateException();}
}
""",
    "android/hardware/display/VirtualDisplay.java": """package android.hardware.display;
public class VirtualDisplay {public static int live;public static boolean failRelease;boolean released;final android.view.Display display=new android.view.Display(7);
 public VirtualDisplay(){live++;}public android.view.Display getDisplay(){return display;}
 public void release(){if(!released){live--;released=true;}if(failRelease)throw new IllegalStateException();}
}
""",
    "android/hardware/display/DisplayManager.java": """package android.hardware.display;
public class DisplayManager {public static final DisplayManager INSTANCE=new DisplayManager();
 public static final int VIRTUAL_DISPLAY_FLAG_PUBLIC=1,VIRTUAL_DISPLAY_FLAG_PRESENTATION=2,
 VIRTUAL_DISPLAY_FLAG_OWN_CONTENT_ONLY=8,VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR=16;
 public static int flags,width,height,density;public static boolean failCreate;
 public VirtualDisplay createVirtualDisplay(String n,int w,int h,int d,android.view.Surface s,int f){
  flags=f;width=w;height=h;density=d;if(failCreate)return null;return new VirtualDisplay();}}
""",
    "com/duowan/kiwi/hyextgame/impl/MiniGameHostActivity.java": """package com.duowan.kiwi.hyextgame.impl;
public class MiniGameHostActivity extends android.app.Activity {}
""",
    "io/github/saycm/huyaplus/BackgroundGameTest.java": """
package io.github.saycm.huyaplus;
import android.app.*;import android.content.*;import android.os.*;
import android.hardware.display.*;import android.media.*;
import io.github.libxposed.api.XposedModule;import java.lang.reflect.*;import java.util.function.Function;
import com.duowan.kiwi.hyextgame.impl.MiniGameHostActivity;
public class BackgroundGameTest {
 static boolean enabled=true;static boolean prefsFail;
 static void check(boolean yes,String why){if(!yes)throw new AssertionError(why);}
 static SharedPreferences prefs(){return (SharedPreferences)Proxy.newProxyInstance(BackgroundGameTest.class.getClassLoader(),
  new Class<?>[]{SharedPreferences.class},(p,m,a)->{if(prefsFail)throw new IllegalStateException();return enabled;});}
 static void install()throws Throwable {
  Class<?> type;
  try{type=Class.forName("io.github.saycm.huyaplus.BackgroundGameDisplay");}
  catch(ClassNotFoundException missing){throw new AssertionError("Background game routing feature missing");}
  Method install=type.getDeclaredMethod("install",Function.class,SharedPreferences.class);install.setAccessible(true);
  XposedModule module=new XposedModule(){};install.invoke(null,(Function<java.lang.reflect.Executable,XposedModule.HookBuilder>)module::hook,prefs());
 }
 static Intent target(){return new Intent().setComponent(new ComponentName("com.duowan.kiwi",
  "com.duowan.kiwi.hyextgame.impl.MiniGameHostActivity")).setAction("play")
  .putExtra("mini_game_action_url","private-secret-url").putExtra("key_trigger_more_icon_clicked","yes")
  .setFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP
   |Intent.FLAG_ACTIVITY_CLEAR_TASK|Intent.FLAG_ACTIVITY_NEW_DOCUMENT|Intent.FLAG_ACTIVITY_REORDER_TO_FRONT
   |Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED|Intent.FLAG_ACTIVITY_LAUNCH_ADJACENT|0x40);}
 static void launch(Activity a,Intent i,int request,Bundle b)throws Throwable {
  XposedModule.call(a,"startActivityForResult",new Class<?>[]{Intent.class,int.class,Bundle.class},i,request,b);}
 static void clean(){Handler.advance(0);check(VirtualDisplay.live==0&&ImageReader.live==0&&HandlerThread.live==0,"all display resources released");
  check(Application.INSTANCE.callbacks.isEmpty(),"lifecycle callback removed");check(Handler.pending()==0,"no pending timers");}
 public static void main(String[] args)throws Throwable {
  String test=args[0];Activity host=new Activity();Intent original=target();Bundle options=new Bundle();
  if(test.equals("classify")){
   Method classify;
   try{classify=Class.forName("io.github.saycm.huyaplus.BackgroundGameDisplay").getDeclaredMethod("isSecondaryGameActivity",Activity.class);}
   catch(NoSuchMethodException missing){throw new AssertionError("secondary-game lifecycle classification is missing");}
   classify.setAccessible(true);MiniGameHostActivity game=new MiniGameHostActivity();
   check(!(Boolean)classify.invoke(null,game),"primary game retains normal controls");game.displayId=7;
   check((Boolean)classify.invoke(null,game),"recognize secondary exact game without an active session");host.displayId=7;
   check(!(Boolean)classify.invoke(null,host),"unrelated secondary activities retain normal controls");clean();return;
  }
  options.putString("animation-extra","keep");options.putInt("animation",42);options.putInt("display",99);
  if(test.equals("default")){check(!GlassSettings.defaultEnabled("background_games"),"background games must default off");
   enabled=false;install();Field hooks=XposedModule.class.getDeclaredField("hooks");hooks.setAccessible(true);
   check(((java.util.Map<?,?>)hooks.get(null)).isEmpty(),"default off must install no hook");launch(host,original,-1,options);
   check(host.received==original&&host.options==options,"default off must leave launch untouched");
   check(HandlerThread.created==0&&ImageReader.created==0,"default off allocates no resources");clean();return;}
  install();
  if(test.equals("non-target")||test.equals("request")||test.equals("secondary")||test.equals("implicit")||test.equals("wrong-package")){
   if(test.equals("non-target"))original.setComponent(new ComponentName("com.duowan.kiwi","OtherActivity"));
   if(test.equals("implicit"))original.setComponent(null);
   if(test.equals("wrong-package"))original.setComponent(new ComponentName("other",original.getComponent().getClassName()));
   if(test.equals("secondary"))host.displayId=3;
   launch(host,original,test.equals("request")?1:-1,options);
   check(host.received==original&&host.options==options,"unrelated starts are unchanged");
   check(ImageReader.created==0,"unrelated starts create no resources");clean();return;}
  if(test.equals("start-failure"))Activity.failStart=true;
  if(test.equals("denied"))ActivityManager.allowed=false;
  if(test.equals("display-failure"))DisplayManager.failCreate=true;
  if(test.equals("reader-failure"))ImageReader.failCreate=true;
  launch(host,original,-1,options);
  if(test.equals("start-failure")||test.equals("display-failure")||test.equals("reader-failure")||test.equals("denied")){
   check(host.starts==(test.equals("start-failure")?1:0),"failure never falls back to primary display");clean();
   for(String m:android.util.Log.messages)check(!m.contains("private-secret-url"),"logs must not contain payloads");return;}
  check(host.starts==1&&host.received!=original,"start once with cloned intent");
  check(host.received.getStringExtra("mini_game_action_url").equals("private-secret-url")
   &&host.received.getStringExtra("key_trigger_more_icon_clicked").equals("yes")&&"play".equals(host.received.getAction()),"preserve extras and action");
  check(host.options!=options&&host.options.getString("animation-extra").equals("keep")&&host.options.getInt("animation")==42
   &&host.options.getInt("display")==7&&options.getInt("display")==99,"preserve caller options and only change copied display");
  check((host.received.getFlags()&(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_MULTIPLE_TASK))
   ==(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_MULTIPLE_TASK),"launch in independent new task");
  check((host.received.getFlags()&~(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_MULTIPLE_TASK|0x40))==0,"remove primary-task reuse and clear flags");
  check((original.getFlags()&Intent.FLAG_ACTIVITY_CLEAR_TOP)!=0,"never mutate original intent");
  check(DisplayManager.flags==(DisplayManager.VIRTUAL_DISPLAY_FLAG_OWN_CONTENT_ONLY|DisplayManager.VIRTUAL_DISPLAY_FLAG_PRESENTATION),"private display without mirroring");
  check(DisplayManager.width==1440&&DisplayManager.height==2560&&DisplayManager.density==640,"use primary display metrics without changing shared layout");
  check(ImageReader.latest.width==720&&ImageReader.latest.height==1280
   &&ImageReader.latest.format==android.graphics.PixelFormat.RGBA_8888&&ImageReader.latest.maxImages==1,
   "scale only the discarded output frames and use one acquired frame");
  check(ActivityManager.checks==1,"check launch permission before starting");
  MiniGameHostActivity game=new MiniGameHostActivity();game.displayId=7;Application.INSTANCE.created(game);
  if(test.equals("busy")){Activity second=new Activity();launch(second,target(),-1,null);
   check(second.starts==0&&ImageReader.created==1&&VirtualDisplay.live==1,"busy rejects second launch without another resource");}
  if(test.equals("frames")){ImageReader.latest.frame();Handler.advance(0);check(Image.closed==1,"drain and close render frames");}
  if(test.equals("destroy-no-display"))game.displayUnavailable=true;
  if(test.equals("destroy")||test.equals("destroy-no-display")){Application.INSTANCE.destroyed(game);check(VirtualDisplay.live==1,"destroy cleanup is deferred to avoid reentrant finish");
   Handler.advance(0);clean();return;}
  if(test.equals("restart")){Application.INSTANCE.destroyed(game);Handler.advance(0);clean();
   Activity second=new Activity();launch(second,target(),-1,null);
   check(second.starts==1&&VirtualDisplay.live==1&&ImageReader.created==2,"a cleaned session permits a later launch");
   MiniGameHostActivity next=new MiniGameHostActivity();next.displayId=7;Application.INSTANCE.created(next);
   Handler.advance(300000);check(next.finished,"later session has its own timeout");clean();return;}
  if(test.equals("wrong-display-destroy")){MiniGameHostActivity other=new MiniGameHostActivity();other.displayId=0;
   Application.INSTANCE.destroyed(other);Handler.advance(0);check(VirtualDisplay.live==1,"ignore destruction on another display");}
  if(test.equals("flag-off")){enabled=false;Handler.advance(1000);check(game.finished,"finish game when preference disabled");clean();return;}
  if(test.equals("prefs-failure")){prefsFail=true;Handler.advance(1000);check(game.finished,"preference service failure stops session");clean();return;}
  if(test.equals("display-release-error"))VirtualDisplay.failRelease=true;
  if(test.equals("reader-clear-error"))ImageReader.failClear=true;
  if(test.equals("reader-close-error"))ImageReader.failClose=true;
  if(test.equals("thread-quit-error"))HandlerThread.failQuit=true;
  if(test.equals("callback-remove-error"))Application.failUnregister=true;
  Handler.advance(299999);check(!game.finished&&VirtualDisplay.live==1,"session lasts no longer than five minutes");
  Handler.advance(1);check(game.finished,"finish real game at five-minute limit");clean();
  if(test.endsWith("-error")){
   VirtualDisplay.failRelease=false;ImageReader.failClear=false;ImageReader.failClose=false;
   HandlerThread.failQuit=false;Application.failUnregister=false;
   Activity next=new Activity();launch(next,target(),-1,null);
   check(next.starts==1,"cleanup exceptions must still clear the session for a later launch");
   enabled=false;Handler.advance(1000);clean();
  }
 }
}
""",
}


class BackgroundGamesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory(prefix="background-game-")
        cls.addClassCleanup(cls.directory.cleanup)
        work = Path(cls.directory.name)
        files = []
        fixtures = {"io/github/libxposed/api/XposedModule.java": SOURCES["io/github/libxposed/api/XposedModule.java"], **FIXTURES}
        for name, source in fixtures.items():
            path = work / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding="utf-8")
            files.append(path)
        module = ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus"
        files.append(module / "GlassSettings.java")
        files.append(module / "GameStartResult.java")
        if (module / "BackgroundGameDisplay.java").exists():
            files.append(module / "BackgroundGameDisplay.java")
        cls.classpath = os.pathsep.join(map(str, (work, SDK / "platforms/android-36/android.jar")))
        result = subprocess.run([JDK / "bin" / ("javac" + EXE), "-encoding", "UTF-8", "-cp", cls.classpath,
                                 "-d", work, *files], capture_output=True, text=True)
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)

    def run_case(self, case):
        result = subprocess.run([JDK / "bin" / ("java" + EXE), "-cp", self.classpath,
                                 "io.github.saycm.huyaplus.BackgroundGameTest", case], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_default_off_allocates_nothing(self):
        self.run_case("default")

    def test_secondary_classification_is_exact_and_independent_of_session(self):
        self.run_case("classify")

    def test_unrelated_launches_keep_original_objects(self):
        for case in ("non-target", "implicit", "wrong-package", "request", "secondary"):
            with self.subTest(case=case):
                self.run_case(case)

    def test_redirect_preserves_payload_and_options_and_limits_lifetime(self):
        self.run_case("redirect")

    def test_one_session_at_a_time(self):
        self.run_case("busy")
        self.run_case("restart")

    def test_frames_are_drained_and_closed(self):
        self.run_case("frames")

    def test_start_and_resource_failures_release_without_fallback(self):
        for case in ("start-failure", "denied", "display-failure", "reader-failure"):
            with self.subTest(case=case):
                self.run_case(case)

    def test_preference_off_or_unavailable_finishes_and_releases(self):
        for case in ("flag-off", "prefs-failure"):
            with self.subTest(case=case):
                self.run_case(case)

    def test_destroy_releases_only_matching_display_asynchronously(self):
        self.run_case("destroy")
        self.run_case("destroy-no-display")
        self.run_case("wrong-display-destroy")

    def test_cleanup_failures_do_not_skip_other_resources(self):
        for case in ("display-release-error", "reader-clear-error", "reader-close-error", "thread-quit-error", "callback-remove-error"):
            with self.subTest(case=case):
                self.run_case(case)


if __name__ == "__main__":
    unittest.main()
