"""Exercise the API 102 dynamic ClassLoader lifecycle against the real module entry."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SDK = Path(os.environ["ANDROID_HOME"])
JDK = Path(os.environ["JAVA_HOME"])
EXE = ".exe" if os.name == "nt" else ""

SOURCES = {
    "android/net/Uri.java": """
package android.net;
public class Uri {
 private final String value;
 private Uri(String value){this.value=value;}
 public static Uri parse(String value){return new Uri(value);}
 public String getScheme(){return java.net.URI.create(value).getScheme();}
 public String toString(){return value;}
 public Builder buildUpon(){return new Builder(value);}
 public static class Builder {
  private String value;
  Builder(String value){this.value=value;}
  public Builder appendPath(String path){value+="/"+path;return this;}
  public Uri build(){return Uri.parse(value);}
 }
}
""",
    "android/app/Application.java": """
package android.app;
public class Application extends android.content.Context {
 public void attach(android.content.Context context){}
 public static String getProcessName(){return "com.duowan.kiwi";}
}
""",
    "android/content/Context.java": """
package android.content;
public class Context {
 public static final int MODE_PRIVATE=0,RECEIVER_EXPORTED=2;
 public Context getApplicationContext(){return this;}
 public ClassLoader getClassLoader(){return getClass().getClassLoader();}
 public String getPackageCodePath(){return "base.apk";}
 public android.content.pm.PackageManager getPackageManager(){return new android.content.pm.PackageManager();}
 public android.content.res.Resources getResources(){return null;}
 public ContentResolver getContentResolver(){return new ContentResolver();}
 public SharedPreferences getSharedPreferences(String name,int mode){return null;}
 public void startActivity(Intent intent){}
 public Intent registerReceiver(BroadcastReceiver receiver,IntentFilter filter){return null;}
 public Intent registerReceiver(BroadcastReceiver receiver,IntentFilter filter,int flags){return null;}
 public void unregisterReceiver(BroadcastReceiver receiver){}
}
""",
    "android/app/Activity.java": """
package android.app;
public class Activity extends android.content.Context {
 public int displayId,resumes,pauses;
 public void onCreate(android.os.Bundle state){}
 public void onResume(){resumes++;}
 public void onPause(){pauses++;}
 public void startActivityForResult(android.content.Intent intent,int requestCode){}
 public void startActivityForResult(android.content.Intent intent,int requestCode,android.os.Bundle options){}
 public boolean isFinishing(){return false;}
 public boolean isDestroyed(){return false;}
 public boolean hasWindowFocus(){return true;}
 public <T extends android.view.View> T findViewById(int id){return null;}
 public android.content.pm.PackageManager getPackageManager(){return new android.content.pm.PackageManager();}
 public android.content.Context getApplicationContext(){return this;}
 public android.content.ContentResolver getContentResolver(){
  return new android.content.ContentResolver();
 }
}
""",
    "android/content/pm/PackageManager.java": """
package android.content.pm;
public class PackageManager {
 public static String huyaVersion="13.6.1";
 public static class NameNotFoundException extends Exception {}
 public PackageInfo getPackageInfo(String name,int flags)throws NameNotFoundException{
  if(!"com.duowan.kiwi".equals(name)||huyaVersion==null)throw new NameNotFoundException();
  PackageInfo info=new PackageInfo();info.versionName=huyaVersion;return info;
 }
 public PackageInfo getPackageArchiveInfo(String path,int flags){return new PackageInfo();}
 public String[] getPackagesForUid(int uid){return new String[]{"com.duowan.kiwi"};}
}
""",
    "android/content/pm/PackageInfo.java": """
package android.content.pm;
public class PackageInfo {public String versionName;public long getLongVersionCode(){return 38;}}
""",
    "android/content/ContentResolver.java": """
package android.content;
import android.os.Bundle;
public class ContentResolver {
 public static int rootChecks;
 public Bundle call(String authority,String method,String arg,Bundle extras){
  if(!"io.github.saycm.huyaplus.tasks".equals(authority)||!"verify_root".equals(method))
   throw new AssertionError("Unexpected provider call: "+method);
  rootChecks++;
  throw new IllegalArgumentException("provider unavailable");
 }
 public Bundle call(android.net.Uri uri,String method,String arg,Bundle extras){return null;}
 public void notifyChange(android.net.Uri uri,android.database.ContentObserver observer){}
}
""",
    "android/os/Bundle.java": """
package android.os;
public class Bundle {
 private final java.util.Map<String,Object> values=new java.util.HashMap<>();
 public void putBoolean(String key,boolean value){values.put(key,value);}
 public boolean getBoolean(String key){return Boolean.TRUE.equals(values.get(key));}
 public boolean getBoolean(String key,boolean fallback){return (Boolean)values.getOrDefault(key,fallback);}
 public void putString(String key,String value){values.put(key,value);}
 public String getString(String key){return getString(key,null);}
 public String getString(String key,String fallback){return (String)values.getOrDefault(key,fallback);}
 public java.util.Set<String> keySet(){return values.keySet();}
 public int size(){return values.size();}
 public boolean isEmpty(){return values.isEmpty();}
 public void putLong(String key,long value){values.put(key,value);}
 public long getLong(String key){return (Long)values.getOrDefault(key,0L);}
 public void putInt(String key,int value){values.put(key,value);}
 public int getInt(String key,int fallback){return (Integer)values.getOrDefault(key,fallback);}
 public <T> void putParcelableArrayList(String key,java.util.ArrayList<T> value){values.put(key,value);}
 @SuppressWarnings("unchecked")
 public <T> java.util.ArrayList<T> getParcelableArrayList(String key){
  return (java.util.ArrayList<T>)values.get(key);
 }
}
""",
    "android/util/Log.java": """
package android.util;
public final class Log {
 public static final int INFO=4;
 public static final int WARN=5;
 public static final int ERROR=6;
 public static int i(String tag,String message){return 0;}
 public static int w(String tag,String message){return 0;}
 public static int w(String tag,String message,Throwable throwable){return 0;}
}
""",
    "io/github/libxposed/api/XposedModule.java": """
