"""Check that feature status comes from successful framework registrations."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_huya_loader_lifecycle import ROOT, SDK, JDK, SOURCES


class HookRegistrationStatusTests(unittest.TestCase):
    def test_registered_partial_disabled_and_failed_are_based_on_actual_hooks(self):
        sources = dict(SOURCES)
        sources.pop("LoaderLifecycleTest.java")
        sources.pop("LoaderActivity.java")
        for package, name in (("com.duowan.kiwi.listframe.adapter", "ListLineRecyclerViewAdapter"),
                              ("com.duowan.kiwi.listframe.adapter", "HeaderFooterListLineAdapter"),
                              ("com.duowan.kiwi.listline", "ListLineAdapter")):
            sources[package.replace(".", "/") + "/" + name + ".java"] = (
                "package " + package + "; public class " + name + " {}")
        sources["io/github/saycm/huyaplus/HookStatus.java"] = """
package io.github.saycm.huyaplus;
import java.util.*;
public final class HookStatus {
 public static final String REGISTERED="registered",PARTIAL="partial",DISABLED="disabled",WAITING="waiting",FAILED="failed";
 public static final Map<String,String> states=new HashMap<>(),reasons=new HashMap<>();
 public static final Map<String,String> hits=new HashMap<>(),effects=new HashMap<>(),errors=new HashMap<>();
 public static void begin(String feature){hits.remove(feature);effects.remove(feature);errors.remove(feature);}
 public static void hit(String feature,String origin){hits.putIfAbsent(feature,origin);}
 public static void effect(String feature,String detail){effects.put(feature,detail);}
 public static void runtimeFailure(String feature,String origin,Throwable error){errors.put(feature,error.getClass().getSimpleName());}
 public static void start(android.content.Context context,String process){}
 public static void retryPending(){}
 public static boolean validState(String state){return true;}
 public static void record(String feature,String state,String reason){states.put(feature,state);reasons.put(feature,reason);}
}
"""
        sources["HookRegistrationTest.java"] = """
