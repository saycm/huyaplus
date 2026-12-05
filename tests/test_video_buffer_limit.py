"""Bound buffering only for the owned native VOD renderer, restoring pooled configs."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from test_video_data_saver import DOUBLES
from test_background_video_policy import SOURCE, HARNESS

NATIVE = '''package com.duowan.kiwi.videoplayer.kiwiplayer;
public class KiwiHYVideoPlayer {
 public enum StartType {DEFAULT_START}
 public android.view.View x;public fixture.VodPlayer u=new fixture.VodPlayer();
 public KiwiHYVideoPlayer(android.content.Context c){x=new android.view.View(c);}
 public void O0(StartType t,boolean b){}
}'''
HARNESS_BUFFER = r'''
package io.github.saycm.huyaplus;
import com.duowan.kiwi.immersepage.impl.*;import com.duowan.kiwi.videoplayer.kiwiplayer.*;
public class BufferTest extends PolicyTest {
 public static void main(String[] args)throws Throwable {
  String mode=args[0];BackgroundVideoPolicy.install(PolicyTest::hook,BufferTest.class.getClassLoader());BackgroundVideoPolicy.arm(7,failures::add);
  ImmersePageActivity activity=new ImmersePageActivity();if(mode.equals("main"))activity.displayId=0;if(mode.equals("other"))activity.displayId=8;
  android.content.Context c=mode.equals("wrong-activity")?new android.app.Activity():activity;
  KiwiHYVideoPlayer player=new KiwiHYVideoPlayer(c);
  if(mode.equals("mute-off"))BackgroundGameAudio.enabled=false;
  com.duowan.kiwi.immersiveplayer.impl.ui.ImmersiveRichVideoView owner=new com.duowan.kiwi.immersiveplayer.impl.ui.ImmersiveRichVideoView(c);
  invoke(com.duowan.kiwi.hyvideoview.BaseVideoView.class.getMethod("initVideoPlayer",IPlayerConfig.b.class),owner,new IPlayerConfig.b());owner.player.K=player;
  if(mode.equals("disarmed"))BackgroundVideoPolicy.disarm(7);
  if(mode.equals("smaller"))player.u.config.maximum=1500;
  boolean owned=activity.displayId==7&&!mode.equals("wrong-activity")&&!mode.equals("disarmed");
  if(mode.equals("missing-layout"))player.x=null;
  if(mode.equals("renderer-wrapper"))player.x=new android.view.View(new android.content.Context());
  if(mode.equals("unlinked")){owner.player.K=new Object();owned=false;}
  invoke(KiwiHYVideoPlayer.class.getMethod("O0",KiwiHYVideoPlayer.StartType.class,boolean.class),player,KiwiHYVideoPlayer.StartType.DEFAULT_START,false);
  check(player.u.config.maximum==(owned?(mode.equals("smaller")?1500:3000):-1),"buffer cap crossed scope or missing");
  if(mode.equals("replaced-core")){
   owner.player.K=new Object();
   invoke(KiwiHYVideoPlayer.class.getMethod("O0",KiwiHYVideoPlayer.StartType.class,boolean.class),player,KiwiHYVideoPlayer.StartType.DEFAULT_START,false);
   check(player.u.config.maximum==-1,"detached core kept old limit");return;
  }
  if(mode.startsWith("reuse-")){
   ImmersePageActivity foreground=new ImmersePageActivity();foreground.displayId=mode.equals("reuse-main")?0:8;owner.context=foreground;
   invoke(KiwiHYVideoPlayer.class.getMethod("O0",KiwiHYVideoPlayer.StartType.class,boolean.class),player,KiwiHYVideoPlayer.StartType.DEFAULT_START,false);
   check(player.u.config.maximum==-1,"reused foreground/other-display config still capped");return;
  }
  if(owned){invoke(KiwiHYVideoPlayer.class.getMethod("O0",KiwiHYVideoPlayer.StartType.class,boolean.class),player,KiwiHYVideoPlayer.StartType.DEFAULT_START,false);BackgroundVideoPolicy.disarm(7);check(player.u.config.maximum==(mode.equals("smaller")?1500:-1),"pooled buffer config not restored");}
 }
}'''


class VideoBufferTests(unittest.TestCase):
    def test_scoped_cap_and_restore(self):
        stubs={**DOUBLES,
               'com/duowan/kiwi/videoplayer/kiwiplayer/KiwiHYVideoPlayer.java': NATIVE,
               'com/huya/sdk/newapi/HYPlayer/HYVodStreamConfig.java': '''package com.huya.sdk.newapi.HYPlayer;public class HYVodStreamConfig {public int maximum=-1;public int getMaxCacheTimeInMs(){return maximum;}public void setMaxCacheTimeInMs(int value){maximum=value;}}''',
               'fixture/VodPlayer.java': '''package fixture;public class VodPlayer {public final com.huya.sdk.newapi.HYPlayer.HYVodStreamConfig config=new com.huya.sdk.newapi.HYPlayer.HYVodStreamConfig();public Object getStreamConfig(){return config;}}''',
               'io/github/saycm/huyaplus/PolicyTest.java': HARNESS,
               'io/github/saycm/huyaplus/BufferTest.java': HARNESS_BUFFER}
        with tempfile.TemporaryDirectory(prefix='video-buffer-') as tmp:
            files=[]
            for name,text in stubs.items():
                p=Path(tmp)/name;p.parent.mkdir(parents=True,exist_ok=True)
                p.write_text(text,encoding='utf8');files.append(str(p))
            jdk=Path(os.environ['JAVA_HOME'])/'bin'
            r=subprocess.run([str(jdk/'javac.exe'),'-encoding','UTF-8','-d',tmp,str(SOURCE/'BackgroundVideoPolicy.java'),*files],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(r.returncode,0,r.stderr)
            for case in ['owned','smaller','main','other','wrong-activity','disarmed','missing-layout','renderer-wrapper','unlinked','reuse-main','reuse-other','mute-off','replaced-core']:
                with self.subTest(case=case):
                    r=subprocess.run([str(jdk/'java.exe'),'-cp',tmp,'io.github.saycm.huyaplus.BufferTest',case],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
                    self.assertEqual(r.returncode,0,r.stderr)


if __name__=='__main__':unittest.main()
