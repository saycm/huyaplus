from pathlib import Path
import os,subprocess,tempfile,unittest
ROOT=Path(__file__).resolve().parents[1]
HARNESS=r'''
package io.github.saycm.huyaplus;
import java.util.*;
public class VideoClaimTest implements VideoCoinFirstClaim.Host {
 long time,offset,uid=12;boolean enabled=true;int queries,claims,done;String mode;Set<String> keys=new HashSet<>();List<String> logs=new ArrayList<>();
 PriorityQueue<Job> jobs=new PriorityQueue<>(Comparator.comparingLong(j->j.at));
 static class Job{long at;Runnable r;Job(long t,Runnable a){at=t;r=a;}}
 static TaskWire.Struct s(Object... a){TaskWire.Struct s=new TaskWire.Struct();for(int i=0;i<a.length;i+=2)s.put((Integer)a[i],a[i+1]);return s;}
 public boolean enabled(){return enabled;} public long uid(){return uid;}
 public long now(){return 4102444800000L+time+offset;}
 public boolean claim(String key){return keys.add(key);}
 public void later(long ms,Runnable r){jobs.add(new Job(time+ms,r));}
 public void log(String state,String detail){logs.add(state+":"+detail);}
 public void finished(){done++;}
 public boolean validPage(VideoCoinCatalog.Snapshot value){return !mode.equals("page-changed");}
 static final String ACTION="https://m.huya.com?hyaction=immersepage&from_type=67";
 TaskWire.Struct page(){
  int status=queries>1?2:1;if(mode.equals("not-ready"))status=0;if(mode.equals("received"))status=2;
  if(mode.equals("unchanged"))status=1;if(mode.equals("unknown-status"))status=3;
  String id=mode.equals("changed-id")?"other":"first";
  TaskWire.Struct round=s(0,"round",1,17,2,126);
  TaskWire.Struct box=s(0,id,1,List.of(round),2,status);
  TaskWire.Struct content=s(0,List.of(box,s(0,"second",1,List.of(s(0,"r2",1,17,2,10)),2,queries>1?2:1)),1,2);
  TaskWire.Struct module=s(3,1,4,TaskWire.encode(content),5,mode.equals("auto")?1:0,6,mode.equals("route")?"invalid":ACTION);
  return s(1,List.of(s(0,14,1,TaskWire.encode(s(0,List.of(s(2,6,4,List.of(s(0,6,1,TaskWire.encode(s(0,module)))))))))));
 }
 public void send(String function,TaskWire.Struct request,VideoCoinFirstClaim.Reply reply){
  if(function.equals("getLiveBoxUserGrowthPage")){queries++;reply.complete(page(),0);reply.complete(page(),0);return;}
  check(function.equals("receiveGoldCoinWatchVideoReward"),"endpoint");
  check(time>=30000,"pacing");check(request.number(1)==1&&!request.containsKey(2)&&request.text(3).equals(mode.equals("second-target")?"second":"first")&&request.text(4).equals(request.text(3)),"wire fields");claims++;
  if(mode.equals("timeout"))return;
  if(mode.equals("account-inflight"))uid=13;
  TaskWire.Struct body=mode.equals("bad-receipt")?s(1,s(0,"126")):s(0,"",1,s(0,126));
  reply.complete(body,mode.equals("error")?-1:0);reply.complete(body,0);
 }
 void advance(long to){while(!jobs.isEmpty()&&jobs.peek().at<=to){Job j=jobs.poll();time=j.at;j.r.run();}time=to;}
 static void check(boolean ok,String why){if(!ok)throw new AssertionError(why);}
 public static void main(String[] args){VideoClaimTest h=new VideoClaimTest();h.mode=args[0];
  if(h.mode.equals("duplicate-key"))h.keys.add("video-first/12/2100-01-01/first");
  VideoCoinFirstClaim r=new VideoCoinFirstClaim(h,12,"2100-01-01",h.mode.equals("second-target")?"second":"first",ACTION);r.start();r.start();
  if(h.mode.equals("off"))h.enabled=false;if(h.mode.equals("account"))h.uid=13;
  if(h.mode.equals("day"))h.offset=86400000;
  h.advance(h.mode.equals("day")?86500000:200000);
  boolean noClaim=List.of("not-ready","received","unknown-status","auto","changed-id","route","duplicate-key","off","account","day","page-changed").contains(h.mode);
  check(h.claims==(noClaim?0:1),"mutation count "+h.mode+" "+h.logs);
  check(h.done==1,"completion once "+h.logs);
  boolean success=h.logs.stream().anyMatch(x->x.startsWith("已复核:"));
  check(success==List.of("success","second-target").contains(h.mode),"false confirmation "+h.logs);
  check(r.confirmed()==List.of("success","second-target","received").contains(h.mode),"confirmed flag mismatch");
  if(List.of("success","second-target").contains(h.mode))check(h.queries==2&&h.logs.stream().anyMatch(x->x.contains("126")),"receipt and requery");
 }
}
'''
class TestVideoClaim(unittest.TestCase):
 def test_first_box_is_bounded_and_receipt_driven(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp);h=p/'VideoClaimTest.java';h.write_text(HARNESS,encoding='utf8')
   src=ROOT/'tools/huya-compat-src/io/github/saycm/huyaplus'
   jdk=Path(os.environ['JAVA_HOME'])/'bin'
   result=subprocess.run([str(jdk/'javac.exe'),'-encoding','UTF-8','-d',tmp,*[str(src/(n+'.java')) for n in ['TaskWire','VideoCoinCatalog','VideoCoinFirstClaim']],str(h)],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
   self.assertEqual(result.returncode,0,result.stderr)
   for case in ['success','second-target','page-changed','not-ready','received','unknown-status','auto','changed-id','route','duplicate-key','off','account','day','timeout','error','bad-receipt','unchanged','account-inflight']:
    with self.subTest(case=case):
     r=subprocess.run([str(jdk/'java.exe'),'-cp',tmp,'io.github.saycm.huyaplus.VideoClaimTest',case],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
     self.assertEqual(r.returncode,0,r.stderr)
if __name__=='__main__':unittest.main()
