// Stand-ins for the original controller and physics API. Only for desktop tests.
using System;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;
using UnityEngine;
namespace UnityEngine
{
    public struct Vector3
    {
        public float x,y,z;
        public Vector3(float x,float y,float z){this.x=x;this.y=y;this.z=z;}
        public static Vector3 up {get{return new Vector3(0,1,0);}}
        public static Vector3 operator -(Vector3 a){return a*(-1);}
        public static Vector3 operator -(Vector3 a,Vector3 b){return a+(-b);}
        public static Vector3 operator +(Vector3 a,Vector3 b){return new Vector3(a.x+b.x,a.y+b.y,a.z+b.z);}
        public static Vector3 operator *(Vector3 a,float n){return new Vector3(a.x*n,a.y*n,a.z*n);}
        public static float Dot(Vector3 a,Vector3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}
        public static Vector3 Min(Vector3 a,Vector3 b){return new Vector3(Math.Min(a.x,b.x),Math.Min(a.y,b.y),Math.Min(a.z,b.z));}
        public static Vector3 Max(Vector3 a,Vector3 b){return new Vector3(Math.Max(a.x,b.x),Math.Max(a.y,b.y),Math.Max(a.z,b.z));}
        public static Vector3 Scale(Vector3 a,Vector3 b){return new Vector3(a.x*b.x,a.y*b.y,a.z*b.z);}
        public float sqrMagnitude{get{return Dot(this,this);}}
        public float magnitude{get{return (float)Math.Sqrt(sqrMagnitude);}}
    }
    public struct Quaternion
    {
        public float angle;
        public static Quaternion Inverse(Quaternion q){return new Quaternion{angle=-q.angle};}
        public static Vector3 operator *(Quaternion q,Vector3 a){
            float x=(float)Math.Cos(q.angle),z=(float)Math.Sin(q.angle);
            return new Vector3(x*a.x-z*a.z,a.y,z*a.x+x*a.z);
        }
    }
    public static class Mathf {public static float Abs(float n){return Math.Abs(n);}public static float Max(float a,float b){return Math.Max(a,b);}}
    public class GameObject {public bool activeInHierarchy=true;public int layer=12;}
    public class Transform {
        public Vector3 position,lossyScale=new Vector3(1,1,1);
        public Quaternion rotation;
        public Vector3 TransformPoint(Vector3 p){return position+rotation*Vector3.Scale(p,lossyScale);}
    }
    public class Collider {
        public GameObject gameObject=new GameObject();
        public Transform transform=new Transform();
        public bool enabled=true,isTrigger;
        public object actor;
        public T GetComponent<T>() where T:class{return actor as T;}
    }
    public class CharacterController : Collider { public Vector3 center;public float radius=.25f,height=2; }
    public class BoxCollider : Collider { public Vector3 center,size=new Vector3(1,1,1); }
    public static class LayerMask {public static int NameToLayer(string s){return s=="projectile"?12:-1;}}
    public static class Physics {
        public static Collider[] items;
        public static Collider[] OverlapSphere(Vector3 p,float r,int mask){return items;}
    }
}
namespace Ire
{
    public class HP {public bool IsAlive=true,IsInvincible;}
    public class Animation {public bool hidden;public bool IsUntouchable(){return hidden;}}
    public class MoveController {
        public bool isActiveAndEnabled=true,remote,IsBackAttacking,IsPartAttacking;
        public HP HP=new HP();
        public bool IsNetPlayer(){return remote;}
        public SDataAffect effect=new SDataAffect();
        public SDataAffect GetAffect(string s){return effect;}
        public int GetHostileLayers(){return this is MonsterController?1<<9:15<<26;}
        public Animation CharacterAnimation=new Animation();
        public CharacterController CharacterController=new CharacterController();
    }
    public class PlayerController:MoveController {
        public PlayerController(){CharacterController.gameObject.layer=9;}
    }
    public class MonsterController:MoveController {
        public bool phase;
        public MonsterController(){CharacterController.actor=this;CharacterController.gameObject.layer=26;}
    }
    public static class BossArt {public static bool PhaseGuard(MonsterController m){return m.phase;}}
    public static class BodyContact {public static Collider Resolve(Collider c){return c;}}
    public enum Target{ToEnemy,ToMe}
    public enum ActionType{Body,Shot}
    public enum AffectType{Damage,Healing}
    public class SDataAction {public string Name,AffectName="Attack";public Target Target;public ActionType Type;}
    public class SDataAffect {public AffectType Type;public int NumDot=1;}
    public class GameMgr {
        public enum GameProcess{Play,Pause}
        public GameProcess CurProcess;
        public PlayerController LocalPlayer;
        public bool IsSuspend;
    }
    public class PrologueMgr:GameMgr{}
    public class NetMatchMgr:GameMgr{}
    public static class Attire {public static GameMgr CurrentGame;}
    class TestBodyWindow
    {
        static int checks;
        static void Require(bool ok,string msg){checks++;if(!ok)throw new Exception(msg);}
        static PlayerController p;
        static MonsterController m;
        static CharacterController cc;
        static BoxCollider b;
        static SDataAction data;
        static void Trial(string name,Action setup,int expected=0){
            p=new PlayerController();m=new MonsterController();cc=m.CharacterController;
            b=new BoxCollider{isTrigger=true};data=new SDataAction();
            Attire.CurrentGame=new GameMgr{LocalPlayer=p};
            Physics.items=new Collider[]{cc};setup();
            int actual=0;
            BodyWindow.Sample(p,data,b,p.GetHostileLayers()|(1<<17),c=>actual++);
            Require(actual==expected,name+" got "+actual);
        }
        static void Routing(){
            Trial("intersecting",()=>{},1);
            Trial("miss",()=>cc.transform.position=new Vector3(.75001f,0,0));
            Trial("corner outside rounded capsule",()=>cc.transform.position=new Vector3(.71f,0,.71f));
            Trial("cap inside",()=>cc.transform.position=new Vector3(0,1.49f,0),1);
            Trial("cap outside",()=>cc.transform.position=new Vector3(0,1.51f,0));
            Trial("offset mirrored weapon",()=>{b.center=new Vector3(-.635f,0,0);b.size=new Vector3(2.3f,1,1);b.transform.lossyScale=new Vector3(-2,1,1);cc.transform.position=new Vector3(3.75f,0,0);},1);
            Trial("rotated edge",()=>{b.transform.rotation.angle=(float)(Math.PI/2);b.size=new Vector3(6,1,.1f);cc.transform.position=new Vector3(.301f,0,0);});
            Trial("rotated inside",()=>{b.transform.rotation.angle=(float)(Math.PI/2);b.size=new Vector3(6,1,.1f);cc.transform.position=new Vector3(.299f,0,2);},1);
            Trial("target center",()=>cc.center=new Vector3(0,4,0));
            Trial("scaled target",()=>{cc.transform.lossyScale=new Vector3(1,2,2);cc.transform.position=new Vector3(.99f,0,0);},1);
            Trial("two eligible",()=>Physics.items=new Collider[]{cc,new MonsterController().CharacterController},2);
            Trial("trigger",()=>cc.isTrigger=true);
            Trial("wrong layer",()=>cc.gameObject.layer=17);
            Trial("inactive",()=>cc.gameObject.activeInHierarchy=false);
            Trial("disabled",()=>cc.enabled=false);
            Trial("other body",()=>cc.actor=new MonsterController());
            Trial("decoy",()=>Physics.items=new Collider[]{new Collider()});
            Trial("not projectile",()=>b.gameObject.layer=13);
            Trial("disabled weapon",()=>b.enabled=false);
            Trial("not trigger",()=>b.isTrigger=false);
            Trial("dead",()=>m.HP.IsAlive=false);
            Trial("protected",()=>m.HP.IsInvincible=true);
            Trial("phase",()=>m.phase=true);
            Trial("untouchable",()=>m.CharacterAnimation.hidden=true);
            Trial("finisher",()=>m.IsPartAttacking=true);
            Trial("back attack",()=>p.IsBackAttacking=true);
            Trial("remote",()=>p.remote=true);
            Trial("other player",()=>Attire.CurrentGame.LocalPlayer=new PlayerController());
            Trial("suspended",()=>Attire.CurrentGame.IsSuspend=true);
            Trial("paused",()=>Attire.CurrentGame.CurProcess=GameMgr.GameProcess.Pause);
            Trial("prologue",()=>Attire.CurrentGame=new PrologueMgr{LocalPlayer=p});
            Trial("net",()=>Attire.CurrentGame=new NetMatchMgr{LocalPlayer=p});
            Trial("self",()=>data.Target=Target.ToMe);
            Trial("projectile",()=>data.Type=ActionType.Shot);
            Trial("status",()=>p.effect.Type=AffectType.Healing);
            Trial("dot",()=>p.effect.NumDot=2);
        }
        static double Distance(double t,Vector3 c,Vector3 a,Vector3 h){
            double x=Math.Max(0,Math.Abs(c.x+t*a.x)-h.x);
            double y=Math.Max(0,Math.Abs(c.y+t*a.y)-h.y);
            double z=Math.Max(0,Math.Abs(c.z+t*a.z)-h.z);
            return x*x+y*y+z*z;
        }
        static void Geometry(){
            var random=new Random(455);
            Func<float> r=()=>4f*(float)random.NextDouble()-2;
            for(int i=0;i<20000;i++){
                var c=new Vector3(r(),r(),r());
                var a=new Vector3(r(),r(),r());
                var h=new Vector3(Math.Abs(r()),Math.Abs(r()),Math.Abs(r()));
                float radius=.01f+Math.Abs(r()*.5f);
                double l=-1,u=1;
                for(int k=0;k<70;k++){
                    double s=(2*l+u)/3,t=(l+2*u)/3;
                    if(Distance(s,c,a,h)<Distance(t,c,a,h))u=t;else l=s;
                }
                bool oracle=Distance((l+u)*.5,c,a,h)<=radius*radius;
                Require(BodyWindow.Touches(c,a,h,radius)==oracle,"distance "+i);
            }
        }
        static void Hooks(){
            var game=ModuleDefinition.ReadModule("/out/Assembly-CSharp.dll");
            Func<string,string,MethodDefinition> method=(t,n)=>game.GetType("Ire."+t).Methods.Single(m=>m.Name==n);
            var tick=method("BodyAction","FixedUpdate").Body.Instructions;
            Require(tick.Count==4&&tick[1].OpCode==OpCodes.Ldc_I4_1&&((FieldReference)tick[2].Operand).Name=="irePhysicsTick","physics marker");
            var armed=game.GetTypes().SelectMany(t=>t.Methods).Where(m=>m.HasBody&&m.Body.Instructions.Any(i=>i.OpCode==OpCodes.Stfld&&((FieldReference)i.Operand).Name=="ireWindowEnded"&&i.Previous.OpCode==OpCodes.Ldc_I4_1)).Single();
            Require(armed==method("MoveController","EndBodyAction"),"only normal end events");
            var code=method("BodyAction","Destroy").Body.Instructions;
            var invoke=code.Single(i=>i.Operand is MethodReference&&((MethodReference)i.Operand).Name=="Sample");
            Require(invoke.Previous.OpCode==OpCodes.Newobj&&invoke.Previous.Previous.OpCode==OpCodes.Ldftn&&invoke.Previous.Previous.Operand==method("ActionBase","OnHit"),"native callback");
            Require(code.Single(i=>i.OpCode==OpCodes.Brtrue&&((FieldReference)i.Previous.Operand).Name=="irePhysicsTick").Operand==invoke.Next,"skip sampled");
            Require(code.Single(i=>i.OpCode==OpCodes.Brfalse&&((FieldReference)i.Previous.Operand).Name=="ireWindowEnded").Operand==invoke.Next,"skip cancellation");
            Require(invoke.Next.Next.Operand==method("ActionBase","Destroy"),"before native cleanup");
            var onHit=method("ActionBase","OnHit").Body.Instructions;
            Require(onHit.Any(i=>i.Operand is MethodReference&&((MethodReference)i.Operand).Name=="Contains")&&onHit.Any(i=>i.Operand==method("ActionBase","ApplyAffect")),"original victim list and affect path");
        }
        public static void Main(){
            Hooks();Routing();Geometry();
            foreach (string key in new[]{"Faint_EliteBoss_001_Chain","Faint_EliteBoss_001_Handle"}){
                p=new PlayerController();m=new MonsterController();b=new BoxCollider{isTrigger=true};
                Attire.CurrentGame=new GameMgr{LocalPlayer=p};data=new SDataAction{Name=key};
                int hits=0;
                Action sample=()=>BodyWindow.Sample(m,data,b,1<<9,c=>{Require(c==p.CharacterController,"hero");hits++;});
                sample();Require(hits==1,"contact");
                p.HP.IsInvincible=true;sample();p.HP.IsInvincible=false;
                p.CharacterAnimation.hidden=true;sample();p.CharacterAnimation.hidden=false;
                m.phase=true;sample();m.phase=false;
                p.CharacterController.transform.position=new Vector3(1.1f,0,0);sample();
                p.CharacterController.transform.position=new Vector3();
                data.Name=key+"Other";sample();
                Require(hits==1,"iframe/phase/shape/key");
            }
            Console.WriteLine("Body window checks passed "+checks);
        }
    }
}
