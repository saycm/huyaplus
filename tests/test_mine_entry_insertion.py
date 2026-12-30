"""Exercise the Mine entry and independent card visibility controls."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_huya_loader_lifecycle import EXE, JDK, ROOT, SDK, SOURCES, QUALITY_SOURCES


FIXTURES = {
    "android/os/Handler.java": QUALITY_SOURCES["android/os/Handler.java"],
    "android/os/Looper.java": QUALITY_SOURCES["android/os/Looper.java"],
    "android/content/res/Resources.java": """
package android.content.res;
public class Resources {
 public int queries;public boolean lateLoaded;
 public int getIdentifier(String name,String type,String pkg){
  queries++;if(name.equals("late"))return lateLoaded?155:0;
  int index=java.util.List.of("user_info_panel","im_setting","lizard_container","wallet_container",
   "single_line_container","sl_title","my_tab_modules_list","title_view").indexOf(name);
  return index<0?0:index+77;
 }
 public Configuration getConfiguration(){return new Configuration();}
 public android.util.DisplayMetrics getDisplayMetrics(){return new android.util.DisplayMetrics();}
}
""",
    "android/content/res/Configuration.java": """
package android.content.res;
public class Configuration {public int uiMode,orientation;public static final int UI_MODE_NIGHT_MASK=48,UI_MODE_NIGHT_YES=32,ORIENTATION_LANDSCAPE=2;}
""",
    "android/graphics/drawable/Drawable.java": """
package android.graphics.drawable;
public class Drawable {
 public static class ConstantState {public Drawable newDrawable(android.content.res.Resources res){return new Drawable();}}
 public ConstantState getConstantState(){return new ConstantState();}
}
""",
    "android/util/DisplayMetrics.java": """
package android.util;
public class DisplayMetrics {public float density=1;}
""",
    "android/view/ViewTreeObserver.java": """
package android.view;
public class ViewTreeObserver {
 public interface OnGlobalLayoutListener {void onGlobalLayout();}
 public final java.util.List<OnGlobalLayoutListener> listeners=new java.util.ArrayList<>();
 public void addOnGlobalLayoutListener(OnGlobalLayoutListener listener){listeners.add(listener);}
 public void removeOnGlobalLayoutListener(OnGlobalLayoutListener listener){listeners.remove(listener);}
 public boolean isAlive(){return true;}
 public void dispatch(){for(OnGlobalLayoutListener listener:java.util.List.copyOf(listeners))listener.onGlobalLayout();}
}
""",
    "android/graphics/drawable/GradientDrawable.java": """
package android.graphics.drawable;
public class GradientDrawable extends Drawable {
 public void setColor(int value){} public void setCornerRadius(float value){}
}
""",
    "android/widget/TextView.java": """
package android.widget;
public class TextView extends android.view.View {
 private CharSequence text="";
 public TextView(android.content.Context context){super(context);}
 public void setText(CharSequence value){text=value;}
 public CharSequence getText(){return text;}
 public void setGravity(int value){} public int getGravity(){return 16;}
 public void setTextSize(int unit,float value){} public float getTextSize(){return 16;}
 public void setTextColor(int color){} public void setTextColor(android.content.res.ColorStateList color){}
 public android.content.res.ColorStateList getTextColors(){return null;}
 public android.graphics.Typeface getTypeface(){return null;}
 public void setTypeface(android.graphics.Typeface value){}
 public android.graphics.drawable.Drawable[] getCompoundDrawables(){return new android.graphics.drawable.Drawable[4];}
 public void setCompoundDrawablesWithIntrinsicBounds(android.graphics.drawable.Drawable left,android.graphics.drawable.Drawable top,
  android.graphics.drawable.Drawable right,android.graphics.drawable.Drawable bottom){}
}
""",
    "android/content/Intent.java": """
package android.content;
import android.os.Bundle;
public class Intent {
 public String packageName,className,action;
 private final java.util.Map<String,Bundle> extras=new java.util.HashMap<>();
 public Intent(){}
 public Intent(String action){this.action=action;}
 public Intent setClassName(String pkg,String cls){packageName=pkg;className=cls;return this;}
 public Intent putExtra(String key,Bundle value){extras.put(key,value);return this;}
 public Bundle getBundleExtra(String key){return extras.get(key);}
 public String getAction(){return action;}
 public android.content.ComponentName getComponent(){
  return className==null?null:new android.content.ComponentName(packageName,className);
 }
}
""",
    "android/view/ViewParent.java": """