package io.github.libxposed.api;
import java.lang.reflect.*;
import java.util.*;
public abstract class XposedModule {
 static final Map<Executable,Hooker> hooks=new LinkedHashMap<>();
 public static final int PRIORITY_HIGHEST=Integer.MAX_VALUE;
 public interface ModuleLoadedParam {
  String getProcessName();
 }
 public interface PackageReadyParam {
  String getPackageName();
  boolean isFirstPackage();
  ClassLoader getClassLoader();
 }
 public interface HotReloadingParam {}
 public interface Hooker {
  Object intercept(Chain chain) throws Throwable;
 }
 public interface HookHandle {
  void unhook();
 }
 public interface HookBuilder {
  HookBuilder setPriority(int priority);
  HookBuilder setExceptionMode(ExceptionMode mode);
  HookBuilder setId(String id);
  HookHandle intercept(Hooker hooker);
 }
 public enum ExceptionMode {DEFAULT,PROTECTIVE,PASSTHROUGH}
 public interface Chain {
  Executable getExecutable();
  Object getThisObject();
  List<Object> getArgs();
  Object getArg(int index);
  Object proceed() throws Throwable;
  Object proceed(Object[] args) throws Throwable;
 }
 public int getApiVersion(){return 102;}
 public static final long PROP_CAP_SYSTEM=1L;
 public static String frameworkName="LSPosed";
 public static long frameworkProperties=1L;
 public static String frameworkFailure="";
 public static long consentVersion=38;
 public static boolean consentUnavailable;
 public android.content.pm.ApplicationInfo getModuleApplicationInfo(){return new android.content.pm.ApplicationInfo();}
 public static int preferenceReads;
 public static int rootReads;
 public static String rootStatus="granted";
 public String getFrameworkName(){
  if("name".equals(frameworkFailure))throw new IllegalStateException("unavailable");
  return frameworkName;
 }
 public long getFrameworkProperties(){
  if("properties".equals(frameworkFailure))throw new IllegalStateException("unavailable");
  if("linkage".equals(frameworkFailure))throw new NoSuchMethodError("unavailable");
  return frameworkProperties;
 }
 public android.content.SharedPreferences getRemotePreferences(String name){
  if("risk_notice".equals(name)){
   if(consentUnavailable)throw new IllegalStateException("consent unavailable");
   return (android.content.SharedPreferences)java.lang.reflect.Proxy.newProxyInstance(
    getClass().getClassLoader(),new Class<?>[]{android.content.SharedPreferences.class},
    (proxy,method,args)->consentVersion);
  }
  if("root_access".equals(name)){
   rootReads++;
   if("unavailable".equals(rootStatus))throw new IllegalStateException("service unavailable");
   if("missing".equals(rootStatus))return null;
   return (android.content.SharedPreferences)java.lang.reflect.Proxy.newProxyInstance(
    getClass().getClassLoader(),new Class<?>[]{android.content.SharedPreferences.class},
    (proxy,method,args)->"root_granted".equals(args[0])&&"granted".equals(rootStatus));
  }
  preferenceReads++;return null;
 }
 public void onModuleLoaded(ModuleLoadedParam param){}
 public void onPackageReady(PackageReadyParam param){}
 public boolean onHotReloading(HotReloadingParam param){return false;}
 public void log(int priority,String tag,String message){}
 public void log(int priority,String tag,String message,Throwable throwable){}
 public HookBuilder hook(Executable origin){
  return new HookBuilder(){
   public HookBuilder setPriority(int priority){return this;}
   public HookBuilder setExceptionMode(ExceptionMode mode){return this;}
   public HookBuilder setId(String id){return this;}
   public HookHandle intercept(Hooker hooker){
    hooks.put(origin,hooker);
    return new HookHandle(){
     public void unhook(){hooks.remove(origin);}
    };
   }
  };
 }
 public static Object call(Object target,String name,Class<?>[] types,Object...args)
   throws Throwable {
  Method method;
  try {
   method=target.getClass().getMethod(name,types);
  }catch(NoSuchMethodException exception){
   method=target.getClass().getDeclaredMethod(name,types);
  }
  Hooker hooker=hooks.get(method);
  if(hooker==null)return invoke(method,target,args);
  return hooker.intercept(new TestChain(method,target,args));
 }
 public static Object invokeHook(Executable origin,Chain chain) throws Throwable {
  Hooker hooker=hooks.get(origin);
  if(hooker==null)throw new AssertionError("Hook not installed: "+origin);
  return hooker.intercept(chain);
 }
 static Object invoke(Method method,Object target,Object[] args) throws Throwable {
  method.setAccessible(true);
  try {
   return method.invoke(target,args);
  }catch(InvocationTargetException exception){
   throw exception.getCause();
  }
 }
 static final class TestChain implements Chain {
  final Method method;
  final Object target;
  final Object[] args;
  TestChain(Method method,Object target,Object[] args){
   this.method=method;this.target=target;this.args=args;
  }
  public Executable getExecutable(){return method;}
  public Object getThisObject(){return target;}
  public List<Object> getArgs(){return Collections.unmodifiableList(Arrays.asList(args));}
  public Object getArg(int index){return args[index];}
  public Object proceed() throws Throwable {return invoke(method,target,args);}
  public Object proceed(Object[] values) throws Throwable {
   return invoke(method,target,values);
  }
 }
}
""",
    "io/github/libxposed/api/FrameworkGateTest.java": """
package io.github.libxposed.api;
import io.github.saycm.huyaplus.HuyaCompatEntry;
public final class FrameworkGateTest {
 public static void main(String[] args){
  XposedModule.frameworkName="null".equals(args[0])?null:args[0];
  XposedModule.frameworkProperties=Long.parseLong(args[1]);
  XposedModule.frameworkFailure=args[2];
  boolean allowed=Boolean.parseBoolean(args[3]);
  final int[] loaderReads={0};
  HuyaCompatEntry entry=new HuyaCompatEntry();
  entry.onModuleLoaded(()->"com.duowan.kiwi");
  entry.onPackageReady(new XposedModule.PackageReadyParam(){
   public String getPackageName(){return "com.duowan.kiwi";}
   public boolean isFirstPackage(){return true;}
   public ClassLoader getClassLoader(){loaderReads[0]++;return getClass().getClassLoader();}
  });
  if((allowed&&XposedModule.hooks.size()<2)||(!allowed&&!XposedModule.hooks.isEmpty()))
   throw new AssertionError("Unexpected hooks for framework: "+args[0]);
  if((allowed&&(XposedModule.preferenceReads<1||loaderReads[0]<1))
   ||(!allowed&&(XposedModule.preferenceReads!=0||loaderReads[0]!=0)))
   throw new AssertionError("Rejected framework accessed preferences or class loader");
 }
}
""",
    "LoaderLifecycleTest.java": """
