from pathlib import Path
import os,subprocess,tempfile,unittest
ROOT=Path(__file__).resolve().parents[1]
HARNESS=r"""
package io.github.saycm.huyaplus;
import java.util.*;
public class VideoRunnerTest implements VideoCoinTaskRunner.Host {
 long time,uid=12,lastRpc=-30000;boolean enabled=true,playing;int reads,starts,stops,awards,finished;String mode;
 Set<String> keys=new HashSet<>();List<String> logs=new ArrayList<>(),claimed=new ArrayList<>();Map<String,Integer> status=new LinkedHashMap<>();
 PriorityQueue<Job> jobs=new PriorityQueue<>(Comparator.comparingLong(j->j.t));
 static class Job{long t;Runnable r;Job(long t,Runnable r){this.t=t;this.r=r;}}
 static TaskWire.Struct s(Object...a){TaskWire.Struct s=new TaskWire.Struct();for(int i=0;i<a.length;i+=2)s.put((Integer)a[i],a[i+1]);return s;}
 static final String ACTION="https://m.huya.com?hyaction=immersepage&from_type=67";
 public boolean active(){return enabled&&uid==12;} public long uid(){return uid;} public long now(){return 4102444800000L+time;}
 public boolean validRoute(String a){return a.equals(ACTION);}public boolean claim(String k){return keys.add(k);}
 public void log(String state,String detail){logs.add(state+":"+detail);}public void finished(){finished++;}
 public void later(long ms,Runnable r){jobs.add(new Job(time+ms,r));}
 public void startVideo(String action,VideoCoinTaskRunner.StartReply reply){starts++;playing=true;
  if(mode.equals("start-timeout"))return;
  reply.complete(!mode.equals("start-fail"));reply.complete(true);
 }
 public void stopVideo(Runnable released){stops++;later(1000,()->{playing=false;released.run();if(mode.equals("duplicate-release"))released.run();if(mode.equals("late-release")&&stops==1)later(150500,released);});}
 TaskWire.Struct page(){
  if(playing&&!List.of("stalled","renew","renew-pacing","cancel-closing").contains(mode)) {
   for(String id:status.keySet())if(status.get(id)==0){status.put(id,1);break;}
  }
  if((mode.equals("renew")||mode.equals("renew-pacing"))&&starts>=3)for(String id:status.keySet())if(status.get(id)==0){status.put(id,1);break;}
  List<TaskWire.Struct> boxes=new ArrayList<>();
  for(String id:status.keySet())boxes.add(s(0,(mode.equals("changed-id")&&reads>1||mode.equals("changed-after-claim")&&awards>0)&&id.equals("second")?"new":id,
    1,List.of(s(0,id+"-r",1,17,2,126)),2,status.get(id)));
  if(mode.equals("reorder")&&reads>1)Collections.reverse(boxes);
  if(mode.equals("empty"))boxes.clear();
  if(mode.equals("late-invalid")&&reads>1)boxes.get(boxes.size()-1).put(2,3);
  if(mode.equals("blank-later"))boxes.get(boxes.size()-1).put(0,"");
  TaskWire.Struct c=s(0,boxes,1,2);
  TaskWire.Struct m=s(3,1,4,TaskWire.encode(c),5,0,6,mode.equals("route")?"invalid":ACTION);
  return s(1,List.of(s(0,14,1,TaskWire.encode(s(0,List.of(s(2,6,4,List.of(s(0,6,1,TaskWire.encode(s(0,m)))))))))));
 }
 public void send(String fn,TaskWire.Struct body,VideoCoinFirstClaim.Reply reply){
  check(time-lastRpc>=30000,"network pacing");lastRpc=time;
  if(fn.equals("getLiveBoxUserGrowthPage")){reads++;
   if(mode.equals("renew-pacing")&&(reads==2||reads==8)){later(reads==2?15000:19000,()->reply.complete(page(),0));return;}
   reply.complete(page(),0);if(mode.equals("duplicate-query"))reply.complete(page(),0);return;}
  check(fn.equals("receiveGoldCoinWatchVideoReward"),"unexpected rpc");check(!playing,"claim before release");
  String id=body.text(3);check(id.equals(body.text(4))&&body.number(1)==1&&!body.containsKey(2)&&status.get(id)==1,"wrong reward wire");
  awards++;claimed.add(id);
  if(mode.equals("timeout"))return;
  if(!mode.equals("unchanged"))status.put(id,2);
  TaskWire.Struct receipt=mode.equals("bad-receipt")?s(1,s(0,"126")):s(1,s(0,126));
  reply.complete(receipt,mode.equals("error")?-1:0);reply.complete(receipt,0);
 }
 void advance(long end){while(!jobs.isEmpty()&&jobs.peek().t<=end){Job j=jobs.poll();time=j.t;j.r.run();}time=end;}
 static void check(boolean b,String why){if(!b)throw new AssertionError(why);}
 public static void main(String[] args){VideoRunnerTest h=new VideoRunnerTest();h.mode=args[0];
  h.status.put("first",0);h.status.put("second",0);h.status.put("third",0);
  if(h.mode.equals("ready"))for(String id:h.status.keySet())h.status.put(id,1);
  if(h.mode.equals("received"))for(String id:h.status.keySet())h.status.put(id,2);
  if(h.mode.equals("skip-first"))h.status.put("first",2);
  if(h.mode.equals("later-ready"))h.status.put("third",1);
  if(h.mode.equals("unknown"))h.status.put("third",3);
  if(h.mode.equals("off"))h.enabled=false;
  if(h.mode.equals("duplicate-key"))h.keys.add("video-first/12/2100-01-01/first");
  VideoCoinTaskRunner runner=new VideoCoinTaskRunner(h,12,"2100-01-01");runner.start();runner.start();h.advance(0);
  if(h.mode.equals("cancel"))runner.cancel();
  if(h.mode.equals("cancel-closing")){h.advance(240000);runner.cancel();}
  if(h.mode.equals("toggle"))h.enabled=false;if(h.mode.equals("account"))h.uid=13;
  h.advance(h.mode.equals("stalled")?28801000:h.mode.equals("late-release")?480000:1200000);
  boolean success=List.of("success","ready","skip-first","later-ready","duplicate-release","late-release","duplicate-query","renew","renew-pacing").contains(h.mode);
  int expected=success?(h.mode.equals("skip-first")?2:3):List.of("error","bad-receipt","unchanged","timeout","changed-after-claim").contains(h.mode)?1:0;
  check(h.awards==expected,"award count "+h.mode+" "+h.claimed+" "+h.logs);
  check(h.finished==1,"finish once "+h.mode+" "+h.logs);check(!h.playing,"resource release");
  check(h.stops==h.starts,"release once");
  boolean all=h.logs.stream().anyMatch(x->x.startsWith("全部完成:"));
  check(all==(success||h.mode.equals("received")),"false completion "+h.logs);
  if(h.mode.equals("renew"))check(h.starts>=3,"did not renew multiple helpers");
  if(h.mode.equals("later-ready"))check(h.claimed.get(0).equals("third"),"did not prioritize ready later box");
  if(success)check(new HashSet<>(h.claimed).size()==h.claimed.size(),"duplicate mutation");
  if(h.mode.equals("stalled"))check(h.logs.stream().anyMatch(x->x.contains("八小时")),"missing hard deadline");
 }
}
"""
class VideoRunnerTest(unittest.TestCase):
 def test_all_boxes_flow_and_session_renewal(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);h=root/'VideoRunnerTest.java';h.write_text(HARNESS,encoding='utf8')
   src=ROOT/'tools/huya-compat-src/io/github/saycm/huyaplus';jdk=Path(os.environ['JAVA_HOME'])/'bin'
   r=subprocess.run([str(jdk/'javac.exe'),'-encoding','UTF-8','-d',tmp,*[str(src/(n+'.java')) for n in ['TaskWire','VideoCoinCatalog','VideoCoinFirstClaim','VideoCoinTaskRunner']],str(h)],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
   self.assertEqual(r.returncode,0,r.stderr)
   for case in ['success','ready','skip-first','later-ready','received','duplicate-release','late-release','duplicate-query','renew','renew-pacing','unknown','route','stalled','start-timeout','start-fail','cancel','cancel-closing','toggle','account','off','changed-id','changed-after-claim','reorder','empty','blank-later','late-invalid','duplicate-key','error','bad-receipt','unchanged','timeout']:
    with self.subTest(case=case):
     r=subprocess.run([str(jdk/'java.exe'),'-cp',tmp,'io.github.saycm.huyaplus.VideoRunnerTest',case],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
     self.assertEqual(r.returncode,0,r.stderr)
if __name__=='__main__':unittest.main()
