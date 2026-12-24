// Run against the release implementation without the Unity native runtime.
using System;
namespace UnityEngine {
    public class MonoBehaviour {}
    public static class Time {public static float time;}
    public static class Mathf {
        public static float Min(float a,float b){return Math.Min(a,b);}
        public static float Max(float a,float b){return Math.Max(a,b);}
        public static float Floor(float x){return (float)Math.Floor(x);}
    }
}
namespace Ire {
    public class HP {public float maxHealth=21000;}
    public class MoveController {
        public HP HP=new HP();
        public MoveController gameObject{get{return this;}}
        object module;
        public T GetComponent<T>()where T:class{return module as T;}
        public T AddComponent<T>()where T:class,new(){module=new T();return (T)module;}
    }
    public class MonsterController:MoveController {public int MonsterIndex;}
    public enum AffectType {Damage,Other}
    public class Affect_Damage{
        public string Name;
        public MoveController Creator;
        public bool IsDot,block,miss;
        public AffectType kind;
        public bool IsGuarded(){return block;}
        public bool IsEvaded(){return miss;}
        public AffectType GetAffectType(){return kind;}
    }
    public class GameMgr {
        public static GameMgr game_data;
        public int Index;
        public MoveController LocalPlayer;
        public bool IsSuspend;
    }
    public class TimeCrackMgr:GameMgr{}
    public class GuildRaidMgr:GameMgr{}
    public static class Attire {public static GameMgr CurrentGame;}
    class CheckPressure {
        static int n;
        static void Test(bool ok){n++;if(!ok)throw new Exception("pressure test "+n);}
        static void Main(){
            var hero=new MoveController();
            var fight=new TimeCrackMgr{LocalPlayer=hero,Index=175312};
            GameMgr.game_data=Attire.CurrentGame=fight;
            var mob=new MonsterController{MonsterIndex=183512};
            var h=new Affect_Damage{Creator=mob};
            Func<float,float> apply=x=>RiftPressure.Incoming(x,h,hero);
            foreach(string suffix in new[]{"02_1","03_1","04_2","05_2"}){
                h.Name="Bloodwed_Boss_001_Skill_"+suffix;
                UnityEngine.Time.time++;
                Test(apply(1043)==1512);Test(apply(.25f)==.25f);
                h.miss=true;Test(apply(0)==0&&apply(1043)==1043);h.miss=false;
                h.block=true;Test(apply(224)==224);h.block=false;
                h.IsDot=true;Test(apply(100)==100);h.IsDot=false;
                h.kind=AffectType.Other;Test(apply(300)==300);h.kind=AffectType.Damage;
                fight.IsSuspend=true;Test(apply(1400)==1400);fight.IsSuspend=false;
                Test(RiftPressure.Incoming(1500,h,new MoveController())==1500);
                foreach(int actor in new[]{179053,179034,184012,183511,183531}){
                    mob.MonsterIndex=actor;Test(apply(1043)==1043);
                }
                mob.MonsterIndex=183512;
            }
            h.Name="Bloodwed_Boss_001_Attack_01_1";UnityEngine.Time.time++;Test(apply(1043)==1043);
            foreach(int q in new[]{20001,175000,175103,175202,176030}){
                fight.Index=q;Test(apply(100000)==100000);
            }
            foreach(int depth in new[]{4,5,6}){
                foreach(float hp in new float[]{7500,10200,14300,19900,25000,31000,48000}){
                    float prior=0;
                    for(int i=1;i<=400;i++){
                        var b=new RiftPressure.Budget();
                        float d=i*125;
                        float one=b.Take(d,hp,depth,1);
                        Test(one>0&&one<=d&&one>=prior&&one<=hp*(.431f+.04f*(depth-4)));
                        prior=one;
                        float two=b.Take(d,hp,depth,1);
                        float three=b.Take(d,hp,depth,1);
                        Test(two>0&&three>0&&one+two+three<=hp*(.59f+.04f*(depth-4))+2.1f);
                        Test(b.Take(d,hp,depth,1.75f)==one);
                    }
                }
            }
            fight.Index=175412;mob.MonsterIndex=183532;
            float group=apply(50000);mob.MonsterIndex=183592;group+=apply(50000);
            mob.MonsterIndex=183593;group+=apply(50000);
            Test(group<=hero.HP.maxHealth*.631f);
            Attire.CurrentGame=new GuildRaidMgr{LocalPlayer=hero};
            fight.Index=175508;mob.MonsterIndex=183548;
            Test(apply(50000)>9500&&apply(50000)<11000);
            Console.WriteLine("PASS "+n+" checks on armour response, single and simultaneous impacts, immunity, groups and isolation");
        }
    }
}
