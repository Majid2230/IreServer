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
    static void Step(string type,string name)
    {
        var m=Method(type,name);
        var five=m.Body.Instructions.Single(i=>i.OpCode==OpCodes.Ldc_I4_5);
        five.OpCode=OpCodes.Ldc_I4_6;
    }
    static void Main(string[] args)
    {
        var resolver=new DefaultAssemblyResolver();
        resolver.AddSearchDirectory("/refs");
        resolver.AddSearchDirectory("/out");
        var opts=new ReaderParameters{AssemblyResolver=resolver,InMemory=true};
        app=ModuleDefinition.ReadModule("/refs/Assembly-CSharp.dll",opts);
        extension=ModuleDefinition.ReadModule("/out/IreExpansion.dll",opts);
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
        Attach(Method("MonsterController","Reset",0),"BossDance.Attach",true);
        Arg(Method("MonsterController","Attack",1),"BossDance.Sequence",0,true);
        Arg(Method("MonsterController","MoveTo"),"BossDance.Steer",0,true);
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
        Attach(cards,"RiftDeck.Enter",false);
        string path="/out/Assembly-CSharp.dll";
        LocalPlatform.Apply(app,extension);
        app.Write(path);
        var result=ModuleDefinition.ReadModule(path,opts);
        if(!result.AssemblyReferences.Any(x=>x.Name=="IreExpansion")) throw new Exception("No references to edition");
        Console.WriteLine("Client references ready");
    }
}
