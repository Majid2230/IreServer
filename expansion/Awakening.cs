using UnityEngine;

namespace Ire
{
    // A threshold crossing is latched even through a multi-hit, a stagger or
    // healing. Only move one chapter at a time. If a single hit crosses both
    // thresholds the middle chapter gets an actual attack before the last.
    public struct ChapterClock
    {
        int wanted;
        float quiet;
        public int Chapter {get;private set;}
        public float Remaining {get;private set;}
        public bool Active {get{return Remaining>0;}}
        public bool Pending {get{return wanted>Chapter;}}
        public bool Advance(int target,float dt,float span,bool ready,bool paused,bool attacked){
            wanted=Mathf.Max(wanted,target);
            if(paused)return false;
            if(Active){
                Remaining=Mathf.Max(0,Remaining-dt/span);
                return false;
            }
            if(!Pending)return false;
            quiet+=dt;
            if(!ready || (Chapter>0&&!attacked && quiet<4.5f))return false;
            Chapter++;quiet=0;Remaining=1;
            return true;
        }
    }

    // Each transition has anticipation, release, and a planted recovery.
    // The thirty silhouettes share this clock but use different limb paths.
    public struct Awakening
    {
        const float Tau=6.28318530718f;
        public Vector3 trunk,shift,mask,left,right;
        public float charge,flare,life;
        static float Ramp(float x){x=Mathf.Clamp01(x);return x*x*(3-2*x);}
        static float Arch(float t){return Mathf.Sin(Mathf.PI*Mathf.Clamp01(t));}
        public static float Span(int id,int phase){
            float extra=phase==2?.76f:.42f;
            switch(id){
                case 1:case 2:case 6:case 7:case 20:case 25:return 2.05f+extra;
                case 3:case 9:case 11:case 18:case 23:case 28:return 1.55f+extra;
                case 12:case 14:case 17:return 2.26f+extra;
                default:return 1.82f+extra;
            }
        }
        public static Awakening At(int id,int phase,float t){
            var fx=new Awakening();
            bool last=phase==2;
            float sign=(last?-1:1)*(id%2==0?1:-1);
            float pulse=fx.life=Arch(t);
            float brace=fx.charge=Ramp(t/.34f)*(1-Ramp((t-.34f)/.19f));
            float burst=fx.flare=Ramp((t-.33f)/.17f)*(1-Ramp((t-.54f)/.4f));
            float spin=Ramp((t-.19f)/.63f);
            float heave=Arch((t-.31f)/.61f);
            float swing=Mathf.Sin(t*Tau)*pulse;
            float tilt=0,yaw=0,bank=0,rise=0,spread=0,draw=0,reach=0;
            switch(id){
                case 0: // Lanterns pulled up from either side.
                    rise=.35f*heave;spread=68*burst;draw=34*swing;yaw=52*swing;break;
                case 1: // Three heavy blows on the diving bell.
                    float knock=Arch((t-.03f)/.25f)+Arch((t-.32f)/.25f)+Arch((t-.62f)/.25f);
                    draw=66*knock;tilt=23*knock;bank=9*swing;rise=-.19f*knock;break;
                case 2: // The two gates wrench apart.
                    spread=69*burst-24*brace;draw=-17*heave;rise=.23f*heave;tilt=-19*burst;break;
                case 3: // Skate rolls on its long axis.
                    bank=360*spin;rise=.44f*pulse;spread=39*heave;tilt=18*swing;break;
                case 4: // Bell tilts and the cage swings through.
                    bank=43*swing;draw=24*brace;tilt=-24*heave;rise=.31f*pulse;break;
                case 5: // Brand rises behind both wrists, then cuts down.
                    draw=92*brace-39*burst;spread=37*heave;tilt=29*burst;reach=.21f*burst;break;
                case 6: // Turn the anvil across the chest and strike.
                    draw=78*brace-36*burst;yaw=72*swing;rise=-.17f*heave;bank=-17*burst;break;
                case 7: // Pressure forces the furnace vents open.
                    spread=62*burst;rise=.32f*heave;tilt=-21*heave;bank=7*Mathf.Sin(8*Tau*t)*pulse;break;
                case 8: // Bridal train winds up into a flaring spiral.
                    yaw=360*spin;spread=57*burst;rise=.36f*heave;bank=17*swing;break;
                case 9: // Rear up on the hind legs and snap shut.
                    tilt=-31*brace+14*burst;draw=37*brace;reach=.28f*burst;rise=.29f*brace;break;
                case 10: // Cover both eyes, tear away the blindfold.
                    draw=59*brace;spread=73*burst-31*brace;bank=-14*swing;yaw=-29*heave;break;
                case 11: // The comet pitches forward and banks on landing.
                    tilt=-22*brace+26*heave;bank=-28*swing;rise=.49f*heave;reach=.25f*burst;break;
                case 12: // Salute the frozen half, then lift the sovereign.
                    yaw=67*brace-20*heave;draw=44*brace;spread=48*burst;rise=.22f*heave;break;
                case 13: // Tilt the axis of the orbiting instruments.
                    tilt=-17*swing;bank=42*heave;rise=.3f*heave;draw=47*burst;spread=32*brace;break;
                case 14: // Eclipse closes into a disc and opens into a corona.
                    spread=76*burst-43*brace;draw=35*brace;rise=.49f*heave;bank=22*swing;break;
                case 15: // Tear the salt free in two sideways jerks.
                    yaw=42*Mathf.Sin(2*Tau*t)*pulse;tilt=-19*heave;rise=.31f*burst;draw=19*brace;break;
                case 16: // Gather coals to the waist and throw them up.
                    draw=-37*brace+77*heave;spread=47*burst;tilt=17*swing;rise=.32f*burst;break;
                case 17: // Noon dial makes one complete sweep.
                    yaw=-360*spin;tilt=18*heave;bank=-18*swing;rise=.31f*heave;spread=51*heave;break;
                default:
                    float track=(id-18)*.47f;
                    float beat=Mathf.Sin(t*Tau*(1+id%3)+track)*pulse;
                    yaw=(20+3*(id-18))*swing;tilt=16*beat;bank=14*heave;
                    spread=(28+4*(id%5))*burst;draw=28*beat;
                    rise=(.15f+.037f*(id%5))*heave;reach=.13f*beat;break;
            }
            if(last){
                // Second metamorphosis reverses the windup and adds a second recoil.
                float recoil=Arch((t-.58f)/.34f);
                tilt+=18*recoil;draw+=32*recoil;bank-=15*recoil;rise+=.115f*recoil;
            }
            fx.trunk=new Vector3(tilt+12*brace-12*burst,yaw*sign,bank*sign);
            fx.shift=new Vector3(.071f*sign*swing,rise-.1f*brace,reach);
            fx.mask=new Vector3(14*brace-22*burst,18*swing*sign,-8*sign*burst);
            fx.left=new Vector3(draw+9*sign*swing,6*swing,-spread);
            fx.right=new Vector3(draw-9*sign*swing,-6*swing,spread);
            return fx;
        }

