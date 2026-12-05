"""The experiment can open only the observed native video-reward entry."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus/NativeVideoRoute.java'

HARNESS = r'''package io.github.saycm.huyaplus;
import android.content.Intent;
public class NativeVideoRouteTest {
 static void check(boolean ok){if(!ok)throw new AssertionError();}
 public static void main(String[] args){
  String route="https://m.huya.com?hyaction=immersepage&from_type=67";
  for(String action:new String[]{route,route.replace("com?","com/?")}){
   check(NativeVideoRoute.valid(action));
   Intent i=NativeVideoRoute.intent(action);
   check(i.component.getPackageName().equals("com.duowan.kiwi"));
   check(i.component.getClassName().equals("com.duowan.kiwi.immersepage.impl.ImmersePageActivity"));
   check(i.extras.get("key_from_type").equals(67));
  }
  for(String bad:new String[]{null,"",route.replace("https:","http:"),route.replace("m.huya.com","evil.example"),
   route.replace("m.huya.com","evil@m.huya.com"),route.replace("m.huya.com","m.huya.com:443"),
   route.replace("immersepage","hyextgame"),route.replace("67","1"),route+"&from_type=67",
   route+"#fragment",route+"&redirect=https://example.invalid",route.replace("com?","com/wrong?")}){
    check(!NativeVideoRoute.valid(bad));
    try{NativeVideoRoute.intent(bad);throw new AssertionError("unverified route accepted");}
    catch(IllegalArgumentException expected){}
  }
 }
}'''


class NativeVideoRouteTests(unittest.TestCase):
    def test_native_reward_entry_only(self):
        self.assertTrue(SRC.is_file(), 'video reward route is not implemented')
        files = {
            'android/content/ComponentName.java': 'package android.content;public class ComponentName {String p,n;public ComponentName(String p,String n){this.p=p;this.n=n;}public String getPackageName(){return p;}public String getClassName(){return n;}}',
            'android/content/Intent.java': 'package android.content;public class Intent {public ComponentName component;public java.util.Map<String,Object> extras=new java.util.HashMap<>();public Intent setComponent(ComponentName c){component=c;return this;}public Intent putExtra(String k,int v){extras.put(k,v);return this;}}',
            'io/github/saycm/huyaplus/NativeVideoRouteTest.java': HARNESS,
        }
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, text in files.items():
                target = folder / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding='utf-8')
            jdk = Path(os.environ['JAVA_HOME']) / 'bin'
            result = subprocess.run([str(jdk/'javac.exe'), '-encoding', 'UTF-8', '-d', str(folder),
                                     str(SRC), *[str(folder/name) for name in files]],
                                    capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = subprocess.run([str(jdk/'java.exe'), '-cp', str(folder),
                                     'io.github.saycm.huyaplus.NativeVideoRouteTest'],
                                    capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(result.returncode, 0, result.stderr)
