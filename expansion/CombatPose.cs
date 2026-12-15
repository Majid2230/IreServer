using UnityEngine;
using Motion=Ire.StrikePlan.Motion;
namespace Ire
{
    // An additive layer above each model's authored gait. Rotations are
    // local degrees, translation is in sculpt units, and t reaches 1 on
    // the very frame that the colored contour checks for contact.
    public struct CombatPose
    {
        public Vector3 shift,angles,left,right,head;
        public int mask,port,starboard;
        // Skull or crest, primary left and right limb pivots. These are the
        // actual IDs assigned by Tide, Forge, Eclipse and Hunt builders.
        static readonly int[,] joints={
            {1,5,9},{1,5,11},{1,9,18},{1,2,7},{1,12,4},
            {2,5,12},{2,5,11},{1,9,19},{1,18,24},{3,10,16},
            {2,6,14},{2,4,7},{1,2,4},{2,11,14},{2,5,8},
            {2,9,15},{2,4,13},{4,7,10},{1,3,8}
        };
        public static CombatPose Sample(int id,int phase,bool queen,Footwork walking,
            Motion motion,bool casting,int hand,float t,float wind,float strike,float follow,float shiftPhase){
            CombatPose result=new CombatPose();
            int rig=id<18?id:18;
            int n=id==12&&queen?16:0;
            result.mask=joints[rig,0]+n;result.port=joints[rig,1]+n;result.starboard=joints[rig,2]+n;
            bool flying=id==3||id==4||id==5||id==8||id==13||id==14||id==16||id==17||
                        id==21||id==22||id==26||id==27;
            bool beast=id==9||id==11||id==15||id==18||id==23||id==28;
            bool heavy=id==1||id==2||id==6||id==7||id==20||id==25;
            float h=hand==0?1:hand;
            // Combat stance survives between swings. A grounded beast
            // lowers its muzzle while a flier fans its wings for the dive.
            float grade=phase==0?0:phase==1?.56f:1;
            float face=id%2==0?1:-1;
            float open=grade*(flying?24:beast?8:heavy?14:17);
            float pitch=grade*(beast?11:flying?-7:heavy?7:3);
            float yaw=(phase==1?16:phase==2?-11:0)*face;
            float pulse=Mathf.Sin(Mathf.Clamp01(shiftPhase)*Mathf.PI);
            result.angles=new Vector3(pitch-(flying?13:22)*pulse,yaw*(casting?.4f:1),face*9*pulse);
            result.shift=new Vector3(0,flying?.16f*grade+.23f*pulse:-.07f*grade-.09f*pulse,0);
            result.head=new Vector3(-pitch*.62f-18*pulse,-result.angles.y*.82f,face*4*grade);
            result.left=new Vector3(grade*11,0,-open-27*pulse);
            result.right=new Vector3(grade*11,0,open+27*pulse);
            if(!casting){
                result.angles+=walking.tilt;result.shift.y+=walking.lift;
                result.head-=walking.tilt*.64f;
                result.left+=new Vector3(19*walking.step,0,-7*walking.step);
                result.right+=new Vector3(-19*walking.step,0,-7*walking.step);
                return result;
            }
            float a=wind,b=strike,c=follow;
            float sway=Mathf.Sin(t*2*Mathf.PI)*a;
            float coil=Mathf.Sin(t*Mathf.PI)*a;
            float spread=0,raise=0,swing=0,lean=0,twist=0;
            switch(motion){
            // Pull the elbow level with the shoulder. Throw across the
            // body, then let the other arm catch the momentum.
            case Motion.Hook:
                result.angles+=new Vector3(8*a+6*b,h*(48*a-42*b-36*c),h*(-15*a+22*b));
                result.shift+=new Vector3(.13f*h*(a-b),-.12f*coil,.31f*b);
                swing=h*(-51*a+43*b);raise=20*coil;spread=37*b;twist=26*c;lean=-13*b;break;
            case Motion.Backhand:
                result.angles+=new Vector3(-12*a+12*b,h*(-59*a+51*b+19*c),h*(16*a-11*b));
                result.shift+=new Vector3(.24f*h*(b-a),.13f*coil,.18f*b);
                swing=h*(48*a-36*b);spread=-23*a+56*b;raise=14*b;lean=8*a;break;
            case Motion.Ram:
                result.shift+=new Vector3(.08f*h*coil,-.17f*coil,-.18f*a+.63f*b+.16f*c);
                result.angles+=new Vector3(17*a+24*b-6*c,h*(31*a-13*b),h*14*b);
                raise=36*a+28*b;spread=-17*a-23*b;twist=19*b;lean=-25*b;break;
            case Motion.Thrust:
                result.shift+=new Vector3(-.09f*h*a,-.11f*a,-.24f*a+.62f*b+.27f*c);
                result.angles+=new Vector3(-11*a+18*b,h*(41*a-36*b-18*c),h*8*a);
                swing=h*(-39*a+54*b);raise=32*b;twist=17*a-23*b;lean=-18*b;break;
            case Motion.Overarm:
                result.shift+=new Vector3(h*.09f*coil,.24f*coil-.17f*b,-.08f*a+.31f*b);
                result.angles+=new Vector3(-29*a+32*b+17*c,h*(28*a-17*b),h*8*coil);
                raise=72*a-27*b;spread=18*coil;twist=-24*b;lean=24*a-19*b;break;
            case Motion.Cast:
                result.angles+=new Vector3(-13*a+17*b,h*(38*a-32*b-19*c),10*h*coil);
                result.shift+=new Vector3(h*(.09f*a-.11f*b),.07f*coil,-.11f*a+.23f*b);
                swing=h*(-42*a+57*b+14*c);raise=24*a+17*b;twist=24*coil;lean=-12*b;break;
            case Motion.Skim:
                result.angles+=new Vector3(15*coil+11*b,h*(-28*a+12*b),h*(30*a-24*b));
                result.shift+=new Vector3(.39f*h*sway,.13f*coil,-.21f*a+.49f*b+.18f*c);
                spread=53*coil+37*b;raise=17*a;lean=-18*coil;break;
            case Motion.Shiver:
                // A short tremor down both shoulders stops at discharge.
                float tremor=Mathf.Sin(6*Mathf.PI*t)*coil;
                result.angles+=new Vector3(-9*a+22*b,8*tremor,h*16*coil);
                result.shift+=new Vector3(.07f*tremor,.21f*coil-.12f*b,.24f*b);
                swing=34*tremor;raise=-14*a+51*b;spread=28*coil;lean=19*sway;break;
            case Motion.Pluck:
                result.angles+=new Vector3(-17*a+21*b,h*(26*a-7*b),h*11*c);
                result.shift.y+=.16f*coil-.08f*b;
                raise=38*a-21*b;twist=36*coil;spread=42*a-14*b;
                swing=h*(30*a-34*b);lean=-12*coil+23*b;break;
            case Motion.Scoop:
                result.shift+=new Vector3(h*(.19f*coil-.085f*b),-.19f*coil+.16f*b,.18f*a+.22f*b);
                result.angles+=new Vector3(14*a-16*b,h*(36*a-47*b),12*h*(a-b));
                swing=h*(-31*a+43*b);raise=-15*a+46*b;twist=18*b;lean=14*b;break;
            case Motion.Sink:
                result.shift.y+=.36f*coil-.18f*b-.08f*c;
                result.angles+=new Vector3(-19*a+27*b+11*c,h*21*sway,11*coil);
                raise=38*a-27*b;spread=41*a-19*b;twist=-18*b;lean=12*a;break;
            case Motion.Lift:
                result.angles+=new Vector3(22*a-28*b-18*c,h*(8*a-21*b),11*h*sway);
                result.shift+=new Vector3(0,-.17f*a+.33f*b+.13f*c,.15f*b);
                raise=-25*a+55*b+24*c;spread=19*coil;lean=19*b;swing=21*h*coil;break;
            case Motion.Brace:
                result.angles+=new Vector3(-7*a+16*b,h*(23*a-11*b),h*(12*b-11*c));
                result.shift.z=-.21f*coil+.31f*b+.17f*c;
                raise=32*coil+38*b;twist=42*a-22*b;spread=-21*a+17*b;lean=-24*b;break;
            case Motion.Hammer:
                result.shift+=new Vector3(h*.09f*coil,.23f*coil-.18f*b-.1f*c,-.16f*a+.25f*b);
                result.angles+=new Vector3(-26*a+31*b+16*c,h*(21*a-14*b),h*(16*a-13*b));
                raise=42*a-17*b;swing=h*(23*a-31*b);spread=11*coil;lean=16*a-26*b;break;
            case Motion.Drawback:
                result.shift+=new Vector3(h*.08f*sway,.06f*coil,.29f*a-.31f*b-.15f*c);
                result.angles+=new Vector3(21*a-21*b,h*(13*a-42*b),h*13*coil);
                swing=h*(47*a-37*b);raise=14*coil;spread=-22*a+51*b;twist=26*b;lean=24*b;break;
            case Motion.Clasp:
                result.angles+=new Vector3(-17*a+29*b,8*h*coil,8*h*sway);
                result.shift.z=-.23f*a+.45f*b+.12f*c;
                raise=43*coil+31*b;spread=58*a-33*b;twist=-23*a+46*b;lean=-22*b;break;
            case Motion.Scuttle:
                result.shift+=new Vector3(h*(.34f*a-.39f*b),-.12f*coil,.17f*b);
                result.angles+=new Vector3(-7*a+13*b,h*(21*a-35*b),h*(-17*a+12*b));
                swing=h*(46*coil+19*b);spread=34*b;twist=-19*coil;lean=-11*b;break;
            case Motion.Swing:
                result.shift+=new Vector3(h*(.26f*a-.12f*b-.19f*c),.08f*coil,.19f*b);
                result.angles+=new Vector3(-7*a+12*b,h*(77*a-41*b-72*c),h*(18*a-17*b));
                raise=38*coil;spread=42*b+28*c;swing=h*(-34*a+57*b);lean=17*b;break;
            case Motion.Unfurl:
                result.angles+=new Vector3(21*a-19*b,h*15*sway,8*h*coil);
                result.shift.y+=-.18f*a+.29f*b+.17f*c;
                spread=-24*a+71*b+46*c;raise=41*a-9*b;twist=31*a-14*b;lean=-21*b;break;
            case Motion.Sweep:
                result.angles+=new Vector3(14*a+9*b,h*(46*a-72*b-32*c),h*(24*a-16*b));
                result.shift+=new Vector3(h*.26f*sway,-.13f*a,.21f*b);
                swing=h*(-58*a+46*b);raise=17*b;spread=35*coil+28*c;lean=-16*b;break;
            case Motion.Pounce:
                result.shift+=new Vector3(.08f*h*coil,.46f*coil-.12f*b,-.32f*a+.56f*b+.21f*c);
                result.angles+=new Vector3(-23*coil+23*b,14*h*sway,17*h*coil);
                raise=47*coil-18*b;spread=17*a-14*b;lean=12*a-16*b;break;
            case Motion.Preen:
                result.shift.y+=.21f*coil-.07f*b;
                result.angles+=new Vector3(11*a-15*b,h*(57*coil-27*b),h*22*sway);
                swing=h*(-46*a+41*b);spread=-11*a+34*b;twist=34*coil;lean=26*coil-9*b;break;
            case Motion.Vault:
                // Compress, hang over the landing zone, then drive down.
                result.shift+=new Vector3(0,.58f*coil-.19f*b,-.26f*a+.24f*b);
                result.angles+=new Vector3(-26*a+34*b+12*c,0,13*h*coil);
                raise=62*a-34*b;spread=34*coil;lean=27*b;break;
            case Motion.Dive:
                result.shift+=new Vector3(.18f*h*coil,.64f*coil-.16f*b,-.19f*a+.48f*b+.19f*c);
                result.angles+=new Vector3(-15*a+26*b,18*h*sway,26*h*coil);
                spread=56*a-19*b;raise=15*coil+39*b;lean=16*a-11*b;break;
            case Motion.Grasp:
                // The hands splay to either side and close around the target.
                result.angles+=new Vector3(-9*a+23*b,15*h*sway,0);
                result.shift.z=.32f*b;
                raise=21*a+49*b;spread=48*a-28*b;twist=36*b;lean=-17*b;break;
            case Motion.Reap:
                result.angles+=new Vector3(12*a-9*b,h*(67*a-44*b-63*c),h*(-17*a+19*b));
                result.shift.x=h*(.21f*a-.19f*b);
                swing=h*(66*a-48*b);spread=28*coil+17*c;twist=22*b;break;
            case Motion.Roll:
                result.shift+=new Vector3(h*(.29f*a-.34f*b),.14f*coil,0);
                result.angles+=new Vector3(8*a,22*h*b,h*(46*a-41*b-26*c));
                swing=h*39*coil;spread=-19*a+35*b;lean=12*coil;break;
            case Motion.Wing:
                result.angles+=new Vector3(16*a-20*b,0,11*sway);
                result.shift.y+=.26f*coil-.13f*b;
                spread=62*a-33*b;raise=28*sway;twist=24*coil;lean=-20*a;break;
            case Motion.Stomp:
                result.shift+=new Vector3(.13f*h*coil,.19f*coil-.16f*b,0);
                result.angles+=new Vector3(-12*a+20*b,0,16*h*(a-b));
                swing=h*(53*a-39*b);lean=16*b;break;
            case Motion.Flare:
                result.angles+=new Vector3(19*a-23*b-12*c,18*sway,0);
                result.shift.y+=.23f*b-.11f*a;
                spread=-23*a+60*b+32*c;raise=18*a+29*b;lean=-27*b;break;
            case Motion.Lunge:
                result.shift+=new Vector3(.086f*h*a,-.14f*a,-.21f*a+.59f*b+.31f*c);
                result.angles+=new Vector3(-7*a+21*b,32*h*(a-b),13*h*coil);
                swing=h*(52*b-35*a);lean=-18*b;break;
            case Motion.Spiral:
                float spin=Mathf.Clamp01((t-.49f)/.51f);
                result.angles+=new Vector3(-12*a+9*b,h*360*spin*spin*(3-2*spin),17*h*coil);
                result.shift.y+=.21f*coil;spread=43*a+36*b;twist=25*b;break;
            case Motion.Reel:
                result.shift.z=.21f*a-.27f*b-.16f*c;
                result.angles+=new Vector3(18*a-24*b,17*h*coil,0);
                raise=59*a-21*b;spread=-16*a+38*b;lean=-17*a+21*b;break;
            default:
                swing=phase*h*(8*a-7*b);
                spread=phase*9*coil;lean=grade*(6*a-8*b);break;
            }
            float arm=beast?.57f:heavy?.76f:1;
            result.left+=new Vector3(raise+swing,twist,-spread)*arm;
            result.right+=new Vector3(raise-swing,-twist,spread)*arm;
            result.head+=new Vector3(lean,17*h*sway,6*h*coil);
            if(heavy)result.shift*=.74f;
            if(id==12){result.shift*=.45f;result.angles*=.67f;}
            return result;
        }
    }
}
