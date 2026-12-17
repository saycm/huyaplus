"""Exercise hourly coin rechecks against official task and meal snapshots."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_daily_automation import DAILY_SOURCES
from test_huya_loader_lifecycle import ROOT, JDK, EXE


HARNESS = r'''
package io.github.saycm.huyaplus;
import android.content.SharedPreferences;
import android.os.*;
import java.util.*;
public class CoinScheduleTest {
 static final long HOUR=3600000L;
 static long base=java.time.Instant.parse("2030-01-01T00:10:00Z").toEpochMilli();
 static long now(){return base+Handler.now;}
 static long hour(){return now()/HOUR;}
 static long nextHour(){return HOUR-Math.floorMod(now(),HOUR);}
 static void check(boolean value,String detail){if(!value)throw new AssertionError(detail);}
 static SharedPreferences prefs=new SharedPreferences(){
  public String getString(String key,String fallback){return key.equals(GlassSettings.KEY_TASK_INTERVAL)?"5":
   key.equals(GlassSettings.KEY_DAILY_GAMES_EPOCH)?epoch:fallback;}
  public Map<String,?> getAll(){
   Map<String,Object> values=new HashMap<>();
   values.put(GlassSettings.KEY_TASK_INTERVAL,getString(GlassSettings.KEY_TASK_INTERVAL,""));
   values.put(GlassSettings.KEY_DAILY_GAMES_EPOCH,getString(GlassSettings.KEY_DAILY_GAMES_EPOCH,""));
   return values;
  }
  public boolean getBoolean(String key,boolean fallback){
   if(key.equals(GlassSettings.KEY_NATIVE_TASKS)){if(prefsFail)throw new IllegalStateException("prefs unavailable");return enabled;}
   if(key.equals(GlassSettings.KEY_DAILY_GAMES))return games;
   if(key.equals(GlassSettings.KEY_VIDEO_COINS))return video;
   if(key.startsWith(GlassSettings.KEY_TASK_ENABLED_PREFIX))return taskEnabled;
   return false;
  }
 };
 static boolean prefsFail,enabled=true,taskEnabled=true,games,video;static String epoch="first";
 static NativeTaskAutomation engine(LocalTaskStore store,DailyAutomation gifts)throws Exception{
  return new NativeTaskAutomation(new io.github.libxposed.api.XposedModule(),prefs,
   CoinScheduleTest.class.getClassLoader(),store,gifts,CoinScheduleTest::now);
 }
 static class Host implements NativeTaskRunner.Host {
  final LocalTaskStore store=new LocalTaskStore();
  public boolean enabled(){return CoinScheduleTest.enabled;}
  public long uid(){return HuyaTaskClient.uid;}
  public long now(){return CoinScheduleTest.now();}
  public boolean claim(String key){return store.claim(key);}
  public boolean taskEnabled(NativeTaskCatalog.Task task){return CoinScheduleTest.taskEnabled;}
  public void publish(List<NativeTaskCatalog.Task> tasks){}
  public void log(String title,String state,String detail){}
  public void later(long millis,Runnable run){new Handler(Looper.getMainLooper()).postDelayed(run,millis);}
  public void perform(NativeTaskCatalog.Task task,NativeTaskRunner.ActionReply reply){throw new AssertionError("unexpected action");}
  public void send(String servant,String function,TaskWire.Struct request,NativeTaskRunner.Reply reply){
   new HuyaTaskClient(null).send(uid(),servant,function,request,reply);
  }
  void start(){new NativeTaskRunner(this,5000).start(uid(),"2030-01-01");}
 }
 public static void main(String[] args)throws Exception{
  String test=args[0];
  if(test.startsWith("cumulative-")){
   HuyaTaskClient.cumulative=true;HuyaTaskClient.hourly=false;HuyaTaskClient.meal=false;
   boolean waiting=test.equals("cumulative-wait")||test.equals("cumulative-account-stop")||test.equals("cumulative-switch-stop")||test.equals("cumulative-prefs-stop");
   if(waiting){HuyaTaskClient.cumulativeStatus=0;HuyaTaskClient.cumulativeCurrent=4000;}
   if(test.equals("cumulative-off"))taskEnabled=false;
   if(test.startsWith("cumulative-unknown"))HuyaTaskClient.cumulativeStatus=3;
   if(test.equals("cumulative-unknown-isolated")){HuyaTaskClient.hourly=true;HuyaTaskClient.meal=true;}
   if(test.equals("cumulative-mixed"))HuyaTaskClient.cumulativeMixed=true;
   if(test.equals("cumulative-mismatch"))HuyaTaskClient.cumulativeMismatch=true;
   if(test.equals("cumulative-timeout"))HuyaTaskClient.cumulativeDrop=true;
   if(test.equals("cumulative-video")){video=true;VideoCoinAutomation.hold=true;}
   NativeTaskAutomation automation=engine(new LocalTaskStore(),new DailyAutomation());
   automation.onActivity(new android.app.Activity());automation.onReady(HuyaTaskClient.uid);Handler.advance(120000);
   if(test.equals("cumulative-unknown-isolated")){
    Handler.advance(90000);check(HuyaTaskClient.rewards==1&&HuyaTaskClient.mealClaims==1,"unknown cumulative component stopped normal coin rewards");
    check(HuyaTaskClient.cumulativeQueries==0&&HuyaTaskClient.cumulativeClaims==0,"unknown cumulative component was executed");return;
   }
   if(test.equals("cumulative-off")||test.equals("cumulative-unknown")){
    check(HuyaTaskClient.cumulativeQueries==0&&HuyaTaskClient.cumulativeClaims==0,"disabled or unknown cumulative task was executed");return;
   }
   check(HuyaTaskClient.cumulativeQueries>=1,"today-earned extra reward was not queried");
   if(test.equals("cumulative-mismatch")){
    check(HuyaTaskClient.cumulativeClaims==0,"changed cumulative task ID was claimed");return;
   }
   if(waiting){
    check(HuyaTaskClient.cumulativeClaims==0&&!automation.isIdle(),"unearned milestone was claimed or lost its watcher");
    if(test.equals("cumulative-account-stop"))HuyaTaskClient.uid=13;
    else if(test.equals("cumulative-switch-stop"))enabled=false;
    else if(test.equals("cumulative-prefs-stop"))prefsFail=true;
    else{HuyaTaskClient.cumulativeCurrent=6000;HuyaTaskClient.cumulativeStatus=1;}
    int queries=HuyaTaskClient.cumulativeQueries;Handler.advance(60000);
    if(!test.equals("cumulative-wait")){
     check(HuyaTaskClient.cumulativeClaims==0&&HuyaTaskClient.cumulativeQueries==queries&&automation.isIdle(),
      "inactive cumulative watcher continued sending requests");return;
    }
   }
   check(HuyaTaskClient.cumulativeClaims==1,"ready daily milestone was not claimed once");
   if(test.equals("cumulative-timeout")){
    Handler.advance(nextHour()+60000);
    check(HuyaTaskClient.cumulativeClaims==1,"ambiguous milestone claim was automatically repeated");return;
   }
   check(HuyaTaskClient.cumulativeStatus==2&&HuyaTaskClient.cumulativeQueries>=2,"milestone claim was not freshly confirmed");
   if(test.equals("cumulative-video")){
    check(VideoCoinAutomation.starts==1&&!automation.isIdle(),"video blocked milestone receipt or lost its running state");
    automation.invalidateTaskLists();Handler.advance(0);
   }
   check(automation.isIdle(),"claimed milestone watcher did not stop");
   automation.onReady(HuyaTaskClient.uid);Handler.advance(nextHour()+60000);
   check(HuyaTaskClient.cumulativeClaims==1,"claimed daily milestone was repeated");return;
  }
  if(test.equals("parallel-media-lock")){
   games=true;video=true;VideoCoinAutomation.hold=true;
   NativeTaskAutomation automation=engine(new LocalTaskStore(),new DailyAutomation());
   automation.onActivity(new android.app.Activity());int[] finished={0};
   automation.onReady(HuyaTaskClient.uid,()->finished[0]++);Handler.advance(60000);
   check(BackgroundGameDisplay.plays==1&&VideoCoinAutomation.starts==0,
    "game and video acquired the shared background display concurrently");
   check(HuyaTaskClient.rewards==1,"game timer blocked the independent coin tree");
   Handler.advance(150000);
   check(BackgroundGameDisplay.stops==1&&VideoCoinAutomation.starts==1,
    "video did not wait for game display release before starting");
   automation.invalidateTaskLists();Handler.advance(0);
   check(automation.isIdle()&&finished[0]==1,"media tree did not join after cancellation");return;
  }
  if(test.equals("parallel-video-coins")||test.equals("parallel-video-hour")){
   video=true;VideoCoinAutomation.hold=true;
   NativeTaskAutomation automation=engine(new LocalTaskStore(),new DailyAutomation());
   automation.onActivity(new android.app.Activity());int[] finished={0};
   automation.onReady(HuyaTaskClient.uid,()->finished[0]++);Handler.advance(0);
   check(VideoCoinAutomation.starts==1,"video tree waited for unrelated coin task intervals");
   Handler.advance(240000);
   check(HuyaTaskClient.reads==1&&HuyaTaskClient.rewards==1,
    "held video tree blocked daily coin queries or rewards");
   check(!automation.isIdle()&&finished[0]==0,"finished coin tree released the still-active video run");
   if(test.equals("parallel-video-hour")){
    Handler.advance(nextHour()+60000);
    check(HuyaTaskClient.reads==2&&HuyaTaskClient.rewards==2,
     "held video tree blocked the next official hourly coin check");
    Handler.advance(360000);
   }
   automation.onReady(HuyaTaskClient.uid);Handler.advance(0);
   check(VideoCoinAutomation.starts==1,"another open duplicated the active video tree");
   automation.invalidateTaskLists();Handler.advance(0);
   check(automation.isIdle()&&finished[0]==1,"tree join did not finish once after video cancellation");return;
  }
  if(test.startsWith("video-")){
   enabled=false;games=false;video=!test.equals("video-off");
   VideoCoinAutomation.hold=test.equals("video-cancel");
   NativeTaskAutomation automation=engine(new LocalTaskStore(),new DailyAutomation());
   automation.onActivity(new android.app.Activity());int[] finished={0};
   automation.onReady(HuyaTaskClient.uid,()->finished[0]++);Handler.advance(30000);
   check(VideoCoinAutomation.starts==(video?1:0),"independent video preference was not respected");
   if(test.equals("video-cancel")){
    check(!automation.isIdle()&&finished[0]==0,"active video must keep the serial queue busy");
    automation.invalidateTaskLists();Handler.advance(0);
    check(VideoCoinAutomation.cancels==1&&finished[0]==1&&automation.isIdle(),"configuration refresh did not cancel video and resume queue exactly once");
   }else{
    check(finished[0]==1&&automation.isIdle(),"video boundary did not finish serial queue");
    automation.onReady(HuyaTaskClient.uid,()->finished[0]++);Handler.advance(30000);
    check(VideoCoinAutomation.starts==(video?1:0)&&finished[0]==2,"same-account same-day onReady repeated video session or stalled queue");
   }
   return;
  }
  if(test.startsWith("game-")){
   enabled=false;games=!test.startsWith("game-audit");LocalTaskStore store=new LocalTaskStore();
   HuyaTaskClient.gameReady=test.startsWith("game-reward")||test.equals("game-unverified");
   HuyaTaskClient.gameDenied=test.equals("game-reward-denied");HuyaTaskClient.gameUnknown=test.equals("game-reward-unknown");
   HuyaTaskClient.gameRoute=test.equals("game-unverified")||test.equals("game-entrance")?"unknown":"native:a";
   HuyaTaskClient.gameEntrance=test.equals("game-entrance");
   NativeTaskAutomation automation=engine(store,new DailyAutomation());automation.onActivity(new android.app.Activity());
   if(test.equals("game-busy-recover")||test.equals("game-host-recover")){
    boolean busy=test.equals("game-busy-recover");Object manual=new Object();android.app.Activity source=new android.app.Activity();
    automation.onActivity(source);source.gone=!busy;BackgroundGameDisplay.busy=busy;
    if(busy)BackgroundGameDisplay.INSTANCE.owner=manual;
    automation.onReady(HuyaTaskClient.uid);Handler.advance(30000);
    check(automation.isIdle()&&store.claims.isEmpty()&&BackgroundGameDisplay.plays==(busy?1:0),
     "unresumed start did not finish without consuming daily attempts");
    if(busy)check(BackgroundGameDisplay.INSTANCE.owner==manual&&BackgroundGameDisplay.stops==0,"busy auto queue closed manual session");
    int reads=HuyaTaskClient.gameReads;source.gone=false;BackgroundGameDisplay.busy=false;BackgroundGameDisplay.INSTANCE.owner=null;
    automation.onReady(HuyaTaskClient.uid);Handler.advance(10000);
    check(HuyaTaskClient.gameReads>reads&&BackgroundGameDisplay.plays==(busy?2:1)&&!automation.isIdle(),
     "same-process onReady could not recover after busy or host missing without changing epoch");
    check(!store.claims.isEmpty(),"recovered resumed game did not persist its attempt");return;
   }
   if(test.equals("game-audit-retry")||test.equals("game-query-retry")||test.equals("game-malformed-retry")||test.equals("game-query-timeout-retry")){
    HuyaTaskClient.gameReadError=test.equals("game-audit-retry")||test.equals("game-query-retry");
    HuyaTaskClient.gameMalformed=test.equals("game-malformed-retry");HuyaTaskClient.gameDropRead=test.equals("game-query-timeout-retry");
    automation.onReady(HuyaTaskClient.uid);Handler.advance(30000);
    check(HuyaTaskClient.gameReads==1&&store.gamePublished==0&&BackgroundGameDisplay.plays==0&&automation.isIdle(),
     "failed first game query continued the queue");
    HuyaTaskClient.gameReadError=false;HuyaTaskClient.gameMalformed=false;HuyaTaskClient.gameDropRead=false;
    automation.onReady(HuyaTaskClient.uid);Handler.advance(10000);
    check(HuyaTaskClient.gameReads==2&&store.gamePublished==1&&BackgroundGameDisplay.plays==(games?1:0),
     "failed first query consumed today's audit/run slot");return;
   }
   if(test.equals("game-stale-start")){
    HuyaTaskClient.gameDropRead=true;
    automation.onReady(HuyaTaskClient.uid);HuyaTaskClient.uid=13;
    automation.invalidateTaskLists();Handler.advance(30000);
    check(HuyaTaskClient.gameReads==1&&BackgroundGameDisplay.plays==0&&automation.isIdle(),
     "account change did not cancel the already-started independent game query");
    HuyaTaskClient.uid=12;HuyaTaskClient.gameDropRead=false;automation.onReady(12);Handler.advance(10000);
    check(HuyaTaskClient.gameReads==2,"cancelled old phase consumed today's game run cache");return;
   }
   automation.onReady(HuyaTaskClient.uid);Handler.advance(60000);
   if(test.startsWith("game-reward")){
    boolean accepted=test.equals("game-reward");
    check(HuyaTaskClient.gameClaims==1&&BackgroundGameDisplay.plays==0&&automation.isIdle(),"ready game reward did not use native claim path");
    check(HuyaTaskClient.gameReads==(accepted?2:1)&&store.gamePublished==(accepted?2:1),"reward reply bypassed fresh received confirmation or error stop");
    check(store.successes==(accepted?1:0),"unconfirmed game reward was logged as success");return;
   }
   check(HuyaTaskClient.gameReads==1&&store.gamePublished==1,"games were not queried and published independently of coin master");
   if(test.equals("game-unverified")){
    check(BackgroundGameDisplay.plays==0&&HuyaTaskClient.gameClaims==0&&automation.isIdle(),"normal gameId without verified native action permitted play or reward");return;
   }
   if(test.equals("game-audit")){
    check(BackgroundGameDisplay.plays==0&&HuyaTaskClient.gameClaims==0&&automation.isIdle(),"disabled audit executed a game/reward");
    automation.onReady(HuyaTaskClient.uid);Handler.advance(10000);check(HuyaTaskClient.gameReads==1,"same-day audit repeated");return;
   }
   check(BackgroundGameDisplay.plays==1&&!automation.isIdle(),"game phase did not retain serial running state");
   if(test.equals("game-resumed-once")){
    automation.invalidateTaskLists();Handler.advance(2000);int reads=HuyaTaskClient.gameReads;
    automation.onReady(HuyaTaskClient.uid);Handler.advance(10000);
    check(BackgroundGameDisplay.plays==1&&HuyaTaskClient.gameReads==reads&&automation.isIdle(),"real resumed run lost its daily slot");return;
   }
   if(test.equals("game-epoch")){
    epoch="second";Handler.advance(1000);Handler.advance(2000);
    check(BackgroundGameDisplay.stops==1&&automation.isIdle(),"changed epoch did not stop owned session");
    automation.onReady(HuyaTaskClient.uid);Handler.advance(10000);
    check(HuyaTaskClient.gameReads==2&&BackgroundGameDisplay.plays==1,"new epoch skipped query or repeated daily attempt");return;
   }
   automation.invalidateTaskLists();Handler.advance(2000);
   check(BackgroundGameDisplay.stops==1&&automation.isIdle(),"snapshot invalidation did not cancel and release games");return;
  }
  if(test.equals("hourly-reward-slots")||test.equals("ambiguous-hourly-slots")){
   HuyaTaskClient.meal=false;HuyaTaskClient.dropReward=test.startsWith("ambiguous");
   Host host=new Host();host.start();Handler.advance(30000);
   host.start();Handler.advance(30000);
   check(HuyaTaskClient.rewards==1,"same-hour reopening submitted a duplicate reward");
   Handler.advance(nextHour());host.start();Handler.advance(30000);
   check(HuyaTaskClient.rewards==2,"a daily claim key blocked the next official hourly reward");
   return;
  }
  if(test.equals("stale-hourly-snapshot")){
   HuyaTaskClient.meal=false;base=java.time.Instant.parse("2030-01-01T00:59:58Z").toEpochMilli();
   new Host().start();Handler.advance(10000);
   check(HuyaTaskClient.rewards==0,"an old-hour task snapshot triggered a new-hour reward");
   return;
  }
  if(test.equals("meal-slots")){
   HuyaTaskClient.hourly=false;HuyaTaskClient.mealReady=true;
   Host host=new Host();host.start();Handler.advance(60000);
   host.start();Handler.advance(60000);
   check(HuyaTaskClient.mealClaims==1,"same meal was submitted twice");
   HuyaTaskClient.mealId=1239247;host.start();Handler.advance(60000);
   check(HuyaTaskClient.mealClaims==2,"a later official meal slot was blocked");
   return;
  }
  if(test.equals("initial-day-boundary")){
   base=java.time.Instant.parse("2030-01-01T15:59:58Z").toEpochMilli();
   NativeTaskAutomation automation=engine(new LocalTaskStore(),new DailyAutomation());
   automation.onReady(HuyaTaskClient.uid);Handler.advance(120000);
   check(HuyaTaskClient.reads==1,"initial queue crossing midnight lost the new-day coin monitor");
   check("12/2030-01-02".equals(LocalTaskStore.scope),"initial midnight rollover kept the previous task scope");
   check(HuyaTaskClient.gameReads==1,"independent initial game query was repeated at the coin day boundary");
   Handler.advance(nextHour()+60000);
   check(HuyaTaskClient.reads==2,"initial midnight rollover did not continue hourly coin checks");
   check(HuyaTaskClient.gameReads==1,"coin timer restarted an unrelated new-day game phase");
   return;
  }
  if(test.equals("initial-hour-boundary")){
   base=java.time.Instant.parse("2030-01-01T00:59:30Z").toEpochMilli();
   engine(new LocalTaskStore(),new DailyAutomation()).onReady(HuyaTaskClient.uid);
   Handler.advance(150000);
   check(HuyaTaskClient.reads==2&&HuyaTaskClient.rewards==1,
    "initial queue crossing an hour missed the current-hour refresh");
   return;
  }
  if(test.equals("failed-query")){
   HuyaTaskClient.offline=true;
   engine(new LocalTaskStore(),new DailyAutomation()).onReady(HuyaTaskClient.uid);
   Handler.advance(600000);
   check(HuyaTaskClient.reads==1,"failed query caused repeated short-interval polling");
   HuyaTaskClient.offline=false;Handler.advance(nextHour()+60000);
   check(HuyaTaskClient.reads==2&&HuyaTaskClient.rewards==1,"next hour did not recover a failed list query");
   return;
  }
  if(test.equals("cross-day"))base=java.time.Instant.parse("2030-01-01T15:10:00Z").toEpochMilli();
  if(test.equals("refresh-after-unready")){
   HuyaTaskClient.readyAt=(hour()+1)*HOUR;HuyaTaskClient.mealReady=false;
  }
  DailyAutomation gifts=new DailyAutomation();
  NativeTaskAutomation automation=engine(new LocalTaskStore(),gifts);
  automation.onReady(HuyaTaskClient.uid);Handler.advance(360000);
  check(HuyaTaskClient.reads==1,"initial coin list was not queried once");
  if(test.equals("refresh-after-unready"))check(HuyaTaskClient.rewards==0&&HuyaTaskClient.mealClaims==0,
   "a reward was claimed before official readiness");
  automation.onReady(HuyaTaskClient.uid);Handler.advance(360000);
  check(HuyaTaskClient.reads==1,"same-hour reopen polled the coin list");
  long boundary=nextHour();Handler.advance(boundary-1);
  check(HuyaTaskClient.reads==1,"coin list was polled before the next hour");
  if(test.equals("account-stop"))HuyaTaskClient.uid=13;
  if(test.equals("switch-stop"))enabled=false;
  if(test.equals("task-switch-stop"))taskEnabled=false;
  if(test.equals("busy-recheck"))gifts.idle=false;
  if(test.equals("refresh-after-unready"))HuyaTaskClient.mealReady=true;
  Handler.advance(360000);
  if(test.equals("cross-day")){
   check(HuyaTaskClient.reads==2,"live Huya coin monitor failed to query at the new-day boundary");
   check("12/2030-01-02".equals(LocalTaskStore.scope),"new-day task catalog kept the previous date scope");
   check(HuyaTaskClient.gameReads==1,"coin rollover restarted unrelated daily games");
   Handler.advance(nextHour()+60000);check(HuyaTaskClient.reads==3,"new-day monitor did not continue by hour");return;
  }
  if(test.endsWith("-stop")){
   check(HuyaTaskClient.reads==1,"inactive account or task switch kept polling");
   Handler.advance(2*HOUR);
   check(HuyaTaskClient.reads==1,"stopped coin timer restarted itself");
   if(test.equals("switch-stop")||test.equals("task-switch-stop")){
    enabled=true;taskEnabled=true;automation.onReady(HuyaTaskClient.uid);Handler.advance(60000);
    check(HuyaTaskClient.reads==2,"reenabling the same-day coin switch did not resume queries");
   }
   return;
  }
  if(test.equals("busy-recheck")){
   check(HuyaTaskClient.reads==2,"unrelated gift queue blocked the coin tree");
   gifts.idle=true;Handler.advance(120000);
  }
  check(HuyaTaskClient.reads==2,"the daily list cache blocked the next-hour official query");
  if(test.equals("refresh-after-unready"))check(HuyaTaskClient.rewards==1&&HuyaTaskClient.mealClaims==1,
   "newly ready official hourly or meal reward was not claimed");
  Handler.advance(nextHour()+60000);
  check(HuyaTaskClient.reads==3,"coin monitor did not schedule the following hour");
  check(HuyaTaskClient.mealClaims<=1,"hourly rechecks repeated the same meal reward");
 }
}
'''


CLIENT = r'''
package io.github.saycm.huyaplus;
import java.util.*;
final class HuyaTaskClient {
 static long uid=12,readyAt;
 static int reads,rewards,mealReads,mealClaims,mealId=1239241,gameReads,gameClaims;
 static boolean hourly=true,meal=true,mealReady=true,dropReward,offline;
 static boolean gameReady,gameClaimed,gameDenied,gameUnknown,gameEntrance,gameReadError,gameMalformed,gameDropRead;static String gameRoute="native:a";
 static boolean cumulative,cumulativeMixed,cumulativeMismatch,cumulativeDrop;
 static int cumulativeStatus=1,cumulativeQueries,cumulativeClaims;
 static long cumulativeCurrent=6000;
 static TaskWire.Struct cumulativeBody(int id){return new TaskWire.Struct().field(0,cumulativeCurrent)
  .field(1,5000L).field(2,2000L).field(3,cumulativeStatus).field(4,id);}
 static final Set<String> rewarded=new HashSet<>();
 static final Set<Integer> mealRewarded=new HashSet<>();
 HuyaTaskClient(ClassLoader loader){}
 HuyaTaskClient(ClassLoader loader,java.util.function.Consumer<String> diagnostic){}
 static String failureSummary(Throwable failure){return failure.getClass().getSimpleName();}
 long loggedInUid()throws ReflectiveOperationException{return uid;}
 boolean notificationEnabled(Object context)throws ReflectiveOperationException{return false;}
 void claimDiceVideo(long account,String action,java.util.function.BooleanSupplier allowed,
   NativeTaskRunner.ActionReply reply,long interval,java.util.function.Consumer<Runnable> later){
  throw new AssertionError("unexpected dice video");
 }
 void send(long account,String servant,String function,TaskWire.Struct request,NativeTaskRunner.Reply reply){
  CoinScheduleTest.check(account==uid,"request used an old account");
  TaskWire.Struct response=new TaskWire.Struct();
  if(function.equals("getGoldCoinCumulativeTask")){
   CoinScheduleTest.check(servant.equals("wupui"),"wrong cumulative query endpoint");cumulativeQueries++;
   reply.complete(cumulativeBody(cumulativeMismatch?1000000032:1000000031),0);return;
  }
  if(function.equals("getMiniGameTaskList")){
   CoinScheduleTest.check(servant.equals("wupui")&&request.number(1)==1&&request.get(2) instanceof Map,"incorrect game list endpoint/source/map");gameReads++;
   if(gameDropRead)return;
   if(gameReadError){reply.complete(response,7);return;}
   if(gameMalformed){reply.complete(response.field(3,"invalid trial module"),0);return;}
   TaskWire.Struct normal=new TaskWire.Struct().field(1,"native trial").field(4,47)
    .field(6,List.of(new TaskWire.Struct().field(0,7).field(2,88L)))
    .field(7,gameRoute).field(11,1).field(12,gameReady?1:0).field(13,gameClaimed?1:0).field(14,77L).field(19,"a").field(20,1);
   reply.complete(response.field(1,gameEntrance?List.of(new TaskWire.Struct().field(0,"a").field(1,"entrance").field(3,"native:a").field(4,1)):List.of())
    .field(2,List.of()).field(3,new TaskWire.Struct().field(2,List.of(
    new TaskWire.Struct().field(0,77L).field(1,1).field(2,TaskWire.encode(normal))))),0);return;
  }
  if(function.equals("receiveRewardTaskPrize")){
   CoinScheduleTest.check(servant.equals("wupui")&&request.number(1)==77&&request.number(2)==1&&request.text(3).isEmpty()
    &&request.get(4) instanceof Map&&((Map<?,?>)request.get(4)).isEmpty(),"wrong native game reward endpoint/source/fields");
   gameClaims++;if(!gameDenied&&!gameUnknown)gameClaimed=true;
   reply.complete(response.field(0,gameUnknown?0:1).field(3,gameDenied?7:0),0);return;
  }
  if(function.equals("getJumpGameTaskList")){reply.complete(response.field(0,List.of()),0);return;}
  if(function.equals("getLiveBoxUserGrowthPage")){
   reads++;List<TaskWire.Struct> tasks=new ArrayList<>();
   if(offline){reply.complete(response,-1);return;}
   if(hourly)tasks.add(new TaskWire.Struct().field(0,1L).field(1,1)
    .field(2,CoinScheduleTest.now()>=readyAt?1:0).field(3,0).field(4,2).field(5,"整点领金币").field(28,1));
   if(meal)tasks.add(new TaskWire.Struct().field(0,2L).field(1,1).field(2,0).field(3,0)
    .field(4,2).field(5,"饭点领金币补贴").field(28,34)
    .field(14,"https://zt.huya.com/b3f393e7/mobile/index.html"));
   List<TaskWire.Struct> groups=new ArrayList<>();groups.add(new TaskWire.Struct().field(0,"每日赚金币").field(1,tasks).field(2,1));
   if(cumulative)groups.add(cumulativeMixed?new TaskWire.Struct().field(0,"今日已赚").field(2,6)
    .field(4,List.of(new TaskWire.Struct().field(0,5).field(1,TaskWire.encode(cumulativeBody(1000000031)))))
    :new TaskWire.Struct().field(0,"今日已赚").field(2,17).field(3,TaskWire.encode(cumulativeBody(1000000031))));
   byte[] data=TaskWire.encode(new TaskWire.Struct().field(0,groups));
   reply.complete(response.field(1,List.of(new TaskWire.Struct().field(0,14).field(1,data))),0);return;
  }
  if(function.equals("receiveUserLevelTaskPrize")){
   if(request.number(1)==1000000031){
    CoinScheduleTest.check(servant.equals("commui")&&request.number(2)==1,"wrong cumulative receipt endpoint or source");
    CoinScheduleTest.check(cumulativeStatus==1&&cumulativeCurrent>=5000&&++cumulativeClaims==1,"unearned or duplicate cumulative reward");
    if(cumulativeDrop)return;cumulativeStatus=2;reply.complete(response.field(0,1),0);return;
   }
   CoinScheduleTest.check(servant.equals("commui")&&request.number(1)==1,"wrong hourly endpoint or payload");
   CoinScheduleTest.check(rewarded.add(account+"/"+CoinScheduleTest.hour()),"duplicate hourly reward request");
   rewards++;if(!dropReward)reply.complete(response.field(0,1),0);return;
  }
  if(function.equals("getUserTaskDetailByTaskId")){
   CoinScheduleTest.check(servant.equals("webActUI")&&request.number(1)==24675,"wrong meal endpoint or payload");
   int id=(int)request.number(2);mealReads++;
   boolean ready=mealReady&&id==mealId;
   reply.complete(response.field(0,200).field(2,new TaskWire.Struct().field(0,24675).field(1,id)
    .field(12,ready?1:0).field(13,mealRewarded.contains(id)?1:0)
    .field(25,List.of(new TaskWire.Struct().field(4,9).field(12,ready?1:0)))),0);return;
  }
  if(function.equals("receivePrize")){
   int id=(int)request.number(2);
   CoinScheduleTest.check(mealReady&&id==mealId&&mealRewarded.add(id),"unearned or duplicate meal reward");
   mealClaims++;reply.complete(response.field(0,200),0);return;
  }
  throw new AssertionError("unexpected request: "+function);
 }
}
'''


class CoinScheduleTests(unittest.TestCase):
    def test_official_hour_and_meal_slots_recheck_without_duplicate_claims(self):
        package = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'
        sources = {
            'android/content/SharedPreferences.java': '''package android.content;
public interface SharedPreferences {String getString(String key,String fallback);java.util.Map<String,?> getAll();boolean getBoolean(String key,boolean fallback);}''',
            'android/content/Context.java': 'package android.content;public class Context {public Context getApplicationContext(){return this;}}',
            'android/content/Intent.java': 'package android.content;public class Intent {}',
            'android/app/Activity.java': '''package android.app;public class Activity extends android.content.Context {
 public boolean gone;public boolean isFinishing(){return false;}public boolean isDestroyed(){return gone;}}''',
            'io/github/saycm/huyaplus/BackgroundGameDisplay.java': '''package io.github.saycm.huyaplus;
final class BackgroundGameDisplay {
 static int plays,stops;static boolean busy;static final BackgroundGameDisplay INSTANCE=new BackgroundGameDisplay();Object owner;
 static BackgroundGameDisplay current(){return INSTANCE;}static boolean isSecondaryGameActivity(android.app.Activity a){return false;}
 void play(android.app.Activity source,android.content.Intent intent,Object owner,java.util.function.BooleanSupplier allowed,
  java.util.function.Consumer<GameStartResult> ready){plays++;if(busy){ready.accept(GameStartResult.BUSY);return;}
  this.owner=owner;ready.accept(allowed.getAsBoolean()?GameStartResult.READY:GameStartResult.CANCELLED);}
 void stop(Object owner,Runnable released){if(this.owner==owner){stops++;this.owner=null;}
  new android.os.Handler(android.os.Looper.getMainLooper()).postDelayed(released,1000);}
}''',
            'io/github/saycm/huyaplus/BackgroundGameAudio.java': '''package io.github.saycm.huyaplus;
final class BackgroundGameAudio {static boolean muteEnabled(){return true;}}''',
            'io/github/saycm/huyaplus/NativeGameRoute.java': '''package io.github.saycm.huyaplus;
final class NativeGameRoute {static String gameKey(String action){return action.equals("native:a")?"a":"";}
 static android.content.Intent intent(android.app.Activity source,String action){return new android.content.Intent();}}''',
            'android/os/Handler.java': DAILY_SOURCES['android/os/Handler.java'].replace(
                'static long now;', 'public static long now;'),
            'android/os/Looper.java': DAILY_SOURCES['android/os/Looper.java'],
            'android/util/Log.java': 'package android.util;public class Log {public static final int WARN=5;}',
            'io/github/libxposed/api/XposedModule.java': '''package io.github.libxposed.api;
public class XposedModule {public void log(int level,String tag,String detail){}}''',
            'io/github/saycm/huyaplus/HuyaTaskClient.java': CLIENT,
            'io/github/saycm/huyaplus/DailyAutomation.java': '''package io.github.saycm.huyaplus;
final class DailyAutomation {
 boolean idle=true;
 boolean isIdle(){return idle;}
 void resumePendingLogin(){}
 void sendDiceGrain(long account,String day,AutomationRules.GrainPart part,
   java.util.function.BooleanSupplier allowed,NativeTaskRunner.ActionReply reply){throw new AssertionError("unexpected gift");}
}''',
            'io/github/saycm/huyaplus/LocalTaskStore.java': '''package io.github.saycm.huyaplus;
import java.util.*;
final class LocalTaskStore {
 static String scope;
 void selectTaskScope(String value){scope=value;}
 int gamePublished,successes;
 final Set<String> claims=new HashSet<>();
 boolean claim(String key){return claims.add(key);}
 void release(String key){claims.remove(key);}
 boolean hasClaim(String key){return claims.contains(key);}
 void append(String type,String title,String state,String detail){if(type.equals("小游戏任务")&&state.equals("成功"))successes++;}
 void replaceTasks(String day,List<NativeTaskCatalog.Task> tasks){}
 void replaceDiceTasks(String day,List<DiceTaskCatalog.Task> tasks){}
 void replaceGameTasks(String day,GameTaskCatalog.Snapshot tasks){gamePublished++;}
 List<AutomationRules.GrainPart> diceGrainPlan(String day){return null;}
 List<AutomationRules.GrainPart> saveDiceGrainPlan(String day,List<AutomationRules.GrainPart> plan){return plan;}
}''',
            'io/github/saycm/huyaplus/FreeGiftBackgroundTask.java': DAILY_SOURCES['io/github/saycm/huyaplus/FreeGiftBackgroundTask.java'],
            'io/github/saycm/huyaplus/VideoCoinAutomation.java': DAILY_SOURCES[
                'io/github/saycm/huyaplus/VideoCoinAutomation.java'].replace(
                    'return a.displayId!=0\n &&a.getClass().getName().equals("com.duowan.kiwi.immersepage.impl.ImmersePageActivity")',
                    'return false'),
            'io/github/saycm/huyaplus/CoinScheduleTest.java': HARNESS,
        }
        with tempfile.TemporaryDirectory(dir=ROOT / 'build/test-tmp') as directory:
            folder = Path(directory)
            files = []
            for name, content in sources.items():
                path = folder / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding='utf-8')
                files.append(str(path))
            files += [str(package / (name + '.java')) for name in (
                'TaskWire', 'GlassSettings', 'AutomationRules', 'NativeTaskCatalog',
                'NativeTaskRunner', 'ReservationTaskRunner', 'NativeTaskAutomation', 'DiceTaskRunner',
                'DiceTaskCatalog', 'DiceMissionRunner', 'WelfareSignRunner', 'GameTaskCatalog', 'GameStartResult', 'GameTaskRunner',
                'RedPacketAutomation', 'RedPacketRunner', 'RedPacketCatalog')]
            cumulative_source = package / 'CumulativeGoldRunner.java'
            if cumulative_source.exists():
                files.append(str(cumulative_source))
            result = subprocess.run(
                [str(JDK / 'bin' / ('javac' + EXE)), '-encoding', 'UTF-8', '-d', str(folder), *files],
                capture_output=True, text=True, encoding='utf-8', creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(result.returncode, 0, result.stderr)
            for case in ('cumulative-unknown-isolated', 'cumulative-prefs-stop', 'cumulative-ready', 'cumulative-mixed', 'cumulative-wait', 'cumulative-off', 'cumulative-unknown',
                         'cumulative-mismatch', 'cumulative-timeout', 'cumulative-video', 'cumulative-account-stop', 'cumulative-switch-stop',
                         'parallel-media-lock', 'parallel-video-coins', 'parallel-video-hour', 'video-off', 'video-once', 'video-cancel', 'refresh-after-unready', 'hourly-reward-slots', 'ambiguous-hourly-slots',
                         'stale-hourly-snapshot', 'meal-slots', 'account-stop', 'cross-day',
                         'switch-stop', 'task-switch-stop', 'busy-recheck',
                         'initial-hour-boundary', 'initial-day-boundary', 'failed-query', 'game-audit', 'game-enabled', 'game-epoch',
                         'game-reward', 'game-reward-denied', 'game-reward-unknown', 'game-unverified', 'game-entrance', 'game-stale-start',
                         'game-audit-retry', 'game-query-retry', 'game-malformed-retry', 'game-query-timeout-retry',
                         'game-busy-recover', 'game-host-recover', 'game-resumed-once'):
                with self.subTest(case=case):
                    result = subprocess.run(
                        [str(JDK / 'bin' / ('java' + EXE)), '-Dfile.encoding=UTF-8', '-cp', str(folder),
                         'io.github.saycm.huyaplus.CoinScheduleTest', case],
                        capture_output=True, text=True, encoding='utf-8', creationflags=subprocess.CREATE_NO_WINDOW)
                    self.assertEqual(result.returncode, 0, result.stderr)
