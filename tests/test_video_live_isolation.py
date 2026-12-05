"""Background VOD must not take live audio focus or leave reused players muted."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
from test_video_data_saver import DOUBLES
from test_background_video_policy import HARNESS, SOURCE

LIVE = r'''
package io.github.saycm.huyaplus;
import com.duowan.kiwi.immersepage.impl.*;import com.duowan.kiwi.immersiveplayer.impl.ui.*;
import com.duowan.kiwi.hyvideoview.*;import com.duowan.kiwi.videoplayer.kiwiplayer.*;
public class LiveIsolationTest extends PolicyTest {
 public static void main(String[] args)throws Throwable {
  String mode=args[0];BackgroundVideoPolicy.install(PolicyTest::hook,LiveIsolationTest.class.getClassLoader());BackgroundVideoPolicy.arm(7,failures::add);
  ImmersePageActivity activity=new ImmersePageActivity();
  if(mode.startsWith("lifecycle-")){
   if(mode.equals("lifecycle-main"))activity.displayId=0;
   if(mode.equals("lifecycle-other"))activity.displayId=8;
   boolean isolated=activity.displayId==7;
   if(mode.equals("lifecycle-user-muted"))ryxq.dg6.muted=true;
   boolean original=ryxq.dg6.muted;
   activity.throwOnCreate=mode.equals("lifecycle-throws");
   try{invoke(activity.getClass().getMethod("onCreate",android.os.Bundle.class),activity,new android.os.Bundle());}
   catch(Throwable failure){check(activity.throwOnCreate,"unexpected lifecycle failure");}
   check(activity.created==1,"private lifecycle body was blocked");
   check(ryxq.dg6.muted==(isolated?original:true),"private VOD onCreate muted the live controller");
   if(mode.equals("lifecycle-released")){
    BackgroundVideoPolicy.disarm(7);
    invoke(ryxq.dg6.class.getMethod("setMute",boolean.class),new ryxq.dg6(),true);
    int before=ryxq.dg6.changes;
    invoke(activity.getClass().getMethod("onDestroy"),activity);
    check(activity.destroyed==1&&ryxq.dg6.muted&&ryxq.dg6.changes==before,"late private destroy overwrote user mute after display release");return;
   }
   invoke(ryxq.dg6.class.getMethod("setMute",boolean.class),new ryxq.dg6(),false);
   invoke(ryxq.dg6.class.getMethod("setMute",boolean.class),new ryxq.dg6(),true);
   check(ryxq.dg6.muted,"foreground mute or lifecycle scope cleanup broken");return;
  }
  if(mode.startsWith("media-")){
   android.app.Activity host=activity;
   boolean isolated=mode.equals("media-owned")||mode.equals("media-mute-off");
   if(mode.equals("media-foreground"))activity.displayId=0;
   if(mode.equals("media-other-activity"))host=new android.app.Activity();
   if(mode.equals("media-disarmed"))BackgroundVideoPolicy.disarm(7);
   if(mode.equals("media-mute-off"))BackgroundGameAudio.enabled=false;
   var manager=new com.duowan.kiwi.immersiveplayer.impl.presenter.ImmerseMediaManager(host);
   var type=manager.getClass();
   invoke(type.getDeclaredMethod("addMediaCallback"),manager);
   invoke(type.getDeclaredMethod("notifyMute",boolean.class,boolean.class),manager,false,false);
   check(manager.registrations==(isolated?0:1),"hidden page registered global media ownership");
   check(manager.notifications==(isolated?0:1),"hidden page changed shared mute preference");
   check(com.duowan.kiwi.immersiveplayer.impl.presenter.ImmerseMediaManager.liveMuted==!isolated,
    "hidden video muted live audio through global media manager");
   invoke(type.getDeclaredMethod("removeMediaCallback"),manager);
   check(manager.removals==(isolated?0:1),"hidden page altered global media registrations on close");return;
  }
  if(mode.equals("foreground"))activity.displayId=0;if(mode.equals("other-display"))activity.displayId=8;
  if(mode.equals("mute-off"))BackgroundGameAudio.enabled=false;
  android.content.Context context=mode.equals("other-activity")?new android.app.Activity():activity;
  ImmersiveRichVideoView view=new ImmersiveRichVideoView(context);
  invoke(BaseVideoView.class.getMethod("initVideoPlayer",IPlayerConfig.b.class),view,new IPlayerConfig.b());
  if(mode.equals("mounted-private")||mode.equals("mounted-main")){
   var mainActivity=new android.app.Activity();mainActivity.displayId=0;
   var live=new ImmersiveRichVideoView(mainActivity);live.attachedDisplay=new android.view.Display(0);
   invoke(BaseVideoView.class.getMethod("initVideoPlayer",IPlayerConfig.b.class),live,new IPlayerConfig.b());
   invoke(KiwiVideoPlayerProxy.class.getMethod("setVolume",int.class),live.player,73);
   if(mode.equals("mounted-private")){
    // A renderer made with application context is nevertheless attached to the private display.
    var renderer=new android.view.View(new android.content.Context());renderer.attachedDisplay=new android.view.Display(7);
    view.player=new KiwiVideoPlayerProxy(renderer);
    var item=new com.duowan.kiwi.floatingvideo.data.Model.VideoShowItem();
    var low=new com.duowan.HUYA.VideoDefinition("350",435);item.mVideoDefinitions.add(low);
    invoke(com.duowan.kiwi.videocontroller.RichVideoView.class.getMethod("startInner",item.getClass(),ryxq.hu5.class),view,item,new ryxq.hu5(item.mVideoDefinitions,low,item.vid));
    check(view.starts==1,"private renderer with application context was stopped");
    for(int i=0;i<8;i++)BackgroundVideoPolicy.audit(7);
    check(view.player.muted&&view.player.volume==0,"private renderer escaped mute during concurrent playback");
    invoke(KiwiVideoPlayerProxy.class.getMethod("t"),view.player);
    check(view.player.focusRequests==0,"private renderer claimed foreground audio focus");
   }else{
    // A pooled view keeps its old Activity context after attaching to the main display.
    view.attachedDisplay=new android.view.Display(0);
    invoke(KiwiVideoPlayerProxy.class.getMethod("mute",boolean.class),view.player,false);
    check(!view.player.muted,"old private context overrode the actual main display");
    invoke(KiwiVideoPlayerProxy.class.getMethod("t"),view.player);
    check(view.player.focusRequests==1,"main-display player lost audio focus due to stale context");
   }
   invoke(KiwiVideoPlayerProxy.class.getMethod("t"),live.player);
   check(!live.player.muted&&live.player.volume==73&&live.player.focusRequests==1,"concurrent live audio changed");
   check(failures.isEmpty(),"normal simultaneous playback stopped background task");return;
  }
  if(mode.startsWith("pending-")){
   android.app.Activity live=new android.app.Activity();live.displayId=0;
   var foreground=new ImmersiveRichVideoView(live);
   var player=view.player;
   player.container=null;
   var item=new com.duowan.kiwi.floatingvideo.data.Model.VideoShowItem();
   var low=new com.duowan.HUYA.VideoDefinition("350",435);item.mVideoDefinitions.add(low);
   var start=com.duowan.kiwi.videocontroller.RichVideoView.class.getMethod("startInner",item.getClass(),ryxq.hu5.class);
   invoke(start,view,item,new ryxq.hu5(item.mVideoDefinitions,low,item.vid));
   check(view.starts==0&&failures.isEmpty(),"temporarily null container falsely reported a foreground ownership change");
   if(mode.equals("pending-timeout")){
    android.os.Handler.advance(3100);
    check(view.starts==0&&failures.size()==1&&failures.get(0).contains("容器未就绪"),"unbound player was played or timed out with wrong diagnosis");return;
   }
   if(mode.equals("pending-disarm"))BackgroundVideoPolicy.disarm(7);
   if(mode.equals("pending-foreground")){
    player.container=foreground;foreground.player=player;
    invoke(KiwiVideoPlayerProxy.class.getMethod("mute",boolean.class),player,false);
    invoke(KiwiVideoPlayerProxy.class.getMethod("setVolume",int.class),player,73);
   }else player.container=view;
   if(mode.equals("pending-replaced-player"))view.player=new KiwiVideoPlayerProxy(view);
   android.os.Handler.advance(200);
   if(mode.equals("pending-disarm")||mode.equals("pending-replaced-player")){
    check(view.starts==0,"obsolete delayed start was replayed");return;
   }
   if(mode.equals("pending-foreground")){
    check(view.starts==0&&!failures.isEmpty(),"real foreground owner was not protected");
    check(!player.muted&&player.volume==73,"ownership wait muted the foreground player");return;
   }
   check(view.starts==1&&player.muted&&player.volume==0&&failures.isEmpty(),"valid delayed binding did not resume silently");return;
  }
  if(mode.startsWith("stale-")){
   android.app.Activity live=new android.app.Activity();live.displayId=0;
   var foreground=new ImmersiveRichVideoView(live);
   var player=view.player;
   player.container=foreground;foreground.player=player;
   invoke(KiwiVideoPlayerProxy.class.getMethod("mute",boolean.class),player,false);
   invoke(KiwiVideoPlayerProxy.class.getMethod("setVolume",int.class),player,73);
   if(mode.equals("stale-audit")){
    var item=new com.duowan.kiwi.floatingvideo.data.Model.VideoShowItem();
    var low=new com.duowan.HUYA.VideoDefinition("350",435);item.mVideoDefinitions.add(low);
    var field=BackgroundVideoPolicy.class.getDeclaredField("currentView");field.setAccessible(true);
    field.set(null,new java.lang.ref.WeakReference<>(view));
    field=BackgroundVideoPolicy.class.getDeclaredField("currentSource");field.setAccessible(true);
    field.set(null,new ryxq.hu5(item.mVideoDefinitions,low,item.vid));
    BackgroundVideoPolicy.audit(7);
   }else if(mode.equals("stale-setter")){
    invoke(BaseVideoView.class.getMethod("setVolume",int.class),view,0);
    invoke(BaseVideoView.class.getMethod("mute",boolean.class),view,true);
   }else{
    var item=new com.duowan.kiwi.floatingvideo.data.Model.VideoShowItem();
    var low=new com.duowan.HUYA.VideoDefinition("350",435);item.mVideoDefinitions.add(low);
    invoke(com.duowan.kiwi.videocontroller.RichVideoView.class.getMethod("startInner",item.getClass(),ryxq.hu5.class),view,item,new ryxq.hu5(item.mVideoDefinitions,low,item.vid));
    check(view.starts==0,"stale background view played through foreground player");
   }
   check(!player.muted&&player.volume==73,"stale background window muted foreground player");
   BackgroundVideoPolicy.disarm(7);
   check(!player.muted&&player.volume==73,"cleanup overwrote foreground sound settings");return;
  }
  boolean owned=activity.displayId==7&&!mode.equals("other-activity");
  if(mode.startsWith("reuse-")){
   check(view.player.muted&&view.player.volume==0,"initial background mute missing");
   android.app.Activity live=new android.app.Activity();live.displayId=mode.equals("reuse-other")?8:0;view.context=live;owned=false;
  }
  if(mode.equals("released")){BackgroundVideoPolicy.disarm(7);owned=false;}
  if(mode.equals("reuse-setter")){
   invoke(KiwiVideoPlayerProxy.class.getMethod("setVolume",int.class),view.player,73);
   check(!view.player.muted&&view.player.volume==73,"foreground setter inherited background mute");return;
  }
  invoke(KiwiVideoPlayerProxy.class.getMethod("t"),view.player);
  check(view.player.focusRequests==(owned?0:1),"focus request crossed background/foreground boundary");
  if(mode.startsWith("reuse-"))check(!view.player.muted&&view.player.volume==100,"foreground player kept background audio state");
  if(owned&&BackgroundGameAudio.enabled)check(view.player.muted&&view.player.volume==0,"blocking focus unmuted hidden video");
  check(failures.isEmpty(),"focus isolation stopped valid playback");
 }
}'''


class LiveIsolationTests(unittest.TestCase):
    def test_focus_and_reused_player_audio_are_scoped(self):
        with tempfile.TemporaryDirectory(prefix='video-live-') as tmp:
            files=[]
            for name,text in {**DOUBLES,'io/github/saycm/huyaplus/PolicyTest.java':HARNESS,
                              'io/github/saycm/huyaplus/LiveIsolationTest.java':LIVE}.items():
                p=Path(tmp)/name;p.parent.mkdir(parents=True,exist_ok=True)
                p.write_text(text,encoding='utf8');files.append(str(p))
            jdk=Path(os.environ['JAVA_HOME'])/'bin'
            result=subprocess.run([str(jdk/'javac.exe'),'-encoding','UTF-8','-d',tmp,
                                   str(SOURCE/'BackgroundVideoPolicy.java'),*files],capture_output=True,
                                  text=True,creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(result.returncode,0,result.stderr)
            for case in ['lifecycle-owned','lifecycle-main','lifecycle-other','lifecycle-user-muted','lifecycle-released','lifecycle-throws','pending-bind','pending-timeout','pending-disarm','pending-foreground','pending-replaced-player','owned','mute-off','foreground','other-display','other-activity',
                         'reuse-main','reuse-other','reuse-setter','released',
                         'stale-audit','stale-setter','stale-start',
                         'mounted-private','mounted-main',
                         'media-owned','media-mute-off','media-foreground','media-other-activity','media-disarmed']:
                with self.subTest(case=case):
                    result=subprocess.run([str(jdk/'java.exe'),'-cp',tmp,
                                           'io.github.saycm.huyaplus.LiveIsolationTest',case],
                                          capture_output=True,text=True,
                                          creationflags=subprocess.CREATE_NO_WINDOW)
                    self.assertEqual(result.returncode,0,result.stderr)


if __name__=='__main__':unittest.main()
