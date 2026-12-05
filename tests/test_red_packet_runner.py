"""Exercise real queue code with delayed replies, stale data, cancellation and cleanup."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
JDK = Path(os.environ['JAVA_HOME'])

HARNESS = r'''
package io.github.saycm.huyaplus;
import java.util.*;
public class RedPacketRunnerTest implements RedPacketRunner.Host {
 static TaskWire.Struct s(Object... v){TaskWire.Struct s=new TaskWire.Struct();
  for(int i=0;i<v.length;i+=2)s.put((Integer)v[i],v[i+1]);return s;}
 static TaskWire.Struct page(int count,int status,String key){
  TaskWire.Struct red=s(0,"红包",1,count,2,2,3,List.of(s(0,1,1,60L,2,status,3,0),s(0,2,1,80L,2,0,3,0)),4,key,5,1);
  return s(1,List.of(s(0,14,1,TaskWire.encode(s(0,List.of(s(2,6,4,List.of(s(0,4,1,TaskWire.encode(red))))))))));
 }
 static class Work {long at;Runnable run;Work(long a,Runnable r){at=a;run=r;}}
 long now;int plays,reads,finished;boolean enabled=true;String mode;
 List<Work> work=new ArrayList<>();List<String> logs=new ArrayList<>();
 NativeTaskRunner.ActionReply callback;long secondAt=-1,releaseAt=-1;
 public boolean active(){return enabled;}
 public void later(long delay,Runnable run){work.add(new Work(now+delay,run));}
 void advance(long ms){long end=now+ms;int guard=10000;
  while(guard-->0){Work next=null;for(Work w:work)if(w.at<=end&&(next==null||w.at<next.at))next=w;
   if(next==null){now=end;return;}work.remove(next);now=next.at;next.run.run();}
  throw new AssertionError("infinite scheduling");}
 public void read(NativeTaskRunner.Reply reply){reads++;
  if(mode.equals("query-timeout"))return;
  if(mode.equals("malformed")){reply.complete(s(),0);return;}
  if(mode.equals("query-error")){reply.complete(s(),-1);return;}
  boolean opened=plays>0&&!mode.equals("unchanged");
  int received=mode.equals("count-only")?1:opened?1:0;
  int status=mode.equals("count-only")?0:opened?1:0;
  String key=mode.equals("changed-batch")&&plays>0?"new":"batch";
  reply.complete(page(received,status,key),0);
 }
 public void claim(RedPacketCatalog.Snapshot snapshot,RedPacketCatalog.Packet packet,
  java.util.function.BooleanSupplier allowed,NativeTaskRunner.ActionReply reply){
  plays++;if(plays==2)secondAt=now;callback=reply;
  if(mode.equals("denied"))reply.complete(false,"rejected");
  else if(!mode.equals("ad-timeout")&&!mode.equals("cancel"))reply.complete(true,"real receipt");
 }
 public void log(String state,String detail){logs.add(state+":"+detail);}
 void check(boolean ok,String msg){if(!ok)throw new AssertionError(msg);}
 void run(){RedPacketRunner runner=new RedPacketRunner(this,mode.equals("interval")?30000:5000,()->finished++);
  runner.start();runner.start();check(plays<=1,"start called twice");
  if(mode.equals("cancel")){enabled=false;advance(1100);check(finished==1,"cancel must release and finish");
   callback.complete(true,"late");advance(20000);check(plays==1&&logs.stream().noneMatch(v->v.startsWith("成功")),"late reply after cancel");return;}
  if(mode.equals("query-timeout")){advance(20200);check(plays==0&&finished==1,"query timeout");return;}
  if(mode.equals("malformed")||mode.equals("query-error")){advance(200);check(plays==0&&finished==1,"bad directory must stop");return;}
  if(mode.equals("ad-timeout")){advance(180200);check(finished==1&&plays==1,"ad timeout must stop once");return;}
  if(mode.equals("denied")){advance(200);check(finished==1&&reads==1,"denial cannot verify success");return;}
  if(mode.equals("changed-batch")||mode.equals("unchanged")||mode.equals("count-only")){
   advance(20000);check(finished==1&&plays==1&&logs.stream().noneMatch(v->v.startsWith("成功")),"unconfirmed directory must not succeed");return;}
  advance(2000);check(logs.stream().anyMatch(v->v.startsWith("成功")),"server directory confirms receipt");
  check(plays==1,"no next reward before cooldown");
  long released=now;
  long interval=mode.equals("interval")?30000:10000;
  advance(interval-1);check(plays==1,"cooldown must start after confirmed receipt");
  advance(1);check(plays==2&&secondAt-released==interval,"second packet too early");
  runner.cancel();advance(100);check(finished==1,"completion exactly once");
 }
 public static void main(String[] args){RedPacketRunnerTest t=new RedPacketRunnerTest();t.mode=args[0];t.run();}
}
'''


class RedPacketRunnerTest(unittest.TestCase):
    def test_receipts_cancellation_timeouts_and_spacing(self):
        with tempfile.TemporaryDirectory(prefix='red-packet-runner-') as directory:
            work = Path(directory)
            harness = work / 'RedPacketRunnerTest.java'
            harness.write_text(HARNESS, encoding='utf-8')
            interfaces = work / 'NativeTaskRunner.java'
            interfaces.write_text('''package io.github.saycm.huyaplus;
final class NativeTaskRunner {
 interface Reply {void complete(TaskWire.Struct b,int code);}
 interface ActionReply {void complete(boolean accepted,String detail);}
}''', encoding='utf-8')
            source = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'
            result = subprocess.run([JDK / 'bin/javac.exe', '-encoding', 'UTF-8', '-d', work,
                                     harness, interfaces, *(source / name for name in
                                     ('TaskWire.java', 'RedPacketCatalog.java', 'RedPacketRunner.java'))],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            for case in ('success', 'interval', 'cancel', 'query-timeout', 'malformed', 'query-error',
                         'ad-timeout', 'denied', 'changed-batch', 'unchanged', 'count-only'):
                with self.subTest(case=case):
                    result = subprocess.run([JDK / 'bin/java.exe', '-cp', work,
                                             'io.github.saycm.huyaplus.RedPacketRunnerTest', case],
                                            capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)
