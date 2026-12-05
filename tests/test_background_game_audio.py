"""Exercise per-WebContents mute and exact private-display isolation."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
from test_background_video_policy import STUBS

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'
FIXTURES = {**{k: v for k, v in STUBS.items() if k.startswith(('android/', 'io/github/libxposed/'))},
'android/content/SharedPreferences.java': 'package android.content;public interface SharedPreferences {boolean getBoolean(String k,boolean d);}',
'android/util/Log.java': 'package android.util;public class Log {public static int i(String a,String b){return 0;}public static int w(String a,String b){return 0;}}',
'android/webkit/WebView.java': '''package android.webkit;
public class WebView extends android.view.View {
 public int loads;public org.chromium.android_webview.AwContents contents=new org.chromium.android_webview.AwContents();
 private Provider provider=new Provider(contents);public WebView(android.content.Context c){super(c);}
 public Object getSettings(){return new Object();}public Object getWebViewProvider(){return provider;}
 public void loadUrl(String s){loads++;}public void loadUrl(String s,java.util.Map<String,String> h){loads++;}
 public void loadDataWithBaseURL(String b,String d,String m,String e,String h){loads++;}
 public void reload(){loads++;}public void onAttachedToWindow(){}public void destroy(){provider.aw=null;}
 public static class Provider {private org.chromium.android_webview.AwContents aw;
 public Provider(org.chromium.android_webview.AwContents a){aw=a;}}
}''',
'org/chromium/android_webview/AwContents.java': '''package org.chromium.android_webview;
public class AwContents {private org.chromium.content.browser.webcontents.WebContentsImpl wc=new org.chromium.content.browser.webcontents.WebContentsImpl();
 public org.chromium.content.browser.webcontents.WebContentsImpl contents(){return wc;}}''',
'org/chromium/content/browser/webcontents/WebContentsImpl.java': '''package org.chromium.content.browser.webcontents;
public class WebContentsImpl {public boolean muted,fail;public int changes;
 public boolean isAudioMuted(){return muted;}public void setAudioMuted(boolean b){if(fail)throw new IllegalStateException();muted=b;changes++;}}''',
'com/duowan/kiwi/hyextgame/impl/MiniGameHostActivity.java': 'package com.duowan.kiwi.hyextgame.impl;public class MiniGameHostActivity extends android.app.Activity {}',
'io/github/saycm/huyaplus/AudioTest.java': '''package io.github.saycm.huyaplus;
import android.app.*;import android.webkit.*;import java.util.*;import java.lang.reflect.*;import io.github.libxposed.api.XposedModule.*;
import com.duowan.kiwi.hyextgame.impl.MiniGameHostActivity;
public class AudioTest {
 static boolean enabled=true;static int failed;static Map<Executable,Hooker> hooks=new HashMap<>();
 static HookBuilder hook(Executable m){return new HookBuilder(){public HookBuilder setExceptionMode(ExceptionMode e){return this;}public Object intercept(Hooker h){hooks.put(m,h);return null;}};}
 static Object invoke(String name,WebView v,Class<?>[] types,Object...args)throws Throwable {Method m=WebView.class.getDeclaredMethod(name,types);Hooker h=hooks.get(m);
 Chain c=new Chain(){public Object getThisObject(){return v;}public Object getArg(int i){return args[i];}public List<Object> getArgs(){return Arrays.asList(args);}public Object proceed()throws Throwable{return m.invoke(v,args);}public Object proceed(Object[] a)throws Throwable{return m.invoke(v,a);}};
 return h==null?c.proceed():h.intercept(c);}
 static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
 public static void main(String[] args)throws Throwable {
  String mode=args[0];BackgroundGameAudio.install(AudioTest::hook,(k,d)->enabled);
  BackgroundGameAudio.arm(7,()->failed++);MiniGameHostActivity a=new MiniGameHostActivity();
  if(mode.equals("main"))a.displayId=0;if(mode.equals("other"))a.displayId=8;
  android.content.Context context=mode.equals("unrelated")?new Activity():a;
  if(mode.equals("wrapped"))context=new android.content.ContextWrapper(context);
  if(mode.equals("cycle")){android.content.ContextWrapper w=new android.content.ContextWrapper(context);w.base=w;context=w;}
  if(mode.equals("off"))enabled=false;
  WebView v=new WebView(context);if(mode.equals("originally-muted"))v.contents.contents().muted=true;
  if(mode.equals("failure"))v.contents.contents().fail=true;
  invoke("loadUrl",v,new Class<?>[]{String.class},"private-fixture");
  boolean owned=!Arrays.asList("main","other","unrelated","cycle","off").contains(mode);
  if(mode.equals("failure")){check(failed==1&&v.loads==0,"unsupported mute must stop owned game before loading");return;}
  check(v.contents.contents().muted==owned,"mute crossed scope or missing");check(v.loads==1,"game load was interrupted");
  if(mode.equals("destroy")){invoke("destroy",v,new Class<?>[]{});BackgroundGameAudio.refresh(7);
   check(failed==0,"destroyed child WebView stopped the running game");return;}
  if(mode.equals("toggle")){
   enabled=false;BackgroundGameAudio.refresh(7);check(!v.contents.contents().muted,"switch OFF did not restore sound");
   enabled=true;BackgroundGameAudio.refresh(7);check(v.contents.contents().muted,"switch ON did not mute");
  }
  if(mode.equals("reload")){v.contents=new org.chromium.android_webview.AwContents();
   Field f=WebView.class.getDeclaredField("provider");f.setAccessible(true);f.set(v,new WebView.Provider(v.contents));
   invoke("reload",v,new Class<?>[]{});check(v.contents.contents().muted,"recreated contents audible");}
  if(mode.equals("old-release")){BackgroundGameAudio.arm(8,()->failed++);BackgroundGameAudio.release(7);
   a.displayId=8;invoke("reload",v,new Class<?>[]{});check(v.contents.contents().muted,"old release disarmed new session");}
  BackgroundGameAudio.release(mode.equals("old-release")?8:7);
  check(v.contents.contents().muted==mode.equals("originally-muted"),"release lost original audio state");
  check(failed==0,"valid page was stopped");
 }
}'''}


class BackgroundGameAudioTests(unittest.TestCase):
    def test_native_fallback_rejects_wrong_abi_and_zero_pointer(self):
        for variant in ('wrong-abi', 'zero-pointer'):
            fixtures = dict(FIXTURES)
            key = 'org/chromium/content/browser/webcontents/WebContentsImpl.java'
            fixtures[key] = fixtures[key].replace('public void setAudioMuted(', 'public void otherSetter(')
            fixtures[key] = fixtures[key].replace('public boolean isAudioMuted(){return muted;}',
                                                  'private long getNativePointer(){return 0;}')
            fixtures['J/N.java'] = ('package J;public class N {public static '
                                    + ('native void M4fkbrQM(long p,Object c,boolean m);' if variant == 'zero-pointer'
                                       else 'void M4fkbrQM(long p,Object c,boolean m){}') + '}')
            with self.subTest(variant=variant):
                self.run_cases(fixtures, ('failure',))

    def test_private_game_audio_and_switch(self):
        self.run_cases(FIXTURES, ('owned', 'main', 'other', 'unrelated', 'wrapped', 'cycle', 'off',
                                  'toggle', 'reload', 'destroy', 'old-release', 'originally-muted', 'failure'))

    def run_cases(self, fixtures, cases):
        source = SOURCE / 'BackgroundGameAudio.java'
        self.assertTrue(source.exists(), 'owned mini-game WebContents audio policy is missing')
        with tempfile.TemporaryDirectory(prefix='ga-') as tmp:
            files = []
            for name, text in fixtures.items():
                p = Path(tmp) / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text, encoding='utf8')
                files.append(str(p))
            jdk = Path(os.environ['JAVA_HOME']) / 'bin'
            result = subprocess.run([str(jdk / 'javac.exe'), '-encoding', 'UTF-8', '-d', tmp,
                                     *files, str(source), str(SOURCE / 'GlassSettings.java')], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            for case in cases:
                with self.subTest(case=case):
                    result = subprocess.run([str(jdk / 'java.exe'), '-cp', tmp,
                                             'io.github.saycm.huyaplus.AudioTest', case], capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
