"""Exercise real task reminders at the Android Toast/scheduling boundary."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'
STUBS = {
    'android/content/Context.java': '''package android.content;public class Context {
 public Context getApplicationContext(){return this;}
 public android.content.res.Resources getResources(){return new android.content.res.Resources();}}''',
    'android/content/res/Resources.java': '''package android.content.res;public class Resources {
 public android.util.DisplayMetrics getDisplayMetrics(){return new android.util.DisplayMetrics();}}''',
    'android/util/DisplayMetrics.java': 'package android.util;public class DisplayMetrics {public float density=2;}',
    'android/content/SharedPreferences.java': '''package android.content;public interface SharedPreferences {
 boolean getBoolean(String key,boolean fallback);}''',
    'android/os/Looper.java': 'package android.os;public class Looper {public static Looper getMainLooper(){return new Looper();}}',
    'android/os/SystemClock.java': 'package android.os;public class SystemClock {public static long now;public static long elapsedRealtime(){return now;}}',
    'android/os/Handler.java': '''package android.os;import java.util.*;public class Handler {
 public static final Map<Runnable,Long> queue=new LinkedHashMap<>();public Handler(Looper l){}
 public boolean post(Runnable r){return postDelayed(r,0);}
 public boolean postDelayed(Runnable r,long delay){queue.put(r,SystemClock.now+delay);return true;}
 public void removeCallbacks(Runnable r){queue.remove(r);}
 public static void drain(){for(;;){Runnable next=null;for(var e:queue.entrySet())if(e.getValue()<=SystemClock.now){next=e.getKey();break;}if(next==null)return;queue.remove(next);next.run();}}}''',
    'android/view/Gravity.java': 'package android.view;public class Gravity {public static final int BOTTOM=80,CENTER_HORIZONTAL=1;}',
    'android/widget/Toast.java': '''package android.widget;import java.util.*;public class Toast {
 public static final int LENGTH_SHORT=0;public static final List<String> shown=new ArrayList<>();
 public static int cancelled,customShown;public static boolean fail;String text;android.view.View view;
 public Toast(){}public Toast(android.content.Context c){if(fail)throw new IllegalStateException();}
 public void setView(android.view.View v){view=v;text=((TextView)v).text;}public void setDuration(int d){}
 public static Toast makeText(android.content.Context c,CharSequence t,int duration){
  if(fail)throw new IllegalStateException("window unavailable");
  if(duration!=LENGTH_SHORT)throw new AssertionError("reminder is not short");
  Toast toast=new Toast();toast.text=t.toString();return toast;}
 public void setGravity(int gravity,int x,int y){if(x!=0||y<0)throw new AssertionError("invalid bottom placement");}
 public void show(){shown.add(text);if(view instanceof TextView){customShown++;TextView t=(TextView)view;if(t.size>12||t.vertical>16||!t.single)throw new AssertionError("bubble not compact");}}
 public void cancel(){cancelled++;}}''',
    'android/view/View.java': 'package android.view;public class View {}',
    'android/widget/TextView.java': '''package android.widget;public class TextView extends android.view.View {
 public String text;public float size;public int vertical;public boolean single;
 public TextView(android.content.Context c){}public void setText(CharSequence t){text=t.toString();}
 public void setTextSize(float s){size=s;}public void setTextColor(int c){}public void setSingleLine(boolean s){single=s;}
 public void setEllipsize(android.text.TextUtils.TruncateAt t){}public void setMaxWidth(int w){}
 public void setPadding(int l,int t,int r,int b){vertical=t+b;}public void setIncludeFontPadding(boolean b){}
 public void setBackground(android.graphics.drawable.GradientDrawable d){}}''',
    'android/text/TextUtils.java': 'package android.text;public class TextUtils {public enum TruncateAt {END,MIDDLE}}',
    'android/graphics/drawable/GradientDrawable.java': 'package android.graphics.drawable;public class GradientDrawable {public void setColor(int c){}public void setCornerRadius(float f){}}',
    'android/os/Build.java': 'package android.os;public class Build {public static class VERSION {public static int SDK_INT=29;}}',
    'android/app/ActivityManager.java': 'package android.app;public class ActivityManager {public static class RunningAppProcessInfo {public static final int IMPORTANCE_FOREGROUND=100;public int importance=100;}public static void getMyMemoryState(RunningAppProcessInfo p){p.importance=importance;}public static int importance=100;}',
    'io/github/saycm/huyaplus/TaskReminderTest.java': '''package io.github.saycm.huyaplus;
import android.os.*;import android.widget.Toast;import android.content.*;
public class TaskReminderTest {
 static boolean enabled=true,failPrefs;static String preferenceKey;
 static SharedPreferences prefs=(key,fallback)->{preferenceKey=key;if(failPrefs)throw new IllegalStateException();return enabled;};
 static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
 static void tick(long time){SystemClock.now=time;Handler.drain();}
 static void event(TaskReminder r,String task,String target,String state,String detail){
  try {r.getClass().getDeclaredMethod("event",String.class,String.class,String.class,String.class).invoke(r,task,target,state,detail);}
  catch(NoSuchMethodException e){try {r.getClass().getDeclaredMethod("event",String.class,String.class).invoke(r,task,state);}catch(Exception ex){throw new RuntimeException(ex);}}
  catch(Exception e){throw new RuntimeException(e);}Handler.drain();
 }
 static void emit(TaskReminder r,String state){event(r,"每日赚金币","每日签到",state,"");}
 public static void main(String[] args){String test=args[0];TaskReminder r=new TaskReminder(new Context(),prefs);
  if(test.equals("off")){enabled=false;emit(r,"开始");check(Toast.shown.isEmpty(),"disabled reminder shown");return;}
  if(test.equals("queued-off")){emit(r,"开始");event(r,"骰子任务","送免费虎粮","执行","");enabled=false;tick(2000);check(Toast.shown.size()==1,"pending reminder ignored OFF");return;}
  if(test.equals("noise")){for(String state:new String[]{"请求已发出","字段校验","声音设置"})emit(r,state);
   check(Toast.shown.isEmpty(),"routine logs spammed reminders");return;}
  if(test.equals("prefs-error")){failPrefs=true;emit(r,"开始");check(Toast.shown.isEmpty(),"unavailable prefs displayed reminder");return;}
  if(test.equals("queued-prefs-error")){
   emit(r,"开始");event(r,"骰子任务","送免费虎粮","执行","");
   failPrefs=true;tick(2000);
   check(Handler.queue.isEmpty(),"unavailable prefs left a repeating reminder timer");
   check(Toast.cancelled==1,"unavailable prefs did not cancel current reminder");
   failPrefs=false;tick(6000);
   check(Toast.shown.size()==1,"stale reminder replayed after preferences recovered");
   emit(r,"成功");check(Toast.shown.size()==2,"new reminders did not recover");return;}
  if(test.equals("toast-error")){Toast.fail=true;emit(r,"成功");return;}
  if(test.equals("default")){r=new TaskReminder(new Context(),(key,fallback)->fallback);emit(r,"开始");check(Toast.shown.size()==1,"default reminder disabled");return;}
  if(test.equals("progress")){int n=0;for(String state:new String[]{"启动","运行","等待","复核","计时中","已提交","未确认"}){tick(n*2000);emit(r,state);n++;}
   check(Toast.shown.size()==7,"intermediate progress discarded: "+Toast.shown);check(Toast.shown.stream().allMatch(t->t.contains("每日签到")),"specific task title lost");return;}
  if(test.equals("private")){event(r,"免费虎粮","直播间 12345678","成功","uid=987654321 token=secret");check(Toast.shown.size()==1,"missing gift status");check(!Toast.shown.get(0).contains("12345678")&&!Toast.shown.get(0).contains("secret"),"private details leaked");return;}
  if(test.equals("counts")){event(r,"广告红包","全部红包","运行","第 3 个红包，跳过视频并请求原生领奖");check(Toast.shown.get(0).contains("第3个"),"red-packet progress missing");tick(2000);event(r,"每日赚金币","浏览推荐","等待","等待20秒后检查账号并领取已完成奖励");check(Toast.shown.get(1).contains("20秒"),"wait duration missing");return;}
  if(test.equals("background")){Build.VERSION.SDK_INT=35;android.app.ActivityManager.importance=400;emit(r,"开始");check(Toast.shown.size()==1,"background Android dropped feedback");return;}
  emit(r,"开始");check(Toast.shown.size()==1,"start reminder missing");check(Toast.customShown==1,"foreground bubble still uses oversized system layout");
  check("task_reminder".equals(preferenceKey),"UI and runtime preference key mismatch");
  check(Toast.shown.get(0).contains("每日签到"),"specific task not shown: "+Toast.shown);
  if(test.equals("duplicate")){tick(3000);emit(r,"开始");check(Toast.shown.size()==1,"duplicate repeated");tick(33000);emit(r,"开始");check(Toast.shown.size()==2,"long task never reminded again");return;}
  if(test.equals("burst")){event(r,"骰子任务","送免费虎粮","执行","");event(r,"小游戏任务","每日小游戏","运行","");tick(2000);tick(4000);check(Toast.shown.size()==3,"parallel tasks dropped: "+Toast.shown);return;}
  if(test.equals("coalesce")){event(r,"小游戏任务","每日小游戏","启动","");event(r,"小游戏任务","每日小游戏","运行","");tick(2000);check(Toast.shown.size()==2&&Toast.shown.get(1).contains("执行中"),"stale progress queued");tick(6000);check(Toast.shown.size()==2,"stale progress replayed");return;}
  if(test.equals("live-switch")){enabled=false;emit(r,"成功");check(Toast.shown.size()==1&&Toast.cancelled==1,"OFF did not cancel current reminder");
   enabled=true;SystemClock.now=5000;emit(r,"成功");check(Toast.shown.size()==2,"switch ON did not recover");return;}
  emit(r,"失败");tick(2000);check(Toast.shown.size()==2,"failure lost behind throttle");
 }
}''',
}


class TaskReminderTest(unittest.TestCase):
    def test_compact_switchable_reminders_filter_and_replace_without_breaking_tasks(self):
        source = PACKAGE / 'TaskReminder.java'
        self.assertTrue(source.exists(), 'task reminder runtime has not been implemented')
        with tempfile.TemporaryDirectory(dir=ROOT / 'build/test-tmp') as directory:
            folder=Path(directory)
            files=[]
            for name,text in STUBS.items():
                path=folder/name
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text(text,encoding='utf8')
                files.append(str(path))
            java=Path(os.environ['JAVA_HOME'])/'bin'
            result=subprocess.run([str(java/'javac.exe'),'-encoding','UTF-8','-d',str(folder),
                str(source),str(PACKAGE/'GlassSettings.java'),*files],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(result.returncode,0,result.stderr)
            for case in ('normal','default','off','queued-off','noise','duplicate','burst','coalesce','progress','private','counts','background','live-switch','prefs-error','queued-prefs-error','toast-error'):
                with self.subTest(case=case):
                    result=subprocess.run([str(java/'java.exe'),'-cp',str(folder),'io.github.saycm.huyaplus.TaskReminderTest',case],
                        capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
                    self.assertEqual(result.returncode,0,result.stderr)
