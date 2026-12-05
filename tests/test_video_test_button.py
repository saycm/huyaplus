"""Exercise the actual test button at the Android view boundary."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
from test_task_reminder import STUBS as BASE_STUBS

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'
STUBS = {k: v for k, v in BASE_STUBS.items() if k.startswith('android/')}
STUBS['android/graphics/drawable/GradientDrawable.java'] = STUBS['android/graphics/drawable/GradientDrawable.java'].replace('public void setColor', 'public void setStroke(int width,int color){}public void setColor')
STUBS.update({
    'android/R.java': 'package android;public class R {public static class id {public static int content=1;}}',
    'android/app/Application.java': 'package android.app;public class Application {public static String process="com.duowan.kiwi";public static String getProcessName(){return process;}}',
    'android/app/Activity.java': '''package android.app;public class Activity extends android.content.Context {
 public int display;public android.widget.FrameLayout content=new android.widget.FrameLayout(this);
 public boolean isFinishing(){return false;}public boolean isDestroyed(){return false;}
 public android.view.Window getWindow(){return new android.view.Window();}
 public android.view.WindowManager getWindowManager(){return new android.view.WindowManager(display);}
 public android.view.View findViewById(int id){return content;}}''',
    'android/view/Window.java': 'package android.view;public class Window {public View getDecorView(){return new View();}}',
    'android/view/WindowManager.java': 'package android.view;public class WindowManager {int id;public WindowManager(int i){id=i;}public Display getDefaultDisplay(){return new Display(id);}}',
    'android/view/Display.java': 'package android.view;public class Display {int id;public Display(int i){id=i;}public int getDisplayId(){return id;}}',
    'android/view/Gravity.java': 'package android.view;public class Gravity {public static final int TOP=48,LEFT=3,CENTER=17;}',
    'android/view/MotionEvent.java': '''package android.view;public class MotionEvent {public static final int ACTION_DOWN=0,ACTION_MOVE=2,ACTION_UP=1,ACTION_CANCEL=3;
 public int action;public float x,y;public int getActionMasked(){return action;}public float getRawX(){return x;}public float getRawY(){return y;}}''',
    'android/view/ViewConfiguration.java': 'package android.view;public class ViewConfiguration {public static ViewConfiguration get(android.content.Context c){return new ViewConfiguration();}public int getScaledTouchSlop(){return 8;}}',
    'android/view/View.java': '''package android.view;public class View {
 public interface OnClickListener {void onClick(View v);}public interface OnTouchListener {boolean onTouch(View v,MotionEvent e);}
 public OnClickListener click;public OnTouchListener touch;public boolean enabled=true;public float x,y;
 public void post(Runnable r){new android.os.Handler(android.os.Looper.getMainLooper()).post(r);}
 public void setOnClickListener(OnClickListener l){click=l;}public void setOnTouchListener(OnTouchListener l){touch=l;}
 public boolean performClick(){if(enabled&&click!=null)click.onClick(this);return true;}
 public void setEnabled(boolean e){enabled=e;}public void setAlpha(float a){}public void setContentDescription(CharSequence s){}
 public void setX(float v){x=v;}public void setY(float v){y=v;}public float getX(){return x;}public float getY(){return y;}
 public int getWidth(){return 224;}public int getHeight(){return 80;}public void bringToFront(){}
 public void setBackground(android.graphics.drawable.GradientDrawable d){}public void setPadding(int a,int b,int c,int d){}
 }''',
    'android/widget/TextView.java': '''package android.widget;public class TextView extends android.view.View {
 public String text;public TextView(android.content.Context c){}public void setText(CharSequence t){text=t.toString();}
 public void setTextSize(float s){}public void setTextColor(int c){}public void setGravity(int g){}public void setSingleLine(boolean s){}
 public void setIncludeFontPadding(boolean b){}public void setElevation(float n){} }''',
    'android/widget/Toast.java': '''package android.widget;public class Toast {public static final int LENGTH_SHORT=0;
 public static Toast makeText(android.content.Context c,CharSequence t,int d){return new Toast();}public void show(){}}''',
    'android/widget/FrameLayout.java': '''package android.widget;import java.util.*;public class FrameLayout extends android.view.View {
 public List<android.view.View> children=new ArrayList<>();public FrameLayout(android.content.Context c){}
 public static class LayoutParams {public LayoutParams(int w,int h,int gravity){}}
 public void addView(android.view.View v,LayoutParams p){children.add(v);}public void removeView(android.view.View v){children.remove(v);}
 public void requestDisallowInterceptTouchEvent(boolean b){}public int getWidth(){return 1080;}public int getHeight(){return 2160;}}''',
    'io/github/saycm/huyaplus/NativeTaskAutomation.java': '''package io.github.saycm.huyaplus;class NativeTaskAutomation {
 int starts;boolean running;String startVideoTest(){starts++;running=true;return "started";}boolean videoTestRunning(){return running;}}''',
    'io/github/saycm/huyaplus/VideoButtonTest.java': '''package io.github.saycm.huyaplus;
import android.app.*;import android.widget.*;import android.os.*;import android.view.*;
public class VideoButtonTest {
 static boolean enabled,failedPrefs;
 static android.content.SharedPreferences prefs=(key,fallback)->{
  if(failedPrefs)throw new IllegalStateException("disconnected");
  return enabled;
 };
 static void check(boolean b,String m){if(!b)throw new AssertionError(m);}static void drain(){Handler.drain();}
 public static void main(String[] args){Activity a=new Activity();NativeTaskAutomation tasks=new NativeTaskAutomation();
 Activity privateActivity=new Activity();privateActivity.display=17;
 VideoCoinTestButton.onResume(a,tasks,(key,fallback)->fallback);drain();check(a.content.children.isEmpty(),"unset switch must hide the test control");
 VideoCoinTestButton.onResume(a,tasks,prefs);drain();check(a.content.children.isEmpty()&&tasks.starts==0,"disabled switch must hide control without starting tasks");
 enabled=true;
 VideoCoinTestButton.onResume(privateActivity,tasks,prefs);drain();check(privateActivity.content.children.isEmpty(),"private display got control");
 Application.process="com.duowan.kiwi:remote";VideoCoinTestButton.onResume(a,tasks,prefs);drain();check(a.content.children.isEmpty(),"secondary process got control");Application.process="com.duowan.kiwi";
 VideoCoinTestButton.onResume(a,tasks,prefs);drain();VideoCoinTestButton.onResume(a,tasks,prefs);drain();check(a.content.children.size()==1,"control duplicated");
 TextView button=(TextView)a.content.children.get(0);check(button.text.contains("视频金币")&&tasks.starts==0,"show automatically started task");
 float oldY=button.getY();MotionEvent e=new MotionEvent();e.action=0;e.x=500;e.y=900;button.touch.onTouch(button,e);e.action=2;e.y=1100;button.touch.onTouch(button,e);e.action=1;button.touch.onTouch(button,e);
 check(tasks.starts==0&&button.getY()!=oldY,"drag triggered task or did not move");
 button.performClick();button.performClick();check(tasks.starts==1&&!button.enabled,"click did not start once/disable while running");
 tasks.running=false;SystemClock.now=1000;drain();check(button.enabled,"completion did not restore button");
 VideoCoinTestButton.onPause(privateActivity);check(a.content.children.size()==1,"private lifecycle removed foreground control");
 VideoCoinTestButton.onPause(a);check(a.content.children.isEmpty()&&Handler.queue.isEmpty(),"pause leaked view/timer");
 VideoCoinTestButton.onResume(a,tasks,prefs);VideoCoinTestButton.onPause(a);drain();check(a.content.children.isEmpty(),"late attach after pause");
 VideoCoinTestButton.onResume(a,tasks,prefs);enabled=false;drain();check(a.content.children.isEmpty(),"switch off before attach leaked the control");
 enabled=true;VideoCoinTestButton.onResume(a,tasks,prefs);drain();
 tasks.running=true;enabled=false;SystemClock.now=2000;drain();
 check(a.content.children.isEmpty()&&Handler.queue.isEmpty()&&tasks.running,"hiding control must not stop background video or leak timer");
 enabled=true;VideoCoinTestButton.onResume(a,tasks,prefs);drain();check(a.content.children.size()==1,"enable on return did not restore control");
 failedPrefs=true;SystemClock.now=3000;drain();check(a.content.children.isEmpty(),"disconnected preferences must hide control safely");
 check(!GlassSettings.defaultEnabled(GlassSettings.KEY_VIDEO_COIN_BUTTON),"new switch default differs from runtime");
 }
}''',
})


class VideoButtonTest(unittest.TestCase):
    def test_foreground_click_drag_and_lifecycle(self):
        source = APP / 'VideoCoinTestButton.java'
        self.assertTrue(source.exists(), 'foreground test button is not implemented')
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            files = []
            for name, content in STUBS.items():
                p = folder / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(content, encoding='utf8')
                files.append(str(p))
            java = Path(os.environ.get('JAVA_HOME', 'E:/devtools/jdk-17.0.12+7')) / 'bin'
            result = subprocess.run([str(java / 'javac.exe'), '-encoding', 'UTF-8', '-d', str(folder), str(source), str(APP / 'GlassSettings.java'), *files], capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = subprocess.run([str(java / 'java.exe'), '-cp', str(folder), 'io.github.saycm.huyaplus.VideoButtonTest'], capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(result.returncode, 0, result.stderr)
