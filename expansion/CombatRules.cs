using UnityEngine;
using Motion=Ire.StrikePlan.Motion;
using Move=Ire.StrikePlan.Move;

namespace Ire
{
    // Combat seconds only. Each roll is read once, regardless of how many
    // simultaneous floor and weapon contacts were evaded on that frame.
    public sealed class Evasion
    {
        bool rolling,paid;
        float elapsed;
        public float Remaining {get;private set;}
        public int Rolls {get;private set;}
        public void Advance(bool dodge,float dt){
            Remaining=Mathf.Max(0,Remaining-dt);
            if(dodge&&!rolling){elapsed=0;paid=false;Rolls++;}
            else elapsed+=dt;
            rolling=dodge;
        }
        public void ResetContact(){
            rolling=false;paid=false;elapsed=0;Remaining=0;
        }
        public void Reset(){ResetContact();Rolls=0;}
        public bool Contact(){
            if(!rolling||paid||elapsed>.19f)return false;
            paid=true;Remaining=1.65f;return true;
        }
        public bool Consume(){
            if(Remaining<=0)return false;
            Remaining=0;return true;
        }
    }

    // The response replaces one ordinary attack, never a chapter opener,
    // signature or existing windup. Repeated damage ticks are not actions.
    public sealed class Exchange
    {
        public enum Answer { None, Delay, Reach, Repel }
        float far,dodges,pressure,sinceStrike,rest;
        int last;
        public void Advance(float dt,float distance,int rolls){
            sinceStrike+=dt;rest=Mathf.Max(0,rest-dt);
            far=distance>6.25f?far+dt:Mathf.Max(0,far-3*dt);
            dodges=Mathf.Max(0,dodges-.15f*dt);
            pressure=Mathf.Max(0,pressure-.47f*dt);
            if(rolls!=last){if(rolls==last+1)dodges++;last=rolls;}
        }
        public void Strike(){
            if(sinceStrike<.22f)return;
            pressure++;sinceStrike=0;
        }
        public Answer Pick(float distance){
            if(rest>0)return Answer.None;
            Answer answer=far>=3.4f&&distance>5.6f?Answer.Reach:
                dodges>=2.04f?Answer.Delay:
                pressure>=2.65f&&distance<3.6f?Answer.Repel:Answer.None;
            if(answer!=Answer.None){rest=8;far=dodges=pressure=0;}
            return answer;
        }
        // Each rig has a preferred way of intercepting a retreat, catching
        // repeated rolls, and opening up space. All lock to the original
        // snapshot. The player may cross the line during the held pose.
        enum Mark { Wake, Claw, Furrow, Bell, Shear, Brand, Jaws, Crux, Star, Wings, Needle }
        struct Reply {
            public readonly Mark reach,delay,repel;
            public readonly Motion aim,hold,release;
            public readonly int holdMs;
            public Reply(Mark a,Mark b,Mark c,Motion d,Motion e,Motion f,int g){
                reach=a;delay=b;repel=c;aim=d;hold=e;release=f;holdMs=g;
            }
        }
        static readonly Reply[] replies={
            new Reply(Mark.Wake,Mark.Claw,Mark.Wings,Motion.Cast,Motion.Reel,Motion.Skim,115), // Neris
            new Reply(Mark.Furrow,Mark.Bell,Mark.Brand,Motion.Overarm,Motion.Lift,Motion.Pound,163), // Torv
            new Reply(Mark.Jaws,Mark.Shear,Mark.Claw,Motion.Scuttle,Motion.Clasp,Motion.Snap,95), // Breakwater
            new Reply(Mark.Wings,Mark.Wake,Mark.Shear,Motion.Wing,Motion.Coil,Motion.Sweep,70), // Vey
            new Reply(Mark.Bell,Mark.Star,Mark.Bell,Motion.Cry,Motion.Shiver,Motion.Rise,195), // Bell
            new Reply(Mark.Needle,Mark.Brand,Mark.Wings,Motion.Pluck,Motion.Drawback,Motion.Spin,50), // Serit
            new Reply(Mark.Crux,Mark.Jaws,Mark.Furrow,Motion.Hammer,Motion.Brace,Motion.Stomp,170), // Orren
            new Reply(Mark.Furrow,Mark.Crux,Mark.Jaws,Motion.Cast,Motion.Lift,Motion.Clasp,136), // Crucible
            new Reply(Mark.Shear,Mark.Needle,Mark.Wings,Motion.Reap,Motion.Fold,Motion.Unfurl,42), // Bride
            new Reply(Mark.Jaws,Mark.Wake,Mark.Brand,Motion.Snap,Motion.Grasp,Motion.Cry,78), // Ashmouth
            new Reply(Mark.Claw,Mark.Brand,Mark.Crux,Motion.Hook,Motion.Coil,Motion.Overarm,123), // Ophir
            new Reply(Mark.Wake,Mark.Star,Mark.Shear,Motion.Pounce,Motion.Reel,Motion.Skim,26), // Comet
            new Reply(Mark.Furrow,Mark.Shear,Mark.Wings,Motion.Thrust,Motion.Brace,Motion.Backhand,85), // Crown
            new Reply(Mark.Star,Mark.Bell,Mark.Needle,Motion.Spiral,Motion.Shiver,Motion.Pluck,93), // Astronomer
            new Reply(Mark.Crux,Mark.Wings,Mark.Star,Motion.Flare,Motion.Rise,Motion.Unfurl,62), // Sun
            new Reply(Mark.Claw,Mark.Wake,Mark.Jaws,Motion.Scoop,Motion.Sink,Motion.Snap,119), // Salt
            new Reply(Mark.Brand,Mark.Crux,Mark.Bell,Motion.Cast,Motion.Fold,Motion.Stomp,151), // Coals
            new Reply(Mark.Star,Mark.Needle,Mark.Crux,Motion.Pluck,Motion.Spin,Motion.Spiral,38), // Noon
            new Reply(Mark.Jaws,Mark.Claw,Mark.Wake,Motion.Snap,Motion.Sink,Motion.Grasp,120), // Mirefang
            new Reply(Mark.Needle,Mark.Shear,Mark.Crux,Motion.Thrust,Motion.Drawback,Motion.Sweep,108), // Escort
            new Reply(Mark.Furrow,Mark.Brand,Mark.Claw,Motion.Ram,Motion.Lift,Motion.Hammer,212), // Quarryman
            new Reply(Mark.Bell,Mark.Needle,Mark.Star,Motion.Cast,Motion.Fold,Motion.Flare,156), // Candlekeeper
            new Reply(Mark.Wings,Mark.Claw,Mark.Needle,Motion.Pluck,Motion.Reap,Motion.Grasp,133), // Thorn
            new Reply(Mark.Wake,Mark.Jaws,Mark.Claw,Motion.Rush,Motion.Coil,Motion.Hook,103), // Briar
            new Reply(Mark.Shear,Mark.Furrow,Mark.Jaws,Motion.Hook,Motion.Reel,Motion.Clasp,125), // Watch
            new Reply(Mark.Crux,Mark.Bell,Mark.Furrow,Motion.Cast,Motion.Brace,Motion.Hammer,144), // Judge
            new Reply(Mark.Claw,Mark.Shear,Mark.Wings,Motion.Wing,Motion.Preen,Motion.Spin,61), // RedVeil
            new Reply(Mark.Bell,Mark.Wake,Mark.Crux,Motion.Cry,Motion.Pluck,Motion.Reel,142), // Thief
            new Reply(Mark.Jaws,Mark.Needle,Mark.Brand,Motion.Pounce,Motion.Drawback,Motion.Snap,63), // Morrow
            new Reply(Mark.Needle,Mark.Furrow,Mark.Star,Motion.Pluck,Motion.Drawback,Motion.Skim,55), // Hunter
            new Reply(Mark.Shear,Mark.Star,Mark.Wake,Motion.Wing,Motion.Coil,Motion.Reap,30), // Veil

        };
        public static void Shape(StrikePlan p,Answer answer,int id=1,bool veil=false,int phase=0){
            Reply r=replies[id==12&&veil?30:id];
            bool far=answer==Answer.Reach,wait=answer==Answer.Delay;
            Mark shape=far?r.reach:wait?r.delay:r.repel;
            Motion pose=far?r.aim:wait?r.hold:r.release;
            float hold=r.holdMs*.001f;
            p.count=0;p.melee=false;p.travel=0;p.beat=0;
            p.Timing(pose,(far?1.07f:wait?1.35f:1.01f)+hold-.018f*Mathf.Min(2,phase),
                     far?4650:wait?5200:4750,(far?.79f:wait?.87f:.93f)+hold*.5f);
            p.windup=wait?-.13f:far?.054f:-.066f;
            Vector3 t=p.prey,o=p.origin,f=p.forward,s=p.side;
            // The near version of a reply is shorter. A long dodge can
            // clear even the crossing point of two lanes. No tracking dot.
            float span=far?3.35f:wait?2.63f:2.09f;
            switch(shape){
                case Mark.Wake:
                    p.Strip(t-f*1.05f-s*span,t-f*1.05f+s*span,.54f);
                    p.Strip(t-f*.21f-s*span*.74f,t+f*.21f+s*span*.74f,.69f);break;
                case Mark.Claw:
                    p.Disc(t-s*1.17f,1.49f);p.Disc(t+s*1.17f,1.49f);break;
                case Mark.Furrow:
                    p.Strip(o-f*.20f,t+f*1.42f,.90f);
                    p.Strip(t-s*span,t+s*span,.63f);break;
                case Mark.Bell:
                    p.Disc(t,1.13f);p.Disc(t,span+.65f,span-.08f);break;
                case Mark.Shear:
                    p.Strip(t-(s*.74f+f)*span,t+(s*.74f+f)*span,.92f);break;
                case Mark.Brand:
                    p.Disc(t,1.61f);
                    p.Disc(t+f*2.14f,1.04f);p.Disc(t-f*2.14f,1.04f);break;
                case Mark.Jaws:
                    p.Strip(t-f*span-s*1.64f,t+f*.68f,.79f);
                    p.Strip(t-f*span+s*1.64f,t+f*.68f,.79f);break;
                case Mark.Crux:
                    p.Strip(t-(f+s)*span,t+(f+s)*span,.71f);
                    p.Strip(t-(f-s)*span,t+(f-s)*span,.71f);break;
                case Mark.Star:
                    p.Disc(t,1.09f);
                    for(int k=0;k<3;k++)p.Arc(t,120*k,span+.49f,19,.92f);
                    break;
                case Mark.Wings:
                    p.Arc(t-f*.88f,0,span+.49f,78);break;
                case Mark.Needle:
                    p.Strip(t-f*span,t+f*span,.65f);
                    p.Strip(t-f*span+s*1.80f,t+f*span+s*1.80f,.60f);break;
            }
        }
    }