import java.io.*;
import java.net.*;
import java.util.*;
import io.github.libxposed.api.XposedModule;
import io.github.saycm.huyaplus.HuyaCompatEntry;
public class LoaderLifecycleTest {
 static final class Recorder extends ClassLoader {
  final List<String> requests=new ArrayList<>();
  public Class<?> loadClass(String name) throws ClassNotFoundException {
   if("android.app.Activity".equals(name))return android.app.Activity.class;
   if("android.app.Application".equals(name))return android.app.Application.class;
   requests.add(name);
   throw new ClassNotFoundException(name);
  }
 }
 static final class ActivityLoader extends ClassLoader {
  final List<String> requests=new ArrayList<>();
  ActivityLoader(){super(LoaderLifecycleTest.class.getClassLoader());}
  public Class<?> loadClass(String name) throws ClassNotFoundException {
   if("LoaderActivity".equals(name)){
    Class<?> loaded=findLoadedClass(name);
    if(loaded!=null)return loaded;
    try(InputStream input=LoaderLifecycleTest.class.getResourceAsStream("/LoaderActivity.class")){
     if(input==null)throw new ClassNotFoundException(name);
     ByteArrayOutputStream output=new ByteArrayOutputStream();
     byte[] buffer=new byte[4096];
     for(int count;(count=input.read(buffer))!=-1;)output.write(buffer,0,count);
     byte[] bytes=output.toByteArray();
     return defineClass(name,bytes,0,bytes.length);
    }catch(IOException exception){
     throw new ClassNotFoundException(name,exception);
    }
   }
   if(name.startsWith("android.")||name.startsWith("java.")||name.startsWith("io.github.libxposed.")){
    return super.loadClass(name);
   }
   requests.add(name);
   if("ryxq.uzb".equals(name))return super.loadClass(name);
   throw new ClassNotFoundException(name);
  }
 }
 static final class Param implements XposedModule.PackageReadyParam {
  final String name;
  final ClassLoader loader;
  Param(String name,ClassLoader loader){this.name=name;this.loader=loader;}
  public String getPackageName(){return name;}
  public boolean isFirstPackage(){return true;}
  public ClassLoader getClassLoader(){return loader;}
 }
 public static void main(String[] args) {
  if(args.length>0)android.content.pm.PackageManager.huyaVersion=args[0];
  HuyaCompatEntry entry=new HuyaCompatEntry();
  Recorder other=new Recorder();
  entry.onPackageReady(new Param("com.example.unrelated",other));
  if(!other.requests.isEmpty())
   throw new AssertionError("Unrelated package initialized hooks: "+other.requests);

  Recorder target=new Recorder();
  entry.onPackageReady(new Param("com.duowan.kiwi",target));
  if(!target.requests.isEmpty())
   throw new AssertionError("Package-ready loader initialized business hooks: "+target.requests);

  try{
   ActivityLoader activityLoader=new ActivityLoader();
   Object activity=activityLoader.loadClass("LoaderActivity").getDeclaredConstructor().newInstance();
   try{
    XposedModule.invokeHook(
      android.app.Activity.class.getDeclaredMethod("onCreate",android.os.Bundle.class),
      new ActivityChain(activity));
   }catch(Throwable ignored){
    throw new AssertionError(ignored);
   }
   try {
    ryxq.uzb guide=new ryxq.uzb();
    XposedModule.call(guide,"shouldShowGuideDialog",new Class<?>[]{boolean.class},true);
    if(guide.showGuide)throw new AssertionError("startup guide flag remained enabled");
    if(!Boolean.FALSE.equals(XposedModule.call(guide,"shouldShowGuideDialog",new Class<?>[]{})))
     throw new AssertionError("startup guide remained visible");
    XposedModule.call(guide,"lock",new Class<?>[]{int.class},3);
    if(guide.locks!=1)throw new AssertionError("teenager mode lock was changed");
   }catch(Throwable failure){throw new AssertionError(failure);}
   for(String name:new String[]{
    "com.huya.kiwi.hyext.impl.modules.internal.HyExtAd",
    "com.duowan.kiwi.ad.helper.AmsAdHelper",
    "com.duowan.kiwi.adsplash.view.AdSplashFragment"})
    if(!activityLoader.requests.contains(name))
     throw new AssertionError("Activity loader was not used for "+name);

   int activityCount=activityLoader.requests.size();
   entry.onPackageReady(new Param("com.duowan.kiwi",target));
   if(activityLoader.requests.size()!=activityCount)
    throw new AssertionError("Hooks installed twice for the same Activity loader");
  }catch(ReflectiveOperationException exception){
   throw new AssertionError(exception);
  }
  if(entry.getApiVersion()!=102)
   throw new AssertionError("Expected libxposed API 102");
  if(entry.onHotReloading(null))
   throw new AssertionError("Unimplemented hot reload must be rejected");
  System.out.println("PASS: API 102 activity-loader lifecycle and duplicate guard");
 }
 static final class ActivityChain implements XposedModule.Chain {
  final Object activity;
  ActivityChain(Object activity){this.activity=activity;}
  public java.lang.reflect.Executable getExecutable(){return null;}
  public Object getThisObject(){return activity;}
  public List<Object> getArgs(){return Collections.emptyList();}
  public Object getArg(int index){throw new IndexOutOfBoundsException();}
  public Object proceed(){return null;}
  public Object proceed(Object[] args){return null;}
 }
}
""",
    "RootGateTest.java": """
import android.app.Activity;
import android.content.ContentResolver;
import android.os.Bundle;
import io.github.libxposed.api.XposedModule;
import io.github.saycm.huyaplus.HuyaCompatEntry;

public final class RootGateTest {
 public static void main(String[] args) throws Throwable {
  XposedModule.rootStatus=args[0];
  if(args.length>2){
   XposedModule.consentUnavailable="unavailable".equals(args[2]);
   XposedModule.consentVersion="accepted".equals(args[2])?38:"stale".equals(args[2])?37:-1;
  }
  boolean confirmed=!XposedModule.consentUnavailable&&XposedModule.consentVersion==38;
  if(args.length>1)android.content.pm.PackageManager.huyaVersion="missing".equals(args[1])?null:args[1];
  boolean supported=args.length==1||"13.6.1".equals(args[1])||"13.6.3".equals(args[1])
   ||"13.6.11".equals(args[1]);
  HuyaCompatEntry entry=new HuyaCompatEntry();
  entry.onPackageReady(new LoaderLifecycleTest.Param("com.duowan.kiwi",new LoaderLifecycleTest.Recorder()));
  ClassLoader loader=new LoaderLifecycleTest.ActivityLoader();
  Object activity=loader.loadClass("LoaderActivity").getDeclaredConstructor().newInstance();
  var onCreate=Activity.class.getDeclaredMethod("onCreate",Bundle.class);
  var chain=new LoaderLifecycleTest.ActivityChain(activity);
  XposedModule.invokeHook(onCreate,chain);
  XposedModule.invokeHook(onCreate,chain);
  if(ContentResolver.rootChecks!=0||XposedModule.rootReads!=(supported&&confirmed?1:0))
   throw new AssertionError("Read saved Root once on supported Huya without starting the module app");
  boolean initialized=!((LoaderLifecycleTest.ActivityLoader)loader).requests.isEmpty();
  if(initialized!=(supported&&confirmed&&"granted".equals(args[0])))
   throw new AssertionError("Unexpected business hook state: "+args[0]);
 }
}
""",
    "LoaderActivity.java": """
public final class LoaderActivity extends android.app.Activity {
 public LoaderActivity(){}
}
""",
    "ryxq/uzb.java": """
package ryxq;
public class uzb {
 public boolean showGuide=true;
 public int locks;
 public void shouldShowGuideDialog(boolean value){showGuide=value;}
 public boolean shouldShowGuideDialog(){return showGuide;}
 public void lock(int type){locks++;}
}
""",
}


QUALITY_SOURCES = {
    "android/widget/Toast.java": """
package android.widget;
public class Toast {
 public static final int LENGTH_SHORT=0;
 public static final java.util.List<String> shown=new java.util.ArrayList<>();
 private String text;
 public static Toast makeText(android.content.Context context,CharSequence text,int duration){
  Toast toast=new Toast();
  toast.text=text.toString();
  return toast;
 }
 public void show(){shown.add(text);}
 public void cancel(){}
}
""",
    "android/os/Looper.java": """
package android.os;
public class Looper {
 public static Looper getMainLooper(){return new Looper();}
}
""",
    "android/os/Handler.java": """
