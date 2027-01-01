using System;
using System.IO;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;

// Build the local edition from an unmodified Assembly-CSharp on every invocation.
class Patch
{
    static ModuleDefinition app, extension;
    static MethodDefinition Method(string type,string name,int args=-1)
    {
        return app.GetType("Ire."+type).Methods.Single(m=>m.Name==name&&(args<0||m.Parameters.Count==args));
    }
    static MethodReference Link(string name)
    {
        string[] parts=name.Split('.');
        var fn=extension.GetType("Ire."+parts[0]).Methods.Single(m=>m.Name==parts[1]&&m.IsStatic);
        return app.ImportReference(fn);
    }
    static void At(ILProcessor il, Instruction at, params Instruction[] code)
    {
        foreach(var x in code)il.InsertBefore(at,x);
    }
    static void Attach(MethodDefinition m,string name,bool after)
    {
        var il=m.Body.GetILProcessor();
        if(!after){
            At(il,m.Body.Instructions.First(),il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Call,Link(name)));
        }else{
            // Retain every existing branch destination and exception boundary.
            foreach(var ret in m.Body.Instructions.Where(i=>i.OpCode==OpCodes.Ret).ToArray()){
                ret.OpCode=OpCodes.Ldarg_0;
                var call=il.Create(OpCodes.Call,Link(name));
                il.InsertAfter(ret,call);
                il.InsertAfter(call,il.Create(OpCodes.Ret));
            }
        }
    }
    static void Arg(MethodDefinition m,string name,int argument,bool passThis)
    {
        var il=m.Body.GetILProcessor();
        var at=m.Body.Instructions.First();
        var param=m.Parameters[argument];
        if(passThis) il.InsertBefore(at,il.Create(OpCodes.Ldarg_0));
        At(il,at,il.Create(OpCodes.Ldarg,param),il.Create(OpCodes.Call,Link(name)),il.Create(OpCodes.Starg,param));
    }
    // A borrowed controller still receives animation events after its mesh has
    // been hidden. Gate at the actual receivers, before any pool or sound call.
    static void SkipHost(string type,string name,string gate,int args=-1,string owner=null)
    {
        MethodDefinition m=Method(type,name,args);
        if(m.IsStatic || m.ReturnType.IsValueType && m.ReturnType.FullName!="System.Void")
            throw new Exception("Unexpected host event signature: "+m.FullName);
        var il=m.Body.GetILProcessor();
        var at=m.Body.Instructions.First();
        il.InsertBefore(at,il.Create(OpCodes.Ldarg_0));
        if(owner!=null){
            var field=app.GetType("Ire."+owner).Fields.Single(x=>x.Name=="owner"&&x.FieldType.Name=="MoveController");
            il.InsertBefore(at,il.Create(OpCodes.Ldfld,field));
        }
        if(gate=="BlocksCommand")il.InsertBefore(at,il.Create(OpCodes.Ldarg,m.Parameters[1]));
        At(il,at,il.Create(OpCodes.Call,Link("BossArt."+gate)),il.Create(OpCodes.Brfalse,at));
        if(m.ReturnType.FullName!="System.Void")il.InsertBefore(at,il.Create(OpCodes.Ldnull));
        il.InsertBefore(at,il.Create(OpCodes.Ret));
    }
    // Only accepted, nonlethal damage reaches Status in either override.
    // Preserve the original argument order, appending the actual host so the
    // replacement can pass native monsters straight through.
    static void PostureHooks(string type)
    {
        var m=Method(type,"OnDamage",1);
        var il=m.Body.GetILProcessor();
        foreach (string name in new[]{"OnDamage","GetHitStep"}) {
            var call=m.Body.Instructions.Single(i=>i.Operand is MethodReference &&
              ((MethodReference)i.Operand).Name==name &&
              ((MethodReference)i.Operand).DeclaringType.FullName=="Ire.Status");
            var hook=Link(name=="OnDamage"?"BossArt.DamageStatus":"BossArt.BreakStep");
            var native=(MethodReference)call.Operand;
            if(!native.HasThis || native.Parameters.Count+2!=hook.Parameters.Count ||
               hook.ReturnType.FullName!=native.ReturnType.FullName)
                throw new Exception("Unexpected posture hook "+m.FullName);
            il.InsertBefore(call,il.Create(OpCodes.Ldarg_0));
            call.OpCode=OpCodes.Call;
            call.Operand=hook;
        }
    }
    static void ForgottenRelics(MethodDefinition health,MethodDefinition damage)
    {
        var call=damage.Body.Instructions.Single(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).FullName=="System.Void Ire.MoveController::OnDamage(Ire.Affect_Damage)");
        var values=damage.DeclaringType.Fields;
        var physical=values.Single(f=>f.Name=="physicalDamage");
        var stability=values.Single(f=>f.Name=="stabilityDamage");
        var il=damage.Body.GetILProcessor();
        At(il,call,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldflda,physical),
            il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldflda,stability));
        call.OpCode=OpCodes.Call;
        call.Operand=Link("ForgottenEffects.Resolve");

        var hp=health.DeclaringType.Fields.Single(f=>f.Name=="health");
        var damageStore=health.Body.Instructions.Single(i=>i.OpCode==OpCodes.Stfld &&
            i.Operand==hp && i.Previous.OpCode==OpCodes.Sub);
        var before=new VariableDefinition(app.TypeSystem.Single);
        health.Body.Variables.Add(before);
        il=health.Body.GetILProcessor();
        At(il,health.Body.Instructions.First(),il.Create(OpCodes.Ldarg_0),
            il.Create(OpCodes.Ldfld,hp),il.Create(OpCodes.Stloc,before));
        At(il,damageStore.Next,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldarg_1),
            il.Create(OpCodes.Ldarg_2),il.Create(OpCodes.Ldloc,before),
            il.Create(OpCodes.Call,Link("ForgottenEffects.RecordDamage")));

        // DotAction also runs Act on its terminal tick, which has no attack.
        // Start/Destroy bracket the real action and all of its contact windows.
        var start=Method("ActionBase","StartAct",0);
        var creator=start.DeclaringType.Fields.Single(f=>f.Name=="creator");
        var action=start.DeclaringType.Fields.Single(f=>f.Name=="actionData");
        il=start.Body.GetILProcessor();
        At(il,start.Body.Instructions.First(),il.Create(OpCodes.Ldarg_0),
            il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldfld,creator),
            il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldfld,action),
            il.Create(OpCodes.Call,Link("ForgottenEffects.StartAction")));
        Attach(Method("ActionBase","Destroy",0),"ForgottenEffects.FinishAction",false);

        var apply=Method("ActionBase","ApplyAffect",1);
        il=apply.Body.GetILProcessor();
        var add=apply.Body.Instructions.Single(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).FullName=="System.Void Ire.MoveController::AddAffect(Ire.Affect)");
        il.InsertBefore(add,il.Create(OpCodes.Ldarg_0));
        add.OpCode=OpCodes.Call;
        add.Operand=Link("ForgottenEffects.ApplyAction");
    }
    static void Ballista()
    {
        var fire=Method("ShootableController","Fire",0);
        var f=fire.Body.Instructions;
        var create=f.Single(i=>i.Operand is MethodReference && ((MethodReference)i.Operand).Name=="CreateAction");
        var lockOn=app.GetType("Ire.MoveController").Fields.Single(x=>x.Name=="targetController");
        if(f[0].OpCode!=OpCodes.Ldarg_0 || f[1].OpCode!=OpCodes.Ldnull ||
           f[2].OpCode!=OpCodes.Stfld || f[2].Operand!=lockOn || create.Next.OpCode!=OpCodes.Stloc_0)
            throw new Exception("Review ShootableController.Fire");
        var il=fire.Body.GetILProcessor();
        // Only a boss ballista delays the clear until the projectile has its heading.
        At(il,f[0],il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Call,Link("Siege.Hold")),
           il.Create(OpCodes.Brtrue,f[3]));
        At(il,create.Next.Next,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldnull),il.Create(OpCodes.Stfld,lockOn));
        var shot=Method("ShotAction","Init",3);
        var position=shot.Body.Instructions.Single(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).FullName=="System.Void UnityEngine.Transform::set_position(UnityEngine.Vector3)");
        il=shot.Body.GetILProcessor();
        At(il,position.Next,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldarg_1),
           il.Create(OpCodes.Ldarg_2),il.Create(OpCodes.Call,Link("Siege.Aim")));
    }
    static void CombatEffects()
    {
        var death=Method("MoveController","OnDie",1);
        var gates=death.Body.Instructions.Where(i=>i.OpCode==OpCodes.Call &&
             ((MethodReference)i.Operand).FullName=="System.Boolean Ire.GameCore::get_UseGore()").ToArray();
        if(gates.Length!=3)throw new Exception("Review monster fragment branches");
        var il=death.Body.GetILProcessor();
        foreach(var gate in gates){
            var actor=il.Create(OpCodes.Ldarg_0);
            il.InsertAfter(gate,actor);
            il.InsertAfter(actor,il.Create(OpCodes.Call,Link("CombatStartup.Fragments")));
        }

        var props=Method("BreakableController","BreakAll",0);
        var planes=props.Body.Instructions.Single(i=>i.OpCode==OpCodes.Newarr &&
            ((TypeReference)i.Operand).FullName=="UnityEngine.Plane").Previous;
        var split=props.Body.Instructions.Single(i=>i.Operand is MethodReference&&
            ((MethodReference)i.Operand).Name=="Split");
        if(planes.OpCode!=OpCodes.Ldc_I4_3||split.Next.OpCode!=OpCodes.Ldarg_0)
            throw new Exception("Review scenery break ordering");
        // Keep the destination of the legacy rigidbody-null branch.
        var cached=app.GetType("Ire.MoveController").Fields.Single(f=>f.Name=="cachedCollider");
        il=props.Body.GetILProcessor();
        planes.OpCode=OpCodes.Ldarg_0;
        At(il,planes.Next,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldfld,cached),
           il.Create(OpCodes.Call,Link("CombatStartup.RetireProp")),il.Create(OpCodes.Brtrue,split.Next),
           il.Create(OpCodes.Ldc_I4_3));
    }
    static void ShortBodyWindows()
    {
        // A fresh component is created for each body window. Track the first
        // simulation tick on that instance, independent of rendered frames.
        var action=app.GetType("Ire.ActionBase");
        var body=app.GetType("Ire.BodyAction");
        var onHit=Method("ActionBase","OnHit",1);
        if(body.Methods.Any(m=>m.Name=="FixedUpdate"||m.Name=="OnHit") || !onHit.IsFamily)
            throw new Exception("Review body contact callbacks");
        var tick=new FieldDefinition("irePhysicsTick",FieldAttributes.Private|FieldAttributes.NotSerialized,app.TypeSystem.Boolean);
        var closed=new FieldDefinition("ireWindowEnded",FieldAttributes.Assembly|FieldAttributes.NotSerialized,app.TypeSystem.Boolean);
        body.Fields.Add(tick);
        action.Fields.Add(closed);
        var fixedUpdate=new MethodDefinition("FixedUpdate",MethodAttributes.Private|MethodAttributes.HideBySig,app.TypeSystem.Void);
        body.Methods.Add(fixedUpdate);
        var il=fixedUpdate.Body.GetILProcessor();
        il.Emit(OpCodes.Ldarg_0);il.Emit(OpCodes.Ldc_I4_1);il.Emit(OpCodes.Stfld,tick);il.Emit(OpCodes.Ret);

        // Only explicit animation end events qualify. Interruptions call
        // ClearAniActions/Destroy directly and must never grant an extra hit.
        var end=Method("MoveController","EndBodyAction",1);
        var release=Method("ActionBase","Destroy",0);
        var call=end.Body.Instructions.Single(i=>i.OpCode==OpCodes.Callvirt && i.Operand==release);
        il=end.Body.GetILProcessor();
        At(il,call,il.Create(OpCodes.Dup),il.Create(OpCodes.Ldc_I4_1),il.Create(OpCodes.Stfld,closed));

        // Run after removing the action from the actor (so a hit reaction
        // cannot cancel it twice), before StopAct discards the victim list.
        var destroy=Method("BodyAction","Destroy",0);
        var stop=destroy.Body.Instructions.Single(i=>i.OpCode==OpCodes.Call && i.Operand==release).Previous;
        if(stop.OpCode!=OpCodes.Ldarg_0 || ((MethodReference)stop.Previous.Operand).Name!="RemoveAniAction")
            throw new Exception("Review BodyAction.Destroy ordering");
        var sample=Link("BodyWindow.Sample");
        var callback=new MethodReference(".ctor",app.TypeSystem.Void,sample.Parameters[4].ParameterType){HasThis=true};
        callback.Parameters.Add(new ParameterDefinition(app.TypeSystem.Object));
        callback.Parameters.Add(new ParameterDefinition(app.TypeSystem.IntPtr));
        il=destroy.Body.GetILProcessor();
        At(il,stop,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldfld,tick),il.Create(OpCodes.Brtrue,stop),
            il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldfld,closed),il.Create(OpCodes.Brfalse,stop),
            il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldc_I4_0),il.Create(OpCodes.Stfld,closed));
        foreach(string field in new[]{"creator","actionData","cachedCollider","target_Layers"})
            At(il,stop,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldfld,action.Fields.Single(f=>f.Name==field)));
        At(il,stop,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldftn,onHit),
            il.Create(OpCodes.Newobj,callback),il.Create(OpCodes.Call,sample));
    }

    static void CampaignDecisions()
    {
        var check=app.GetType("BehaviorDesigner.Runtime.Tasks.BM_Determine").Methods.Single(x=>x.Name=="CanExecute");
        var actorLevel=check.Body.Instructions.Single(i=>i.OpCode==OpCodes.Callvirt &&
            ((MethodReference)i.Operand).FullName=="System.Int32 Ire.MoveController::get_Level()" &&
            i.Previous.OpCode==OpCodes.Ldfld && ((FieldReference)i.Previous.Operand).Name=="aiController");
        actorLevel.OpCode=OpCodes.Call;
        actorLevel.Operand=Link("LastCampaign.DecisionLevel");
        var cache=app.GetTypes().Where(t=>t.FullName.StartsWith("Ire.CampMgr/")||t.FullName=="Ire.CampMgr")
            .SelectMany(t=>t.Methods).Where(m=>m.HasBody).SelectMany(m=>m.Body.Instructions)
            .Single(i=>i.Operand is MethodReference && ((MethodReference)i.Operand).Name=="ExistUserData"
                && i.Previous.OpCode==OpCodes.Ldstr && (string)i.Previous.Operand=="?tag=CLEARQUEST");
        cache.Operand=Link("LastCampaign.HasCampaignCache");
        var gates=new[]{"CrackSection","CrackTabControl"}.SelectMany(n=>app.GetType("Ire."+n).Methods)
            .Where(m=>m.HasBody).SelectMany(m=>m.Body.Instructions).Where(i=>i.Operand is MethodReference &&
                ((MethodReference)i.Operand).FullName=="System.Boolean Ire.Util::IsClearedQuest(System.Int32,System.Int32)").ToArray();
        if(gates.Length!=5)throw new Exception("Unexpected Rift gate count");
        foreach(var gate in gates)gate.Operand=Link("LastCampaign.RiftGate");
    }

    static void EndgameLevels()
    {
        var grade=Method("Util","GetDungeonGrade",0);
        var il=grade.Body.GetILProcessor();
        var level=grade.Body.Instructions.Single(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).Name=="get_Level");
        while(level.Next!=null)il.Remove(level.Next);
        il.Emit(OpCodes.Call,Link("Endgame.Grade"));
        il.Emit(OpCodes.Ret);
        var revise=Method("Util","GetPlayerLevelRevise",1);
        il=revise.Body.GetILProcessor();
        level=revise.Body.Instructions.Single(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).Name=="get_Level");
        il.InsertAfter(level,il.Create(OpCodes.Call,Link("Endgame.RewardLevel")));
        var damage=Method("Affect_Damage","CalculateDamage",0);
        var levels=damage.Body.Instructions.Where(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).FullName=="System.Int32 Ire.MoveController::get_Level()").ToArray();
        if(levels.Length!=12) throw new Exception("Review native combat levels: "+levels.Length);
        foreach(var read in levels){
            read.OpCode=OpCodes.Call;
            read.Operand=Link("Endgame.AttackLevel");
        }
        var physical=damage.Body.Instructions.Single(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).Name=="GetAttackPower");
        physical.OpCode=OpCodes.Call;
        physical.Operand=Link("Endgame.Physical");
    }

    static void CampaignHits()
    {
        // Android 251 stores raw and resisted physical/elemental damage
        // in two pairs of locals. Bind to the stores, before Workshop swaps
        // GetElementPower, and refuse to guess if the formula changes.
        var calc=Method("Affect_Damage","CalculateDamage",0);
        var code=calc.Body.Instructions;
        var il=calc.Body.GetILProcessor();
        var target=app.GetType("Ire.Affect").Fields.Single(f=>f.Name=="target");
        var damage=calc.DeclaringType.Fields.Single(f=>f.Name=="physicalDamage");
        var floor=code.Single(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).FullName=="System.Single UnityEngine.Mathf::Floor(System.Single)");
        int[] slots={1,5,4,8};
        string[] powers={"GetAttackPower","GetElementPower"};
        var clamps=code.Where(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).FullName=="System.Single UnityEngine.Mathf::Clamp(System.Single,System.Single,System.Single)").ToArray();
        if(clamps.Length!=2 || floor.Previous.Operand!=damage || floor.Next.Operand!=damage)
            throw new Exception("Review campaign damage calculation");
        for(int n=0;n<4;n++){
            var store=n<2?code[code.IndexOf(code.Single(i=>i.Operand is MethodReference &&
                ((MethodReference)i.Operand).Name==powers[n]))+8]:code[code.IndexOf(clamps[n-2])+7];
            var local=calc.Body.Variables[slots[n]];
            if(local.VariableType.MetadataType!=MetadataType.Single || store.Previous.OpCode!=OpCodes.Mul ||
               !(n==0?store.OpCode==OpCodes.Stloc_1:store.OpCode==OpCodes.Stloc_S && store.Operand==local))
                throw new Exception("Review campaign power local "+slots[n]);
        }
        At(il,floor,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldfld,target),
            il.Create(OpCodes.Ldloc,calc.Body.Variables[1]),il.Create(OpCodes.Ldloc,calc.Body.Variables[5]),il.Create(OpCodes.Add),
            il.Create(OpCodes.Ldloc,calc.Body.Variables[4]),il.Create(OpCodes.Ldloc,calc.Body.Variables[8]),il.Create(OpCodes.Add));
        floor.Operand=Link("CampaignDamage.Scale");
        At(il,floor.Next,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldfld,target),
            il.Create(OpCodes.Call,Link("Siege.Damage")));
        Ballista();

        // Keep the protected damage field private to the existing game class.
        // Finalize it once, after equipment modifiers and untouchable checks,
        // so HP, the recorder and every later consumer see the same value.
        var finish=new MethodDefinition("FinalizeCampaignHit",MethodAttributes.Assembly|MethodAttributes.HideBySig,
            app.TypeSystem.Void);
        calc.DeclaringType.Methods.Add(finish);
        il=finish.Body.GetILProcessor();
        il.Emit(OpCodes.Ldarg_0);
        il.Emit(OpCodes.Ldarg_0); il.Emit(OpCodes.Ldfld,damage);
        il.Emit(OpCodes.Ldarg_0);
        il.Emit(OpCodes.Ldarg_0); il.Emit(OpCodes.Ldfld,target);
        il.Emit(OpCodes.Call,Link("CampaignDamage.Finish"));
        il.Emit(OpCodes.Ldarg_0);
        il.Emit(OpCodes.Ldarg_0); il.Emit(OpCodes.Ldfld,target);
        il.Emit(OpCodes.Call,Link("RiftPressure.Incoming"));
        il.Emit(OpCodes.Stfld,damage); il.Emit(OpCodes.Ret);
        var incoming=Method("PlayerController","OnDamage",1);
        var apply=incoming.Body.Instructions.Single(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).FullName=="System.Void Ire.HP::OnDamage(Ire.Affect_Damage,System.Boolean)");
        il=incoming.Body.GetILProcessor();
        At(il,apply,il.Create(OpCodes.Ldarg_1),il.Create(OpCodes.Call,finish));

        // Both target gauges and player HUDs format the same float. Change
        // only the string path, leaving the original damage and timing alone.
        foreach(var name in new[]{"MonsterGauge","BossGauge","ComradeGauge","PlunderGauge"})
            DamageLabel(Method(name,"UpdateGauge",2));
        foreach(var name in new[]{"QuestHUD","BloodMemoryHUD","CrackHUD","DeathmatchHUD",
                "DespairHUD","DungeonHUD","GuildRaidHUD","PlunderHUD","PrologueHUD",
                "SalvationHUD","WorldBossHUD"})
            DamageLabel(Method(name,"UpdateHP",3));
    }

    static void DamageLabel(MethodDefinition method)
    {
        var code=method.Body.Instructions;
        var format=code.Single(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).FullName=="System.Int32 UnityEngine.Mathf::FloorToInt(System.Single)" &&
            i.Previous.OpCode==OpCodes.Callvirt && ((MethodReference)i.Previous.Operand).Name=="GetPhysicalDamage");
        var store=format.Next;
        var text=code.Skip(code.IndexOf(store)+1).Take(9).Single(i=>i.OpCode==OpCodes.Call &&
            ((MethodReference)i.Operand).FullName=="System.String System.Int32::ToString()");
        var load=text.Previous;
        var slot=load.Operand as VariableDefinition;
        if(load.OpCode!=OpCodes.Ldloca_S || slot==null || slot.VariableType.MetadataType!=MetadataType.Int32 ||
           !(store.OpCode==OpCodes.Stloc_S ? store.Operand==slot :
             store.OpCode.Code>=Code.Stloc_0 && store.OpCode.Code<=Code.Stloc_3 &&
             (int)store.OpCode.Code-(int)Code.Stloc_0==slot.Index) ||
           text.Next.OpCode!=OpCodes.Callvirt || ((MethodReference)text.Next.Operand).Name!="set_Text")
            throw new Exception("Review damage label in "+method.FullName);
        var label=new VariableDefinition(app.TypeSystem.String);
        method.Body.Variables.Add(label);
        format.Operand=Link("CampaignDamage.Display");
        store.OpCode=OpCodes.Stloc; store.Operand=label;
        load.OpCode=OpCodes.Ldloc; load.Operand=label;
        text.OpCode=OpCodes.Nop; text.Operand=null;
    }
    static void Salvage()
    {
        Arg(Method("ComposeConfirm","SetComposeConfirm",1),"SalvagePreview.ComposeTarget",0,false);
        var compose=Method("ComposeConfirm","SetComposeData",0);
        var source=compose.Body.Instructions.Single(i=>i.OpCode==OpCodes.Callvirt &&
            ((MethodReference)i.Operand).Name=="GetOwnItemsByCategoryWithGrade");
        var target=compose.DeclaringType.Fields.Single(f=>f.Name=="target_item");
        var list=compose.Body.GetILProcessor();
        At(list,source.Next,list.Create(OpCodes.Ldarg_0),list.Create(OpCodes.Ldfld,target),
            list.Create(OpCodes.Call,Link("SalvagePreview.RecipeList")));
        var info = Method("InventoryItemInformation","SetInformation",1);
        var owned = info.Body.Instructions.Single(i=>i.OpCode==OpCodes.Callvirt &&
            ((MethodReference)i.Operand).Name=="GetOwnItemCount");
        owned.OpCode=OpCodes.Call;
        owned.Operand=Link("SalvagePreview.InventoryCount");
        var ui = info.Body.GetILProcessor();
        foreach (var ret in info.Body.Instructions.Where(i=>i.OpCode==OpCodes.Ret).ToArray()) {
            ret.OpCode=OpCodes.Ldarg_0;
            var slot=ui.Create(OpCodes.Ldarg_1);
            var show=ui.Create(OpCodes.Call,Link("SalvagePreview.LockedStack"));
            ui.InsertAfter(ret,slot);
            ui.InsertAfter(slot,show);
            ui.InsertAfter(show,ui.Create(OpCodes.Ret));
        }

        var errors=Method("WebController","ErrorParse",1);
        var e=errors.Body.GetILProcessor();
        var original=errors.Body.Instructions.First();
        At(e,original,e.Create(OpCodes.Ldarg_1),e.Create(OpCodes.Call,Link("SalvagePreview.RelicError")),
           e.Create(OpCodes.Brfalse,original),e.Create(OpCodes.Ldc_I4_0),e.Create(OpCodes.Ret));

        var draw = Method("DisassembleConfirm","SetReward",0);
        var instructions = draw.Body.Instructions;
        var il = draw.Body.GetILProcessor();
        var selected = instructions.Single(i=>i.OpCode==OpCodes.Callvirt &&
            ((MethodReference)i.Operand).Name=="get_IsDisassemble");
        var skip = selected.Next;
        var end = skip.Operand as Instruction;
        var item = instructions.First(i=>i.OpCode==OpCodes.Callvirt &&
            ((MethodReference)i.Operand).Name=="get_ItemData");
        var total = item.Previous.Previous;
        if (skip.OpCode!=OpCodes.Brfalse || end==null || total.OpCode!=OpCodes.Ldloc_2 ||
            draw.Body.Variables[2].VariableType.FullName!=Link("SalvagePreview.Add").Parameters[0].ParameterType.FullName ||
            item.Previous.OpCode!=OpCodes.Ldloc_S || item.Offset>=end.Offset ||
            !instructions.Any(i=>i.Offset>item.Offset && i.Offset<end.Offset &&
                i.OpCode==OpCodes.Ldfld && ((FieldReference)i.Operand).Name=="DisassembleRewardAmount"))
            throw new Exception("Review disassembly dictionary or selected item");
        // Replace the one-reward accumulator. All native selection, scroll,
        // popup and inventory response paths stay in use.
        var start = skip.Next;
        At(il,start,il.Create(OpCodes.Ldloc_2),
           il.Create(OpCodes.Ldloc,(VariableDefinition)item.Previous.Operand),
           il.Create(OpCodes.Callvirt,(MethodReference)item.Operand),
           il.Create(OpCodes.Call,Link("SalvagePreview.Add")));
        for(var p=start; p!=end;) {
            var next=p.Next;
            il.Remove(p);
            p=next;
        }

        var view = Method("DisassembleConfirm","ViewInfo",1);
        var v = view.Body.GetILProcessor();
        var first = view.Body.Instructions.First();
        At(v,first,v.Create(OpCodes.Ldarg_1),v.Create(OpCodes.Box,view.GenericParameters.Single()),
           v.Create(OpCodes.Call,Link("SalvagePreview.ViewReward")),
           v.Create(OpCodes.Brfalse,first),v.Create(OpCodes.Ret));
    }

    static void ForgeAndGold()
    {
        var tc=Method("TranscendenceConfirm","SetUpgradeData");
        var threshold=tc.Body.Instructions.Single(i=>i.OpCode==OpCodes.Ldc_I4_S && (sbyte)i.Operand==16);
        threshold.Operand=(sbyte)11;
        // Share the new integer batch quote between the selection panel and
        // the confirmation dialog. Leave the native level/cap logic intact.
        var quote=Method("TranscendenceConfirm","GetUpgradeData",2);
        var use=quote.DeclaringType.Fields.Single(f=>f.Name=="use_item");
        var calculate=Link("ForgePreview.Transcend");
        if (quote.IsStatic || quote.Parameters.Any(p=>p.ParameterType.FullName!="System.Int32&") ||
            use.FieldType.FullName!=calculate.Parameters[0].ParameterType.FullName ||
            !quote.Body.Instructions.Any(i=>i.OpCode==OpCodes.Ldc_R4 && (float)i.Operand==.7f))
            throw new Exception("Unexpected transcendence quote");
        quote.Body = new Mono.Cecil.Cil.MethodBody(quote);
        var qi=quote.Body.GetILProcessor();
        qi.Emit(OpCodes.Ldarg_0);
        qi.Emit(OpCodes.Ldfld,use);
        qi.Emit(OpCodes.Ldarg_1);
        qi.Emit(OpCodes.Ldarg_2);
        qi.Emit(OpCodes.Call,calculate);
        qi.Emit(OpCodes.Ret);
        var filter=quote.DeclaringType.Methods.Single(m=>m.Name.StartsWith("<SetUpgradeData>") &&
            m.ReturnType.FullName=="System.Boolean" && m.Parameters.Count==1 &&
            m.Parameters[0].ParameterType.FullName=="BMNet.InventoryData");
        var fi=filter.Body.GetILProcessor();
        var check=filter.Body.Instructions.First();
        At(fi,check,fi.Create(OpCodes.Ldarg_1),fi.Create(OpCodes.Call,Link("ForgePreview.InvalidFeed")),
            fi.Create(OpCodes.Brfalse,check),fi.Create(OpCodes.Ldc_I4_1),fi.Create(OpCodes.Ret));

        var hone=Method("BonusResetConfirm","SetBonusResetConfirm");
        var store=hone.Body.Instructions.Single(i=>i.OpCode==OpCodes.Stfld && ((FieldReference)i.Operand).Name=="mains");
        var panel=hone.Body.GetILProcessor();
        At(panel,store,panel.Create(OpCodes.Ldarg_1),panel.Create(OpCodes.Call,Link("ForgePreview.Needed")));

        // Never run the stock item.Grade dereference on empty Hone slots.
        // On a later selection, reactivate every occupied control.
        var material=Method("BonusResetConfirm","SetMaterialData",5);
        var slots=material.Body.GetILProcessor();
        var original=material.Body.Instructions.First();
        At(slots,original,slots.Create(OpCodes.Ldarg_1),slots.Create(OpCodes.Ldarg_2),
           slots.Create(OpCodes.Call,Link("ForgePreview.ShowIngredient")),
           slots.Create(OpCodes.Brtrue,original),slots.Create(OpCodes.Ret));

        // Keep the exact quest used for the level check. Inject after the
        // zero-penalty branch rejoins, so full XP is scaled too.
        foreach(string type in new[]{"QuestGuide","DungeonGuide","WorldBossSection","CrackSection","CrackReward"}){
            var view=app.GetType("Ire."+type).Methods.Single(m=>m.HasBody &&
                m.Body.Instructions.Any(i=>i.OpCode==OpCodes.Ldfld && ((FieldReference)i.Operand).Name=="Gold"));
            var il=view.Body.GetILProcessor();
            var body=view.Body.Instructions;
            var level=body.Single(i=>i.OpCode==OpCodes.Ldfld &&
                ((FieldReference)i.Operand).Name=="RecommendLevel" && i.Next.Operand is MethodReference &&
                ((MethodReference)i.Next.Operand).Name=="GetPlayerLevelRevise");
            var quest=new VariableDefinition(app.GetType("Ire.SDataQuest"));
            view.Body.Variables.Add(quest);
            At(il,level,il.Create(OpCodes.Dup),il.Create(OpCodes.Stloc,quest));
            foreach(var field in new[]{"EXP","Gold"}){
                var read=body.Single(i=>i.OpCode==OpCodes.Ldfld &&
                    ((FieldReference)i.Operand).FullName=="System.Int32 Ire.SDataQuest::"+field);
                var formatted=body.SkipWhile(i=>i!=read).First(i=>i.Operand is MethodReference &&
                    ((MethodReference)i.Operand).Name=="ConvertNumberForm");
                if(!body.SkipWhile(i=>i!=read).TakeWhile(i=>i!=formatted).Any(i=>i.Operand is MethodReference &&
                    ((MethodReference)i.Operand).Name=="Floor"))throw new Exception("Review rounding in "+type);
                var suffix=field=="EXP"?"XP":"Gold";
                At(il,formatted,il.Create(OpCodes.Ldloc,quest),il.Create(OpCodes.Call,Link("ForgePreview.Clear"+suffix)));
                if(type=="CrackReward"){
                    read.OpCode=OpCodes.Call;
                    read.Operand=Link("ForgePreview.Rift"+suffix);
                }
            }
        }
        var bridge=Method("DespairGuide","Init");
        foreach(var field in new[]{"RewardGold","RewardEXP"}){
            var read=bridge.Body.Instructions.Single(i=>i.OpCode==OpCodes.Ldfld && ((FieldReference)i.Operand).Name==field);
            read.OpCode=OpCodes.Call;
            read.Operand=Link("ForgePreview."+ (field=="RewardEXP"?"BridgeXP":"BridgeGold"));
        }
    }

    static void Workshop()
    {
        Salvage();
        ForgeAndGold();
        Attach(Method("Shop","OnBuyItem"), "LocalServices.Bought", false);
        var purchase = Method("PremiumShopPopup","SetData");
        var title = purchase.Body.Instructions.Single(i=>i.OpCode==OpCodes.Ldfld &&
            ((FieldReference)i.Operand).Name=="contents" && ((FieldReference)i.Operand).DeclaringType.Name=="PremiumShopPopup");
        var set = purchase.Body.Instructions.SkipWhile(i=>i!=title).First(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).Name=="set_Text");
        var panel = purchase.Body.GetILProcessor();
        At(panel,set,panel.Create(OpCodes.Ldarg_0),panel.Create(OpCodes.Ldfld,
            purchase.DeclaringType.Fields.Single(f=>f.Name=="premium")),panel.Create(OpCodes.Call,Link("LocalServices.ConfirmPrice")));
        // Keep point arithmetic inside combat. Only the player-facing number
        // and the projected upgrade are changed. The starting roll survives.
        foreach (var type in app.Types.Where(t=>t.Namespace=="Ire"))
        foreach (var m in type.Methods.Where(x=>x.HasBody && (x.Name=="SetSkillPoint"||x.Name=="SetRandomSkillPoint"))){
            if(!m.Parameters.Any(p=>p.Name=="point" && p.ParameterType.MetadataType==MetadataType.Int32))continue;
            var slot=m.Parameters.FirstOrDefault(p=>p.Name=="slot");
            var arg=m.Parameters.First(p=>p.Name=="point");
            var il=m.Body.GetILProcessor();
            foreach(var box in m.Body.Instructions.Where(i=>i.OpCode==OpCodes.Box&&((TypeReference)i.Operand).FullName=="System.Int32").ToArray()){
                var before=box.Previous;
                if(!(before.Operand==arg || (arg.Index==1&&before.OpCode==OpCodes.Ldarg_2) ||
                    (arg.Index==2&&before.OpCode==OpCodes.Ldarg_3)))continue;
                if(slot!=null)At(il,box,il.Create(OpCodes.Ldarg,slot),il.Create(OpCodes.Call,Link("SoloWorkshop.Label")));
                else if(m.Name=="SetRandomSkillPoint")At(il,box,il.Create(OpCodes.Call,Link("SoloWorkshop.Rank")));
                Console.WriteLine("Rank binding "+type.Name);
            }
        }
        foreach(string method in new[]{"SetUpgradeBonusSkillConfirm","UpgradeBonusSkill"}){
            var m=Method("UpgradeBonusSkillConfirm",method);
            var il=m.Body.GetILProcessor();
            int preview=0;
            foreach(var read in m.Body.Instructions.Where(i=>i.OpCode==OpCodes.Ldfld &&
                    new[]{"SkillPoint","skill_point"}.Contains(((FieldReference)i.Operand).Name)).ToArray()){
                var use=read.Next;
                if(use.OpCode==OpCodes.Ldc_I4_1 && use.Next.OpCode==OpCodes.Add){
                    use.OpCode=OpCodes.Call;use.Operand=Link("SoloWorkshop.Next");
                    use.Next.OpCode=OpCodes.Nop;
                    use=use.Next.Next; preview++;
                }
                if(use.OpCode==OpCodes.Box)il.InsertBefore(use,il.Create(OpCodes.Call,Link("SoloWorkshop.Rank")));
            }
            if(preview!=1)throw new Exception("Missing upgrade preview");
        }

        var damage=Method("Affect_Damage","CalculateDamage");
        var c=damage.Body.Instructions;var di=damage.Body.GetILProcessor();
        Func<string,FieldReference> field=name=>c.Select(i=>i.Operand as FieldReference).First(f=>f!=null&&f.Name==name);
        var element=c.Single(i=>i.Operand is MethodReference&&((MethodReference)i.Operand).Name=="GetElementPower");
        At(di,element,di.Create(OpCodes.Ldarg_0),di.Create(OpCodes.Ldfld,field("target")));
        element.OpCode=OpCodes.Call;element.Operand=Link("SoloWorkshop.Elements");
        // After the native switch, only on a landed, unguarded hit.
        var force=c.First(i=>i.Operand is FieldReference&&((FieldReference)i.Operand).Name=="Force");
        var enter=force.Previous;
        if(enter.OpCode!=OpCodes.Ldfld||enter.Previous.OpCode!=OpCodes.Ldarg_0)throw new Exception("Missing status join");
        At(di,enter,di.Create(OpCodes.Dup),di.Create(OpCodes.Ldfld,field("creator")),
            di.Create(OpCodes.Ldarg_0),di.Create(OpCodes.Ldfld,field("target")),
            di.Create(OpCodes.Ldarg_0),di.Create(OpCodes.Ldfld,field("abnormalDamage")),
            di.Create(OpCodes.Ldarg_0),di.Create(OpCodes.Ldfld,(FieldReference)enter.Operand),
            di.Create(OpCodes.Ldfld,field("AbnormalRate")),di.Create(OpCodes.Call,Link("SoloWorkshop.Statuses")));
        At(di,enter,di.Create(OpCodes.Dup),di.Create(OpCodes.Ldfld,field("creator")),
            di.Create(OpCodes.Ldarg_0),di.Create(OpCodes.Ldfld,field("target")),
            di.Create(OpCodes.Ldarg_0),di.Create(OpCodes.Ldfld,field("abnormalDamage")),
            di.Create(OpCodes.Ldarg_0),di.Create(OpCodes.Ldfld,field("isCritical")),
            di.Create(OpCodes.Call,Link("Attire.Buildup")));
        Attach(Method("GuildRaidHUD","Update",0),"SoloWorkshop.QuietMot",false);
        // Keep the original tutorial dialogs. Quest managers pause after opening
        // them and rely on the close callback to enable controls or resume play.
        var toast=Method("EventToastMessage","OnVisibleToast",0);
        var til=toast.Body.GetILProcessor();var show=toast.Body.Instructions.First();
        At(til,show,til.Create(OpCodes.Call,Link("SoloWorkshop.Silence")),til.Create(OpCodes.Brfalse,show),til.Create(OpCodes.Ret));
    }

    static void ConnectMot()
    {
        var site=Method("GuildRaidMgr","InitQuest").Body.Instructions.Single(i=>
            i.OpCode==OpCodes.Isinst && ((TypeReference)i.Operand).Name=="Res_GuildRaidBossCreate");
        site.OpCode=OpCodes.Call;
        site.Operand=Link("MotRift.Stage");
        var owner=app.GetType("Ire.GuildRaidMgr");
        int wins=0,failures=0;
        foreach (var m in new[]{owner}.Concat(owner.NestedTypes).SelectMany(t=>t.Methods).Where(x=>x.HasBody))
        foreach (var i in m.Body.Instructions)
        {
            var fn=i.Operand as MethodReference;
            if(fn==null || fn.DeclaringType.Name!="WebController" || fn.Name!="FinishRaid") continue;
            bool fail=m.Name=="FailQuest";
            if(fail) failures++; else wins++;
            i.OpCode=OpCodes.Call;
            i.Operand=Link(fail ? "MotRift.Defeat" : "MotRift.Victory");
        }
        if(wins!=1 || failures!=1) throw new InvalidOperationException("Missing Mot callbacks");
        foreach(string name in new[]{"OnSuccess","OnFail","OnEndQuest"}) Method("GameMgr",name,1);
    }

    static void IsolateEncounters()
    {
        foreach(string name in new[]{"PlaySound","PlayParticle","PlaySuperComboParticle","StartParticle",
            "StartWeaponTrail","ShowWeapon","PlayAction","StartBodyAction","Summon","ShakeCamera",
            "ZoomIn","ZoomOut","Move","RecoverHP"})
            SkipHost("CharacterAnimation",name,"Replaces",-1,"CharacterAnimation");
        foreach(string name in new[]{"ApplyAICommand","Teleport","DisableCollider"})
            SkipHost("MonsterAnimation",name,"Replaces",-1,"CharacterAnimation");
        SkipHost("MonsterAnimation","SetCommand","BlocksCommand",2,"CharacterAnimation");
        SkipHost("HP","PlayDamageEffect","Replaces",1,"HP");
        SkipHost("PlayAudio","Play","HostComponent",0);
        SkipHost("TriggerSound","OnPlaySound","HostComponent",0);
        foreach(string name in new[]{"Summon","PlayAction","StartBodyAction","CreateAction"})
            SkipHost("MoveController",name,"Replaces",1);
        SkipHost("BossController","CreateAction","Replaces",1);
        SkipHost("MonsterController","SetCommand","BlocksCommand",3);
        foreach(string name in new[]{"Attack","MoveTo","Teleport"})
            SkipHost("MonsterController",name,"Replaces");
        // BossController overrides OnDamage without calling MonsterController.
        Arg(Method("BossController","OnDamage",1),"BossArt.Exploit",0,true);
        // Armour, damage over time, status, meter and hit feedback all
        // enter at OnDamage. Also expose the guard to targeting queries.
        SkipHost("BossController","OnDamage","PhaseGuard",1);
        SkipHost("MonsterController","OnDamage","PhaseGuard",1);
        var untouchable=Method("CharacterAnimation","IsUntouchable",0);
        var check=untouchable.Body.GetILProcessor();
        var first=untouchable.Body.Instructions.First();
        var owner=untouchable.DeclaringType.Fields.Single(f=>f.Name=="owner");
        At(check,first,check.Create(OpCodes.Ldarg_0),check.Create(OpCodes.Ldfld,owner),
           check.Create(OpCodes.Call,Link("BossArt.PhaseGuard")),check.Create(OpCodes.Brfalse,first),
           check.Create(OpCodes.Ldc_I4_1),check.Create(OpCodes.Ret));
        // The borrowed boss animator can enter Phase before the visible
        // encounter starts its chapter gesture. Preserve the base states and
        // let PhaseGuard supply the active encounter's transition immunity.
        var bossUntouchable=Method("BossAnimation","IsUntouchable",0);
        var bossCheck=bossUntouchable.Body.GetILProcessor();
        var bossFirst=bossUntouchable.Body.Instructions.First();
        var inherited=bossUntouchable.Body.Instructions.Single(i=>i.OpCode==OpCodes.Call &&
            i.Operand is MethodReference && ((MethodReference)i.Operand).FullName==untouchable.FullName);
        At(bossCheck,bossFirst,bossCheck.Create(OpCodes.Ldarg_0),bossCheck.Create(OpCodes.Ldfld,owner),
           bossCheck.Create(OpCodes.Call,Link("BossArt.UsesEncounterPhase")),bossCheck.Create(OpCodes.Brfalse,bossFirst),
           bossCheck.Create(OpCodes.Ldarg_0),bossCheck.Create(OpCodes.Call,(MethodReference)inherited.Operand),
           bossCheck.Create(OpCodes.Ret));
        // A sealed warden stays in its victory group and HUD but is not
        // available to camera cycling or auto-targeted attacks.
        var seek=Method("MonsterController","IsTargetable",0);
        var search=seek.Body.GetILProcessor();
        var entry=seek.Body.Instructions.First();
        At(search,entry,search.Create(OpCodes.Ldarg_0),
           search.Create(OpCodes.Call,Link("BossArt.Sealed")),search.Create(OpCodes.Brfalse,entry),
           search.Create(OpCodes.Ldc_I4_0),search.Create(OpCodes.Ret));
        PostureHooks("MonsterController");
        PostureHooks("BossController");
        Attach(Method("MoveController","ReleaseGroggy",0),"BossArt.FreeGroggy",true);
        Console.WriteLine("Expansion host event gates linked.");
    }
    static void Step(string type,string name)
    {
        var m=Method(type,name);
        var five=m.Body.Instructions.Single(i=>i.OpCode==OpCodes.Ldc_I4_5);
        five.OpCode=OpCodes.Ldc_I4_6;
    }
    static void ReadinessLabels(MethodDefinition m)
    {
        // Two alternate layouts read the field into a local for both the
        // red/white comparison and the label. The direct read passed to
        // GetPlayerLevelRevise must keep the original encounter rating.
        var body=m.Body.Instructions;
        var il=m.Body.GetILProcessor();
        var reads=body.Where(i=>i.OpCode==OpCodes.Ldfld &&
            ((FieldReference)i.Operand).FullName=="System.Int32 Ire.SDataQuest::RecommendLevel").ToArray();
        var labels=body.Where(i=>i.OpCode==OpCodes.Ldstr && (string)i.Operand=="RECOMMENDLEVEL").ToArray();
        if(reads.Length!=3 || labels.Length!=2 || reads[0].Next.OpCode!=OpCodes.Call ||
           ((MethodReference)reads[0].Next.Operand).Name!="GetPlayerLevelRevise")
            throw new Exception("Review original level reads in "+m.FullName);
        var quest=new VariableDefinition(app.GetType("Ire.SDataQuest"));
        m.Body.Variables.Add(quest);
        for(int n=0;n<labels.Length;n++){
            var read=reads[n+1];
            var label=labels[n];
            var format=label.Next.Next.Next.Next;
            if(read.Next.OpCode!=OpCodes.Stloc_S || read.Next.Operand!=label.Next.Next.Operand ||
               format.OpCode!=OpCodes.Call || ((MethodReference)format.Operand).Name!="Format" ||
               ((MethodReference)format.Next.Operand).FullName!="System.Void dfLabel::set_Text(System.String)")
                throw new Exception("Review level label in "+m.FullName);
            // Retain the quest on this particular control path, including
            // when the panel is pooled. No mutation of shared quest data.
            At(il,read,il.Create(OpCodes.Dup),il.Create(OpCodes.Stloc,quest));
            At(il,read.Next,il.Create(OpCodes.Ldloc,quest),il.Create(OpCodes.Call,Link("Readiness.ForQuest")));
            At(il,format.Next,il.Create(OpCodes.Ldloc,quest),il.Create(OpCodes.Call,Link("Readiness.Caption")));
        }
    }
    // Replace the return itself so branches to the original return also
    // run the hook. The original result is the first stack argument.
    static void ReturnWith(MethodDefinition method,string name,bool parameter)
    {
        var il=method.Body.GetILProcessor();
        foreach(var ret in method.Body.Instructions.Where(x=>x.OpCode==OpCodes.Ret).ToArray()){
            ret.OpCode=parameter?OpCodes.Ldarg_1:OpCodes.Ldarg_0;
            var call=il.Create(OpCodes.Call,Link(name));
            il.InsertAfter(ret,call);il.InsertAfter(call,il.Create(OpCodes.Ret));
        }
    }
    static void PreserveScrollPreview()
    {
        var preview=Method("GetEXPConfirm","RefreshPreview",0);
        var end=preview.Body.Instructions.Single(i=>i.OpCode==OpCodes.Ret);
        var exp=preview.Body.GetILProcessor();
        At(exp,end,exp.Create(OpCodes.Ldarg_0),exp.Create(OpCodes.Ldarg_0),
           exp.Create(OpCodes.Ldfld,preview.DeclaringType.Fields.Single(x=>x.Name=="max_level")),
           exp.Create(OpCodes.Call,Link("Journey.ScrollPreview")));
    }
    static void AddJourneys()
    {
        {
            Attach(Method("GuildInfoTabControl","Select",0),"GuildSupplies.Boost",true);
            Attach(Method("GuildRaidTabControl","SetSummonData",0),"GuildMot.Summon",true);
            Attach(Method("GuildRaidTabControl","SetRankGroupData"),"GuildMot.Ranks",true);
            Attach(Method("GuildRaidTabControl","SetResultData",0),"GuildMot.Result",true);
            var progress=Method("GuildRaidTabControl","SetProgressData",0);
            var step=progress.DeclaringType.Fields.Single(f=>f.Name=="curDifficulty");
            var raidIL=progress.Body.GetILProcessor();
            foreach(var ret in progress.Body.Instructions.Where(i=>i.OpCode==OpCodes.Ret).ToArray()){
                ret.OpCode=OpCodes.Ldarg_0;
                var load=raidIL.Create(OpCodes.Ldarg_0);
                var field=raidIL.Create(OpCodes.Ldfld,step);
                var show=raidIL.Create(OpCodes.Call,Link("GuildMot.Progress"));
                raidIL.InsertAfter(ret,load);
                raidIL.InsertAfter(load,field);
                raidIL.InsertAfter(field,show);
                raidIL.InsertAfter(show,raidIL.Create(OpCodes.Ret));
            }
            var supply=Method("GuildInfoTabControl","LevelReward",0);
            supply.Body=new MethodBody(supply);
            var popup=supply.Body.GetILProcessor();
            popup.Emit(OpCodes.Ldarg_0);
            popup.Emit(OpCodes.Call,Link("GuildSupplies.Open"));
            popup.Emit(OpCodes.Ret);
        }
        // The old formatter drops minutes and seconds above one hour.
        // Replace only the three Mot displays. Do not alter elapsed time.
        foreach(string timer in new[]{"CheckSummonTimer","CheckProgressTimer","CheckResultTimer"}){
            var format=ResultIterator("GuildRaidTabControl",timer).Body.Instructions.Single(i=>
                i.OpCode==OpCodes.Call && i.Operand is MethodReference &&
                ((MethodReference)i.Operand).Name=="ConvertDetailCutTimeString" &&
                ((MethodReference)i.Operand).Parameters[0].ParameterType.MetadataType==MetadataType.Double);
            format.Operand=Link("Festival.RaidClock");
        }
        {
            var onResponse=Method("WebController","OnArriveResponse",2);
            var read=onResponse.Body.Instructions.Single(i=>i.Operand is GenericInstanceMethod &&
                ((GenericInstanceMethod)i.Operand).Name=="GetPacket" &&
                ((GenericInstanceMethod)i.Operand).GenericArguments[0].Name=="Res_Campzone");
            var capture=onResponse.Body.GetILProcessor();
            At(capture,read,capture.Create(OpCodes.Dup),capture.Create(OpCodes.Call,Link("Festival.Read")));
            var notice=Method("CampMgr","StartAlarmRunnginEvents",0);
            notice.Body=new MethodBody(notice);
            var noticeIL=notice.Body.GetILProcessor();
            var run=Link("Festival.Notice");
            var cb=new MethodReference(".ctor",app.TypeSystem.Void,run.Parameters[1].ParameterType){HasThis=true};
            cb.Parameters.Add(new ParameterDefinition(app.TypeSystem.Object));
            cb.Parameters.Add(new ParameterDefinition(app.TypeSystem.IntPtr));
            var again=new GenericInstanceMethod(Method("CampMgr","OnCampZoneEventManage",1));
            again.GenericArguments.Add(app.TypeSystem.Object);
            noticeIL.Emit(OpCodes.Ldarg_0);
            noticeIL.Emit(OpCodes.Ldarg_0);
            noticeIL.Emit(OpCodes.Ldftn,again);
            noticeIL.Emit(OpCodes.Newobj,cb);
            noticeIL.Emit(OpCodes.Call,run);
            noticeIL.Emit(OpCodes.Ret);
        }
        Attach(Method("CampMgr","Start",0),"Journey.Camp",true);
        Attach(Method("CampMgr","Start",0),"EchoReplay.Camp",true);
        Attach(Method("QuestGuide","Init",1),"EchoReplay.Stage",true);
        Attach(Method("DungeonGuide","Init",2),"EchoReplay.DungeonStage",true);
        Attach(Method("WorldBossSection","Init",0),"EchoReplay.Statue",true);
        Attach(Method("CrackSection","ViewCrackInfo",1),"EchoReplay.Rift",true);
        Attach(Method("CrackSection","RefreshCrackInfo",1),"EchoReplay.Rift",true);
        {
            var get=Method("GateOfEcoTaskViewer","GetReward",0);
            // Both native confirmations read UpgradeGem. Replace the original
            // linear surcharge expression but keep the native number formatter.
            var echoGems=get.Body.Instructions.Where(i=>i.OpCode==OpCodes.Ldfld &&
                ((FieldReference)i.Operand).Name=="UpgradeGem").ToArray();
            if(echoGems.Length!=2)throw new Exception("Echo cost branches changed");
            foreach(var tierField in echoGems){
                var conversion=tierField.Next;
                while(conversion!=null && conversion.OpCode!=OpCodes.Conv_R4)
                    conversion=conversion.Next;
                if(conversion==null || !(conversion.Next.Operand is MethodReference) ||
                    ((MethodReference)conversion.Next.Operand).Name!="ConvertNumberForm")
                    throw new Exception("Unexpected Echo price formatter");
                for(var step=tierField.Next;step!=conversion;step=step.Next){
                    step.OpCode=OpCodes.Nop;
                    step.Operand=null;
                }
                tierField.OpCode=OpCodes.Call;
                tierField.Operand=Link("EchoReplay.RechargePrice");
            }
            var hook=get.Body.GetILProcessor();
            var first=get.Body.Instructions.First();
            At(hook,first,hook.Create(OpCodes.Ldarg_0),hook.Create(OpCodes.Call,Link("EchoReplay.Offer")),
               hook.Create(OpCodes.Brfalse,first),hook.Create(OpCodes.Ret));
        }
        Attach(Method("CampMgr","Start",0),"Gauntlet.Camp",true);
        Attach(Method("GameMgr","Start",0),"Journey.StartRun",false);
        var setup=Method("QuestHUD","Start",0);
        var ready=setup.Body.GetILProcessor();
        var spare=setup.DeclaringType.Fields.Single(f=>f.Name=="gauge_queue");
        var end=setup.Body.Instructions.Single(i=>i.OpCode==OpCodes.Ret);
        At(ready,end,ready.Create(OpCodes.Ldarg_0),ready.Create(OpCodes.Ldarg_0),
            ready.Create(OpCodes.Ldfld,spare),ready.Create(OpCodes.Call,Link("CombatStartup.PrepareGauge")));
        Attach(Method("MonsterController","SetAbility",0),"EncounterHealth.Spawn",true);
        Attach(Method("MonsterController","Reset",0),"Gauntlet.Scale",true);
        Arg(Method("MonsterController","OnDie",1),"Attire.Fallen",0,true);
        Attach(Method("QuestHUD","Start",0),"Gauntlet.Title",true);
        Attach(Method("QuestRecorder","OnPartAttack",0),"Journey.Carve",true);
        {
            // Capture identity before the recorder merges identical IDs.
            // Build separate success reports for dungeons, campaign and Rifts.
            var receive=Method("QuestRecorder","PickupDropItems",1);
            var pickupIL=receive.Body.GetILProcessor();
            At(pickupIL,receive.Body.Instructions.First(),pickupIL.Create(OpCodes.Ldarg_0),
               pickupIL.Create(OpCodes.Ldarg_1),pickupIL.Create(OpCodes.Call,Link("DungeonLoot.Record")));
            Attach(Method("QuestRecorder","Clear",0),"DungeonLoot.Clear",false);
            foreach (var route in new[]{new[]{"SuccessDungeon","Receipt"},
                       new[]{"SuccessQuest","CampaignReceipt"},new[]{"SuccessCrack","RiftReceipt"}}) {
                var read=Method("WebController",route[0],3).Body.Instructions.Single(i=>
                    i.Operand is MethodReference && ((MethodReference)i.Operand).Name=="get_DropItems" &&
                    ((MethodReference)i.Operand).DeclaringType.Name=="QuestRecorder");
                read.OpCode=OpCodes.Call;
                read.Operand=Link("DungeonLoot."+route[1]);
            }
        }
        Arg(Method("PlayerController","OnDamage",1),"CombatView.Evaded",0,true);
        ReturnWith(Method("PlayerController","OnSuccessParry",1),"Attire.Parry",false);
        foreach(var mode in new[]{"Crack","WorldBoss","Dungeon","Quest","Despair","BloodMemory","Plunder","Salvation"}){
            Attach(Method(mode+"Success","FadeIn",0),"Journey.Win",true);
            Attach(Method(mode+"Fail","FadeIn",0),"Journey.Lose",true);
        }
        var hit=Method("HP","OnDamage",2);
        var il=hit.Body.GetILProcessor();
        At(il,hit.Body.Instructions.First(),il.Create(OpCodes.Ldarg_0),
            il.Create(OpCodes.Ldfld,app.GetType("Ire.HP").Fields.Single(f=>f.Name=="owner")),
            il.Create(OpCodes.Ldarg_1),il.Create(OpCodes.Ldarg_2),il.Create(OpCodes.Call,Link("Journey.Strike")));
        // Supply one Challenge recovery through Unity's lethal-hit branch.
        // Forced kills (including the timer) call HP.OnDie directly.
        var extra=hit.DeclaringType.Fields.Single(f=>f.Name=="extraLife");
        var test=hit.Body.Instructions.First(i=>i.OpCode==OpCodes.Ldfld && i.Operand==extra);
        if(test.Previous.OpCode!=OpCodes.Ldarg_0)throw new Exception("Unexpected extra life branch");
        At(il,test.Previous,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldarg_0),
            il.Create(OpCodes.Ldflda,extra),il.Create(OpCodes.Call,Link("GauntletBattle.Arm")));
        var use=hit.Body.Instructions.Single(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).Name=="UseExtraLife");
        At(il,use.Next,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Call,Link("GauntletBattle.Recovered")));
        var cam=Method("CameraMan","UpdateNormalView",0);
        il=cam.Body.GetILProcessor();
        var offset=cam.Body.Instructions.Single(i=>i.Operand is MethodReference && ((MethodReference)i.Operand).Name=="GetOffset");
        At(il,offset.Next,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Call,Link("CombatView.Frame")));
        var clear=Method("WebController","SuccessQuest",3);
        il=clear.Body.GetILProcessor();
        var flags=clear.Body.Instructions.Single(i=>i.Operand is MethodReference && ((MethodReference)i.Operand).Name=="GetQuest");
        il.InsertAfter(flags,il.Create(OpCodes.Call,Link("Gauntlet.ResultFlags")));
        var effect=Method("Affect_Damage","Act",0);
        il=effect.Body.GetILProcessor();
        var calc=effect.Body.Instructions.Single(i=>i.Operand is MethodReference && ((MethodReference)i.Operand).Name=="CalculateDamage");
        At(il,calc.Next,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldarg_0),
           il.Create(OpCodes.Ldfld,app.GetType("Ire.Affect").Fields.Single(f=>f.Name=="target")),
           il.Create(OpCodes.Call,Link("Relics.Hit")));
        ForgottenRelics(hit,effect);
        var info=Method("ItemInformation","SetCommonInformation",2);
        il=info.Body.GetILProcessor();
        foreach(var ret in info.Body.Instructions.Where(i=>i.OpCode==OpCodes.Ret).ToArray()){
            ret.OpCode=OpCodes.Ldarg_0;
            var ld=il.Create(OpCodes.Ldarg_1);var note=il.Create(OpCodes.Call,Link("Relics.Describe"));
            il.InsertAfter(ret,ld);il.InsertAfter(ld,note);il.InsertAfter(note,il.Create(OpCodes.Ret));
        }
        int changes=0;
        foreach(var spawner in new[]{"PlayerSpawner","DummySpawner"}){
            var spawn=Method(spawner,"Spawn",0);
            foreach(var call in spawn.Body.Instructions){
                var method=call.Operand as MethodReference;
                if(method!=null&&method.DeclaringType.Name=="CombineCharacter"&&method.Name=="Combine"){
                    call.OpCode=OpCodes.Call;call.Operand=Link("Relics.Dress");changes++;
                }
            }
        }
        if(changes!=4)throw new Exception("Review local outfit sites");
        Console.WriteLine("Linked camp, title, equipment, combat, routes, reports and bridge");
    }
    // Keep each menu's own focus, animation, currency and confirmation rules.
    // Only replace its input queries. The same buttons mean different things in combat.
    static void WireMenuKeys()
    {
        int reads=0;
        foreach(string type in new[]{"Popup","GuildIntroducePopup","RevivePopup","DungeonRevivePopup",
            "DespairRevivePopup","UseGoldGem","SalvationSuccess","SalvationFail","BloodMemorySuccess"}){
            var m=Method(type,type=="BloodMemorySuccess"?"CheckInput":"KeyUpdate",0);
            int old=reads;
            var il=m.Body.GetILProcessor();
            foreach(var ins in m.Body.Instructions.ToArray()){
                var f=ins.Operand as MethodReference;
                if(f==null || f.DeclaringType.FullName!="UnityEngine.Input" ||
                    (f.Name!="GetKeyUp" && f.Name!="GetKeyDown") || f.Parameters.Count!=1 ||
                    f.Parameters[0].ParameterType.FullName!="UnityEngine.KeyCode")continue;
                ins.OpCode=OpCodes.Ldarg_0;
                ins.Operand=null;
                il.InsertAfter(ins,il.Create(OpCodes.Call,Link(f.Name=="GetKeyUp"?"Gamepad.PopupUp":"Gamepad.PopupDown")));
                reads++;
            }
            if(old==reads)throw new Exception("Missing popup input in "+type);
        }
        var camp=Method("CampMgr","Update",0);
        var body=camp.Body.GetILProcessor();
        var escape=camp.Body.Instructions.Single(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).FullName=="System.Boolean UnityEngine.Input::GetKeyUp(UnityEngine.KeyCode)");
        var instance=body.Create(OpCodes.Ldarg_0);
        body.InsertAfter(escape,instance);
        body.InsertAfter(instance,body.Create(OpCodes.Call,Link("Gamepad.CampBack")));
        Console.WriteLine("Routed "+reads+" native popup input checks and camp navigation");
    }
    static void BindRiftRequests()
    {
        Attach(Method("CrackSuccess","StartReward",0),"RiftRepeat.Results",true);
        // A solo Mot victory shares the native Rift popup but exits via the
        // guild arena. Keep both managers' normal cleanup and camp fallback.
        foreach(var arena in new[]{"TimeCrackMgr","GuildRaidMgr"}){
            var exit=Method(arena,"ExitQuest",1);
            var il=exit.Body.GetILProcessor();
            var after=exit.Body.Instructions.Single(i=>i.OpCode==OpCodes.Call &&
                i.Operand is MethodReference && ((MethodReference)i.Operand).FullName==
                "System.Void Ire.GameMgr::ExitQuest(System.Boolean)").Next;
            At(il,after,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Call,Link("RiftRepeat.TryLoad")),
               il.Create(OpCodes.Brfalse,after),il.Create(OpCodes.Ret));
        }
        // Both device and local sign-in use this transport. Match the
        // post-send response catch only, not pre-send or server rejections.
        var sender=app.GetType("Ire.BmWebClient").NestedTypes.Single(t=>t.Name.StartsWith("<Send_AndWait>"));
        var move=sender.Methods.Single(m=>m.Name=="MoveNext");
        var code=move.Body.GetILProcessor();
        var create=move.Body.Instructions.Single(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).FullName.Contains("BMNet.PurePacket::Create<"));
        var request=(FieldReference)create.Previous.Operand;
        if(request.Name!="req_object")throw new InvalidOperationException("Unexpected request field");
        At(code,create,code.Create(OpCodes.Dup),code.Create(OpCodes.Box,request.FieldType),
           code.Create(OpCodes.Call,Link("RiftAttempt.Sending")));
        var response=move.Body.ExceptionHandlers.Single(h=>h.HandlerType==ExceptionHandlerType.Catch &&
            move.Body.Instructions.Any(i=>i.Offset>=h.TryStart.Offset && i.Offset<h.TryEnd.Offset &&
                i.Operand is MethodReference && ((MethodReference)i.Operand).Name=="Deserialize"));
        At(code,response.HandlerStart.Next,code.Create(OpCodes.Ldarg_0),code.Create(OpCodes.Ldfld,request),
           code.Create(OpCodes.Box,request.FieldType),code.Create(OpCodes.Call,Link("RiftAttempt.Dropped")));

        foreach(var verb in new[]{"Create","Success","Fail"}){
            string name=verb+"Crack";
            var method=Method("WebController",name);
            var il=method.Body.GetILProcessor();
            var ctor=method.Body.Instructions.Single(i=>i.OpCode==OpCodes.Newobj&&
                ((MethodReference)i.Operand).DeclaringType.FullName=="BMNet.Req_"+name);
            if(verb=="Create"){
                var callback=method.Parameters.Last();
                if(callback.ParameterType.FullName!="System.Action`1<System.Object>")
                    throw new InvalidOperationException("Unexpected CreateCrack callback");
                il.InsertBefore(ctor,il.Create(OpCodes.Ldarga,callback));
            }
            ctor.OpCode=OpCodes.Call;
            ctor.Operand=Link("RiftAttempt."+verb);
        }
    }
    static void ShardDisplay() {
        // Only replace the former points loop. Keep native socket display,
        // item selection, confirmation, cost checks and network sends intact.
        var panel=Method("EnchantConfirm","SetEnchantData",1);
        var code=panel.Body.Instructions;
        var il=panel.Body.GetILProcessor();
        var target=panel.DeclaringType.Fields.Single(f=>f.Name=="target_item");
        var start=code.Single(i=>i.OpCode==OpCodes.Newobj &&
            ((MethodReference)i.Operand).DeclaringType.FullName=="System.Collections.Generic.Dictionary`2<BMNet.SkillType,System.Int32>");
        var end=code.Single(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).Name=="GetEnumerator" &&
            ((MethodReference)i.Operand).DeclaringType.FullName=="System.Collections.Generic.Dictionary`2<BMNet.SkillType,System.Int32>").Previous;
        if(start.Next.OpCode!=OpCodes.Stloc_3||end.OpCode!=OpCodes.Ldloc_3||end.Offset<=start.Offset)
            throw new InvalidOperationException("Unexpected Imbue points loop");
        for(var ins=start.Next;ins!=end;) {
            var next=ins.Next;
            il.Remove(ins);
            ins=next;
        }
        start.OpCode=OpCodes.Ldarg_0;
        start.Operand=null;
        At(il,end,il.Create(OpCodes.Ldfld,target),il.Create(OpCodes.Call,Link("ShardPreview.Active")),il.Create(OpCodes.Stloc_3));
        var add=Method("EnchantConfirm","AddShard",1);
        il=add.Body.GetILProcessor();
        var send=add.Body.Instructions.Single(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).FullName=="System.Void Ire.Popup::SetData(System.String[])");
        if(send.Previous.OpCode!=OpCodes.Stelem_Ref||add.Body.Variables[1].VariableType.FullName!="Ire.SDataItem")
            throw new InvalidOperationException("Unexpected Imbue prompt");
        At(il,send.Previous,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldfld,target),
            il.Create(OpCodes.Ldloc_1),il.Create(OpCodes.Call,Link("ShardPreview.Prompt")));
        var tab=Method("SkillTabControl","SetScrollData",2);
        il=tab.Body.GetILProcessor();
        var labels=tab.Body.Instructions.Where(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).FullName=="System.Void dfLabel::set_Text(System.String)").ToArray();
        if(labels.Length!=4 || tab.Body.Variables[1].VariableType.FullName!="Ire.SDataSkill" ||
            tab.Body.Variables[2].VariableType.FullName!="System.Int32")
            throw new InvalidOperationException("Unexpected Skills panel");
        foreach(var label in labels) {
            At(il,label,il.Create(OpCodes.Ldloc_1),il.Create(OpCodes.Ldloc_2),
               il.Create(label==labels[0]?OpCodes.Ldc_I4_1:OpCodes.Ldc_I4_0));
            label.OpCode=OpCodes.Call;
            label.Operand=Link("ShardPreview.Row");
        }
    }

    static void PowerHooks()
    {
        var id=app.GetType("Ire.SDataItem").Fields.Single(f=>f.Name=="Index");
        var bagId=app.GetType("Ire.ItemInformation").Methods
            .Single(x=>x.Name=="SetInformation"&&x.Parameters.Count==1&&x.Parameters[0].ParameterType.Name=="InventoryData")
            .Body.Instructions.Select(i=>i.Operand as FieldReference).First(f=>f!=null&&f.Name=="item_index");
        Func<string,MethodReference> ctor=name=>app.ImportReference(extension.GetType("Ire.PowerView")
            .NestedTypes.Single(t=>t.Name==name).Methods.Single(m=>m.IsConstructor && !m.IsStatic));
        // Pass the actual native row builder as a delegate. This keeps the host
        // in charge of icons, localization, hover ranges and scroll ownership.
        foreach(string name in new[]{"SetAbility","SetInventoryAbility"}){
            var m=Method("ItemInformation",name);
            var il=m.Body.GetILProcessor();
            var start=m.Body.Instructions.First();
            At(il,start,il.Create(OpCodes.Ldarg_1),il.Create(OpCodes.Ldfld,id),
                il.Create(OpCodes.Call,Link("PowerMap.Active")),il.Create(OpCodes.Brfalse,start),
                il.Create(OpCodes.Ldarg_1),il.Create(m.Parameters.Count==2?OpCodes.Ldarg_2:OpCodes.Ldnull),
                il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldftn,Method("ItemInformation","SetAbilityField",4)),
                il.Create(OpCodes.Newobj,ctor("ItemRow")),il.Create(OpCodes.Call,Link("PowerView.Item")),il.Create(OpCodes.Ret));
        }
        foreach(string type in new[]{"DetailRewardConfirm","AppraiseRewardConfirm","ComposeRewardConfirm",
                                     "UpgradeRewardConfirm","TranscendenceRewardConfirm"}){
            var m=Method(type,"SetAbility");
            var il=m.Body.GetILProcessor();
            var start=m.Body.Instructions.First();
            var bag=m.Parameters.Last();
            if(bag.ParameterType.FullName!="BMNet.InventoryData")throw new Exception("Review "+m.FullName);
            At(il,start,il.Create(OpCodes.Ldarg,bag),il.Create(OpCodes.Ldfld,bagId),
                il.Create(OpCodes.Call,Link("PowerMap.Active")),il.Create(OpCodes.Brfalse,start),
                il.Create(OpCodes.Ldarg,bag),il.Create(m.Parameters.Count==3?OpCodes.Ldarg_2:OpCodes.Ldnull),
                il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldftn,Method(type,"SetAbilityField",3)),
                il.Create(OpCodes.Newobj,ctor("RewardRow")),il.Create(OpCodes.Call,Link("PowerView.Reward")),il.Create(OpCodes.Ret));
        }
        // At the last pool return the host already has the exact character
        // preview on the stack, including all shards and the proposed swap.
        foreach(var m in new[]{Method("PlayerCharacterInfoTabControl","SetInformation",0),
                               Method("InventoryCharacterInfoTabControl","SetInformation",1),
                               Method("InventoryPreviewTabControl","SetInformation",0),
                               Method("InventoryPreviewTabControl","SetInformation",1),
                               Method("UserInformation","SetUserInfo",0)}){
            var il=m.Body.GetILProcessor();
            var exit=m.Body.Instructions.Last(i=>i.Operand is MethodReference &&
                ((MethodReference)i.Operand).Name=="RefundAbilityVariable");
            At(il,exit,il.Create(OpCodes.Dup),il.Create(OpCodes.Ldarg_0));
            if(m.DeclaringType.Name=="UserInformation"){
                var bag=m.Body.Variables.First(v=>v.VariableType.FullName=="BMNet.InventoryData");
                At(il,exit,il.Create(OpCodes.Ldloc,bag),il.Create(OpCodes.Call,Link("PowerView.Profile")));
            }else{
                var labels=m.Body.Instructions.Select(i=>i.Operand as FieldReference).First(f=>f!=null&&f.Name=="values");
                il.InsertBefore(exit,il.Create(OpCodes.Ldfld,labels));
                il.InsertBefore(exit,m.Parameters.Count==0?il.Create(OpCodes.Ldnull):
                    il.Create(OpCodes.Ldloc,m.Body.Variables.First(v=>v.VariableType.FullName=="Ire.SDataItem")));
                il.InsertBefore(exit,il.Create(OpCodes.Call,Link("PowerView.Summary")));
            }
        }
        foreach(var m in new[]{Method("UpgradeConfirm","SetWeaponAbility",2),
                               Method("TranscendenceConfirm","SetWeaponAbility",2),
                               Method("ComposeConfirm","SetWeaponAbility",2),
                               Method("ComposeConfirm","SetWeaponAbility",3)}){
            var il=m.Body.GetILProcessor();
            var exit=m.Body.Instructions.Single(i=>i.OpCode==OpCodes.Ret);
            string hook=m.Parameters[0].ParameterType.Name=="SDataItem"?"PowerView.Compose":"PowerView.Forge";
            At(il,exit,il.Create(OpCodes.Ldarg_1),il.Create(OpCodes.Ldarg,m.Parameters.Last()),il.Create(OpCodes.Call,Link(hook)));
        }
        foreach(bool after in new[]{false,true}){
            var m=Method("BonusResetConfirm",after?"SetAfterWeaponAbility":"SetBeforeWeaponAbility",0);
            var il=m.Body.GetILProcessor();
            var exit=m.Body.Instructions.Single(i=>i.OpCode==OpCodes.Ret);
            var fields=m.DeclaringType.Fields;
            At(il,exit,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldfld,fields.Single(f=>f.Name=="target")),
                il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldfld,fields.Single(f=>f.Name==(after?"after_weapon":"before_weapon"))),
                il.Create(OpCodes.Call,Link(after?"PowerView.Polish":"PowerView.Forge")));
        }
    }
    static MethodDefinition ResultIterator(string type,string name)
    {
        return app.GetType("Ire."+type).NestedTypes.Single(t=>t.Name.StartsWith("<"+name+">"))
            .Methods.Single(m=>m.Name=="MoveNext");
    }

    static void ResultBurst(MethodDefinition m)
    {
        var pop=m.Body.Instructions.Single(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).FullName=="UnityEngine.GameObject Ire.Util::PlayParticle(System.String,UnityEngine.Transform)").Next;
        if(pop.OpCode!=OpCodes.Pop)throw new Exception("Review result particle "+m.FullName);
        pop.OpCode=OpCodes.Call;
        pop.Operand=Link("ResultTiming.EndBurst");
    }

    static void RevealTogether(string type)
    {
        // Still show and animate every card. Only the last card needs the
        // shared particle and a frame to settle before input is restored.
        var move=ResultIterator(type,"ViewReward");
        var code=move.Body.Instructions;
        var il=move.Body.GetILProcessor();
        var particle=code.Single(i=>i.OpCode==OpCodes.Ldstr &&
            (string)i.Operand=="Particle/UI/UI_Mission_Reward_01");
        var wait=code.Single(i=>i.OpCode==OpCodes.Newobj && i.Operand is MethodReference &&
            ((MethodReference)i.Operand).DeclaringType.FullName=="UnityEngine.WaitForSeconds");
        var cases=(Instruction[])code.Single(i=>i.OpCode==OpCodes.Switch).Operand;
        var index=move.DeclaringType.Fields.Single(f=>f.Name=="<i>__1");
        var count=move.DeclaringType.Fields.Single(f=>f.Name=="<count>__0");
        if(cases.Length!=2 || cases[1].Next.Next.Operand!=index ||
           ((MethodReference)particle.Previous.Operand).Name!="SendMessage" ||
           wait.Previous.OpCode!=OpCodes.Ldc_R4 || (float)wait.Previous.Operand!=.2f ||
           wait.Next.OpCode!=OpCodes.Stfld || ((FieldReference)wait.Next.Operand).Name!="$current")
            throw new Exception("Review reward loop "+type);
        At(il,particle,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldfld,index),
            il.Create(OpCodes.Ldc_I4_1),il.Create(OpCodes.Add),il.Create(OpCodes.Ldarg_0),
            il.Create(OpCodes.Ldfld,count),il.Create(OpCodes.Blt,cases[1]));
        wait.Previous.OpCode=OpCodes.Ldnull;
        wait.Previous.Operand=null;
        il.Remove(wait);
    }

    static void VictoryCountdown()
    {
        // Only change the post-victory countdown. Prologue/ending explicitly
        // use zero and the intermediate dungeon transfer uses a separate 3.
        foreach(var m in new[]{Method("GameMgr",".ctor",0),ResultIterator("DungeonMgr","SuccessQuest")}){
            var time=m.Body.Instructions.Single(i=>i.OpCode==OpCodes.Stfld &&
                ((FieldReference)i.Operand).FullName=="System.Int32 Ire.GameMgr::wait_endtime" &&
                i.Previous.OpCode==OpCodes.Ldc_I4_5);
            time.Previous.OpCode=OpCodes.Ldc_I4_1;
        }

        // DropItem normally waits a full second before it even checks range.
        // During WaitEnd skip that delay and finish items already in flight.
        // Keep the native distance/skill check, PickUp, audio and pool return.
        var update=Method("DropItem","Update",0);
        var code=update.Body.Instructions;
        var il=update.Body.GetILProcessor();
        var state=(Instruction[])code.Single(i=>i.OpCode==OpCodes.Switch).Operand;
        var gm=update.DeclaringType.Fields.Single(f=>f.Name=="gm");
        var closing=Link("ResultTiming.Closing");
        var delay=code.Single(i=>i.OpCode==OpCodes.Bgt_Un);
        var range=code.Single(i=>i.OpCode==OpCodes.Bge_Un);
        var collect=code.Single(i=>i.OpCode==OpCodes.Call && i.Operand is MethodReference &&
            ((MethodReference)i.Operand).FullName=="System.Void Ire.DropItem::PickUp()").Previous;
        if(state.Length!=3 || delay.Previous.Previous.OpCode!=OpCodes.Ldfld ||
            ((FieldReference)delay.Previous.Previous.Operand).Name!="delayPickup" ||
            ((FieldReference)delay.Next.Next.Operand).Name!="localPlayer" ||
            ((FieldReference)range.Next.Next.Next.Operand).Name!="speed" ||
            ((FieldReference)state[1].Next.Operand).Name!="localPlayer" ||
            collect.OpCode!=OpCodes.Ldarg_0 || collect.Previous.OpCode!=OpCodes.Br)
            throw new Exception("Review drop delay, pull and pickup states");
        At(il,delay.Previous.Previous.Previous,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldfld,gm),
            il.Create(OpCodes.Call,closing),il.Create(OpCodes.Brtrue,delay.Next));
        At(il,range.Next,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldfld,gm),
            il.Create(OpCodes.Call,closing),il.Create(OpCodes.Brtrue,collect));
        var pull=il.Create(OpCodes.Ldarg_0);
        At(il,state[1],pull,il.Create(OpCodes.Ldfld,gm),il.Create(OpCodes.Call,closing),
            il.Create(OpCodes.Brtrue,collect));
        state[1]=pull;
    }

    static void ResultScreens()
    {
        // The fade rate belongs to each Popup instance. Leave the shared
        // SDataPopup, revive offers, retry clocks and other dialogs alone.
        var popup=app.GetType("Ire.Popup");
        var speed=popup.Fields.Single(f=>f.Name=="deltaOpacity" && f.FieldType.MetadataType==MetadataType.Single);
        var fast=new MethodDefinition("UseResultFade",MethodAttributes.Family|MethodAttributes.HideBySig,app.TypeSystem.Void);
        popup.Methods.Add(fast);
        var emit=fast.Body.GetILProcessor();
        emit.Emit(OpCodes.Ldarg_0);
        emit.Emit(OpCodes.Ldc_R4,10f);
        emit.Emit(OpCodes.Stfld,speed);
        emit.Emit(OpCodes.Ret);
        var modes=new[]{"Crack","WorldBoss","Dungeon","Quest","Despair","BloodMemory","Plunder","Salvation"};
        foreach(string name in modes.SelectMany(s=>new[]{s+"Success",s+"Fail"}).Concat(new[]{"GuildRaidEnd"})){
            var fade=Method(name,"FadeIn",0);
            var fields=fade.DeclaringType.Fields;
            var il=fade.Body.GetILProcessor();
            var begin=fade.Body.Instructions.First();
            At(il,begin,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Call,fast));
            var banner=fields.Single(f=>f.Name=="clearTween"||f.Name=="failTween");
            At(il,begin,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldfld,banner));
            foreach(var field in new[]{"rewardTween","listTween","levelTween","is_levelup"}){
                var def=fields.SingleOrDefault(f=>f.Name==field);
                if(def==null) il.InsertBefore(begin,il.Create(field=="is_levelup"?OpCodes.Ldc_I4_0:OpCodes.Ldnull));
                else At(il,begin,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldfld,def));
            }
            il.InsertBefore(begin,il.Create(OpCodes.Call,Link("ResultTiming.Prepare")));
            ResultBurst(fade);
            if(fade.DeclaringType.Methods.Any(m=>m.Name=="ViewReward"))RevealTogether(name);
            if(fields.Any(f=>f.Name=="expTween")){
                var level=Method(name,"LevelUp",0);
                ResultBurst(level);
                var duration=level.Body.Instructions.Single(i=>i.OpCode==OpCodes.Ldstr && (string)i.Operand=="HideLevel").Next;
                if(duration.OpCode!=OpCodes.Ldc_R4 || (float)duration.Operand!=2f ||
                    ((MethodReference)duration.Next.Operand).Name!="Invoke")throw new Exception("Review "+name+" level banner");
                duration.Operand=.22f;
                var text=Method(name,"PlayTweenExpValue",0).Body.Instructions.Single(i=>
                    i.OpCode==OpCodes.Ldc_R4 && (float)i.Operand==.5f && ((MethodReference)i.Next.Operand).Name=="IncreaseNumber");
                text.Operand=.055f;
            }
        }
        var gold=ResultIterator("PlunderSuccess","IncreaseNumber").Body.Instructions;
        gold.Single(i=>i.OpCode==OpCodes.Ldc_R4 && (float)i.Operand==1f && i.Next.OpCode==OpCodes.Div).Operand=.16f;
        foreach(var name in new[]{"SalvationSuccess","SalvationFail"}){
            var delay=Method(name,"EndTween",0).Body.Instructions.Single(i=>
                i.OpCode==OpCodes.Ldc_R4 && (float)i.Operand==2f && i.Previous.OpCode==OpCodes.Ldstr &&
                (string)i.Previous.Operand=="EndReward");
            delay.Operand=.08f;
        }
    }

    static void Main(string[] args)
    {
        var resolver=new DefaultAssemblyResolver();
        resolver.AddSearchDirectory("/refs");
        resolver.AddSearchDirectory("/out");
        var opts=new ReaderParameters{AssemblyResolver=resolver,InMemory=true};
        app=ModuleDefinition.ReadModule("/refs/Assembly-CSharp.dll",opts);
        extension=ModuleDefinition.ReadModule("/out/IreExpansion.dll",opts);
        VictoryCountdown();
        ResultScreens();
        BindRiftRequests();
        WireMenuKeys();
        foreach(var hintType in new[]{"VirtualAttack","VirtualTrigger","VirtualItem","VirtualTargeting"})
            Attach(Method(hintType,"Start",0),"Gamepad.Hint",true);
        Attach(Method("SceneMgr","Awake",0),"Gamepad.Install",true);
        Attach(Method("UpdateGUI","OnGetInventory",1),"Gamepad.Ready",true);
        Attach(Method("UpdateGUI","GotoLogin",0),"Gamepad.Ready",true);
        Attach(Method("PlayerHUD","Update",0),"Gamepad.Menu",false);
        {
            var padUpdate=Method("VirtualPadBinding","Update",0);
            var il=padUpdate.Body.GetILProcessor();
            var first=padUpdate.Body.Instructions.First();
            il.InsertBefore(first,il.Create(OpCodes.Ldarg_0));
            foreach(var field in new[]{"gm","player","touch_command","guard_stance"}){
                At(il,first,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Ldfld,padUpdate.DeclaringType.Fields.Single(x=>x.Name==field)));
            }
            At(il,first,il.Create(OpCodes.Call,Link("Gamepad.Play")),il.Create(OpCodes.Brfalse,first),il.Create(OpCodes.Ret));
        }
        Step("SDataQuestMgr","Initialize");
        Step("Altar","NextDifficulty");
        Step("Altar","PreviousDifficulty");
        int n=0;
        foreach(string type in new[]{"ActorSpawner","NPCSpawner","PlayerSpawner","UnlimitedMonsterSpawner"}){
            foreach(var m in app.GetType("Ire."+type).Methods.Where(m=>m.HasBody)){
                var il=m.Body.GetILProcessor();
                var reads=m.Body.Instructions.Where(i=>i.Operand is MethodReference && ((MethodReference)i.Operand).Name=="get_QuestLevel").ToArray();
                foreach(var read in reads){
                    il.InsertAfter(read,il.Create(OpCodes.Call,Link("RiftDeck.SceneStep")));
                    ++n;
                }
            }
        }
        Console.WriteLine("Quest-level scene array guard sites "+n);
        if(n!=6)throw new Exception("Review scene spawner level accesses");
        var map=app.GetType("Ire.SceneMgr").Methods.Single(m=>m.Name=="LoadScene" && m.Parameters.Last().ParameterType.FullName=="System.String");
        Arg(map,"EditionMap.Scene",1,false);
        Arg(Method("Util","GetItemRarityFrame"),"RiftDeck.Frame",0,false);
        // Frame controls are pooled. A transition to an ordinary item must also
        // pass through the adapter to restore its original UI atlas.
        Arg(app.GetType("dfSprite").Methods.Single(m=>m.Name=="set_SpriteName"),"RarityFrames.Sprite",0,true);
        Arg(app.GetType("dfPanel").Methods.Single(m=>m.Name=="set_BackgroundSprite"),"RarityFrames.Panel",0,true);
        Arg(app.GetType("dfInteractiveBase").Methods.Single(m=>m.Name=="set_BackgroundSprite"),"RarityFrames.Button",0,true);
        // The stock rank-one Penitence preview hardcodes one unit.
        var memory=Method("BloodMemory","SetReward",1);
        var winner=memory.Body.Instructions.First(i=>i.Operand is MethodReference &&
                     ((MethodReference)i.Operand).Name=="SetRewardItem");
        if(winner.Previous.OpCode!=OpCodes.Ldc_I4_1)
            throw new InvalidOperationException("Unexpected Penitence prize");
        winner.Previous.OpCode=OpCodes.Ldc_I4;
        winner.Previous.Operand=20;
        Attach(Method("Mother","Awake",0),"Pilgrim.Formation",false);
        Attach(Method("MonsterController","Update",0),"Pilgrim.Tick",false);
        Arg(Method("MonsterController","NaviStart",3),"Pilgrim.Travel",1,true);
        {
            var updateMonster=Method("MonsterController","Update",0);
            var speedLoad=updateMonster.Body.Instructions.Single(ins=>ins.OpCode==OpCodes.Ldfld && ((FieldReference)ins.Operand).Name=="speed");
            var code=updateMonster.Body.GetILProcessor();
            At(code,speedLoad.Next,code.Create(OpCodes.Ldarg_0),code.Create(OpCodes.Call,Link("Pilgrim.Motion")));
        }
        Attach(Method("MonsterController","Reset",0),"BossDance.Attach",true);
        Attach(Method("MonsterController","Reset",0),"BossArt.Attach",true);
        // Intent starts anticipation. Action events drive contact frames,
        // including multi-hit skills. Return the original argument verbatim.
        Arg(Method("MonsterController","OnDamage",1),"BossArt.Exploit",0,true);
        Arg(Method("MoveController","CreateAction",1),"BossArt.Filter",0,true);
        Arg(Method("MoveController","Move",1),"BossArt.ClampMovement",0,true);
        Arg(Method("ActionBase","OnTriggerEnter",1),"BodyContact.Resolve",0,false);
        Arg(Method("ActionBase","OnTriggerStay",1),"BodyContact.Resolve",0,false);
        Arg(Method("MonsterController","SetCommand",3),"BossArt.Intent",1,true);
        foreach(string name in new[]{"PlayAction","StartBodyAction"}){
            var action=Method("MoveController",name,1);
            var il=action.Body.GetILProcessor();
            var contact=action.Body.Instructions.Single(i=>i.Operand is MethodReference &&
                ((MethodReference)i.Operand).Name=="CreateAction");
            At(il,contact,il.Create(OpCodes.Ldarg_0),il.Create(OpCodes.Call,Link("BossArt.Contact")));
        }
        Arg(Method("MonsterController","Attack",1),"BossDance.Sequence",0,true);
        Arg(Method("MonsterController","MoveTo"),"BossDance.Steer",0,true);
        AddJourneys();
        ConnectMot();
        CampaignHits();
        CampaignDecisions();
        ShortBodyWindows();
        CombatEffects();
        Workshop();
        EndgameLevels();
        var forge=Method("Barracks","ReforgingItem",0);
        var gate47=forge.Body.GetILProcessor();
        var start47=forge.Body.Instructions.First();
        At(gate47,start47,gate47.Create(OpCodes.Ldarg_0),gate47.Create(OpCodes.Call,Link("BonusForge.Open")),
            gate47.Create(OpCodes.Brfalse,start47),gate47.Create(OpCodes.Ret));
        // An enter or leave listener may close a menu during dispatch.
        // Unity's object comparison detects a destroyed native component
        // even when the tracker still holds a managed reference to it.
        foreach(string name in new[]{"OnMouseEnter","OnMouseLeave"}){
            var events=app.GetType("dfInteractiveBase").Methods.Single(m=>m.Name==name);
            var il48=events.Body.GetILProcessor();
            var hoverCode=events.Body.Instructions;
            var repaint=hoverCode.Single(i=>i.OpCode==OpCodes.Callvirt &&
                ((MethodReference)i.Operand).Name=="Invalidate");
            var self=repaint.Previous;
            if(self.OpCode!=OpCodes.Ldarg_0 || repaint.Next.OpCode!=OpCodes.Ret ||
               self.Previous.OpCode!=OpCodes.Call || ((MethodReference)self.Previous.Operand).Name!=name)
                throw new InvalidOperationException("dfGUI event changed");
            var alive=app.GetType("dfControl").Methods.Single(m=>m.Name=="OnMouseEnter")
                .Body.Instructions.Select(i=>i.Operand as MethodReference)
                .Single(fn=>fn!=null&&fn.Name=="op_Inequality"&&fn.DeclaringType.FullName=="UnityEngine.Object");
            At(il48,self,il48.Create(OpCodes.Ldarg_0),il48.Create(OpCodes.Ldnull),
                il48.Create(OpCodes.Call,alive),il48.Create(OpCodes.Brfalse,repaint.Next));
        }
        // The two Inventory skill tabs assemble skill points separately from
        // combat. Use their own item list (including a pending preview), then
        // apply the ring and armour bonuses before filtering active skills.
        foreach(string tabName in new[]{"SetPreviewSkills","ResetSkills"}){
            var tab=Method("PlayerSkillTabControl",tabName);
            var body48=tab.Body.Instructions;
            var list48=tab.Body.Variables[0];
            var points48=(FieldReference)body48.Single(i=>i.OpCode==OpCodes.Ldflda &&
                ((FieldReference)i.Operand).Name=="skills_point").Operand;
            var filter48=body48.Single(i=>i.OpCode==OpCodes.Newobj &&
                ((MethodReference)i.Operand).DeclaringType.FullName=="System.Collections.Generic.List`1<BMNet.SkillType>");
            if(list48.VariableType.FullName!="System.Collections.Generic.List`1<BMNet.InventoryData>" ||
               filter48.Previous.OpCode!=OpCodes.Blt)throw new InvalidOperationException("Skill list changed");
            var display48=tab.Body.GetILProcessor();
            At(display48,filter48,display48.Create(OpCodes.Ldloc,list48),display48.Create(OpCodes.Ldarg_0),
                display48.Create(OpCodes.Ldfld,points48),display48.Create(OpCodes.Call,Link("Attire.Adapt")));
        }
        ShardDisplay();
        var bonus48=Method("AbilityCalculator","GetSkillAbility",2);
        var limit48=bonus48.Body.GetILProcessor();
        foreach(var exit in bonus48.Body.Instructions.Where(x=>x.OpCode==OpCodes.Ret).ToArray()){
            exit.OpCode=OpCodes.Call;
            exit.Operand=Link("PowerLimit.Normalize");
            limit48.InsertAfter(exit,limit48.Create(OpCodes.Ret));
        }
        var gather=Method("AbilityCalculator","GetAbility",1);
        var skills47=gather.Body.Instructions.Single(x=>x.Operand is MethodReference&&
            ((MethodReference)x.Operand).Name=="GetSkillsAbility");
        var ail=gather.Body.GetILProcessor();
        var points47=new VariableDefinition(((MethodReference)skills47.Operand).Parameters[0].ParameterType);
        gather.Body.Variables.Add(points47);
        At(ail,skills47,ail.Create(OpCodes.Stloc,points47),ail.Create(OpCodes.Ldarg_0),
            ail.Create(OpCodes.Ldloc,points47),ail.Create(OpCodes.Call,Link("Attire.Adapt")),ail.Create(OpCodes.Ldloc,points47));
        IsolateEncounters();
        PreserveScrollPreview();
        foreach(string action in new[]{"ClickArena","OpenArenaServerList","GoToArena"}){
            var method=Method("CampMgr",action,0);
            method.Body=new MethodBody(method);
            var processor=method.Body.GetILProcessor();
            processor.Emit(OpCodes.Ldarg_0);
            processor.Emit(OpCodes.Call,Link("Gauntlet.OpenCamp"));
            processor.Emit(OpCodes.Ret);
        }
        var input=app.GetType("dfInputManager").Methods.Single(m=>m.Name=="Update");
        var ii=input.Body.GetILProcessor();
        var update= input.Body.Instructions.First();
        At(ii,update,ii.Create(OpCodes.Call,Link("Journey.Blocked")),ii.Create(OpCodes.Brfalse,update),ii.Create(OpCodes.Ret));
        var campUpdate=Method("CampMgr","Update",0);
        var ci=campUpdate.Body.GetILProcessor();
        var begin=campUpdate.Body.Instructions.First();
        At(ci,begin,ci.Create(OpCodes.Call,Link("Journey.Blocked")),ci.Create(OpCodes.Brfalse,begin),ci.Create(OpCodes.Ret));
        // Read-only Codex callers may share lists. The item panel needs
        // its own sortable copy and must retain a selected legacy item.
        int indexedCalls=0;
        foreach(var method in new[]{Method("CollectBooksMgr","ProcessingAlarm",2),
                                  Method("CollectBooksMgr","SortCollectionList",1),
                                  Method("comCollectList","Init",2)}){
            foreach(var instruction in method.Body.Instructions){
                var callee=instruction.Operand as MethodReference;
                if(callee==null || !callee.HasThis || callee.Parameters.Count!=1)continue;
                string lookup = callee.DeclaringType.Name=="SDataItemMgr" && callee.Name=="FindByGroup" ? "Candidates" :
                                callee.DeclaringType.Name=="InventoryMgr" && callee.Name=="GetOwnItemsByGroup" ? "Owned" : null;
                if(lookup==null)continue;
                var replacement=Link("BookView."+lookup);
                if(replacement.Parameters[0].ParameterType.FullName!=callee.DeclaringType.FullName ||
                   replacement.Parameters[1].ParameterType.FullName!=callee.Parameters[0].ParameterType.FullName ||
                   replacement.ReturnType.FullName!=callee.ReturnType.FullName)throw new Exception("Codex lookup signature");
                instruction.OpCode=OpCodes.Call;
                instruction.Operand=replacement;
                indexedCalls++;
            }
        }
        if(indexedCalls!=6)throw new Exception("Codex lookup count "+indexedCalls);
        {
            var grouping=Method("CollectBooksMgr","InitItemInfoGrouping",0);
            var il=grouping.Body.GetILProcessor();
            var lookup=grouping.Body.Instructions.Single(x=>x.Operand is MethodReference &&
                ((MethodReference)x.Operand).DeclaringType.Name=="SDataItemMgr" &&
                ((MethodReference)x.Operand).Name=="FindByGroup");
            var selected=grouping.DeclaringType.Fields.Single(f=>f.Name=="curSelectedItem");
            il.InsertBefore(lookup,il.Create(OpCodes.Ldarg_0));
            il.InsertBefore(lookup,il.Create(OpCodes.Ldfld,selected));
            lookup.OpCode=OpCodes.Call;
            lookup.Operand=Link("BookView.Browse");
        }
        foreach(var method in new[]{Method("SDataItemMgr","Initialize",1),Method("CollectBooksMgr","OnDestroy",0)}){
            var il=method.Body.GetILProcessor();
            il.InsertBefore(method.Body.Instructions.First(),il.Create(OpCodes.Call,Link("BookView.Invalidate")));
        }
        var renderRow=Method("controlCollectListScroll","SetScrollData",2);
        var guard=renderRow.Body.GetILProcessor();
        var original=renderRow.Body.Instructions.First();
        At(guard,original,guard.Create(OpCodes.Ldarg_0),guard.Create(OpCodes.Ldarg_1),guard.Create(OpCodes.Ldarg_2),
           guard.Create(OpCodes.Call,Link("BookView.ValidRow")),guard.Create(OpCodes.Brtrue,original),
           guard.Create(OpCodes.Ldc_I4_0),guard.Create(OpCodes.Ret));
        var initBook=Method("comCollectList","Init",2);
        var listIL=initBook.Body.GetILProcessor();
        foreach(var ret in initBook.Body.Instructions.Where(i=>i.OpCode==OpCodes.Ret).ToArray()){
            ret.OpCode=OpCodes.Ldarg_0;
            var row=listIL.Create(OpCodes.Ldarg_1);
            var show=listIL.Create(OpCodes.Call,Link("BookView.Variants"));
            listIL.InsertAfter(ret,row);listIL.InsertAfter(row,show);
            listIL.InsertAfter(show,listIL.Create(OpCodes.Ret));
        }
        // The old details panel has a fixed number of prefab rows. Carry
        // the computed level and count to the dynamic details table.
        {
            var open=Method("CollectBooksMgr","ClickBuffIcon",0);
            var editor=open.Body.GetILProcessor();
            var end=open.Body.Instructions.Single(i=>i.OpCode==OpCodes.Ret);
            end.OpCode=OpCodes.Ldarg_0;
            foreach(var fieldName in new[]{"nBuffLevel","nCollectBuffCount"}){
                editor.Append(editor.Create(OpCodes.Ldarg_0));
                editor.Append(editor.Create(OpCodes.Ldfld,open.DeclaringType.Fields.Single(f=>f.Name==fieldName)));
            }
            editor.Append(editor.Create(OpCodes.Call,Link("CodexTable.Open")));
            editor.Append(editor.Create(OpCodes.Ret));
        }
        // Buffs 308 through 312 follow the existing permanent Codex buffs in the two
        // restricted lists. Never route it through a temporary buff slot.
        foreach(string name in new[]{"PlayerSpawner","NetMatchMgr"}){
            var sw=Method(name,name=="PlayerSpawner"?"Spawn":"RPC_SpawnLocalPlayer").Body.Instructions.Single(i=>
                i.OpCode==OpCodes.Switch && ((Instruction[])i.Operand).Length==8 &&
                i.Previous.OpCode==OpCodes.Sub && (int)i.Previous.Previous.Operand==300);
            var labels=(Instruction[])sw.Operand;
            sw.Operand=labels.Concat(Enumerable.Repeat(labels[7],5)).ToArray();
        }
        Method("CampMgr","PlayCollectParticle").Body.Instructions.Single(i=>i.OpCode==OpCodes.Ldc_I4&&(int)i.Operand==307).Operand=312;
        PowerHooks();
        var depth=Method("CollectBooksMgr","GetCrackType",1);
        var ilDepth=depth.Body.GetILProcessor();
        foreach(var r in depth.Body.Instructions.Where(i=>i.OpCode==OpCodes.Ret).ToArray()){
            r.OpCode=OpCodes.Ldarg_1;
            var call=ilDepth.Create(OpCodes.Call,Link("BookView.Depth"));
            ilDepth.InsertAfter(r,call);
            ilDepth.InsertAfter(call,ilDepth.Create(OpCodes.Ret));
        }
        ReadinessLabels(Method("CrackSection","ViewCrackInfo"));
        ReadinessLabels(Method("WorldBossSection","Init",0));
        Attach(Method("WorldBossSection","Init",0),"WorldPager.Attach",true);
        var init=Method("CrackSection","Init",0);
        var proc=init.Body.GetILProcessor();
        var slots=init.Body.Instructions.Where(i=>i.Operand is MethodReference && ((MethodReference)i.Operand).Name=="set_StartTab").ToArray();
        foreach(var slot in slots)proc.InsertBefore(slot,proc.Create(OpCodes.Call,Link("RiftDeck.Restore")));
        Console.WriteLine("Menu restore sites "+slots.Length);
        if(slots.Length!=4)throw new Exception("Review tab restore");
        Attach(init,"RiftDeck.Open",false);
        var cards=Method("CrackTabControl","SetList",0);
        var body=cards.Body.Instructions;
        var cardIl=cards.Body.GetILProcessor();
        var art=body.Where(i=>i.OpCode==OpCodes.Ldstr && (string)i.Operand=="UI/Crack/").ToArray();
        if(art.Length!=2)throw new Exception("Review card portrait loading");
        foreach(var prefix in art){
            var portraitPath=body.Skip(body.IndexOf(prefix)).Take(18).First(i=>i.OpCode==OpCodes.Call &&
                ((MethodReference)i.Operand).Name=="AppendString");
            cardIl.InsertAfter(portraitPath,cardIl.Create(OpCodes.Call,Link("BossPortrait.Path")));
        }
        // Texture references are shared by stock monster archetypes. Select
        // the edition portrait by actual encounter after the resource lookup.
        int replaced=0;
        foreach (var control in new[]{cards, Method("CrackSection","ViewCrackInfo"),Method("WorldBossSection","Init",0),Method("DespairGuide","Init",3)}) {
            var monster=control.Body.Variables.First(v=>v.VariableType.FullName=="Ire.SDataMonster");
            var il=control.Body.GetILProcessor();
            var sites=control.Body.Instructions.Where(i=>i.Operand is MethodReference &&
                ((MethodReference)i.Operand).DeclaringType.Name=="dfTextureSprite" &&
                ((MethodReference)i.Operand).Name=="set_Texture").ToArray();
            if(sites.Length!=(control==cards?2:1))throw new Exception("Review texture assignments in "+control.FullName);
            foreach(var site in sites) {
                var setter=(MethodReference)site.Operand;
                if (setter.Parameters[0].ParameterType.FullName!=Link("BossPortrait.For").ReturnType.FullName)
                    throw new Exception("Review "+setter.FullName);
                At(il,site,il.Create(OpCodes.Ldloc,monster),il.Create(OpCodes.Call,Link(control==cards?"BossPortrait.Card":"BossPortrait.For")));
                At(il,site,il.Create(OpCodes.Ldloc,monster));
                site.OpCode=OpCodes.Call;site.Operand=Link("ShadowTone.Bind");
                replaced++;
            }
        }
        Console.WriteLine("Boss portraits "+replaced);
        Attach(cards,"RiftDeck.Enter",false);
        string path="/out/Assembly-CSharp.dll";
        LocalPlatform.Apply(app,extension);
        app.Write(path);
        var result=ModuleDefinition.ReadModule(path,opts);
        if(!result.AssemblyReferences.Any(x=>x.Name=="IreExpansion")) throw new Exception("No references to edition");
        Console.WriteLine("Client references ready");
    }
}
