"""Synthetic regression fixtures for the experiment-only video coin parser."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
JDK = Path(os.environ["JAVA_HOME"])
EXE = ".exe" if os.name == "nt" else ""
CASES = (
    "redbag-multiple-rounds", "line-and-status", "mixed-six-path", "exclude-four-five",
    "missing-optionals", "unknown-ui", "duplicate-box", "duplicate-round",
    "negative-fields", "numeric-types-and-overflow", "text-types", "containers",
    "malformed-bytes", "multiple-modules", "immutable-snapshot", "unknown-fields",
)

HARNESS = r'''
package io.github.saycm.huyaplus;
import java.util.*;
import java.nio.file.*;
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
public class VideoCoinCatalogTest {
 static TaskWire.Struct s(Object... fields){
  TaskWire.Struct out=new TaskWire.Struct();
  for(int i=0;i<fields.length;i+=2)out.put((Integer)fields[i],fields[i+1]);return out;
 }
 static TaskWire.Struct wire(TaskWire.Struct raw){return TaskWire.decode(TaskWire.encode(raw));}
 static TaskWire.Struct round(String id,int seconds,int coins){return s(0,id,1,seconds,2,coins);}
 static TaskWire.Struct box(String id,int status,TaskWire.Struct... rounds){return s(0,id,1,Arrays.asList(rounds),2,status);}
 static TaskWire.Struct content(){return s(0,List.of(
  box("box-a",0,round("a-1",30,10),round("a-2",60,20)),
  box("box-b",1,round("b-1",90,40)),box("box-c",2,round("c-1",120,80))),1,2);}
 static TaskWire.Struct info(int ui,TaskWire.Struct content){return s(0,"视频金币",2,150,3,ui,4,TaskWire.encode(content),5,1,6,"https://example.invalid/?hyaction=video&key=private-action");}
 static TaskWire.Struct rsp(int ui,TaskWire.Struct content){return s(0,info(ui,content));}
 static TaskWire.Struct rsp(){return rsp(1,content());}
 static TaskWire.Struct mixed(int type,TaskWire.Struct rsp){return s(0,type,1,TaskWire.encode(rsp));}
 static TaskWire.Struct group(TaskWire.Struct... mixed){return s(2,6,4,Arrays.asList(mixed));}
 static TaskWire.Struct module(TaskWire.Struct... groups){return s(0,14,1,TaskWire.encode(s(0,Arrays.asList(groups))));}
 static TaskWire.Struct page(TaskWire.Struct... modules){return wire(s(1,Arrays.asList(modules)));}
 static VideoCoinCatalog.Snapshot read(TaskWire.Struct rsp){return VideoCoinCatalog.readModule(wire(rsp));}
 static void require(boolean ok,String why){if(!ok)throw new AssertionError(why);}
 static void reject(Runnable action,String why){
  try{action.run();throw new AssertionError(why);}catch(IllegalArgumentException expected){
   require(!String.valueOf(expected.getMessage()).contains("private-action"),"action leaked in diagnostic");
  }
 }
 static void rejectInfo(int tag,Object value){TaskWire.Struct i=info(1,content());i.put(tag,value);reject(()->VideoCoinCatalog.readModule(s(0,i)),"invalid module field "+tag);}
 static void rejectRound(int tag,Object value){
  TaskWire.Struct r=round("r",1,1);r.put(tag,value);
  if(value instanceof Double){
   r.remove(tag);ByteArrayOutputStream raw=new ByteArrayOutputStream();
   raw.writeBytes(new byte[]{0x09,0,1,0x0a});raw.writeBytes(TaskWire.encode(s(0,"b")));
   raw.writeBytes(new byte[]{0x19,0,1,0x0a});raw.writeBytes(TaskWire.encode(r));
   raw.writeBytes(ByteBuffer.allocate(9).put((byte)((tag<<4)|5)).putDouble((Double)value).array());
   raw.writeBytes(new byte[]{0x0b,0x2c,0x0b});rejectInfo(4,raw.toByteArray());
  }else reject(()->read(rsp(1,s(0,List.of(box("b",0,r))))),"invalid round field "+tag);
 }
 public static void main(String[] args)throws Exception{
  if(args[0].equals("phone")){
   VideoCoinCatalog.Snapshot out=VideoCoinCatalog.readModule(TaskWire.decode(Files.readAllBytes(Path.of(args[1]))));
   int rounds=0;for(VideoCoinCatalog.Box b:out.boxes)rounds+=b.rounds.size();
   require(!out.title.isEmpty()&&!out.action.isEmpty()&&!out.boxes.isEmpty(),"phone structure missing");
   System.out.println("ui="+out.uiType+" boxes="+out.boxes.size()+" rounds="+rounds+" actionPresent="+!out.action.isEmpty());return;
  }
  switch(args[0]){
   case "redbag-multiple-rounds":{
    VideoCoinCatalog.Snapshot out=read(rsp());
    require(out.title.equals("视频金币")&&out.action.contains("private-action")&&out.autoReceive==1&&out.uiType==1,"module tags");
    require(out.boxes.size()==3,"box count");VideoCoinCatalog.Box b=out.boxes.get(0);
    require(b.id.equals("box-a")&&b.status==0&&b.rounds.size()==2,"box rounds collapsed");
    VideoCoinCatalog.Round r=b.rounds.get(1);
    require(r.id.equals("a-2")&&r.seconds==60&&r.coins==20,"round tags");
    require(out.boxes.get(1).status==1&&out.boxes.get(2).status==2,"server statuses lost");break;
   }
   case "line-and-status":{
    TaskWire.Struct lines=s(0,List.of(s(0,round("l0",3,4),1,0),s(0,round("l1",5,6),1,1),s(0,round("l2",7,8),1,2)));
    VideoCoinCatalog.Snapshot out=read(rsp(2,lines));
    require(out.uiType==2&&out.boxes.size()==3,"line count");
    for(int j=0;j<3;j++){VideoCoinCatalog.Box b=out.boxes.get(j);require(b.status==j&&b.id.equals("l"+j)&&b.rounds.size()==1,"line box mapping");}
    require(out.boxes.get(2).rounds.get(0).coins==8,"line round");break;
   }
   case "mixed-six-path":{
    TaskWire.Struct ignored=s(0,5,1,new byte[]{0x16});
    VideoCoinCatalog.Snapshot out=VideoCoinCatalog.readPage(page(s(0,11,1,new byte[]{0x16}),module(s(2,11),group(ignored,mixed(6,rsp())))));
    require(out!=null&&out.boxes.get(0).rounds.size()==2&&out.title.equals("视频金币"),"wrong nesting or mixed selector");break;
   }
   case "exclude-four-five":{
    require(VideoCoinCatalog.readPage(page(module(group(s(0,4,1,new byte[]{0x16}),s(0,5,1,new byte[]{0x16})))))==null,"red/cumulative parsed as video");
    require(VideoCoinCatalog.readPage(page())==null&&VideoCoinCatalog.readPage(s())==null,"empty page fabricated snapshot");break;
   }
   case "missing-optionals":{
    VideoCoinCatalog.Snapshot empty=read(s(0,s(3,1)));
    require(empty.title.isEmpty()&&empty.action.isEmpty()&&empty.autoReceive==0&&empty.boxes.isEmpty(),"module defaults");
    VideoCoinCatalog.Snapshot out=read(rsp(1,s(0,List.of(s(1,List.of(s()))))));
    VideoCoinCatalog.Box b=out.boxes.get(0);VideoCoinCatalog.Round r=b.rounds.get(0);
    require(b.id.isEmpty()&&b.status==0&&r.id.isEmpty()&&r.seconds==0&&r.coins==0,"row defaults");
    VideoCoinCatalog.Snapshot line=read(rsp(2,s(0,List.of(s()))));
    require(line.boxes.get(0).id.isEmpty()&&line.boxes.get(0).rounds.get(0).seconds==0,"line default struct");break;
   }
   case "unknown-ui":{
    for(int ui:new int[]{0,3,Integer.MAX_VALUE}){final int v=ui;reject(()->read(rsp(v,s())),"unknown ui accepted");}
    reject(()->read(s(0,s())),"missing ui must not select a layout");break;
   }
   case "duplicate-box":{
    reject(()->read(rsp(1,s(0,List.of(box("b",0),box("b",1))))),"duplicate box id");
    reject(()->read(rsp(1,s(0,List.of(s(),s())))),"duplicate default empty box id");break;
   }
   case "duplicate-round":{
    reject(()->read(rsp(1,s(0,List.of(box("b",0,round("r",1,1),round("r",2,2)))))),"duplicate round within box");
    reject(()->read(rsp(1,s(0,List.of(box("b1",0,round("r",1,1)),box("b2",1,round("r",2,2)))))),"duplicate round across boxes");
    reject(()->read(rsp(2,s(0,List.of(s(0,round("r",1,1)),s(0,round("r",2,2)))))),"duplicate line round");break;
   }
   case "negative-fields":{
    for(int tag:new int[]{2,3,5})rejectInfo(tag,-1);
    for(int tag:new int[]{1,2})rejectRound(tag,-1);
    reject(()->read(rsp(1,s(0,List.of(box("b",-1))))),"negative status");
    reject(()->VideoCoinCatalog.readPage(page(s(0,-1))),"negative module type");
    reject(()->VideoCoinCatalog.readPage(page(module(s(2,-1)))),"negative group type");
    reject(()->VideoCoinCatalog.readPage(page(module(group(s(0,-1))))),"negative mixed type");break;
   }
   case "numeric-types-and-overflow":{
    for(Object v:new Object[]{"1",1.0,1L+Integer.MAX_VALUE}){
     for(int tag:new int[]{2,3,5})rejectInfo(tag,v);
     for(int tag:new int[]{1,2})rejectRound(tag,v);
    }
    TaskWire.Struct i=info(1,content());i.put(5,0.0);
    reject(()->VideoCoinCatalog.readModule(s(0,i)),"integral double coerced");break;
   }
   case "text-types":{rejectInfo(0,1);rejectInfo(6,new byte[0]);rejectRound(0,1);reject(()->read(rsp(1,s(0,List.of(s(0,1))))),"box id type");break;}
   case "containers":{
    reject(()->VideoCoinCatalog.readPage(null),"null page");reject(()->VideoCoinCatalog.readModule(null),"null rsp");
    reject(()->VideoCoinCatalog.readPage(s(1,"modules")),"module list type");
    reject(()->VideoCoinCatalog.readPage(s(1,List.of("module"))),"module item type");
    reject(()->VideoCoinCatalog.readPage(page(s(0,14,1,s()))),"module bytes type");
    reject(()->VideoCoinCatalog.readPage(page(s(0,14,1,TaskWire.encode(s(0,"groups"))))),"groups list type");
    reject(()->VideoCoinCatalog.readPage(page(module(s(2,6,4,List.of("mixed"))))),"mixed struct type");
    reject(()->read(s(0,"module")),"rsp struct type");rejectInfo(4,s());
    reject(()->read(rsp(1,s(0,"boxes"))),"box list type");
    reject(()->read(rsp(1,s(0,List.of("box")))),"box struct type");
    reject(()->read(rsp(1,s(0,List.of(s(1,"rounds"))))),"round list type");
    reject(()->read(rsp(2,s(0,List.of(s(0,"round"))))),"line round struct type");break;
   }
   case "malformed-bytes":{
    rejectInfo(4,new byte[]{0x16,9,1});
    reject(()->VideoCoinCatalog.readPage(page(module(group(s(0,6,1,new byte[]{0x16,9,1}))))),"truncated rsp bytes");
    rejectInfo(4,new byte[]{0,1,0,2});break;
   }
   case "multiple-modules":{reject(()->VideoCoinCatalog.readPage(page(module(group(mixed(6,rsp()),mixed(6,rsp()))))),"multiple video catalogs");break;}
   case "immutable-snapshot":{
    VideoCoinCatalog.Snapshot out=read(rsp());
    try{out.boxes.clear();throw new AssertionError("mutable boxes");}catch(UnsupportedOperationException expected){}
    try{out.boxes.get(0).rounds.clear();throw new AssertionError("mutable rounds");}catch(UnsupportedOperationException expected){}break;
   }
   case "unknown-fields":{TaskWire.Struct r=rsp();r.put(99,"future");require(read(r).boxes.size()==3,"future field blocked");break;}
   default:throw new AssertionError("unknown case");
  }
 }
}
'''


class VideoCoinCatalogTest(unittest.TestCase):
    def test_synthetic_wire_contract(self):
        source = ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus/VideoCoinCatalog.java"
        self.assertTrue(source.is_file(), "VideoCoinCatalog parser is missing")
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        with tempfile.TemporaryDirectory(prefix="video-coin-catalog-") as folder:
            root = Path(folder)
            harness = root / "VideoCoinCatalogTest.java"
            harness.write_text(HARNESS, encoding="utf-8")
            result = subprocess.run(
                [str(JDK / "bin" / ("javac" + EXE)), "-J-Duser.language=en", "-encoding", "UTF-8", "-d", str(root),
                 str(source.with_name("TaskWire.java")), str(source), str(harness)],
                capture_output=True, text=True, encoding="utf-8", creationflags=flags)
            self.assertEqual(result.returncode, 0, result.stderr)
            for case in CASES:
                with self.subTest(case=case):
                    result = subprocess.run(
                        [str(JDK / "bin" / ("java" + EXE)), "-cp", str(root),
                         "io.github.saycm.huyaplus.VideoCoinCatalogTest", case],
                        capture_output=True, text=True, encoding="utf-8", creationflags=flags)
                    self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