    public sealed class Fracture
    {
        public int lost;
        readonly float[] wear=new float[3];
        public bool Missing(int part){return (lost&(1<<part))!=0;}
        // A limb contact or the attacker's bearing selects the exposed side.
        public int Strike(int id,float lateral,float fraction){
            if(!(fraction>0))return -1;
            int part;
            switch(id){
                case 1:if(lateral<-.15f)return -1;part=1;break;
                case 2:part=lateral<0?0:1;break;
                case 8:case 14:part=2;break;
                default:return -1;
            }
            if(Missing(part))return -1;
            wear[part]+=Mathf.Clamp(fraction,.013f,.105f);
            if(wear[part]<(id==2?.19f:id==1?.27f:.41f))return -1;
            lost|=1<<part;return part;
        }
        public Move Available(int id,Move m,int turn){
            if(lost==0)return m;
            if(id==2){
                if(StrikePlan.CloseMove(m)||m==Move.Pincer||m==Move.Harpoon||m==Move.Shears||
                   m==Move.Breach||m==Move.Maw||m==Move.ScissorRush){
                    if(lost==3)return turn%2==0?Move.Sluice:Move.Ripples;
                    return Missing(0)?Move.Reverse:Move.Rake;
                }
            }
            if(id==1){
                if(StrikePlan.CloseMove(m)||m==Move.Anvil)return Move.Point;
                if(m==Move.Bell||m==Move.Ripples||m==Move.Drum||m==Move.RingingWake)
                    return turn%2==0?Move.FaultRun:Move.Eye;
            }
            if(id==8&&(m==Move.Veil||m==Move.BurningSeam||m==Move.Vow))return Move.Snare;
            if(id==14&&(m==Move.Eclipse||m==Move.Dawn||m==Move.CoronalBreak))return Move.Sundial;
            return m;
        }
    }

