"""Exercise the exported backend's Binder boundary without a device or su."""
import os
import base64
from pathlib import Path
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus"

STUBS = {
"android/os/IBinder.java": """package android.os;public interface IBinder {int INTERFACE_TRANSACTION=1598968902;interface DeathRecipient {void binderDied();}void linkToDeath(DeathRecipient d,int flags)throws RemoteException;boolean unlinkToDeath(DeathRecipient d,int flags);boolean transact(int code,Parcel data,Parcel reply,int flags)throws RemoteException;}""",
"android/os/Binder.java": """package android.os;public class Binder implements IBinder {public static int uid=100;public static int getCallingUid(){return uid;}public void linkToDeath(DeathRecipient d,int f)throws RemoteException{}public boolean unlinkToDeath(DeathRecipient d,int f){return true;}public boolean transact(int c,Parcel d,Parcel r,int f)throws RemoteException{return onTransact(c,d,r,f);}protected boolean onTransact(int c,Parcel d,Parcel r,int f)throws RemoteException{return false;}}""",
"android/os/RemoteException.java": "package android.os;public class RemoteException extends Exception {}",
"android/os/Process.java": "package android.os;public class Process {public static int myUid(){return 200;}}",
"android/os/Build.java": "package android.os;public class Build {public static class VERSION {public static final int SDK_INT=35;}}",
"android/os/Parcel.java": """package android.os;public class Parcel {java.util.ArrayList<Object> a=new java.util.ArrayList<>();int n;public static Parcel obtain(){return new Parcel();}public void writeInterfaceToken(String t){a.add(t);}public void enforceInterface(String t){if(!t.equals(a.get(n++)))throw new SecurityException();}public void writeStrongBinder(IBinder b){a.add(b);}public IBinder readStrongBinder(){return (IBinder)a.get(n++);}public void writeInt(int i){a.add(i);}public int readInt(){return (Integer)a.get(n++);}public void writeString(String s){a.add(s);}public String readString(){return (String)a.get(n++);}public void writeNoException(){}public void readException(){}public void recycle(){}}""",
"android/content/Intent.java": """package android.content;public class Intent {public int flags;public Intent setComponent(ComponentName c){return this;}public Intent addFlags(int f){flags|=f;return this;}public Intent putExtra(String k,String v){return this;}public Intent putExtra(String k,boolean v){return this;}public Intent putExtra(String k,long v){return this;}public Intent putExtra(String k,int v){extraKey=k;extraValue=v;return this;}public String extraKey;public int extraValue;}""",
"android/content/ComponentName.java": "package android.content;public class ComponentName {public ComponentName(String p,String n){}}",
"android/content/pm/PackageManager.java": """package android.content.pm;public class PackageManager {public String[] names={\"com.duowan.kiwi\"};public String[] getPackagesForUid(int uid){return names;}}""",
"android/content/pm/ApplicationInfo.java": "package android.content.pm;public class ApplicationInfo {public String sourceDir=\"/data/app/module's/base.apk\";}",
"android/app/Activity.java": "package android.app;public class Activity {}",
"android/app/Service.java": """package android.app;import android.os.IBinder;import android.content.Intent;import android.content.pm.*;public class Service {public final PackageManager packages=new PackageManager();public IBinder onBind(Intent i){return null;}public void onCreate(){}public void onDestroy(){}public PackageManager getPackageManager(){return packages;}public ApplicationInfo getApplicationInfo(){return new ApplicationInfo();}public <T>T getSystemService(Class<T> t){return null;}public void startForeground(int id,Notification n,int type){}}""",
"android/app/Notification.java": """package android.app;public class Notification {public static final String CATEGORY_SERVICE=\"service\";public static class Builder {public Builder(Object s){}public Builder(Object s,String c){}public Builder setSmallIcon(int i){return this;}public Builder setContentTitle(String s){return this;}public Builder setContentText(String s){return this;}public Builder setOngoing(boolean b){return this;}public Builder setCategory(String s){return this;}public Notification build(){return new Notification();}}}""",
"android/app/NotificationChannel.java": "package android.app;public class NotificationChannel {public NotificationChannel(String id,String name,int importance){}}",
"android/app/NotificationManager.java": "package android.app;public class NotificationManager {public static final int IMPORTANCE_LOW=2;public void createNotificationChannel(NotificationChannel c){}}",
"android/content/pm/ServiceInfo.java": "package android.content.pm;public class ServiceInfo {public static final int FOREGROUND_SERVICE_TYPE_SPECIAL_USE=2048;}",
"android/R.java": "package android;public final class R {public static final class drawable {public static final int stat_notify_sync_noanim=1;}}",
"io/github/saycm/huyaplus/RootAccess.java": "package io.github.saycm.huyaplus;final class RootAccess {static boolean verify(android.app.Service s){return false;}}",
}