package android.os;
import java.util.ArrayDeque;
import java.util.Queue;
public class Handler {
 public static final Queue<Runnable> callbacks=new ArrayDeque<>();
 public Handler(Looper looper){}
 public boolean postDelayed(Runnable task,long delay){return callbacks.add(task);}
 public boolean post(Runnable task){return callbacks.add(task);}
 public void removeCallbacks(Runnable task){callbacks.remove(task);}
}
""",
    "android/util/Pair.java": """
package android.util;
public class Pair<F,S> {
 public final F first;
 public final S second;
 public Pair(F first,S second){this.first=first;this.second=second;}
}
""",
    "com/duowan/HUYA/UserRecItem.java": """
package com.duowan.HUYA;
public class UserRecItem {
 public long lUid;
}
""",
    "com/duowan/kiwi/liveroomslide/item/live/UniversalRoomItemViewBinder.java": """
package com.duowan.kiwi.liveroomslide.item.live;
public class UniversalRoomItemViewBinder {
 public java.lang.ref.WeakReference<?> fragment;
 public void onPageEnter(int index,UniversalRoomItemViewHolder holder,
   com.duowan.HUYA.UserRecItem item,boolean selected){}
}
""",
    "com/duowan/kiwi/liveroomslide/item/live/UniversalRoomItemViewHolder.java": """
package com.duowan.kiwi.liveroomslide.item.live;
public class UniversalRoomItemViewHolder {}
""",
    "com/duowan/kiwi/universal/item/live/UniversalRoomItemViewBinder.java": """
package com.duowan.kiwi.universal.item.live;
public class UniversalRoomItemViewBinder {
 public java.lang.ref.WeakReference<?> fragment;
 public void onPageEnter(int index,UniversalRoomItemViewHolder holder,
   com.duowan.HUYA.UserRecItem item,boolean selected){}
}
""",
    "com/duowan/kiwi/universal/item/live/UniversalRoomItemViewHolder.java": """
package com.duowan.kiwi.universal.item.live;
public class UniversalRoomItemViewHolder {}
""",
    "DefaultQualityHookTest.java": """
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.os.Handler;
import android.util.Pair;
import android.widget.Toast;
import io.github.libxposed.api.XposedModule;
import io.github.saycm.huyaplus.HuyaCompatEntry;
import java.lang.reflect.*;
import java.util.*;

public class DefaultQualityHookTest {
 public static class ChannelPage {
  public void onCreate(Bundle state){}
  public void onNewIntent(Intent intent){}
 }
 public static class NoticePage extends android.app.Activity {
  public void onCreate(Bundle state){}
  public void onNewIntent(Intent intent){}
 }
 public static class StreamPanel {
  int picks;
  final RateAdapter mRateAdapter=new RateAdapter();
  public void onClickRateItem(Rate rate){picks++;}
 }
 public static class RateAdapter {
  public long getSelectedId(){return 2000;}
 }
 public static class LineData {
  public void setMultiLineInfo(List<Rate> rates,Runnable duringUpdate,int unused){
   line.rates=rates;
   if(duringUpdate!=null)duringUpdate.run();
  }
 }
 public static class Rate {
  final int bitrate;
  public int iEnable=1;
  Rate(int bitrate){this.bitrate=bitrate;}
  public int getBitrate(){return bitrate;}
  public String getDisplayName(){return bitrate==0?"蓝光":bitrate>=8000?"蓝光 "+bitrate/1000+"M":"超清";}
  public int getHEVCBitRate(){return bitrate==8000?7200:0;}
 }
 public static class Line {
  List<Rate> rates;
  public int getLineIndex(){return 1;}
  public List<Rate> getBitrateInfoList(){return rates;}
 }
 public static class MultiLineModule {
  int failures,requests,selected;
  int rejectedRate=-1;
  final List<SwitchListener> listeners=new ArrayList<>();
  boolean inChannel=true,validLine=true;
  long playId=17,prePlayerId;
  public boolean isInChannel(){return inChannel;}
  public boolean hasValidLine(){return validLine;}
  public long getPlayId(){return playId;}
  public long getPrePlayerId(){return prePlayerId;}
    public int getOriginalBitrate(long playId){return playId==17?3000:0;}
  public int getLineIndex(){return 1;}
  public Pair<List<Line>,List<Line>> getLines(){return new Pair<>(List.of(line),List.of());}
  public void addMultiStreamSwitchListener(SwitchListener listener){listeners.add(listener);}
  public void releaseMultiStreamSwitchListener(SwitchListener listener){listeners.remove(listener);}
  public void switchLineTo(int lineIndex,int bitrate,boolean manual){
   requests++;
   if(failures>0){failures--;throw new IllegalStateException("temporary failure");}
   selected=bitrate;
   for(SwitchListener listener:listeners)listener.onLineSwitchResult(bitrate!=rejectedRate,"");
  }
 }
 public interface SwitchListener {void onLineSwitchResult(boolean success,String message);}
 public static class LiveComponent {
  static boolean registered=true;
  public MultiLineModule getMultiLineModule(){
   throw new AssertionError("Quality lookup must not create a line module");
  }
  public MultiLineModule tryGetMultiLineModule(long roomId){
   return registered&&(roomId==0||roomId==17)?module:null;
  }
 }
 public static class PlayerComponent {
  public PlayerModule getLivePlayerModule(){return new PlayerModule();}
 }
 public static class PlayerModule {
  public Player getMultiVideoPlayer(long playId){return playId==17?player:null;}
 }
 public static class Player {
  boolean playing;
  int bitrate=7200;
  public boolean isVideoPlaying(){return playing;}
  public int getCurrentBitrate(){return bitrate;}
 }
 public static class ComponentRegistry {
  public static Object i(Class<?> type){
   return type==PlayerComponent.class?new PlayerComponent():new LiveComponent();
  }
 }
 static final ChannelPage page=new ChannelPage();
 static final LineData data=new LineData();
 static final Line line=new Line();
 static final MultiLineModule module=new MultiLineModule();
 static final Player player=new Player();
 static final List<Rate> target=List.of(new Rate(2000));
 static int preference=2000;

