"""Runtime evidence must survive registration and never block a host callback."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_log_status import SOURCES, PACKAGE


class HookStatusPublicationTests(unittest.TestCase):
    def test_slow_provider_coalescing_retry_and_runtime_evidence(self):
        sources = {key: SOURCES[key] for key in ('android/os/Bundle.java', 'android/util/Log.java')}
        sources.update({
            'android/content/Context.java': '''package android.content;
public class Context {
 public Context getApplicationContext(){return this;}
 public ContentResolver getContentResolver(){return new ContentResolver();}
}''',
            'android/content/ContentResolver.java': '''package android.content;
import android.os.Bundle;import java.util.concurrent.*;
public class ContentResolver {
 public static final CountDownLatch entered=new CountDownLatch(1),release=new CountDownLatch(1);
 public static volatile Bundle latest;public static volatile boolean fail;public static volatile int calls;
 public Bundle call(Object uri,String method,String arg,Bundle data){
  calls++;entered.countDown();
  try{if(!release.await(3,TimeUnit.SECONDS))throw new AssertionError("provider gate timed out");}
  catch(InterruptedException e){throw new AssertionError(e);}
  if(fail)throw new IllegalStateException("private-token");latest=data;return new Bundle();
 }
}''',
            'io/github/saycm/huyaplus/TaskLogProvider.java': '''package io.github.saycm.huyaplus;
final class TaskLogProvider {static final Object URI=new Object();}''',
            'io/github/saycm/huyaplus/PublicationProbe.java': '''package io.github.saycm.huyaplus;
import android.content.*;import android.os.*;import java.util.*;import java.util.concurrent.*;
public class PublicationProbe {
 static void check(boolean value,String message){if(!value)throw new AssertionError(message);}
 static Bundle entry(){ArrayList<Bundle> rows=ContentResolver.latest.getParcelableArrayList("features");
  return rows.stream().filter(e->"sample".equals(e.getString("feature"))).findFirst().orElseThrow();}
 static void drain()throws Exception{CountDownLatch done=new CountDownLatch(1);BackgroundWork.execute(done::countDown);
  check(done.await(3,TimeUnit.SECONDS),"publication worker stalled");}
 public static void main(String[] args)throws Exception {
  HookStatus.record("sample","registered","one binding");
  HookStatus.start(new Context(),"com.duowan.kiwi");
  check(ContentResolver.entered.await(3,TimeUnit.SECONDS),"provider was not called");
  // The first IPC is blocked. Updates must return without waiting for it.
  HookStatus.hit("sample","Host.render");HookStatus.effect("sample","hidden");
  HookStatus.record("sample","partial","optional missing");
  ContentResolver.release.countDown();drain();drain();
  check("Host.render".equals(entry().getString("hit")),"registration erased actual hit");
  check("hidden".equals(entry().getString("effect")),"effect evidence lost during publication");
  check("partial".equals(entry().getString("state")),"stale snapshot overwrote latest state");
  ContentResolver.fail=true;HookStatus.runtimeFailure("sample","Host.render",new IllegalStateException("private-token"));
  drain();int failedCalls=ContentResolver.calls;drain();
  check(ContentResolver.calls==failedCalls,"provider outage caused an automatic retry loop");
  ContentResolver.fail=false;HookStatus.retryPending();drain();
  String error=entry().getString("error","");
  check(error.contains("IllegalStateException")&&!error.contains("private-token"),"runtime error missing or leaked payload");
  long deadline=System.nanoTime()+TimeUnit.SECONDS.toNanos(8);
  while(Thread.getAllStackTraces().keySet().stream().anyMatch(t->t.isAlive()&&t.getName().equals("HuyaPlus-publication"))
    &&System.nanoTime()<deadline)Thread.sleep(20);
  check(Thread.getAllStackTraces().keySet().stream().noneMatch(t->t.isAlive()&&t.getName().equals("HuyaPlus-publication")),"idle worker did not exit");
  drain();
 }
}''',
        })
        with tempfile.TemporaryDirectory(prefix='hook-publication-') as directory:
            folder = Path(directory)
            files = []
            for name, source in sources.items():
                path = folder / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(source, encoding='utf-8')
                files.append(str(path))
            files += [str(PACKAGE / (name + '.java')) for name in ('HookStatus', 'BackgroundWork')]
            java = Path(os.environ['JAVA_HOME']) / 'bin'
            result = subprocess.run([str(java / 'javac.exe'), '-encoding', 'UTF-8', '-d', str(folder), *files],
                                    capture_output=True, text=True)
            self.assertEqual(0, result.returncode, result.stderr)
            result = subprocess.run([str(java / 'java.exe'), '-cp', str(folder),
                                     'io.github.saycm.huyaplus.PublicationProbe'], capture_output=True, text=True, timeout=20)
            self.assertEqual(0, result.returncode, result.stderr)