package android.view;
public interface ViewParent { ViewParent getParent(); }
""",
    "android/view/View.java": """
package android.view;
import android.content.Context;
import android.content.res.Resources;
import java.util.ArrayDeque;
import java.util.Queue;
public class View {
 public static final int VISIBLE=0,INVISIBLE=4,GONE=8;
 public static final Queue<Runnable> posted=new ArrayDeque<>();
 protected final Context context;
 private int id,visibility;
 private Object tag;
 private boolean attached;
 private final Queue<Runnable> pending=new ArrayDeque<>();
 private final java.util.List<OnAttachStateChangeListener> attachments=new java.util.ArrayList<>();
 private ViewGroup parent;
 private ViewGroup.LayoutParams params;
 private OnClickListener click;
 public boolean hostCreated;
 public View(Context context){this.context=context;}
 public Context getContext(){return context;}
 public Resources getResources(){return context.getResources();}
 public ViewParent getParent(){return parent;}
 public void setParent(ViewGroup value){parent=value;}
 public ViewGroup.LayoutParams getLayoutParams(){return params;}
 public void setLayoutParams(ViewGroup.LayoutParams value){params=value;}
 private int paddingLeft,paddingRight;
 public int getPaddingLeft(){return paddingLeft;}
 public int getPaddingRight(){return paddingRight;}
 public void setPadding(int left,int top,int right,int bottom){paddingLeft=left;paddingRight=right;}
 public android.graphics.drawable.Drawable getBackground(){return null;}
 public void setBackground(android.graphics.drawable.Drawable drawable){}
 public void setAttached(boolean value){
  if(attached==value)return;
  attached=value;
  if(value){posted.addAll(pending);pending.clear();}
  for(OnAttachStateChangeListener listener:java.util.List.copyOf(attachments)){
   if(value)listener.onViewAttachedToWindow(this);else listener.onViewDetachedFromWindow(this);
  }
 }
 public boolean isAttachedToWindow(){return attached;}
 public void setId(int value){id=value;}
 @SuppressWarnings("unchecked") public <T extends View> T findViewById(int value){
  return id==value?(T)this:null;
 }
 public void setTag(Object value){tag=value;}
 @SuppressWarnings("unchecked") public <T extends View> T findViewWithTag(Object value){
  return java.util.Objects.equals(tag,value)?(T)this:null;
 }
 public interface OnClickListener {void onClick(View view);}
 public void setOnClickListener(OnClickListener value){click=value;}
 public boolean performClick(){if(click==null)return false;click.onClick(this);return true;}
 public boolean post(Runnable action){
  if(!hostCreated)throw new AssertionError("Queue only after original onViewCreated returns");
  return attached?posted.add(action):pending.add(action);
 }
 public static void drain(){
  while(!posted.isEmpty()||!android.os.Handler.callbacks.isEmpty()){
   while(!posted.isEmpty())posted.remove().run();
   if(!android.os.Handler.callbacks.isEmpty())android.os.Handler.callbacks.remove().run();
  }
 }
 public void setVisibility(int value){visibility=value;}
 public int getVisibility(){return visibility;}
 public boolean isShown(){return visibility==VISIBLE&&(parent==null||parent.isShown());}
 public View getRootView(){return parent==null?this:parent.getRootView();}
 public ViewTreeObserver observer=new ViewTreeObserver();
 public ViewTreeObserver getViewTreeObserver(){return observer;}
 public interface OnAttachStateChangeListener {
  void onViewAttachedToWindow(View view); void onViewDetachedFromWindow(View view);
 }
 public interface OnLayoutChangeListener {
  void onLayoutChange(View view,int l,int t,int r,int b,int oldL,int oldT,int oldR,int oldB);
 }
 public void addOnAttachStateChangeListener(OnAttachStateChangeListener listener){attachments.add(listener);}
 public void removeOnAttachStateChangeListener(OnAttachStateChangeListener listener){attachments.remove(listener);}
 public void addOnLayoutChangeListener(OnLayoutChangeListener listener){}
}
""",
    "android/view/ViewGroup.java": """