 static void check(boolean value,String message){
  if(!value)throw new AssertionError(message);
 }
 static void enter() throws Throwable{
  XposedModule.call(page,"onNewIntent",new Class<?>[]{Intent.class},(Object)null);
 }
 static void update(List<Rate> rates,Runnable duringUpdate) throws Throwable{
  XposedModule.call(data,"setMultiLineInfo",
   new Class<?>[]{List.class,Runnable.class,int.class},rates,duringUpdate,0);
 }
 static void dispatch(){
  Runnable callback=Handler.callbacks.poll();
  check(callback!=null,"Missing scheduled quality attempt");
  callback.run();
 }
 public static void main(String[] args) throws Throwable{
  HuyaCompatEntry entry=new HuyaCompatEntry();
  Field prefs=HuyaCompatEntry.class.getDeclaredField("prefs");
  prefs.setAccessible(true);
  prefs.set(entry,Proxy.newProxyInstance(getClassLoader(),new Class<?>[]{SharedPreferences.class},
   (proxy,method,values)->preference));
  var featureField=HuyaCompatEntry.class.getDeclaredField("qualityHooks");featureField.setAccessible(true);
  Object installedHooks=featureField.get(entry);
  Method hook=installedHooks.getClass().getDeclaredMethod("hookDefaultQuality",ClassLoader.class);
  hook.setAccessible(true);
  hook.invoke(installedHooks,new ClassLoader(getClassLoader()){
   public Class<?> loadClass(String name) throws ClassNotFoundException{
    if(args.length>1&&"13.5.85".equals(args[1])
      &&name.startsWith("com.duowan.kiwi.liveroomslide.item.live."))
     throw new ClassNotFoundException(name);
    if(args.length>1&&!"13.5.85".equals(args[1])
      &&name.startsWith("com.duowan.kiwi.universal.item.live."))
     throw new ClassNotFoundException(name);
    return switch(name){
     case "com.duowan.kiwi.liveroom.ChannelPage" ->
      args[0].startsWith("notice")?NoticePage.class:ChannelPage.class;
     case "com.duowan.kiwi.live.panel.BaseMultiStreamPanel" -> StreamPanel.class;
     case "com.duowan.kiwi.live.multiline.data.MultiLineData" -> LineData.class;
     case "com.duowan.kiwi.live.model.MultiBitrateInfo" -> Rate.class;
     case "com.duowan.kiwi.live.model.ABSLine" -> Line.class;
     case "com.duowan.kiwi.live.api.ILiveComponent" -> LiveComponent.class;
     case "com.duowan.kiwi.live.api.multiline.IMultiLineModule" -> MultiLineModule.class;
     case "com.duowan.kiwi.live.api.multiline.IMultiStreamSwitchListener" -> SwitchListener.class;
     case "com.duowan.kiwi.player.ILivePlayerComponent" -> PlayerComponent.class;
     case "com.duowan.kiwi.player.ILivePlayerModule" -> PlayerModule.class;
     case "com.duowan.kiwi.player.ILivePlayer" -> Player.class;
     case "ryxq.axa" -> args.length>1&&("13.6.0".equals(args[1])||"13.6.1".equals(args[1])
      ||"13.6.3".equals(args[1])||"13.6.11".equals(args[1]))
      ?String.class:ComponentRegistry.class;
     case "ryxq.sza" -> args.length>1&&"13.6.0".equals(args[1])?ComponentRegistry.class:String.class;
     case "ryxq.pza" -> args.length>1&&("13.6.1".equals(args[1])||"13.6.3".equals(args[1])
      ||"13.6.11".equals(args[1]))?ComponentRegistry.class:String.class;
     default -> super.loadClass(name);
    };
   }
  });
  Field hooksField=XposedModule.class.getDeclaredField("hooks");
  hooksField.setAccessible(true);
  Map<?,?> registered=(Map<?,?>)hooksField.get(null);
  Class<?> expectedBinder=args.length>1&&"13.5.85".equals(args[1])
   ?com.duowan.kiwi.universal.item.live.UniversalRoomItemViewBinder.class
   :com.duowan.kiwi.liveroomslide.item.live.UniversalRoomItemViewBinder.class;
  check(registered.keySet().stream().anyMatch(executable ->
   executable instanceof Method
    &&((Method)executable).getDeclaringClass()==expectedBinder),
   "Swipe-room quality hook missing for "+expectedBinder.getName());
  if("notice".equals(args[0])){
   preference=-1;
   line.rates=List.of(new Rate(8000),new Rate(2000));
   NoticePage room=new NoticePage();
   XposedModule.call(room,"onCreate",new Class<?>[]{Bundle.class},(Object)null);
   dispatch();
   check(Toast.shown.isEmpty(),"Wait for the player to start");
   XposedModule.call(room,"onNewIntent",new Class<?>[]{Intent.class},(Object)null);
   player.playing=true;
   dispatch();
   check(Toast.shown.isEmpty(),"Discard the previous room's callback");
   dispatch();
   check(Toast.shown.equals(List.of("当前画质：蓝光 8M")),
    "Display the player's active HEVC tier when following Huya");
   update(target,null);
   dispatch();
   check(Handler.callbacks.isEmpty()&&Toast.shown.size()==1,
    "Further line metadata must not repeat the notice");
   return;
  }
    if("notice-original".equals(args[0])){
     preference=-1;
     line.rates=List.of(new Rate(0),new Rate(2000));
     NoticePage room=new NoticePage();
     player.playing=true;
     player.bitrate=3100;
     XposedModule.call(room,"onCreate",new Class<?>[]{Bundle.class},(Object)null);
     dispatch();
     check(Toast.shown.isEmpty(),"An unrecognized bitrate must wait for a match");
     player.bitrate=3000;
     dispatch();
     check(Toast.shown.equals(List.of("当前画质：蓝光")),
      "Show the zero tier using the room's original bitrate");
     player.bitrate=2000;
     XposedModule.call(room,"onNewIntent",new Class<?>[]{Intent.class},(Object)null);
     dispatch();
     check(Toast.shown.equals(List.of("当前画质：蓝光","当前画质：超清")),
      "Show the actual transcoded tier after entering another room");
     return;
    }
  XposedModule.call(page,"onCreate",new Class<?>[]{Bundle.class},(Object)null);
  switch(args[0]){
   case "swipe-ready" -> {
    Field sessionField=installedHooks.getClass().getDeclaredField("qualitySession");
    sessionField.setAccessible(true);
    Object session=sessionField.get(installedHooks);
    Method enterRoom=session.getClass().getDeclaredMethod("enterRoom",long.class);
    enterRoom.setAccessible(true);
    enterRoom.invoke(session,17L);
    LiveComponent.registered=false;
    module.inChannel=false;
    module.validLine=false;
    update(target,null);
    dispatch();
    check(module.requests==0,"Do not switch before Huya registers the room");
    LiveComponent.registered=true;
    dispatch();
    check(module.requests==0,"Do not switch before entering the channel");
    module.inChannel=true;
    dispatch();
    check(module.requests==0,"Do not switch when the room has no valid line");
    module.validLine=true;
    module.playId=0;
    module.prePlayerId=18;
    dispatch();
    check(module.requests==0,"Do not switch the previous room's default player");
    module.prePlayerId=17;
    dispatch();
    check(module.requests==1&&module.selected==2000,"Switch once after Huya promotes the current room");
   }
   case "retry" -> {
    update(List.of(),null);
    dispatch();
    update(List.of(new Rate(500)),null);
    dispatch();
    check(module.requests==0,"Do not switch to an unavailable bitrate");
    check(!Handler.callbacks.isEmpty(),"Unavailable target must remain eligible for retry");
    line.rates=target;
    dispatch();
    check(module.requests==1&&module.selected==2000,"Apply the target once it becomes available");
   }
   case "switch-error" -> {
    module.failures=1;
    update(target,null);
    dispatch();
    dispatch();
    check(module.requests==2&&module.selected==2000,"Retry a failed switch and apply the target");
    dispatch();
    update(target,null);
    check(Handler.callbacks.isEmpty(),"Do not switch again once successful");
   }
   case "enabled-and-fallback" -> {
    preference=-2;
    Rate unavailable=new Rate(30000);
    unavailable.iEnable=0;
    module.rejectedRate=15000;
    update(List.of(unavailable,new Rate(15000),new Rate(8000)),null);
    dispatch();
    check(module.requests==1&&module.selected==15000,"Skip the highest disabled rate");
    dispatch();
    dispatch();
    check(module.requests==2&&module.selected==8000,"Try the next playable rate after a negative receipt");
    dispatch();
    check(module.listeners.isEmpty()&&Handler.callbacks.isEmpty(),"Do not keep switching after confirmation");
   }
   case "manual-no-op" -> {
    update(target,null);
    StreamPanel panel=new StreamPanel();
    XposedModule.call(panel,"onClickRateItem",new Class<?>[]{Rate.class},new Rate(2000));
    dispatch();
    check(panel.picks==1&&module.requests==1,"Clicking an already selected row must not cancel the automatic attempt");
   }
   case "bounded" -> {
    update(List.of(),null);
    for(int attempt=0;attempt<5;attempt++)dispatch();
    check(Handler.callbacks.isEmpty(),"Stop retries after five attempts");
    update(target,null);
    check(Handler.callbacks.isEmpty(),"Metadata updates cannot reset the room's retry budget");
    enter();
    update(target,null);
    dispatch();
    check(module.requests==1,"A new room receives a fresh retry budget");
   }
   case "stale" -> {
    update(target,()->{
     try{enter();}catch(Throwable failure){throw new AssertionError(failure);}
    });
    check(Handler.callbacks.isEmpty(),"An update overtaken by room entry cannot schedule a switch");
    update(target,null);
    enter();
    update(target,null);
    dispatch();
    check(module.requests==0,"A scheduled callback cannot switch a different room");
    dispatch();
    check(module.requests==1,"The current room retains its scheduled attempt");
   }
   case "manual" -> {
    update(target,null);
    StreamPanel panel=new StreamPanel();
    XposedModule.call(panel,"onClickRateItem",new Class<?>[]{Rate.class},new Rate(500));
    dispatch();
    update(target,null);
    check(panel.picks==1&&module.requests==0&&Handler.callbacks.isEmpty(),
     "Manual selection takes precedence over pending and later automatic attempts");
   }
   case "follow" -> {
    preference=-1;
    for(int update=0;update<5;update++){
     update(target,null);
     dispatch();
    }
    check(module.requests==0,"Following Huya leaves the bitrate to Huya");
    preference=2000;
    update(target,null);
    dispatch();
    check(module.requests==1,"Following Huya does not spend the room's retry budget");
   }
   default -> throw new AssertionError(args[0]);
  }
 }
 static ClassLoader getClassLoader(){return DefaultQualityHookTest.class.getClassLoader();}
}
""",
}


SOURCES["android/content/pm/ApplicationInfo.java"] = 'package android.content.pm; public class ApplicationInfo {public String sourceDir="module.apk";}'

QUALITY_SOURCES["RootGateTest.java"] = SOURCES.pop("RootGateTest.java")

SOURCES["io/github/saycm/huyaplus/VideoCoinTestButton.java"] = """package io.github.saycm.huyaplus;
final class VideoCoinTestButton {
 static void onResume(android.app.Activity a,NativeTaskAutomation tasks,android.content.SharedPreferences prefs){}
 static void onPause(android.app.Activity a){}
}"""

SOURCES["io/github/saycm/huyaplus/TaskReminder.java"] = '''package io.github.saycm.huyaplus;
final class TaskReminder {
 TaskReminder(android.content.Context context,android.content.SharedPreferences prefs){}
 void event(String task,String target,String state,String detail){}
}'''

for automation_class in ("RiskConsent", "AppUpdateHooks", "GiftPanelHooks", "GiftHeaderHooks", "GiftVisibility", "GiftCatalog", "HomeHooks", "MineHooks", "LiveMenuHooks", "QualityHooks", "LiveRoomHooks", "DisplayAdHooks", "TaskCenterHooks", "FreeGiftClickAutomation", "FreeGiftClickRunner", "FreeGiftClickScript", "RewardHooks", "ViewVisibility",
                         "DailyAutomation", "TaskLogProvider", "HookStatus", "LiveMenu", "RootAccess", "AutomationRules", "LocalTaskStore",
                         "NativeTaskAutomation", "NativeTaskRunner", "ReservationTaskRunner", "NativeTaskCatalog", "TaskWire", "HuyaTaskClient",
                         "DiceTaskRunner", "DiceTaskCatalog", "DiceMissionRunner", "WelfareSignRunner",
                         "GameTaskCatalog", "GameStartResult", "GameTaskRunner", "RedPacketAutomation", "RedPacketRunner", "RedPacketCatalog", "CumulativeGoldRunner",
                         "HuyaComponents", "HuyaVersion", "HuyaWupTypes"):
    automation_path = f"io/github/saycm/huyaplus/{automation_class}.java"
    SOURCES[automation_path] = (ROOT / "tools/huya-compat-src" / automation_path).read_text(encoding="utf-8")
SOURCES["io/github/saycm/huyaplus/FreeGiftBackgroundTask.java"] = """package io.github.saycm.huyaplus;
final class FreeGiftBackgroundTask {
 final Runnable done;
 FreeGiftBackgroundTask(android.content.Context c,ClassLoader l,java.util.function.BooleanSupplier allowed,java.util.function.BiConsumer<String,String> log,Runnable done){this.done=done;}
 void start(){done.run();} void cancel(){}
 static boolean isSecondaryTask(android.app.Activity a){return false;}
 static boolean offerPage(Object v,String u,java.lang.reflect.Method e){return false;}
}"""

SOURCES["io/github/saycm/huyaplus/LiveQuality.java"] = (
    ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus/LiveQuality.java"
).read_text(encoding="utf-8")
SOURCES["io/github/saycm/huyaplus/QualitySession.java"] = (
    ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus/QualitySession.java"
).read_text(encoding="utf-8")



# Upload controls have separate behavior tests; these boundaries keep existing
# ad/quality/task fixtures independent of Android native loading and floating UI.
SOURCES["io/github/saycm/huyaplus/NativeP2pGuard.java"] = """package io.github.saycm.huyaplus;
final class NativeP2pGuard {
 static int resumes,pauses;
 static void start(android.content.SharedPreferences p){}
 static void onResume(android.app.Activity a){resumes++;} static void onPause(android.app.Activity a){pauses++;}
}"""
SOURCES["io/github/saycm/huyaplus/P2pCdnControl.java"] = """package io.github.saycm.huyaplus;
final class P2pCdnControl {static void install(java.util.function.Function<java.lang.reflect.Executable,
 io.github.libxposed.api.XposedModule.HookBuilder> h,ClassLoader l){}}"""
SOURCES["io/github/saycm/huyaplus/MonitorUploadControl.java"] = """package io.github.saycm.huyaplus;
final class MonitorUploadControl {static void install(java.util.function.Function<java.lang.reflect.Executable,
 io.github.libxposed.api.XposedModule.HookBuilder> h,ClassLoader l,boolean b){}}"""
SOURCES["io/github/saycm/huyaplus/BackgroundGameDisplay.java"] = """package io.github.saycm.huyaplus;
final class BackgroundGameDisplay {static int classifications;static BackgroundGameDisplay current(){return null;}
 void play(android.app.Activity a,android.content.Intent i,Object owner,java.util.function.BooleanSupplier allowed,
  java.util.function.Consumer<GameStartResult> ready){ready.accept(GameStartResult.HOST_UNAVAILABLE);}void stop(Object owner,Runnable released){released.run();}
 static void install(java.util.function.Function<java.lang.reflect.Executable,
 io.github.libxposed.api.XposedModule.HookBuilder> h,android.content.SharedPreferences p){}
 static boolean isSecondaryGameActivity(android.app.Activity a){classifications++;return a.displayId!=0
  &&a.getClass().getName().equals("com.duowan.kiwi.hyextgame.impl.MiniGameHostActivity");}}"""
SOURCES["io/github/saycm/huyaplus/VideoCoinAutomation.java"] = """package io.github.saycm.huyaplus;
final class VideoCoinAutomation {
 static int starts,cancels;static boolean hold,manual;private final Runnable finished;private boolean done;
 VideoCoinAutomation(android.content.Context context,android.content.SharedPreferences prefs,
  HuyaTaskClient client,LocalTaskStore store,long account,String day,java.util.function.LongSupplier clock,Runnable finished){this.finished=finished;}
 VideoCoinAutomation(android.content.Context context,android.content.SharedPreferences prefs,
  HuyaTaskClient client,LocalTaskStore store,long account,String day,java.util.function.LongSupplier clock,Runnable finished,boolean test){this.finished=finished;manual=test;}
 void start(){starts++;if(!hold)finish();}void cancel(){cancels++;finish();}
 private void finish(){if(!done){done=true;finished.run();}}
 static boolean isSecondaryVideo(android.app.Activity a){return a.displayId!=0
 &&a.getClass().getName().equals("com.duowan.kiwi.immersepage.impl.ImmersePageActivity");}}"""
SOURCES["io/github/saycm/huyaplus/BackgroundGameAudio.java"] = """package io.github.saycm.huyaplus;
final class BackgroundGameAudio {
 static boolean muteEnabled(){return true;}
 static void install(java.util.function.Function<java.lang.reflect.Executable,
 io.github.libxposed.api.XposedModule.HookBuilder> hooks,android.content.SharedPreferences prefs){}
}"""
SOURCES["io/github/saycm/huyaplus/BackgroundVideoPolicy.java"] = """package io.github.saycm.huyaplus;
final class BackgroundVideoPolicy {static void install(java.util.function.Function<java.lang.reflect.Executable,
 io.github.libxposed.api.XposedModule.HookBuilder> hooks,ClassLoader loader){}}
