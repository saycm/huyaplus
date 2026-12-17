import os
from pathlib import Path
import subprocess,tempfile,unittest

ROOT=Path(__file__).resolve().parents[1]
PACKAGE=ROOT/'tools/huya-compat-src/io/github/saycm/huyaplus'

class RiskConsentTests(unittest.TestCase):
    def test_exact_confirmation_is_durable_for_only_the_current_version(self):
        self.assertTrue((PACKAGE/'RiskConsent.java').exists(),'Versioned reading confirmation is missing')
        java=Path(os.environ['JAVA_HOME'])/'bin'
        sdk=Path(os.environ['ANDROID_HOME'])/'platforms/android-36/android.jar'
        with tempfile.TemporaryDirectory(prefix='risk-consent-') as temp:
            folder=Path(temp)
            source=folder/'ConsentTest.java'
            source.write_text('''package io.github.saycm.huyaplus;
import android.content.SharedPreferences;import java.lang.reflect.*;import java.util.*;
public class ConsentTest {
 static void check(boolean ok,String why){if(!ok)throw new AssertionError(why);}
 public static void main(String[] args){
  Map<String,Object> saved=new HashMap<>();boolean[] fail={false};int[] commits={0};
  SharedPreferences prefs=(SharedPreferences)Proxy.newProxyInstance(ConsentTest.class.getClassLoader(),new Class<?>[]{SharedPreferences.class},(p,m,a)->{
   if(m.getName().equals("getLong"))return saved.getOrDefault(a[0],a[1]);
   if(m.getName().equals("edit"))return Proxy.newProxyInstance(ConsentTest.class.getClassLoader(),new Class<?>[]{SharedPreferences.Editor.class},new InvocationHandler(){
    Map<String,Object> pending=new HashMap<>();
    public Object invoke(Object p,Method m,Object[] a){
     if(m.getName().equals("putLong")){pending.put((String)a[0],a[1]);return p;}
     if(m.getName().equals("commit")){commits[0]++;if(fail[0])return false;saved.putAll(pending);return true;}
     throw new AssertionError(m);
    }
   });
   throw new AssertionError(m);
  });
  check(!RiskConsent.accepted(prefs,66),"fresh version was already accepted");
  check(!RiskConsent.accepted(null,66),"unavailable remote consent must stay locked");
  for(String input:new String[]{"","同意","我同意使用该模块。"," 我同意使用该模块","我同意使用该模块 ","（我同意使用该模块）"})
   check(!RiskConsent.confirm(prefs,66,input),"inexact confirmation accepted");
  check(commits[0]==0,"invalid input changed consent storage");
  fail[0]=true;check(!RiskConsent.confirm(prefs,66,"我同意使用该模块"),"failed write accepted");
  check(!RiskConsent.accepted(prefs,66),"failed write unlocked the module");
  fail[0]=false;check(RiskConsent.confirm(prefs,66,"我同意使用该模块"),"exact confirmation failed");
  check(RiskConsent.accepted(prefs,66),"confirmation was not saved");
  check(!RiskConsent.accepted(prefs,67)&&!RiskConsent.accepted(prefs,65),"another version bypassed confirmation");
  check(!RiskConsent.sync(prefs,null,66),"disconnected framework reported synchronized");
  fail[0]=true;check(!RiskConsent.sync(prefs,prefs,66),"failed remote write reported success");
  fail[0]=false;check(RiskConsent.sync(prefs,prefs,66),"confirmed version did not synchronize");
  check(!RiskConsent.sync(prefs,prefs,67),"old local confirmation authorized an update");
  check(!RiskConsent.accepted(prefs,67),"updated version unlocked without confirmation");
 }
}''',encoding='utf8')
            cp=os.pathsep.join((str(folder),str(sdk)))
            result=subprocess.run([str(java/'javac.exe'),'-encoding','UTF-8','-cp',cp,'-d',str(folder),str(source),str(PACKAGE/'RiskConsent.java')],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(java/'java.exe'),'-cp',cp,'io.github.saycm.huyaplus.ConsentTest'],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)

    def test_every_module_activity_uses_the_confirmation_gate(self):
        import xml.etree.ElementTree as ET
        android='{http://schemas.android.com/apk/res/android}'
        for activity in ET.parse(ROOT/'tools/huya-module-src/AndroidManifest.xml').findall('application/activity'):
            name=activity.get(android+'name')
            if name.startswith('.'):
                with self.subTest(activity=name):
                    self.assertIn('extends ModuleActivity',(PACKAGE/(name[1:]+'.java')).read_text(encoding='utf8'))
