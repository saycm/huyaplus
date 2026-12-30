"""The Huya settings page must retain only its original rows."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_huya_loader_lifecycle import EXE, JDK, ROOT, SDK, SOURCES
from test_mine_entry_insertion import FIXTURES as MINE_FIXTURES


FIXTURES = {
    "android/graphics/drawable/Drawable.java": """
package android.graphics.drawable;
public class Drawable {
 public static class ConstantState {public Drawable newDrawable(android.content.res.Resources res){return new Drawable(this);}}
 private final ConstantState state;
 public Drawable(){this(new ConstantState());}
 private Drawable(ConstantState state){this.state=state;}
 public ConstantState getConstantState(){return state;}
}
""",
    "android/widget/TextView.java": """
package android.widget;
import android.content.res.ColorStateList;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
public class TextView extends android.view.View {
 public CharSequence text;
 private int gravity;
 private float size;
 private Drawable background,arrow;
 public TextView(android.content.Context context){super(context);}
 public void setText(CharSequence value){text=value;}
 public CharSequence getText(){return text;}
 public void setGravity(int value){gravity=value;}
 public int getGravity(){return gravity;}
 public float getTextSize(){return size;}
 public void setTextSize(int unit,float value){size=value;}
 public void setTextColor(ColorStateList colors){}
 public void setTextColor(int color){}
 public ColorStateList getTextColors(){return null;}
 public Typeface getTypeface(){return null;}
 public void setTypeface(Typeface typeface){}
 public Drawable getBackground(){return background;}
 public void setBackground(Drawable value){background=value;}
 public Drawable[] getCompoundDrawables(){return new Drawable[]{null,null,arrow,null};}
 public void setCompoundDrawablesWithIntrinsicBounds(Drawable left,Drawable top,Drawable right,Drawable bottom){arrow=right;}
}
""",
    "android/widget/ScrollView.java": """
package android.widget;
import android.content.Context;
public class ScrollView extends android.view.ViewGroup {
 public ScrollView(Context context){super(context);}
}
""",
    "androidx/cardview/widget/CardView.java": """
package androidx.cardview.widget;
import android.content.Context;
public class CardView extends android.view.ViewGroup {
 public CardView(Context context){super(context);}
}
""",
    "com/duowan/kiwi/settings/Setting.java": """
package com.duowan.kiwi.settings;
import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import androidx.cardview.widget.CardView;
import java.lang.reflect.Proxy;
import java.util.Collections;

public class Setting extends Activity {
 public final LinearLayout content=new LinearLayout(this);
 public final ScrollView scroll=new ScrollView(this);
 public final LinearLayout list=new LinearLayout(this);
 public final View before=new View(this),after=new View(this);
 public final TextView following=new TextView(this);
 public final CardView logoutCard=new CardView(this);
 public final View plain=new View(this);
 public Intent launched;
 public int request=-1,launches;
 public boolean noContent;

 public Setting(){
  list.setOrientation(LinearLayout.VERTICAL);
  following.setId(78);following.setText("私信设置");following.setGravity(16);following.setTextSize(0,44);
  following.setPadding(44,0,44,0);
  following.setBackground(new android.graphics.drawable.Drawable());
  following.setCompoundDrawablesWithIntrinsicBounds(null,null,new android.graphics.drawable.Drawable(),null);
  list.addView(before);list.addView(following,new LinearLayout.LayoutParams(-1,132));
  list.addView(after);list.addView(logoutCard);
  scroll.addView(list);content.addView(scroll);content.setAttached(true);
 }

 @Override public void onResume(){
  resumes++;
  content.hostCreated=true;
 }

 @Override public android.content.res.Resources getResources(){return new android.content.res.Resources();}

 @Override @SuppressWarnings("unchecked")
 public <T extends View> T findViewById(int id){
  return !noContent&&id==android.R.id.content?(T)content:null;
 }

 @Override public SharedPreferences getSharedPreferences(String name,int mode){
  return (SharedPreferences)Proxy.newProxyInstance(getClass().getClassLoader(),
   new Class<?>[]{SharedPreferences.class},(proxy,method,args)->{
    if("getAll".equals(method.getName()))return Collections.emptyMap();
    throw new AssertionError("Unexpected preference method: "+method.getName());
   });
 }

 @Override public void startActivityForResult(Intent intent,int code){
  launched=intent;request=code;launches++;
 }

 public void breakStructure(){
  content.removeView(scroll);
  content.addView(plain);
 }
}
""",
    "io/github/saycm/huyaplus/SettingsEntryInsertionTest.java": """
package io.github.saycm.huyaplus;
import android.view.View;
import android.widget.TextView;
import android.graphics.drawable.Drawable;
import com.duowan.kiwi.settings.Setting;
import io.github.libxposed.api.XposedModule;
import java.lang.reflect.Method;

public class SettingsEntryInsertionTest {
 static final String LABEL="虎牙 Plus 设置";
 static void check(boolean value,String message){if(!value)throw new AssertionError(message);}

 static Setting resume()throws Throwable{
  Setting setting=new Setting();
  XposedModule.call(setting,"onResume",new Class<?>[0]);
  return setting;
 }

 static View entry(Setting setting){return setting.list.findViewWithTag(LABEL);}

 public static void main(String[] args)throws Throwable{
  HuyaCompatEntry entry=new HuyaCompatEntry();
  Method install=HuyaCompatEntry.class.getDeclaredMethod("initializeHooks",ClassLoader.class);
  install.setAccessible(true);install.invoke(entry,SettingsEntryInsertionTest.class.getClassLoader());

  Setting setting=resume();View.drain();
  XposedModule.call(setting,"onResume",new Class<?>[0]);View.drain();
  check(setting.resumes==2&&entry(setting)==null&&setting.list.getChildCount()==4,
   "Moving Plus to Mine must leave Huya settings unchanged");
  check(setting.list.getChildAt(0)==setting.before&&setting.list.getChildAt(1)==setting.following
   &&setting.list.getChildAt(2)==setting.after&&setting.list.getChildAt(3)==setting.logoutCard,
   "Keep the host settings order and logout card");
 }
}
""",
}


class SettingsEntryInsertionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="huya-settings-entry-")
        cls.addClassCleanup(cls.temporary.cleanup)
        work = Path(cls.temporary.name)
        sources = []
        for name, content in {**SOURCES, **MINE_FIXTURES, **FIXTURES}.items():
            file = work / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(content, encoding="utf-8")
            sources.append(file)
        module = ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus"
        cls.classes = work / "classes"
        cls.android = SDK / "platforms/android-36/android.jar"
        result = subprocess.run([
            JDK / "bin" / ("javac" + EXE), "-J-Duser.language=en", "-J-Duser.country=US", "-encoding", "UTF-8", "-cp", cls.android,
            "-d", cls.classes, *sources, module / "HuyaCompatEntry.java", module / "FeatureContext.java", module / "FeatureRegistry.java", module / "CoreFeatureInstaller.java", module / "PageFeatureInstaller.java", module / "ContentFeatureInstaller.java", module / "TaskFeatureInstaller.java", module / "GlassSettings.java",
        ], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)

    def test_settings_entry_behavior(self):
        for scenario in ("original-settings",):
            with self.subTest(scenario=scenario):
                result = subprocess.run([
                    JDK / "bin" / ("java" + EXE), "-Duser.language=en", "-Duser.country=US",
                    "-Dfile.encoding=UTF-8", "-cp", os.pathsep.join(map(str, (self.classes, self.android))),
                    "io.github.saycm.huyaplus.SettingsEntryInsertionTest", scenario,
                ], capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