"""
SOURCES["io/github/saycm/huyaplus/NativeGameRoute.java"] = """package io.github.saycm.huyaplus;
final class NativeGameRoute {static String gameKey(String action){return "";}
 static android.content.Intent intent(android.app.Activity source,String action){throw new IllegalArgumentException();}}"""

class HuyaLoaderLifecycleTest(unittest.TestCase):
    def test_secondary_games_leave_primary_controls_and_daily_automation_untouched(self):
        sources = {**SOURCES, **QUALITY_SOURCES}
        sources["com/duowan/kiwi/hyextgame/impl/MiniGameHostActivity.java"] = """package com.duowan.kiwi.hyextgame.impl;
public class MiniGameHostActivity extends android.app.Activity {}"""
        sources["com/duowan/kiwi/immersepage/impl/ImmersePageActivity.java"] = """package com.duowan.kiwi.immersepage.impl;
public class ImmersePageActivity extends android.app.Activity {}"""
        sources["io/github/saycm/huyaplus/DailyAutomation.java"] = """package io.github.saycm.huyaplus;
final class DailyAutomation {
 static int created,opened;
 DailyAutomation(io.github.libxposed.api.XposedModule m,android.content.SharedPreferences p,ClassLoader l){created++;}
 void onOpen(android.content.Context c){opened++;}
 void resumePendingLogin(){} boolean isIdle(){return true;}
 void sendDiceGrain(long uid,String day,AutomationRules.GrainPart part,
  java.util.function.BooleanSupplier allowed,NativeTaskRunner.ActionReply reply){}
}"""
        sources["io/github/saycm/huyaplus/SecondaryGameLifecycleTest.java"] = """