import java.lang.reflect.*;
import io.github.saycm.huyaplus.*;
public final class HookRegistrationTest {
 public static void sample(){}
 public static void second(){}
 public static void main(String[] args)throws Exception{
  HuyaCompatEntry entry=new HuyaCompatEntry();
  Method tracked=HuyaCompatEntry.class.getDeclaredMethod("trackedHook",Executable.class);
  tracked.setAccessible(true);
  Method find=HuyaCompatEntry.class.getDeclaredMethod("findMethod",Class.class,String.class,int.class);
  find.setAccessible(true);
  var featureField=HuyaCompatEntry.class.getDeclaredField("displayAdHooks");featureField.setAccessible(true);
  Object installedHooks=featureField.get(entry);
  Method lists=installedHooks.getClass().getDeclaredMethod("hookListAds",ClassLoader.class);
  lists.setAccessible(true);
  Method register=HuyaCompatEntry.class.getDeclaredMethod("registerFeature",String.class,boolean.class,Runnable.class);
  register.setAccessible(true);
  int[] calls={0};
  Runnable install=()->{
   calls[0]++;
   if(args[0].equals("failed"))throw new IllegalStateException("installation failed");
   if(args[0].equals("missing"))return;
   try{
    if(args[0].equals("missing-interface"))find.invoke(entry,HookRegistrationTest.class,"sampleMissing",0);
    if(args[0].equals("missing-mutations"))lists.invoke(installedHooks,entry.getClass().getClassLoader());
    var builder=(io.github.libxposed.api.XposedModule.HookBuilder)tracked.invoke(
     entry,HookRegistrationTest.class.getMethod("sample"));
    builder.intercept(chain->{
     if(args[0].equals("runtime-error"))throw new IllegalStateException("private-token");
     return chain.proceed();
    });
    if(args[0].equals("cleanup")){
     Method cleanup=HuyaCompatEntry.class.getDeclaredMethod("onFeatureCleanup",Runnable.class);
     cleanup.setAccessible(true);cleanup.invoke(entry,(Runnable)()->calls[0]+=10);
    }
    if(args[0].equals("optional")){
     Method optional=HuyaCompatEntry.class.getDeclaredMethod("tryCapability",Runnable.class);
     optional.setAccessible(true);
     optional.invoke(entry,(Runnable)()->{
      try{
       var inner=(io.github.libxposed.api.XposedModule.HookBuilder)tracked.invoke(entry,HookRegistrationTest.class.getMethod("second"));
       inner.intercept(chain->null);
      }catch(ReflectiveOperationException e){throw new RuntimeException(e);}
      throw new IllegalStateException("optional binding failed");
     });
     calls[0]+=100;
    }
   }catch(ReflectiveOperationException failure){throw new RuntimeException(failure);}
   if(args[0].equals("partial"))throw new IllegalStateException("another interface unavailable");
  };
  register.invoke(entry,"example",!args[0].equals("disabled"),install);
  String expected=args[0].equals("missing")||args[0].equals("partial")?"failed":
   args[0].startsWith("missing-")||args[0].equals("optional")?"partial":
   args[0].equals("cleanup")||args[0].equals("runtime-error")?"registered":args[0];
  if(!expected.equals(HookStatus.states.get("example")))throw new AssertionError(
   "Expected "+expected+" from actual hook registrations, got "+HookStatus.states);
  if(args[0].equals("disabled")&&calls[0]!=0)throw new AssertionError("Disabled group was installed");
  Field all=io.github.libxposed.api.XposedModule.class.getDeclaredField("hooks");all.setAccessible(true);
  var hooks=(java.util.Map<?,?>)all.get(null);
  if(args[0].equals("partial")&&!hooks.isEmpty())
   throw new AssertionError("Aborted installation left a live hook");
  if(args[0].equals("optional")&&(hooks.size()!=1||hooks.containsKey(HookRegistrationTest.class.getMethod("second"))))
   throw new AssertionError("Optional rollback removed the working capability or kept the failed one");
  if(args[0].equals("optional")&&calls[0]!=101)throw new AssertionError("Optional failure aborted the remaining installation");
  if(args[0].equals("cleanup")){
   register.invoke(entry,"example",false,install);
   if(!hooks.isEmpty()||calls[0]!=11)throw new AssertionError("Disable did not release owned hooks and resources");
   register.invoke(entry,"example",true,install);
   if(hooks.size()!=1||calls[0]!=12)throw new AssertionError("Released feature could not be installed again");
   register.invoke(entry,"example",false,install);
   if(!hooks.isEmpty()||calls[0]!=22)throw new AssertionError("Reinstalled feature lost its resource ownership");
  }
  if(args[0].equals("registered")){
   register.invoke(entry,"example",true,install);
   if(calls[0]!=1)throw new AssertionError("A repeated install registered duplicate callbacks");
  }
  if(args[0].equals("registered")||args[0].equals("runtime-error")){
   boolean thrown=false;
   try {io.github.libxposed.api.XposedModule.call(new HookRegistrationTest(),"sample",new Class<?>[0]);}
   catch(Throwable failure){thrown=true;if(!args[0].equals("runtime-error")||!(failure instanceof IllegalStateException))throw new AssertionError(failure);}
   if(args[0].equals("runtime-error")&&!thrown)throw new AssertionError("Callback exception was swallowed");
   if(!HookStatus.hits.containsKey("example"))throw new AssertionError("Invocation was not distinguished from registration");
   if(HookStatus.effects.containsKey("example"))throw new AssertionError("A callback hit was incorrectly reported as a business effect");
   if(args[0].equals("runtime-error")&&!"IllegalStateException".equals(HookStatus.errors.get("example")))
    throw new AssertionError("Runtime failure was not reported");
  }
  if(HookStatus.reasons.getOrDefault("example","").isEmpty())
   throw new AssertionError("Missing registration diagnostic");
  if(args[0].equals("registered")&&!HookStatus.reasons.get("example").contains("1"))
   throw new AssertionError("Missing successful registration count");
  if(args[0].equals("missing-interface")&&!HookStatus.reasons.get("example").contains("sampleMissing"))
   throw new AssertionError("Missing unmatched interface diagnostic");
  if(args[0].equals("missing-mutations")&&!HookStatus.reasons.get("example").contains("ListLineAdapter"))
   throw new AssertionError("Missing unmatched adapter diagnostic");
 }
}
"""
        with tempfile.TemporaryDirectory(dir=ROOT / "build/test-tmp") as directory:
            folder = Path(directory)
            paths = []
            for name, content in sources.items():
                path = folder / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
                paths.append(str(path))
            paths.extend(str(ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus" / (name + ".java"))
                         for name in ("HuyaCompatEntry", "GlassSettings", "FeatureContext", "FeatureRegistry",
                                      "CoreFeatureInstaller", "PageFeatureInstaller", "ContentFeatureInstaller", "TaskFeatureInstaller"))
            classpath = os.pathsep.join((str(folder), str(SDK / "platforms/android-36/android.jar")))
            compile_result = subprocess.run([str(JDK / "bin/javac.exe"), "-encoding", "UTF-8",
                "-cp", classpath, "-d", str(folder), *paths], capture_output=True, text=True)
            self.assertEqual(compile_result.returncode, 0, compile_result.stderr)
            for case in ("registered", "partial", "disabled", "failed", "missing", "missing-interface", "missing-mutations",
                         "cleanup", "optional", "runtime-error"):
                with self.subTest(case=case):
                    result = subprocess.run([str(JDK / "bin/java.exe"),
                        "-cp", classpath,
                        "HookRegistrationTest", case], capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
