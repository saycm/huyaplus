"""Exercise failure reporting with a synthetic, offline transport only."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_huya_loader_lifecycle import ROOT, JDK, EXE


SOURCES = {
    'io/github/saycm/huyaplus/NativeTaskRunner.java': '''package io.github.saycm.huyaplus;
class NativeTaskRunner {
 interface Reply {void complete(TaskWire.Struct body,int code);}
 interface ActionReply {void complete(boolean success,String detail);}
}''',
    'io/github/saycm/huyaplus/HuyaComponents.java': '''package io.github.saycm.huyaplus;
class HuyaComponents {static Object get(ClassLoader l,Class<?> type){
 return (com.duowan.kiwi.base.login.api.ILoginComponent)()->new com.duowan.kiwi.base.login.api.ILoginModule();
}}''',
    'com/duowan/kiwi/base/login/api/ILoginComponent.java': '''package com.duowan.kiwi.base.login.api;
public interface ILoginComponent {ILoginModule getLoginModule();}''',
    'com/duowan/kiwi/base/login/api/ILoginModule.java': '''package com.duowan.kiwi.base.login.api;
public class ILoginModule {public boolean isLogin(){return true;} public long getUid(){return 12;}}''',
    'com/duowan/taf/jce/JceOutputStream.java': '''package com.duowan.taf.jce;
public class JceOutputStream {public void setServerEncoding(String s){}
 public byte[] toByteArray(){return new byte[0];}}''',
    'com/duowan/biz/wup/WupHelper.java': '''package com.duowan.biz.wup;
public class WupHelper {
 public static User getUserId(){return new User();}
 public static class User {public long lUid=12;
  public void writeTo(com.duowan.taf.jce.JceOutputStream out){}
 }
}''',
    'com/duowan/jce/wup/UniPacket.java': '''package com.duowan.jce.wup;
public class UniPacket {public void decode(byte[] bytes){}}''',
    'com/huya/kiwi/crossplatform/common/wup/HybridJceCallback.java': '''package com.huya.kiwi.crossplatform.common.wup;
public interface HybridJceCallback {void onResponse(byte[] bytes); void a(int code,String message);}''',
    'ryxq/g05.java': '''package ryxq;
import com.huya.kiwi.crossplatform.common.wup.HybridJceCallback;
public class g05 {
 public static int calls; public static String mode;
 final HybridJceCallback callback;
 g05(HybridJceCallback c){callback=c;}
 public static g05 a(com.duowan.jce.wup.UniPacket p,int a,int b,Number n,HybridJceCallback c){
  calls++;return new g05(c);
 }
 public void execute(){
  if(mode.equals("invocation"))throw new IllegalArgumentException("private-token-123");
  if(mode.equals("transport")){callback.a(503,"private-token-123");callback.a(503,"duplicate");}
  else if(mode.equals("server")){callback.onResponse(io.github.saycm.huyaplus.TaskDiagnosticsTest.errorResponse());}
  else {callback.onResponse(new byte[]{(byte)0xff});callback.onResponse(new byte[]{(byte)0xff});}
 }
}''',
    'io/github/saycm/huyaplus/TaskDiagnosticsTest.java': r'''package io.github.saycm.huyaplus;
import java.util.*;import java.util.function.Consumer;
public class TaskDiagnosticsTest {
 static void check(boolean b,String why){if(!b)throw new AssertionError(why);}
 public static byte[] errorResponse(){
  TaskWire.Struct packet=TaskWire.unpack(TaskWire.packet("wupui","getLiveBoxUserGrowthPage",new TaskWire.Struct(),1));
  Map<String,byte[]> attributes=new LinkedHashMap<>();
  attributes.put("",TaskWire.encode(new TaskWire.Struct().field(0,429)));
  packet.put(7,TaskWire.encode(new TaskWire.Struct().field(0,attributes)));
  byte[] bytes=TaskWire.encode(packet);
  return java.nio.ByteBuffer.allocate(bytes.length+4).putInt(bytes.length+4).put(bytes).array();
 }
 public static void main(String[] args)throws Exception{
  String mode=args[0];ryxq.g05.mode=mode;
  if(mode.equals("summary")||mode.equals("summary-nested")){
   java.lang.reflect.Method summary;
   try{summary=HuyaTaskClient.class.getDeclaredMethod("failureSummary",Throwable.class);}
   catch(NoSuchMethodException e){throw new AssertionError("missing-member detail is not safely reported");}
   Throwable failure=new java.lang.reflect.InvocationTargetException(
     new NoSuchMethodException("local.Test.callback [private-token-123]"));
   if(mode.equals("summary-nested"))failure=new java.lang.reflect.InvocationTargetException(failure);
   String detail=(String)summary.invoke(null,failure);
   check(detail.contains("NoSuchMethodException")&&detail.contains("local.Test.callback"),detail);
   check(!detail.contains("private-token"),"exception message leaked: "+detail);return;
  }
  List<String> messages=new ArrayList<>();int[] replies={0};
  ClassLoader loader=new ClassLoader(TaskDiagnosticsTest.class.getClassLoader()){
   @Override public Class<?> loadClass(String name)throws ClassNotFoundException{
    if(mode.equals("missing")&&name.equals("com.duowan.kiwi.base.login.api.ILoginComponent"))
     throw new ClassNotFoundException(name+" private-token-123");
    return super.loadClass(name);
   }
  };
  java.lang.reflect.Constructor<HuyaTaskClient> constructor;
  try{constructor=HuyaTaskClient.class.getDeclaredConstructor(ClassLoader.class,Consumer.class);}
  catch(NoSuchMethodException e){throw new AssertionError("task client has no failure diagnostic output");}
  Consumer<String> logger=message->{messages.add(message);
   if(mode.equals("broken-logger"))throw new IllegalStateException("private-token-123");};
  HuyaTaskClient client=constructor.newInstance(loader,logger);
  client.send(12,"wupui","getLiveBoxUserGrowthPage",new TaskWire.Struct(),(body,code)->{
   replies[0]++;check(code==(mode.equals("server")?429:-1),"failure code changed");check(body.isEmpty(),"failed request gained response data");
  });
  check(replies[0]==1,"diagnostics changed completion count: "+replies[0]);
  check(messages.size()==1,"missing or duplicate diagnostic: "+messages);
  String report=messages.get(0);
  check(report.contains("getLiveBoxUserGrowthPage"),"no operation context");
  check(!report.contains("private-token"),"raw error message leaked: "+report);
  if(mode.equals("missing")){
   check(ryxq.g05.calls==0,"missing local interface sent a request");
   check(report.contains("接口缺失")&&report.contains("ClassNotFoundException"),report);
  }else{
   check(ryxq.g05.calls==1,"failure introduced retry");
   if(mode.equals("server"))check(report.contains("服务端返回代码 429"),report);
   else if(mode.equals("transport"))check(report.contains("传输失败")&&report.contains("错误码 503"),report);
   else if(mode.equals("invocation"))check(report.contains("请求执行")&&report.contains("IllegalArgumentException"),report);
   else check(report.contains("响应解析失败"),report);
  }
 }
}''',
}


class TaskDiagnosticsTest(unittest.TestCase):
    def test_failure_sources_and_private_error_data(self):
        with tempfile.TemporaryDirectory(prefix='task-diagnostics-') as folder:
            root = Path(folder)
            sources = []
            for name, source in SOURCES.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(source, encoding='utf8')
                sources.append(str(path))
            package = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'
            sources.extend(str(package / (name + '.java')) for name in ('HuyaTaskClient', 'TaskWire', 'HuyaWupTypes'))
            result = subprocess.run([str(JDK / 'bin' / ('javac' + EXE)), '-encoding', 'UTF-8',
                                     '-d', str(root), *sources], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            for mode in ('missing', 'transport', 'invocation', 'parse', 'broken-logger', 'server', 'summary', 'summary-nested'):
                with self.subTest(mode=mode):
                    result = subprocess.run([str(JDK / 'bin' / ('java' + EXE)), '-cp', str(root),
                                             'io.github.saycm.huyaplus.TaskDiagnosticsTest', mode],
                                            capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)
