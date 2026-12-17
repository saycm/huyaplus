"""Run the real background coordinator with an owned display and real click runner."""
from pathlib import Path
import os
import re
import subprocess
import tempfile
import unittest

from test_video_automation import STUBS

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'

EXTRA = {
    'android/util/Log.java': 'package android.util;public class Log {public static int i(String t,String m){return 0;}}',
    'android/webkit/ValueCallback.java': 'package android.webkit;public interface ValueCallback<T>{void onReceiveValue(T v);}',
    'android/view/View.java': 'package android.view;public class View {public int display;public Display getDisplay(){return new Display(display);}}',
    'android/content/Intent.java': '''package android.content;
public class Intent {public ComponentName component;public String key;public long value;
 public Intent setComponent(ComponentName c){component=c;return this;}
 public Intent putExtra(String k,long v){key=k;value=v;return this;}}''',
    'android/content/ComponentName.java': '''package android.content;
public class ComponentName {public final String name,pkg;public ComponentName(String p,String c){pkg=p;name=c;}}''',
    'com/huya/hybrid/webview/fragment/HYWebFragment.java': 'package com.huya.hybrid.webview.fragment;public class HYWebFragment {}',
    'com/huya/hybrid/webview/router/HYWebRouter.java': '''package com.huya.hybrid.webview.router;
public class HYWebRouter {public static String requested;
 public static com.huya.hybrid.webview.fragment.HYWebFragment createFragmentWithUrl(String url){requested=url;return new com.huya.hybrid.webview.fragment.HYWebFragment();}}''',
    'com/huya/hybrid/webview/router/HYWebMapManager.java': '''package com.huya.hybrid.webview.router;
public class HYWebMapManager {static final HYWebMapManager instance=new HYWebMapManager();public static HYWebMapManager get(){return instance;}
 public java.util.Map<Long,com.huya.hybrid.webview.fragment.HYWebFragment> entries=new java.util.HashMap<>();
 public void putFragment(long id,com.huya.hybrid.webview.fragment.HYWebFragment f){entries.put(id,f);}
 public com.huya.hybrid.webview.fragment.HYWebFragment getFragment(long id){return entries.remove(id);}}''',
    'com/huya/hybrid/webview/activity/impl/OAKWebViewHostActivity.java': '''package com.huya.hybrid.webview.activity.impl;
public class OAKWebViewHostActivity extends android.app.Activity {public OAKWebViewHostActivity(int id){displayId=id;}}''',
    'io/github/saycm/huyaplus/RootGameSession.java': '''package io.github.saycm.huyaplus;
class RootGameSession {interface Listener {void display(int id);void failed(GameStartResult r);void closed();}
 static RootGameSession latest;final Listener callback;String action;int stops,gos;boolean confirmed=true;
 RootGameSession(android.content.Context c,Listener cb){latest=this;callback=cb;}
 void start(String action,int w,int h,int d){if(!NativeFreeGiftRoute.valid(action)||w!=540||h!=960||d!=240)throw new AssertionError("owned portrait route");this.action=action;}
 void go(){gos++;}void stop(){stops++;callback.closed();}boolean releaseConfirmed(){return confirmed;}}
''',
}