    // The same planar boundary feeds both the renderer and the hit test.
    // Torv has two discrete delayed pulses. The thread and sun linger, with
    // a grace period on entry so crossing the boundary can be intentional.
    public sealed class Hazard
    {
        public StrikeZone zone;
        public int kind,beat;
        public bool Active {get{return kind!=0;}}
        public float SunAge {get{return sunAge;}}
        public float time;
        float exposure,cool,inside,sunAge;
        int frames;
        public void Start(int design,Vector3 center,Vector3 axis,float previousSun=0){
            sunAge=previousSun;
            beat=0;time=exposure=cool=inside=0;frames=0;kind=design;
            zone=new StrikeZone{center=center,axis=axis,halfAngle=180};
            if(kind==8){zone.center-=axis*13;zone.radius=26;zone.width=.46f;}
            if(kind==1){zone.inner=1.68f;zone.radius=4.24f;}
            if(kind==14){zone.radius=25;zone.inner=Mathf.Max(4.24f,9.4f-.29f*sunAge);}
        }
        public float Warmup {get{return kind==1?(beat==0?1.21f:1.03f):kind==8?1.24f:1.84f;}}
        public int Advance(float dt,bool visible,Vector3 player){
            if(dt<=0||!Active)return 0;
            time+=dt;cool-=dt;
            if(visible){exposure+=dt;frames++;}else{exposure=inside=0;frames=0;}
            bool ready=frames>=4&&exposure>=.24f;
            if(kind==1){
                if(time<Warmup)return 0;
                bool hit=ready&&zone.Contains(player);
                if(beat++==0){
                    zone.inner=4.24f;zone.radius=7.06f;
                    time=exposure=0;frames=0;
                }else kind=0;
                return hit?3150:0;
            }
            if(kind==14&&time>=Warmup){
                sunAge+=dt;zone.inner=Mathf.Max(4.24f,9.4f-.29f*sunAge);
            }
            if(kind==8&&time>5.86f){kind=0;return 0;}
            if(time<Warmup||!ready||!zone.Contains(player)){inside=0;return 0;}
            inside+=dt;
            if(inside<(kind==8?.085f:.31f)||cool>0)return 0;
            cool=kind==8?1.16f:1.42f;
            return kind==8?2440:2090;
        }
    }

