"""Exercise the real game queue with deterministic time and a protocol-boundary fixture."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
JDK = Path(os.environ["JAVA_HOME"])
EXE = ".exe" if os.name == "nt" else ""

CATALOG = r'''
package io.github.saycm.huyaplus;
import java.util.*;
final class GameTaskCatalog {
 static final Map<Long,Snapshot> snapshots=new HashMap<>();
 static final class Entrance {}
 static final class Snapshot {
  final List<Task> tasks; final Task cumulative; final List<Entrance> entrances=Collections.emptyList();
  Snapshot(List<Task> tasks,Task cumulative){this.tasks=tasks;this.cumulative=cumulative;}
 }
 static final class Task {
  final long id,gold=1; final String title,gameId,action="builtin",blocked="";
  final int type,target,progress,received,canComplete;
  final Map<String,String> extra=Collections.emptyMap();
  Task(long id,String game,int type,int target,int progress,int received){this(id,game,type,target,progress,received,1);}
  Task(long id,String game,int type,int target,int progress,int received,int canComplete){this.id=id;gameId=game;
   title="task-"+id;this.type=type;this.target=target;this.progress=progress;this.received=received;this.canComplete=canComplete;}
  boolean isTrial(){return type==47||type==53;} boolean isCumulative(){return type==54;}
  boolean complete(){return target>0&&progress>=target&&canComplete==1;}
  boolean claimable(){return received==0&&canComplete==1&&complete();}
  String key(){return "game/"+id;} String statusLabel(){return complete()?"可领奖":"未完成";}
  String statusDetail(){return progress+"/"+target;}
  TaskWire.Struct request(int source){return new TaskWire.Struct().field(1,id).field(2,source);}
 }
 static Snapshot read(TaskWire.Struct body){Snapshot value=snapshots.get(body.number(99));
  if(value==null)throw new IllegalArgumentException("malformed snapshot");return value;}
}
'''

HARNESS = r'''
package io.github.saycm.huyaplus;
import java.util.*;import java.util.function.BooleanSupplier;
public class GameRunnerTest {
 static final long INTERVAL=5000;
 static void check(boolean ok,String why){if(!ok)throw new AssertionError(why);}
 static GameTaskCatalog.Task task(long id,String game,int progress,int received){
  return new GameTaskCatalog.Task(id,game,47,1,progress,received);}
 static GameTaskCatalog.Snapshot snapshot(int progress,int target,GameTaskCatalog.Task... tasks){
  return new GameTaskCatalog.Snapshot(Arrays.asList(tasks),target==0?null:
   new GameTaskCatalog.Task(999,"",54,target,progress,0));}
 static class Work implements Comparable<Work>{final long at,order;final Runnable run;
  Work(long at,long order,Runnable run){this.at=at;this.order=order;this.run=run;}
  public int compareTo(Work other){int c=Long.compare(at,other.at);return c!=0?c:Long.compare(order,other.order);}}
 static class Host implements GameTaskRunner.Host {
  long now,serial,uid=12;String date="2030-01-01";boolean enabled=true,manual;int epoch;
  int reads,published,claims,plays,stops,live,maxLive,finished;
  long releaseDelay=2000;boolean dropRead,malformed,readError,dropPlay,dropClaim,rejectClaim;
  boolean autoResume=true,progressOnRead=true,confirmReward=true,rejectStarts,failAttemptRecord,throwAttemptRecord;
  GameStartResult startupFailure;
  GameTaskCatalog.Snapshot current;
  final Set<String> keys=new HashSet<>(),unsupported=new HashSet<>(),failGames=new HashSet<>();
  final List<String> played=new ArrayList<>(),logs=new ArrayList<>();
  final List<Long> readTimes=new ArrayList<>(),claimed=new ArrayList<>();
  final PriorityQueue<Work> work=new PriorityQueue<>();
  java.util.function.Consumer<GameStartResult> heldPlay;
  NativeTaskRunner.ActionReply heldClaim;NativeTaskRunner.Reply heldRead;
  BooleanSupplier allowed;String game;Runnable onRead=()->{};GameTaskRunner runner;
  Host(GameTaskCatalog.Snapshot snapshot){current=snapshot;}
  public boolean active(long account,String day){return uid==account&&date.equals(day)&&epoch==0;}
  public boolean enabled(){return enabled;}
  public boolean playable(GameTaskCatalog.Task task){return !unsupported.contains(task.gameId);}
  public boolean rewardAllowed(GameTaskCatalog.Task task){return !unsupported.contains(task.gameId);}
  public boolean hasClaim(String key){return keys.contains(key);}
  public boolean claim(String key){
   if(key.startsWith("game-attempt/")){
    if(throwAttemptRecord)throw new IllegalStateException("record failed");if(failAttemptRecord)return false;
   }
   return keys.add(key);}
  public void later(long delay,Runnable run){work.add(new Work(now+delay,serial++,run));}
  public void publish(GameTaskCatalog.Snapshot snapshot){published++;}
  public void log(String title,String state,String detail){logs.add(title+":"+state+":"+detail);}
  public void readSnapshot(NativeTaskRunner.Reply reply){reads++;readTimes.add(now);heldRead=reply;
   onRead.run();if(dropRead)return;
   if(live>0&&game!=null&&progressOnRead){List<GameTaskCatalog.Task> tasks=new ArrayList<>();int gain=0;
    for(GameTaskCatalog.Task t:current.tasks){if(t.gameId.equals(game)&&!t.complete()){tasks.add(task(t.id,t.gameId,1,0));gain=1;}else tasks.add(t);}
    int progress=current.cumulative==null?0:current.cumulative.progress+gain;
    current=snapshot(progress,current.cumulative==null?0:current.cumulative.target,tasks.toArray(new GameTaskCatalog.Task[0]));}
   long token=++serial;GameTaskCatalog.snapshots.put(token,current);
   reply.complete(new TaskWire.Struct().field(99,malformed?-1:token),readError?-1:0);}
  public void claimReward(GameTaskCatalog.Task task,NativeTaskRunner.ActionReply reply){
   claims++;claimed.add(task.id);heldClaim=reply;if(dropClaim)return;
   if(confirmReward&&!rejectClaim){List<GameTaskCatalog.Task> tasks=new ArrayList<>();
    for(GameTaskCatalog.Task t:current.tasks)tasks.add(t.id==task.id?new GameTaskCatalog.Task(t.id,t.gameId,t.type,t.target,t.progress,1):t);
    GameTaskCatalog.Task cumulative=current.cumulative;
    if(cumulative!=null&&cumulative.id==task.id)cumulative=new GameTaskCatalog.Task(999,"",54,cumulative.target,cumulative.progress,1);
    current=new GameTaskCatalog.Snapshot(tasks,cumulative);}
   reply.complete(!rejectClaim,rejectClaim?"denied":"accepted");}
  public void play(GameTaskCatalog.Task task,BooleanSupplier allowed,java.util.function.Consumer<GameStartResult> reply){
   check(live==0,"overlapping play");plays++;played.add(task.gameId);
   this.allowed=allowed;heldPlay=reply;
   if(startupFailure!=null){reply.accept(startupFailure);return;}
   if(manual||rejectStarts){reply.accept(manual?GameStartResult.BUSY:GameStartResult.HOST_UNAVAILABLE);return;}game=task.gameId;
   if(failGames.contains(game)){reply.accept(GameStartResult.START_FAILED);return;}
   live++;maxLive=Math.max(live,maxLive);
   if(autoResume&&!dropPlay)reply.accept(GameStartResult.READY);}
  public void stopOwned(Runnable released){stops++;
   later(releaseDelay,()->{if(!manual){live=0;game=null;}released.run();});}
  void start(){runner=new GameTaskRunner(this,INTERVAL,()->finished++);runner.start(12,"2030-01-01");}
  void advance(long delay){long end=now+delay;int budget=10000;
   while(!work.isEmpty()&&work.peek().at<=end){check(budget-->0,"unbounded work");Work next=work.remove();now=next.at;next.run.run();}now=end;}
  boolean has(String text){return logs.stream().anyMatch(s->s.contains(text));}
 }
 public static void main(String[] args){String test=args[0];
  if(test.equals("busy-stops")||test.equals("host-stops")){
   Host h=new Host(snapshot(0,2,task(1,"a",0,0),task(2,"b",0,0)));
   h.manual=test.equals("busy-stops");h.rejectStarts=test.equals("host-stops");h.start();h.advance(500000);
   check(h.plays==1&&h.finished==1&&h.keys.isEmpty()&&h.claims==0,"global startup failure must stop the whole queue without consuming attempts");
   check(h.has(":停止:"),"global startup failure must explain why this run stopped");return;
  }
  if(test.startsWith("global-")){
   Host h=new Host(snapshot(0,2,task(1,"a",0,0),task(2,"b",0,0)));
   h.startupFailure=GameStartResult.valueOf(test.substring(7));h.start();h.advance(500000);
   check(h.plays==1&&h.finished==1&&h.keys.isEmpty()&&h.claims==0&&h.stops==1,
    "device-wide startup failure repeated across games or consumed attempts: "+h.startupFailure);
   check(h.has(h.startupFailure.detail)&&h.has(":停止:"),"specific startup reason was lost in queue log");return;
  }
  if(test.equals("audit")){Host h=new Host(snapshot(0,8,task(1,"a",0,0)));h.enabled=false;h.manual=true;h.start();h.advance(500000);
   check(h.reads==1&&h.published==1&&h.plays==0&&h.claims==0&&h.stops==0&&h.finished==1,"disabled audit must only query/publish");return;}
  if(test.equals("dedupe")){Host h=new Host(snapshot(0,8,task(1,"a",0,0),task(2,"a",0,0),task(3,"outside",0,0),
    task(4,"done",1,0),task(5,"received",0,1),task(6,"b",0,0)));h.unsupported.add("outside");h.start();h.advance(600000);
   check(h.played.equals(Arrays.asList("a","b"))&&h.maxLive==1&&h.finished==1,"trial eligibility or game deduplication failed: "+h.played);
   check(h.claimed.contains(4L)&&!h.claimed.contains(999L)&&h.has("全部处理"),"ready reward or completed scan missing");return;}
  if(test.equals("target")){Host h=new Host(snapshot(7,8,task(1,"a",0,0),task(2,"b",0,0)));h.start();h.advance(600000);
   check(h.played.equals(Arrays.asList("a","b"))&&h.claimed.equals(Arrays.asList(1L,2L,999L)),
    "must finish every trial game and claim cumulative last: "+h.claimed);return;}
  if(test.equals("no-local-count")){List<GameTaskCatalog.Task> tasks=new ArrayList<>();for(int i=1;i<=9;i++)tasks.add(task(i,"g"+i,0,0));
   Host h=new Host(snapshot(0,8,tasks.toArray(new GameTaskCatalog.Task[0])));h.progressOnRead=false;h.start();h.advance(2000000);
   check(h.plays==9&&h.claims==0&&h.finished==1&&h.has("全部处理"),"launch counts were treated as server completion");return;}
  if(test.equals("failed-next")){Host h=new Host(snapshot(0,2,task(1,"a",0,0),task(2,"b",0,0)));h.failGames.add("a");h.start();h.advance(600000);
   check(h.played.equals(Arrays.asList("a","b"))&&h.stops==2&&h.claimed.equals(Arrays.asList(2L)),"failed game stopped queue or earned reward");return;}
  if(test.equals("resumed")){Host h=new Host(snapshot(0,1,task(1,"a",0,0)));h.autoResume=false;h.start();h.advance(10000);
   check(h.reads==1,"queried game progress before true resumed callback");h.heldPlay.accept(GameStartResult.READY);h.advance(89999);
   check(h.reads==1,"first progress read occurred before ninety seconds from resumed");h.advance(1);
   check(h.reads==2,"first progress read missing");h.advance(50000);check(h.finished==1,"resumed queue did not finish");return;}
  if(test.equals("poll-budget")){Host h=new Host(snapshot(0,1,task(1,"a",0,0)));h.progressOnRead=false;h.start();h.advance(179999);
   check(h.readTimes.equals(Arrays.asList(0L,90000L,120000L,150000L))&&h.stops==0,"poll intervals or early close incorrect: "+h.readTimes);
   h.advance(1);check(h.stops==1&&h.live==1,"real play must stop at180s and await release");h.advance(6999);check(h.reads==4,"final refresh preceded cleanup plus interval");
   h.advance(1);check(h.reads==5&&h.finished==1&&h.claims==0,"final server refresh or budget missing");return;}
  if(test.equals("cancel")||test.equals("switch")||test.equals("day")||test.equals("account")||test.equals("off-on")){
   Host h=new Host(snapshot(0,8,task(1,"a",0,0),task(2,"b",0,0)));h.autoResume=false;h.start();
   if(test.equals("cancel"))h.runner.cancel();else if(test.equals("day"))h.date="2030-01-02";
   else if(test.equals("account"))h.uid=13;else h.enabled=false;
   if(test.equals("off-on")){h.enabled=true;h.epoch++;}h.advance(1000);
   h.heldPlay.accept(GameStartResult.READY);h.advance(500000);
   check(h.plays==1&&h.stops==1&&h.live==0&&h.claims==0&&h.finished==1&&!h.allowed.getAsBoolean(),"cancelled generation resumed work");return;}
  if(test.equals("cancel-closing")){Host h=new Host(snapshot(0,1,task(1,"a",0,0)));h.start();h.advance(90000);check(h.stops==1,"expected close underway");
   h.runner.cancel();h.advance(500000);check(h.stops==1&&h.finished==1&&h.claims==0,"cancel during cleanup duplicated stop or lost finish");return;}
  if(test.equals("read-timeout")||test.equals("malformed")||test.equals("read-error")){
   Host h=new Host(snapshot(0,1,task(1,"a",0,0)));h.dropRead=test.equals("read-timeout");h.malformed=test.equals("malformed");h.readError=test.equals("read-error");h.start();h.advance(500000);
   check(h.plays==0&&h.claims==0&&h.finished==1,"failed initial query continued queue");
   if(h.dropRead){long token=123;GameTaskCatalog.snapshots.put(token,h.current);h.heldRead.complete(new TaskWire.Struct().field(99,token),0);h.advance(500000);check(h.plays==0,"late timed-out read resurrected run");}return;}
  if(test.equals("claim-timeout")||test.equals("claim-unconfirmed")||test.equals("claim-reject")){
   Host h=new Host(snapshot(0,0,task(1,"a",1,0)));h.dropClaim=test.equals("claim-timeout");h.confirmReward=!test.equals("claim-unconfirmed");h.rejectClaim=test.equals("claim-reject");h.start();h.advance(500000);
   check(h.claims==1&&h.finished==1&&!h.has(":成功:"),"uncertain/rejected reward was retried or reported success");
   h.start();h.advance(500000);check(h.claims==1,"store deduplication did not protect unknown reward");return;}
  if(test.equals("already-target")){Host h=new Host(snapshot(8,8,task(1,"a",0,0),task(2,"reward",1,0)));h.start();h.advance(500000);
   check(h.plays==1&&h.claimed.containsAll(Arrays.asList(1L,2L,999L))&&h.claimed.get(h.claimed.size()-1)==999L
    &&h.has(":成功:"),"reached target stopped remaining games or rewards unconfirmed: "+h.claimed);return;}
  if(test.equals("target-unclaimable")||test.equals("target-received")){
   boolean received=test.equals("target-received");GameTaskCatalog.Task cumulative=new GameTaskCatalog.Task(999,"",54,8,received?0:8,received?1:0,received?1:0);
   Host h=new Host(new GameTaskCatalog.Snapshot(Arrays.asList(task(1,"a",0,0)),cumulative));
   h.progressOnRead=false;h.start();h.advance(500000);
   check(h.plays==1&&h.claims==0&&h.finished==1,"unclaimable cumulative target stopped a remaining trial or bypassed claimability");return;}
  if(test.equals("received-alias")){Host h=new Host(snapshot(0,8,task(1,"a",0,1),task(2,"a",0,0)));h.start();h.advance(500000);
   check(h.plays==0,"a received game was reopened via another entrance");return;}
  if(test.equals("unknown-event")){GameTaskCatalog.Task unknown=new GameTaskCatalog.Task(44,"builtin",46,1,1,0);
   Host h=new Host(snapshot(0,0,unknown));h.start();h.advance(500000);
   check(h.claims==0&&h.plays==0&&h.published==1,"non-trial event task was performed or rewarded");return;}
  if(test.equals("cancel-before-claim")){Host h=new Host(snapshot(0,0,task(1,"a",1,0)));h.start();h.runner.cancel();h.advance(500000);
   check(h.claims==0&&h.keys.isEmpty(),"cancel before dispatch consumed a reward submission key");return;}
  if(test.equals("mid-play-error")){Host h=new Host(snapshot(0,2,task(1,"a",0,0),task(2,"b",0,0)));h.start();h.readError=true;h.advance(500000);
   check(h.plays==1&&h.stops==1&&h.finished==1&&h.claims==0,"server error during play did not stop and release queue");return;}
  if(test.equals("late-claim")){Host h=new Host(snapshot(0,0,task(1,"a",1,0)));h.dropClaim=true;h.start();h.advance(30000);
   int reads=h.reads;h.heldClaim.complete(true,"late");h.advance(500000);
   check(h.reads==reads&&!h.has(":成功:")&&h.finished==1,"late reward callback continued stopped generation");return;}
  if(test.equals("cancel-read")){Host h=new Host(snapshot(0,1,task(1,"a",0,0)));h.dropRead=true;h.start();h.runner.cancel();long token=444;
   GameTaskCatalog.snapshots.put(token,h.current);h.heldRead.complete(new TaskWire.Struct().field(99,token),0);h.advance(500000);
   check(h.plays==0&&h.claims==0&&h.finished==1&&h.stops==0,"cancelled query published actions or closed manual resources");return;}
  if(test.equals("busy-reenter")||test.equals("host-reenter")||test.equals("load-reenter")||test.equals("timeout-reenter")){
   Host h=new Host(snapshot(0,1,task(1,"a",0,0)));
   h.manual=test.equals("busy-reenter");h.rejectStarts=test.equals("host-reenter");h.dropPlay=test.equals("timeout-reenter");
   if(test.equals("load-reenter"))h.failGames.add("a");h.start();h.advance(500000);
   check(h.keys.isEmpty()&&h.finished==1&&h.plays==1,"unresumed game consumed today's durable attempt: "+h.keys);
   if(test.equals("busy-reenter"))check(h.manual,"automatic cleanup closed the manual session");
   h.manual=false;h.rejectStarts=false;h.dropPlay=false;h.failGames.clear();h.start();h.advance(500000);
   check(h.plays==2&&h.finished==2&&h.keys.contains("game-attempt/12/2030-01-01/a"),"fresh runner could not play recovered game");return;
  }
  if(test.equals("resumed-once")){Host h=new Host(snapshot(0,1,task(1,"a",0,0)));h.progressOnRead=false;
   h.start();h.advance(500000);h.start();h.advance(500000);
   check(h.plays==1&&h.finished==2&&h.keys.contains("game-attempt/12/2030-01-01/a"),"resumed game was replayed by a fresh runner");return;}
  if(test.equals("attempt-store-failure")||test.equals("attempt-store-throws")){
   Host h=new Host(snapshot(0,2,task(1,"a",0,0),task(2,"b",0,0)));
   h.failAttemptRecord=test.equals("attempt-store-failure");h.throwAttemptRecord=test.equals("attempt-store-throws");h.start();
   check(h.plays==1&&h.live==1&&h.finished==0,"record failure must stop an already resumed owned game and wait for release");
   h.advance(500000);check(h.plays==1&&h.stops==1&&h.live==0&&h.finished==1&&h.claims==0&&h.reads==1,
    "record failure continued queue or left owned session suspended");return;
  }
  throw new AssertionError("unknown test "+test);
 }
}
'''


class GameRunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory(prefix="game-runner-")
        cls.addClassCleanup(cls.directory.cleanup)
        cls.work = Path(cls.directory.name)
        package = ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus"
        runner = package / "GameTaskRunner.java"
        if not runner.is_file():
            raise AssertionError("independent GameTaskRunner is missing")
        fixture = cls.work / "GameTaskCatalog.java"
        fixture.write_text(CATALOG, encoding="utf-8")
        harness = cls.work / "GameRunnerTest.java"
        harness.write_text(HARNESS, encoding="utf-8")
        files = [package / (name + ".java") for name in
                 ("TaskWire", "GlassSettings", "NativeTaskCatalog", "NativeTaskRunner", "ReservationTaskRunner", "GameStartResult", "GameTaskRunner")]
        result = subprocess.run([str(JDK / "bin" / ("javac" + EXE)), "-encoding", "UTF-8", "-d", str(cls.work),
                                 *map(str, files), str(fixture), str(harness)], capture_output=True, text=True)
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)

    def run_case(self, case):
        result = subprocess.run([str(JDK / "bin" / ("java" + EXE)), "-cp", str(self.work),
                                 "io.github.saycm.huyaplus.GameRunnerTest", case], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_disabled_mode_only_reads_and_publishes(self):
        self.run_case("audit")

    def test_server_progress_controls_unique_games_and_cumulative_reward(self):
        for case in ("dedupe", "target", "no-local-count", "failed-next", "already-target", "unknown-event",
                     "target-unclaimable", "target-received", "received-alias"):
            with self.subTest(case=case):
                self.run_case(case)

    def test_real_resume_poll_budget_and_final_refresh_after_release(self):
        for case in ("resumed", "poll-budget"):
            with self.subTest(case=case):
                self.run_case(case)

    def test_cancellation_invalidates_callbacks_and_only_closes_owned_play(self):
        for case in ("cancel", "switch", "day", "account", "off-on", "cancel-closing", "cancel-read", "cancel-before-claim"):
            with self.subTest(case=case):
                self.run_case(case)

    def test_query_errors_and_late_receipts_do_not_continue(self):
        for case in ("read-timeout", "malformed", "read-error", "mid-play-error"):
            with self.subTest(case=case):
                self.run_case(case)

    def test_reward_requires_fresh_received_and_unknown_result_is_never_retried(self):
        for case in ("claim-timeout", "claim-unconfirmed", "claim-reject", "late-claim"):
            with self.subTest(case=case):
                self.run_case(case)

    def test_only_real_resume_persists_attempt_across_fresh_runners(self):
        for case in ("busy-reenter", "host-reenter", "load-reenter", "timeout-reenter", "resumed-once"):
            with self.subTest(case=case):
                self.run_case(case)

    def test_failed_attempt_storage_releases_then_stops_the_queue(self):
        for case in ("attempt-store-failure", "attempt-store-throws"):
            with self.subTest(case=case):
                self.run_case(case)

    def test_global_startup_failure_stops_without_trying_every_game(self):
        for case in ("busy-stops", "host-stops", "global-SECONDARY_UNSUPPORTED", "global-FRAMES_UNAVAILABLE",
                     "global-DISPLAY_UNAVAILABLE", "global-LAUNCH_DENIED", "global-LIFECYCLE_UNAVAILABLE"):
            with self.subTest(case=case):
                self.run_case(case)


if __name__ == "__main__":
    unittest.main()
