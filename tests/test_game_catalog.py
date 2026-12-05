"""Check the game catalog through real TaskWire encoding, without a device."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
JDK = Path(os.environ["JAVA_HOME"])
EXE = ".exe" if os.name == "nt" else ""

HARNESS = r'''
package io.github.saycm.huyaplus;
import java.util.*;
public class GameCatalogTest {
 static TaskWire.Struct s(Object... values){
  TaskWire.Struct out=new TaskWire.Struct();
  for(int i=0;i<values.length;i+=2)out.put((Integer)values[i],values[i+1]);return out;
 }
 static TaskWire.Struct wire(TaskWire.Struct value){return TaskWire.decode(TaskWire.encode(value));}
 static TaskWire.Struct normal(long id,String game,int type,int progress){
  return s(1,"游戏 "+game,2,"试玩说明",3,"https://assets.example/icon.png",4,type,5,60,
   6,List.of(s(0,7,1,"gold",2,88L,3,"金币",4,"coin",5,0)),
   7,"https://m.huya.com/?hyaction=verified-by-executor&gameID="+game,
   8,"去完成",11,type==54?8:1,12,progress,13,0,14,id,
   17,Map.of("scene","trial"),19,game,20,1);
 }
 static TaskWire.Struct reward(long id,TaskWire.Struct data){return s(0,id,1,1,2,TaskWire.encode(data));}
 static TaskWire.Struct page(List<TaskWire.Struct> full,List<TaskWire.Struct> trial,TaskWire.Struct cumulative){
  TaskWire.Struct module=s(0,"玩60s领金币",2,trial);
  if(cumulative!=null)module.put(1,cumulative);
  return wire(s(0,1234L,1,List.of(),2,full,3,module));
 }
 static void require(boolean value,String reason){if(!value)throw new AssertionError(reason);}
 static void reject(Runnable run,String reason){
  try{run.run();throw new AssertionError(reason);}catch(IllegalArgumentException expected){}
 }
 static GameTaskCatalog.Task one(TaskWire.Struct data){
  return GameTaskCatalog.read(page(List.of(reward(11,data)),List.of(),null)).tasks.get(0);
 }
 public static void main(String[] args){
  switch(args[0]){
   case "normal-trial-cumulative": {
    TaskWire.Struct a=normal(11,"alpha",47,1),b=normal(12,"beta",53,0),c=normal(99,"",54,3);
    c.put(6,List.of(s(0,7,1,"bonus",2,888L)));c.put(7,"");
    GameTaskCatalog.Snapshot out=GameTaskCatalog.read(page(List.of(reward(11,a)),
     List.of(reward(11,a),reward(12,b)),reward(99,c)));
    require(out.tasks.size()==2,"full and trial lists were not combined/deduplicated");
    GameTaskCatalog.Task first=out.tasks.get(0),second=out.tasks.get(1);
    require(first.id==11&&first.type==47&&first.gameId.equals("alpha")&&first.gold==88,
     "normal task fields/tags");
    require(first.title.equals("游戏 alpha")&&first.action.contains("gameID=alpha")
     &&first.extra.equals(Map.of("scene","trial")),"normal text/map fields");
    require(first.isTrial()&&second.isTrial()&&!first.isCumulative(),"trial source lost");
    require(first.complete()&&first.claimable()&&!second.complete()&&!second.claimable(),"server state");
    require(first.blocked.isEmpty(),"normal candidate was blocked just because native route is unknown");
    require(first.key().equals("game/11")&&first.statusLabel().equals("可领奖")
     &&first.statusDetail().contains("1/1"),"stable key/status");
    require(out.cumulative!=null&&out.cumulative.id==99&&out.cumulative.gold==888
     &&out.cumulative.isCumulative()&&!out.cumulative.isTrial(),"cumulative slot");
    require(out.tasks.stream().noneMatch(t->t.id==99),"cumulative leaked into game tasks");
    require(!out.cumulative.claimable(),"incomplete 3/8 cumulative reward claimable");
    break;
   }
   case "same-game-distinct-tasks": {
    GameTaskCatalog.Snapshot out=GameTaskCatalog.read(page(
     List.of(reward(11,normal(11,"same",47,0)),reward(12,normal(12,"same",53,1))),List.of(),null));
    require(out.tasks.size()==2,"same game with different task IDs lost coins");
    require(out.tasks.stream().noneMatch(GameTaskCatalog.Task::isTrial),"full-list normal became trial by type alone");
    break;
   }
   case "conflicting-task-ids": {
    TaskWire.Struct a=normal(11,"same",47,0),b=normal(11,"different",47,0);
    reject(()->GameTaskCatalog.read(page(List.of(reward(11,a)),List.of(reward(11,b)),null)),
     "conflicting game IDs were accepted");
    final TaskWire.Struct changed=normal(11,"same",47,1);
    reject(()->GameTaskCatalog.read(page(List.of(reward(11,a)),List.of(reward(11,changed)),null)),
     "conflicting progress was accepted");
    break;
   }
   case "mixed-ad-and-unsupported": {
    TaskWire.Struct ad=s(0,"wx",1,"icon",2,"微信小游戏",3,s(0,"ad-id",4,60),
     4,List.of(s(0,7,2,100)),5,"去完成",6,1,7,1,8,0,9,"说明",10,Map.of("wechat_minigame","1"));
    TaskWire.Struct unknown=s(0,13L,1,7,2,TaskWire.encode(s(0,"unknown")));
    GameTaskCatalog.Snapshot out=GameTaskCatalog.read(page(List.of(reward(11,normal(11,"normal",47,0)),
     s(0,12L,1,2,2,TaskWire.encode(ad)),unknown,reward(14,normal(14,"reserve",61,1))),List.of(),null));
    require(out.tasks.size()==4,"unsupported task records were dropped");
    GameTaskCatalog.Task wx=out.tasks.get(1);
    require(wx.gameId.equals("wx")&&wx.gold==100&&wx.title.equals("微信小游戏")
     &&wx.blocked.contains("微信")&&!wx.claimable()&&!wx.isTrial(),"wechat ad was allowed/lost");
    require(!out.tasks.get(2).blocked.isEmpty()&&!out.tasks.get(2).claimable(),"unknown wrapper allowed");
    require(out.tasks.get(3).blocked.contains("预约")&&!out.tasks.get(3).claimable(),"reservation allowed");
    break;
   }
   case "malformed": {
    reject(()->GameTaskCatalog.read(wire(s(2,"wrong"))),"wrong list accepted");
    reject(()->GameTaskCatalog.read(page(List.of(s(0,11L,1,1,2,"not bytes")),List.of(),null)),"bad vData accepted");
    TaskWire.Struct bad=normal(11,"a",47,1);bad.put(11,"1");final TaskWire.Struct stringTarget=bad;
    reject(()->one(stringTarget),"string target coerced to number");
    bad=normal(11,"a",47,1);bad.remove(13);final TaskWire.Struct missing=bad;
    reject(()->one(missing),"missing receive state defaulted claimable");
    bad=normal(11,"a",47,1);bad.put(20,2);final TaskWire.Struct flag=bad;
    reject(()->one(flag),"invalid canComplete flag accepted");
    bad=normal(11,"a",47,1);bad.put(14,88L);final TaskWire.Struct mismatch=bad;
    reject(()->one(mismatch),"inner and outer task IDs disagreed");
    bad=normal(11,"a",47,1);bad.put(17,Map.of("bad",1));final TaskWire.Struct wrongMap=bad;
    reject(()->one(wrongMap),"non-string extension field accepted");
    break;
   }
   case "bad-payload": {
    reject(()->GameTaskCatalog.read(page(List.of(s(0,11L,1,1,2,new byte[]{0x16,10,1})),List.of(),null)),
     "truncated embedded TAF accepted");
    TaskWire.Struct bad=normal(11,"a",47,1);bad.put(11,0);
    require(!one(bad).claimable(),"zero target was claimable");
    break;
   }
   case "cumulative-role": {
    GameTaskCatalog.Snapshot out=GameTaskCatalog.read(page(
     List.of(reward(11,normal(11,"fake",54,8))),List.of(),reward(99,normal(99,"",47,1))));
    require(!out.tasks.get(0).isCumulative()&&!out.tasks.get(0).claimable()
     &&!out.tasks.get(0).blocked.isEmpty(),"ordinary type54 became cumulative");
    require(!out.cumulative.isCumulative()&&!out.cumulative.isTrial()&&!out.cumulative.claimable(),
     "dedicated cumulative slot accepted normal trial type");
    reject(()->GameTaskCatalog.read(page(List.of(reward(11,normal(11,"a",54,8))),List.of(),
     reward(11,normal(11,"a",54,8)))),"same ID reused for cumulative and ordinary");
    break;
   }
   case "server-status-priority": {
    TaskWire.Struct data=normal(11,"a",47,1);data.put(20,0);
    GameTaskCatalog.Task task=one(data);
    require(!task.complete()&&!task.claimable()&&!task.statusLabel().equals("可领奖"),"canComplete ignored");
    data.put(13,1);task=one(data);
    require(!task.statusLabel().equals("已领取"),"receive state overrode canComplete=0 priority");
    data.put(20,1);task=one(data);
    require(task.complete()&&!task.claimable()&&task.statusLabel().equals("已领取"),"received priority");
    data.remove(20);data.put(13,0);task=one(data);
    require(task.canComplete==1&&task.claimable(),"confirmed protocol default canComplete=1");
    break;
   }
   case "reward-request": {
    TaskWire.Struct request=wire(one(normal(11,"a",47,1)).request(17));
    require(request.size()==4&&request.number(1)==11&&request.number(2)==17
     &&request.text(3).isEmpty()&&request.get(4).equals(Map.of()),"reward request tags or unrequested mpExt forwarded");
    require(!request.containsKey(0),"catalog persisted/injected user identity");
    break;
   }
   case "entrances": {
    TaskWire.Struct ad=s(0,"ad",4,60);
    TaskWire.Struct raw=wire(s(0,1L,1,List.of(s(0,"native",1,"内置候选",2,"icon",3,"hy://candidate",4,1,5,s()),
     s(0,"adgame",1,"广告入口",2,"adicon",3,"https://external.example",4,2,5,ad)),2,List.of()));
    GameTaskCatalog.Snapshot out=GameTaskCatalog.read(raw);
    require(out.entrances.size()==2&&out.tasks.isEmpty()&&out.cumulative==null,"entrances lost");
    GameTaskCatalog.Entrance first=out.entrances.get(0),second=out.entrances.get(1);
    require(first.id.equals("native")&&first.title.equals("内置候选")&&first.action.equals("hy://candidate")
     &&first.type==1&&first.icon.equals("icon"),"entrance tags");
    require(second.type==2&&second.adTaskInfo.number(4)==60,"ad entrance payload lost");
    break;
   }
   case "group-event-conditions": {
    TaskWire.Struct first=normal(503,"group-game",46,0),second=normal(685,"group-game",46,0);
    first.put(1,"累计通关50章");first.put(11,50);first.put(6,List.of(s(0,7,2,10000L)));
    second.put(1,"累计通关200章");second.put(11,200);second.put(6,List.of(s(0,7,2,30000L)));
    TaskWire.Struct summary=normal(503,"group-game",46,0);summary.put(11,200);
    TaskWire.Struct group=s(0,105L,1,3,2,TaskWire.encode(s(0,105L,1,summary,2,List.of(first,second))));
    GameTaskCatalog.Snapshot out=GameTaskCatalog.read(page(List.of(group),List.of(),null));
    require(out.tasks.size()==2,"group child reward conditions were hidden");
    require(out.tasks.get(0).id==503&&out.tasks.get(0).target==50&&out.tasks.get(0).gold==10000
      &&out.tasks.get(1).id==685&&out.tasks.get(1).target==200,"group summary overrode child ID or condition");
    require(out.tasks.stream().noneMatch(GameTaskCatalog.Task::isTrial)
      &&out.tasks.stream().noneMatch(GameTaskCatalog.Task::claimable),"event children were automatically playable or claimable");
    require(out.tasks.get(0).statusDetail().contains("10000")&&out.tasks.get(0).statusDetail().contains("0/50"),"gold/condition not visible");
    TaskWire.Struct bad=normal(503,"group-game",46,0);bad.remove(14);
    reject(()->GameTaskCatalog.read(page(List.of(s(0,105L,1,3,2,TaskWire.encode(s(2,List.of(bad))))),List.of(),null)),
      "group child without task ID was accepted");
    break;
   }
   case "unknown-normal": {
    GameTaskCatalog.Task task=one(normal(11,"a",999,1));
    require(task.id==11&&task.type==999&&!task.blocked.isEmpty()&&!task.claimable(),"unknown normal task lost/allowed");
    break;
   }
   default: throw new AssertionError("unknown fixture");
  }
 }
}
'''


class GameCatalogTest(unittest.TestCase):
    def test_real_wire_catalog_contract(self):
        source = ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus/GameTaskCatalog.java"
        self.assertTrue(source.is_file(), "GameTaskCatalog adapter is missing")
        with tempfile.TemporaryDirectory(prefix="game-catalog-") as folder:
            root = Path(folder)
            harness = root / "GameCatalogTest.java"
            harness.write_text(HARNESS, encoding="utf-8")
            result = subprocess.run(
                [str(JDK / "bin" / ("javac" + EXE)), "-encoding", "UTF-8", "-d", str(root),
                 str(source.with_name("TaskWire.java")), str(source), str(harness)],
                capture_output=True, text=True, encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(result.returncode, 0, result.stderr)
            for case in ("normal-trial-cumulative", "same-game-distinct-tasks", "conflicting-task-ids",
                         "mixed-ad-and-unsupported", "malformed", "bad-payload", "cumulative-role",
                         "server-status-priority", "reward-request", "entrances", "unknown-normal", "group-event-conditions"):
                with self.subTest(case=case):
                    result = subprocess.run(
                        [str(JDK / "bin" / ("java" + EXE)), "-cp", str(root),
                         "io.github.saycm.huyaplus.GameCatalogTest", case],
                        capture_output=True, text=True, encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW)
                    self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