HARNESS = r'''
package io.github.saycm.huyaplus;
import android.app.*;import android.os.*;import android.webkit.*;import java.util.*;
import com.huya.hybrid.webview.activity.impl.OAKWebViewHostActivity;
public class FreeGiftBackgroundTest {
 static void check(boolean ok,String why){if(!ok)throw new AssertionError(why);}
 static String failure;
 static List<String> logs=new ArrayList<>();
 static class Claims {
  int writes;
  boolean claim(String key){
   if("claim-error".equals(failure))throw new IllegalStateException("journal unavailable");
   return !"claim-rejected".equals(failure) && writes++==0;
  }
 }
 static Claims store=new Claims();
 static void log(String type,String title,String state,String detail){
  if("log-error".equals(failure))throw new IllegalStateException("journal unavailable");
  logs.add(state+":"+detail);
 }
 public static class Page extends android.view.View {
  int progress;boolean confirmed=true;List<Long> clicks=new ArrayList<>();
  Page(int id){display=id;}
  public void evaluateJavascript(String script,ValueCallback<String> reply){
   int stage=Integer.parseInt(script.substring(script.lastIndexOf(")(")+2,script.lastIndexOf(',')));
   if(script.endsWith(",true)")){reply.onReceiveValue(stage<progress?"\"done\"":"\"ready\"");return;}
   check(stage==clicks.size(),"wrong stage");clicks.add(Handler.time);
   if(confirmed)progress=stage+1;
   new Handler(Looper.getMainLooper()).post(()->reply.onReceiveValue("\"clicked\""));
  }
 }
 public static void main(String[] args)throws Exception {
  for(String bad:new String[]{null,"","huyaplus-free-gift://activity/0","huyaplus-free-gift://activity/-1",
    "huyaplus-free-gift://activity/12?url=https://evil","huyaplus-free-gift://activity/9999999999999999999",
    "https://hd.huya.com/h5/welfare_center/free_gift_daily.html"})check(!NativeFreeGiftRoute.valid(bad),"unsafe route accepted");
  android.content.Intent intent=NativeFreeGiftRoute.intent(NativeFreeGiftRoute.action(123));
  check(intent.value==123&&intent.key.equals("hyWebFragment")&&intent.component.name.equals(NativeFreeGiftRoute.ACTIVITY),"wrong host fragment route");
  failure=args[0];String claimKey="test-claim";boolean[] clickRecorded={false};
  Application app=new Application();boolean[] allowed={true};int[] done={0};
  FreeGiftBackgroundTask task=new FreeGiftBackgroundTask(app,FreeGiftBackgroundTest.class.getClassLoader(),()->allowed[0],
    (state,detail)->{
     if("log-error".equals(failure) && !state.equals("已点击") && !state.equals("结果未确认"))return;
     // TASK_LOGGER
    },()->done[0]++);
  task.start();RootGameSession root=RootGameSession.latest;root.callback.display(7);
  check(root.gos==1,"private display did not launch");
  OAKWebViewHostActivity activity=new OAKWebViewHostActivity(7);app.callback.onActivityCreated(activity,new Bundle());
  check(FreeGiftBackgroundTask.isSecondaryTask(activity),"private activity not identified");
  Activity foreground=new Activity();app.callback.onActivityPaused(foreground);
  java.lang.reflect.Method evaluate=Page.class.getMethod("evaluateJavascript",String.class,ValueCallback.class);
  check(!FreeGiftBackgroundTask.offerPage(new Page(0),NativeFreeGiftRoute.URL,evaluate),"foreground page was taken over");
  Page page=new Page(7);
  if(args[0].equals("no-progress"))page.confirmed=false;
  if(!args[0].equals("timeout"))check(FreeGiftBackgroundTask.offerPage(page,NativeFreeGiftRoute.URL,evaluate),"owned page rejected");
  if(args[0].equals("off"))allowed[0]=false;
  if(args[0].equals("redirect"))FreeGiftBackgroundTask.offerPage(page,"https://example.com/",evaluate);
  Handler.advance(120000);
  if(args[0].equals("claim-error")||args[0].equals("claim-rejected")||args[0].equals("log-error")){
   check(page.clicks.size()==1,"journal failure advanced or repeated clicks");
   if(!args[0].equals("log-error"))check(logs.stream().anyMatch(s->s.startsWith("结果未确认:")),"missing unconfirmed result");
  }
  if(args[0].equals("success"))check(page.clicks.equals(Arrays.asList(0L,15000L,30000L,45000L)),"independent four-click timing: "+page.clicks);
  if(args[0].equals("off")||args[0].equals("no-progress")||args[0].equals("redirect"))check(page.clicks.size()==1,"continued after cancellation or unconfirmed progress");
  if(args[0].equals("timeout"))check(page.clicks.isEmpty(),"clicked before page existed");
  check(done[0]==1&&root.stops==1&&app.unregistrations==1,"owned display was not released exactly once");
  check(!foreground.finished,"foreground activity was closed");
  check(activity.finished,"owned activity was not closed");
  check(com.huya.hybrid.webview.router.HYWebMapManager.get().entries.isEmpty(),"unused fragment leaked");
 }
}'''


class FreeGiftBackgroundTests(unittest.TestCase):
    def test_owned_display_clicks_and_cleanup(self):
        sources = {name: text for name, text in STUBS.items() if name.startswith('android/')}
        sources.update(EXTRA)
        automation = (APP / 'NativeTaskAutomation.java').read_text(encoding='utf8')
        logger = re.search(r'\}, \(state, detail\) -> \{(.*?)\n            \}, finished\);',
                           automation, re.DOTALL).group(1)
        sources['io/github/saycm/huyaplus/FreeGiftBackgroundTest.java'] = HARNESS.replace('// TASK_LOGGER', logger)
        with tempfile.TemporaryDirectory(prefix='free-gift-background-') as directory:
            folder = Path(directory)
            paths = []
            for name, text in sources.items():
                file = folder / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(text, encoding='utf-8')
                paths.append(str(file))
            paths += [str(APP / (name + '.java')) for name in (
                'FreeGiftBackgroundTask', 'NativeFreeGiftRoute', 'FreeGiftClickRunner', 'FreeGiftClickScript', 'GameStartResult')]
            jdk = Path(os.environ['JAVA_HOME']) / 'bin'
            result = subprocess.run([str(jdk / 'javac.exe'), '-encoding', 'UTF-8', '-d', str(folder), *paths], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            for case in ('success', 'off', 'redirect', 'timeout', 'no-progress', 'claim-error', 'claim-rejected', 'log-error'):
                with self.subTest(case=case):
                    result = subprocess.run([str(jdk / 'java.exe'), '-cp', str(folder),
                                             'io.github.saycm.huyaplus.FreeGiftBackgroundTest', case], capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, 0, result.stderr)