package android.view;
import android.content.Context;
import java.util.ArrayList;
public class ViewGroup extends View implements ViewParent {
 private final ArrayList<View> children=new ArrayList<>();
 public ViewGroup(Context context){super(context);}
 public static class LayoutParams {
  public static final int MATCH_PARENT=-1,WRAP_CONTENT=-2;
  public int width,height;
  public LayoutParams(int width,int height){this.width=width;this.height=height;}
 }
 public void addView(View child){addView(child,children.size(),new LayoutParams(-1,-2));}
 public void addView(View child,LayoutParams params){addView(child,children.size(),params);}
 public void addView(View child,int index,LayoutParams params){
  if(child.getParent()!=null)throw new AssertionError("View already has a parent");
  children.add(index,child);child.setParent(this);child.setLayoutParams(params);child.setAttached(isAttachedToWindow());
 }
 public void removeView(View child){
  if(children.remove(child)){child.setParent(null);child.setAttached(false);}
 }
 public int indexOfChild(View child){return children.indexOf(child);}
 public int getChildCount(){return children.size();}
 public View getChildAt(int index){return children.get(index);}
 @Override public void setAttached(boolean value){
  super.setAttached(value);for(View child:children)child.setAttached(value);
 }
 @Override public <T extends View> T findViewById(int id){
  T found=super.findViewById(id);if(found!=null)return found;
  for(View child:children){found=child.findViewById(id);if(found!=null)return found;}return null;
 }
 @Override public <T extends View> T findViewWithTag(Object tag){
  T found=super.findViewWithTag(tag);if(found!=null)return found;
  for(View child:children){found=child.findViewWithTag(tag);if(found!=null)return found;}return null;
 }
}
""",
    "android/widget/LinearLayout.java": """
package android.widget;
import android.content.Context;
public class LinearLayout extends android.view.ViewGroup {
 public static final int HORIZONTAL=0,VERTICAL=1;
 private int orientation=HORIZONTAL;
 public LinearLayout(Context context){super(context);}
 public int getOrientation(){return orientation;}
 public void setOrientation(int value){orientation=value;}
 public void setWeightSum(float value){}
 public static class LayoutParams extends android.view.ViewGroup.LayoutParams {
  public int topMargin,bottomMargin,leftMargin,rightMargin;
  public LayoutParams(int width,int height){super(width,height);}
  public LayoutParams(int width,int height,float weight){super(width,height);}
 }
}
""",
    "com/duowan/kiwi/my/MyRecordNew.java": """
package com.duowan.kiwi.my;
public class MyRecordNew {
 public int calls;
 public android.view.View view;
 public android.view.View getView(){return view;}
 public void onViewCreated(android.view.View root,android.os.Bundle state){
  calls++;root.hostCreated=true;view=root;
 }
 public void onResume(){} public void onVisibleToUser(){} public void refreshModuleList(){}
}
""",
    "io/github/saycm/huyaplus/MineEntryInsertionTest.java": """
package io.github.saycm.huyaplus;
import android.app.Activity;
import android.content.res.Resources;
import android.os.Bundle;
import android.view.View;
import android.widget.LinearLayout;
import com.duowan.kiwi.my.MyRecordNew;
import io.github.libxposed.api.XposedModule;
import java.lang.reflect.Method;
import java.lang.reflect.Field;
import java.lang.reflect.Proxy;
import java.util.*;
import android.content.Intent;
import android.content.SharedPreferences;
import android.widget.TextView;

