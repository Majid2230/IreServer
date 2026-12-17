using System;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;
class VerifyRelease
{
 static void Assert(bool test,string message){ if(!test)throw new Exception(message); }
 static MethodDefinition Method(ModuleDefinition m,string type,string method,int n=-1) {
  return m.GetType("Ire."+type).Methods.Single(fn=>fn.Name==method&&(n==-1||fn.Parameters.Count==n));
 }
 static string[] Calls(MethodDefinition m) {
  return m.Body.Instructions.Where(i=>i.Operand is MethodReference).Select(i=>((MethodReference)i.Operand).FullName).ToArray();
 }
 static void Main() {
  var orig=ModuleDefinition.ReadModule("/refs/Assembly-CSharp.dll");
  var game=ModuleDefinition.ReadModule("/out/Assembly-CSharp.dll");
  Assert(Calls(Method(game,"WebController","SuccessDungeon",3)).Count(c=>c.Contains("DungeonLoot::Receipt"))==1 &&
         Calls(Method(game,"WebController","SuccessQuest",3)).Count(c=>c.Contains("DungeonLoot::CampaignReceipt"))==1 &&
         Calls(Method(game,"QuestRecorder","PickupDropItems",1)).First().Contains("DungeonLoot::Record") &&
         Calls(Method(game,"QuestRecorder","Clear",0)).First().Contains("DungeonLoot::Clear"),
         "Separate campaign weapons and dungeon break pickups on successful clears");
  Assert(Calls(Method(game,"CollectBooksMgr","InitItemInfoGrouping",0)).Count(c=>c.Contains("BookView::Browse"))==1,
         "Codex arrows must use the playable variants of the selected family");
  Assert(Calls(Method(game,"comCollectList","Init",2)).Any(c=>c.Contains("BookView::Variants")),
         "Codex previews must match the reward calculation");
  var ext=ModuleDefinition.ReadModule("/out/IreExpansion.dll");
  int scanned=0;
  foreach(var m in new[]{game,ext})foreach(var t in m.GetTypes()) {
    Assert(!t.FullName.Contains("PracticeHP")&&!t.FullName.Contains("EclipsePanel"),"Dev type "+t.Name);
    foreach(var fn in t.Methods.Where(f=>f.HasBody)){
     scanned++;
     foreach(var it in fn.Body.Instructions){
      if(it.OpCode==OpCodes.Ldstr || it.Operand is MethodReference) {
       var s=it.Operand.ToString();
       foreach(var marker in new[]{"Unlimited HP","Developer controls","Unlimited resources","ire.solo.practice.hp","PracticeHP","TestKatana","TestBlade","EclipsePanel","Test Katana","ReforgeAllowed","CampaignWin","Win Stage"})
        Assert(!s.Contains(marker),"dev reference "+s);
      }
     }
    }
  }
  foreach(var site in new[]{new[]{"ResourcesMgr","UnLoadAll","CollectAfterUnload"},
                            new[]{"CombineCharacter","Despawn","CollectAfterDespawn"}}) {
    var expected=Calls(Method(orig,site[0],site[1])).Select(c=>c.Replace("System.GC::Collect()", "Ire.LocalServices::"+site[2]+"()"));
    Assert(Calls(Method(game,site[0],site[1])).SequenceEqual(expected),"Cleanup "+site[1]);
  }
  var actor=Method(game,"MoveController","Update").Body.Instructions;
  var skip=actor.Single(i=>i.OpCode==OpCodes.Brfalse && i.Previous.Operand is MethodReference &&
       ((MethodReference)i.Previous.Operand).Name=="get_Count");
  Assert(((FieldReference)((Instruction)skip.Operand).Next.Operand).Name=="decalShadow" &&
       skip.Next.Next.Next.OpCode==OpCodes.Newobj,"Only empty effect snapshots can be skipped");
  var trail=Method(game,"MeleeWeaponTrail","Update");
  var idle=trail.Body.Instructions.TakeWhile(i=>i.OpCode!=OpCodes.Ret).ToArray();
  Assert(idle.Count(i=>i.OpCode==OpCodes.Brtrue)==5 &&
    idle.Last().Operand==idle.Last().Next.Next &&
    Calls(trail).Skip(3).SequenceEqual(Calls(Method(orig,"MeleeWeaponTrail","Update"))),
    "Active trail rendering changed");
  var take=Calls(Method(game,"PlayerController","OnDamage",1));
  Assert(take.Count(n=>n.Contains("Ire.HP::OnDamage("))==1,"Player HP damage lost");
  foreach(var name in new[]{"OnPart_Release","ReleaseGroggy"}){
    var finish=Calls(Method(game,"PlayerController",name));
    Assert(finish.Count(n=>n.Contains("::OnDie("))==1,"Finisher death lost "+name);
    Assert(finish.SequenceEqual(Calls(Method(orig,"PlayerController",name))),"Finisher diverged");
  }
  foreach(var pair in new[]{new[]{"GameMgr","Pause"},new[]{"UpdateGUI","TabToContinue"}}) {
   Assert(Calls(Method(game,pair[0],pair[1],0)).SequenceEqual(Calls(Method(orig,pair[0],pair[1],0))),"developer UI "+pair[1]);
  }
  // The tutorial must wait for input before exposing controls or resuming play.
  foreach(var pair in new[]{
    new[]{"PlayerHUD","PlayConversation"},new[]{"PrologueMgr","StartNextStep"},
    new[]{"NormalQuestMgr","OnTutorialTriggerEnter"},new[]{"NormalQuestMgr","EndConversation"},
    new[]{"NormalQuestMgr","OnSetCommand"},new[]{"WorldBossMgr","OnShowBreakablePart"},
    new[]{"WorldBossMgr","EndConversation"},new[]{"WorldBossMgr","OnPart_Hold"}}){
   var input=Method(orig,pair[0],pair[1]);
   var output=Method(game,pair[0],pair[1]);
   Assert(Calls(output).SequenceEqual(Calls(input)),"Tutorial callbacks changed in "+pair[0]+"."+pair[1]);
  }
  Assert(Calls(Method(game,"EventToastMessage","OnVisibleToast",0)).Any(n=>n.Contains("SoloWorkshop::Silence(")),"Boss speech mute lost");
  var bonus=Calls(Method(game,"Affect_Damage","CalculateDamage"));
  foreach(var n in new[]{"SoloWorkshop::Elements(","SoloWorkshop::Statuses(","Attire::Buildup("})Assert(bonus.Any(x=>x.Contains(n)),"missing power hook "+n);
  Assert(Calls(Method(game,"CampMgr","Start",0)).Any(n=>n.Contains("Journey::Camp(")),"no journal");
  // Presentation gates may choose the existing decay branch or retire
  // scenery. The original callbacks, kill credit and drops must stay intact.
  foreach(var pair in new[]{new[]{"MoveController","OnDie"},new[]{"MonsterController","OnDie"},
      new[]{"BreakableController","BreakAll"},new[]{"BreakableController","OnDie"},
      new[]{"BombController","Explode"},new[]{"MonsterBaseSpawner","OnSpawnedDie"},
      new[]{"MonsterBaseSpawner","OnSpawnedEnd"}}){
    Assert(Calls(Method(orig,pair[0],pair[1])).SequenceEqual(
        Calls(Method(game,pair[0],pair[1])).Where(x=>!x.Contains("Ire.CombatStartup::")&&!x.Contains("Ire.DespairSlot::"))),
        "Native death callbacks diverged "+pair[0]+"."+pair[1]);
  }
  Assert(Calls(Method(game,"MoveController","OnDie")).Count(x=>x.Contains("CombatStartup::Fragments("))==3,
         "Expected 3 cosmetic branches");
  var props=Method(game,"BreakableController","BreakAll").Body.Instructions;
  var retire=props.Single(x=>x.Operand is MethodReference&&((MethodReference)x.Operand).Name=="RetireProp");
  var split=props.Single(x=>x.Operand is MethodReference&&((MethodReference)x.Operand).Name=="Split");
  Assert(retire.Next.OpCode==OpCodes.Brtrue&&retire.Next.Operand==split.Next&&
         retire.Next.Next.OpCode==OpCodes.Ldc_I4_3,"Scenery shortcut must only skip shard creation");
  Assert(Calls(Method(game,"QuestHUD","Start")).Count(x=>x.Contains("CombatStartup::PrepareGauge("))==1,
         "Gauge setup not wired");
  Assert(Calls(Method(ext,"Journey","StartRun")).Any(x=>x.Contains("CombatStartup::Begin("))&&
         Calls(Method(ext,"Journey","StartRun")).Any(x=>x.Contains("Relics::Ready(")),
         "Combat setup not wired");
  Assert(ext.GetType("Ire.TestClock")==null,"Timing probe in release");
  Assert(ext.GetType("Ire.CampaignWin")==null,"Campaign skip component present");
  Assert(Calls(Method(game,"WebController","SuccessQuest",3)).Count(c=>c.Contains("Gauntlet::ResultFlags("))==1,"Missing Challenge result");
  foreach(var site in new[]{new[]{"NormalQuestMgr","OnSuccessNormalQuest"},new[]{"PlayerHUD","OpenMenu"}}) {
   int argc=site[0]=="PlayerHUD"?0:1;
   Assert(Calls(Method(game,site[0],site[1],argc)).SequenceEqual(Calls(Method(orig,site[0],site[1],argc))),
          "Changed campaign hook "+site[1]);
  }
  Console.WriteLine("Checked "+scanned+" methods. Native HP, finishers, pause, campaign progression, title and tutorials preserved. Challenge results present.");
 }
}
