"""Verify consent at the real host lifecycle entry, before feature installation."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_huya_loader_lifecycle import ROOT, SDK, JDK, EXE, SOURCES, QUALITY_SOURCES


class ActivationConsentTests(unittest.TestCase):
    def test_missing_old_or_unavailable_confirmation_blocks_host_features(self):
        with tempfile.TemporaryDirectory(prefix='activation-consent-') as folder:
            folder = Path(folder)
            files = []
            sources = {**SOURCES, **QUALITY_SOURCES}
            guard = 'io/github/saycm/huyaplus/NativeP2pGuard.java'
            sources[guard] = sources[guard].replace(
                'static void start(android.content.SharedPreferences p){}',
                'static int starts;static void start(android.content.SharedPreferences p){starts++;}')
            sources['io/github/saycm/huyaplus/DailyAutomation.java'] = '''package io.github.saycm.huyaplus;
final class DailyAutomation {
 static int created,opened;
 DailyAutomation(io.github.libxposed.api.XposedModule m,android.content.SharedPreferences p,ClassLoader l){created++;}
 void onOpen(android.content.Context c){opened++;}
 void resumePendingLogin(){} boolean isIdle(){return true;}
 void sendDiceGrain(long uid,String day,AutomationRules.GrainPart part,
  java.util.function.BooleanSupplier allowed,NativeTaskRunner.ActionReply reply){}
}'''
            sources['io/github/saycm/huyaplus/ConsentEarlyTest.java'] = '''package io.github.saycm.huyaplus;
import io.github.libxposed.api.XposedModule;
public class ConsentEarlyTest {
 public static void main(String[] args)throws Throwable {
  boolean accepted="accepted".equals(args[0]);
  XposedModule.consentVersion=accepted?38:37;
  XposedModule.consentUnavailable="unavailable".equals(args[0]);
  android.content.pm.PackageManager.huyaVersion=args[1];
  HuyaCompatEntry entry=new HuyaCompatEntry();
  entry.onPackageReady(new XposedModule.PackageReadyParam(){
   public String getPackageName(){return "com.duowan.kiwi";}public boolean isFirstPackage(){return true;}
   public ClassLoader getClassLoader(){return getClass().getClassLoader();}
  });
  XposedModule.call(new android.app.Application(),"attach",new Class<?>[]{android.content.Context.class},new android.content.Context());
  if(NativeP2pGuard.starts!=(accepted?1:0))
   throw new AssertionError("early native feature started without current consent or version verification");
 }
}'''
            sources['InterfaceVersionTest.java'] = '''import android.app.Activity;import android.os.Bundle;
import io.github.libxposed.api.XposedModule;import io.github.saycm.huyaplus.HuyaCompatEntry;
public class InterfaceVersionTest {
 public static void main(String[] args)throws Throwable {
  android.content.pm.PackageManager.huyaVersion=args[0];
  HuyaCompatEntry entry=new HuyaCompatEntry();
  entry.onPackageReady(new LoaderLifecycleTest.Param("com.duowan.kiwi",new LoaderLifecycleTest.Recorder()));
  ClassLoader loader=new LoaderLifecycleTest.ActivityLoader();
  Object activity=loader.loadClass("LoaderActivity").getDeclaredConstructor().newInstance();
  XposedModule.invokeHook(Activity.class.getDeclaredMethod("onCreate",Bundle.class),new LoaderLifecycleTest.ActivityChain(activity));
  for(String name:new String[]{"hooksInitialized"}){
   var field=HuyaCompatEntry.class.getDeclaredField(name);field.setAccessible(true);
   if(!field.getBoolean(entry))throw new AssertionError("new host UI path did not initialize");
  }
  XposedModule.call(activity,"onResume",new Class<?>[0]);
  Class<?> daily=Class.forName("io.github.saycm.huyaplus.DailyAutomation");
  var created=daily.getDeclaredField("created");created.setAccessible(true);
  var opened=daily.getDeclaredField("opened");opened.setAccessible(true);
  if(created.getInt(null)!=1||opened.getInt(null)!=1)
   throw new AssertionError("task runtime did not initialize and open on accepted host");
 }
}'''
            for name, text in sources.items():
                path = folder / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding='utf8')
                files.append(str(path))
            package = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'
            files += [str(package / (name + '.java')) for name in (
                'HuyaCompatEntry', 'GlassSettings', 'FeatureContext', 'FeatureRegistry',
                'CoreFeatureInstaller', 'PageFeatureInstaller', 'ContentFeatureInstaller', 'TaskFeatureInstaller')]
            cp = os.pathsep.join((str(folder), str(SDK / 'platforms/android-36/android.jar')))
            result = subprocess.run([JDK / 'bin' / ('javac' + EXE), '-encoding', 'UTF-8',
                                     '-cp', cp, '-d', folder, *files], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            for version in ('13.6.1', '13.6.3', '13.6.11', '13.6.22'):
                for consent in ('missing', 'stale', 'unavailable', 'accepted'):
                    with self.subTest(version=version, consent=consent):
                        result = subprocess.run([JDK / 'bin' / ('java' + EXE), '-cp', cp,
                                                 'RootGateTest', 'granted', version, consent],
                                                capture_output=True, text=True)
                        self.assertEqual(result.returncode, 0, result.stderr)
            for version in ('13.6.1', '13.6.3', '13.6.11', '13.6.22'):
                for consent in ('stale', 'unavailable', 'accepted'):
                    with self.subTest(early_version=version, consent=consent):
                        result = subprocess.run([JDK / 'bin' / ('java' + EXE), '-cp', cp,
                                                 'io.github.saycm.huyaplus.ConsentEarlyTest', consent, version],
                                                capture_output=True, text=True)
                        self.assertEqual(result.returncode, 0, result.stderr)
            for version in ('13.6.11', '13.6.22'):
                result = subprocess.run([JDK / 'bin' / ('java' + EXE), '-cp', cp, 'InterfaceVersionTest', version],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
