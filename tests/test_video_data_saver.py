"""Run production media hooks against the observed multi-codec catalog shape."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
from test_background_video_policy import STUBS, HARNESS, SOURCE

DOUBLES = dict(STUBS)
DOUBLES.update({
    'android/os/Build.java': 'package android.os;public class Build {public static class VERSION {public static int SDK_INT=29;}}',
    'android/media/MediaFormat.java': 'package android.media;public class MediaFormat {public int width,height;public static MediaFormat createVideoFormat(String m,int w,int h){MediaFormat f=new MediaFormat();f.width=w;f.height=h;return f;}}',
    'android/media/MediaCodecList.java': 'package android.media;public class MediaCodecList {public static final int REGULAR_CODECS=0;public MediaCodecList(int n){}public MediaCodecInfo[] getCodecInfos(){return new MediaCodecInfo[]{new MediaCodecInfo()};}}',
    'android/media/MediaCodecInfo.java': '''package android.media;public class MediaCodecInfo {public static boolean supported=true,hardware=true;public boolean isEncoder(){return false;}public boolean isHardwareAccelerated(){return hardware;}public String getName(){return hardware?"OMX.fixture.hevc":"OMX.google.hevc";}public String[] getSupportedTypes(){return new String[]{"video/hevc"};}public CodecCapabilities getCapabilitiesForType(String t){return new CodecCapabilities();}public static class CodecCapabilities {public boolean isFormatSupported(MediaFormat f){return supported&&f.width==480&&f.height==360;}}}''',
    'com/duowan/HUYA/VideoStreamInfo.java': '''package com.duowan.HUYA;public class VideoStreamInfo {public String sUrl="https://fixture/stream",sM3u8="",sTs1Url="",sTs1Offset="",sCodec="h264",sFormat="mp4",sWidth="480",sHeight="360",sSize="1000";public int iBitRate=400,iLineIndex=1,iM3u8LineIndex=1;public java.util.Map<String,String> mpExtraParam=new java.util.HashMap<>();}''',
    'com/duowan/HUYA/VideoDefinition.java': '''package com.duowan.HUYA;public class VideoDefinition extends VideoStreamInfo implements Cloneable {public String sDefinition,sDuration="22",sDefName="standard";public java.util.ArrayList<VideoStreamInfo> vStreamInfo=new java.util.ArrayList<>();public VideoDefinition(String d,int b){sDefinition=d;iBitRate=b;sUrl="https://fixture/base";}public Object clone(){try{return super.clone();}catch(CloneNotSupportedException e){throw new AssertionError(e);}}}''',
})
proxy = 'com/duowan/kiwi/videoplayer/kiwiplayer/KiwiVideoPlayerProxy.java'
DOUBLES[proxy] = DOUBLES[proxy].replace('public int volume=100,i0=100;', 'public int volume=100,i0=100,preloads;').replace('public void preload(ryxq.hu5 u){}public void preload(ryxq.hu5 u,boolean b){}', 'public void preload(ryxq.hu5 u){preloads++;}public void preload(ryxq.hu5 u,boolean b){preloads++;}')

SAVER = r'''
package io.github.saycm.huyaplus;
import java.util.*;import com.duowan.HUYA.*;import com.duowan.kiwi.floatingvideo.data.Model.VideoShowItem;
import com.duowan.kiwi.immersepage.impl.*;import com.duowan.kiwi.immersiveplayer.impl.ui.*;
import com.duowan.kiwi.videoplayer.kiwiplayer.*;
public class SaverTest extends PolicyTest {
 public static void main(String[] args)throws Throwable {
  String mode=args[0];BackgroundVideoPolicy.install(PolicyTest::hook,SaverTest.class.getClassLoader());BackgroundVideoPolicy.arm(7,failures::add);
  ImmersePageActivity a=new ImmersePageActivity();
  if(mode.contains("foreground"))a.displayId=0;if(mode.contains("other-display"))a.displayId=8;
  boolean owned=a.displayId==7;
  if(mode.startsWith("preload")){
   KiwiVideoPlayerProxy player=new KiwiVideoPlayerProxy(new android.view.View(a));
   invoke(KiwiVideoPlayerProxy.class.getMethod("preload",ryxq.hu5.class),player,(Object)null);
   invoke(KiwiVideoPlayerProxy.class.getMethod("preload",ryxq.hu5.class,boolean.class),player,null,false);
   check(player.preloads==(owned?0:2),"proxy prefetch not isolated");return;
  }
  VideoShowItem item=new VideoShowItem();VideoDefinition low=new VideoDefinition("350",400),high=new VideoDefinition("1300",900);
  VideoStreamInfo avc=new VideoStreamInfo(),hevc=new VideoStreamInfo();hevc.sCodec="h265";hevc.iBitRate=300;hevc.sUrl="https://fixture/hevc";hevc.sSize="750";
  if(mode.equals("hevc-larger"))hevc.iBitRate=450;
  if(mode.equals("unsupported"))android.media.MediaCodecInfo.supported=false;
  if(mode.equals("software-only"))android.media.MediaCodecInfo.hardware=false;
  if(mode.equals("bad-size"))hevc.sWidth="0";
  if(mode.equals("bad-url"))hevc.sUrl="";
  if(mode.equals("unknown-rate"))hevc.iBitRate=0;
  if(mode.equals("unknown-codec"))hevc.sCodec="unknown";
  if(mode.equals("size-tie")){hevc.iBitRate=400;hevc.sSize="500";}
  if(mode.equals("higher-definition-cheaper")){VideoStreamInfo higher=new VideoStreamInfo();higher.iBitRate=250;high.vStreamInfo.add(higher);}
  if(mode.equals("all-streams-invalid")){avc.sCodec=hevc.sCodec="unknown";high.vStreamInfo.add(hevc);}
  low.vStreamInfo.addAll(Arrays.asList(avc,hevc));item.mVideoDefinitions.addAll(Arrays.asList(high,low));
  java.util.ArrayList<VideoStreamInfo> original=low.vStreamInfo;
  ryxq.hu5 source=(ryxq.hu5)invoke(VideoViewContainer.class.getMethod("getKUrl",VideoShowItem.class,android.app.Activity.class,int.class),null,item,a,0);
  if(mode.equals("all-streams-invalid")){check(source==null&&!failures.isEmpty(),"unknown codecs allowed background download");check(low.vStreamInfo==original&&original.size()==2,"invalid catalog mutated");return;}
  if(!owned){check(source.definitions==item.mVideoDefinitions&&source.selected==high,"main/other display source modified");return;}
  boolean useHevc=mode.equals("cheaper")||mode.equals("size-tie");VideoDefinition selected=source.selected;
  check(selected!=low&&selected!=high,"shared metadata returned instead of detached source");
  int expected=mode.equals("higher-definition-cheaper")?250:useHevc?300:400;if(mode.equals("size-tie"))expected=400;
  check(selected.iBitRate==expected,"did not choose cheapest supported actual stream: "+selected.iBitRate);
  check(selected.vStreamInfo.size()==1,"SDK can still choose a larger codec stream");
  check(selected.sCodec.equals(useHevc?"h265":"h264"),"unsupported or larger codec chosen");
  check(selected.sUrl.equals(selected.vStreamInfo.get(0).sUrl),"outer and SDK stream URLs disagree");
  check(source.definitions.size()==1&&source.definitions.get(0)==selected&&source.vid==item.vid,"ABR/identity not constrained");
  check(low.iBitRate==400&&low.sCodec.equals("h264")&&low.vStreamInfo==original&&original.size()==2&&original.get(1)==hevc,"shared catalog mutated");
  check(failures.isEmpty(),"valid stream rejected");
 }
}'''


class DataSaverTests(unittest.TestCase):
    def test_actual_stream_selection_and_proxy_prefetch_scope(self):
        with tempfile.TemporaryDirectory(prefix='video-saver-') as tmp:
            files = []
            for name, text in {**DOUBLES, 'io/github/saycm/huyaplus/PolicyTest.java': HARNESS,
                               'io/github/saycm/huyaplus/SaverTest.java': SAVER}.items():
                path = Path(tmp)/name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding='utf8')
                files.append(str(path))
            jdk = Path(os.environ['JAVA_HOME'])/'bin'
            result = subprocess.run([str(jdk/'javac.exe'), '-encoding', 'UTF-8', '-d', tmp,
                                     str(SOURCE/'BackgroundVideoPolicy.java'), *files], capture_output=True,
                                    text=True, creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(result.returncode, 0, result.stderr)
            for case in ['cheaper', 'hevc-larger', 'unsupported', 'software-only', 'bad-size',
                         'bad-url', 'unknown-rate', 'unknown-codec', 'size-tie',
                         'higher-definition-cheaper', 'all-streams-invalid', 'foreground', 'other-display',
                         'preload', 'preload-foreground', 'preload-other-display']:
                with self.subTest(case=case):
                    result = subprocess.run([str(jdk/'java.exe'), '-cp', tmp,
                                             'io.github.saycm.huyaplus.SaverTest', case],
                                            capture_output=True, text=True,
                                            creationflags=subprocess.CREATE_NO_WINDOW)
                    self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
