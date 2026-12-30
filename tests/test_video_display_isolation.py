"""Replay host configuration changes through the real hooks; keep foreground layout authoritative."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
from test_background_video_policy import STUBS, HARNESS, SOURCE

DISPLAY = r'''
package io.github.saycm.huyaplus;
import android.content.res.Configuration;
import com.duowan.ark.*;
import com.duowan.biz.ui.KiwiBaseActivity;
import com.duowan.kiwi.immersepage.impl.ImmersePageActivity;
import com.duowan.kiwi.ui.utils.OrientationUtil;
public class DisplayIsolationTest extends PolicyTest {
 public static void main(String[] args)throws Throwable {
  String mode=args[0];boolean game=mode.startsWith("game-");if(game)mode=mode.substring(5);
  boolean mediaMissing=mode.startsWith("media-missing-");if(mediaMissing)mode=mode.substring(14);
  ClassLoader loader=DisplayIsolationTest.class.getClassLoader();
  if(mediaMissing)loader=new ClassLoader(loader){
   @Override public Class<?> loadClass(String name)throws ClassNotFoundException{
    if(name.equals("com.duowan.kiwi.immersiveplayer.impl.ui.ImmersiveRichVideoView"))throw new ClassNotFoundException(name);
    return super.loadClass(name);
   }
  };
  try{BackgroundVideoPolicy.install(PolicyTest::hook,loader);}
  catch(IllegalStateException failure){if(!mediaMissing)throw failure;}
  check(BackgroundVideoPolicy.ready()!=mediaMissing,"unexpected media installation state");
  var callback=KiwiBaseActivity.class.getMethod("onConfigurationChanged",Configuration.class);
  Object previousHook=hooks.get(callback);
  BackgroundVideoPolicy.installDisplayIsolation(PolicyTest::hook,loader);
  check(previousHook!=null&&hooks.get(callback)==previousHook,"display guard registered twice");
  if(!game)BackgroundVideoPolicy.arm(7,failures::add);
  KiwiBaseActivity page=game?new com.duowan.kiwi.hyextgame.impl.MiniGameHostActivity():new ImmersePageActivity();
  page.width=540;page.height=1080;
  if(mode.equals("main"))page.displayId=0;
  if(mode.equals("other-display"))page.displayId=8;
  if(mode.startsWith("moved-")){
   invoke(page.getClass().getMethod("onCreate",android.os.Bundle.class),page,new android.os.Bundle());
   page.displayId=mode.equals("moved-main")?0:8;
   invoke(page.getClass().getMethod("onCreate",android.os.Bundle.class),page,new android.os.Bundle());
   check(ryxq.cg6.muted,"moved page lifecycle retained private audio authority");
  }
  KiwiBaseActivity activity=mode.equals("other-activity")?new KiwiBaseActivity():page;
  boolean owned=activity==page&&(page.displayId==7||game&&page.displayId>0);
  if(mode.equals("released")){
   invoke(page.getClass().getMethod("onCreate",android.os.Bundle.class),page,new android.os.Bundle());
   BackgroundVideoPolicy.disarm(7);
  }
  if(mode.equals("disarmed")){BackgroundVideoPolicy.disarm(7);owned=false;}
  if(mode.equals("direct")||mode.equals("wrapped")){
   android.content.Context context=mode.equals("wrapped")?new android.content.ContextWrapper(page):page;
   invoke(ArkValue.class.getMethod("updateScreenValue",android.content.Context.class),null,context);
   check(ArkValue.gScreenWidth==1080&&ArkValue.gScreenHeight==2116,"private dimensions escaped outside configuration callback");return;
  }
  Configuration config=new Configuration();config.orientation=2;config.fontScale=1.3f;
  if(mode.equals("throws"))activity.throwConfig=true;
  if(mode.equals("reentrant")){
   activity.reenter=new KiwiBaseActivity();activity.reenter.displayId=0;
   activity.reenter.width=2160;activity.reenter.height=1080;
  }
  boolean window=mode.equals("multiwindow");
  try{
   if(window)invoke(KiwiBaseActivity.class.getMethod("onMultiWindowModeChanged",boolean.class,Configuration.class),activity,true,config);
   else invoke(KiwiBaseActivity.class.getMethod("onConfigurationChanged",Configuration.class),activity,config);
  }catch(Throwable failure){check(activity.throwConfig,"unexpected configuration exception");}
  check(activity.applied==config&&(window?activity.windows:activity.configurations)==1,"private page configuration handling was skipped");
  if(mode.equals("reentrant")){
   check(ArkValue.gScreenWidth==2160&&ArkValue.gScreenHeight==1080&&OrientationUtil.landscape,"reentrant foreground change was blocked");
   check(ArkUtils.events.size()==4,"reentrant foreground events lost");return;
  }
  int expectedWidth=owned?1080:activity.width,expectedHeight=owned?2116:activity.height;
  check(ArkValue.gScreenWidth==expectedWidth&&ArkValue.gScreenHeight==expectedHeight
   &&ArkValue.gLongSide==Math.max(expectedWidth,expectedHeight)&&ArkValue.gShortSide==Math.min(expectedWidth,expectedHeight),
   "private configuration overwrote shared live screen dimensions");
  check(OrientationUtil.landscape==(!owned&&!window),"private configuration changed global orientation");
  check(ArkUtils.events.size()==(window?(owned?0:1):(owned?1:3)),"private global layout events escaped or unrelated events lost");
  // A later main-display rotation must still update every global field and event.
  KiwiBaseActivity foreground=new KiwiBaseActivity();foreground.displayId=0;foreground.width=2116;foreground.height=1080;
  int before=ArkUtils.events.size();
  invoke(KiwiBaseActivity.class.getMethod("onConfigurationChanged",Configuration.class),foreground,config);
  check(ArkValue.gScreenWidth==2116&&ArkValue.gScreenHeight==1080&&OrientationUtil.landscape
   &&ArkUtils.events.size()==before+3,"private callback scope leaked into foreground rotation");
  check(failures.isEmpty(),"configuration isolation stopped valid playback");
 }
}'''


class DisplayIsolationTests(unittest.TestCase):
    def test_private_configuration_cannot_publish_foreground_layout(self):
        with tempfile.TemporaryDirectory(prefix='video-display-') as tmp:
            files = []
            for name, text in {**STUBS, 'io/github/saycm/huyaplus/PolicyTest.java': HARNESS,
                               'com/duowan/kiwi/hyextgame/impl/MiniGameHostActivity.java':
                               'package com.duowan.kiwi.hyextgame.impl;public class MiniGameHostActivity extends com.duowan.biz.ui.KiwiBaseActivity {}',
                               'io/github/saycm/huyaplus/DisplayIsolationTest.java': DISPLAY}.items():
                path = Path(tmp) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding='utf8')
                files.append(str(path))
            jdk = Path(os.environ['JAVA_HOME']) / 'bin'
            result = subprocess.run([str(jdk / 'javac.exe'), '-encoding', 'UTF-8', '-d', tmp,
                                     str(SOURCE / 'BackgroundVideoPolicy.java'), *files],
                                    capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(result.returncode, 0, result.stderr)
            for case in ['owned', 'main', 'other-display', 'other-activity', 'multiwindow',
                         'throws', 'released', 'disarmed', 'direct', 'wrapped', 'reentrant',
                         'moved-main', 'moved-other', 'game-owned', 'game-main', 'game-other-display',
                         'game-direct', 'game-wrapped', 'game-multiwindow', 'game-throws', 'game-reentrant',
                         'game-media-missing-owned', 'game-media-missing-direct',
                         'game-media-missing-main', 'game-media-missing-reentrant']:
                with self.subTest(case=case):
                    result = subprocess.run([str(jdk / 'java.exe'), '-cp', tmp,
                                             'io.github.saycm.huyaplus.DisplayIsolationTest', case],
                                            capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
                    self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
