"""Exercise the real bound-service client, cancellation and Binder death handling."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_background_games import FIXTURES

ROOT = Path(__file__).resolve().parents[1]
JDK = Path(os.environ['JAVA_HOME'])

SOURCES = {
    'android/os/RemoteException.java': 'package android.os;public class RemoteException extends Exception {}',
    'android/os/IBinder.java': '''package android.os;
public interface IBinder {interface DeathRecipient {void binderDied();}
 boolean transact(int c,Parcel d,Parcel r,int f)throws RemoteException;
 void linkToDeath(DeathRecipient r,int flags)throws RemoteException;boolean unlinkToDeath(DeathRecipient r,int f);}
''',
    'android/os/Binder.java': '''package android.os;
public class Binder implements IBinder {public DeathRecipient death;
 public boolean transact(int c,Parcel d,Parcel r,int f)throws RemoteException{return onTransact(c,d,r,f);}
 protected boolean onTransact(int c,Parcel d,Parcel r,int f)throws RemoteException{return false;}
 public void linkToDeath(DeathRecipient r,int f){death=r;}public boolean unlinkToDeath(DeathRecipient r,int f){death=null;return true;}
 public void die(){if(death!=null)death.binderDied();}}
''',
    'android/os/Parcel.java': '''package android.os;import java.util.*;
public class Parcel {final List<Object> a=new ArrayList<>();int i;
 public static Parcel obtain(){return new Parcel();}public void recycle(){}
 public void writeInterfaceToken(String s){writeString(s);}public void enforceInterface(String s){if(!s.equals(readString()))throw new SecurityException();}
 public void writeNoException(){}public void readException(){}
 public void writeInt(int v){a.add(v);}public int readInt(){return (Integer)a.get(i++);}
 public void writeString(String v){a.add(v);}public String readString(){return (String)a.get(i++);}
 public void writeStrongBinder(IBinder v){a.add(v);}public IBinder readStrongBinder(){return (IBinder)a.get(i++);}}
''',
    'android/content/ComponentName.java': '''package android.content;public class ComponentName {
 public final String pkg,cls;public ComponentName(String p,String c){pkg=p;cls=c;}}
''',
    'android/content/Intent.java': '''package android.content;public class Intent {
 public ComponentName target;public Intent setComponent(ComponentName c){target=c;return this;}}
''',
    'android/content/ServiceConnection.java': '''package android.content;import android.os.IBinder;
public interface ServiceConnection {void onServiceConnected(ComponentName n,IBinder b);void onServiceDisconnected(ComponentName n);
 default void onBindingDied(ComponentName n){}default void onNullBinding(ComponentName n){}}
''',
    'android/content/Context.java': '''package android.content;
public class Context {public static final int BIND_AUTO_CREATE=1;public boolean accept=true;public int binds,unbinds;
 public ServiceConnection connection;public Intent intent;
 public Context getApplicationContext(){return this;}
 public boolean bindService(Intent i,ServiceConnection c,int flags){binds++;intent=i;connection=c;return accept;}
 public void unbindService(ServiceConnection c){unbinds++;}}
''',
    'android/os/Handler.java': FIXTURES['android/os/Handler.java'],
    'android/os/Looper.java': FIXTURES['android/os/Looper.java'],
    'RootSessionTest.java': r'''
package io.github.saycm.huyaplus;
import android.content.*;import android.os.*;import java.lang.reflect.*;
public class RootSessionTest {
 static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
 static final String TOKEN="io.github.saycm.huyaplus.game";
 static int displays,closed,failed;static Object client;static Class<?> type;static String failureReason;
 static void invoke(String n,Class<?>[] types,Object... args)throws Exception{
  Method m=type.getDeclaredMethod(n,types);m.setAccessible(true);m.invoke(client,args);}
 static void callback(Fake remote,int code,int display)throws Exception{
  Parcel p=Parcel.obtain(),r=Parcel.obtain();p.writeInterfaceToken(TOKEN);
  if(code==1)p.writeInt(display);if(code==3)p.writeString("ROOT_UNAVAILABLE");
  remote.callback.transact(code,p,r,0);Handler.advance(0);}
 static class Fake extends Binder {
  IBinder callback;int starts,go,stops;String action;boolean reject;
  @Override protected boolean onTransact(int c,Parcel d,Parcel reply,int flags)throws RemoteException{
   d.enforceInterface(TOKEN);IBinder owner=d.readStrongBinder();
   if(reject)throw new SecurityException("permission denied");
   if(c==1){callback=owner;starts++;check(d.readInt()==608&&d.readInt()==1080&&d.readInt()==270,"display dimensions lost");action=d.readString();}
   else {check(owner==callback,"only the registered callback owns a session");if(c==2)go++;if(c==3)stops++;}
   reply.writeNoException();return true;
  }
 }
 public static void main(String[] a)throws Exception{
  try{type=Class.forName("io.github.saycm.huyaplus.RootGameSession");}
  catch(ClassNotFoundException missing){throw new AssertionError("trusted-game binding client is missing");}
  Class<?> listener=Class.forName(type.getName()+"$Listener");
  Object l=Proxy.newProxyInstance(type.getClassLoader(),new Class<?>[]{listener},(p,m,v)->{
   if(m.getName().equals("display")){displays++;check((Integer)v[0]>0,"invalid display accepted");}
   if(m.getName().equals("closed"))closed++;
   if(m.getName().equals("failed")){failed++;failureReason=v[0].toString();}
   return null;
  });
  Context context=new Context();if(a[0].equals("bind-denied"))context.accept=false;
  Constructor<?> ctor=type.getDeclaredConstructor(Context.class,listener);ctor.setAccessible(true);client=ctor.newInstance(context,l);
  invoke("start",new Class<?>[]{String.class,int.class,int.class,int.class},"native-route",608,1080,270);Handler.advance(0);
  check(context.binds==(a[0].equals("bind-denied")?2:1)&&context.intent.target.pkg.equals("io.github.saycm.huyaplus"),"must bind only the module service");
  if(a[0].equals("bind-denied")){check(failed==1&&closed==1,"failed bind must complete once");
   check("SERVICE_UNAVAILABLE".equals(failureReason),"denied binding was mislabeled as root failure: "+failureReason);return;}
  Fake remote=new Fake();
  if(a[0].equals("cancel-pending")){
   invoke("stop",new Class<?>[]{});context.connection.onServiceConnected(null,remote);Handler.advance(0);
   check(remote.starts==0&&closed==1&&context.unbinds==1,"cancelled pending binding started a root game");return;
  }
  if(a[0].equals("start-denied"))remote.reject=true;
  context.connection.onServiceConnected(null,remote);Handler.advance(0);
  if(a[0].equals("start-denied")){check(failed==1&&closed==1&&context.unbinds==1,"denied start retained binding or lost completion");
   check("SERVICE_UNAVAILABLE".equals(failureReason),"service rejection was mislabeled as root failure: "+failureReason);return;}
  check(remote.starts==1&&remote.action.equals("native-route"),"native action was changed");
  if(a[0].equals("death")){remote.die();Handler.advance(0);context.connection.onServiceDisconnected(null);Handler.advance(0);
   check(failed==1&&closed==1&&context.unbinds==1,"binder death must finish once");
   check("SERVICE_UNAVAILABLE".equals(failureReason),"service death was mislabeled as root failure: "+failureReason);
   Method confirmed=type.getDeclaredMethod("releaseConfirmed");confirmed.setAccessible(true);
   check(!(Boolean)confirmed.invoke(client),"transport loss cannot confirm helper exit");return;}
  if(a[0].equals("invalid-display")){callback(remote,1,0);check(displays==0&&failed==1,"primary display must not be accepted");return;}
  callback(remote,1,9);callback(remote,1,9);check(displays==1&&remote.go==0,"display callback is once; startup waits for explicit GO");
  invoke("go",new Class<?>[]{});invoke("go",new Class<?>[]{});check(remote.go==1,"GO must be single use");
  invoke("stop",new Class<?>[]{});invoke("stop",new Class<?>[]{});check(remote.stops==1&&closed==0,"stop waits for resource-release acknowledgment");
  callback(remote,2,0);callback(remote,2,0);check(closed==1&&context.unbinds==1,"release acknowledgment completes once");
  Method confirmed=type.getDeclaredMethod("releaseConfirmed");confirmed.setAccessible(true);
  check((Boolean)confirmed.invoke(client),"CLOSED confirms helper exit");
 }
}
''',
}


class RootGameSessionTest(unittest.TestCase):
    def test_binding_ownership_cancellation_and_release(self):
        with tempfile.TemporaryDirectory(prefix='root-session-') as directory:
            root = Path(directory)
            files = []
            for name, source in SOURCES.items():
                p = root / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(source, encoding='utf-8')
                files.append(p)
            package = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'
            files.append(package / 'GameStartResult.java')
            if (package / 'RootGameSession.java').is_file():
                files.append(package / 'RootGameSession.java')
            built = subprocess.run([JDK / 'bin/javac.exe', '-encoding', 'UTF-8', '-d', root, *files], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            for case in ('normal', 'bind-denied', 'cancel-pending', 'start-denied', 'death', 'invalid-display'):
                with self.subTest(case=case):
                    result = subprocess.run([JDK / 'bin/java.exe', '-cp', root, 'io.github.saycm.huyaplus.RootSessionTest', case], capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)
