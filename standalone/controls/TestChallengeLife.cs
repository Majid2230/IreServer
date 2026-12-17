// Host test. Exercise the real observer with a minimal scene and verify the
// lethal-hit branch in the linked Unity assembly. No APK or save is needed.
using System;
using System.Linq;
using System.Reflection;
using Mono.Cecil;
using Mono.Cecil.Cil;
using UnityEngine;

namespace UnityEngine {
    public class MonoBehaviour {
        public Transform transform=new Transform();
        public object gameObject=new object();
        protected void Destroy(object v) {}
    }
    public class Transform { public Vector3 position; public Quaternion rotation; }
    public class Material {}
    public class Color { public Color(float r,float g,float b,float a) {} }
    public class LineRenderer {
        public void SetWidth(float x,float y) {}
        public void SetPosition(int i,Vector3 v) {}
    }
    public class Vector3 { public Vector3(float x,float y,float z) {} }
    public class Quaternion { public static Quaternion Euler(float x,float y,float z){return null;} }
    public static class Mathf {
        public const float PI=(float)Math.PI;
        public static float Min(float x,float y){return Math.Min(x,y);}
        public static float Max(float x,float y){return Math.Max(x,y);}
        public static float Cos(float a){return (float)Math.Cos(a);}
        public static float Sin(float a){return (float)Math.Sin(a);}
    }
    public static class Time { public static float unscaledDeltaTime=.5f,time=0f; }
}
namespace Ire {
    public class HP {
        public float health=1001,maxHealth=1001,extra,protection;
        public bool IsAlive { get {return health>0;} }
        public void Invincible(float seconds){protection=seconds;}
    }
    class PlayerController:MonoBehaviour { public HP HP=new HP(); }
    class InGameData {}
    class GameMgr {
        public enum GameProcess {Play,Pause,End,WaitEnd}
        public static InGameData game_data;
        public GameProcess CurProcess=GameProcess.Play;
        public bool IsSuspend;
        public PlayerController LocalPlayer=new PlayerController();
        public int ended,failed;
        public void FailQuest(){failed++;CurProcess=GameProcess.End;}
        public void EndPlayerDie(){ended++;CurProcess=GameProcess.End;}
    }
    class NormalQuestMgr:GameMgr {}
    static class Attire {public static GameMgr CurrentGame;}
    static class Util {public static GameMgr GetGameManager(){return Attire.CurrentGame;}}
    static class Gauntlet {public static bool Playing=true;public static bool Fighting(){return Playing;}}
    class Button {public string Text;public bool IsEnabled=true;}
    class PlayerHUD {public static PlayerHUD Instance=new QuestHUD();}
    class QuestHUD:PlayerHUD {
        public Button scene_name=new Button();
        public string toast;
        public void AddToast(string text){toast=text;}
    }
    class QuestSuccess { public Button retry=new Button(),next=new Button(); }
    class QuestFail { public Button retry=new Button(); }
    static class PopupMgr {public static object curPopup;}
    static class CombatView {
        public static Material Glow(){return null;}
        public static LineRenderer Ribbon(Transform root,Material mat,int count,float width,Color hue){return null;}
    }

