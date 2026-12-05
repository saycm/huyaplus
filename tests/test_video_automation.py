"""Run the real Android coordinator with deterministic lifecycle/Binder doubles."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'
STUBS = {
'io/github/saycm/huyaplus/BackgroundGameAudio.java': 'package io.github.saycm.huyaplus;class BackgroundGameAudio {static boolean muteEnabled(){return true;}}',
'io/github/saycm/huyaplus/BackgroundVideoPolicy.java': '''package io.github.saycm.huyaplus;
class BackgroundVideoPolicy {static boolean ready=true;static int display;static java.util.function.Consumer<String> failure;static boolean ready(){return ready;}static void arm(int id,java.util.function.Consumer<String> cb){display=id;failure=cb;}static void disarm(int id){if(display==id){display=0;failure=null;}}static void audit(int id){if(id!=display)throw new AssertionError("unowned media audit");}}''',
'android/content/Context.java': '''package android.content;
public class Context {public Context getApplicationContext(){return this;}public <T>T getSystemService(Class<T> c){return c.cast(new android.hardware.display.DisplayManager());}}''',
'android/content/SharedPreferences.java': '''package android.content;
public interface SharedPreferences {boolean getBoolean(String key,boolean fallback);}''',
'android/content/ComponentName.java': '''package android.content;
public class ComponentName {public ComponentName(String p,String c){}}''',
'android/content/Intent.java': '''package android.content;
public class Intent {public Intent setComponent(ComponentName n){return this;}public Intent putExtra(String k,int v){return this;}}''',
'android/os/Bundle.java': 'package android.os; public class Bundle {}',
'android/os/Looper.java': 'package android.os; public class Looper {public static Looper getMainLooper(){return new Looper();}}',
'android/os/Handler.java': '''package android.os;
import java.util.*;
public class Handler {
 public static long time;static long seq;
 static class Job {long time,seq;Handler owner;Runnable run;Job(long t,Handler h,Runnable r){time=t;owner=h;run=r;seq=Handler.seq++;}}
 static PriorityQueue<Job> queue=new PriorityQueue<>(Comparator.comparingLong((Job j)->j.time).thenComparingLong(j->j.seq));
 public Handler(Looper l){}public boolean post(Runnable r){return postDelayed(r,0);}
 public boolean postDelayed(Runnable r,long d){queue.add(new Job(time+d,this,r));return true;}
 public void removeCallbacksAndMessages(Object token){queue.removeIf(j->j.owner==this);}
 public static void advance(long end){if(end<time)throw new AssertionError("clock backwards");while(!queue.isEmpty()&&queue.peek().time<=end){Job j=queue.poll();time=j.time;j.run.run();}time=end;}
}''',
'android/os/SystemClock.java': 'package android.os;public class SystemClock {public static long elapsedRealtime(){return Handler.time;}}',
'android/util/DisplayMetrics.java': 'package android.util;public class DisplayMetrics {public int widthPixels,heightPixels,densityDpi;}',
'android/hardware/display/DisplayManager.java': 'package android.hardware.display;public class DisplayManager {public static int width=1080,height=2160,density=440;public android.view.Display getDisplay(int id){if(id!=0)throw new AssertionError("primary display required");return new android.view.Display(0);}}',
'android/view/Display.java': '''package android.view;public class Display {public static final int DEFAULT_DISPLAY=0;private final int id;public Display(int id){this.id=id;}public int getDisplayId(){return id;}public void getRealMetrics(android.util.DisplayMetrics m){m.widthPixels=android.hardware.display.DisplayManager.width;m.heightPixels=android.hardware.display.DisplayManager.height;m.densityDpi=android.hardware.display.DisplayManager.density;}}''',
'android/view/WindowManager.java': '''package android.view;public class WindowManager {private final int id;public WindowManager(int id){this.id=id;}public Display getDefaultDisplay(){return new Display(id);}}''',
'android/app/Activity.java': '''package android.app;
public class Activity extends android.content.Context {public int displayId;public boolean finished;public android.view.WindowManager getWindowManager(){return new android.view.WindowManager(displayId);}public void finishAndRemoveTask(){finished=true;}}''',
'android/app/Application.java': '''package android.app;
public class Application extends android.content.Context {
 public int registrations,unregistrations;public ActivityLifecycleCallbacks callback;
 public interface ActivityLifecycleCallbacks {
  void onActivityCreated(Activity a,android.os.Bundle b);void onActivityResumed(Activity a);void onActivityDestroyed(Activity a);
  void onActivityStarted(Activity a);void onActivityPaused(Activity a);void onActivityStopped(Activity a);void onActivitySaveInstanceState(Activity a,android.os.Bundle b);
 }
 public void registerActivityLifecycleCallbacks(ActivityLifecycleCallbacks c){registrations++;callback=c;}
 public void unregisterActivityLifecycleCallbacks(ActivityLifecycleCallbacks c){if(callback!=c)throw new AssertionError("wrong lifecycle owner");unregistrations++;callback=null;}
}''',
'com/duowan/kiwi/immersepage/impl/ImmersePageActivity.java': '''package com.duowan.kiwi.immersepage.impl;
public class ImmersePageActivity extends android.app.Activity {public ImmersePageActivity(int display){displayId=display;}}''',
'io/github/saycm/huyaplus/HuyaTaskClient.java': '''package io.github.saycm.huyaplus;
import java.util.*;
class HuyaTaskClient {
 interface Reply {void complete(TaskWire.Struct body,int code);}
 long uid=12;int queries,awards;String mode;
 HuyaTaskClient(String mode){this.mode=mode;NativeVideoPlayback.mode=mode;}
 long loggedInUid()throws ReflectiveOperationException{return uid;}
 static TaskWire.Struct s(Object... a){TaskWire.Struct o=new TaskWire.Struct();for(int i=0;i<a.length;i+=2)o.put((Integer)a[i],a[i+1]);return o;}
 void send(long account,String servant,String function,TaskWire.Struct request,Reply reply){
  if(account!=12||!servant.equals("wupui"))throw new AssertionError("identity/servant");
  if(function.equals("getLiveBoxUserGrowthPage")){
   queries++;int status=awards>0?2:queries>1?1:0;
   if(mode.equals("next-read-recover")||mode.equals("fifteen")||mode.equals("delayed-clip")||mode.equals("delayed-launch")||mode.equals("auto-next")||mode.equals("next-read-fail")||mode.equals("next-throw")||mode.equals("long-clip")||mode.equals("read-retry")||mode.equals("read-fail")||mode.equals("next-false")||mode.equals("next-no-change")||mode.equals("global-stall")||mode.equals("renew")||mode.equals("renew-close-lost")||mode.equals("old-session"))status=0;if(mode.equals("received"))status=2;if(mode.equals("ready"))status=awards>0?2:1;
   TaskWire.Struct c=s(0,List.of(s(0,"first",1,List.of(s(0,"round",1,17,2,126)),2,status)),1,2);
   TaskWire.Struct m=s(3,1,4,TaskWire.encode(c),5,0,6,"https://m.huya.com?hyaction=immersepage&from_type=67");
   reply.complete(s(1,List.of(s(0,14,1,TaskWire.encode(s(0,List.of(s(2,6,4,List.of(s(0,6,1,TaskWire.encode(s(0,m))))))))))),0);
  }else{
   if(!function.equals("receiveGoldCoinWatchVideoReward")||request.number(1)!=1||request.containsKey(2)||!request.text(3).equals("first")||!request.text(4).equals("first"))throw new AssertionError("unexpected mutation");
   awards++;reply.complete(s(1,s(0,126)),0);
  }
 }
}''',
'io/github/saycm/huyaplus/LocalTaskStore.java': '''package io.github.saycm.huyaplus;
import java.util.*;
class LocalTaskStore {Set<String> claims=new HashSet<>();List<String> logs=new ArrayList<>();boolean claim(String key){return claims.add(key);}void append(String task,String target,String state,String detail){logs.add(state+":"+detail);}}''',
'io/github/saycm/huyaplus/RootGameSession.java': '''package io.github.saycm.huyaplus;
class RootGameSession {
 interface Listener {void display(int id);void failed(GameStartResult r);void closed();}
 static RootGameSession latest;static int creations;final Listener listener;int starts,gos,stops;boolean confirmed=true;
 RootGameSession(android.content.Context c,Listener l){latest=this;creations++;listener=l;}
 void start(String action,int w,int h,int d){starts++;if(!NativeVideoRoute.valid(action)||w!=android.hardware.display.DisplayManager.width||h!=android.hardware.display.DisplayManager.height||d!=android.hardware.display.DisplayManager.density)throw new AssertionError("video route/dimensions");}
 void go(){gos++;}void stop(){stops++;}boolean releaseConfirmed(){return confirmed;}
 void display(int id){listener.display(id);}void closed(boolean confirmed){this.confirmed=confirmed;listener.closed();}
}''',
}
STUBS['io/github/saycm/huyaplus/NativeVideoPlayback.java'] = r"""package io.github.saycm.huyaplus;
class NativeVideoPlayback {
 static String mode="success";static int reads,nextCalls;static long id=100,lastNextAt;
 static final class Sample {final long videoId;final String roundKey;final int remaining,finished;
  Sample(long id,String key,int left,int done){videoId=id;roundKey=key;remaining=left;finished=done;}}
 final android.app.Activity activity;final int display;
 NativeVideoPlayback(android.app.Activity activity,int display){this.activity=activity;this.display=display;}
 Sample read(){
  if(display<=0||activity.displayId!=display||!activity.getClass().getName().equals("com.duowan.kiwi.immersepage.impl.ImmersePageActivity"))throw new AssertionError("unowned playback");
  reads++;
  if(mode.equals("next-read-fail")&&nextCalls>0||mode.equals("next-read-recover")&&nextCalls>0&&android.os.Handler.time-lastNextAt<8000||mode.equals("read-fail")||mode.equals("read-retry")&&reads<=3)throw new IllegalStateException("native temporarily loading");
  boolean frozen=mode.equals("next-read-fail")||mode.equals("next-throw")||mode.equals("next-false")||mode.equals("next-no-change")||mode.equals("global-stall")||mode.equals("auto-next")&&nextCalls==0;
  long sec=android.os.Handler.time/1000;
  if(mode.equals("delayed-clip")&&android.os.Handler.time<12000)return new Sample(0,"round",8,0);
  return frozen?new Sample(id,"round",8,0):new Sample(id,"round-"+(sec/17),17-(int)(sec%17),0);
 }
 boolean next(){nextCalls++;lastNextAt=android.os.Handler.time;if(mode.equals("next-throw"))throw new IllegalStateException("native next outcome unknown");if(mode.equals("next-false"))return false;if(!mode.equals("next-no-change"))id++;return true;}
}
"""
HARNESS = r'''
package io.github.saycm.huyaplus;
import android.app.*;import android.os.*;import com.duowan.kiwi.immersepage.impl.ImmersePageActivity;
public class VideoAutomationTest {
 static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
 static RootGameSession awaitNewRoot(RootGameSession previous){
  long until=Handler.time+30000;
  while(RootGameSession.latest==previous&&Handler.time<=until)Handler.advance(Handler.time+1000);
  check(RootGameSession.latest!=previous,"no replacement root within paced query window");
  return RootGameSession.latest;
 }
 static class Prefs implements android.content.SharedPreferences {boolean enabled=true;public boolean getBoolean(String key,boolean fallback){if(!key.equals(GlassSettings.KEY_VIDEO_COINS))throw new AssertionError("unrelated preference");return enabled;}}
 public static void main(String[] args){String mode=args[0];Prefs prefs=new Prefs();Application app=new Application();HuyaTaskClient client=new HuyaTaskClient(mode);LocalTaskStore store=new LocalTaskStore();int[] finished={0};
  if(mode.equals("off")||mode.startsWith("manual"))prefs.enabled=false;
  if(mode.equals("media-unavailable"))BackgroundVideoPolicy.ready=false;
  VideoCoinAutomation task=new VideoCoinAutomation(mode.equals("no-app")?new android.content.Context():app,prefs,client,store,12,"2100-01-01",()->4102444800000L+Handler.time,()->finished[0]++);
  check(!GlassSettings.defaultEnabled(GlassSettings.KEY_VIDEO_COINS),"new feature must default off");
  if(mode.startsWith("manual"))task=new VideoCoinAutomation(app,prefs,client,store,12,"2100-01-01",()->4102444800000L+Handler.time,()->finished[0]++,true);
  task.start();task.start();Handler.advance(0);
  if(mode.startsWith("manual")){
   RootGameSession session=RootGameSession.latest;
   check(session!=null&&session.starts==1&&client.queries==1&&!prefs.enabled,"manual start must work without changing automatic switch");
   if(mode.equals("manual-account")){client.uid=13;session.display(17);check(session.gos==0,"manual mode ignored account change");}
   task.cancel();session.closed(true);Handler.advance(200000);
   check(finished[0]==1&&RootGameSession.creations==1&&client.awards==0,"manual cleanup or duplicate launch");return;
  }
  if(mode.equals("off")||mode.equals("no-app")){check(finished[0]==1&&client.queries==0&&RootGameSession.creations==0&&app.registrations==0,"disabled/unavailable has side effects");return;}
  if(mode.equals("media-unavailable")){check(finished[0]==1&&client.awards==0&&RootGameSession.creations==0,"media protection unavailable must block launch");return;}
  if(mode.equals("received")||mode.equals("ready")){
   Handler.advance(200000);check(client.awards==(mode.equals("ready")?1:0)&&finished[0]==1&&RootGameSession.creations==0,"ready/received should not launch video");return;
  }
  RootGameSession root=RootGameSession.latest;check(root!=null&&root.starts==1&&client.queries==1&&app.registrations==1,"initial launch");
  if(mode.equals("cancel-pending")){
   task.cancel();check(root.stops==1&&finished[0]==0,"cancel must await helper close");root.display(17);check(root.gos==0,"cancelled start dispatched late GO");root.closed(true);Handler.advance(200000);check(finished[0]==1&&client.queries==1&&client.awards==0,"cancel pending effects");return;
  }
  root.display(17);check(root.gos==1,"display ready must send GO");
  check(BackgroundVideoPolicy.display==17,"display must be armed before GO");
  if(mode.equals("media-failure")){
   BackgroundVideoPolicy.failure.accept("media unavailable");Handler.advance(0);
   check(root.stops==1&&client.awards==0&&BackgroundVideoPolicy.display==17,"media failure must stop but retain guard until released");
   root.closed(true);check(BackgroundVideoPolicy.display==0&&finished[0]==1,"confirmed release must disarm");return;
  }
  ImmersePageActivity mainVideo=new ImmersePageActivity(0);task.onActivityResumed(mainVideo);
  check(!VideoCoinAutomation.isSecondaryVideo(mainVideo),"main display classified secondary");
  if(mode.equals("main-only")||mode.equals("wrong-display")){
   if(mode.equals("wrong-display"))task.onActivityResumed(new ImmersePageActivity(18));
   Handler.advance(20000);check(root.stops==1&&client.queries==1&&client.awards==0&&finished[0]==0,"non-matching activity must not count as startup");root.closed(true);check(finished[0]==1,"failed start close");return;
  }
  if(mode.equals("delayed-launch"))Handler.advance(12000);
  ImmersePageActivity hidden=new ImmersePageActivity(17);task.onActivityCreated(hidden,new Bundle());task.onActivityResumed(hidden);check(VideoCoinAutomation.isSecondaryVideo(hidden),"private video classification");Handler.advance(Handler.time+1000);
  if(mode.equals("fifteen")||mode.equals("delayed-launch")||mode.equals("delayed-clip")){
   long first=mode.equals("delayed-launch")?27000:mode.equals("delayed-clip")?30000:15000;
   Handler.advance(first-1);check(NativeVideoPlayback.nextCalls==0&&root.stops==0,"video advanced before 15 seconds after identifying the clip");
   Handler.advance(first);check(NativeVideoPlayback.nextCalls==1&&NativeVideoPlayback.lastNextAt==first,"video must advance at the 15-second deadline, without waiting for countdown stall");
   Handler.advance(first+1000);check(root.stops==0,"confirmed new video stopped the session");
   Handler.advance(first+15999);check(NativeVideoPlayback.nextCalls==1,"new video inherited the previous clip timer");
   Handler.advance(first+16000);check(NativeVideoPlayback.nextCalls==2,"next confirmed clip did not get its own 15-second timer");
   task.cancel();root.closed(true);check(finished[0]==1,"15-second test cleanup");return;
  }
  if(mode.equals("ready-close-lost")||mode.equals("renew-close-lost")){
   Handler.advance(mode.equals("ready-close-lost")?30000:240000);
   check(root.stops==1&&finished[0]==0&&client.awards==0,"test requires an in-flight requested close");
   int queriesBeforeLoss=client.queries;long lostAt=Handler.time;
   root.closed(false);
   Handler.advance(lostAt+299999);
   check(finished[0]==0&&client.awards==0&&RootGameSession.creations==1&&client.queries==queriesBeforeLoss,"lost requested close must retain quarantine and stop all continuations");
   Handler.advance(lostAt+300000);
   check(finished[0]==1&&client.awards==0&&RootGameSession.creations==1&&client.queries==queriesBeforeLoss,"lost requested close must end rather than resume claim or renewal");
   Handler.advance(lostAt+400000);
   check(finished[0]==1&&client.awards==0&&RootGameSession.creations==1&&client.queries==queriesBeforeLoss,"late continuation after lost requested close");return;
  }
  if(mode.equals("auto-next")||mode.equals("long-clip")){
   Handler.advance(70000);
   check(NativeVideoPlayback.nextCalls==4&&NativeVideoPlayback.id==104,"long or stalled videos must keep advancing on the 15-second cadence");
   check(root.stops==0&&finished[0]==0&&client.awards==0,"confirmed next must continue real native playback");
   task.cancel();check(finished[0]==0&&root.stops==1,"cancel next session awaits close");root.closed(true);check(finished[0]==1,"cancel after next cleanup");return;
  }
  if(mode.equals("next-read-fail")||mode.equals("next-read-recover")){
   while(NativeVideoPlayback.nextCalls==0&&Handler.time<60000)Handler.advance(Handler.time+1000);
   check(NativeVideoPlayback.nextCalls==1,"test requires an accepted native next request");
   long requestedAt=NativeVideoPlayback.lastNextAt;
   Handler.advance(requestedAt+7000);check(root.stops==0,"temporary read failures must retain the full 15-second confirmation window");
   if(mode.equals("next-read-recover")){
    Handler.advance(requestedAt+8000);check(root.stops==0&&finished[0]==0,"read recovery within confirmation window stopped playback");
    check(store.logs.stream().anyMatch(x->x.startsWith("已换片:")),"new video was not confirmed after native reads recovered");
    task.cancel();root.closed(true);check(finished[0]==1,"recovered-next cleanup");return;
   }
   Handler.advance(requestedAt+15000);
   check(root.stops==1&&finished[0]==0&&client.awards==0,"read exceptions must not extend next-video confirmation deadline");
   root.closed(true);Handler.advance(requestedAt+90000);
   check(finished[0]==1&&NativeVideoPlayback.nextCalls==1&&client.awards==0,"unconfirmed next read error retried");return;
  }
  if(mode.equals("next-throw")){
   Handler.advance(35000);
   check(NativeVideoPlayback.nextCalls==1&&root.stops==1&&finished[0]==0&&client.awards==0,"unknown native next result must stop immediately without another scroll");
   root.closed(true);Handler.advance(100000);
   check(finished[0]==1&&NativeVideoPlayback.nextCalls==1,"unknown native next exception retried");return;
  }
  if(mode.equals("read-retry")){
   Handler.advance(25000);check(NativeVideoPlayback.reads>=4&&root.stops==0&&finished[0]==0,"initial native loading must allow bounded observation retries");
   task.cancel();root.closed(true);check(finished[0]==1,"read retry session cleanup");return;
  }
  if(mode.equals("read-fail")){
   Handler.advance(40000);check(NativeVideoPlayback.reads>=6&&root.stops==1&&finished[0]==0&&client.awards==0,"unavailable native observation must stop after bounded retries");
   root.closed(true);check(finished[0]==1,"unavailable native cleanup");return;
  }
  if(mode.equals("next-false")||mode.equals("next-no-change")){
   Handler.advance(70000);
   check(NativeVideoPlayback.nextCalls==1&&root.stops==1&&finished[0]==0&&client.awards==0,"unconfirmed/denied next must stop once and await close");
   root.closed(true);Handler.advance(150000);check(finished[0]==1&&NativeVideoPlayback.nextCalls==1&&client.awards==0,"failed next must not retry");return;
  }
  if(mode.equals("global-stall")){
   Handler.advance(185000);
   check(NativeVideoPlayback.nextCalls>1&&NativeVideoPlayback.id>101,"test must exercise changed videos");
   check(root.stops==1&&finished[0]==0&&client.awards==0,"video changes must not reset global native progress deadline");
   root.closed(true);check(finished[0]==1,"global stall cleanup");return;
  }
  if(mode.equals("renew")||mode.equals("old-session")){
   Handler.advance(240000);check(root.stops==1&&finished[0]==0,"renew must stop old helper before its five-minute hard limit");
   root.closed(true);RootGameSession second=awaitNewRoot(root);
   check(second!=root&&second.starts==1&&RootGameSession.creations==2&&finished[0]==0,"release must restart a new helper instead of ending the task");
   if(mode.equals("old-session")){
    int unregistered=app.unregistrations;
    root.display(99);root.closed(true);root.listener.failed(GameStartResult.START_FAILED);
    check(second.gos==0&&second.stops==0&&app.unregistrations==unregistered&&app.callback!=null,"old root callbacks affected the new session");
   }
   second.display(18);ImmersePageActivity nextHidden=new ImmersePageActivity(18);task.onActivityCreated(nextHidden,new Bundle());task.onActivityResumed(nextHidden);long secondAt=Handler.time;
   Handler.advance(300000);check(second.gos==1&&second.stops==0&&finished[0]==0,"native progress must survive beyond the old five-minute overall limit");
   Handler.advance(secondAt+240000);check(second.stops==1,"second renewal missing");second.closed(true);
   RootGameSession third=awaitNewRoot(second);
   check(third!=second&&RootGameSession.creations==3&&finished[0]==0,"two confirmed renewals must keep task active");
   third.display(19);ImmersePageActivity thirdHidden=new ImmersePageActivity(19);task.onActivityCreated(thirdHidden,new Bundle());task.onActivityResumed(thirdHidden);
   task.cancel();check(finished[0]==0&&third.stops==1,"final cancel awaits third release");third.closed(true);check(finished[0]==1&&app.registrations==app.unregistrations,"renew lifecycle cleanup");return;
  }
  if(mode.startsWith("quarantine")){
   root.closed(false);if(mode.equals("quarantine-cancel"))task.cancel();
   Handler.advance(300000);check(finished[0]==0&&client.awards==0,"lost helper must quarantine before completion/claims");
   Handler.advance(301000);check(finished[0]==1&&client.awards==0,"hard deadline must release waiters once");check(app.unregistrations==1,"unregister once");return;
  }
  if(mode.equals("cancel-playing")||mode.equals("toggle")||mode.equals("account")){
   if(mode.equals("cancel-playing"))task.cancel();if(mode.equals("toggle"))prefs.enabled=false;if(mode.equals("account"))client.uid=13;
   Handler.advance(2000);check(root.stops==1&&finished[0]==0&&client.awards==0,"cancellation must wait for release");
   task.onActivityResumed(hidden);root.closed(true);Handler.advance(200000);check(finished[0]==1&&client.awards==0&&client.queries==1,"cancelled callback effects");return;
  }
  if(mode.equals("unexpected-close")){
   root.closed(true);Handler.advance(200000);check(finished[0]==1&&client.awards==0&&client.queries==1,"unexpected close must stop");return;
  }
  Handler.advance(30000);check(root.stops==1&&hidden.finished&&finished[0]==0&&client.awards==0,"fresh ready must await real resource release");
  Handler.advance(90000);check(client.awards==0&&finished[0]==0,"no early claim while helper alive");root.closed(true);
  Handler.advance(220000);check(client.awards==1&&finished[0]==1,"hidden first-box flow");
  check(store.logs.stream().anyMatch(x->x.startsWith("已复核:")),"missing server recheck");
  check(app.unregistrations==1,"lifecycle release once");
  check(BackgroundVideoPolicy.display==0,"media guard leaked after cleanup");
 }
}
'''

class VideoAutomationTest(unittest.TestCase):
    def test_real_coordinator_lifecycle_and_release_boundaries(self):
        with tempfile.TemporaryDirectory(prefix='video-automation-') as folder:
            root=Path(folder)
            sources=dict(STUBS)
            sources['io/github/saycm/huyaplus/VideoAutomationTest.java']=HARNESS
            files=[]
            for name,text in sources.items():
                file=root/name;file.parent.mkdir(parents=True,exist_ok=True);file.write_text(text,encoding='utf8');files.append(str(file))
            jdk=Path(os.environ['JAVA_HOME'])/'bin';exe='.exe' if os.name=='nt' else ''
            real=['VideoCoinAutomation','VideoCoinTaskRunner','VideoCoinFirstClaim','VideoCoinCatalog','TaskWire','NativeVideoRoute','GameStartResult','GlassSettings']
            result=subprocess.run([str(jdk/('javac'+exe)),'-encoding','UTF-8','-d',folder,*files,*[str(APP/(name+'.java')) for name in real]],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(result.returncode,0,result.stderr)
            for case in ['manual-off','manual-account','next-read-recover','fifteen','delayed-launch','delayed-clip','media-unavailable','media-failure','off','no-app','received','ready','cancel-pending','main-only','wrong-display','success','cancel-playing','toggle','account','unexpected-close','quarantine','quarantine-cancel','auto-next','long-clip','read-retry','read-fail','next-false','next-no-change','global-stall','renew','old-session','ready-close-lost','renew-close-lost','next-read-fail','next-throw']:
                with self.subTest(case=case):
                    result=subprocess.run([str(jdk/('java'+exe)),'-cp',folder,'io.github.saycm.huyaplus.VideoAutomationTest',case],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
                    self.assertEqual(result.returncode,0,result.stderr)

if __name__=='__main__':unittest.main()
