"""Exercise the red-packet directory using anonymous, real TaskWire fixtures."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
JDK = Path(os.environ["JAVA_HOME"])
EXE = ".exe" if os.name == "nt" else ""
CASES = (
    "module-path-and-fields", "first-pending-and-unknown", "no-inferred-receipt",
    "fresh-server-status", "count-boundaries", "inactive-and-empty-key", "no-red-module",
    "immutable-rows", "duplicate-packet-no", "multiple-red-modules", "negative-fields",
    "int32-overflow", "numeric-types", "text-types", "container-types",
    "missing-fields", "malformed-bytes", "integer-boundaries", "unknown-fields",
)

HARNESS = r'''
package io.github.saycm.huyaplus;
import java.util.*;
import java.nio.ByteBuffer;
public class RedPacketCatalogTest {
 static TaskWire.Struct s(Object... fields){
  TaskWire.Struct out=new TaskWire.Struct();
  for(int i=0;i<fields.length;i+=2)out.put((Integer)fields[i],fields[i+1]);return out;
 }
 static TaskWire.Struct wire(TaskWire.Struct data){return TaskWire.decode(TaskWire.encode(data));}
 static TaskWire.Struct packet(int no,long coins,int status,int mode){return s(0,no,1,coins,2,status,3,mode);}
 static TaskWire.Struct data(){return s(0,"匿名红包目录",1,0,2,3,
  3,List.of(packet(8,60,1,0),packet(2,80,0,1),packet(9,180,0,0)),4,"  anonymous-key  ",5,1);}
 static TaskWire.Struct mixed(TaskWire.Struct data){return s(0,4,1,TaskWire.encode(data));}
 static TaskWire.Struct group(TaskWire.Struct... mixed){return s(2,6,4,Arrays.asList(mixed));}
 static TaskWire.Struct module(TaskWire.Struct... groups){return s(0,14,1,TaskWire.encode(s(0,Arrays.asList(groups))));}
 static TaskWire.Struct page(TaskWire.Struct... modules){return wire(s(0,"",1,Arrays.asList(modules)));}
 static TaskWire.Struct pageData(TaskWire.Struct data){return page(module(group(mixed(data))));}
 static RedPacketCatalog.Snapshot read(TaskWire.Struct data){return RedPacketCatalog.read(pageData(data));}
 static void require(boolean ok,String reason){if(!ok)throw new AssertionError(reason);}
 static void reject(Runnable run,String reason){
  try{run.run();throw new AssertionError(reason);}catch(IllegalArgumentException expected){
   require(!String.valueOf(expected.getMessage()).contains("anonymous-key"),"task key leaked into error");
  }
 }
 static byte[] floating(TaskWire.Struct rest,int tag,double number){
  byte[] prefix=TaskWire.encode(rest);
  return ByteBuffer.allocate(prefix.length+9).put(prefix).put((byte)((tag<<4)|5)).putDouble(number).array();
 }
 static TaskWire.Struct pageRawRed(byte[] raw){return page(module(group(s(0,4,1,raw))));}
 static void rejectModuleField(int tag,Object value){TaskWire.Struct d=data();d.put(tag,value);reject(()->read(d),"bad module field "+tag);}
 static void rejectPacketField(int tag,Object value){
  TaskWire.Struct row=packet(1,60,0,0);row.put(tag,value);TaskWire.Struct d=data();d.put(3,List.of(row));
  reject(()->read(d),"bad packet field "+tag);
 }
 public static void main(String[] args){
  switch(args[0]){
   case "module-path-and-fields": {
    RedPacketCatalog.Snapshot out=read(data());
    require(out.title.equals("匿名红包目录")&&out.received==0&&out.total==3&&out.active==1,"module field tags");
    require(out.key.equals("  anonymous-key  "),"key was normalized instead of retained locally");
    require(out.packets.size()==3,"all rows missing");
    RedPacketCatalog.Packet row=out.packets.get(1);
    require(row.no==2&&row.coins==80&&row.status==0&&row.mode==1,"packet field tags");
    require(out.next()==row,"next did not return the existing first pending row");break;
   }
   case "first-pending-and-unknown": {
    TaskWire.Struct d=data();d.put(3,List.of(packet(4,900,77,9),packet(7,20,1,0),packet(8,10,0,0),packet(1,500,0,1)));
    RedPacketCatalog.Snapshot out=read(d);
    require(out.packets.size()==4&&out.packets.get(0).status==77&&out.packets.get(0).mode==9,"unknown state dropped");
    require(out.next().no==8,"candidate sorted by no/coins or unknown status executed");
    d.put(3,List.of(packet(4,900,77,9),packet(7,20,1,0)));
    require(read(d).next()==null,"unknown state treated as pending");break;
   }
   case "no-inferred-receipt": {
    TaskWire.Struct d=data();d.put(1,2);d.put(3,List.of(packet(8,9999,0,0),packet(2,1,1,1)));
    RedPacketCatalog.Snapshot out=read(d);
    require(out.received==2&&out.packets.size()==2&&out.packets.get(0).status==0&&out.next().no==8,
     "count/list length/coins fabricated receipt status");break;
   }
   case "fresh-server-status": {
    TaskWire.Struct d=data();RedPacketCatalog.Snapshot old=read(d);
    d.put(1,1);d.put(3,List.of(packet(8,60,1,0),packet(2,160,1,1),packet(9,180,0,0)));
    RedPacketCatalog.Snapshot fresh=read(d);
    require(old.next().no==2&&old.received==0&&old.packets.get(1).status==0,"old snapshot mutated");
    require(fresh.next().no==9&&fresh.received==1&&fresh.packets.get(1).status==1,"fresh server status ignored");break;
   }
   case "count-boundaries": {
    TaskWire.Struct d=data();d.put(1,3);require(read(d).next()==null,"equal count offered next");
    d.put(1,4);require(read(d).next()==null,"over-total count offered next");
    d.put(1,0);d.put(2,0);require(read(d).next()==null,"zero total offered next");break;
   }
   case "inactive-and-empty-key": {
    TaskWire.Struct d=data();d.put(5,0);require(read(d).next()==null,"inactive offered next");
    d.put(5,2);require(read(d).next()==null,"unknown activity offered next");
    d.put(5,1);d.put(4,"");require(read(d).next()==null&&read(d).packets.size()==3,"empty key executed/dropped rows");break;
   }
   case "no-red-module": {
    TaskWire.Struct irrelevantGroup=s(2,11,3,new byte[]{0x16});
    TaskWire.Struct irrelevantMixed=s(0,99,1,new byte[]{0x16});
    RedPacketCatalog.Snapshot out=RedPacketCatalog.read(page(s(0,11,1,new byte[]{0x16}),module(irrelevantGroup,group(irrelevantMixed))));
    require(out.packets.isEmpty()&&out.next()==null&&out.received==0&&out.total==0&&out.active==0&&out.key.isEmpty(),"unrelated types became red packets");
    require(RedPacketCatalog.read(page()).next()==null,"empty directory offered next");break;
   }
   case "immutable-rows": {
    RedPacketCatalog.Snapshot out=read(data());
    try{out.packets.clear();throw new AssertionError("mutable packet rows");}catch(UnsupportedOperationException expected){}
    require(out.next().no==2&&out.packets.size()==3,"mutation changed selection");break;
   }
   case "duplicate-packet-no": {
    TaskWire.Struct d=data();d.put(3,List.of(packet(1,60,0,0),packet(1,60,0,0)));
    reject(()->read(d),"identical duplicate number accepted");
    d.put(3,List.of(packet(1,60,0,0),packet(1,120,1,1)));
    reject(()->read(d),"conflicting duplicate number accepted");break;
   }
   case "multiple-red-modules": {
    TaskWire.Struct a=mixed(data()),b=mixed(data());
    reject(()->RedPacketCatalog.read(page(module(group(a,b)))),"two red entries merged");
    reject(()->RedPacketCatalog.read(page(module(group(a),group(b)))),"two red groups merged");
    reject(()->RedPacketCatalog.read(page(module(group(a)),module(group(b)))),"two page modules merged");break;
   }
   case "negative-fields": {
    for(int tag:new int[]{1,2,5})rejectModuleField(tag,-1);
    for(int tag=0;tag<4;tag++)rejectPacketField(tag,-1L);
    reject(()->RedPacketCatalog.read(page(s(0,-1,1,new byte[0]))),"negative page type");
    reject(()->RedPacketCatalog.read(page(module(s(2,-1,4,List.of())))),"negative group type");
    reject(()->RedPacketCatalog.read(page(module(group(s(0,-1,1,new byte[0]))))),"negative mixed type");break;
   }
   case "int32-overflow": {
    long big=1L+Integer.MAX_VALUE;
    for(int tag:new int[]{1,2,5})rejectModuleField(tag,big);
    for(int tag:new int[]{0,2,3})rejectPacketField(tag,big);
    reject(()->RedPacketCatalog.read(page(s(0,big,1,new byte[0]))),"page type overflow");
    reject(()->RedPacketCatalog.read(page(module(s(2,big,4,List.of())))),"group type overflow");
    reject(()->RedPacketCatalog.read(page(module(group(s(0,big,1,new byte[0]))))),"mixed type overflow");break;
   }
   case "numeric-types": {
    for(int tag:new int[]{1,2,5})rejectModuleField(tag,"1");
    for(int tag=0;tag<4;tag++)rejectPacketField(tag,"1");
    TaskWire.Struct d=data();d.remove(1);
    reject(()->RedPacketCatalog.read(pageRawRed(floating(d,1,0.0))),"integral double was coerced");
    TaskWire.Struct row=packet(1,60,0,0);row.remove(1);
    TaskWire.Struct red=data();red.remove(3);
    byte[] prefix=TaskWire.encode(red),rawRow=floating(row,1,60.5);
    byte[] raw=ByteBuffer.allocate(prefix.length+rawRow.length+5).put(prefix)
     .put((byte)0x39).put((byte)0).put((byte)1).put((byte)0x0a).put(rawRow).put((byte)0x0b).array();
    reject(()->RedPacketCatalog.read(pageRawRed(raw)),"fractional reward was truncated");break;
   }
   case "text-types": {
    rejectModuleField(0,1);rejectModuleField(4,new byte[]{1});break;
   }
   case "container-types": {
    reject(()->RedPacketCatalog.read(null),"null page accepted");
    reject(()->RedPacketCatalog.read(s(1,"list")),"wrong page list");
    reject(()->RedPacketCatalog.read(s(1,List.of("module"))),"wrong page entry");
    reject(()->RedPacketCatalog.read(page(s(0,14,1,s()))),"module data was not bytes");
    reject(()->RedPacketCatalog.read(page(s(0,14,1,TaskWire.encode(s(0,"groups"))))),"wrong group list");
    reject(()->RedPacketCatalog.read(page(s(0,14,1,TaskWire.encode(s(0,List.of("group")))))),"wrong group entry");
    reject(()->RedPacketCatalog.read(page(module(s(2,6,4,"mixed")))),"wrong mixed list");
    reject(()->RedPacketCatalog.read(page(module(s(2,6,4,List.of("entry"))))),"wrong mixed entry");
    reject(()->RedPacketCatalog.read(page(module(group(s(0,4,1,s()))))),"red data was not bytes");
    rejectModuleField(3,"packets");rejectModuleField(3,List.of("packet"));
    reject(()->RedPacketCatalog.read(s(1,List.of(s(0,"14",1,new byte[0])))),"string page type");break;
   }
   case "missing-fields": {
    reject(()->RedPacketCatalog.read(s()),"missing page list");
    reject(()->RedPacketCatalog.read(page(s(1,new byte[0]))),"missing page type");
    reject(()->RedPacketCatalog.read(page(s(0,14))),"missing module data");
    reject(()->RedPacketCatalog.read(page(s(0,14,1,TaskWire.encode(s())))),"missing groups");
    reject(()->RedPacketCatalog.read(page(module(s(4,List.of())))),"missing group type");
    reject(()->RedPacketCatalog.read(page(module(s(2,6)))),"missing mixed list");
    reject(()->RedPacketCatalog.read(page(module(group(s(1,new byte[0]))))),"missing mixed type");
    reject(()->RedPacketCatalog.read(page(module(group(s(0,4))))),"missing red data");
    for(int tag=0;tag<6;tag++){TaskWire.Struct d=data();d.remove(tag);reject(()->read(d),"missing red field");}
    for(int tag=0;tag<4;tag++){
     TaskWire.Struct row=packet(1,60,0,0);row.remove(tag);TaskWire.Struct d=data();d.put(3,List.of(row));
     reject(()->read(d),"missing packet field");
    }break;
   }
   case "malformed-bytes": {
    reject(()->RedPacketCatalog.read(page(s(0,14,1,new byte[]{0x16,8,1}))),"truncated group bytes");
    reject(()->RedPacketCatalog.read(pageRawRed(new byte[]{0x16,8,1})),"truncated red bytes");
    reject(()->RedPacketCatalog.read(pageRawRed(new byte[]{0,1,0,2})),"duplicate wire fields");break;
   }
   case "integer-boundaries": {
    TaskWire.Struct d=data();d.put(1,Integer.MAX_VALUE-1);d.put(2,Integer.MAX_VALUE);
    d.put(3,List.of(packet(0,Long.MAX_VALUE,0,Integer.MAX_VALUE),packet(Integer.MAX_VALUE,0,Integer.MAX_VALUE,0)));
    RedPacketCatalog.Snapshot out=read(d);
    require(out.next().no==0&&out.next().coins==Long.MAX_VALUE&&out.next().mode==Integer.MAX_VALUE,"valid integer limits lost");
    require(out.packets.get(1).status==Integer.MAX_VALUE&&out.packets.get(1).coins==0,"unknown max status/zero coins lost");break;
   }
   case "unknown-fields": {
    TaskWire.Struct d=data();d.put(99,"future");
    TaskWire.Struct row=packet(5,60,0,0);row.put(99,List.of("future"));d.put(3,List.of(row));
    RedPacketCatalog.Snapshot out=read(d);
    require(out.next().no==5&&out.packets.size()==1,"forward-compatible field blocked known server state");break;
   }
   default:throw new AssertionError("unknown fixture");
  }
 }
}
'''


class RedPacketCatalogTest(unittest.TestCase):
    def test_real_wire_catalog_contract(self):
        source = ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus/RedPacketCatalog.java"
        self.assertTrue(source.is_file(), "RedPacketCatalog parser is missing")
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        with tempfile.TemporaryDirectory(prefix="red-packet-catalog-") as folder:
            root = Path(folder)
            harness = root / "RedPacketCatalogTest.java"
            harness.write_text(HARNESS, encoding="utf-8")
            result = subprocess.run(
                [str(JDK / "bin" / ("javac" + EXE)), "-encoding", "UTF-8", "-d", str(root),
                 str(source.with_name("TaskWire.java")), str(source), str(harness)],
                capture_output=True, text=True, encoding="utf-8", creationflags=flags)
            self.assertEqual(result.returncode, 0, result.stderr)
            for case in CASES:
                with self.subTest(case=case):
                    result = subprocess.run(
                        [str(JDK / "bin" / ("java" + EXE)), "-cp", str(root),
                         "io.github.saycm.huyaplus.RedPacketCatalogTest", case],
                        capture_output=True, text=True, encoding="utf-8", creationflags=flags)
                    self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