    class TestChallengeLife {
        static int checks;
        static void Expect(bool ok,string msg){if(!ok)throw new Exception(msg);checks++;}
        static GauntletBattle fight;
        static NormalQuestMgr game;
        static HP Start(int initial=1000){
            GameMgr.game_data=new InGameData();
            Attire.CurrentGame=game=new NormalQuestMgr();
            fight=new GauntletBattle();
            fight.Configure(initial,0,"Test");
            Step(1);
            return game.LocalPlayer.HP;
        }
        static void Call(GauntletBattle target,string name){
            typeof(GauntletBattle).GetMethod(name,BindingFlags.NonPublic|BindingFlags.Instance).Invoke(target,null);
        }
        static void Step(int seconds){for(int i=0;i<2*seconds;i++)Call(fight,"Update");}
        // Mirror the post-subtraction sequence whose ordering is checked below.
        static void Fatal(HP hp){
            hp.health=-123;
            GauntletBattle.Arm(hp,ref hp.extra);
            if(hp.extra>0){
                hp.health=Math.Min(hp.maxHealth,hp.extra);
                hp.extra=-1;
                GauntletBattle.Recovered(hp);
            }else hp.health=0;
        }
        static void CheckLink(){
            using(var asm=ModuleDefinition.ReadModule("/out/Assembly-CSharp.dll")){
                var hp=asm.GetType("Ire.HP");
                var body=hp.Methods.Single(m=>m.Name=="OnDamage").Body.Instructions;
                Func<string,Instruction> invoke=name=>body.Single(i=>i.Operand is MethodReference &&
                    ((MethodReference)i.Operand).FullName.Contains(name+"("));
                var arm=invoke("GauntletBattle::Arm");
                var used=invoke("MoveController::UseExtraLife");
                var back=invoke("GauntletBattle::Recovered");
                var death=invoke("HP::OnDie");
                Expect(arm.Previous.OpCode==OpCodes.Ldflda &&
                    arm.Previous.Operand==hp.Fields.Single(f=>f.Name=="extraLife"),"life field");
                Expect(arm.Next.Next.OpCode==OpCodes.Ldfld && arm.Next.Next.Operand==arm.Previous.Operand,"read after arm");
                Expect(invoke("ForgottenEffects::RecordDamage").Offset<arm.Offset,"original damage");
                Expect(arm.Offset<used.Offset && used.Next.Next==back && back.Offset<death.Offset,"native recovery ordering");
                Expect(!hp.Methods.Single(m=>m.Name=="KillMySelf").Body.Instructions.Any(i=>
                    i.Operand is MethodReference && ((MethodReference)i.Operand).DeclaringType.Name=="GauntletBattle"),"timeout bypass");
            }
        }
        static void Main(){
            CheckLink();
            foreach(int initial in new[]{1000,650,150,1}){
                var hp=Start(initial);
                Expect(hp.IsAlive && hp.health<=hp.maxHealth,"initial carry");
                var foe=new HP();Fatal(foe);Expect(!foe.IsAlive && foe.extra==0,"enemy");

                GauntletBattle.Arm(hp,ref hp.extra);Expect(hp.extra==0,"nonfatal");
                Fatal(hp);
                Expect(hp.health==500.5f && hp.extra==-1 && hp.protection==1.5f,"half of maximum");
                Expect(((QuestHUD)PlayerHUD.Instance).toast=="Revived at 50% HP","toast");
                Step(12);Expect(game.ended==0,"alive");
                hp.protection=0; Fatal(hp);Expect(!hp.IsAlive && hp.protection==0,"no repeat");
                Step(8);Expect(game.ended==0,"wait for animation");
                game.CurProcess=GameMgr.GameProcess.Pause;Step(15);Expect(game.ended==0,"paused");
                game.CurProcess=GameMgr.GameProcess.Play;Step(1);Expect(game.ended==1,"missing callback");
                Step(10);Expect(game.ended==1,"no duplicate");
            }
            HP h=Start();game.IsSuspend=true;Fatal(h);Expect(!h.IsAlive,"suspended");
            h=Start();h.extra=201;Fatal(h);Expect(h.health==201 && h.protection==0,"earned life first");
            Fatal(h);Expect(h.health==500.5f,"earned life preserves free charge");
            Fatal(h);game.EndPlayerDie();Step(20);Expect(game.ended==1,"normal callback");
            h=Start();h.health=0;Step(4);game.LocalPlayer=null;Step(6);Expect(game.ended==1,"despawn");
            h=Start();game.CurProcess=GameMgr.GameProcess.WaitEnd;Step(15);
            Expect(game.ended==0 && game.failed==0,"living victor");
            h=Start();h.health=0;game.CurProcess=GameMgr.GameProcess.WaitEnd;Step(15);
            Expect(game.failed==1 && game.ended==0,"no false victory on a double knockout");
            h=Start();h.health=0;Step(1);game.LocalPlayer=null;game.CurProcess=GameMgr.GameProcess.WaitEnd;Step(1);
            Expect(game.failed==1,"despawn during result transition");
            h=Start();h.health=0;Time.unscaledDeltaTime=30f;Step(1);Time.unscaledDeltaTime=.5f;
            Expect(game.ended==0,"app resume cannot skip animation");
            h=Start();h.health=0;Step(7);h.health=12;Step(1);h.health=0;Step(4);Expect(game.ended==0,"reset delay");
            var previous=fight;h=Start();Call(previous,"OnDestroy");Fatal(h);Expect(h.health==500.5f,"new fight");
            h=Start();Gauntlet.Playing=false;Fatal(h);Expect(h.health==0,"campaign");Gauntlet.Playing=true;
            h=Start();Attire.CurrentGame=new GameMgr();Fatal(h);Expect(h.health==0,"different manager");
            h=Start();GameMgr.game_data=new InGameData();Fatal(h);Expect(h.health==0,"mission changed");
            h=Start();var fail=new QuestFail();PopupMgr.curPopup=fail;game.LocalPlayer=null;Step(1);Expect(!fail.retry.IsEnabled,"no story retry");
            Call(fight,"OnDestroy");Fatal(h);Expect(h.health==0,"observer gone");
            Console.WriteLine("Challenge life checks passed: "+checks);
        }
    }
}
