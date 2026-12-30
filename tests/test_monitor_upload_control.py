"""Run monitor hook installation through the verified 13.6.3/13.6.11 interfaces.

13.5.85 APK SHA-256: bc22cda85740b2807cfde8557809a6d522960fe516a56bf787f437ccc3672d2a.
13.6.1 APK SHA-256: b7bab3ec9ad0e7618213698172ab55fa202d98afb2ec8f3d13aab2ab9fad2925.
13.6.3 APK SHA-256: bcf8e8bcfd72f1c4572595efd7e0766208211a2f9cc2b9964ed2e7589f60b45c.
13.6.11 APK SHA-256: 313c2304a7643804fc1e29902de5f3d404e25e3a3fafc971da21bef476f71b8b.
The renamed interfaces were checked with REA class metadata and raw DEX
declarations; fixtures intentionally provide no 13.5.81 obfuscated aliases.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus/MonitorUploadControl.java'
FIXTURES = {
    'io/github/libxposed/api/XposedModule.java': '''package io.github.libxposed.api;
public class XposedModule {
 public interface Chain {Object proceed() throws Throwable;}
 public interface Hooker {Object intercept(Chain chain) throws Throwable;}
 public interface HookBuilder {void intercept(Hooker hook);}
}
''',
    'android/content/Context.java': 'package android.content; public class Context {}',
    'com/duowan/monitor/jce/MetricDetail.java':
        'package com.duowan.monitor.jce; public class MetricDetail {}',
    'com/duowan/monitor/mode/MonitorReportResult.java':
        'package com.duowan.monitor.mode; public class MonitorReportResult {}',
    'com/duowan/monitor/core/WupWriter.java': '''package com.duowan.monitor.core;
public class WupWriter {
 public void a(com.duowan.monitor.jce.MetricDetail metric){}
 public void reportResult(com.duowan.monitor.mode.MonitorReportResult result){}
 public static class a {public void run(){}}
}
''',
    'ryxq/jp7.java': '''package ryxq;
public class jp7 {public static class b {public void run(){}}}
''',
    'ryxq/xr7.java': '''package ryxq;
public class xr7 {public static class b {public void run(){}}}
''',
    'ryxq/ur7.java': '''package ryxq;
public class ur7 {public static class b {public void run(){}}}
''',
    'ryxq/eja.java': '''package ryxq;
public class eja {public static void reportAdConfigReceived(String name,boolean received){}}
''',
    'ryxq/wla.java': '''package ryxq;
public class wla {public static void reportAdConfigReceived(String name,boolean received){}}
''',
    'ryxq/tla.java': '''package ryxq;
public class tla {public static void reportAdConfigReceived(String name,boolean received){}}
''',
    'ryxq/kc.java': '''package ryxq;
public class kc {public static void anchorOrderArrive(String a,String b,long c,long d,
 String e,String f,String g,long h,boolean i){}}
''',
    'ryxq/kjb.java': '''package ryxq;
public class kjb {public void M(java.util.List<?> events,boolean directly){}}
''',
    'ryxq/gmb.java': '''package ryxq;
public class gmb {public void M(java.util.List<?> events,boolean directly){}}
''',
    'ryxq/hjb.java': 'package ryxq; public class hjb {}',
    'ryxq/amb.java': 'package ryxq; public class amb {}',
    'ryxq/dmb.java': '''package ryxq;
public class dmb {public void M(java.util.List<?> events,boolean directly){}}
''',
    'com/huya/statistics/core/StatisticsContent.java':
        'package com.huya.statistics.core; public class StatisticsContent {}',
    'com/huya/statistics/core/TaskManager.java': '''package com.huya.statistics.core;
public class TaskManager {
 public void addTask(StatisticsContent event){}
 public void addTaskWithDirectly(StatisticsContent event){}
 public void reportImmediately(){}
 public static class a {public void run(){}}
 public static class e {public void run(){}}
}
''',
    'com/huya/statistics/core/StatisticsReportResultHelper.java': '''package com.huya.statistics.core;
public class StatisticsReportResultHelper {
 public static void reportCache(android.content.Context context,ryxq.hjb options){}
 public static void reportCache(android.content.Context context,ryxq.dmb options){}
 public static void reportCache(android.content.Context context,ryxq.amb options){}
}
''',
    'com/tencent/ams/monitor/metric/AdMetricService.java': '''package com.tencent.ams.monitor.metric;
public class AdMetricService {private void sendOnNetworkThread(java.util.Collection<?> metrics){}}
''',
    'com/duowan/ark/util/ref/data/RefInfo.java':
        'package com.duowan.ark.util.ref.data; public class RefInfo {}',
    'com/google/gson/JsonObject.java':
        'package com.google.gson; public class JsonObject {}',
    'com/duowan/newreport/NewReportModule.java': '''package com.duowan.newreport;
import com.duowan.ark.util.ref.data.RefInfo;
import java.util.Map;
public class NewReportModule {
 public void event(String event){}
 public void eventWithRef(String event,RefInfo ref){}
 public void eventWithRef(String event,RefInfo ref,Map<?,?> props){}
 public void eventWithRef(String event,RefInfo ref,Map<?,?> props,Map<?,?> options){}
 public void eventWithRef(String event,RefInfo ref,com.google.gson.JsonObject props){}
 public void onCreate(){}
}
''',
    'io/github/saycm/huyaplus/MonitorUploadControlTest.java': '''package io.github.saycm.huyaplus;
import io.github.libxposed.api.XposedModule;
import java.lang.reflect.*;
import java.util.*;
public class MonitorUploadControlTest {
 static final Map<Executable,XposedModule.Hooker> hooks=new LinkedHashMap<>();
 static XposedModule.HookBuilder hook(Executable method){
  return interceptor->{if(hooks.put(method,interceptor)!=null)throw new AssertionError("duplicate hook");};
 }
 static void check(boolean value,String message){if(!value)throw new AssertionError(message);}
 public static void main(String[] args)throws Throwable {
  ClassLoader loader=MonitorUploadControlTest.class.getClassLoader();
  if(args[0].equals("disabled")){
   MonitorUploadControl.install(method->{throw new AssertionError("disabled hook registration");},
    new ClassLoader(loader){public Class<?> loadClass(String name){
     throw new AssertionError("disabled class lookup: "+name);
    }},false);
  }else if(args[0].equals("missing-new-report")){
   try{
    MonitorUploadControl.install(MonitorUploadControlTest::hook,new ClassLoader(loader){
     public Class<?> loadClass(String name)throws ClassNotFoundException {
      if(name.equals("com.duowan.newreport.NewReportModule"))return String.class;
      return super.loadClass(name);
     }
    },true);
    throw new AssertionError("new report interface mismatch was accepted");
   }catch(IllegalStateException expected){
    check(expected.getCause() instanceof NoSuchMethodException,"new report mismatch cause was lost");
    check(hooks.isEmpty(),"partial installation after new report interface mismatch");
   }
  }else if(args[0].startsWith("missing-")){
   String profile=args[0].substring("missing-".length());
   boolean modern=profile.equals("13.6.22");
   String missing=modern?"ryxq.nja":profile.equals("legacy")?"ryxq.eja":profile.equals("latest")?"ryxq.wla":"ryxq.tla";
   try{
    MonitorUploadControl.install(MonitorUploadControlTest::hook,new ClassLoader(loader){
     public Class<?> loadClass(String name)throws ClassNotFoundException {
      if(!modern&&name.equals("ryxq.nja"))throw new ClassNotFoundException(name);
      if(modern&&(name.equals("ryxq.eja")||name.equals("ryxq.wla")||name.equals("ryxq.tla")))return String.class;
      if(profile.equals("latest")&&name.equals("ryxq.eja"))return String.class;
      if(profile.equals("latest")&&name.equals("ryxq.tla"))
       throw new ClassNotFoundException(name);
      if(profile.equals("newest")&&(name.equals("ryxq.eja")||name.equals("ryxq.wla")))
       return String.class;
      if(name.equals(missing)||profile.equals("legacy")
       &&(name.equals("ryxq.wla")||name.equals("ryxq.tla")))
       throw new ClassNotFoundException(name);
      return super.loadClass(name);
     }
    },true);
    throw new AssertionError("missing interface was accepted: "+missing);
   }catch(IllegalStateException expected){
    check(expected.getCause() instanceof ClassNotFoundException,"missing class cause was lost");
    check(hooks.isEmpty(),"partial monitor installation after missing "+missing);
   }
  }else{
   String profile=args[0];
   boolean latest=profile.equals("latest");
   boolean modern=profile.equals("13.6.22");
   boolean current=profile.equals("13.6.3")||profile.equals("13.6.11")||modern;
   boolean newest=profile.equals("newest")||current;
   ClassLoader host=new ClassLoader(loader){
    public Class<?> loadClass(String name)throws ClassNotFoundException {
     if(modern&&(name.equals("ryxq.eja")||name.equals("ryxq.wla")||name.equals("ryxq.tla")))
      return String.class;
     if(!current&&name.equals("com.duowan.newreport.NewReportModule"))
      throw new ClassNotFoundException(name);
     if(newest&&(name.equals("ryxq.eja")||name.equals("ryxq.wla")))return String.class;
     if(latest&&name.equals("ryxq.eja"))return String.class;
     if(latest&&name.equals("ryxq.tla"))throw new ClassNotFoundException(name);
     if(!latest&&!newest&&(name.equals("ryxq.wla")||name.equals("ryxq.tla")))
      throw new ClassNotFoundException(name);
     return super.loadClass(name);
    }
   };
   MonitorUploadControl.install(MonitorUploadControlTest::hook,host,true);
   String ad=modern?"ryxq.nja":newest?"ryxq.tla":latest?"ryxq.wla":"ryxq.eja";
   String monitor=modern?"ryxq.gp7$b":newest?"ryxq.ur7$b":latest?"ryxq.xr7$b":"ryxq.jp7$b";
   String reporter=modern?"ryxq.bkb":newest?"ryxq.dmb":latest?"ryxq.gmb":"ryxq.kjb";
   String anchor=modern?"ryxq.yb":"ryxq.kc";
   Set<String> expected=new HashSet<>(Arrays.asList(
    "com.duowan.monitor.core.WupWriter#a","com.duowan.monitor.core.WupWriter$a#run",
    monitor+"#run","com.duowan.monitor.core.WupWriter#reportResult",
    ad+"#reportAdConfigReceived",anchor+"#anchorOrderArrive",
    "com.huya.statistics.core.TaskManager#addTask",
    "com.huya.statistics.core.TaskManager#addTaskWithDirectly",
    "com.huya.statistics.core.TaskManager$a#run","com.huya.statistics.core.TaskManager$e#run",
    "com.huya.statistics.core.TaskManager#reportImmediately",reporter+"#M",
    "com.huya.statistics.core.StatisticsReportResultHelper#reportCache",
    "com.tencent.ams.monitor.metric.AdMetricService#sendOnNetworkThread"));
   Set<Method> newReport=new HashSet<>();
   if(current)for(Method method:com.duowan.newreport.NewReportModule.class.getDeclaredMethods())
    if(!method.getName().equals("onCreate"))newReport.add(method);
   for(Map.Entry<Executable,XposedModule.Hooker> entry:hooks.entrySet()){
    Executable method=entry.getKey();
    check(newReport.remove(method)||expected.remove(method.getDeclaringClass().getName()+"#"+method.getName()),
     "unexpected monitor hook: "+method);
    Object result=entry.getValue().intercept(()->{throw new AssertionError("upload proceeded");});
    check(result==null,"void monitor interception returned a value");
   }
   check(expected.isEmpty(),"missing monitor hooks: "+expected);
   check(newReport.isEmpty(),"missing new report hooks: "+newReport);
  }
 }
}
''',
}


for old, new in (('tla', 'nja'), ('ur7', 'gp7'), ('dmb', 'bkb'), ('amb', 'yjb'), ('kc', 'yb')):
    FIXTURES['ryxq/' + new + '.java'] = FIXTURES['ryxq/' + old + '.java'].replace(old, new)
FIXTURES['com/huya/statistics/core/StatisticsReportResultHelper.java'] = FIXTURES[
    'com/huya/statistics/core/StatisticsReportResultHelper.java'].replace(
        'public class StatisticsReportResultHelper {',
        'public class StatisticsReportResultHelper {\n'
        ' public static void reportCache(android.content.Context context,ryxq.yjb options){}')


class MonitorUploadControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory(prefix='monitor-upload-')
        cls.addClassCleanup(directory.cleanup)
        cls.folder = Path(directory.name)
        cls.jdk = Path(os.environ['JAVA_HOME']) / 'bin'
        sources = []
        for name, text in FIXTURES.items():
            path = cls.folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf8')
            sources.append(str(path))
        result = subprocess.run(
            [str(cls.jdk / 'javac.exe'), '-encoding', 'UTF-8', '-d', str(cls.folder),
             str(SOURCE), *sources], capture_output=True, text=True,
            creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode != 0:
            raise AssertionError(result.stdout + result.stderr)

    def run_case(self, case):
        result = subprocess.run(
            [str(self.jdk / 'java.exe'), '-cp', str(self.folder),
             'io.github.saycm.huyaplus.MonitorUploadControlTest', case],
            capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_legacy_host_installs_all_targets_and_stops_uploads(self):
        self.run_case('legacy')

    def test_disabled_does_not_resolve_or_hook_monitor_classes(self):
        self.run_case('disabled')

    def test_1360_host_uses_renamed_ad_metrics_interface(self):
        self.run_case('latest')

    def test_1361_host_uses_new_monitor_and_statistics_interfaces(self):
        self.run_case('newest')

    def test_missing_interface_fails_before_registering_any_hooks(self):
        for profile in ('legacy', 'latest', 'newest', '13.6.22'):
            with self.subTest(profile=profile):
                self.run_case('missing-' + profile)

    def test_1363_and_13611_block_new_report_events_without_hooking_lifecycle(self):
        for version in ('13.6.3', '13.6.11'):
            with self.subTest(version=version):
                self.run_case(version)

    def test_13622_renamed_monitor_interfaces(self):
        self.run_case('13.6.22')

    def test_new_report_signature_mismatch_fails_before_registering_any_hooks(self):
        self.run_case('missing-new-report')


if __name__ == '__main__':
    unittest.main()
