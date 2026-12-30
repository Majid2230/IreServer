using System;

namespace Ire {
    [Flags]
    internal enum Trial {
        Sanctuary=1, Refuge=2, Hunt=4, Meteor=8, Blood=16, Swarm=32, Lightning=64,
        Curse=128, Darkness=256, Mirrors=512, Volatile=1024, Immortal=2048,
        Fire=4096, Parasite=8192, Fracture=16384, Relay=32768, Pool=65536,
        Ward=131072, Patrol=262144, Courier=524288, Assault=1048576, Ambush=2097152
    }

    // Use active play time alone for simultaneous kills, survival and area expiry.
    internal sealed class TrialRules {
        internal int held=-1;
        internal float until;
        internal int Lethal(int target,float now){
            if(held<0||now>=until){held=target;until=now+10;return 1;}
            if(held==target)return 1;
            held=-1;return 2;
        }
        internal bool Expired(float now){
            if(held<0||now<until)return false;
            held=-1;return true;
        }
        internal static int Dormant(float now){
            int step=(int)(now/10)%3;
            return step==2?-1:1-step;
        }
        internal static float Scale(float value,float min,float max,float weak,float strong){
            if(max<=min)return weak;
            return weak+(strong-weak)*Math.Max(0,Math.Min(1,(value-min)/(max-min)));
        }
        internal static float Damage(float raw,float hp,int stage,float gap){
            float cap=stage<=5?.35f:stage<=10?.48f:.61f;
            if(gap<.18f)cap=.04f;
            else if(gap<.36f)cap=.14f;
            return Math.Min(raw,hp*cap);
        }
        internal static float Band(float distance,float progress){
            return Math.Max(0,4.9f-Math.Min(1,progress/38)*2.25f-distance);
        }
        internal static bool VisibleHit(float armed,float duration,float seen){
            return armed>=0 && armed<duration && seen>=.72f;
        }
    }
}
