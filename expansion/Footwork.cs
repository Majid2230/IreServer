using UnityEngine;
namespace Ire
{
    // The same path samples drive the navmesh destination, lean and gait.
    // Forward faces the player. Strafe is mirrored on alternate exchanges.
    public struct Footwork
    {
        public enum Route { Press, Hook, Withdraw, Strafe, Wheel, Crab, Rush, Bound,
                            Glide, Weave, Stamp, Retreat, Drift, Stalk, Scythe, Brake, Skim, Pincer, Dart }
        static readonly Route[,] paths={
            {Route.Drift,Route.Weave,Route.Scythe},    // Neris
            {Route.Stamp,Route.Press,Route.Hook},      // Torv
            {Route.Crab,Route.Hook,Route.Rush},        // Breakwater
            {Route.Glide,Route.Scythe,Route.Weave},    // Vey
            {Route.Drift,Route.Wheel,Route.Retreat},   // Bell
            {Route.Hook,Route.Glide,Route.Bound},      // Serit
            {Route.Press,Route.Stamp,Route.Rush},      // Orren
            {Route.Crab,Route.Stamp,Route.Withdraw},   // Crucible
            {Route.Withdraw,Route.Strafe,Route.Scythe},// Bride
            {Route.Stalk,Route.Bound,Route.Rush},      // Ashmouth
            {Route.Wheel,Route.Press,Route.Weave},     // Ophir
            {Route.Bound,Route.Rush,Route.Scythe},     // Comet
            {Route.Press,Route.Strafe,Route.Hook},     // Crown
            {Route.Wheel,Route.Drift,Route.Glide},     // Astronomer
            {Route.Drift,Route.Withdraw,Route.Wheel},  // Sun
            {Route.Stalk,Route.Rush,Route.Hook},       // Salt
            {Route.Withdraw,Route.Drift,Route.Stamp},  // Coals
            {Route.Strafe,Route.Wheel,Route.Scythe},   // Noon
            {Route.Stalk,Route.Hook,Route.Bound},      // Mirefang
            {Route.Hook,Route.Weave,Route.Strafe},     // Escort
            {Route.Stamp,Route.Withdraw,Route.Press},  // Quarryman
            {Route.Drift,Route.Glide,Route.Scythe},    // Candlekeeper
            {Route.Retreat,Route.Wheel,Route.Drift},   // Thorn Reader
            {Route.Bound,Route.Stalk,Route.Weave},     // Briar
            {Route.Press,Route.Hook,Route.Retreat},    // Watch
            {Route.Stamp,Route.Strafe,Route.Press},    // Judge
            {Route.Glide,Route.Weave,Route.Withdraw},  // Red Veil
            {Route.Wheel,Route.Glide,Route.Retreat},   // Bell Thief
            {Route.Rush,Route.Bound,Route.Stalk},      // Morrow
            {Route.Strafe,Route.Hook,Route.Rush},      // Hunter
            {Route.Glide,Route.Retreat,Route.Wheel}    // Veil
        };
        // Return steps belong to the rig. A bell drifts away to ring, a
        // crab sidles before lunging, a hunter rolls around a flank. Keep
        // the opening path and period independent of player distance.
        static readonly Route[,] returns={
            {Route.Skim,Route.Retreat}, {Route.Brake,Route.Stamp},
            {Route.Crab,Route.Pincer}, {Route.Skim,Route.Weave},
            {Route.Skim,Route.Wheel}, {Route.Dart,Route.Glide},
            {Route.Brake,Route.Rush}, {Route.Pincer,Route.Crab},
            {Route.Skim,Route.Hook}, {Route.Dart,Route.Stalk},
            {Route.Hook,Route.Brake}, {Route.Dart,Route.Scythe},
            {Route.Pincer,Route.Stamp}, {Route.Wheel,Route.Skim},
            {Route.Glide,Route.Skim}, {Route.Dart,Route.Pincer},
            {Route.Skim,Route.Brake}, {Route.Strafe,Route.Dart},
            {Route.Bound,Route.Dart}, {Route.Hook,Route.Brake},
            {Route.Brake,Route.Stamp}, {Route.Drift,Route.Skim},
            {Route.Pincer,Route.Withdraw}, {Route.Dart,Route.Stalk},
            {Route.Press,Route.Pincer}, {Route.Brake,Route.Stamp},
            {Route.Skim,Route.Scythe}, {Route.Drift,Route.Pincer},
            {Route.Dart,Route.Rush}, {Route.Dart,Route.Weave},
            {Route.Skim,Route.Retreat}
        };
        static Route RouteFor(int design,int phase,int turn,bool veil){
            int form=design==12&&veil?30:design;
            int exchange=design==12?turn/2:turn;
            int foot=exchange%4;
            Route approach=paths[form,phase];
            if(foot==0||foot==2)return approach;
            int index=(foot/2+phase)%2;
            Route variation=returns[form,index];
            return variation==approach?returns[form,1-index]:variation;
        }
        public Vector3 goal,tilt;
        public float speed,lift,period,step;
        public Route route;
        public static Footwork Sample(int design,int phase,int turn,bool veil,
                                      float u,Vector3 origin,Vector3 target){
            var result=new Footwork();
            Route path=RouteFor(design,phase,turn,veil);
            result.route=path;
            Vector3 f=target-origin;f.y=0;
            float d=f.magnitude;
            f=d<.01f?Vector3.forward:f/d;
            float side=(turn+design+phase)%2==0?1:-1;
            Vector3 lateral=new Vector3(f.z,0,-f.x)*side;
            u=Mathf.Clamp01(u);
            float rise=Mathf.Sin(Mathf.PI*u),sway=Mathf.Sin(Mathf.PI*2*u);
            float range=2.53f,offset=0,speed=3f,pace=1f,pitch=0,roll=0,yaw=0,lift=0;
            switch(path){
                case Route.Brake:
                    // Show a short dash, plant, then lean back into reach.
                    range=1.83f+1.2f*rise;offset=-1.3f*sway;
                    speed=5.37f-2.58f*rise;pace=.91f;pitch=17*sway;roll=7;lift=-.08f;break;
                case Route.Skim:
                    range=3.25f+1.2f*sway;offset=2.52f*rise;
                    speed=4.21f;pace=.94f;pitch=-12*sway;roll=25*rise;lift=.33f;break;
                case Route.Pincer:
                    range=2.33f;offset=2.98f-3.83f*u;
                    speed=3.1f+1.8f*rise;pace=.89f;pitch=8;roll=18*sway;yaw=-24;break;
                case Route.Dart:
                    range=1.7f+1.64f*(1-u);offset=1.61f*sway;
                    speed=3.29f+2.95f*u;pace=.75f;pitch=13;roll=-17*sway;lift=.13f;break;
                case Route.Press:
                    range=1.64f;offset=.55f;speed=3.46f;pace=.82f;pitch=10;break;
                case Route.Hook:
                    range=2.28f;offset=2.75f-1.58f*u;speed=4.51f;pace=.91f;
                    yaw=21;roll=13;pitch=7;break;
                case Route.Withdraw:
                    range=4.29f;offset=1.1f;speed=3.49f;pace=.86f;
                    pitch=-13;roll=4;break;
                case Route.Strafe:
                    range=Mathf.Clamp(d,2.14f,3.88f);offset=2.47f;
                    speed=3.76f;pace=.75f;roll=-13;yaw=9;break;
                case Route.Wheel:
                    range=3.22f;offset=2.7f;speed=3.72f;pace=1.04f;
                    pitch=-4;yaw=26;roll=9;lift=.087f;break;
                case Route.Crab:
                    range=2.94f;offset=2.34f;speed=3.31f;pace=1.18f;
                    roll=9*sway;yaw=-22;lift=.08f*Mathf.Abs(sway);break;
                case Route.Rush:
                    range=1.74f;offset=.25f;speed=5.97f;pace=.62f;pitch=19;lift=-.09f;break;
                case Route.Bound:
                    range=1.93f;offset=1.57f;speed=4.81f;pace=.78f;
                    pitch=-19*sway;roll=7;lift=.31f;break;
                case Route.Glide:
                    range=3.73f;offset=2.3f;speed=4.4f;pace=.99f;
                    pitch=7;roll=25;lift=.22f;break;
                case Route.Weave:
                    range=2.1f;offset=2.2f*Mathf.Cos(Mathf.PI*u);
                    speed=4.94f;pace=1.06f;roll=-8*offset;yaw=9*offset;break;
                case Route.Stamp:
                    range=1.92f;offset=.54f;speed=2.21f+1.37f*rise;pace=1.12f;
                    roll=12*sway;lift=-.091f*Mathf.Abs(sway);pitch=6;break;
                case Route.Retreat:
                    range=4.65f;offset=-1.81f;speed=4.55f;pace=.79f;
                    pitch=-12;roll=-14;lift=.14f;break;
                case Route.Drift:
                    range=3.86f;offset=1.58f;speed=2.72f;pace=1.17f;
                    pitch=7*sway;roll=11;lift=.255f;break;
                case Route.Stalk:
                    range=2.1f;offset=-1.22f;speed=3.01f;pace=.94f;
                    pitch=8;yaw=-17;lift=-.16f;break;
                case Route.Scythe:
                    range=2.37f;offset=3.56f;speed=5.18f;pace=.88f;
                    pitch=7;roll=24;yaw=32;lift=.11f;break;
            }
            // Close long separations before orbiting. Keep chasing even
            // after the stepping interval if the player is still retreating.
            if(d>6.25f){range=1.72f;offset*=.16f;speed=Mathf.Max(4.88f,speed);}
            result.goal=target-f*range+lateral*offset;
            result.speed=speed*(1+.045f*phase);
            result.period=pace*(1-.065f*phase);
            result.lift=lift*rise;
            result.step=side*rise;
            result.tilt=new Vector3(pitch,yaw*side,roll*side)*rise;
            return result;
        }
    }
}