    public sealed class KnightWard
    {
        float silence,channel;
        public bool Linked {get;private set;}
        public bool Shielded {get{return Linked&&channel>=1.38f;}}
        public float Charge {get{return Mathf.Clamp01(channel/1.38f);}}
        public void Advance(float dt,bool sword,bool spear){
            // A frame spanning the end of the interrupt contributes
            // only its unmuted remainder to the new channel.
            float free=Mathf.Max(0,dt-silence);
            silence=Mathf.Max(0,silence-dt);
            Linked=sword&&spear&&silence<=0;
            channel=Linked?channel+free:0;
        }
        public void Interrupt(){
            silence=6.4f;channel=0;Linked=false;
        }
    }

    public static class Concert
    {
        public static void Together(StrikePlan plan,bool veil,Vector3 center,Vector3 axis){
            plan.count=0;plan.melee=false;plan.travel=0;
            plan.Timing(veil?StrikePlan.Motion.Cast:StrikePlan.Motion.Hammer,
                veil?2.03f:1.27f,veil?4480:4850,.82f);
            plan.Strip(center-axis*6.5f,center+axis*6.5f,veil?1.02f:1.23f);
        }
        public static int Form(int cycle){return cycle%3==0?1:cycle%3==1?8:13;}
        public static void Echo(StrikePlan plan,int design,Vector3 src,Vector3 target,int hand){
            Move move=design==1?Move.Drum:design==8?Move.Veil:Move.Trine;
            plan.SetFor(design,false,move,0,0,src,target,3.2f,hand);
            plan.warning=1.61f;plan.recovery=.52f;plan.power=2530;plan.beats=1;
        }
    }

    public sealed class Framing
    {
        float reach,wanted,linger;
        public void Wide(float amount){
            if(linger<=0||amount>=wanted){wanted=amount;linger=.21f;}
        }
        public float Step(float dt,bool alive){
            if(!alive)linger=0;
            float goal=linger>0?wanted:0;
            linger-=dt;
            reach=Mathf.MoveTowards(reach,goal,dt*(goal>reach?.69f:.36f));
            return 1+reach;
        }
    }
}