HARNESS = r'''package io.github.saycm.huyaplus;
import android.os.*;import java.io.*;import java.lang.reflect.*;
public class TrustedBackendTest {
 static final String TOKEN="io.github.saycm.huyaplus.game";
 static final String VIDEO="https://m.huya.com?hyaction=immersepage&from_type=67";
 static final String ROUTE="huyaplus-free-gift://activity/7";
 static void require(boolean b,String m){if(!b)throw new AssertionError(m);}
 static class Callback extends Binder {int display,closed,failed;String result;protected boolean onTransact(int c,Parcel d,Parcel r,int f){d.enforceInterface(TOKEN);if(c==1)display=d.readInt();if(c==2)closed++;if(c==3){failed++;result=d.readString();}return true;}}
 static Parcel data(IBinder callback){Parcel p=Parcel.obtain();p.writeInterfaceToken(TOKEN);p.writeStrongBinder(callback);return p;}
 static Parcel start(IBinder callback,int width,String action){Parcel p=data(callback);p.writeInt(width);p.writeInt(VIDEO.equals(action)?2160:640);p.writeInt(VIDEO.equals(action)?440:240);p.writeString(action);return p;}
 static void denied(IBinder b,int code,Parcel p)throws Exception {try {b.transact(code,p,Parcel.obtain(),0);throw new AssertionError("accepted invalid caller or request");}catch(SecurityException|IllegalArgumentException expected){}}
 static Field field(Class<?> type,String name)throws Exception {Field f=type.getDeclaredField(name);f.setAccessible(true);return f;}
 public static void main(String[] args)throws Exception {
  TrustedGameService service=new TrustedGameService();IBinder b=service.onBind(null);Callback owner=new Callback();
  service.packages.names=new String[]{"evil.example"};denied(b,1,start(owner,360,ROUTE));
  service.packages.names=null;denied(b,1,start(owner,360,ROUTE));
  Binder.uid=0;b.transact(3,data(owner),Parcel.obtain(),0);Binder.uid=200;b.transact(3,data(owner),Parcel.obtain(),0);Binder.uid=100;
  service.packages.names=new String[]{"com.duowan.kiwi"};
  Parcel wrong=data(owner);wrong=Parcel.obtain();wrong.writeInterfaceToken("other");denied(b,3,wrong);
  denied(b,1,start(owner,360,VIDEO+"&redirect=bad"));
  denied(b,1,start(owner,360,"https://m.huya.com/?hyaction=hyextgame&extuuid=num13095&gamecenterid=320565"));
  denied(b,1,start(owner,1081,ROUTE));denied(b,1,start(owner,360,ROUTE+"&redirect=bad"));
  b.transact(1,start(owner,360,ROUTE),Parcel.obtain(),0);
  long deadline=System.currentTimeMillis()+2000;while(owner.closed==0&&System.currentTimeMillis()<deadline)Thread.sleep(5);
  require(owner.failed==1&&"ROOT_UNAVAILABLE".equals(owner.result)&&owner.closed==1,"saved root grant required");
  Callback videoOwner=new Callback();b.transact(1,start(videoOwner,1080,VIDEO),Parcel.obtain(),0);
  deadline=System.currentTimeMillis()+2000;while(videoOwner.closed==0&&System.currentTimeMillis()<deadline)Thread.sleep(5);
  require(videoOwner.failed==1&&"ROOT_UNAVAILABLE".equals(videoOwner.result)&&videoOwner.closed==1,"video route must pass boundary then require root grant");
  Class<?> sessionClass=Class.forName("io.github.saycm.huyaplus.TrustedGameService$Session");
  Constructor<?> ctor=sessionClass.getDeclaredConstructor(TrustedGameService.class,IBinder.class,int.class,int.class,int.class,String.class);ctor.setAccessible(true);
  Method process=sessionClass.getDeclaredMethod("helperProcess",String.class);process.setAccessible(true);
  Object videoSession=ctor.newInstance(service,owner,360,640,240,VIDEO);
  require(((ProcessBuilder)process.invoke(videoSession,"fixed command")).command().equals(java.util.List.of("su","1000","-c","fixed command")),"video helper must run as system uid");
  Object session=ctor.newInstance(service,owner,360,640,240,ROUTE);
  require(((ProcessBuilder)process.invoke(session,"fixed command")).command().equals(java.util.List.of("su","1000","-c","fixed command")),"game helper root command must stay unchanged");field(TrustedGameService.class,"session").set(service,session);
  try {b.transact(1,start(new Callback(),360,ROUTE),Parcel.obtain(),0);throw new AssertionError("second live session accepted");}catch(IllegalStateException busy){}
  require(field(TrustedGameService.class,"session").get(service)==session,"busy request replaced owner");
  StringWriter commands=new StringWriter();field(sessionClass,"input").set(session,new BufferedWriter(commands));field(sessionClass,"displayReady").setBoolean(session,true);
  Callback stranger=new Callback();denied(b,2,data(stranger));denied(b,3,data(stranger));
  field(sessionClass,"displayReady").setBoolean(session,false);b.transact(2,data(owner),Parcel.obtain(),0);
  require(commands.toString().isEmpty(),"GO must wait for display");field(sessionClass,"displayReady").setBoolean(session,true);
  b.transact(2,data(owner),Parcel.obtain(),0);b.transact(2,data(owner),Parcel.obtain(),0);
  String expected="START "+java.util.Base64.getEncoder().encodeToString(ROUTE.getBytes(java.nio.charset.StandardCharsets.UTF_8))+"\n";
  require(commands.toString().equals(expected),"GO must send one stdin command");
  b.transact(3,data(owner),Parcel.obtain(),0);require(commands.toString().equals(expected+"STOP\n"),"owner STOP");
  Object dying=ctor.newInstance(service,owner,360,640,240,ROUTE);StringWriter deathCommands=new StringWriter();
  field(sessionClass,"input").set(dying,new BufferedWriter(deathCommands));field(TrustedGameService.class,"session").set(service,dying);
  ((IBinder.DeathRecipient)dying).binderDied();service.onDestroy();
  require(deathCommands.toString().equals("STOP\n"),"owner death/service destroy must stop once");
  require(NativeFreeGiftRoute.valid(ROUTE),"retained free-gift route remains valid");
  try {NativeFreeGiftRoute.intent(ROUTE+"&extuuid=other");throw new AssertionError("duplicate route");}catch(IllegalArgumentException expectedFailure){}
  System.out.println("trusted backend: caller/token/dimensions/route/root grant/owner/GO once/STOP verified");
 }
}'''