        // Locations of 24 faceted motes in sculpt units. They never have a
        // collider or a damage callback and dissolve before the next tell.
        public static Vector3 Mote(int id,int phase,float t,int j){
            float hand=(j%2==0?-1:1)*(phase==2?-1:1);
            float q=j/24f,a=Tau*q,spin=(phase==2?-1:1)*Tau*t;
            float gather=Ramp(t/.39f),release=Ramp((t-.4f)/.59f);
            float r=1.17f-.77f*gather+(phase==2?1.57f:1.19f)*release;
            float y=.16f+1.39f*gather;
            float b=Arch((t-.35f)/.68f);
            float c=Mathf.Cos(a+spin),s=Mathf.Sin(a+spin);
            float u=(j/2)/11f;
            switch(id){
                case 0:return new Vector3(hand*(.67f+.36f*b)+.14f*c,.25f+1.99f*u*gather+.43f*b,.3f*s);
                case 1:return new Vector3(c*r,.23f+(j%3)*.51f+Arch((t-j%3*.21f)/.4f),s*r);
                case 2:return new Vector3(hand*r,.2f+1.85f*u,.25f*s);
                case 3:return new Vector3(hand*(.34f+1.29f*u),1.17f+.51f*c,b-.82f*u);
                case 4:return new Vector3(r*c,2.44f-u*1.94f,r*s);
                case 5:return new Vector3(hand*r*(1-u),.17f+2.46f*u,.27f+c*.15f);
                case 6:return new Vector3((2*u-1)*r,1.29f+hand*(2*u-1)*r,.46f*s);
                case 7:return new Vector3(r*c,.13f+b*(1+.89f*Mathf.Sin(a*4)),r*s);
                case 8:return new Vector3(r*Mathf.Sin(3*a+spin),.22f+q*2.37f,r*Mathf.Cos(3*a+spin));
                case 9:return new Vector3(.58f*c,.35f+.66f*(1+s)+.51f*b,1.2f*b-.4f*u);
                case 10:return new Vector3(r*c,1.82f+b*(.61f-.48f*(j%3==0?0:1)),r*s);
                case 11:return new Vector3(.32f*c,2.43f-u*1.56f,-u*1.68f+1.6f*release);
                case 12:return new Vector3(hand*(.7f+.49f*c),1.38f+.91f*s,.53f*c);
                case 13:return new Vector3(1.32f*c,1.37f+hand*.86f*s,.78f*s);
                case 14:return new Vector3(c*r,1.31f+s*r,-.31f+b*.57f);
                case 15:return new Vector3(hand*(.31f+.55f*u),.15f+b*(.47f+u),.82f-1.58f*u);
                case 16:return new Vector3(c*r,y+1.18f*b-1.22f*release+q*.5f,s*r);
                case 17:return new Vector3(1.43f*c,1.17f+1.16f*s,.39f*Mathf.Sin(3*a+spin));
                default:return new Vector3(c*r,.39f+.15f*(id%5)+b+.41f*Mathf.Sin((2+id%4)*a+spin),s*r);
            }
        }
    }
}
