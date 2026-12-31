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
  var endgame=ModuleDefinition.ReadModule("/out/IreExpansion.dll");
  Assert(Calls(Method(game,"CrackSuccess","StartReward",0)).Count(x=>x.Contains("RiftRepeat::Results("))==1,
     "Arm one countdown after a live Rift victory");
  foreach(var type in new[]{"TimeCrackMgr","GuildRaidMgr"}){
     var exit=Calls(Method(game,type,"ExitQuest",1));
     int cleanup=Array.FindIndex(exit,x=>x.Contains("GameMgr::ExitQuest("));
     int load=Array.FindIndex(exit,x=>x.Contains("RiftRepeat::TryLoad("));
     int camp=Array.FindIndex(exit,x=>x.Contains("SceneMgr::LoadScene("));
     Assert(cleanup>=0 && load==cleanup+1 && camp>load, "Rift repeat after cleanup and before camp in "+type);
  }
  Assert(Calls(Method(endgame,"RiftRepeat","TryLoad",1)).Any(x=>x.Contains("GameMgr::set_QuestData(")) &&
         Calls(Method(endgame,"RiftRepeat","TryLoad",1)).Any(x=>x.Contains("SceneMgr::LoadScene(")),
         "Rift repeat must start a new combat scene");
  Assert(Calls(Method(endgame,"EchoReplay","Item",1)).Count(x=>x.Contains("Util::GetItemGradeString("))==2,"Echo gear and shard grades");
  var rates=Method(endgame,"EchoReplay","Battle",0).Body.Instructions.Where(i=>i.OpCode==OpCodes.Ldstr).Select(i=>(string)i.Operand).ToArray();
  Assert(rates.Contains("100%") && rates.Contains("85%"),"Missing Echo material rate");
  var capHits=Calls(Method(game,"Affect_Damage","CalculateDamage",0));
  Assert(capHits.Count(x=>x.Contains("Endgame::AttackLevel("))==12 &&
    capHits.Count(x=>x.Contains("Endgame::Physical("))==1 &&
    capHits.Any(x=>x.Contains("SoloWorkshop::Elements(")), "Level 150 damage hooks");
  Assert(Calls(Method(game,"Util","GetDungeonGrade",0)).Any(x=>x.Contains("Endgame::Grade(")) &&
    Calls(Method(game,"Util","GetPlayerLevelRevise",1)).Any(x=>x.Contains("Endgame::RewardLevel(")), "Level 150 grade hooks");
  var capElements=Calls(Method(ModuleDefinition.ReadModule("/out/IreExpansion.dll"),"SoloWorkshop","Elements",2));
  Assert(capElements.Any(x=>x.Contains("Endgame::Growth(")) && capElements.Any(x=>x.Contains("Endgame::AttackLevel(")), "Element scaling");
  foreach(string spec in new[]{"SetSummonData Summon","SetProgressData Progress","SetRankGroupData Ranks","SetResultData Result"}){
     var bits=spec.Split(' ');
     Assert(Calls(Method(game,"GuildRaidTabControl",bits[0])).Any(x=>x.Contains("GuildMot::"+bits[1]+"(")),spec);
  }
  Assert(!Calls(Method(endgame,"GuildSupplies","Bind",1)).Any(x=>x.Contains("Player::set_EXP(")),
    "Guild supplies must preserve XP");
  Assert(Calls(Method(game,"GuildInfoTabControl","LevelReward",0)).SequenceEqual(
     new[]{"System.Void Ire.GuildSupplies::Open(Ire.GuildInfoTabControl)"}) &&
     Calls(Method(game,"GuildInfoTabControl","Select",0)).Any(x=>x.Contains("GuildSupplies::Boost(")) &&
     Calls(Method(endgame,"Journey","Blocked",0)).Any(x=>x.Contains("GuildSupplies::Blocked(")),
     "Guild Supply popup and modal input");
  Assert(!Calls(Method(game,"CampMgr","Start",0)).Any(x=>x.Contains("get_IsViewCafe")),"Automatic Forum on login");
  Assert(Calls(Method(game,"CampMgr","ViewCommunity",0)).Any(x=>x.Contains("Community::ViewSection(")) &&
     Calls(Method(game,"Community","ViewSection",0)).Any(x=>x.Contains("CampMgr::FadeIn(")) &&
     Calls(Method(game,"Community","ViewSection",0)).Any(x=>x.Contains("GameCore::ShowNaverCafeHome(")) &&
     Calls(Method(game,"GameCore","ShowNaverCafeHome",0)).SequenceEqual(
       new[]{"System.Void Ire.LocalServices::Events()"}),"Forum must open Events and restore camp");
  Assert(Calls(Method(game,"CampMgr","ViewGuide",0)).Any(x=>x.Contains("LocalServices::Guide(")),"Missing guide");
  foreach(var spec in new[]{"CampMgr Start 0 Camp","GateOfEcoTaskViewer GetReward 0 Offer",
        "QuestGuide Init 1 Stage","DungeonGuide Init 2 DungeonStage","WorldBossSection Init 0 Statue",
        "CrackSection ViewCrackInfo 1 Rift","CrackSection RefreshCrackInfo 1 Rift"}){
     var bits=spec.Split(' ');
     var hook=Method(game,bits[0],bits[1],int.Parse(bits[2]));
     Assert(Calls(hook).Any(x=>x.Contains("EchoReplay::"+bits[3]+"(")),spec);
  }
  Assert(Calls(Method(game,"GateOfEcoTaskViewer","GetReward",0)).Count(x=>x.Contains("EchoReplay::RechargePrice("))==2,
         "Both native Echo price branches must use the shared quote");
  Assert(Calls(Method(game,"GateOfEcoTaskViewer","GetReward",0)).Any(x=>x.Contains("EndExpedition(")),
         "Original Echo autoplay missing");
  Console.WriteLine("Verified Echo choice, six camp/guide hooks and native autoplay.");
  foreach(string type in new[]{"QuestGuide","DungeonGuide","WorldBossSection","CrackSection","CrackReward"}) {
     var calls=game.GetType("Ire."+type).Methods.Where(m=>m.HasBody).SelectMany(m=>Calls(m)).ToList();
     foreach(string name in new[]{"ClearXP","ClearGold"})
        Assert(calls.Count(x=>x.Contains("ForgePreview::"+name+"("))==1, type+" "+name);
     if(type=="CrackReward")foreach(string name in new[]{"RiftXP","RiftGold"})
        Assert(calls.Count(x=>x.Contains("ForgePreview::"+name+"("))==1, type+" "+name);
  }
  foreach(string name in new[]{"BridgeXP","BridgeGold"})
    Assert(Calls(Method(game,"DespairGuide","Init",3)).Count(x=>x.Contains("ForgePreview::"+name+"("))==1, name);
  Assert(Calls(Method(game,"WebController","SuccessDungeon",3)).Count(c=>c.Contains("DungeonLoot::Receipt"))==1 &&
         Calls(Method(game,"WebController","SuccessCrack",3)).Count(c=>c.Contains("DungeonLoot::RiftReceipt"))==1 &&
         Calls(Method(game,"WebController","SuccessQuest",3)).Count(c=>c.Contains("DungeonLoot::CampaignReceipt"))==1 &&
         Calls(Method(game,"QuestRecorder","PickupDropItems",1)).First().Contains("DungeonLoot::Record") &&
         Calls(Method(game,"QuestRecorder","Clear",0)).First().Contains("DungeonLoot::Clear"),
         "Separate campaign weapons and dungeon break pickups on successful clears");
  Assert(Calls(Method(game,"CollectBooksMgr","InitItemInfoGrouping",0)).Count(c=>c.Contains("BookView::Browse"))==1,
         "Codex arrows must use the playable variants of the selected family");
  Assert(Calls(Method(game,"comCollectList","Init",2)).Any(c=>c.Contains("BookView::Variants")),
         "Codex previews must match the reward calculation");
  var submit=Method(game,"ChatUI","OnSubmitText",2);
  var chatOps=submit.Body.Instructions;
  Assert(Calls(submit).First().Contains("LocalServices::SubmitLocal") &&
         chatOps[0].OpCode==OpCodes.Ldarg_0 && chatOps[1].OpCode==OpCodes.Ldarg_2 &&
         chatOps[3].OpCode==OpCodes.Brfalse && chatOps[3].Operand==chatOps[5] && chatOps[4].OpCode==OpCodes.Ret,
         "Local input must be consumed before any chat processing");
  var gate=Method(game,"ChatUI","ToggleChat",0).Body.Instructions.Single(i =>
      i.Operand is MethodReference && ((MethodReference)i.Operand).Name=="get_Level");
  Assert(gate.Next.OpCode==OpCodes.Ldc_I4_0, "Offline input must work before level 20");
  var ext=ModuleDefinition.ReadModule("/out/IreExpansion.dll");
  Assert(Calls(Method(ext,"Journey","OpenEvents",0)).Any(x=>x.Contains("Festival::Refresh(")),
         "Events must refresh when opened");
  Assert(ext.GetType("Ire.EchoReplay").NestedTypes.Where(t=>t.Name.StartsWith("<Submit>"))
       .SelectMany(t=>t.Methods).Where(m=>m.Name=="MoveNext").Any(m=>Calls(m).Any(x=>x.Contains("Festival::Refresh("))),
         "Echo Replay must refresh the event banner after boss wins");
  // Keep the three high-level Rift actors on their original attack trees.
  // Only the attacker's own level in BM_Determine may be substituted.
  var brain=game.GetType("BehaviorDesigner.Runtime.Tasks.BM_Determine").Methods.Single(m=>m.Name=="CanExecute");
  var decision=brain.Body.Instructions.Single(i=>i.Operand is MethodReference &&
         ((MethodReference)i.Operand).FullName=="System.Int32 Ire.LastCampaign::DecisionLevel(Ire.MoveController)");
  Assert(decision.OpCode==OpCodes.Call && decision.Previous.OpCode==OpCodes.Ldfld &&
         ((FieldReference)decision.Previous.Operand).Name=="aiController","Wrong attack decision owner");
  var levelChecks=Method(ext,"LastCampaign","DecisionLevel",1).Body.Instructions;
  foreach(int value in new[]{175305,183505,183507,80})
    Assert(levelChecks.Any(i=>(i.OpCode==OpCodes.Ldc_I4||i.OpCode==OpCodes.Ldc_I4_S) &&
           Convert.ToInt32(i.Operand)==value),"Drowned Three decision boundary "+value);
  Assert(ext.GetType("Ire.DrownedPack")==null && ext.GetType("Ire.Watch83")==null,
         "The release must use the native tree without forced commands or QA controls");
  Console.WriteLine("Verified the Drowned Three attack decision hook and release isolation.");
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
  // Verify the whole path. Checking the damage multiplier alone misses a
  // client that never snapshots the outfit or never forwards perfect rolls.
  Assert(ext.GetType("Ire.DespairSlot")==null,"Retired Bridge slot reintroduced");
  foreach(var route in new[]{
    new[]{"GameMgr","Start","Journey::StartRun"},
    new[]{"PlayerController","OnDamage","CombatView::Evaded"},
    new[]{"Affect_Damage","Act","ForgottenEffects::Resolve"}})
   Assert(Calls(Method(game,route[0],route[1])).Count(x=>x.Contains(route[2]+"("))==1,"Missing or repeated "+route[2]);
  foreach(var route in new[]{
    new[]{"Journey","StartRun","Attire::Begin"},new[]{"Journey","Update","Attire::Advance"},
    new[]{"Attire","Begin","InventoryMgr::GetEquippedItems"},new[]{"Attire","Begin","CombatView::Enter"},
    new[]{"ForgottenEffects","Resolve","Attire::Resolve"},new[]{"CombatView","Evaded","Attire::Observe"},
    new[]{"CombatView","Evaded","CombatView::Dodge"},new[]{"CombatView","Dodge","Attire::Dodge"},
    new[]{"CombatView","Dodge","Evasion::GearContact"}})
   Assert(Calls(Method(ext,route[0],route[1])).Count(x=>x.Contains(route[2]+"("))==1,"Missing or repeated "+route[2]);
  // A real evasion awards Devastate through the original Status routine.
  // Native hits already go there through PlayerController.OnDamage.
  var status=Method(game,"Status","OnDamage",2);
  var statusOps=status.Body.Instructions;
  var evading=statusOps.Single(i=>i.Operand is MethodReference &&
      ((MethodReference)i.Operand).FullName=="System.Boolean Ire.CharacterAnimation::IsEvading()");
  var increase=statusOps.First(i=>i.Offset>evading.Offset && i.Operand is MethodReference &&
      ((MethodReference)i.Operand).Name=="AddSuperComboGauge");
  Assert(Calls(status).SequenceEqual(Calls(Method(orig,"Status","OnDamage",2))) &&
      increase.Previous.OpCode==OpCodes.Ldc_I4_1 && increase.Previous.Previous.OpCode==OpCodes.Ldc_R4 &&
      (float)increase.Previous.Previous.Operand==20f,"Native 20-point dodge bonus or feedback changed");
  foreach(var pair in new[]{new[]{"BossArt","Impact"},new[]{"BossArt","FloorHit"},
                            new[]{"BossDance","Resolve"},new[]{"TrialArena","Harm"}}){
    var calls=Calls(Method(ext,pair[0],pair[1]));
    int inv=Array.FindIndex(calls,x=>x.Contains("HP::get_IsInvincible("));
    int dodge=Array.FindIndex(calls,x=>x.Contains("CombatView::ScriptedDodge("));
    Assert(inv>=0 && dodge>inv && calls.Count(x=>x.Contains("CombatView::ScriptedDodge("))==1 &&
       calls.Skip(dodge).Any(x=>x.Contains("::AddAffect(")),"Missing dodge or damage path in "+pair[0]+"."+pair[1]);
  }
  var avoided=Calls(Method(ext,"CombatView","ScriptedDodge",3));
  foreach(string route in new[]{"HP::get_IsInvincible(","CharacterAnimation::IsEvading(","Evasion::DevastateContact(","Status::OnDamage("})
      Assert(avoided.Count(x=>x.Contains(route))==1,"Missing scripted dodge check "+route);
  Assert(!avoided.Any(x=>x.Contains("HP::OnDamage(")||x.Contains("::AddAffect(")) &&
      !Calls(Method(ext,"CombatView","Evaded",2)).Any(x=>x.Contains("Status::OnDamage(")||x.Contains("::ScriptedDodge(")),
      "Scripted dodge must not reapply damage or duplicate a native evade");
  Console.WriteLine("Verified native Devastate award and all four scripted contact paths.");
  var parry=Method(game,"PlayerController","OnSuccessParry",1);
  Assert(Method(ext,"Attire","Parry",2).IsPublic &&
         parry.Body.Instructions.Where(i=>i.OpCode==OpCodes.Ret).All(i=>
            i.Previous.OpCode==OpCodes.Call && ((MethodReference)i.Previous.Operand).FullName==
             "System.Boolean Ire.Attire::Parry(System.Boolean,Ire.PlayerController)"),"Lost parry result");
  Assert(bonus.Count(x=>x.Contains("Attire::Buildup("))==1 &&
         Array.FindIndex(bonus,x=>x.Contains("SoloWorkshop::Statuses("))<Array.FindIndex(bonus,x=>x.Contains("Attire::Buildup(")),
         "Apply critical buildup once after both status channels are ready");
  Assert(Calls(Method(game,"CampMgr","Start",0)).Any(n=>n.Contains("Journey::Camp(")),"no journal");
  Assert(Calls(Method(game,"MonsterController","OnDie")).Count(x=>x.Contains("Ire.Attire::Fallen("))==1,
         "Expected exactly one kill observer");
  foreach(var route in new[]{new[]{"Attire","Fallen","TrialArena::Death"},new[]{"Gauntlet","StartFight","TrialArena::Setup"},
      new[]{"Gauntlet","Scale","TrialArena::Scale"},new[]{"ForgottenEffects","RecordDamage","TrialArena::Impact"}})
    Assert(Calls(Method(ext,route[0],route[1])).Count(x=>x.Contains(route[2]+"("))==1,"Missing "+route[2]);
  // Presentation gates may choose the existing decay branch or retire
  // scenery. The original callbacks, kill credit and drops must stay intact.
  foreach(var pair in new[]{new[]{"MoveController","OnDie"},new[]{"MonsterController","OnDie"},
      new[]{"BreakableController","BreakAll"},new[]{"BreakableController","OnDie"},
      new[]{"BombController","Explode"},new[]{"MonsterBaseSpawner","OnSpawnedDie"},
      new[]{"MonsterBaseSpawner","OnSpawnedEnd"}}){
    Assert(Calls(Method(orig,pair[0],pair[1])).SequenceEqual(
        Calls(Method(game,pair[0],pair[1])).Where(x=>!x.Contains("Ire.CombatStartup::")&&!(pair[0]=="MonsterController"&&x.Contains("Ire.Attire::Fallen(")))),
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
  Func<MethodDefinition,OpCode[]> countdown=m=>m.Body.Instructions.Where(i=>i.OpCode==OpCodes.Stfld &&
       ((FieldReference)i.Operand).FullName=="System.Int32 Ire.GameMgr::wait_endtime")
       .Select(i=>i.Previous.OpCode).ToArray();
  Assert(countdown(Method(game,"GameMgr",".ctor",0)).SequenceEqual(new[]{OpCodes.Ldc_I4_1}) &&
         countdown(Method(game,"PrologueMgr","EndPrologue")).Single()==OpCodes.Ldc_I4_0 &&
         countdown(Method(game,"EndingMgr","EndEndingQuest")).Single()==OpCodes.Ldc_I4_0,"Victory countdown or story override");
  foreach(var mgr in new[]{"BloodMemoryMgr","DungeonMgr","GuildRaidMgr","WorldBossMgr","TimeCrackMgr","NormalQuestMgr"}){
   var win=game.GetType("Ire."+mgr).NestedTypes.Single(t=>t.Name.StartsWith("<SuccessQuest>")).Methods.Single(m=>m.Name=="MoveNext");
   var expected=mgr=="DungeonMgr" ? new[]{OpCodes.Ldc_I4_3,OpCodes.Sub,OpCodes.Ldc_I4_1,OpCodes.Sub} : new[]{OpCodes.Sub};
   Assert(countdown(win).SequenceEqual(expected),mgr+" final wait");
   // The existing Mot adapter also handles regular guild victories.
   var originalWin=Calls(orig.GetType(win.DeclaringType.FullName).Methods.Single(m=>m.Name=="MoveNext"));
   if(mgr=="GuildRaidMgr") originalWin=originalWin.Select(c=>c.Replace(
       "Ire.WebController::FinishRaid(","Ire.MotRift::Victory(Ire.WebController,")).ToArray();
   Assert(Calls(win).SequenceEqual(originalWin),
       "Victory or pickup callbacks changed "+mgr);
  }
  var tick=Method(game,"DropItem","Update",0);
  var close=tick.Body.Instructions.Where(i=>i.Operand is MethodReference &&
       ((MethodReference)i.Operand).FullName.Contains("Ire.ResultTiming::Closing(")).ToArray();
  var pickup=tick.Body.Instructions.Single(i=>i.Operand is MethodReference &&
       ((MethodReference)i.Operand).FullName.Contains("Ire.DropItem::PickUp("));
  Assert(close.Length==3 && close.All(i=>i.Next.OpCode==OpCodes.Brtrue) &&
        ((FieldReference)((Instruction)close[0].Next.Operand).Next.Operand).Name=="localPlayer" &&
        close[1].Previous.Previous.Previous.OpCode==OpCodes.Bge_Un &&
        ((Instruction[])tick.Body.Instructions.Single(i=>i.OpCode==OpCodes.Switch).Operand)[1]==close[2].Previous.Previous &&
        close.Skip(1).All(i=>i.Next.Operand==pickup.Previous) &&
        Calls(tick).Where(c=>!c.Contains("Ire.ResultTiming::Closing(")).SequenceEqual(Calls(Method(orig,"DropItem","Update",0))) &&
        Calls(Method(game,"DropItem","PickUp")).SequenceEqual(Calls(Method(orig,"DropItem","PickUp"))),
        "WaitEnd must keep the distance test and native pickup callbacks");
  Console.WriteLine("Verified six countdowns, immediate story endings, dungeon room transfer and both pickup states.");
  var finishTypes=new[]{"Crack","WorldBoss","Dungeon","Quest","Despair","BloodMemory","Plunder","Salvation"}
    .SelectMany(t=>new[]{t+"Success",t+"Fail"}).Concat(new[]{"GuildRaidEnd"}).ToArray();
  int revealLoops=0;
  foreach(var name in finishTypes){
   var fade=Method(game,name,"FadeIn",0);
   var calls=Calls(fade);
   int prepare=Array.FindIndex(calls,c=>c.Contains("Ire.ResultTiming::Prepare("));
   Assert(prepare>0 && calls[0].Contains("Ire.Popup::UseResultFade(") &&
       Array.FindIndex(calls,c=>c.Contains("dfTweenGroup::Play("))>prepare &&
       calls.Count(c=>c.Contains("Ire.ResultTiming::EndBurst("))==1,"Result presentation order "+name);
   var loop=fade.DeclaringType.NestedTypes.SingleOrDefault(t=>t.Name.StartsWith("<ViewReward>"));
   if(loop==null) continue;
   var show=loop.Methods.Single(m=>m.Name=="MoveNext");
   var original=Method(orig,name,"FadeIn",0).DeclaringType.NestedTypes.Single(t=>t.Name.StartsWith("<ViewReward>"))
                  .Methods.Single(m=>m.Name=="MoveNext");
   var kept=Calls(original).Where(c=>!c.Contains("UnityEngine.WaitForSeconds::.ctor(")).ToArray();
   Assert(Calls(show).SequenceEqual(kept) && kept.Length==Calls(original).Length-1 &&
       kept.Any(c=>c.Contains("::SendMessage(")) && kept.Any(c=>c.Contains("::set_IsInteractive(")),
       "Lost reward list or interaction "+name);
   Assert(show.Body.Instructions.Any(i=>i.OpCode==OpCodes.Blt && i.Next.OpCode==OpCodes.Ldstr &&
          (string)i.Next.Operand=="Particle/UI/UI_Mission_Reward_01"),"Unexpected per-item delay "+name);
   revealLoops++;
  }
  Assert(revealLoops==6,"Reward list coverage");
  Console.WriteLine("Verified 17 result controllers and all 6 reward lists. Card callbacks and input restoration preserved.");
  Console.WriteLine("Checked "+scanned+" methods. Native HP, finishers, pause, campaign progression, title and tutorials preserved. Challenge results present.");
 }
}
