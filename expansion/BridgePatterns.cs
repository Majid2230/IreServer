using UnityEngine;
using Motion=Ire.StrikePlan.Motion;
using Move=Ire.StrikePlan.Move;

namespace Ire
{
    // Geometry for the late Bridge. The same StrikeZone points that are
    // drawn are tested by the game, including the safe eye of a ring.
    public static class BridgePatterns
    {
        public static int Keeper(int id){
            return id==350506?1:id==360506?2:id==370506?3:0;
        }

        // Every third turn is a family-specific spell. The physical turns
        // continue to use the original swing tests, stagger and parry timing.
        public static bool Cast(int id,int turn,int stage,int beat,Vector3 src,Vector3 prey,StrikePlan a){
            int who=Keeper(id);
            if(who==0 || turn%3!=0)return false;
            Vector3 dir=prey-src;dir.y=0;
            a.forward=dir.sqrMagnitude<.001f?Vector3.forward:dir.normalized;
            a.side=new Vector3(a.forward.z,0,-a.forward.x);
            a.kind=Move.Ripples; // grounded string locks aim through its last beat
            a.beat=beat;a.count=0;a.melee=false;a.travel=0;a.origin=src;a.prey=prey;
            int n=stage+2;
            bool last=beat+1==n;
            bool mirror=(turn/3)%2==1;
            float pause=last?.96f:.34f;
            Vector3 f=a.forward,s=a.side;
            if(who==1){
                // Wakekeeper. Two bells travel inwards. The third sounds
                // under your old footprint. The fourth returns to the rim.
                a.Timing(beat%2==0?Motion.Rise:Motion.Sink,beat==0?1.57f:1.06f,3510,pause,n);
                Vector3 bell=mirror?Vector3.Lerp(src,prey,.46f):src;
                if(beat==0)a.Disc(bell,7.92f,4.05f);
                if(beat==1)a.Disc(bell,4.03f,1.58f);
                if(beat==2)a.Disc(prey,1.84f);
                if(beat==3)a.Disc(bell,6.81f,2.35f);
            }else if(who==2){
                // Nail Saint. Two perpendicular lines share a footprint.
                // A double blow leaves a safe channel along the old seam.
                a.Timing(beat%2==0?Motion.Hammer:Motion.Stomp,beat==0?1.5f:1.07f,3770,pause,n);
                Vector3 cross=mirror?f:s,along=mirror?s:f;
                if(beat==0)a.Strip(prey-along*5.1f,prey+along*5.1f,1.01f);
                if(beat==1)a.Strip(prey-cross*5.1f,prey+cross*5.1f,1.02f);
                if(beat==2)for(int i=-1;i<=1;i+=2){
                    Vector3 p=prey+along*(i*2.37f);
                    a.Strip(p-cross*5,p+cross*5,1.07f);
                }
                if(beat==3)for(int i=-1;i<=1;i++)a.Disc(prey+cross*(i*2.76f),1.43f);
            }else{
                // Last Door. Gates swing one fifth of the distance between
                // openings each beat. A small inner refuge remains accessible.
                a.Timing(last?Motion.Unfurl:Motion.Spiral,beat==0?1.6f:1.13f,3540,pause,n);
                int arms=stage==0?3:4;
                float step=360f/arms;
                for(int i=0;i<arms;i++)
                    a.Arc(src,(i+beat*(mirror?-.20f:.20f))*step,9.45f,step*.21f,1.64f);
                if(last&&stage==2)a.Disc(src,1.32f);
            }
            return true;
        }

        public static StrikeZone Trap(int league,int floor,int cycle,Vector3 source,Vector3 target){
            Vector3 delta=target-source;delta.y=0;
            var axis=delta.sqrMagnitude<.001f?Vector3.forward:delta.normalized;
            var z=new StrikeZone{center=target,axis=axis,halfAngle=180};
            int style=(league-6+(floor>40?cycle%3:0))%3;
            if(floor==20){
                // The span runs between the two living sentries.
                z.center=source;z.width=.86f;z.radius=delta.magnitude;
            }else if(style==0){
                z.center-=axis*1.92f;z.radius=3.54f;z.inner=1.12f;
            }else if(style==1){
                if(cycle%2==1)z.axis=z.Right;
                z.center-=z.axis*4.7f;z.radius=9.4f;z.width=.87f;
            }else z.radius=1.81f;
            return z;
        }
    }
}
