"""Exercise actual click ordering and the bounded, page-scoped DOM selector."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(os.environ.get('HUYAPLUS_TEST_ROOT', Path(__file__).resolve().parents[1]))
SOURCE = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'


class FreeGiftClickTests(unittest.TestCase):
    def test_serial_clicks_and_cancellation(self):
        harness = r'''
package io.github.saycm.huyaplus;
import java.util.*;
public class FreeGiftClickTest {
 static void check(boolean ok,String message){if(!ok)throw new AssertionError(message);}
 static class Host implements FreeGiftClickRunner.Host {
  long now; boolean active=true,ready=true,confirmed=true; int checked,finished;
  List<Long> clicks=new ArrayList<>(); List<String> logs=new ArrayList<>();
  PriorityQueue<Timer> timers=new PriorityQueue<>(Comparator.comparingLong(t->t.at));
  static class Timer {long at;Runnable run;Timer(long at,Runnable run){this.at=at;this.run=run;}}
  public boolean active(){return active;}
  public void later(long delay,Runnable run){timers.add(new Timer(now+delay,run));}
  public void check(int stage,FreeGiftClickRunner.Reply reply){
   checked++;
   reply.complete(!ready?"wait":stage<clicks.size()&&confirmed?"done":"ready");
  }
  public void click(int stage,FreeGiftClickRunner.Reply reply){
   if(!ready){reply.complete("wait");return;}
   FreeGiftClickTest.check(stage==clicks.size(),"wrong stage");clicks.add(now);reply.complete("clicked");
   reply.complete("clicked"); // A repeated callback must not schedule another click.
  }
  public void log(String state,String detail){logs.add(state+":"+detail);}
  public void finished(){finished++;}
  void advance(long until){while(!timers.isEmpty()&&timers.peek().at<=until){Timer t=timers.poll();now=t.at;t.run.run();}now=until;}
 }
 public static void main(String[] args){
  Host h=new Host();FreeGiftClickRunner runner=new FreeGiftClickRunner(h);
  runner.start();runner.start();
  h.advance(14999);check(h.clicks.equals(Arrays.asList(0L)),"clicked early");
  h.advance(45000);
  check(h.clicks.equals(Arrays.asList(0L,15000L,30000L,45000L)),"four click spacing: "+h.clicks);
  check(h.finished==0,"four click requests must not imply four completed stages");
  h.advance(60000);check(h.finished==1,"completion must follow final progress confirmation");
  check(h.logs.stream().filter(s->s.startsWith("已完成:")).count()==4,"missing stage confirmations");
  h.advance(120000);check(h.clicks.size()==4,"fifth click");
  Host off=new Host();new FreeGiftClickRunner(off).start();off.active=false;off.advance(90000);
  check(off.clicks.size()==1&&off.finished==1,"disabled during wait");
  Host wait=new Host();wait.ready=false;new FreeGiftClickRunner(wait).start();wait.advance(90000);
  check(wait.clicks.isEmpty()&&wait.finished==1&&wait.checked<=31,"unavailable button must time out");
  Host cancel=new Host();FreeGiftClickRunner cancelled=new FreeGiftClickRunner(cancel);
  cancelled.start();cancelled.cancel();cancel.advance(90000);
  check(cancel.clicks.size()==1&&cancel.finished==1,"page exit must cancel timers");
  Host stalled=new Host();stalled.confirmed=false;new FreeGiftClickRunner(stalled).start();stalled.advance(90000);
  check(stalled.clicks.size()==1&&stalled.finished==1,"unconfirmed stage must not be clicked again or advanced");
 }
}'''
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            test = folder / 'FreeGiftClickTest.java'
            test.write_text(harness, encoding='utf-8')
            jdk = Path(os.environ['JAVA_HOME']) / 'bin'
            command = [str(jdk / 'javac.exe'), '-encoding', 'UTF-8', '-d', str(folder),
                       str(SOURCE / 'FreeGiftClickRunner.java'),
                       str(SOURCE / 'GlassSettings.java'), str(test)]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = subprocess.run([str(jdk / 'java.exe'), '-cp', str(folder),
                                     'io.github.saycm.huyaplus.FreeGiftClickTest'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which('node'), 'Node.js required')
    def test_scoped_dom_clicks(self):
        source = (SOURCE / 'FreeGiftClickScript.java').read_text(encoding='utf-8')
        fragment = source.split('String STEP =', 1)[1].split(';\n', 1)[0]
        script = ''.join(json.loads(part) for part in re.findall(r'"(?:[^"\\]|\\.)*"', fragment))
        harness = r'''
const assert=require('node:assert/strict');
const vm=require('node:vm');
let clicked=[];
const stage=(n,extra='')=>({textContent:`第${n}个 点击去看`,className:extra,
 getBoundingClientRect:()=>({width:80,height:90}),getAttribute:()=>null,
 closest(){return this},click(){clicked.push(n)}});
let nodes=[stage(1,'schedule__label--active'),stage(2),stage(3),stage(4)];
const watch=stage(99);watch.click=()=>clicked.push('watch');
const root={querySelectorAll:()=>nodes,querySelector:selector=>selector==='.watch-btn'?watch:null};
const context={location:{origin:'https://hd.huya.com',pathname:'/h5/welfare_center/free_gift_daily.html'},
 document:{visibilityState:'visible',querySelector:()=>root,querySelectorAll:()=>[]},
 getComputedStyle:()=>({display:'block',visibility:'visible',pointerEvents:'auto'})};
const run=n=>vm.runInNewContext('('+SCRIPT+')('+n+')',context);
assert.equal(vm.runInNewContext('('+SCRIPT+')(0,true)',context),'ready');
assert.deepEqual(clicked,[]);
assert.equal(run(0),'clicked');assert.deepEqual(clicked,['watch']);
assert.match(run(1),/^wait:/);assert.deepEqual(clicked,['watch']);
nodes[1].className='schedule__label--acquired';assert.equal(run(1),'done');
nodes[2].className='schedule__label--active';watch.disabled=true;
assert.equal(run(2),'wait');assert.deepEqual(clicked,['watch']);
watch.disabled=false;assert.equal(run(2),'clicked');assert.deepEqual(clicked,['watch','watch']);
context.document.visibilityState='hidden';assert.equal(run(3),'hidden');
context.document.visibilityState='visible';context.location.origin='https://example.com';
assert.equal(run(3),'leave');assert.deepEqual(clicked,['watch','watch']);
context.location.origin='https://hd.huya.com';nodes=[];assert.match(run(0),/^wait:/);
context.location.pathname='/h5/welfare_center/index.html';
context.document.querySelector=()=>null;
// The task center must not click a similarly named stage in another task.
context.document.querySelectorAll=()=>[{textContent:'玩游戏赚金币',parentElement:root}];
nodes=[stage(1),stage(2),stage(3),stage(4)];assert.match(run(0),/^wait:/);
assert.deepEqual(clicked,['watch','watch']);
'''
        result = subprocess.run(['node', '-e', 'const SCRIPT='+json.dumps(script)+';\n'+harness],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_foreground_page_does_not_run_the_background_sequence(self):
        source = (SOURCE / 'FreeGiftClickAutomation.java').read_text(encoding='utf-8')
        self.assertIn('FreeGiftBackgroundTask.offerPage', source)
        self.assertNotIn('new FreeGiftClickRunner', source)
        settings = (SOURCE / 'GlassSettings.java').read_text(encoding='utf-8')
        self.assertIn('&& !KEY_FREE_GIFT_CLICKS.equals(key)', settings)


if __name__ == '__main__':
    unittest.main()