package io.github.saycm.huyaplus;
import android.app.Activity;import android.content.SharedPreferences;import android.os.Bundle;
import io.github.libxposed.api.XposedModule;import java.lang.reflect.*;import java.util.*;
import com.duowan.kiwi.hyextgame.impl.MiniGameHostActivity;
public class SecondaryGameLifecycleTest {
 static boolean enabled;
 static void check(boolean value,String message){if(!value)throw new AssertionError(message);}
 static void lifecycle(Activity activity,String name)throws Throwable {
  Method method=Activity.class.getDeclaredMethod(name);
  XposedModule.invokeHook(method,new XposedModule.Chain(){
   public Executable getExecutable(){return method;} public Object getThisObject(){return activity;}
   public List<Object> getArgs(){return List.of();} public Object getArg(int i){throw new IndexOutOfBoundsException();}
   public Object proceed()throws Throwable{method.invoke(activity);return null;}
   public Object proceed(Object[] args)throws Throwable{return proceed();}
  });
 }
 public static void main(String[] args)throws Throwable {
  enabled=!args[0].equals("false");boolean auto=args[0].equals("auto");HuyaCompatEntry entry=new HuyaCompatEntry();
  entry.onPackageReady(new XposedModule.PackageReadyParam(){
   public String getPackageName(){return "com.duowan.kiwi";}public boolean isFirstPackage(){return true;}
   public ClassLoader getClassLoader(){return SecondaryGameLifecycleTest.class.getClassLoader();}
  });
  Field prefs=HuyaCompatEntry.class.getDeclaredField("prefs");prefs.setAccessible(true);
  prefs.set(entry,Proxy.newProxyInstance(SecondaryGameLifecycleTest.class.getClassLoader(),new Class<?>[]{SharedPreferences.class},
   (p,m,a)->m.getName().equals("getBoolean")?enabled&&(auto?"daily_games":"background_games").equals(a[0]):a[1]));
  Method init=HuyaCompatEntry.class.getDeclaredMethod("initializeHooks",ClassLoader.class);init.setAccessible(true);
  init.invoke(entry,SecondaryGameLifecycleTest.class.getClassLoader());
  MiniGameHostActivity game=new MiniGameHostActivity();game.displayId=2;
  lifecycle(game,"onResume");
  check(game.resumes==1,"real secondary game onResume must always proceed");
  check(NativeP2pGuard.resumes==(enabled?0:1),"secondary game must not move the primary P2P controls when experiment is enabled");
  check(DailyAutomation.opened==(enabled?0:1)&&DailyAutomation.created==(enabled?0:1),"secondary game must not start primary daily automation");
  // The feature preference may turn off while a session closes; its onPause still belongs to the secondary display.
  enabled=false;lifecycle(game,"onPause");
  check(game.pauses==1,"real secondary game onPause must always proceed");
  boolean installed=!args[0].equals("false");
  check(NativeP2pGuard.pauses==(installed?0:1),"closing secondary game must not pause primary P2P controls");
  int resumes=NativeP2pGuard.resumes,pauses=NativeP2pGuard.pauses,opened=DailyAutomation.opened;
  for(Activity primary:List.of(new Activity(),new MiniGameHostActivity())){
   lifecycle(primary,"onResume");lifecycle(primary,"onPause");
   check(primary.resumes==1&&primary.pauses==1,"primary lifecycle must proceed");
  }
  Activity other=new Activity();other.displayId=3;lifecycle(other,"onResume");lifecycle(other,"onPause");
  check(NativeP2pGuard.resumes==resumes+3&&NativeP2pGuard.pauses==pauses+3,"keep primary games and unrelated activities controlled");
  check(DailyAutomation.opened==opened+3,"primary daily automation resumes normally");
  check(installed||BackgroundGameDisplay.classifications==0,"disabled feature must not inspect activity displays");
  int videoResumes=NativeP2pGuard.resumes,videoPauses=NativeP2pGuard.pauses,videoOpens=DailyAutomation.opened;
  com.duowan.kiwi.immersepage.impl.ImmersePageActivity video=new com.duowan.kiwi.immersepage.impl.ImmersePageActivity();
  video.displayId=4;lifecycle(video,"onResume");lifecycle(video,"onPause");
  check(video.resumes==1&&video.pauses==1,"real video lifecycle still proceeds");
  check(NativeP2pGuard.resumes==videoResumes&&NativeP2pGuard.pauses==videoPauses&&DailyAutomation.opened==videoOpens,
   "private video lifecycle must not alter primary controls or recursively schedule daily tasks");
  video.displayId=0;lifecycle(video,"onResume");lifecycle(video,"onPause");
  check(NativeP2pGuard.resumes==videoResumes+1&&NativeP2pGuard.pauses==videoPauses+1&&DailyAutomation.opened==videoOpens+1,
   "primary video remains part of normal foreground lifecycle");
 }
}
"""
        with tempfile.TemporaryDirectory(prefix="secondary-game-lifecycle-") as folder:
            root = Path(folder)
            files = []
            for name, content in sources.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
                files.append(path)
            module = ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus"
            classpath = os.pathsep.join(map(str, (root, SDK / "platforms/android-36/android.jar")))
            result = subprocess.run([JDK / "bin" / ("javac" + EXE), "-encoding", "UTF-8", "-cp", classpath,
                                     "-d", root, *files, module / "HuyaCompatEntry.java",
                                     module / "GlassSettings.java"],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            for enabled in ("true", "false", "auto"):
                with self.subTest(experiment=enabled):
                    result = subprocess.run([JDK / "bin" / ("java" + EXE), "-cp", classpath,
                                             "io.github.saycm.huyaplus.SecondaryGameLifecycleTest", enabled],
                                            capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_first_activity_uses_its_dynamic_loader_once(self):
        with tempfile.TemporaryDirectory(prefix="huya-loader-") as folder:
            root = Path(folder)
            sources = []
            for name, content in {**SOURCES, **QUALITY_SOURCES}.items():
                file = root / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(content, encoding="utf-8")
                sources.append(str(file))
            sources.append(
                str(
                    ROOT
                    / "tools/huya-compat-src/io/github/saycm/huyaplus/HuyaCompatEntry.java"
                )
            )
            sources.append(
                str(
                    ROOT
                    / "tools/huya-compat-src/io/github/saycm/huyaplus/GlassSettings.java"
                )
            )
            android = SDK / "platforms/android-36/android.jar"
            compile_result = subprocess.run(
                [
                    str(JDK / "bin" / ("javac" + EXE)),
                    "-encoding",
                    "UTF-8",
                    "-cp",
                    str(android),
                    "-d",
                    str(root / "classes"),
                    *sources,
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                compile_result.returncode,
                0,
                compile_result.stdout + compile_result.stderr,
            )
            result = subprocess.run(
                [
                    str(JDK / "bin" / ("java" + EXE)),
                    "-cp",
                    os.pathsep.join([str(root / "classes"), str(android)]),
                    "LoaderLifecycleTest",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            print(result.stdout.strip())
            for version in ("13.6.3", "13.6.11"):
                with self.subTest(lifecycle_version=version):
                    result = subprocess.run(
                        [str(JDK / "bin" / ("java" + EXE)), "-cp",
                         os.pathsep.join([str(root / "classes"), str(android)]),
                         "LoaderLifecycleTest", version],
                        capture_output=True, text=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            root_cases = [(status, version) for version in ("13.6.1", "13.6.3", "13.6.11")
                          for status in ("granted", "denied", "missing", "unavailable")]
            root_cases += [("granted", version)
                           for version in ("13.5.85", "13.6.0", "13.6.2", "13.5.44", "13.5.58", "13.5.61", "13.5.62", "13.5.63",
                                           "13.5.64", "13.5.80", "13.5.82", "13.6.1.0", "missing")]
            for status, version in root_cases:
                with self.subTest(root=status, version=version):
                    result = subprocess.run(
                        [str(JDK / "bin" / ("java" + EXE)), "-cp",
                         os.pathsep.join([str(root / "classes"), str(android)]),
                         "RootGateTest", status, version],
                        capture_output=True, text=True,
                        creationflags=subprocess.CREATE_NO_WINDOW,
                    )
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            cases = [
                ("LSPosed", 1, "", True),
                ("LSPosed", 7, "", True),
                ("LSPosed", 0, "", False),
                ("LSPosed", 2, "", False),
                ("FPA", 1, "", False),
                ("LSPatch", 1, "", False),
                ("NPatch", 1, "", False),
                ("LSPosedFake", 1, "", False),
                ("null", 1, "", False),
                ("", 1, "", False),
                ("LSPosed", 1, "name", False),
                ("LSPosed", 1, "properties", False),
                ("LSPosed", 1, "linkage", False),
            ]
            for name, properties, failure, allowed in cases:
                with self.subTest(framework=name, properties=properties, failure=failure):
                    result = subprocess.run(
                        [str(JDK / "bin" / ("java" + EXE)), "-cp",
                         os.pathsep.join([str(root / "classes"), str(android)]),
                         "io.github.libxposed.api.FrameworkGateTest", name,
                         str(properties), failure, str(allowed).lower()],
                        capture_output=True, text=True,
                        creationflags=subprocess.CREATE_NO_WINDOW,
                    )
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            quality_cases = [(case,) for case in (
                "retry", "switch-error", "enabled-and-fallback", "manual-no-op", "bounded", "stale", "manual", "follow",
                "notice", "notice-original", "swipe-ready")]
            quality_cases += [("retry", "13.5.85"), ("retry", "13.6.0"), ("retry", "13.6.1"), ("retry", "13.6.3"), ("retry", "13.6.11")]
            for case in quality_cases:
                with self.subTest(quality=case):
                    result = subprocess.run(
                        [str(JDK / "bin" / ("java" + EXE)), "-cp",
                         os.pathsep.join([str(root / "classes"), str(android)]),
                         "DefaultQualityHookTest", *case],
                        capture_output=True, text=True,
                        creationflags=subprocess.CREATE_NO_WINDOW,
                    )
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