public class MineEntryInsertionTest {
 static final String LABEL="虎牙 Plus 设置";
 static void check(boolean value,String message){if(!value)throw new AssertionError(message);}
 static final class Host extends Activity {
  final Resources resources=new Resources();
  Intent launched;int launches;
  public Resources getResources(){return resources;}
  public SharedPreferences getSharedPreferences(String name,int mode){
   return (SharedPreferences)Proxy.newProxyInstance(getClass().getClassLoader(),
    new Class<?>[]{SharedPreferences.class},(proxy,method,args)->Collections.emptyMap());
  }
  public void startActivityForResult(Intent intent,int request){launched=intent;launches++;}
 }
 static final class Page {
  final Host host=new Host();
  final LinearLayout root=new LinearLayout(host),list=new LinearLayout(host);
  final View before=new View(host),panel=new View(host),following=new View(host),after=new View(host);
  final View wallet=new View(host);
  final LinearLayout task=new LinearLayout(host),modules=new LinearLayout(host),game=new LinearLayout(host);
  final View unknown=new View(host);
  final MyRecordNew page=new MyRecordNew();
  int followClicks;
  Page(){
   root.setOrientation(LinearLayout.VERTICAL);list.setOrientation(LinearLayout.VERTICAL);
   panel.setId(77);list.setId(79);root.addView(list);
   list.addView(before);list.addView(panel);list.addView(following);list.addView(after);
   wallet.setId(80);task.setId(81);modules.setId(83);
   TextView taskTitle=new TextView(host);taskTitle.setId(82);taskTitle.setText("任务中心");task.addView(taskTitle);
   TextView gameTitle=new TextView(host);gameTitle.setId(84);gameTitle.setText("我的游戏");game.addView(gameTitle);
   modules.addView(game);modules.addView(unknown);list.addView(wallet);list.addView(task);list.addView(modules);
   following.setOnClickListener(view->followClicks++);root.setAttached(true);
  }
  void create()throws Throwable{
   XposedModule.call(page,"onViewCreated",new Class<?>[]{View.class,Bundle.class},root,null);
   check(page.calls>0&&root.hostCreated,"The original host callback must run");
  }
  View entry(){return root.findViewWithTag(LABEL);}
  void unchanged(){
   check(list.indexOfChild(before)<list.indexOfChild(panel)&&list.indexOfChild(panel)<list.indexOfChild(following)
    &&list.indexOfChild(following)<list.indexOfChild(after),"Keep original host row order");
   check(following.performClick()&&followClicks==1,"My Following must retain its original listener");
  }
 }
 public static void main(String[] args)throws Throwable{
  HuyaCompatEntry entry=new HuyaCompatEntry();
  var featureField=HuyaCompatEntry.class.getDeclaredField("mineHooks");featureField.setAccessible(true);
  Object installedHooks=featureField.get(entry);
  Method install=installedHooks.getClass().getDeclaredMethod("hookMinePage",ClassLoader.class);
  install.setAccessible(true);install.invoke(installedHooks,MineEntryInsertionTest.class.getClassLoader());
  if(args[0].equals("resource-cache")){
   Page page=new Page();Method lookup=installedHooks.getClass().getDeclaredMethod("mineView",View.class,String.class);lookup.setAccessible(true);
   for(int i=0;i<20;i++)lookup.invoke(installedHooks,page.root,"wallet_container");
   check(page.host.resources.queries==1,"layout callbacks repeatedly resolved a known resource id");
   lookup.invoke(installedHooks,page.root,"late");page.host.resources.lateLoaded=true;
   View late=new View(page.host);late.setId(155);page.root.addView(late);
   check(lookup.invoke(installedHooks,page.root,"late")==late,"missing id was cached across dynamic resource availability");return;
  }
  Set<String> hidden=new HashSet<>();
  Field prefs=HuyaCompatEntry.class.getDeclaredField("prefs");prefs.setAccessible(true);
  prefs.set(entry,Proxy.newProxyInstance(MineEntryInsertionTest.class.getClassLoader(),
   new Class<?>[]{SharedPreferences.class},(proxy,method,values)->hidden.contains(values[0])));
  Page page=new Page();
  if("delayed-visibility".equals(args[0])){
   hidden.add("mine_card_hidden/wallet");page.wallet.setVisibility(View.GONE);
  }
  page.create();
  check(page.entry()==null,"Wait for the original page creation to complete");View.drain();
  if("entry".equals(args[0])){
   check(page.entry()!=null&&page.list.getChildCount()==8,"Add the Plus entry to Mine");
   page.create();View.drain();check(page.list.getChildCount()==8,"Never duplicate the entry");
   page.unchanged();check(page.entry().performClick()&&page.host.launches==1,"Entry must be clickable");
   check("io.github.saycm.huyaplus.GlassDashboardActivity".equals(page.host.launched.className),"Open module home");
  }else if("detached".equals(args[0])){
   Page detached=new Page();detached.create();detached.root.setAttached(false);View.drain();
   check(detached.entry()==null,"Never insert into a detached view");
  }else if("late-refresh".equals(args[0])){
   hidden.addAll(List.of("mine_card_hidden/wallet","mine_card_hidden/task_center","mine_card_hidden/games"));
   XposedModule.call(page.page,"onResume",new Class<?>[0]);View.drain();
   page.wallet.setVisibility(View.VISIBLE);page.task.setVisibility(View.VISIBLE);page.game.setVisibility(View.VISIBLE);
   page.root.observer.dispatch();
   check(page.wallet.getVisibility()==View.GONE&&page.task.getVisibility()==View.GONE&&page.game.getVisibility()==View.GONE,
    "Asynchronous host binding must not reveal hidden cards");
   check(page.root.observer.listeners.size()==1,"Register one listener per Mine root");
  }else if("delayed-visibility".equals(args[0])){
   page.wallet.setVisibility(View.VISIBLE);page.root.observer.dispatch();
   check(page.wallet.getVisibility()==View.GONE,"Keep delayed wallet data hidden while enabled");
   hidden.clear();XposedModule.call(page.page,"onResume",new Class<?>[0]);View.drain();
   check(page.wallet.getVisibility()==View.VISIBLE,"Restore wallet after the host loads it while hidden");
   for(int visibility:new int[]{View.GONE,View.INVISIBLE,View.VISIBLE}){
    Page original=new Page();original.wallet.setVisibility(visibility);
    hidden.add("mine_card_hidden/wallet");original.create();View.drain();
    hidden.clear();XposedModule.call(original.page,"onResume",new Class<?>[0]);View.drain();
    check(original.wallet.getVisibility()==visibility,"Keep the original host visibility without delayed data");
   }
  }else if("observer-lifecycle".equals(args[0])){
   hidden.add("mine_card_hidden/wallet");
   for(int cycle=0;cycle<3;cycle++){
    android.view.ViewTreeObserver previous=page.root.observer;
    check(previous.listeners.size()==1,"Register exactly one layout observer");
    page.root.setAttached(false);
    check(previous.listeners.isEmpty(),"Detach must release the shared window observer");
    page.root.observer=new android.view.ViewTreeObserver();page.root.setAttached(true);View.drain();
    check(page.root.observer.listeners.size()==1,"Reattach must restore exactly one observer");
    page.wallet.setVisibility(View.VISIBLE);page.root.observer.dispatch();
    check(page.wallet.getVisibility()==View.GONE,"Reattached pages must keep delayed cards hidden");
   }
   page.root.setAttached(false);
   check(page.root.observer.listeners.isEmpty(),"Final detach must remove the layout observer");
  }else{
   String[] keys={"mine_card_hidden/wallet","mine_card_hidden/task_center","mine_card_hidden/games"};
   View[] views={page.wallet,page.task,page.game};
   for(int combination=0;combination<8;combination++){
    hidden.clear();for(int index=0;index<3;index++)if((combination&(1<<index))!=0)hidden.add(keys[index]);
    XposedModule.call(page.page,"refreshModuleList",new Class<?>[0]);View.drain();
    for(int index=0;index<3;index++)check(views[index].getVisibility()==(hidden.contains(keys[index])?View.GONE:View.VISIBLE),
     "Switch must independently hide and restore "+keys[index]);
    check(page.unknown.getVisibility()==View.VISIBLE&&page.modules.getVisibility()==View.VISIBLE,
     "Keep unrelated modules and their container");
   }
  }
 }
}
""",
}


class MineEntryInsertionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="huya-mine-entry-")
        cls.addClassCleanup(cls.temporary.cleanup)
        work = Path(cls.temporary.name)
        sources = []
        for name, content in {**SOURCES, **FIXTURES}.items():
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

    def run_probe(self, scenario):
        result = subprocess.run([
            JDK / "bin" / ("java" + EXE), "-Duser.language=en", "-Duser.country=US",
            "-Dfile.encoding=UTF-8", "-cp", os.pathsep.join(map(str, (self.classes, self.android))),
            "io.github.saycm.huyaplus.MineEntryInsertionTest", scenario,
        ], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_mine_entry_opens_home_and_deduplicates(self):
        self.run_probe('entry')

    def test_all_eight_card_switch_combinations_restore_original_views(self):
        self.run_probe('cards')

    def test_detached_page_is_unchanged(self):
        self.run_probe('detached')

    def test_late_host_refresh_cannot_reveal_hidden_cards(self):
        self.run_probe('late-refresh')

    def test_unhide_restores_cards_loaded_after_the_initial_hide(self):
        self.run_probe('delayed-visibility')

    def test_layout_observers_are_released_and_restored_across_attachments(self):
        self.run_probe('observer-lifecycle')

    def test_positive_resource_ids_are_cached_but_missing_ids_can_recover(self):
        self.run_probe('resource-cache')


if __name__ == "__main__":
    unittest.main()
