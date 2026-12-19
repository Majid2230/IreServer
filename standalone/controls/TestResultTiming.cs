// Run the result speed rules against the original prefab timings without
// initializing Unity. Check49 verifies that the real client calls these rules.
using System;
using Ire;
public class dfTweenPlayableBase { public float StartDelay; }
public class dfTweenGroup : dfTweenPlayableBase { public dfTweenPlayableBase[] Tweens; }
public class dfTweenComponentBase : dfTweenPlayableBase { public float Length; }
public class dfTweenVector3 : dfTweenComponentBase {}
public class dfTweenFloat : dfTweenComponentBase {}
namespace UnityEngine {
 public class GameObject {}
 public class Object { public static void Destroy(GameObject o,float t) {} }
}
namespace Ire {
 public class GameMgr {
  public enum GameProcess { None, WaitStart, Play, Pause, WaitEnd, End }
  public GameProcess CurProcess;
 }
}
class TestResultTiming {
 static void Check(bool ok,string name){if(!ok)throw new Exception(name);}
 static dfTweenGroup Group(params dfTweenPlayableBase[] all) {
  return new dfTweenGroup{StartDelay=.5f,Tweens=all};
 }
 static void Main(){
  Check(!ResultTiming.Closing(null),"missing manager");
  foreach(GameMgr.GameProcess phase in Enum.GetValues(typeof(GameMgr.GameProcess)))
    Check(ResultTiming.Closing(new GameMgr{CurProcess=phase})==(phase==GameMgr.GameProcess.WaitEnd),
          "Only pull items early after victory");
  foreach(bool up in new[]{false,true}){
   var clear=new dfTweenVector3{Length=2f,StartDelay=3.5f};
   var xp=new dfTweenFloat{Length=.5f,StartDelay=.7f};
   var rank=new dfTweenVector3{Length=.3f,StartDelay=1f};
   var list=new dfTweenVector3{Length=.3f};
   var level=new dfTweenVector3{Length=.3f};
   var banner=Group(clear);
   var cards=Group(rank,xp,null);
   ResultTiming.Prepare(banner,cards,list,level,up);
   Check(banner.StartDelay==0 && clear.StartDelay==0 && cards.StartDelay==0,"No banner wait");
   Check(xp.StartDelay+xp.Length <= rank.StartDelay+rank.Length,"XP before card input");
   float duration=.10f+clear.Length+rank.StartDelay+rank.Length+list.Length;
   if (up) duration+=level.Length+.22f;
   Check(duration>0f && duration<=1f,"Result pacing");
   ResultTiming.Prepare(banner,cards,list,level,up);
   Check(rank.StartDelay==.12f,"Repeated activation");
  }
  var fail=new dfTweenVector3{Length=3f};
  var loss=Group(fail);
  ResultTiming.Prepare(loss,null,null,null,false);
  Check(loss.StartDelay==0 && fail.Length>0 && fail.Length+.1f<=1f,"Defeat timing");
  ResultTiming.Prepare(null,null,null,null,false);
  Console.WriteLine("Timing rules passed for victory, level-up, defeat, repeated activation and every game state.");
 }
}
