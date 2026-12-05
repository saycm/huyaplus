"""Verify native routing never falls through to an external intent."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus/NativeGameRoute.java'

HARNESS = r'''package io.github.saycm.huyaplus;
import android.app.Activity;import android.content.Intent;
public class NativeRouteTest {
 static final String ROUTE="https://m.huya.com/?hyaction=hyextgame&extuuid=num13095&gamecenterid=320565&gamename=%E6%97%A0%E5%B0%BD%E6%88%98%E8%BD%A6&gameicon=https%3A%2F%2Fcdn.huya.com%2Fi.png&ageimg=&screenorientation=0&channelid=100000&fromid=taskcenter_half_gamescreen";
 static void require(boolean v){if(!v)throw new AssertionError();}
 public static void main(String[] a){
 require(NativeGameRoute.gameKey(ROUTE).equals("num13095"));
 Intent i=NativeGameRoute.intent(new Activity(),ROUTE);
 require(i.component.getPackageName().equals("com.duowan.kiwi"));
 require(i.component.getClassName().equals("com.duowan.kiwi.hyextgame.impl.MiniGameHostActivity"));
 require(i.flags==335544320&&i.extras.get("mini_game_action_url").equals(ROUTE));
 require(i.extras.get("key_trigger_more_icon_clicked").equals(false));
 require(NativeGameRoute.intent(new Activity(),ROUTE+"&openSetting=1").extras.get("key_trigger_more_icon_clicked").equals(true));
 String[] bad={"",null,ROUTE.replace("https:","intent:"),ROUTE.replace("m.huya.com","evil.example"),
 ROUTE.replace("m.huya.com","m.huya.com.evil.example"),ROUTE.replace("m.huya.com","evil@m.huya.com"),
 ROUTE.replace("m.huya.com/","m.huya.com:443/"),ROUTE.replace("/?","/external?"),ROUTE+"#redirect",
 ROUTE.replace("hyextgame","wechat"),ROUTE.replace("extuuid=num13095","extuuid="),ROUTE+"&extuuid=other",
 ROUTE.replace("gamecenterid=320565","gamecenterid=bad"),ROUTE+"&redirect=https%3A%2F%2Fevil.example",
 ROUTE+"&%65xtuuid=other",ROUTE.replace("num13095","bad%2Fid"),ROUTE+"&bad=%ZZ"};
 for(String s:bad){require(NativeGameRoute.gameKey(s).isEmpty());
 try{NativeGameRoute.intent(new Activity(),s);throw new AssertionError("external accepted");}catch(IllegalArgumentException expected){}}
 System.out.println("native route: verified payload + 17 rejected routes");}}
'''

class NativeRouteTest(unittest.TestCase):
 def test_native_intent_and_external_rejection(self):
  self.assertTrue(SRC.is_file(), 'native route adapter missing')
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)
   files={'android/app/Activity.java':'package android.app;public class Activity {}',
    'android/content/ComponentName.java':'package android.content;public class ComponentName {String p,n;public ComponentName(String p,String n){this.p=p;this.n=n;}public String getPackageName(){return p;}public String getClassName(){return n;}}',
    'android/content/Intent.java':'''package android.content;public class Intent {public ComponentName component;public int flags;public java.util.Map<String,Object> extras=new java.util.HashMap<>();public Intent setComponent(ComponentName c){component=c;return this;}public Intent addFlags(int f){flags|=f;return this;}public Intent putExtra(String k,String v){extras.put(k,v);return this;}public Intent putExtra(String k,boolean v){extras.put(k,v);return this;}}''',
    'io/github/saycm/huyaplus/NativeRouteTest.java':HARNESS}
   for name,s in files.items():
    f=p/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(s,encoding='utf8')
   jdk=Path(os.environ['JAVA_HOME'])/'bin'
   r=subprocess.run([str(jdk/'javac.exe'),'-encoding','UTF-8','-d',str(p),str(SRC),*[str(p/n) for n in files]],capture_output=True,text=True)
   self.assertEqual(r.returncode,0,r.stderr)
   r=subprocess.run([str(jdk/'java.exe'),'-cp',str(p),'io.github.saycm.huyaplus.NativeRouteTest'],capture_output=True,text=True)
   self.assertEqual(r.returncode,0,r.stderr)
