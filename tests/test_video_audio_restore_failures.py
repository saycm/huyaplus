"""Foreground audio settings remain authoritative after a partial restore fails."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

from test_video_data_saver import DOUBLES
from test_background_video_policy import HARNESS, SOURCE


PROXY = r'''
package com.duowan.kiwi.videoplayer.kiwiplayer;
public class KiwiVideoPlayerProxy {
 public android.view.View container;public Object K;public boolean muted;
 public int volume=100,i0=100,focusRequests,failVolume,failMute;
 public KiwiVideoPlayerProxy(android.view.View view){container=view;}
 public android.view.View getContainer(){return container;}
 public void mute(boolean value){
  if(failMute>0){failMute--;throw new IllegalStateException("temporary mute failure");}
  muted=value;
 }
 public void setVolume(int value){
  if(failVolume>0){failVolume--;throw new IllegalStateException("temporary volume failure");}
  volume=i0=value;
 }
 public boolean isMute(){return muted;}
 public void t(){focusRequests++;}
 public void preload(ryxq.hu5 source){}
 public void preload(ryxq.hu5 source,boolean flag){}
}
'''

RESTORE = r'''
package io.github.saycm.huyaplus;
import android.app.Activity;
import com.duowan.kiwi.immersepage.impl.ImmersePageActivity;
import com.duowan.kiwi.immersiveplayer.impl.ui.ImmersiveRichVideoView;
import com.duowan.kiwi.hyvideoview.BaseVideoView;
import com.duowan.kiwi.videoplayer.kiwiplayer.*;
public class AudioRestoreFailureTest extends PolicyTest {
 public static void main(String[] args)throws Throwable {
  BackgroundVideoPolicy.install(PolicyTest::hook,AudioRestoreFailureTest.class.getClassLoader());
  BackgroundVideoPolicy.arm(7,failures::add);
  ImmersiveRichVideoView view=new ImmersiveRichVideoView(new ImmersePageActivity());
  invoke(BaseVideoView.class.getMethod("initVideoPlayer",IPlayerConfig.b.class),view,new IPlayerConfig.b());
  KiwiVideoPlayerProxy player=view.player;
  check(player.muted&&player.volume==0,"test requires an owned, muted background player");
  Activity foreground=new Activity();foreground.displayId=0;view.context=foreground;
  boolean volumeCase=args[0].equals("volume");
  if(volumeCase){
   player.failMute=1;
   invoke(KiwiVideoPlayerProxy.class.getMethod("setVolume",int.class),player,73);
   check(player.failMute==0,"test did not exercise the failed mute restoration");
   check(player.volume==73,"foreground volume setter did not complete");
  }else{
   player.failVolume=1;
   invoke(KiwiVideoPlayerProxy.class.getMethod("mute",boolean.class),player,true);
   check(player.failVolume==0,"test did not exercise the failed volume restoration");
   check(player.muted,"foreground mute setter did not complete");
  }
  invoke(KiwiVideoPlayerProxy.class.getMethod("t"),player);
  check(player.focusRequests==1,"foreground focus request was suppressed");
  if(volumeCase){
   check(!player.muted,"failed mute restoration was not retried");
   check(player.volume==73,"restoration retry overwrote foreground volume 73");
  }else{
   check(player.volume==100,"failed volume restoration was not retried");
   check(player.muted,"restoration retry overwrote foreground mute true");
  }
  BackgroundVideoPolicy.disarm(7);
  check(player.volume==(volumeCase?73:100)&&player.muted==!volumeCase,
   "global disarm replayed an obsolete foreground audio snapshot");
  check(failures.isEmpty(),"foreground audio restoration stopped the background task");
 }
}
'''


class AudioRestoreFailureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory(prefix='audio-restore-failures-')
        cls.addClassCleanup(directory.cleanup)
        cls.folder = directory.name
        stubs = {
            **DOUBLES,
            'com/duowan/kiwi/videoplayer/kiwiplayer/KiwiVideoPlayerProxy.java': PROXY,
            'io/github/saycm/huyaplus/PolicyTest.java': HARNESS,
            'io/github/saycm/huyaplus/AudioRestoreFailureTest.java': RESTORE,
        }
        files = []
        for name, text in stubs.items():
            path = Path(cls.folder) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf8')
            files.append(str(path))
        cls.jdk = Path(os.environ['JAVA_HOME']) / 'bin'
        result = subprocess.run(
            [str(cls.jdk / 'javac.exe'), '-encoding', 'UTF-8', '-d', cls.folder,
             str(SOURCE / 'BackgroundVideoPolicy.java'), *files],
            capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode != 0:
            raise AssertionError(result.stdout + result.stderr)

    def run_case(self, case):
        result = subprocess.run(
            [str(self.jdk / 'java.exe'), '-cp', self.folder,
             'io.github.saycm.huyaplus.AudioRestoreFailureTest', case],
            capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_foreground_volume_survives_failed_unmute_and_retry(self):
        self.run_case('volume')

    def test_foreground_mute_survives_failed_volume_restore_and_retry(self):
        self.run_case('mute')


if __name__ == '__main__':
    unittest.main()
