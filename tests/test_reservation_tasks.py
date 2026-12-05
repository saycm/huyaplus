"""Exercise reservation protocols and cancellation with a deterministic Java host."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
JDK = Path(os.environ['JAVA_HOME'])
EXE = '.exe' if os.name == 'nt' else ''

HARNESS = r'''
package io.github.saycm.huyaplus;
import java.util.*;
public class ReservationTasksTest {
 static final long BASE=1796227200000L; // 2026-12-03 00:00 Asia/Shanghai
 static final String DAY="2026-12-03";
 static TaskWire.Struct s(Object... f){TaskWire.Struct r=new TaskWire.Struct();
  for(int i=0;i<f.length;i+=2)r.put((Integer)f[i],f[i+1]);return r;}
 static void check(boolean b,String why){if(!b)throw new AssertionError(why);}
 static Map<String,String> map(){return new LinkedHashMap<>();}
 static TaskWire.Struct legacy(int status,int days,int round,int max){
  Map<Integer,List<TaskWire.Struct>> awards=new LinkedHashMap<>();
  awards.put(round,Arrays.asList(s(0,1,1,1289,2,"100",3,"",4,round,5,8,
   6,map(),7,0,8,1,9,"",10,"",11,"",12,"")));
  return s(0,200,1,"",2,awards,3,status,4,days,5,round,6,max,7,days,8,BASE/1000);
 }
 static class Host implements NativeTaskRunner.Host {
  long time=BASE,uid=12,lastClaim=-1;boolean enabled=true,taskOn=true;
  String scenario;int done,award,handle,sign,oldReads,newReads;
  int reserve=0,prize=0,round=3,oldStatus=0;long center=9389;
  final Set<String> claims=new HashSet<>();final List<String> logs=new ArrayList<>();
  final List<String> functions=new ArrayList<>(),reqIds=new ArrayList<>();
  final List<Long> times=new ArrayList<>();
  final PriorityQueue<Timer> timers=new PriorityQueue<>(Comparator.comparingLong(t->t.at));
  static class Timer {long at;Runnable run;Timer(long a,Runnable r){at=a;run=r;}}
  Host(String which){scenario=which;
   if(which.startsWith("award"))prize=1;
   if(which.equals("reserved"))reserve=1;
   if(which.equals("unknown-prize"))prize=3;
   if(which.equals("prize2")||which.equals("reserved-prize2"))prize=2;
   if(which.equals("reserved-prize2"))reserve=1;
   if(which.equals("unknown-reserve"))reserve=2;
   if(which.equals("bad-center"))center=0;
   if(which.equals("legacy-wait"))oldStatus=1;
   if(which.equals("legacy-status2"))oldStatus=2;
   if(which.equals("legacy-final"))round=7;
  }
  public boolean enabled(){return enabled;}
  public long uid(){return uid;}
  public long now(){return time;}
  public boolean claim(String key){lastClaim=time;return claims.add(key);}
  public boolean taskEnabled(NativeTaskCatalog.Task t){return taskOn;}
  public void publish(List<NativeTaskCatalog.Task> tasks){}
  public void perform(NativeTaskCatalog.Task t,NativeTaskRunner.ActionReply r){throw new AssertionError("native action");}
  public void log(String title,String state,String detail){logs.add(state+":"+detail);}
  public void later(long ms,Runnable r){timers.add(new Timer(time+ms,r));}
  public void send(String servant,String f,TaskWire.Struct req,NativeTaskRunner.Reply reply){
   functions.add(f);times.add(time);
   check(!req.containsKey(0),"identity belongs to authenticated client");
   TaskWire.Struct result;int code=0;
   if(f.equals("getUserContinueSignAwards")){
    check(servant.equals("webActUI")&&req.number(1)==1289,"legacy ID/module");oldReads++;
    result=scenario.startsWith("legacy")?legacy(oldStatus,2,round,7):legacy(0,0,1,7);
    if(scenario.equals("legacy-completed"))result=legacy(1,7,7,7);
    if(scenario.equals("legacy-interrupted"))result=legacy(0,2,1,7);
    if(scenario.equals("old-empty"))result=s();
    if(scenario.equals("old-wrong-type"))result.put(3,"0");
    if(scenario.equals("old-bad-code"))code=4;
    if(scenario.equals("fresh-defaults")||scenario.equals("new-defaults"))result=s(0,200,8,BASE/1000);
    if(scenario.equals("legacy-sparse")){
     Map<Integer,List<TaskWire.Struct>> sparse=new LinkedHashMap<>();
     sparse.put(round,Arrays.asList(s(2,"100",5,8,8,1)));
     result=s(0,200,2,sparse,4,2,5,round,6,7,8,BASE/1000);
     if(oldStatus!=0)result.put(3,oldStatus);
    }
    if(scenario.equals("old-sensitive"))result=s(0,503,1,"SECRET_MESSAGE_TOKEN",3,"SECRET_STATUS_TOKEN");
   }else if(f.equals("getGoldCoinReserveStatus")){
    check(servant.equals("wupui"),"new module");newReads++;checkReqId(req);
    result=s(0,reserve,1,prize,2,round,3,100L,4,200L,5,center,6,"");
    if((scenario.equals("award-center-changed")&&award>0)
      ||(scenario.equals("reserve-center-changed")&&handle>0))result.put(5,center+1);
    if(scenario.equals("new-empty"))result=s();
    if(scenario.equals("new-wrong-type"))result.put(2,"3");
    if(scenario.equals("new-float"))result.put(2,3.0);
    if(scenario.equals("negative-day"))result.put(2,-1);
    if(scenario.equals("negative-prize"))result.put(3,-1L);
    if(scenario.equals("new-bad-code"))code=4;
    if(scenario.equals("fresh-defaults")||scenario.equals("new-defaults")){
     result=s(5,center);if(reserve!=0)result.put(0,reserve);
    }
    if(scenario.equals("new-sensitive"))result=s(0,"SECRET_STATUS_TOKEN",5,center,6,"SECRET_SERVER_CONTEXT");
    if(scenario.equals("new-bad-string"))result.put(6,7);
   }else if(f.equals("signIn")){
    check(servant.equals("webActUI")&&req.number(1)==1289&&req.get(2).equals(""),"old sign schema");sign++;
    if(!scenario.equals("legacy-unchanged"))oldStatus=1;
    result=s(0,200,1,"",2,Arrays.asList(s(0,1,1,1289,2,"100",3,"",4,round,5,8,
     6,map(),7,0,8,1,9,"",10,"",11,"",12,"")),3,1);
    if(scenario.equals("legacy-sparse"))result=s(0,200,2,Arrays.asList(s(2,"100",8,1)));
   }else if(f.equals("awardGoldCoinReservePrize")){
    check(servant.equals("wupui"),"award module");checkReqId(req);award++;
    if(!scenario.equals("award-unchanged")&&!scenario.equals("award-timeout"))prize=0;
    if(scenario.equals("award-unknown-post"))prize=3;
    if(scenario.equals("award-prize2")||scenario.equals("award-prize2-reserved"))prize=2;
    if(scenario.equals("award-prize2-reserved"))reserve=1;
    result=s(0,"",1,map());
    if(scenario.equals("award-empty-receipt"))result=s();
   }else if(f.equals("handleGoldCoinReserve")){
    check(servant.equals("wupui"),"reserve module");checkReqId(req);handle++;
    check(req.get(2) instanceof Map&&((Map<?,?>)req.get(2)).isEmpty(),"empty typed sdk map missing");
    if(!scenario.equals("reserve-unchanged")&&!scenario.equals("reserve-timeout"))reserve=1;
    result=s(0,"",1,200L,2,s());
    if(scenario.equals("reserve-empty-receipt"))result=s();
    if(scenario.equals("new-defaults"))result=s();
   }else throw new AssertionError("unexpected endpoint "+f);
   boolean mutation=f.equals("signIn")||f.equals("handleGoldCoinReserve")||f.equals("awardGoldCoinReservePrize");
   if(mutation)check(lastClaim==time,"dedupe must be recorded immediately before dispatch");
   if(mutation&&scenario.endsWith("timeout"))return;
   if(mutation&&scenario.equals("reserve-denied"))code=8;
   if(mutation&&scenario.equals("reserve-throw"))throw new IllegalStateException("send failed");
   if(scenario.equals("query-timeout"))return;
   final TaskWire.Struct body=TaskWire.decode(TaskWire.encode(result));final int responseCode=code;
   if(scenario.equals("new-float")&&f.equals("getGoldCoinReserveStatus"))
    body.put(2,TaskWire.decode(new byte[]{0x24,0x40,0x40,0,0}).get(2));
   if(scenario.endsWith("inflight")){
    later(1000,()->{if(scenario.equals("account-inflight"))uid=99;
     if(scenario.equals("cancel-inflight"))enabled=false;
     if(scenario.equals("task-inflight"))taskOn=false;
     if(scenario.equals("day-inflight"))time+=86400000L;
     reply.complete(body,responseCode);});
   }else{reply.complete(body,responseCode);if(scenario.equals("award-duplicate"))reply.complete(body,responseCode);}
  }
  void checkReqId(TaskWire.Struct req){String id=req.text(1);
   check(id.endsWith("_reserve_claim_coins"),"request ID suffix");
   UUID.fromString(id.substring(0,id.length()-"_reserve_claim_coins".length()));
   check(!reqIds.contains(id),"request ID reused");reqIds.add(id);}
  void advance(long delta){long until=time+delta;while(!timers.isEmpty()&&timers.peek().at<=until){
   Timer t=timers.poll();time=Math.max(time,t.at);t.run.run();}time=Math.max(time,until);}
  void start(){new ReservationTaskRunner(this,30000,task(),12,DAY,()->done++).start();}
 }
 static NativeTaskCatalog.Task task(){return new NativeTaskCatalog.Task(1243467,"预约明日金币","gold",1,0,0,0,map(),"",61,"","");}
 public static void main(String[] a){
  String test=a[0];Host h=new Host(test);
  if(test.equals("disabled"))h.enabled=false;
  if(test.equals("task-disabled"))h.taskOn=false;
  if(test.equals("wrong-day"))h.time+=86400000L;
  ReservationTaskRunner runner=new ReservationTaskRunner(h,30000,task(),12,DAY,()->h.done++);
  runner.start();runner.start();
  if(test.equals("cancel-wait"))h.enabled=false;
  if(test.equals("account-wait"))h.uid=13;
  if(test.equals("task-wait"))h.taskOn=false;
  if(test.equals("day-wait"))h.time+=86400000L;
  h.advance(300000);
  check(h.done==1,"completion not exactly once");
  for(int i=1;i<h.times.size();i++)check(h.times.get(i)-h.times.get(i-1)>=30000,"request pacing");
  check(h.award<=1&&h.handle<=1&&h.sign<=1,"mutation loop");
  int expectedSign=Arrays.asList("legacy","legacy-status2","legacy-final","legacy-unchanged","legacy-sparse").contains(test)?1:0;
  int expectedAward=test.startsWith("award")?1:0;
  int expectedHandle=Arrays.asList("reserve","reserve-timeout","reserve-unchanged","reserve-empty-receipt",
    "reserve-denied","reserve-throw","award","award-duplicate","award-empty-receipt",
    "legacy-final","legacy-completed","legacy-interrupted","fresh-defaults","new-defaults","reserve-center-changed",
    "prize2","award-prize2").contains(test)?1:0;
  check(h.sign==expectedSign,"old mutation "+h.sign+" expected "+expectedSign);
  check(h.award==expectedAward,"award mutation "+h.award+" expected "+expectedAward);
  check(h.handle==expectedHandle,"handle mutation "+h.handle+" expected "+expectedHandle);
  if(test.equals("reserved")||test.equals("reserved-prize2")||test.equals("legacy-wait"))
   check(h.logs.stream().anyMatch(x->x.startsWith("等待:")),"wait not logged");
  if(test.equals("award")||test.equals("award-duplicate")||test.equals("award-prize2")){
   check(h.newReads==3,"award->fresh status->reserve->fresh status required");
   check(h.logs.stream().anyMatch(x->x.contains("不再可领取")),"award status must describe evidence");
   check(h.logs.stream().noneMatch(x->x.startsWith("成功:")||x.contains("已到账")),"fabricated coin credit");
  }
  if(test.equals("prize2")||test.equals("award-prize2")){
   check(h.logs.stream().anyMatch(x->x.startsWith("已复核:")&&x.contains("预约已提交")),"prize2 reservation must be rechecked");
   check(h.prize==2&&h.reserve==1,"reservation must preserve the observed nonclaimable prize2 state");
   int award=h.award,handle=h.handle;
   h.start();h.advance(300000);
   check(h.done==2&&h.award==award&&h.handle==handle,"prize2 must not repeat award or reservation");
  }
  if(test.equals("award-prize2-reserved")){
   check(h.newReads==2,"already reserved post-award state needs no extra mutation");
   check(h.logs.stream().anyMatch(x->x.startsWith("已复核:")&&x.contains("不再可领取")),"prize2 must confirm no longer claimable");
   check(h.logs.stream().noneMatch(x->x.startsWith("成功:")||x.contains("已到账")),"prize2 is not proof of coin credit");
  }
  if(test.equals("reserve")||test.equals("reserve-empty-receipt"))check(h.newReads==2,"reserve must requery");
  if(test.equals("legacy-final"))check(h.oldReads==2&&h.newReads==2,"old-to-new transition must requery");
  if(test.equals("legacy-sparse"))check(h.oldReads==2,"sparse old awards must allow normal sign-in and requery");
  if(test.equals("old-sensitive")||test.equals("new-sensitive")){
   check(h.logs.stream().anyMatch(x->x.contains("rpcCode=0")&&x.contains("keys=")),"validation lacks safe RPC/field diagnostics");
   check(h.logs.stream().noneMatch(x->x.contains("SECRET_")),"raw response data leaked in logs");
  }
  if(test.equals("award-center-changed")||test.equals("reserve-center-changed")){
   check(h.logs.stream().anyMatch(x->x.contains("未确认")),"changed center must remain unconfirmed");
   check(h.logs.stream().noneMatch(x->x.startsWith("已复核:")),"changed center confirmed unrelated operation");
  }
  if(test.equals("legacy-unchanged")||test.equals("award-unchanged")||test.equals("reserve-unchanged"))
   check(h.logs.stream().anyMatch(x->x.contains("未确认")),"unchanged state reported success");
  if(test.equals("award-timeout")||test.equals("reserve-timeout")||test.endsWith("unchanged")){
   int old=h.sign,award=h.award,handle=h.handle;
   if(!test.equals("legacy-unchanged"))h.scenario=test.startsWith("award")?"award":"reserve";
   h.start();h.advance(300000);
   check(h.sign==old&&h.award==award&&h.handle==handle,"uncertain write repeated in new run");
   check(h.done==2,"second run completion");
  }
 }
}
'''


class ReservationTasksTests(unittest.TestCase):
    def test_protocols_pacing_validation_and_cancellation(self):
        source = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'
        self.assertTrue((source / 'ReservationTaskRunner.java').exists(),
                        'The protocol-driven reservation runner has not been implemented')
        with tempfile.TemporaryDirectory(dir=ROOT / 'build/test-tmp') as directory:
            folder = Path(directory)
            harness = folder / 'ReservationTasksTest.java'
            harness.write_text(HARNESS, encoding='utf-8')
            sources = ['TaskWire', 'GlassSettings', 'NativeTaskCatalog', 'NativeTaskRunner',
                       'ReservationTaskRunner']
            compiled = subprocess.run(
                [str(JDK / 'bin' / ('javac' + EXE)), '-encoding', 'UTF-8', '-d', str(folder),
                 *(str(source / (name + '.java')) for name in sources), str(harness)],
                capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
            cases = ['reserve', 'reserved', 'award', 'award-duplicate', 'award-unchanged',
                     'award-unknown-post', 'award-empty-receipt', 'award-timeout',
                     'reserve-timeout', 'reserve-unchanged', 'reserve-empty-receipt',
                     'reserve-denied', 'reserve-throw', 'query-timeout',
                     'legacy', 'legacy-status2', 'legacy-final', 'legacy-wait',
                     'legacy-unchanged', 'legacy-completed', 'legacy-interrupted',
                     'old-empty', 'old-wrong-type', 'old-bad-code', 'new-empty',
                     'new-wrong-type', 'new-float', 'new-bad-code', 'bad-center',
                     'negative-day', 'negative-prize', 'unknown-prize', 'unknown-reserve',
                     'disabled', 'task-disabled', 'wrong-day', 'cancel-wait', 'account-wait',
                     'task-wait', 'day-wait', 'account-inflight', 'cancel-inflight',
                     'task-inflight', 'day-inflight', 'fresh-defaults', 'new-defaults',
                     'legacy-sparse', 'old-sensitive', 'new-sensitive', 'new-bad-string',
                     'award-center-changed', 'reserve-center-changed',
                     'prize2', 'reserved-prize2', 'award-prize2', 'award-prize2-reserved']
            for case in cases:
                with self.subTest(case=case):
                    result = subprocess.run(
                        [str(JDK / 'bin' / ('java' + EXE)), '-cp', str(folder),
                         'io.github.saycm.huyaplus.ReservationTasksTest', case],
                        capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
