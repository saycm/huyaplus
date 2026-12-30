"""Exercise the actual API102 policy hooks with isolated Android/player doubles."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'
STUBS = {
'io/github/saycm/huyaplus/BackgroundGameAudio.java': 'package io.github.saycm.huyaplus;public class BackgroundGameAudio {public static boolean enabled=true;public static boolean muteEnabled(){return enabled;}}',
'android/content/Context.java': 'package android.content;public class Context {}',
'android/content/ContextWrapper.java': 'package android.content;public class ContextWrapper extends Context {public Context base;public ContextWrapper(Context c){base=c;}public Context getBaseContext(){return base;}}',
'android/view/Display.java': 'package android.view;public class Display {public int id;public Display(int i){id=i;}public int getDisplayId(){return id;}}',
'android/view/WindowManager.java': 'package android.view;public class WindowManager {public int id;public WindowManager(int i){id=i;}public Display getDefaultDisplay(){return new Display(id);}}',
'android/app/Activity.java': 'package android.app;public class Activity extends android.content.Context {public int displayId=7;public android.view.WindowManager getWindowManager(){return new android.view.WindowManager(displayId);}}',
'android/view/View.java': 'package android.view;public class View {public android.content.Context context;public Display attachedDisplay;public View(android.content.Context c){context=c;}public android.content.Context getContext(){return context;}public Display getDisplay(){return attachedDisplay;}}',
'android/util/Log.java': 'package android.util;public class Log {public static int i(String a,String b){return 0;}}',
'io/github/libxposed/api/XposedModule.java': '''package io.github.libxposed.api;
public class XposedModule {public enum ExceptionMode {PASSTHROUGH}public interface Hooker {Object intercept(Chain c)throws Throwable;}public interface Chain {Object getThisObject();Object getArg(int i);java.util.List<Object> getArgs();Object proceed()throws Throwable;Object proceed(Object[] a)throws Throwable;}public interface HookBuilder {HookBuilder setExceptionMode(ExceptionMode m);Object intercept(Hooker h);}}''',
'com/duowan/kiwi/immersepage/impl/ImmersePageActivity.java': 'package com.duowan.kiwi.immersepage.impl;public class ImmersePageActivity extends android.app.Activity {}',
'com/duowan/HUYA/VideoDefinition.java': '''package com.duowan.HUYA;public class VideoDefinition {public String sDefinition,sUrl="https://fixture/video",sM3u8="",sWidth="",sHeight="";public java.util.ArrayList<Object> vStreamInfo=new java.util.ArrayList<>();public int iBitRate;public VideoDefinition(String d,int b){sDefinition=d;iBitRate=b;}}''',
'com/duowan/kiwi/floatingvideo/data/Model.java': '''package com.duowan.kiwi.floatingvideo.data;public class Model {public static class VideoShowItem {public long vid=100;public java.util.List<com.duowan.HUYA.VideoDefinition> mVideoDefinitions=new java.util.ArrayList<>();}}''',
'ryxq/hu5.java': '''package ryxq;import com.duowan.HUYA.VideoDefinition;public class hu5 {public java.util.List<VideoDefinition> definitions;public VideoDefinition selected;public long vid;public hu5(java.util.List<VideoDefinition> ds,VideoDefinition d,long v){definitions=ds;selected=d;vid=v;}public String getDefinition(){return selected.sDefinition;}}''',
'com/duowan/kiwi/videoplayer/kiwiplayer/IPlayerConfig.java': 'package com.duowan.kiwi.videoplayer.kiwiplayer;public interface IPlayerConfig {public class b {}}',
'com/duowan/kiwi/videoplayer/kiwiplayer/KiwiVideoPlayerProxy.java': '''package com.duowan.kiwi.videoplayer.kiwiplayer;public class KiwiVideoPlayerProxy {public android.view.View container;public boolean muted;public int volume=100,i0=100;public KiwiVideoPlayerProxy(android.view.View v){container=v;}public android.view.View getContainer(){return container;}public void mute(boolean b){muted=b;}public void setVolume(int v){volume=i0=v;}public void preload(ryxq.hu5 u){}public void preload(ryxq.hu5 u,boolean b){}public boolean isMute(){return muted;}}''',
'com/duowan/kiwi/hyvideoview/BaseVideoView.java': '''package com.duowan.kiwi.hyvideoview;import com.duowan.kiwi.videoplayer.kiwiplayer.*;public class BaseVideoView extends android.view.View {public KiwiVideoPlayerProxy player;public boolean muteFlag;public int starts,preloads;public ryxq.hu5 source;public BaseVideoView(android.content.Context c){super(c);}public void initVideoPlayer(IPlayerConfig.b c){player=new KiwiVideoPlayerProxy(this);}public KiwiVideoPlayerProxy getIVideoPlayer(){return player;}public void mute(boolean b){muteFlag=b;if(player!=null)player.mute(b);}public void setMute(boolean b){mute(b);}public void setMute(boolean b,boolean other){mute(b);}public void setVolume(int v){if(player!=null)player.setVolume(v);}public void updateSourceAndPlay(boolean b,ryxq.hu5 u){source=u;starts++;}public void updateSourceAndPlay(boolean b,ryxq.hu5 u,long p){source=u;starts++;}public void preload(ryxq.hu5 u,boolean b){source=u;preloads++;}}''',
'com/duowan/kiwi/videocontroller/RichVideoView.java': '''package com.duowan.kiwi.videocontroller;public class RichVideoView extends com.duowan.kiwi.hyvideoview.BaseVideoView {public RichVideoView(android.content.Context c){super(c);}public void startInner(com.duowan.kiwi.floatingvideo.data.Model.VideoShowItem i,ryxq.hu5 u){source=u;starts++;}}''',
'com/duowan/kiwi/immersiveplayer/impl/ui/ImmersiveRichVideoView.java': '''package com.duowan.kiwi.immersiveplayer.impl.ui;public class ImmersiveRichVideoView extends com.duowan.kiwi.videocontroller.RichVideoView {public ImmersiveRichVideoView(android.content.Context c){super(c);}public void start(com.duowan.kiwi.floatingvideo.data.Model.VideoShowItem i,ryxq.hu5 u){try{if(player==null)io.github.saycm.huyaplus.PolicyTest.invoke(com.duowan.kiwi.hyvideoview.BaseVideoView.class.getMethod("initVideoPlayer",com.duowan.kiwi.videoplayer.kiwiplayer.IPlayerConfig.b.class),this,new com.duowan.kiwi.videoplayer.kiwiplayer.IPlayerConfig.b());io.github.saycm.huyaplus.PolicyTest.invoke(com.duowan.kiwi.videocontroller.RichVideoView.class.getMethod("startInner",com.duowan.kiwi.floatingvideo.data.Model.VideoShowItem.class,ryxq.hu5.class),this,i,u);}catch(Throwable e){throw new RuntimeException(e);}}}''',
'com/duowan/kiwi/immersiveplayer/impl/ui/VideoViewContainer.java': '''package com.duowan.kiwi.immersiveplayer.impl.ui;public class VideoViewContainer {public static ryxq.hu5 getKUrl(com.duowan.kiwi.floatingvideo.data.Model.VideoShowItem i,android.app.Activity a,int p){return new ryxq.hu5(i.mVideoDefinitions,i.mVideoDefinitions.get(0),i.vid);}}''',
}
STUBS.update({
'com/duowan/kiwi/immersiveplayer/impl/presenter/ImmerseMediaManager.java': '''package com.duowan.kiwi.immersiveplayer.impl.presenter;
public class ImmerseMediaManager {
 private android.app.Activity curActivity;public int registrations,notifications,removals;
 public static boolean liveMuted;
 public ImmerseMediaManager(android.app.Activity activity){curActivity=activity;}
 public void addMediaCallback(){registrations++;}
 public void removeMediaCallback(){removals++;}
 public void notifyMute(boolean mute,boolean fromMediaManager){notifications++;if(!fromMediaManager)liveMuted=!mute;}
}''',
'com/duowan/kiwi/videoplayer/kiwiplayer/KiwiHYVideoPlayer.java': 'package com.duowan.kiwi.videoplayer.kiwiplayer;public class KiwiHYVideoPlayer {public enum StartType {DEFAULT_START}public android.view.View x;public Object u;public void O0(StartType type,boolean replay){}}',
'com/huya/sdk/newapi/HYPlayer/HYVodStreamConfig.java': 'package com.huya.sdk.newapi.HYPlayer;public class HYVodStreamConfig {public int getMaxCacheTimeInMs(){return -1;}public void setMaxCacheTimeInMs(int ms){}}',
'android/os/Build.java': 'package android.os;public class Build {public static class VERSION {public static int SDK_INT=29;}}',
'android/media/MediaFormat.java': 'package android.media;public class MediaFormat {public static MediaFormat createVideoFormat(String m,int w,int h){return new MediaFormat();}}',
'android/media/MediaCodecList.java': 'package android.media;public class MediaCodecList {public static final int REGULAR_CODECS=0;public MediaCodecList(int n){}public MediaCodecInfo[] getCodecInfos(){return new MediaCodecInfo[0];}}',
'android/media/MediaCodecInfo.java': 'package android.media;public class MediaCodecInfo {public boolean isEncoder(){return false;}public boolean isHardwareAccelerated(){return true;}public String getName(){return "OMX.fixture.hevc";}public String[] getSupportedTypes(){return new String[]{"video/hevc"};}public CodecCapabilities getCapabilitiesForType(String t){return new CodecCapabilities();}public static class CodecCapabilities {public boolean isFormatSupported(MediaFormat f){return true;}}}',
})
STUBS['com/duowan/kiwi/videoplayer/kiwiplayer/KiwiVideoPlayerProxy.java']=STUBS['com/duowan/kiwi/videoplayer/kiwiplayer/KiwiVideoPlayerProxy.java'].replace('public android.view.View container;', 'public android.view.View container;public Object K;')
STUBS['com/duowan/kiwi/videoplayer/kiwiplayer/KiwiVideoPlayerProxy.java']=STUBS['com/duowan/kiwi/videoplayer/kiwiplayer/KiwiVideoPlayerProxy.java'].replace('public Object K;', 'public Object K;public int focusRequests;public void t(){focusRequests++;}')
STUBS['android/os/Bundle.java'] = 'package android.os;public class Bundle {}'
STUBS['ryxq/cg6.java'] = """package ryxq;public class cg6 {
 public static boolean muted;public static int changes;
 public void setMute(boolean value){muted=value;changes++;}
 public void setMute(boolean value,boolean reason){setMute(value);}
 public void startMedia(){} public void stopMedia(){}
}"""
STUBS['android/content/res/Configuration.java'] = 'package android.content.res;public class Configuration {public int orientation=1;public float fontScale=1f;}'
STUBS['android/app/Activity.java'] = STUBS['android/app/Activity.java'].replace('public int displayId=7;', 'public int displayId=7,width=1080,height=2116;')
STUBS['com/duowan/ark/ArkValue.java'] = '''package com.duowan.ark;public class ArkValue {
 public static int gScreenWidth=1080,gScreenHeight=2116,gLongSide=2116,gShortSide=1080;
 public static void updateScreenValue(android.content.Context context){
  while(context instanceof android.content.ContextWrapper)context=((android.content.ContextWrapper)context).getBaseContext();
  android.app.Activity activity=(android.app.Activity)context;gScreenWidth=activity.width;gScreenHeight=activity.height;
  gLongSide=Math.max(gScreenWidth,gScreenHeight);gShortSide=Math.min(gScreenWidth,gScreenHeight);
 }
}'''
STUBS['com/duowan/ark/ArkUtils.java'] = '''package com.duowan.ark;public class ArkUtils {
 public static java.util.List<Object> events=new java.util.ArrayList<>();public static void send(Object event){events.add(event);}
}'''
STUBS['com/duowan/kiwi/ui/utils/OrientationUtil.java'] = '''package com.duowan.kiwi.ui.utils;public class OrientationUtil {
 public static boolean landscape;public static void setScreenOrientation(boolean value){landscape=value;}
}'''
STUBS['com/duowan/biz/ui/NotifyFreeformCheck.java'] = 'package com.duowan.biz.ui;public class NotifyFreeformCheck {}'
STUBS['com/duowan/kiwi/event/ConfigurationChangedEvent.java'] = 'package com.duowan.kiwi.event;public class ConfigurationChangedEvent {}'
# Replay the process-wide side effects observed in Huya 13.5.x's base Activity.
STUBS['com/duowan/biz/ui/KiwiBaseActivity.java'] = '''package com.duowan.biz.ui;
import com.duowan.ark.*;import io.github.saycm.huyaplus.PolicyTest;import android.content.res.Configuration;
public class KiwiBaseActivity extends android.app.Activity {
 public int configurations,windows;public Configuration applied;public boolean throwConfig;public KiwiBaseActivity reenter;
 public void onConfigurationChanged(Configuration config)throws Throwable {
  PolicyTest.invoke(ArkUtils.class.getMethod("send",Object.class),null,new NotifyFreeformCheck());
  PolicyTest.invoke(ArkUtils.class.getMethod("send",Object.class),null,new com.duowan.kiwi.event.ConfigurationChangedEvent());
  PolicyTest.invoke(ArkUtils.class.getMethod("send",Object.class),null,"unrelated");
  PolicyTest.invoke(ArkValue.class.getMethod("updateScreenValue",android.content.Context.class),null,this);
  PolicyTest.invoke(com.duowan.kiwi.ui.utils.OrientationUtil.class.getMethod("setScreenOrientation",boolean.class),null,config.orientation==2);
  applied=config;configurations++;
  if(reenter!=null){Configuration next=new Configuration();next.orientation=2;PolicyTest.invoke(KiwiBaseActivity.class.getMethod("onConfigurationChanged",Configuration.class),reenter,next);}
  if(throwConfig)throw new IllegalStateException("configuration failure");
 }
 public void onMultiWindowModeChanged(boolean inMultiWindow,Configuration config)throws Throwable {
  applied=config;windows++;
  PolicyTest.invoke(ArkValue.class.getMethod("updateScreenValue",android.content.Context.class),null,this);
  PolicyTest.invoke(ArkUtils.class.getMethod("send",Object.class),null,new NotifyFreeformCheck());
 }
}'''
STUBS['com/duowan/kiwi/immersepage/impl/ImmersePageActivity.java'] = """package com.duowan.kiwi.immersepage.impl;
public class ImmersePageActivity extends com.duowan.biz.ui.KiwiBaseActivity {
 public int created,destroyed;public boolean throwOnCreate;
 public void onCreate(android.os.Bundle state)throws Throwable {
  created++;io.github.saycm.huyaplus.PolicyTest.invoke(ryxq.cg6.class.getMethod("setMute",boolean.class),new ryxq.cg6(),true);
  if(throwOnCreate)throw new IllegalStateException("lifecycle failure");
 }
 public void onDestroy()throws Throwable {
  destroyed++;io.github.saycm.huyaplus.PolicyTest.invoke(ryxq.cg6.class.getMethod("setMute",boolean.class,boolean.class),new ryxq.cg6(),false,false);
 }
}"""

from test_video_automation import STUBS as COORDINATOR_STUBS
for android_clock in ('android/os/Handler.java', 'android/os/Looper.java', 'android/os/SystemClock.java'):
    STUBS[android_clock] = COORDINATOR_STUBS[android_clock]

STUBS['com/duowan/kiwi/hyvideoview/BaseVideoView.java']=STUBS['com/duowan/kiwi/hyvideoview/BaseVideoView.java'].replace('player=new KiwiVideoPlayerProxy(this);','''player=new KiwiVideoPlayerProxy(this);if(io.github.saycm.huyaplus.PolicyTest.initSetters)try{io.github.saycm.huyaplus.PolicyTest.invoke(KiwiVideoPlayerProxy.class.getMethod("mute",boolean.class),player,false);io.github.saycm.huyaplus.PolicyTest.invoke(KiwiVideoPlayerProxy.class.getMethod("setVolume",int.class),player,73);}catch(Throwable e){throw new RuntimeException(e);}''')
STUBS['com/duowan/kiwi/hyvideoview/BaseVideoView.java']=STUBS['com/duowan/kiwi/hyvideoview/BaseVideoView.java'].replace('player=new KiwiVideoPlayerProxy(this);','if(io.github.saycm.huyaplus.PolicyTest.emptyInit){player=null;return;}player=new KiwiVideoPlayerProxy(this);')
STUBS['com/duowan/kiwi/videoplayer/kiwiplayer/KiwiVideoPlayerProxy.java']=STUBS['com/duowan/kiwi/videoplayer/kiwiplayer/KiwiVideoPlayerProxy.java'].replace('muted=b;', 'muted=b&&!io.github.saycm.huyaplus.PolicyTest.refuseMute;').replace('volume=i0=v;', 'if(io.github.saycm.huyaplus.PolicyTest.volumeThrows)throw new IllegalStateException();volume=i0=v;')
STUBS['com/duowan/kiwi/hyvideoview/BaseVideoView.java']=STUBS['com/duowan/kiwi/hyvideoview/BaseVideoView.java'].replace('player=new KiwiVideoPlayerProxy(this);','player=new KiwiVideoPlayerProxy(this);if(io.github.saycm.huyaplus.PolicyTest.unboundInit)player.container=null;')
HARNESS = r'''
package io.github.saycm.huyaplus;
import java.lang.reflect.*;import java.util.*;import io.github.libxposed.api.XposedModule.*;
import com.duowan.kiwi.immersepage.impl.*;import com.duowan.kiwi.immersiveplayer.impl.ui.*;
import com.duowan.kiwi.hyvideoview.*;import com.duowan.kiwi.videoplayer.kiwiplayer.*;
import com.duowan.HUYA.*;import com.duowan.kiwi.floatingvideo.data.Model.VideoShowItem;
public class PolicyTest {
 public static boolean initSetters,emptyInit,unboundInit,refuseMute,volumeThrows;
 static final Map<Executable,Hooker> hooks=new HashMap<>();static final List<String> failures=new ArrayList<>();
 static HookBuilder hook(Executable e){return new HookBuilder(){public HookBuilder setExceptionMode(ExceptionMode m){return this;}public Object intercept(Hooker h){hooks.put(e,h);return null;}};}
 public static Object invoke(Method m,Object target,Object...args)throws Throwable {Hooker h=hooks.get(m);Chain c=new Chain(){public Object getThisObject(){return target;}public Object getArg(int i){return args[i];}public List<Object> getArgs(){return Arrays.asList(args);}public Object proceed()throws Throwable{return proceed(args);}public Object proceed(Object[] a)throws Throwable{try{return m.invoke(target,a);}catch(InvocationTargetException e){throw e.getCause();}}};return h==null?c.proceed():h.intercept(c);}
 static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
 public static void main(String[] args)throws Throwable {
  String mode=args[0];BackgroundVideoPolicy.install(PolicyTest::hook,PolicyTest.class.getClassLoader());check(BackgroundVideoPolicy.ready(),"policy not ready");
  ImmersePageActivity a=new ImmersePageActivity();BackgroundVideoPolicy.arm(7,failures::add);
  if(mode.equals("main-display"))a.displayId=0;if(mode.equals("other-display"))a.displayId=8;
  android.content.Context context=mode.equals("wrong-activity")?new android.app.Activity():a;
  if(mode.equals("wrapped"))context=new android.content.ContextWrapper(context);
  if(mode.equals("context-cycle")){android.content.ContextWrapper w=new android.content.ContextWrapper(context);w.base=w;context=w;}
  if(mode.equals("disarmed"))BackgroundVideoPolicy.disarm(7);
  if(mode.equals("old-close")){BackgroundVideoPolicy.arm(8,failures::add);BackgroundVideoPolicy.disarm(7);a.displayId=8;}
  boolean owned=!Arrays.asList("main-display","other-display","wrong-activity","context-cycle","disarmed").contains(mode);
  ImmersiveRichVideoView view=new ImmersiveRichVideoView(context);
  if(mode.equals("switch-off")||mode.equals("switch-toggle")){
   BackgroundGameAudio.enabled=!mode.equals("switch-off");
   invoke(BaseVideoView.class.getMethod("initVideoPlayer",IPlayerConfig.b.class),view,new IPlayerConfig.b());
   VideoShowItem i=new VideoShowItem();VideoDefinition high=new VideoDefinition("2000",2000),low=new VideoDefinition("500",500);i.mVideoDefinitions.addAll(Arrays.asList(high,low));
   invoke(ImmersiveRichVideoView.class.getMethod("start",VideoShowItem.class,ryxq.hu5.class),view,i,new ryxq.hu5(i.mVideoDefinitions,high,i.vid));
   check(view.source.selected==low,"switch changed lowest-quality policy");
   if(mode.equals("switch-toggle")){check(view.player.muted,"initial mute missing");BackgroundGameAudio.enabled=false;BackgroundVideoPolicy.audit(7);}
   check(!view.player.muted&&view.player.volume==100,"switch OFF did not restore video audio");
   if(mode.equals("switch-toggle")){BackgroundGameAudio.enabled=true;BackgroundVideoPolicy.audit(7);check(view.player.muted&&view.player.volume==0,"switch ON did not mute current video");}
   return;
  }
  if(mode.equals("init-empty")||mode.equals("start-empty")){
   emptyInit=true;invoke(BaseVideoView.class.getMethod("initVideoPlayer",IPlayerConfig.b.class),view,new IPlayerConfig.b());
   check(view.player==null&&failures.isEmpty(),"uncreated player was incorrectly treated as failed mute");
   VideoShowItem i=new VideoShowItem();VideoDefinition low=new VideoDefinition("350",435);i.mVideoDefinitions.add(low);
   if(mode.equals("init-empty"))emptyInit=false;
   invoke(ImmersiveRichVideoView.class.getMethod("start",VideoShowItem.class,ryxq.hu5.class),view,i,new ryxq.hu5(i.mVideoDefinitions,low,i.vid));
   if(mode.equals("start-empty"))check(view.starts==0&&!failures.isEmpty(),"playback began without a muted player");
   else check(view.starts==1&&view.player.muted&&view.player.volume==0&&failures.isEmpty(),"deferred initialization did not recover silently");
   return;
  }
  if(mode.equals("mute-refused")||mode.equals("volume-error")){
   view.player=new KiwiVideoPlayerProxy(view);refuseMute=mode.equals("mute-refused");volumeThrows=mode.equals("volume-error");
   VideoShowItem i=new VideoShowItem();VideoDefinition low=new VideoDefinition("350",435);i.mVideoDefinitions.add(low);
   invoke(com.duowan.kiwi.videocontroller.RichVideoView.class.getMethod("startInner",VideoShowItem.class,ryxq.hu5.class),view,i,new ryxq.hu5(i.mVideoDefinitions,low,i.vid));
   check(view.starts==0&&failures.size()==1,"unsafe playback was not blocked once");
   check(failures.get(0).contains(mode.equals("mute-refused")?"isMute=false":"setVolume/IllegalStateException"),"mute failure did not identify actual operation");return;
  }
  if(mode.equals("unbound-init")||mode.equals("unbound-start")){
   unboundInit=true;invoke(BaseVideoView.class.getMethod("initVideoPlayer",IPlayerConfig.b.class),view,new IPlayerConfig.b());
   check(failures.isEmpty(),"unbound initialization incorrectly stopped background playback");
   if(mode.equals("unbound-init"))view.player.container=view;
   VideoShowItem i=new VideoShowItem();VideoDefinition low=new VideoDefinition("350",435);i.mVideoDefinitions.add(low);
   invoke(com.duowan.kiwi.videocontroller.RichVideoView.class.getMethod("startInner",VideoShowItem.class,ryxq.hu5.class),view,i,new ryxq.hu5(i.mVideoDefinitions,low,i.vid));
   if(mode.equals("unbound-init"))check(view.starts==1&&view.player.muted&&view.player.volume==0&&failures.isEmpty(),"attached replacement did not start silently");
   else check(view.starts==1&&view.player.muted&&view.player.volume==0&&failures.isEmpty(),"fresh private player must initialize silently before its native container exists");return;
  }
  if(mode.equals("init-audio"))initSetters=true;
  if(mode.equals("lazy-player")){
   VideoShowItem lazy=new VideoShowItem();VideoDefinition low=new VideoDefinition("350",435);lazy.mVideoDefinitions.add(low);
   invoke(ImmersiveRichVideoView.class.getMethod("start",VideoShowItem.class,ryxq.hu5.class),view,lazy,new ryxq.hu5(lazy.mVideoDefinitions,low,lazy.vid));
   check(view.starts==1&&view.player!=null&&view.player.muted&&view.player.volume==0&&failures.isEmpty(),"lazy initialization blocked or audible");return;
  }
  invoke(BaseVideoView.class.getMethod("initVideoPlayer",IPlayerConfig.b.class),view,new IPlayerConfig.b());
  check(view.player.muted==owned,"initial mute crossed scope or missing");check(view.player.volume==(owned?0:100),"initial volume crossed scope or missing");
  if(mode.equals("init-audio")){BackgroundVideoPolicy.disarm(7);check(!view.player.muted&&view.player.volume==100,"snapshot taken after an overridden initialization call");return;}
  if(mode.equals("release-audio")){BackgroundVideoPolicy.disarm(7);check(!view.player.muted&&view.player.volume==100,"player audio leaked into a reused foreground player");return;}
  if(mode.equals("proxy-unmute")){invoke(KiwiVideoPlayerProxy.class.getMethod("mute",boolean.class),view.player,false);check(view.player.muted,"proxy unmuted");return;}
  if(mode.equals("proxy-volume")){invoke(KiwiVideoPlayerProxy.class.getMethod("setVolume",int.class),view.player,100);check(view.player.volume==0,"proxy became audible");return;}
  for(Method m:BaseVideoView.class.getDeclaredMethods())if(m.getName().equals("mute")||m.getName().equals("setMute")){Object[] p=m.getParameterCount()==2?new Object[]{false,false}:new Object[]{false};invoke(m,view,p);check(view.player.muted==owned,"unmute not isolated");}
  invoke(BaseVideoView.class.getMethod("setVolume",int.class),view,90);check(view.player.volume==(owned?0:90),"volume not isolated");
  if(mode.equals("context-cycle"))return;
  VideoShowItem item=new VideoShowItem();VideoDefinition high=new VideoDefinition("2000",2000),low=new VideoDefinition("500",500),auto=new VideoDefinition("1",1);item.mVideoDefinitions.addAll(Arrays.asList(high,auto,low));
  if(mode.equals("bitrate-order")){high.iBitRate=200;low.iBitRate=500;}
  if(mode.equals("unknown-bitrate")){high.iBitRate=low.iBitRate=0;}
  if(mode.equals("empty"))item.mVideoDefinitions.clear();
  if(mode.equals("auto-only")){item.mVideoDefinitions.clear();item.mVideoDefinitions.add(auto);}
  if(mode.equals("unavailable-low")){low.sUrl="";}
  if(mode.equals("single")){item.mVideoDefinitions.clear();item.mVideoDefinitions.add(low);}
  if(mode.equals("bad-id"))item.vid=0;
  ryxq.hu5 old=new ryxq.hu5(item.mVideoDefinitions,high,item.vid);
  if(mode.equals("preload")){invoke(BaseVideoView.class.getMethod("preload",ryxq.hu5.class,boolean.class),view,old,false);check(view.preloads==0,"background prefetched extra videos");return;}
  if(mode.equals("renew")){BackgroundVideoPolicy.disarm(7);BackgroundVideoPolicy.arm(9,failures::add);a.displayId=9;}
  if(!mode.equals("wrong-activity")) {
   Object source=invoke(VideoViewContainer.class.getMethod("getKUrl",VideoShowItem.class,android.app.Activity.class,int.class),null,item,a,0);
   if(Arrays.asList("empty","auto-only","bad-id").contains(mode)){check(source==null&&!failures.isEmpty(),"unsafe source allowed");return;}
   if(owned){ryxq.hu5 u=(ryxq.hu5)source;check(u.selected==(mode.equals("bitrate-order")||mode.equals("unavailable-low")?high:low),"not lowest fixed definition");check(u.definitions.size()==1&&u.vid==item.vid,"ABR list or identity not constrained");}
  }
  invoke(ImmersiveRichVideoView.class.getMethod("start",VideoShowItem.class,ryxq.hu5.class),view,item,old);
  check(view.starts==1,"playback not continued");
  if(mode.equals("recycle-audit")){
   view.player=null;BackgroundVideoPolicy.audit(7);
   check(failures.isEmpty(),"a recycled player was treated as audible playback");
   invoke(BaseVideoView.class.getMethod("initVideoPlayer",IPlayerConfig.b.class),view,new IPlayerConfig.b());
   BackgroundVideoPolicy.audit(7);
   check(failures.isEmpty()&&view.player.muted&&view.player.volume==0,"replacement player was not kept silent");return;
  }

  if(owned){check(view.source.selected==(mode.equals("bitrate-order")||mode.equals("unavailable-low")?high:low),"rich start used high source");check(view.player.muted&&view.player.volume==0,"playback audible");}
  else check(view.source==old,"foreground source replaced");
  check(item.mVideoDefinitions.size()==(mode.equals("single")?1:3),"shared list mutated");
 }
}'''

class BackgroundVideoPolicyTests(unittest.TestCase):
    def test_player_transition_waits_but_never_allows_unmuted_playback(self):
        self.run_policy_cases(('recycle-audit', 'init-empty', 'start-empty', 'unbound-init', 'unbound-start', 'mute-refused', 'volume-error'))

    def test_audio_switch_keeps_lowest_quality_and_changes_current_player(self):
        self.run_policy_cases(('switch-off', 'switch-toggle'))

    def test_owned_playback_is_silent_and_uses_only_lowest_fixed_source(self):
        self.run_policy_cases(None)

    def test_1360_renamed_video_url_and_live_controller(self):
        stubs = {
            name.replace('hu5', 'pw5').replace('cg6', 'oi6'):
            text.replace('hu5', 'pw5').replace('cg6', 'oi6')
            for name, text in STUBS.items()
        }
        stubs['ryxq/cg6.java'] = 'package ryxq;public class cg6 {public void setMute(boolean value){}}'
        harness = HARNESS.replace('hu5', 'pw5').replace('cg6', 'oi6')
        self.run_policy_cases(('normal', 'bitrate-order', 'preload'), stubs, harness)

    def test_1361_renamed_live_controller(self):
        stubs = {
            name.replace('cg6', 'li6'): text.replace('cg6', 'li6')
            for name, text in STUBS.items()
        }
        harness = HARNESS.replace('cg6', 'li6')
        self.run_policy_cases(('normal', 'bitrate-order', 'preload'), stubs, harness)

    def test_13622_renamed_video_source_and_live_controller(self):
        stubs = {
            name.replace('hu5', 'su5').replace('cg6', 'gg6'):
            text.replace('hu5', 'su5').replace('cg6', 'gg6')
            for name, text in STUBS.items()
        }
        harness = HARNESS.replace('hu5', 'su5').replace('cg6', 'gg6')
        self.run_policy_cases(('normal', 'bitrate-order', 'preload'), stubs, harness)

    def run_policy_cases(self, cases, stubs=None, harness=None):
        source=SOURCE/'BackgroundVideoPolicy.java'
        self.assertTrue(source.exists(), 'background video has no mute/quality policy')
        with tempfile.TemporaryDirectory(prefix='vp-') as tmp:
            files=[]
            for name,text in {**(stubs or STUBS),'io/github/saycm/huyaplus/PolicyTest.java':harness or HARNESS}.items():
                p=Path(tmp)/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text,encoding='utf8');files.append(str(p))
            jdk=Path(os.environ['JAVA_HOME'])/'bin'
            result=subprocess.run([str(jdk/'javac.exe'),'-encoding','UTF-8','-d',tmp,str(source),*files],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(result.returncode,0,result.stderr)
            for case in cases or ['init-audio','release-audio','lazy-player','normal','main-display','other-display','wrong-activity','wrapped','context-cycle','disarmed','old-close','proxy-unmute','proxy-volume','bitrate-order','unknown-bitrate','empty','auto-only','unavailable-low','single','bad-id','preload','renew']:
                with self.subTest(case=case):
                    result=subprocess.run([str(jdk/'java.exe'),'-cp',tmp,'io.github.saycm.huyaplus.PolicyTest',case],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
                    self.assertEqual(result.returncode,0,result.stderr)

if __name__=='__main__':unittest.main()
