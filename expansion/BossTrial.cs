using UnityEngine;
using Motion=Ire.StrikePlan.Motion;
namespace Ire
{
    // Each signature interrupts an ordinary sequence between moves only.
    // The hero can counter it, or simply avoid every marked hit as usual.
    // No save state and no dependency on equipment, damage or summons.
    public sealed class BossTrial
    {
        public enum Rite { Lanterns, Sounding, Rampart, Footsteps, Silence, Brand,
            NineSparks, Crucible, Vows, Hunger, Listening, Comet, Court, Stars, Sun,
            Salt, Hearth, Noon,
            FalseScent, Cord, Fault, Wick, Bramble, Hook, Watch, Scales, Severance,
            Chime, Nightfall, Quarry }
        public static bool Applies(int id,int actor){
            return id>=0 && id<30 && id!=12 && (actor<182000 || actor>182002);
        }
        public Rite kind;
        public bool active,won;
        public string hint;
        public int stage,step,marks;
        public readonly Vector3[] lights=new Vector3[3];
        public readonly float[] radii=new float[3];
        public readonly bool[] lit=new bool[3];
        public float progress;
        public int score;
        Vector3 p,f,s,home,memory,imprint;
        float held,distance;
        bool armed,passed;
        // Ordinary flinch after the opening hit must not erase the second
        // step of Severance. Stun, groggy and grapples still interrupt.
        public bool HoldThroughRecoil {get{return active && kind==Rite.Severance && armed;}}
        static float Flat(Vector3 a,Vector3 b){
            Vector3 v=a-b;v.y=0;return v.magnitude;
        }
        public void Reset(){
            active=won=armed=passed=false;
            hint="";marks=score=0;held=progress=distance=0;
            for(int j=0;j<3;j++)lit[j]=false;
        }
        public void Begin(int design,int phase,int mirror,Vector3 origin,Vector3 hero){
            Reset();
            active=true;stage=phase;step=0;
            kind=(Rite)design;
            p=origin;hero.y=p.y;home=memory=imprint=hero;
            f=hero-origin;f.y=0;f=f.sqrMagnitude<.001f?Vector3.forward:f.normalized;
            s=new Vector3(f.z,0,-f.x)*mirror;
        }
        void Beacon(int index,Vector3 where,float r){
            lights[index]=where;radii[index]=r;lit[index]=true;
            marks=Mathf.Max(marks,index+1);
        }
        bool Near(int index,Vector3 hero){return lit[index]&&Flat(hero,lights[index])<radii[index]+.045f;}
        void Collect(int index){
            if(!lit[index])return;
            lit[index]=false;score++;
        }
        // All harmful shapes use StrikePlan. A zero-power beat is a setup
        // with visible beacons or a gesture. It cannot call the damage path.
        public void Plan(StrikePlan a,int b,Vector3 hero){
            step=b;progress=0;hero.y=p.y;
            a.melee=false;a.count=0;a.origin=p;a.forward=f;a.side=s;a.beat=b;a.prey=home;a.travel=0;
            float phase=stage*.11f;
            Vector3 near=p+f*2.32f;
            switch(kind){
            case Rite.FalseScent:
                if(b==0){
                    hint="Hold the bait until lock-on";
                    a.Timing(Motion.Coil,2.56f-phase,0,.26f,2);
                    Beacon(0,p+f*3.3f+s*1.58f,1.09f);
                }else{
                    marks=0;hint="Sidestep the pounce";
                    a.Timing(Motion.Rush,1.31f,6330,.82f,2);
                    Vector3 chase=imprint-p;
                    if(chase.sqrMagnitude>.001f)a.forward=chase.normalized;
                    a.Strip(p,p+a.forward*8.72f,1.19f);a.travel=2.24f;
                }break;
            case Rite.Cord:
                if(b==0){
                    hint="Break either outer seal";
                    a.Timing(Motion.Spin,2.83f-phase,3480,.37f,2);
                    Beacon(0,near+s*2.15f,.98f);Beacon(1,near-s*2.15f,.98f);
                    a.Strip(p,p+f*7,.78f);
                }else{
                    marks=0;hint=armed?"Strike from the middle":"Step into the aisle";
                    a.Timing(Motion.Fold,2.36f-phase,5860,.67f,2);
                    for(int j=-1;j<=1;j+=2)a.Strip(p+s*3.04f*j,p+s*3.04f*j+f*7,1.85f);
                }break;
            case Rite.Fault:
                if(b<2){
                    hint=b==0?"Dodge the first stone":"Dodge the second stone";
                    a.Timing(b==0?Motion.Left:Motion.Right,b==0?1.7f:1.37f,3260,.34f,3);
                    a.Disc(hero,1.78f);
                }else{
                    hint="Stand between the cracks";
                    a.Timing(Motion.Pound,2.31f-phase,6550,.78f,3);
                    for(int j=-1;j<=1;j+=2)a.Strip(p+s*3.17f*j,p+f*7.8f+s*3.17f*j,1.89f);
                    Beacon(0,near,1.18f);
                }break;
            case Rite.Wick:
                if(b==0){
                    hint="Stay with the drifting flame";
                    a.Timing(Motion.Rise,4.34f-phase,0,.28f,2);
                    Beacon(0,near-s*2.64f,.95f);
                }else{
                    hint="Leave the wax trail";marks=0;
                    a.Timing(Motion.Cry,1.54f,6840,.81f,2);
                    a.Strip(near-s*4,near+s*4,1.23f);a.Disc(lights[0],2.44f);
                }break;
            case Rite.Bramble:
                if(b==0){
                    hint="Gather either outer bud";
                    a.Timing(Motion.Coil,3.86f-phase,0,.32f,2);
                    Beacon(0,near+s*2.38f,1);Beacon(1,near-s*2.38f,1);Beacon(2,p+f*4.45f,1);
                }else{
                    marks=0;hint="Escape the thorns";
                    a.Timing(Motion.Fold,1.33f,6190,.79f,2);
                    for(int j=0;j<3;j++)if(lit[j])a.Disc(lights[j],1.99f);
                }break;
            case Rite.Hook:
                if(b==0){
                    hint="Lure the bite to the far mark";
                    a.Timing(Motion.Snap,2.62f-phase,3960,.36f,2);
                    a.Disc(p,3.37f);Beacon(0,p+f*4.74f,1.05f);
                }else{
                    marks=0;hint="Rush back inside the ring";
                    a.Timing(Motion.Spin,1.58f,6550,.84f,2);a.Disc(p,8.13f,2.6f);
                }break;
            case Rite.Watch:
                if(b==0){
                    hint="Hold the post through the swing";
                    a.Timing(Motion.Left,2.92f-phase,4140,.4f,2);
                    Beacon(0,near-s*1.81f,1.05f);
                    a.Strip(p+s*1.62f,p+s*1.62f+f*7.84f,2.24f);
                }else{
                    marks=0;hint=armed?"Hit the Watch":"Get inside the ring";
                    a.Timing(Motion.Right,2.28f-phase,6090,.77f,2);
                    a.Disc(p,7.8f,3.22f);
                }break;
            case Rite.Scales:
                if(b==0){
                    hint="Hold each plate for half a second";
                    a.Timing(Motion.Pound,4.82f-phase,0,.29f,2);
                    Beacon(0,near+s*2.18f,1.01f);Beacon(1,near-s*2.18f,1.01f);
                }else{
                    marks=0;hint="Get off the scales";
                    a.Timing(Motion.Pound,1.42f,7130,.86f,2);
                    for(int j=0;j<2;j++)if(lit[j])a.Disc(lights[j],2.39f);
                }break;
            case Rite.Severance:
                if(b==0){
                    hint="Strike the veil inside the ring";
                    a.Timing(Motion.Cry,2.46f-phase,3270,.36f,2);
                    a.Disc(p,7.64f,3.2f);
                }else{
                    hint=armed?"Reach the gold flank":"Evade the cut";
                    a.Timing(Motion.Right,1.84f-phase,6610,.7f,2);
                    if(armed)Beacon(0,p+f*1.07f+s*2.8f,1.13f);
                    a.Arc(p,0,6.8f,42);
                }break;
            case Rite.Chime:
                if(b==0){
                    hint="Stay clear of the bell";
                    a.Timing(Motion.Cry,1.88f-phase,4100,.28f,2);
                    a.Disc(p+f*3.93f,2.07f);
                }else{
                    hint=armed?"Catch the echo behind it":"Evade the second toll";
                    a.Timing(Motion.Rise,2.49f-phase,6760,.89f,2);
                    if(armed)Beacon(0,p+f*1.98f,1.01f);
                    a.Disc(p+f*3.93f,6.52f,2.98f);
                }break;
            case Rite.Nightfall:
                float radius=2.46f+b*1.48f;
                hint="Follow the widening gap";
                a.Timing(b==2?Motion.Rise:Motion.Spin,b==0?2.27f:1.75f-phase,b==2?5940:3170,.4f,3);
                a.Disc(p,radius-1.11f);a.Disc(p,8.54f,radius+1.11f);
                break;
            case Rite.Quarry:
                if(b==0){
                    hint="Take the lure";a.Timing(Motion.Coil,2.48f-phase,0,.25f,3);
                    Beacon(0,p+f*3.65f+s*1.52f,1.06f);
                }else if(b==1){
                    marks=0;hint="Dodge the spear line";a.Timing(Motion.Rush,1.34f,4720,.4f,3);
                    a.forward=(lights[0]-p).normalized;a.Strip(p,p+a.forward*8.75f,1.17f);
                    a.travel=2.18f;
                }else{
                    hint=armed?"Return to the lure":"Duck inside the ring";
                    a.Timing(Motion.Snap,1.91f-phase,6510,.81f,3);
                    if(armed)Beacon(0,lights[0],1.15f);
                    a.Disc(lights[0],6.61f,1.33f);
                }break;
            case Rite.Lanterns:
                if(b==0){
                    hint="Douse both lanterns";a.Timing(Motion.Coil,4.1f-phase,0,.31f,2);
                    Beacon(0,near-s*1.97f,1.13f);Beacon(1,near+s*1.97f,1.13f);
                }else{
                    hint="Clear the surviving lights";a.Timing(Motion.Cry,1.11f,6550,.7f,2);
                    for(int i=0;i<2;i++)if(lit[i]){
                        a.Disc(lights[i],2.16f);
                        a.Strip(lights[i],lights[i]+f*5,.78f);
                    }
                    marks=0;
                }break;
            case Rite.Sounding:
                a.Timing(Motion.Pound,b==0?1.63f:b==1?1.26f:1.46f,b==2?6250:3380,.47f,3);
                hint=b==0?"First knock   /   Move in":b==1?"Second knock   /   Move out":"Guard or dodge the third";
                if(b==0)a.Disc(p,7.45f,3.27f);
                if(b==1)a.Disc(p,3.35f);
                if(b==2)a.Disc(hero,2.76f);
                break;
            case Rite.Rampart:
                if(b==0){
                    hint="Slip through the gate";a.Timing(Motion.Fold,1.69f,4600,.35f,2);
                    for(int j=-1;j<=1;j+=2)a.Strip(p+s*3.04f*j,p+s*3.04f*j+f*7.54f,1.83f);
                }else{
                    hint="Flank the exposed stern";a.Timing(Motion.Rush,2.35f-phase,7400,.88f,2);
                    a.Arc(p,0,7.68f,108);a.travel=1.11f;
                    Beacon(0,p-f*1.83f,1.49f);
                }break;
            case Rite.Footsteps:
                if(b==0){
                    hint="Draw the tide away";a.Timing(Motion.Coil,2.13f,0,.22f,3);
                    Beacon(0,home,1.17f);
                }else if(b==1){
                    hint=armed?"Return to the first footprint":"Leave your last footprint";
                    a.Timing(Motion.Rise,1.69f,4600,.38f,3);
                    a.Disc(imprint,1.85f);
                    if(!armed)marks=0;
                }else{
                    hint="The river runs backwards";a.Timing(Motion.Fold,1.15f,5730,.73f,3);
                    a.Disc(memory,1.91f);a.Disc(home,1.68f);marks=0;
                }break;
            case Rite.Silence:
                a.Timing(b==0?Motion.Cry:Motion.Fold,b==0?2.47f-phase:1.33f,b==0?5090:6540,.62f,2);
                if(b==0){hint="Hit the bell inside the ring";a.Disc(p,7.2f,3.29f);}
                else {hint="Leave the bell";a.Disc(p,3.38f);}
                break;
            case Rite.Brand:
                if(b==0){
                    hint="Lure the brand to her feet";a.Timing(Motion.Snap,2.62f-phase,0,.29f,2);
                    Beacon(0,hero,1.12f);
                }else{
                    hint=armed?"Escape your brand":"Step off the burning road";
                    marks=0;a.Timing(Motion.Rise,1.53f,6910,.85f,2);
                    a.Disc(imprint,2.08f);
                    if(!armed)a.Strip(p,imprint,.89f);
                }break;
            case Rite.NineSparks:
                a.Timing(b==0?Motion.Left:b==1?Motion.Right:Motion.Pound,
                         b==0?2.06f:b==1?1.89f:1.23f,b==2?6330:3950,.54f,3);
                if(b<2){
                    float side=b==0?1:-1;
                    hint="Catch the cold spark";
                    Beacon(0,near-s*side*2,1.29f);
                    for(int j=0;j<3;j++)a.Disc(p+f*(1.02f+2.08f*j)+s*side*2.03f,1.46f);
                }else{
                    hint="Dodge the last three";marks=0;
                    for(int j=-1;j<=1;j++)a.Disc(hero+s*j*2.72f,1.53f);
                }break;
            case Rite.Crucible:
                if(b==0){
                    hint="Stand on a vent to cool it";a.Timing(Motion.Rise,3.34f-phase,0,.29f,2);
                    Beacon(0,near+s*2.49f,1.25f);Beacon(1,near-s*2.49f,1.25f);
                }else{
                    hint="Get inside the molten rim";marks=0;a.Timing(Motion.Pound,1.44f,7490,.81f,2);
                    a.Disc(p,7.4f,2.43f);
                }break;
            case Rite.Vows:
                if(b==0){
                    hint="Take the first end of the veil";a.Timing(Motion.Left,2.24f-phase,4100,.41f,2);
                    Beacon(0,near-s*2.14f,1.4f);a.Strip(p+s*2.5f,p+s*2.5f+f*7,1.36f);
                }else{
                    hint=armed?"Cross the aisle and cut the veil":"Cross the aisle";
                    a.Timing(Motion.Right,2.08f-phase,6350,.76f,2);
                    a.Strip(p-s*2.5f,p-s*2.5f+f*7,1.36f);
                    if(armed)Beacon(0,near+s*2.14f,1.4f);else marks=0;
                }break;
            case Rite.Hunger:
                if(b==0){
                    hint="Intercept both embers";a.Timing(Motion.Coil,3.96f-phase,0,.34f,2);
                    Beacon(0,p+f*5.87f-s*1.72f,1.01f);Beacon(1,p+f*5.87f+s*1.72f,1.01f);
                }else{
                    marks=0;hint="Sidestep the breath";a.Timing(Motion.Cry,1.19f,7020,.79f,2);
                    for(int i=0;i<2;i++)if(lit[i])a.Arc(p,(i==0?-1:1)*(s.x*f.z-s.z*f.x)*26,8.2f,35);
                }break;
            case Rite.Listening:
                if(b==0){
                    hint="He listens. Stand still.";a.Timing(Motion.Fold,2.5f-phase,0,.31f,2);
                }else{
                    hint="Leave the sound behind";a.Timing(Motion.Spin,1.19f,7150,.74f,2);
                    a.Disc(imprint,2.52f);a.Arc(p,167,6.41f,81,1.84f);
                }break;
            case Rite.Comet:
                a.Timing(b==0?Motion.Rush:Motion.Spin,b==0?1.76f:1.78f-phase,b==0?4990:6200,.52f,2);
                if(b==0){hint="Pick a side of the trail";a.Strip(p,p+f*9,.99f);a.travel=1.93f;}
                else{
                    hint="Cross the trail before it returns";a.Strip(p+f*9,p,1.05f);
                    if(armed)Beacon(0,near-s*(passed?2.13f:-2.13f),1.49f);
                }break;
            case Rite.Stars:
                if(b==0){
                    hint="Trace three stars in order";a.Timing(Motion.Coil,5.48f-phase,0,.31f,2);
                    Beacon(0,near-s*2.34f,1.26f);Beacon(1,near+f*2.87f,1.26f);Beacon(2,near+s*2.34f,1.26f);
                }else{
                    hint="Leave the star lines";a.Timing(Motion.Spin,1.38f,6920,.83f,2);
                    for(int j=0;j<3;j++)a.Strip(lights[j],lights[(j+1)%3],.88f);
                    marks=0;
                }break;
            case Rite.Sun:
                a.Timing(b==2?Motion.Cry:Motion.Spin,b==0?2.28f:1.62f-phase,b==2?6200:3960,.45f,3);
                hint="Stay in the moving shadow";
                float angle=(b-1)*46*(s.x*f.z-s.z*f.x);
                a.Arc(p,angle+180,7.87f,145,1.01f);
                Beacon(0,p+(f*Mathf.Cos(angle*Mathf.Deg2Rad)+new Vector3(f.z,0,-f.x)*Mathf.Sin(angle*Mathf.Deg2Rad))*2.84f,1.28f);
                break;
            case Rite.Salt:
                if(b==0){
                    hint="Bait the charge through the salt";a.Timing(Motion.Coil,3.01f-phase,0,.31f,2);
                    Beacon(0,near+s*1.6f,.9f);
                }else{
                    hint=armed?"Dodge the charge":"Dodge the white wake";marks=0;
                    a.Timing(Motion.Rush,1.27f,7020,.77f,2);
                    Vector3 v=imprint-p;
                    if(v.sqrMagnitude<.01f)v=f;
                    a.forward=v.normalized;a.Strip(p,p+a.forward*9,1.13f);a.travel=2.02f;
                }break;
            case Rite.Hearth:
                if(b==0){
                    hint="Extinguish a hearth";a.Timing(Motion.Coil,2.66f,0,.28f,2);
                    Beacon(0,near+s*2.24f,1.12f);Beacon(1,near-s*2.24f,1.12f);
                }else{
                    marks=0;hint=armed?"Strike her from the cold side":"Leave the twin hearths";
                    a.Timing(Motion.Fold,2.3f-phase,6640,.73f,2);
                    for(int j=0;j<2;j++)if(lit[j])a.Disc(lights[j],2.39f);
                }break;
            case Rite.Noon:
                a.Timing(b==0?Motion.Right:b==1?Motion.Left:Motion.Pound,b==0?1.78f:b==1?1.57f:1.7f,b==2?6550:4140,.45f,3);
                if(b==0){hint="Stay inside the hourglass";a.Disc(p,7.7f,3.11f);}
                if(b==1){hint="Leave before time reverses";a.Disc(p,3.17f);}
                if(b==2){hint="Return before the last chime";a.Disc(p,7.7f,3.11f);}
                break;
            }
        }
        public bool Ordered(int j){
            if(kind==Rite.Bramble)return score==0?j<2:j==2;
            return kind!=Rite.Stars || j==score;
        }
        // Sample every frame, including between telegraphed impacts for the
        // moving objectives. Results are committed only while the cue exists.
        public void Sample(Vector3 hero,float dt,float fraction,bool struck){
            if(!active||won)return;
            hero.y=p.y;
            switch(kind){
            case Rite.FalseScent:case Rite.Hook:case Rite.Watch:
                if(step==0)progress=Near(0,hero)?1:0;
                else if(kind==Rite.Watch)won=armed&&struck&&Flat(hero,p)<3.22f;
                break;
            case Rite.Cord:
                if(step==0 && !armed && (Near(0,hero)||Near(1,hero))){
                    armed=true;lit[0]=lit[1]=false;progress=1;hint="Avoid the center until it fades";
                }else if(step==1 && armed && struck && Mathf.Abs(Vector3.Dot(hero-p,s))<1.16f &&
                         Vector3.Dot(hero-p,f)>0 && Flat(hero,p)<3.48f)won=true;
                break;
            case Rite.Wick:
                if(step==0){
                    lights[0]=p+f*2.32f+s*Mathf.Lerp(-2.64f,2.64f,fraction);
                    held=Near(0,hero)?held+dt:0;
                    progress=Mathf.Clamp01(held/.8f);won=held>=.8f-.00001f;
                }break;
            case Rite.Bramble:
                if(step==0){
                    if(score==0&&(Near(0,hero)||Near(1,hero))){
                        Collect(Near(0,hero)?0:1);hint="Now take the center bud";
                    }else if(score==1&&Near(2,hero)){Collect(2);won=true;}
                    progress=score*.5f;
                }break;
            case Rite.Scales:
                if(step==0){
                    int pick=Near(0,hero)?0:Near(1,hero)?1:-1;
                    if(pick<0){held=0;passed=false;}
                    else{
                        if(!passed||armed!=(pick==0))held=0;
                        passed=true;armed=pick==0;held+=dt;
                        if(held>=.5f-.00001f){Collect(pick);held=0;won=score==2;}
                    }
                    progress=(score+Mathf.Clamp01(held*2))*.5f;
                }break;
            case Rite.Severance:
                if(step==0&&struck&&Flat(hero,p)<3.2f){armed=true;progress=1;}
                break;
            case Rite.Quarry:
                if(step==0&&Near(0,hero)){armed=true;lit[0]=false;progress=1;}
                break;
            case Rite.Lanterns: case Rite.Hunger: case Rite.Stars:
                if(step!=0)break;
                for(int j=0;j<marks;j++){
                    if(kind==Rite.Hunger)lights[j]=p+f*Mathf.Lerp(5.87f,1.42f,fraction)+s*(j==0?-1:1)*1.72f;
                    if(Ordered(j)&&Near(j,hero))Collect(j);
                }
                progress=score/(float)marks;won=score==marks;
                break;
            case Rite.Rampart:
                won=step==1&&Near(0,hero);break;
            case Rite.Footsteps:
                if(step==0){
                    if(fraction>=.4f&&!passed){memory=hero;passed=true;}
                    distance=Flat(hero,home);progress=Mathf.Clamp01(distance/2.8f);
                    imprint=hero;
                }else if(step==1 && armed && Near(0,hero))won=true;
                break;
            case Rite.Silence:
                won=step==0&&Flat(hero,p)<3.26f&&struck;break;
            case Rite.Brand:
                if(step==0){lights[0]=imprint=hero;progress=Flat(hero,p)<=2.92f?1:0;}
                break;
            case Rite.NineSparks:case Rite.Vows:
                if(step<2&&Near(0,hero)){Collect(0);progress=score*.5f;won=score==2;}
                break;
            case Rite.Crucible:
                if(step==0){
                    int vent=Near(0,hero)?1:Near(1,hero)?2:0;
                    if(vent!=score||vent==0)held=0;
                    else held+=dt;
                    score=vent;progress=Mathf.Clamp01(held/1.04f);won=progress>=1;
                }break;
            case Rite.Listening:
                if(step==0){
                    if(Flat(hero,memory)>.19f||struck){held=0;memory=hero;}
                    else held+=dt;
                    imprint=hero;
                    progress=Mathf.Clamp01(held/1.18f);won=progress>=1;
                }break;
            case Rite.Comet:
                won=step==1&&armed&&Near(0,hero);break;
            case Rite.Salt:
                if(step==0){
                    imprint=hero;
                    Vector3 dir=(hero-p).normalized;
                    float along=Vector3.Dot(lights[0]-p,dir);
                    armed=along>0 && Flat(hero,p)>along+.45f && Flat(p+dir*along,lights[0])<1.03f;
                    progress=armed?1:0;
                }break;
            case Rite.Hearth:
                if(step==0 && !armed && (Near(0,hero)||Near(1,hero))){
                    passed=Near(0,hero);Collect(passed?0:1);armed=true;progress=.5f;
                }else if(step==1&&armed&&struck&&Vector3.Dot(hero-p,s)*(passed?1:-1)>.16f)won=true;
                break;
            }
        }
        public void Resolve(StrikePlan a,Vector3 hero,bool guard){
            if(!active||won)return;
            bool clear=!a.Hits(hero);
            switch(kind){
            case Rite.FalseScent:
                if(step==0){armed=Near(0,hero);imprint=hero;imprint.y=p.y;}
                else won=armed&&clear;
                break;
            case Rite.Fault:
                if(step<2){if(clear)score++;}
                else won=score==2&&Near(0,hero)&&clear;
                break;
            case Rite.Hook:
                if(step==0)armed=Near(0,hero)&&clear;
                else won=armed&&clear&&Flat(hero,p)<2.6f;
                break;
            case Rite.Watch:if(step==0)armed=Near(0,hero)&&clear;break;
            case Rite.Chime:
                if(step==0)armed=clear;
                else won=armed&&Near(0,hero)&&clear;
                break;
            case Rite.Severance:if(step==1)won=armed&&Near(0,hero)&&clear;break;
            case Rite.Nightfall:
                if(clear&&Flat(hero,p)<8.54f)score++;
                won=score==3;
                break;
            case Rite.Quarry:
                if(step==1)armed=armed&&clear;
                if(step==2)won=armed&&Near(0,hero)&&clear;
                break;
            case Rite.Sounding:
                if(step<2 && clear)score++;
                if(step==2)won=(guard&&!clear)||(clear&&score==2);break;
            case Rite.Footsteps:if(step==0)armed=distance>=2.8f;break;
            case Rite.Brand:
                if(step==0)armed=Flat(imprint,p)<=2.92f;
                else won=armed&&clear;break;
            case Rite.Vows:if(step==0)armed=score==1;break;
            case Rite.Comet:
                if(step==0){
                    float side=Vector3.Dot(hero-p,s);
                    armed=Mathf.Abs(side)>1;passed=side>0;
                }break;
            case Rite.Sun:
                if(Near(0,hero)&&clear)score++;
                won=score>=3;break;
            case Rite.Salt:if(step==1)won=armed&&clear;break;
            case Rite.Noon:
                if(clear && Flat(hero,p)<7.6f)score++;
                won=score==3;break;
            }
        }
    }
}
