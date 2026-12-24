// Exercise the production phase driver in deterministic controller lifecycles.
using System;
using Ire;
namespace UnityEngine {
    public class GameObject {
        public T AddComponent<T>()where T:new(){return new T();}
    }
    public class MonoBehaviour {
        public GameObject gameObject=new GameObject();
        public Transform transform=new Transform();
        public bool enabled=true;
        public bool isActiveAndEnabled {get{return enabled;}}
        public void Destroy(object any){}
    }
    public static class Debug{
        public static void LogWarning(string message){throw new Exception(message);}
        public static void Log(string message){}
    }
    public class Material{}
    public class LineRenderer:MonoBehaviour {
        public bool useWorldSpace;
        public void SetColors(Color a,Color b){}
        public void SetPosition(int j,Vector3 pos){}
    }
    public struct Color{
        public Color(float r,float g,float b,float a){}
        public static Color red;
    }
    public static class Random{
        public static int draw;
        public static int Range(int a,int b){return draw;}
        public static float Range(float a,float b){return (a+b)*.5f;}
    }
    public struct Vector3 {
        public float y,x;
        public Vector3(float x,float y,float z){this.x=x;this.y=y;}
        public float sqrMagnitude{get{return x*x;}}
        public static Vector3 up;
        public static Vector3 operator +(Vector3 a,Vector3 b){return new Vector3(a.x+b.x,0,0);}
        public static Vector3 operator -(Vector3 a,Vector3 b){return new Vector3(a.x-b.x,0,0);}
        public static Vector3 operator *(Vector3 a,float b){return new Vector3(a.x*b,0,0);}
    }
    public class Quaternion {
        public static Quaternion LookRotation(Vector3 dir){return null;}
    }
    public class Transform {public Vector3 position;public Quaternion rotation;}
    public static class Mathf {
        public static float Sin(float x){return (float)Math.Sin(x);}
        public static float Cos(float x){return (float)Math.Cos(x);}
        public static float Max(float x,float y){return Math.Max(x,y);}
    }
    public static class Time {public static float deltaTime=1f/60, time;}
    public struct AnimatorStateInfo{public int fullPathHash;public float normalizedTime,length;}
    public class Animator {
        public bool isActiveAndEnabled=true, fail;
        public float speed=1;
        public AnimatorStateInfo state=new AnimatorStateInfo{length=2};
        public bool IsInTransition(int layer){return false;}
        public AnimatorStateInfo GetCurrentAnimatorStateInfo(int layer){return state;}
        public AnimatorStateInfo GetNextAnimatorStateInfo(int layer){return state;}
        public void CrossFade(int hash,float blend,int layer,float at){
            if(!fail){state.fullPathHash=hash;state.normalizedTime=at;}
        }
    }
}
namespace Ire {
    using UnityEngine;
    public class HP{public bool IsAlive=true;public float NormalizedHP=1;}
    public class MoveController:MonoBehaviour{
        public HP HP=new HP();
        public Transform CachedTransform=new Transform();
        public bool IsTargetable(){return true;}
    }
    public class FakeAnimator {
        public Animator a=new Animator();
        public T GetComponent<T>()where T:class{return a as T;}
        public void ClearAll(){}
        public bool IsNeutral(){return a.state.fullPathHash==0;}
    }
    public class Behavior {
        public bool IsPaused;
        public void pauseBehavior(bool value){IsPaused=true;}
        public void resumeBehavior(bool value){IsPaused=false;}
    }
    public enum AbnormalType{Stun,Explosion}
    public class Status {
        public bool IsGroggy,stun;
        public bool IsAbnormalActivate(AbnormalType type){return stun;}
    }
    public class MonsterController:MoveController{
        public int MonsterIndex;
        public bool IsFalling,IsPartAttacking,IsBackAttacking;
        public float DetectDistance=10000;
        public FakeAnimator CharacterAnimation=new FakeAnimator();
        public Behavior behaviorTree=new Behavior();
        public Status Status=new Status();
        public System.Collections.Generic.Queue<int> commandQueue=new System.Collections.Generic.Queue<int>();
        public RiftDance dance=new RiftDance();
        public T GetComponent<T>()where T:class{return dance as T;}
    }
    public class GameMgr{
        public enum GameProcess{Play}
        public bool IsSuspend;
        public int Index;
        public GameProcess CurProcess;
        public static GameMgr game_data;
        public MoveController LocalPlayer=new MoveController();
    }
    public class TimeCrackMgr:GameMgr{}
    public class GuildRaidMgr:GameMgr{}
    public class Attire{public static GameMgr CurrentGame;}
    public class Gauntlet{public static bool Fighting(){return false;}}
    public class CombatView{
        public static Material Glow(){return new Material();}
        public static LineRenderer Ribbon(Transform t,Material m,int n,float f,Color c){return new LineRenderer();}
    }
    public static class ReturnEncounter {
        public static bool echo;
        public static bool EchoLive(MonsterController m){return echo;}
    }
    class DanceTest {
        static int n,played;
        static MonsterController m;
        static GameMgr g;
        static Animator a;
        static void Check(bool test){n++;if(!test)throw new Exception("Dance check "+n+" id "+m.MonsterIndex);}
        static void Step(float dt){
            Time.deltaTime=dt;
            Time.time+=dt;
            if(m.dance.enabled)typeof(RiftDance).GetMethod("LateUpdate",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic).Invoke(m.dance,null);
        }
        static void Setup(int id,int card){
            g=card==175508?(GameMgr)new GuildRaidMgr():new TimeCrackMgr();
            g.Index=card;GameMgr.game_data=Attire.CurrentGame=g;
            m=new MonsterController{MonsterIndex=id};
            g.LocalPlayer.CachedTransform.position=new Vector3(2,0,0);
            a=m.CharacterAnimation.a;
            RiftDance.Bind(m);
        }
        static void Phase(){
            Step(.02f);Check(!m.behaviorTree.IsPaused && !RiftDance.Protected(m));
            m.HP.NormalizedHP=.55f;
            a.state.fullPathHash=123;
            Step(1);Check(!RiftDance.Protected(m));
            a.state.fullPathHash=0;
            Step(.1f);Check(RiftDance.Protected(m)&&m.behaviorTree.IsPaused&&a.state.fullPathHash==RiftPatterns.Wake);
            g.IsSuspend=true;Step(12);Check(RiftDance.Protected(m));g.IsSuspend=false;
            Step(.3f);a.state.normalizedTime=1;
            Step(.05f);Check(!RiftDance.Protected(m)&&m.dance.Enraged&&!m.behaviorTree.IsPaused);
            a.state.fullPathHash=0;
        }
        static void Main(){
            int[] actors={183510,183511,183512,183531,183547,183548};
            int[] rooms={175310,175311,175312,175411,175507,175508};
            for(int i=0;i<actors.Length;i++){
                int id=actors[i],card=rooms[i];
                Setup(id,20006);Check(!m.dance.enabled);
                Setup(id,175103);Check(!m.dance.enabled);
                for(int draw=0;draw<(id==183548?1:3);draw++){
                    UnityEngine.Random.draw=draw;
                    Setup(id,card);
                    if(RiftPatterns.HasPhase(id))Phase();
                    if(id==183548){ReturnEncounter.echo=true;Step(6);Check(!RiftDance.Busy(m));ReturnEncounter.echo=false;}
                    Step(5);
                    int seq=RiftPatterns.Choose(id,0,draw);
                    while(seq>0){
                        int expected=RiftPatterns.Next(id,ref seq);
                        Check(RiftDance.Busy(m)&&!RiftDance.Protected(m)&&a.state.fullPathHash==expected);
                        var b=RiftPatterns.Timing(id,expected,true);
                        Step(.05f);a.state.normalizedTime=b.RecoverAt/b.Duration;
                        Step(.05f);Check(a.state.fullPathHash==expected);
                        a.state.normalizedTime=(b.RecoverAt+.19f)/b.Duration;
                        Step(.05f);
                    }
                    a.state.fullPathHash=0;Step(.1f);Check(!RiftDance.Busy(m)&&!m.behaviorTree.IsPaused);
                    Step(.25f);Check(!RiftDance.Busy(m));played++;
                }
                for(int fault=0;fault<8;fault++){
                    Setup(id,card);if(RiftPatterns.HasPhase(id))Phase();
                    Step(5);Step(.1f);Check(RiftDance.Busy(m));
                    switch(fault){
                    case 0:m.Status.IsGroggy=true;break;
                    case 1:m.Status.stun=true;break;
                    case 2:m.IsFalling=true;break;
                    case 3:m.IsPartAttacking=true;break;
                    case 4:m.IsBackAttacking=true;break;
                    case 5:a.state.fullPathHash=435;break;
                    case 6:g.LocalPlayer.HP.IsAlive=false;break;
                    case 7:g.CurProcess=(GameMgr.GameProcess)2;break;
                    }
                    Step(.1f);Check(!RiftDance.Busy(m)&&!m.behaviorTree.IsPaused&&!RiftDance.Protected(m));
                }
                Setup(id,card);m.HP.NormalizedHP=.25f;a.fail=true;Step(6);Step(.55f);
                Check(!RiftDance.Protected(m)&&!m.behaviorTree.IsPaused);
                Setup(id,card);m.HP.NormalizedHP=.25f;Step(6);m.HP.IsAlive=false;Step(.1f);
                Check(!RiftDance.Protected(m)&&!RiftDance.Busy(m));
                RiftDance.Bind(m);Check(!m.dance.Enraged);
            }
            Console.WriteLine("PASS "+played+" chains, 48 interrupt cases, immunity, cooldown, failed clips and pooling, "+n+" checks");
        }
    }
}
