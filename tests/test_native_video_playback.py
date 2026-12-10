"""Run the real native-video reflection bridge with bounded fragment-tree doubles."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'
STUBS = {
'android/view/Display.java': '''package android.view;public class Display {int id;public Display(int id){this.id=id;}public int getDisplayId(){return id;}}''',
'android/view/WindowManager.java': '''package android.view;public class WindowManager {int id;public WindowManager(int id){this.id=id;}public Display getDefaultDisplay(){return new Display(id);}}''',
'android/app/Activity.java': '''package android.app;public class Activity {public int displayId=7;public android.view.WindowManager getWindowManager(){return new android.view.WindowManager(displayId);}}''',
'fixture/Manager.java': '''package fixture;import java.util.*;public class Manager {public List<Object> list=new ArrayList<>();public List<Object> getFragments(){return list;}}''',
'fixture/Fragment.java': '''package fixture;public class Fragment {public final Manager child=new Manager();public Manager getChildFragmentManager(){return child;}}''',
'com/duowan/kiwi/immersepage/impl/ImmersePageActivity.java': '''package com.duowan.kiwi.immersepage.impl;public class ImmersePageActivity extends android.app.Activity {public fixture.Manager manager=new fixture.Manager();public fixture.Manager getSupportFragmentManager(){return manager;}}''',
'com/duowan/kiwi/immersepage/impl/ImmersePageFragment.java': '''package com.duowan.kiwi.immersepage.impl;public class ImmersePageFragment extends fixture.Fragment {public long video=100;public boolean visible=true,accepted=true;public int nextCalls;public boolean isVisibleToUser(){return visible;}public long getCurrentVideoId(){return video;}public boolean scrollToNext(){nextCalls++;return accepted;}}''',
'com/duowan/kiwi/baseimmerse/api/IBaseImmerseComponent.java': '''package com.duowan.kiwi.baseimmerse.api;public interface IBaseImmerseComponent {IImmersePageTreasureBoxModule getImmersePageTreasureBoxModule();}''',
'com/duowan/kiwi/baseimmerse/api/IImmersePageTreasureBoxModule.java': '''package com.duowan.kiwi.baseimmerse.api;public interface IImmersePageTreasureBoxModule {fixture.Countdown getRewardVideoCountdown();}''',
'fixture/Countdown.java': '''package fixture;public class Countdown {public Object round="round-private",remaining=8,finished=0;public Object component1(){return round;}public Object component3(){return remaining;}public Object component4(){return finished;}}''',
'ryxq/axa.java': '''package ryxq;import com.duowan.kiwi.baseimmerse.api.*;public class axa {public static final fixture.Countdown countdown=new fixture.Countdown();public static boolean fail;public static Object i(Class<?> type){if(fail)throw new IllegalStateException("private-failure");return (IBaseImmerseComponent)()->(IImmersePageTreasureBoxModule)()->countdown;}}''',
}
HARNESS = r'''
package io.github.saycm.huyaplus;
import com.duowan.kiwi.immersepage.impl.*;
public class NativePlaybackTest {
 static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
 static void reject(Runnable r){try{r.run();throw new AssertionError("unsafe operation accepted");}catch(IllegalStateException expected){check(!String.valueOf(expected.getMessage()).contains("private"),"private diagnostic leaked");}}
 public static void main(String[] args){String mode=args[0];ImmersePageActivity a=new ImmersePageActivity();ImmersePageFragment f=new ImmersePageFragment();a.manager.list.add(f);
  if(mode.equals("wrong-activity")){reject(()->new NativeVideoPlayback(new android.app.Activity(),7).read());check(f.nextCalls==0,"wrong activity dispatched");return;}
  if(mode.equals("main-display")){a.displayId=0;reject(()->new NativeVideoPlayback(a,0).next());check(f.nextCalls==0,"main display dispatched");return;}
  NativeVideoPlayback p=new NativeVideoPlayback(a,7);
  if(mode.equals("wrong-display")){a.displayId=8;reject(p::next);check(f.nextCalls==0,"wrong display dispatched");return;}
  if(mode.equals("no-fragment")){a.manager.list.clear();reject(p::read);return;}
  if(mode.equals("invisible")){f.visible=false;reject(p::next);check(f.nextCalls==0,"invisible dispatched");return;}
  if(mode.equals("ambiguous")){a.manager.list.add(new ImmersePageFragment());reject(p::next);check(f.nextCalls==0,"ambiguous dispatched");return;}
  if(mode.equals("cached-invisible")){ImmersePageFragment hidden=new ImmersePageFragment();hidden.visible=false;a.manager.list.add(hidden);check(p.next()&&f.nextCalls==1&&hidden.nextCalls==0,"cached fragment chosen");return;}
  if(mode.equals("child")){a.manager.list.clear();fixture.Fragment holder=new fixture.Fragment();holder.child.list.add(f);a.manager.list.add(holder);check(p.read().videoId==100&&p.next()&&f.nextCalls==1,"child traversal");return;}
  if(mode.equals("tree-cycle")){a.manager.list.clear();fixture.Fragment holder=new fixture.Fragment();holder.child.list.add(holder);a.manager.list.add(holder);reject(p::read);return;}
  if(mode.equals("deep-tree")){a.manager.list.clear();fixture.Fragment parent=new fixture.Fragment();a.manager.list.add(parent);for(int i=0;i<20;i++){fixture.Fragment child=new fixture.Fragment();parent.child.list.add(child);parent=child;}parent.child.list.add(f);reject(p::read);return;}
  if(mode.equals("negative-remaining")){ryxq.axa.countdown.remaining=-1;reject(p::read);return;}
  if(mode.equals("wrong-countdown-type")){ryxq.axa.countdown.finished="1";reject(p::read);return;}
  if(mode.equals("component-failure")){ryxq.axa.fail=true;reject(p::read);return;}
  NativeVideoPlayback.Sample before=p.read();
  check(before.videoId==100&&before.roundKey.equals("round-private")&&before.remaining==8&&before.finished==0,"native observation fields");
  if(mode.equals("next-denied")){f.accepted=false;check(!p.next()&&f.nextCalls==1,"native denial ignored");return;}
  check(p.next()&&f.nextCalls==1,"native next not called once");
  check(p.read().videoId==100,"accepted next fabricated new video id");
  f.video=101;ryxq.axa.countdown.remaining=6;
  NativeVideoPlayback.Sample after=p.read();check(after.videoId==101&&after.remaining==6,"actual changed video id not observed");
 }
}'''

class NativeVideoPlaybackTests(unittest.TestCase):
    def test_only_owned_visible_native_fragment_is_observed_and_scrolled(self):
        with tempfile.TemporaryDirectory(prefix='native-video-playback-') as tmp:
            folder=Path(tmp)
            files=[]
            for name,text in {**STUBS,'io/github/saycm/huyaplus/NativePlaybackTest.java':HARNESS}.items():
                p=folder/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text,encoding='utf8');files.append(str(p))
            jdk=Path(os.environ['JAVA_HOME'])/'bin'
            r=subprocess.run([str(jdk/'javac.exe'),'-encoding','UTF-8','-d',tmp,str(SOURCE/'NativeVideoPlayback.java'),str(SOURCE/'HuyaComponents.java'),*files],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(r.returncode,0,r.stderr)
            for case in ['read-and-next','wrong-activity','main-display','wrong-display','no-fragment','invisible','ambiguous','cached-invisible','child','tree-cycle','deep-tree','next-denied','negative-remaining','wrong-countdown-type','component-failure']:
                with self.subTest(case=case):
                    r=subprocess.run([str(jdk/'java.exe'),'-cp',tmp,'io.github.saycm.huyaplus.NativePlaybackTest',case],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
                    self.assertEqual(r.returncode,0,r.stderr)

if __name__=='__main__':unittest.main()