class TrustedGameBackendTest(unittest.TestCase):
    def test_startup_deadline_releases_cancelled_helpers(self):
        sources = dict(STUBS)
        sources['io/github/saycm/huyaplus/RootAccess.java'] = sources[
            'io/github/saycm/huyaplus/RootAccess.java'].replace('return false;', 'return true;')
        sources['io/github/saycm/huyaplus/StartupDeadlineTest.java'] = r'''package io.github.saycm.huyaplus;
import android.os.*;import java.io.*;import java.util.concurrent.*;
public class StartupDeadlineTest {
 static final String TOKEN="io.github.saycm.huyaplus.game";
 static final String ROUTE="huyaplus-free-gift://activity/7";
 static final CountDownLatch launched=new CountDownLatch(1),closed=new CountDownLatch(1),ready=new CountDownLatch(1);
 static volatile BlockingProcess process;static volatile int failures;static boolean withDisplay,earlyEof;
 static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
 public static java.lang.Process launch(){process=new BlockingProcess();launched.countDown();return process;}
 static class BlockingProcess extends java.lang.Process {
  final CountDownLatch exited=new CountDownLatch(1);volatile boolean destroyed;
  final byte[] initial=withDisplay?"HUYA_DISPLAY 17\n".getBytes():new byte[0];int offset;
  final InputStream output=new InputStream(){
   public int read()throws IOException{byte[] b=new byte[1];return read(b,0,1)<0?-1:b[0]&255;}
   public int read(byte[] b,int off,int len)throws IOException{
    if(offset<initial.length){int n=Math.min(len,initial.length-offset);System.arraycopy(initial,offset,b,off,n);offset+=n;return n;}
    if(earlyEof)return -1;
    try{exited.await();return -1;}catch(InterruptedException e){throw new IOException(e);}
   }};
  public InputStream getInputStream(){return output;}public InputStream getErrorStream(){return InputStream.nullInputStream();}
  public OutputStream getOutputStream(){return new ByteArrayOutputStream();}
  public int waitFor()throws InterruptedException{exited.await();return 0;}
  public int exitValue(){if(exited.getCount()>0)throw new IllegalThreadStateException();return 0;}
  public void destroy(){destroyed=true;if(!earlyEof)exited.countDown();}
 }
 static class Callback extends Binder {
  protected boolean onTransact(int c,Parcel d,Parcel r,int f){d.enforceInterface(TOKEN);
   if(c==1){d.readInt();ready.countDown();}if(c==2)closed.countDown();if(c==3){d.readString();failures++;}return true;}
 }
 static Parcel data(IBinder owner){Parcel p=Parcel.obtain();p.writeInterfaceToken(TOKEN);p.writeStrongBinder(owner);return p;}
 public static void main(String[] args)throws Exception {
  String test=args[0];withDisplay=test.equals("ready")||test.equals("ready-eof");earlyEof=test.endsWith("eof");TrustedGameService s=new TrustedGameService();IBinder binder=s.onBind(null);Callback owner=new Callback();
  try {
   Parcel request=data(owner);request.writeInt(360);request.writeInt(640);request.writeInt(240);request.writeString(ROUTE);
   binder.transact(1,request,Parcel.obtain(),0);check(launched.await(2,TimeUnit.SECONDS),"helper did not launch");
   if(withDisplay){
    check(ready.await(2,TimeUnit.SECONDS),"display was not reported");Thread.sleep(400);
    check(!process.destroyed&&closed.getCount()==1,"deadline killed an active display");return;
   }
   if(test.equals("cancel"))binder.transact(3,data(owner),Parcel.obtain(),0);
   if(test.equals("destroy"))s.onDestroy();
   if(test.equals("timeout-eof")){
    long deadline=System.currentTimeMillis()+2000;while(!process.destroyed&&System.currentTimeMillis()<deadline)Thread.sleep(5);
    check(process.destroyed,"stdout EOF cancelled the deadline while startup helper remained alive");
    check(closed.getCount()==1,"destroy request falsely confirmed helper exit");
    java.lang.reflect.Field session=TrustedGameService.class.getDeclaredField("session");session.setAccessible(true);
    check(session.get(s)!=null,"live helper released the service session");process.exited.countDown();
   }
   check(closed.await(2,TimeUnit.SECONDS),"cancelled startup helper never released its session");
   check(process.destroyed,"pending helper was not destroyed at startup deadline");
   check(failures==(test.startsWith("timeout")?1:0),"cancellation reported a root failure");
   java.lang.reflect.Field session=TrustedGameService.class.getDeclaredField("session");session.setAccessible(true);
   check(session.get(s)==null,"closed callback left the service busy");
  } finally {s.onDestroy();if(process!=null){process.destroy();process.exited.countDown();}}
 }
}'''
        # Substitute only the OS process boundary and shorten the production deadline.
        # The real service's start/stop/read/wait/cleanup paths still execute unchanged.
        service = (APP / 'TrustedGameService.java').read_text(encoding='utf8')
        self.assertIn('process = helperProcess(command).start();', service)
        self.assertIn('Thread.sleep(20_000);', service)
        sources['io/github/saycm/huyaplus/TrustedGameService.java'] = service.replace(
            'process = helperProcess(command).start();', 'process = StartupDeadlineTest.launch();').replace(
            'Thread.sleep(20_000);', 'Thread.sleep(200);')
        with tempfile.TemporaryDirectory(prefix='huya-startup-') as folder:
            root = Path(folder)
            for name, content in sources.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding='utf8')
            jdk = Path(os.environ['JAVA_HOME']) / 'bin'
            result = subprocess.run([str(jdk / 'javac.exe'), '-encoding', 'UTF-8', '-d', str(root),
                *(str(root / name) for name in sources),
                *(str(APP / name) for name in ( 'NativeVideoRoute.java', 'NativeFreeGiftRoute.java', 'GameStartResult.java'))],
                capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(result.returncode, 0, result.stderr)
            for case in ('timeout', 'cancel', 'destroy', 'ready', 'timeout-eof', 'ready-eof'):
                with self.subTest(case=case):
                    result = subprocess.run([str(jdk / 'java.exe'), '-cp', str(root),
                        'io.github.saycm.huyaplus.StartupDeadlineTest', case], capture_output=True, text=True,
                        timeout=8, creationflags=subprocess.CREATE_NO_WINDOW)
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_helper_stdin_protocol_and_process_exit(self):
        self._assert_helper_stdin_protocol()

    def test_helper_android29_null_caller_signature(self):
        self._assert_helper_stdin_protocol(legacy=True)

    def _assert_helper_stdin_protocol(self, legacy=False):
        self.assertTrue((APP / "TrustedGameHelper.java").is_file(), "root helper missing")
        stubs = dict(STUBS)
        for name in ("android/app/Service.java", "io/github/saycm/huyaplus/RootAccess.java"):
            del stubs[name]
        stubs.update({
            "android/os/Process.java": "package android.os;public class Process {public static int myUid(){return Integer.getInteger(\"helper.uid\",0);}}",
            "android/os/Looper.java": "package android.os;public class Looper {public static void prepareMainLooper(){}}",
            "android/os/Handler.java": "package android.os;public class Handler {public Handler(Looper l){}}",
            "android/os/HandlerThread.java": "package android.os;public class HandlerThread {public HandlerThread(String n){}public void start(){}public Looper getLooper(){return new Looper();}public boolean quitSafely(){return true;}}",
            "android/os/Bundle.java": "package android.os;public class Bundle {public int display;}",
            "android/graphics/PixelFormat.java": "package android.graphics;public class PixelFormat {public static final int RGBA_8888=1;}",
            "android/view/Surface.java": "package android.view;public class Surface {}",
            "android/view/Display.java": "package android.view;public class Display {public int getDisplayId(){return 17;}}",
            "android/media/Image.java": "package android.media;public class Image implements AutoCloseable {public void close(){}}",
            "android/media/ImageReader.java": """package android.media;public class ImageReader {public interface Listener {void available(ImageReader r);}public static ImageReader newInstance(int w,int h,int f,int n){return new ImageReader();}public void setOnImageAvailableListener(Listener l,android.os.Handler h){l.available(this);}public Image acquireLatestImage(){return new Image();}public android.view.Surface getSurface(){return new android.view.Surface();}public void close(){System.out.println(\"TEST_READER_CLOSED\");}}""",
            "android/hardware/display/VirtualDisplay.java": "package android.hardware.display;public class VirtualDisplay {public android.view.Display getDisplay(){return new android.view.Display();}public void release(){System.out.println(\"TEST_DISPLAY_RELEASED\");}}",
            "android/hardware/display/DisplayManager.java": """package android.hardware.display;public class DisplayManager {public VirtualDisplay createVirtualDisplay(String name,int w,int h,int density,android.view.Surface s,int flags){if(flags!=1290)throw new AssertionError(\"private trusted destroy-content flags\");return new VirtualDisplay();}}""",
            "android/app/ActivityOptions.java": "package android.app;public class ActivityOptions {int display;public static ActivityOptions makeBasic(){return new ActivityOptions();}public void setLaunchDisplayId(int d){display=d;}public android.os.Bundle toBundle(){android.os.Bundle b=new android.os.Bundle();b.display=display;return b;}}",
            "android/content/Context.java": """package android.content;public class Context {public static final String DISPLAY_SERVICE=\"display\";public Object getSystemService(String n){return new android.hardware.display.DisplayManager();}public void startActivity(Intent i,android.os.Bundle b){throw new SecurityException(\"unregistered systemMain IApplicationThread\");}}""",
            "android/app/ActivityThread.java": "package android.app;public class ActivityThread {public static ActivityThread systemMain(){new Thread(()->{try{Thread.sleep(60000);}catch(Exception ignored){}}).start();return new ActivityThread();}public android.content.Context getSystemContext(){return new android.content.Context();}}",
            "android/app/IApplicationThread.java": "package android.app;public interface IApplicationThread {}",
            "android/app/ProfilerInfo.java": "package android.app;public class ProfilerInfo {}",
            "android/app/IActivityTaskManager.java": """package android.app;public interface IActivityTaskManager {int startActivityAsUser(IApplicationThread caller,String pkg,String feature,android.content.Intent intent,String type,android.os.IBinder resultTo,String resultWho,int requestCode,int flags,ProfilerInfo profiler,android.os.Bundle options,int userId);}""",
            "android/app/ActivityTaskManager.java": """package android.app;public class ActivityTaskManager {public static IActivityTaskManager getService(){return (caller,pkg,feature,intent,type,resultTo,resultWho,requestCode,flags,profiler,options,userId)->{if(caller!=null||!((android.os.Process.myUid()==1000)?\"android\":\"com.android.shell\").equals(pkg)||intent.flags!=402653184||options.display!=17||userId!=3)throw new AssertionError(\"root null caller, display flags and module user required\");if(Boolean.getBoolean(\"launch.denied\"))throw new SecurityException(\"permission denied\");System.out.println(\"TEST_LAUNCH\");return Integer.getInteger(\"launch.result\",0);};}}""",
            "dalvik/system/VMRuntime.java": "package dalvik.system;public class VMRuntime {public static VMRuntime getRuntime(){return new VMRuntime();}public void setHiddenApiExemptions(String[] e){}}",
        })
        if legacy:
            stubs["android/app/IActivityTaskManager.java"] = stubs["android/app/IActivityTaskManager.java"].replace("String feature,", "")
            stubs["android/app/ActivityTaskManager.java"] = stubs["android/app/ActivityTaskManager.java"].replace("caller,pkg,feature,intent", "caller,pkg,intent")
        stubs["android/content/Intent.java"] = stubs["android/content/Intent.java"].replace("public int flags;", "public static final int FLAG_ACTIVITY_NEW_TASK=268435456,FLAG_ACTIVITY_MULTIPLE_TASK=134217728;public int flags;public Intent setFlags(int f){flags=f;return this;}")
        with tempfile.TemporaryDirectory(prefix="huya-helper-") as folder:
            root = Path(folder)
            for name, content in stubs.items():
                file = root / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(content, encoding="utf-8")
            jdk = Path(os.environ["JAVA_HOME"]) / "bin"
            exe = ".exe" if os.name == "nt" else ""
            result = subprocess.run([str(jdk / ("javac" + exe)), "-encoding", "UTF-8", "-d", str(root),
                *(str(root / name) for name in stubs),
                *(str(APP / name) for name in ("TrustedGameHelper.java",  "NativeVideoRoute.java", "NativeFreeGiftRoute.java", "GameStartResult.java"))], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            command = [str(jdk / ("java" + exe)), "-cp", str(root), "io.github.saycm.huyaplus.TrustedGameHelper", "360", "640", "240", "3"]
            route = "huyaplus-free-gift://activity/7"
            encoded = base64.b64encode(route.encode()).decode()
            for stdin, launch in (("STOP\n", False), ("", False), (f"START {encoded}\nSTOP\n", True), ("START YWJj\n", False)):
                try:
                    result = subprocess.run(command, input=stdin.encode(), capture_output=True, timeout=5)
                except subprocess.TimeoutExpired:
                    self.fail("helper must terminate Android runtime threads after releasing its display")
                self.assertEqual(result.returncode, 0, result.stderr)
                lines = result.stdout.decode().splitlines()
                self.assertEqual(lines[0], "HUYA_DISPLAY 17")
                self.assertEqual("TEST_LAUNCH" in lines, launch, result.stdout + result.stderr)
                self.assertEqual(lines[-3:], ["TEST_DISPLAY_RELEASED", "TEST_READER_CLOSED", "HUYA_CLOSED"])
                if launch:
                    self.assertLess(lines.index("HUYA_DISPLAY 17"), lines.index("TEST_LAUNCH"))
                    self.assertIn("HUYA_STARTED", lines)
            result = subprocess.run(command[:1] + ["-Dhelper.uid=1001"] + command[1:], input="", capture_output=True, text=True, timeout=5)
            self.assertEqual(result.stdout.splitlines(), ["HUYA_FAILED ROOT_UNAVAILABLE", "HUYA_CLOSED"])
            video = base64.b64encode(b"https://m.huya.com?hyaction=immersepage&from_type=67").decode()
            gift = base64.b64encode(b"huyaplus-free-gift://activity/123").decode()
            game = base64.b64encode(b"https://m.huya.com/?hyaction=hyextgame&extuuid=num13095&gamecenterid=320565").decode()
            for uid, payload, accepted in ((0, video, True), (1000, video, True), (1000, game, False), (0, game, False),
                                           (0, gift, True), (1000, gift, True)):
                result = subprocess.run(command[:1] + [f"-Dhelper.uid={uid}"] + command[1:], input=f"START {payload}\nSTOP\n".encode(), capture_output=True, timeout=5)
                lines = result.stdout.decode().splitlines()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual("TEST_LAUNCH" in lines, accepted, result.stdout + result.stderr)
                self.assertEqual("HUYA_STARTED" in lines, accepted, result.stdout + result.stderr)
                self.assertEqual(lines[-3:], ["TEST_DISPLAY_RELEASED", "TEST_READER_CLOSED", "HUYA_CLOSED"])
            full_display = command[:-4] + ["1080", "2160", "440", "3"]
            result = subprocess.run(full_display, input=f"START {video}\nSTOP\n".encode(), capture_output=True, timeout=5)
            self.assertIn("HUYA_STARTED", result.stdout.decode().splitlines(), result.stdout + result.stderr)
            for property_arg in ("-Dlaunch.denied=true", "-Dlaunch.result=-96", "-Dlaunch.result=102"):
                result = subprocess.run(command[:1] + [property_arg] + command[1:], input=f"START {encoded}\n".encode(), capture_output=True, timeout=5)
                lines = result.stdout.decode().splitlines()
                self.assertIn("HUYA_FAILED LAUNCH_DENIED", lines)
                self.assertNotIn("HUYA_STARTED", lines)
                self.assertEqual(lines[-1], "HUYA_CLOSED")
            for invalid_user in ("-1", "21475"):
                result = subprocess.run(command[:-1] + [invalid_user], input=b"", capture_output=True, timeout=5)
                self.assertEqual(result.stdout.decode().splitlines(), ["HUYA_FAILED START_FAILED", "HUYA_CLOSED"])

    def test_binder_security_and_session_protocol(self):
        self.assertTrue((APP / "TrustedGameService.java").is_file(), "trusted backend missing")
        with tempfile.TemporaryDirectory(prefix="huya-trusted-") as folder:
            root = Path(folder)
            sources = dict(STUBS)
            sources["io/github/saycm/huyaplus/TrustedBackendTest.java"] = HARNESS
            for name, content in sources.items():
                file = root / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(content, encoding="utf-8")
            jdk = Path(os.environ["JAVA_HOME"]) / "bin"
            exe = ".exe" if os.name == "nt" else ""
            result = subprocess.run([str(jdk / ("javac" + exe)), "-encoding", "UTF-8", "-d", str(root),
                *(str(root / name) for name in sources),
                *(str(APP / name) for name in ("TrustedGameService.java",  "NativeVideoRoute.java", "NativeFreeGiftRoute.java", "GameStartResult.java"))], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = subprocess.run([str(jdk / ("java" + exe)), "-cp", str(root),
                "io.github.saycm.huyaplus.TrustedBackendTest"], capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_helper_is_private_trusted_and_declared_as_module_process(self):
        self.assertTrue((APP / "TrustedGameHelper.java").is_file(), "root helper missing")
        helper = (APP / "TrustedGameHelper.java").read_text(encoding="utf-8")
        self.assertIn("8 | 2 | 1024 | 256", helper)
        self.assertIn("Process.myUid() != 0", helper)
        self.assertIn("300_000", helper)
        self.assertIn("20_000", helper)
        self.assertIn("setLaunchDisplayId", helper)
        self.assertIn("NativeFreeGiftRoute.intent(action)", helper)
        self.assertNotIn("NativeGameRoute", helper)
        self.assertIn("PixelFormat.RGBA_8888", helper)
        self.assertIn(", 1);", helper)
        self.assertIn("HUYA_CLOSED", helper)
        manifest = ET.parse(ROOT / "tools/huya-module-src/AndroidManifest.xml")
        ns = "{http://schemas.android.com/apk/res/android}"
        services = manifest.findall("./application/service")
        service = next((s for s in services if s.get(ns + "name") == ".TrustedGameService"), None)
        self.assertIsNotNone(service)
        self.assertEqual(service.get(ns + "exported"), "true")
        self.assertIsNone(service.get(ns + "process"), "Root authorization must share the module preference cache")


if __name__ == "__main__":
    unittest.main()
