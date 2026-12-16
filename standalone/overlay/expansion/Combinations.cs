using UnityEngine;
namespace Ire
{
    public sealed partial class StrikePlan
    {
        // Each rig has two extra techniques. A sequence can only re-aim on
        // a designated wind-up. Every pulse, including an echo, has its own
        // full warning, strike, parry classification and recovery window.
        enum Ground {
            CutLeft, CutRight, Pierce, Hammerhead, RakeLow, RakeHigh, Ram,
            Ford, TowNet, Silt, Hull, Buoy, Keel, Gate, Breakers, Slip,
            Glass, River, ForkWave, Peal, Still, Foam,
            BrandLine, Signature, Cauterize, BrandFork, Rods, ArcSpark,
            IronLip, ChannelIron, Slag, Aisle, Tulle, Hemline, Chimney,
            AshFan, Blast, CutOut, ShadeGap, EclipseCross, Tail, Shards,
            CometFork, Portcullis, Rampart, RoyalWrit, North, Planet,
            Constellation, ZenithLine, Sunrise, SunWheel, Hearth,
            SaltTeeth, Spit, Brine, CoalPath, Kilns, Noon, Dial,
            Mud, Teeth, Reeds, ShadowEdge, Duelist, Crag, Fissure,
            Wick, WickPair, Seed, Climber, Rutted, Tusk, Chains, Noose,
            Seal, Inquest, Braid, Thread, Clang, Toll, Crescent, Pack,
            Arrows, Treeline, Winter, Loom, Diamond
        }
        struct CueStep {
            public Motion motion;
            public Ground ground;
            public int duration,rate,offset;
            public bool aim;
            public bool contact {get{return ground<=Ground.Ram;}}
            public CueStep(Motion pose,Ground effect,int windup,int power,int position=0,bool reacquire=false){
                motion=pose;ground=effect;duration=windup;rate=power;offset=position;aim=reacquire;
            }
        }
        // Duration uses hundredths of a second. A positive or negative
        // position selects the lane or bearing in the current attack.
        static readonly CueStep[][] techniques={
            // Neris. Break the ford, then drag the two banks shut.
            new[]{ // LanternFord
                new CueStep(Motion.Pluck,Ground.Ford,124,3920),
                new CueStep(Motion.Dive,Ground.Silt,106,3580,-1)},
            new[]{ // UndertowNet
                new CueStep(Motion.Hook,Ground.CutLeft,112,2920),
                new CueStep(Motion.Skim,Ground.TowNet,118,3380),
                new CueStep(Motion.Reel,Ground.Ford,94,3380,2),
                new CueStep(Motion.Grasp,Ground.Silt,132,4110,1,true)},
            // Torv. Knock, wait, and return through the hollow pitch.
            new[]{ // KeelKnock
                new CueStep(Motion.Stomp,Ground.Keel,149,5140,1)},
            new[]{ // SoundingDepth
                new CueStep(Motion.Overarm,Ground.Hammerhead,168,4230),
                new CueStep(Motion.Lift,Ground.Buoy,93,2720),
                new CueStep(Motion.Stomp,Ground.Hull,120,3150,0,true),
                new CueStep(Motion.Sink,Ground.Keel,102,3620,-1)},
            // Breakwater. Pass the hinge, then change sides.
            new[]{ // HingedGate
                new CueStep(Motion.Brace,Ground.Gate,154,3810,1),
                new CueStep(Motion.Scuttle,Ground.Slip,114,3830)},
            new[]{ // BrokenJetty
                new CueStep(Motion.Ram,Ground.Ram,116,3470),
                new CueStep(Motion.Brace,Ground.Breakers,112,2850,0),
                new CueStep(Motion.Stomp,Ground.Gate,149,3370,-2,true),
                new CueStep(Motion.Fold,Ground.Slip,96,3590)},
            // Vey. A mirror crossing then a hooked reverse current.
            new[]{ // WakeMirror
                new CueStep(Motion.Wing,Ground.Glass,115,3330,1),
                new CueStep(Motion.Roll,Ground.Glass,92,3250,-1)},
            new[]{ // Estuary
                new CueStep(Motion.Skim,Ground.River,121,3170),
                new CueStep(Motion.Reel,Ground.ForkWave,95,2850,1),
                new CueStep(Motion.Wing,Ground.ForkWave,108,3030,-1),
                new CueStep(Motion.Dive,Ground.Silt,127,3850,1,true)},
            // Bell. Stay off the ringing banks and cross the hollow.
            new[]{ // TollingPool
                new CueStep(Motion.Cry,Ground.Peal,128,3330,1),
                new CueStep(Motion.Shiver,Ground.Peal,96,3030,2),
                new CueStep(Motion.Sink,Ground.Peal,130,3770)},
            new[]{ // Soundless
                new CueStep(Motion.Pluck,Ground.Still,138,3260),
                new CueStep(Motion.Unfurl,Ground.Foam,103,3010,0),
                new CueStep(Motion.Cry,Ground.Peal,111,3380,1),
                new CueStep(Motion.Lift,Ground.Ford,129,4070,0,true)},
            // Serit. The brand writes itself across the road.
            new[]{ // FireWriting
                new CueStep(Motion.Thrust,Ground.Pierce,95,3150,1),
                new CueStep(Motion.Flare,Ground.Signature,135,4160)},
            new[]{ // Cautery
                new CueStep(Motion.Reap,Ground.CutLeft,103,2780,2),
                new CueStep(Motion.Backhand,Ground.CutRight,81,2470,0,true),
                new CueStep(Motion.Flare,Ground.BrandFork,124,2950),
                new CueStep(Motion.Cast,Ground.BrandLine,96,2690),
                new CueStep(Motion.Lift,Ground.Cauterize,142,3710,2,true)},
            // Orren. Nine sparks in three triads, then the hammer falls.
            new[]{ // CopperPosts
                new CueStep(Motion.Drawback,Ground.Rods,153,3360,1),
                new CueStep(Motion.Hammer,Ground.Rods,91,3520,-1)},
            new[]{ // Ninefold
                new CueStep(Motion.Overarm,Ground.Hammerhead,163,3740),
                new CueStep(Motion.Stomp,Ground.ArcSpark,99,2640,15),
                new CueStep(Motion.Backhand,Ground.Rods,105,2740,-1,true),
                new CueStep(Motion.Lift,Ground.ArcSpark,96,2630,75),
                new CueStep(Motion.Hammer,Ground.Hammerhead,154,4110,0,true)},
            // Crucible. The centerline left cool in the pour ignites last.
            new[]{ // FurnaceMouth
                new CueStep(Motion.Rise,Ground.IronLip,136,3660),
                new CueStep(Motion.Sink,Ground.Slag,109,3490,1)},
            new[]{ // PouringIron
                new CueStep(Motion.Brace,Ground.ChannelIron,134,2560,2),
                new CueStep(Motion.Unfurl,Ground.ChannelIron,101,2370,0),
                new CueStep(Motion.Shiver,Ground.ChannelIron,97,2430,-2),
                new CueStep(Motion.Stomp,Ground.IronLip,143,3150),
                new CueStep(Motion.Flare,Ground.BrandLine,121,3970,0,true)},
            // Bride. Step from the aisle through the hem.
            new[]{ // WeddingMarch
                new CueStep(Motion.Pluck,Ground.Aisle,130,3190),
                new CueStep(Motion.Wing,Ground.Tulle,110,3190,1),
                new CueStep(Motion.Sweep,Ground.Tulle,95,3440,-1)},
            new[]{ // Unpicked
                new CueStep(Motion.Hook,Ground.CutRight,98,2660,4),
                new CueStep(Motion.Reel,Ground.Hemline,123,2500,45),
                new CueStep(Motion.Skim,Ground.Aisle,108,2670,0,true),
                new CueStep(Motion.Unfurl,Ground.Hemline,101,2820,0),
                new CueStep(Motion.Flare,Ground.Cauterize,134,3590,-1)},
            // Ashmouth. Lure the blast into a spent chimney.
            new[]{ // SmokeStack
                new CueStep(Motion.Sink,Ground.Chimney,129,3400,0),
                new CueStep(Motion.Cry,Ground.AshFan,115,3450,21)},
            new[]{ // AshBreath
                new CueStep(Motion.Pounce,Ground.Ram,105,2870,4),
                new CueStep(Motion.Snap,Ground.CutLeft,83,2510,-9,true),
                new CueStep(Motion.Cry,Ground.AshFan,128,2780,0),
                new CueStep(Motion.Shiver,Ground.AshFan,98,2720,24),
                new CueStep(Motion.Flare,Ground.Blast,140,3620,0,true)},
            // Ophir. Widen his blind side and turn through the narrow crown.
            new[]{ // BlindArc
                new CueStep(Motion.Sweep,Ground.CutOut,140,3740,35),
                new CueStep(Motion.Reap,Ground.ShadeGap,107,3190,15)},
            new[]{ // BlindSpot
                new CueStep(Motion.Hook,Ground.CutLeft,110,2420,8),
                new CueStep(Motion.Backhand,Ground.CutRight,84,2230,2,true),
                new CueStep(Motion.Fold,Ground.ShadeGap,124,2290,0),
                new CueStep(Motion.Reap,Ground.ShadeGap,101,2210,54),
                new CueStep(Motion.Pluck,Ground.EclipseCross,129,2400,26,true),
                new CueStep(Motion.Spin,Ground.CutOut,149,3470,-22)},
            // Comet. Falling shards give way to the twin tail, then the jaw.
            new[]{ // MeteorWake
                new CueStep(Motion.Dive,Ground.Tail,121,3460,1),
                new CueStep(Motion.Wing,Ground.Shards,96,3070,44)},
            new[]{ // TwinTails
                new CueStep(Motion.Snap,Ground.Ram,102,2370,7),
                new CueStep(Motion.Dive,Ground.Tail,121,2140,-1),
                new CueStep(Motion.Fold,Ground.CometFork,126,2210),
                new CueStep(Motion.Roll,Ground.Tail,110,2270,1,true),
                new CueStep(Motion.Shiver,Ground.Shards,96,2300,-8),
                new CueStep(Motion.Pounce,Ground.RakeLow,137,3530,0,true)},
            // Crown. Four beats or fewer per warden, even during a handoff.
            new[]{ // ShieldCourt
                new CueStep(Motion.Brace,Ground.Portcullis,135,3330),
                new CueStep(Motion.Hammer,Ground.Rampart,125,3410,0)},
            new[]{ // Censure
                new CueStep(Motion.Ram,Ground.Ram,116,2800),
                new CueStep(Motion.Swing,Ground.CutRight,97,2540,2,true),
                new CueStep(Motion.Stomp,Ground.RoyalWrit,136,2910),
                new CueStep(Motion.Overarm,Ground.Hammerhead,155,3550,4,true)},
            // Astronomer. Leap out of the triangle before the orbit turns.
            new[]{ // NorthStar
                new CueStep(Motion.Pluck,Ground.North,114,3180,1),
                new CueStep(Motion.Cast,Ground.Planet,115,3250,0)},
            new[]{ // GrandOrbit
                new CueStep(Motion.Unfurl,Ground.Planet,139,2260,12),
                new CueStep(Motion.Lift,Ground.North,106,2260,-1),
                new CueStep(Motion.Spiral,Ground.Constellation,134,2360,0),
                new CueStep(Motion.Shiver,Ground.Constellation,101,2180,28),
                new CueStep(Motion.Fold,Ground.Planet,119,2440,72,true),
                new CueStep(Motion.Cry,Ground.North,142,3450,1)},
            // Sun. Two spokes, two beams, then cross the dying ring.
            new[]{ // Daybreak
                new CueStep(Motion.Rise,Ground.Sunrise,130,3290),
                new CueStep(Motion.Flare,Ground.ZenithLine,110,3350,90)},
            new[]{ // SixSuns
                new CueStep(Motion.Unfurl,Ground.SunWheel,140,2280,0),
                new CueStep(Motion.Spin,Ground.SunWheel,102,2160,42),
                new CueStep(Motion.Drawback,Ground.ZenithLine,129,2320,38,true),
                new CueStep(Motion.Wing,Ground.ZenithLine,98,2310,-38),
                new CueStep(Motion.Rise,Ground.Sunrise,135,2370),
                new CueStep(Motion.Flare,Ground.Hearth,154,3360,0,true)},
            // Salt Collector. Crystals split the incoming surf.
            new[]{ // BrineComb
                new CueStep(Motion.Reel,Ground.Spit,134,3740),
                new CueStep(Motion.Grasp,Ground.SaltTeeth,121,3320,1)},
            new[]{ // SaltPan
                new CueStep(Motion.Scoop,Ground.RakeLow,122,3060),
                new CueStep(Motion.Fold,Ground.Brine,113,2940),
                new CueStep(Motion.Pounce,Ground.SaltTeeth,119,3130,-1,true),
                new CueStep(Motion.Cry,Ground.Ford,127,3830)},
            // Mother of Coals. Cross her path between burning braids.
            new[]{ // Kindling
                new CueStep(Motion.Wing,Ground.CoalPath,143,4690,1)},
            new[]{ // KilnRoad
                new CueStep(Motion.Pluck,Ground.Kilns,125,2940),
                new CueStep(Motion.Reap,Ground.CoalPath,106,2690,-1),
                new CueStep(Motion.Flare,Ground.CoalPath,96,2630,1),
                new CueStep(Motion.Wing,Ground.Wick,122,3150,2,true)},
            // Keeper of Noon. Enter the shadow where the clock hand was.
            new[]{ // NoonCrossing
                new CueStep(Motion.Cast,Ground.Noon,128,3420,1),
                new CueStep(Motion.Sink,Ground.Noon,106,3100,-1)},
            new[]{ // VanishingHour
                new CueStep(Motion.Unfurl,Ground.Dial,140,2910,0),
                new CueStep(Motion.Coil,Ground.Dial,105,2830,56),
                new CueStep(Motion.Fold,Ground.Noon,125,3370,1,true),
                new CueStep(Motion.Cry,Ground.Hearth,136,3700)},
            // Mirefang
            new[]{ // MireTrap
                new CueStep(Motion.Sink,Ground.Mud,139,4330)},
            new[]{ // ReedJaw
                new CueStep(Motion.Snap,Ground.Ram,105,2830,-1),
                new CueStep(Motion.Grasp,Ground.Teeth,123,3470),
                new CueStep(Motion.Pounce,Ground.Reeds,139,3950)},
            // Escort
            new[]{ // FeintCut
                new CueStep(Motion.Drawback,Ground.CutLeft,143,3510,3),
                new CueStep(Motion.Backhand,Ground.CutRight,88,2980,-4)},
            new[]{ // LastEscort
                new CueStep(Motion.Thrust,Ground.Pierce,98,2590,-2),
                new CueStep(Motion.Reel,Ground.ShadowEdge,128,2970),
                new CueStep(Motion.Skim,Ground.Duelist,119,3980,0,true)},
            // Quarryman
            new[]{ // LooseStone
                new CueStep(Motion.Lift,Ground.Crag,154,4990)},
            new[]{ // Sunder
                new CueStep(Motion.Swing,Ground.RakeHigh,118,3170,7),
                new CueStep(Motion.Stomp,Ground.Fissure,117,3110,-1),
                new CueStep(Motion.Hammer,Ground.Crag,153,4260,0,true)},
            // Candlekeeper
            new[]{ // VigilFlame
                new CueStep(Motion.Rise,Ground.Wick,133,4720,1)},
            new[]{ // Relight
                new CueStep(Motion.Fold,Ground.WickPair,130,3350),
                new CueStep(Motion.Cast,Ground.Wick,107,3160,-2),
                new CueStep(Motion.Unfurl,Ground.BrandLine,127,3720,0,true)},
            // Thorn Reader
            new[]{ // ThornBed
                new CueStep(Motion.Pluck,Ground.Seed,129,3130,1),
                new CueStep(Motion.Grasp,Ground.Seed,114,3430,-1)},
            new[]{ // Brambles
                new CueStep(Motion.Hook,Ground.CutLeft,109,2960,-7),
                new CueStep(Motion.Reel,Ground.Climber,136,3020),
                new CueStep(Motion.Cast,Ground.Seed,114,3470,0,true)},
            // Briar
            new[]{ // TuskHook
                new CueStep(Motion.Scoop,Ground.Tusk,146,4540,1)},
            new[]{ // RootRun
                new CueStep(Motion.Ram,Ground.Ram,116,2800,13),
                new CueStep(Motion.Stomp,Ground.Rutted,129,2920,1),
                new CueStep(Motion.Pounce,Ground.Tusk,133,3690,-1,true)},
            // Sable Watch
            new[]{ // Manacle
                new CueStep(Motion.Cast,Ground.Chains,116,3130),
                new CueStep(Motion.Reel,Ground.Noose,126,3500)},
            new[]{ // Scaffold
                new CueStep(Motion.Hook,Ground.CutLeft,104,2570,-6),
                new CueStep(Motion.Thrust,Ground.Pierce,89,2470,2,true),
                new CueStep(Motion.Grasp,Ground.Noose,129,2940),
                new CueStep(Motion.Reap,Ground.Chains,120,3500)},
            // Bronze Judge
            new[]{ // Plea
                new CueStep(Motion.Lift,Ground.Seal,151,4430)},
            new[]{ // Retrial
                new CueStep(Motion.Drawback,Ground.Hammerhead,155,3580,9),
                new CueStep(Motion.Stomp,Ground.Inquest,114,2730,32),
                new CueStep(Motion.Swing,Ground.Inquest,99,2690,-32),
                new CueStep(Motion.Hammer,Ground.Seal,152,3870,0,true)},
            // Red Veil
            new[]{ // RibbonDance
                new CueStep(Motion.Wing,Ground.Braid,122,3060,1),
                new CueStep(Motion.Roll,Ground.Braid,98,3270,-1)},
            new[]{ // Unravel
                new CueStep(Motion.Reap,Ground.RakeLow,110,2750,-7),
                new CueStep(Motion.Skim,Ground.Thread,113,2630),
                new CueStep(Motion.Pluck,Ground.Braid,129,2920,-1,true),
                new CueStep(Motion.Sweep,Ground.RakeHigh,122,3830,6)},
            // Bell Thief
            new[]{ // ChimeTheft
                new CueStep(Motion.Pluck,Ground.Clang,130,3270,1),
                new CueStep(Motion.Sink,Ground.Clang,111,3490,-1)},
            new[]{ // Discord
                new CueStep(Motion.Shiver,Ground.Toll,133,2710,2),
                new CueStep(Motion.Cry,Ground.Toll,93,2540,0),
                new CueStep(Motion.Pluck,Ground.Clang,122,2870,1,true),
                new CueStep(Motion.Stomp,Ground.Toll,138,4010,-1)},
            // Morrow
            new[]{ // BrokenMoon
                new CueStep(Motion.Wing,Ground.Crescent,117,3420,69),
                new CueStep(Motion.Pounce,Ground.Pack,115,3180,32)},
            new[]{ // PackHunt
                new CueStep(Motion.Pounce,Ground.Ram,116,2950,-14),
                new CueStep(Motion.Snap,Ground.CutRight,81,2280,6,true),
                new CueStep(Motion.Cry,Ground.Pack,128,2610,0),
                new CueStep(Motion.Grasp,Ground.Pack,97,2510,60),
                new CueStep(Motion.Dive,Ground.Mud,134,3540,0,true)},
            // First Hunter
            new[]{ // BarbedShot
                new CueStep(Motion.Cast,Ground.Arrows,132,3670,0),
                new CueStep(Motion.Reel,Ground.Treeline,103,3350,1)},
            new[]{ // QuarryTrail
                new CueStep(Motion.Thrust,Ground.Pierce,96,2560,2),
                new CueStep(Motion.Sweep,Ground.RakeLow,88,2340,3,true),
                new CueStep(Motion.Cast,Ground.Treeline,138,2730,-1),
                new CueStep(Motion.Pluck,Ground.Arrows,94,2490,12),
                new CueStep(Motion.Lunge,Ground.Duelist,136,3720,0,true)},
            // Veil. Keep the moving frost panes clear of Crown's physical strikes.
            new[]{ // WinterCourt
                new CueStep(Motion.Unfurl,Ground.Winter,144,3010,1),
                new CueStep(Motion.Pluck,Ground.Loom,111,3300,1)},
            new[]{ // RimeLoom
                new CueStep(Motion.Lift,Ground.Loom,135,2600,-2),
                new CueStep(Motion.Fold,Ground.Loom,106,2540,2),
                new CueStep(Motion.Shiver,Ground.Winter,126,2750,-1,true),
                new CueStep(Motion.Cry,Ground.Diamond,143,3440)},
        };
        void Technique(Move move,int b,int sign){
            var path=techniques[(int)move-(int)Move.LanternFord];
            var step=path[b];
            melee=step.contact;
            int n=path.Length;
            bool last=b==n-1;
            // Split longer attacks into readable groups of two or three.
            // Never take away the punish window to fit the extra contacts.
            float pause=last?(n>=5?1.48f:n>=3?1.16f:.86f):
                n>=4 && (b==1||n==6&&b==3)?.93f:.37f;
            Timing(step.motion,step.duration*.01f,step.rate,pause,n);
            windup=step.duration>=128?.076f:step.duration<=88?-.105f:b%2==0?.036f:-.046f;
            int k=step.offset;
            float lr=sign;
            Vector3 p=origin,t=prey,f=forward,s=side;
            switch(step.ground){
                // The contact solver uses these same arcs, not the casting
                // surface. FitContact clamps their reach to the actor.
                case Ground.CutLeft:Arc(p,-lr*(39+k),3.93f,67);break;
                case Ground.CutRight:Arc(p,lr*(42+k),3.88f,71);break;
                case Ground.Pierce:Strip(p,p+f*3.88f+s*(.12f*k),.78f);break;
                case Ground.Hammerhead:Arc(p,lr*(11+k),3.98f,39);break;
                case Ground.RakeLow:Arc(p,-lr*(61+k),3.92f,93);break;
                case Ground.RakeHigh:Arc(p,lr*(48+k),3.98f,87);break;
                case Ground.Ram:Arc(p,lr*(4+k),3.99f,49);break;

                // Drowned City. Broken banks and lanes with moving openings.
                case Ground.Ford:
                    spell=Spell.Breaker;
                    Strip(t-s*5.85f+f*k,t+s*5.85f+f*k,1.01f);break;
                case Ground.TowNet:
                    spell=Spell.Breaker;
                    for(int i=-1;i<=1;i+=2)Strip(p+s*i*3.44f,t+f*3.3f+s*i*.31f,.82f);break;
                case Ground.Silt:
                    for(int i=-1;i<=1;i++)Disc(t+s*(2.44f*i)+f*(i==0?0:k*1.57f),i==0?1.52f:1.06f);
                    break;
                case Ground.Hull:
                    spell=Spell.Pillar;
                    Disc(t+f*k,1.8f);Disc(t+s*3.66f-f*k,1.33f);break;
                case Ground.Buoy:
                    spell=Spell.Choir;
                    Disc(p+f*3.82f,3.12f,1.49f);Disc(p+f*8.4f,1.37f);break;
                case Ground.Keel:
                    spell=Spell.Breaker;
                    Strip(p+s*k*1.28f,p+f*10.64f-s*k*1.48f,1.21f);break;
                case Ground.Gate:
                    spell=Spell.Breaker;
                    for(int i=-1;i<=1;i+=2)Strip(t+s*(k+3.52f*i)-f*4.65f,t+s*(k+3.52f*i)+f*4.65f,1.83f);break;
                case Ground.Breakers:
                    for(int i=0;i<3;i++)Arc(p,lr*(k+120*i),8.9f,31,2.23f);break;
                case Ground.Slip:
                    Disc(p+f*3.23f,2.23f);Disc(p+f*7.71f,2.07f);break;
                case Ground.Glass:
                    spell=Spell.Breaker;
                    Strip(t-s*4.28f-f*k*3.34f,t+s*4.28f+f*k*3.34f,.86f);break;
                case Ground.River:
                    spell=Spell.Breaker;
                    Strip(p+s*3.77f,p+f*10.66f-s*2.53f,.82f);
                    Strip(p-s*3.77f,p+f*10.66f+s*2.53f,.82f);break;
                case Ground.ForkWave:
                    spell=Spell.Breaker;
                    for(int i=-1;i<=1;i+=2)Strip(t-s*i*5.6f+f*k*.96f,t+s*i*1.61f-f*k*2.1f,1.15f);break;
                case Ground.Peal:
                    spell=Spell.Choir;
                    Disc(p,3.23f+k*2.65f,k==0?0:1.2f+k*2.65f);break;
                case Ground.Still:
                    spell=Spell.Choir;
                    Disc(t,1.19f);Disc(t,6.23f,3.38f);break;
                case Ground.Foam:
                    spell=Spell.Breaker;
                    for(int i=-1;i<=1;i+=2)Strip(t+s*5*i+f*k,t+s*1.26f*i+f*k,1.22f);break;

                // Foundry. Igniting seams, hammer sparks and alternating kilns.
                case Ground.BrandLine:
                    spell=Spell.Fireline;
                    Strip(p+s*k*1.63f,p+f*11.22f+s*k*1.63f,.91f);break;
                case Ground.Signature:
                    spell=Spell.Fireline;
                    Strip(p+f*1.24f-s*3.66f,p+f*1.24f+s*3.66f,.76f);
                    Strip(p+f*1.24f+s*3.66f,p+f*7.92f-s*3.66f,.76f);
                    Strip(p+f*7.92f-s*3.66f,p+f*7.92f+s*3.66f,.76f);break;
                case Ground.Cauterize:
                    spell=Spell.Fireline;
                    Strip(t-s*5.58f-f*k,t+s*5.58f+f*k,1.19f);break;
                case Ground.BrandFork:
                    spell=Spell.Fireline;
                    for(int i=-1;i<=1;i+=2)Strip(p+f*1.62f,p+f*10.44f+s*4.26f*i,.83f);break;
                case Ground.Rods:
                    spell=Spell.Pillar;
                    for(int i=-1;i<=1;i++)Disc(t+s*i*2.81f+f*k*(i==0?0:1.55f),1.16f);break;
                case Ground.ArcSpark:
                    spell=Spell.Pillar;
                    for(int i=0;i<3;i++)Disc(t+Dir(f,lr*(i*120+k))*2.64f,1.43f);break;
                case Ground.IronLip:
                    spell=Spell.Coals;
                    Disc(p,6.94f,4.07f);Disc(p,2.01f);break;
                case Ground.ChannelIron:
                    spell=Spell.Fireline;
                    for(int i=-1;i<=1;i+=2)Strip(t+s*i*5.6f+f*k,t+s*i*1.42f+f*k,1.14f);break;
                case Ground.Slag:
                    spell=Spell.Coals;
                    for(int i=-1;i<=1;i++)Disc(p+f*(3.3f+i*1.95f)+s*(i==0?0:k*2.42f),1.43f);break;
                case Ground.Aisle:
                    spell=Spell.Fireline;
                    for(int i=-1;i<=1;i+=2)Strip(p+s*i*1.93f,p+s*i*2.84f+f*11.22f,1.08f);break;
                case Ground.Tulle:
                    spell=Spell.Fireline;
                    Strip(t+s*5.7f-f*k*3.86f,t-s*5.7f+f*k*3.86f,.86f);break;
                case Ground.Hemline:
                    spell=Spell.Coals;
                    for(int i=0;i<4;i++)Disc(t+Dir(f,lr*(k+i*90))*2.68f,1.26f);break;
                case Ground.Chimney:
                    spell=Spell.Coals;
                    Disc(t+f*k,1.61f);Disc(t-f*2.1f+s*2.1f,1.05f);break;
                case Ground.AshFan:
                    for(int i=-1;i<=1;i++)Arc(p,lr*(k+47*i),10.53f,13,1.29f);break;
                case Ground.Blast:
                    spell=Spell.Fireline;
                    for(int i=-1;i<=1;i++)Strip(t-f*4.7f+s*i*2.92f,t+f*4.7f+s*i*2.92f,.79f);break;

                // Vanished Sun. Follow the open spoke or cross a dying ray.
                case Ground.CutOut:
                    Arc(p,lr*(k+180),8.77f,143,2.36f);Disc(p,1.38f);break;
                case Ground.ShadeGap:
                    spell=Spell.Orbit;
                    for(int i=0;i<3;i++)Arc(p,lr*(k+i*120),9.22f,34,1.43f);break;
                case Ground.EclipseCross:
                    spell=Spell.Orbit;
                    for(int i=0;i<2;i++){
                        Vector3 line=Dir(f,lr*(k+i*90));
                        Strip(t-line*4.78f,t+line*4.78f,.86f);
                    }break;
                case Ground.Tail:
                    spell=Spell.Ice;
                    for(int i=0;i<3;i++)Disc(t+f*(i-1)*2.47f+s*k*i*.83f,1.33f);break;
                case Ground.Shards:
                    spell=Spell.Ice;
                    for(int i=0;i<4;i++)Disc(p+Dir(f,lr*(k+i*91))*3.36f,1.33f);break;
                case Ground.CometFork:
                    for(int i=-1;i<=1;i+=2)Strip(p+s*i*3.35f,p+f*11.28f+s*i*.46f,.8f);
                    Strip(p,p+f*11.28f, .65f);break;
                case Ground.Portcullis:
                    for(int i=-1;i<=1;i++)Strip(p+f*2.21f+s*i*3.12f,p+f*9.61f+s*i*2.56f,.64f);break;
                case Ground.Rampart:
                    Disc(p,5.24f,2.09f);Arc(p,lr*k,8.66f,27,5.84f);break;
                case Ground.RoyalWrit:
                    for(int i=-1;i<=1;i+=2)Strip(t+s*4.11f*i,t-f*3.66f+s*1.36f*i,.96f);
                    Disc(t,1.24f);break;
                case Ground.North:
                    spell=Spell.Orbit;
                    Disc(t,1.52f);for(int i=-1;i<=1;i+=2)Disc(t+f*k*2.7f+s*i*2.1f,1.16f);break;
                case Ground.Planet:
                    spell=Spell.Orbit;
                    for(int i=0;i<3;i++){
                        Vector3 a=Dir(f,lr*(k+i*120)),d=Dir(f,lr*(k+120+i*120));
                        Strip(t+a*3.65f,t+d*3.65f,.72f);
                    }break;
                case Ground.Constellation:
                    spell=Spell.Orbit;
                    for(int i=0;i<4;i++)Strip(p+Dir(f,lr*(k+i*90))*1.68f,p+Dir(f,lr*(k+i*90+15))*9.62f,.7f);break;
                case Ground.ZenithLine:
                    spell=Spell.Fireline;
                    Vector3 beam=Dir(f,lr*k);
                    Strip(t-beam*5.84f,t+beam*5.84f,.96f);break;
                case Ground.Sunrise:
                    spell=Spell.Halo;
                    Disc(p,5.64f,3.04f);Disc(p,10.48f,8.14f);break;
                case Ground.SunWheel:
                    spell=Spell.Halo;
                    for(int i=0;i<4;i++)Arc(p,lr*(k+i*90),9.76f,21,1.71f);break;
                case Ground.Hearth:
                    spell=Spell.Halo;
                    Disc(t,1.56f);Disc(t,5.95f,3.23f);break;

                // World and contract encounters keep the same narrow openings
                // at higher grades. Only the surrounding timing scales.
                case Ground.SaltTeeth:
                    spell=Spell.Jaws;
                    for(int i=0;i<3;i++)Disc(p+f*(1.88f+i*3.17f)+s*(i==1?0:k*1.73f),1.52f);break;
                case Ground.Spit:
                    spell=Spell.Breaker;Strip(p-s*1.1f,p+f*10.45f+s*3.73f,1.28f);break;
                case Ground.Brine:
                    spell=Spell.Breaker;
                    for(int i=-1;i<=1;i+=2)Strip(t-f*4.75f+s*i*2.24f,t+f*4.75f+s*i*2.24f,1.04f);break;
                case Ground.CoalPath:
                    spell=Spell.Fireline;
                    Strip(p+f*1.8f+s*k*3.17f,p+f*10.1f-s*k*3.43f,.87f);break;
                case Ground.Kilns:
                    spell=Spell.Coals;
                    for(int i=-1;i<=1;i+=2)Disc(t+s*i*2.36f,2.26f,1.08f);break;
                case Ground.Noon:
                    spell=Spell.Orbit;
                    Strip(t-f*5,t+f*5,.81f);Disc(t+s*k*2.8f,1.45f);break;
                case Ground.Dial:
                    spell=Spell.Halo;
                    for(int i=0;i<3;i++)Arc(t,lr*(i*120+k),5.22f,23,1.1f);break;
                case Ground.Mud:
                    spell=Spell.Jaws;
                    Disc(t,1.59f);Disc(t-f*2.61f+s*2.03f,1.17f);break;
                case Ground.Teeth:
                    spell=Spell.Jaws;
                    Disc(t+s*1.87f,1.56f);Disc(t-s*1.87f,1.56f);break;
                case Ground.Reeds:
                    spell=Spell.Briar;Strip(p-s*1.17f,p+f*9.4f+s*2.55f,.92f);break;
                case Ground.ShadowEdge:
                    Arc(p,lr*58,7.16f,96,2.74f);Disc(p+f*1.61f,1.1f);break;
                case Ground.Duelist:
                    Strip(p,p+f*9.84f,.63f);Arc(p,-lr*54,5.89f,23,2.4f);break;
                case Ground.Crag:
                    spell=Spell.Pillar;Disc(t+s*k*1.86f,1.71f);break;
                case Ground.Fissure:
                    spell=Spell.Pillar;
                    for(int i=0;i<3;i++)Disc(p+f*(2.45f+i*2.55f)+s*(i==1?k*1.46f:0),1.34f);break;
                case Ground.Wick:
                    spell=Spell.Fireline;Strip(t-s*3.95f+f*k,t+s*3.95f-f*k,.91f);break;
                case Ground.WickPair:
                    spell=Spell.Coals;
                    Disc(p+f*3.44f,2.21f,1.12f);Disc(p+f*7.83f,1.54f);break;
                case Ground.Seed:
                    spell=Spell.Briar;
                    for(int i=-1;i<=1;i++)Disc(t+f*i*2.33f+s*i*k,1.15f);break;
                case Ground.Climber:
                    spell=Spell.Briar;
                    for(int i=-1;i<=1;i+=2)Strip(p+s*i*2.83f,p+f*9.68f-s*i*3.86f,.66f);break;
                case Ground.Rutted:
                    spell=Spell.Briar;Strip(p+s*k*1.68f,p+f*10.48f-s*k*.92f,1.11f);break;
                case Ground.Tusk:
                    spell=Spell.Jaws;
                    Disc(p+f*3.37f,1.64f);Disc(p+f*5.58f+s*k*1.64f,1.44f);break;
                case Ground.Chains:
                    Strip(p-s*2.55f,t+f*2.43f,.75f);Disc(t+f*2.43f,1.67f);break;
                case Ground.Noose:
                    Disc(t,4.43f,2.67f);Strip(t-s*4.33f,t+s*4.33f,.74f);break;
                case Ground.Seal:
                    spell=Spell.Pillar;
                    Disc(t,1.51f);Disc(t-s*3.32f,1.34f);Disc(t+s*3.32f,1.34f);break;
                case Ground.Inquest:
                    for(int i=-1;i<=1;i+=2)Arc(p,lr*(k+i*46),8.72f,22,1.89f);break;
                case Ground.Braid:
                    Strip(t-s*4.22f-f*k*1.88f,t+s*4.22f+f*k*1.88f,.79f);
                    Disc(t-s*3.88f-f*k*1.88f,1.63f);break;
                case Ground.Thread:
                    for(int i=-1;i<=1;i+=2)Strip(p+s*i*1.55f,p+f*10.85f-s*i*2.12f,.72f);break;
                case Ground.Clang:
                    spell=Spell.Choir;
                    Disc(t+s*1.47f*k,1.77f);Disc(t-s*1.47f*k,3.11f,2.33f);break;
                case Ground.Toll:
                    spell=Spell.Choir;
                    Disc(p,4.64f+k,2.78f+k);Disc(p+f*7.8f,1.47f);break;
                case Ground.Crescent:
                    spell=Spell.Ice;Arc(p,lr*k,6.49f,124,3.44f);break;
                case Ground.Pack:
                    spell=Spell.Jaws;
                    for(int i=0;i<3;i++)Disc(t+Dir(f,lr*(k+i*120))*2.28f,1.36f);break;
                case Ground.Arrows:
                    spell=Spell.Briar;
                    for(int i=-1;i<=1;i++)Strip(p,p+Dir(f,lr*(k+24*i))*10.94f,.57f);break;
                case Ground.Treeline:
                    spell=Spell.Briar;Strip(t+s*4.38f,t-s*4.38f,.84f);Disc(t+f*k*2.72f,1.38f);break;
                case Ground.Winter:
                    spell=Spell.Ice;
                    for(int i=-1;i<=1;i++)Disc(t+s*i*2.43f+f*k*(i==0?0:1.65f),1.22f);break;
                case Ground.Loom:
                    spell=Spell.Ice;
                    for(int i=-1;i<=1;i+=2)Strip(t-s*4.63f+f*(i*2.28f+k),t+s*4.63f+f*(i*2.28f-k),.79f);break;
                case Ground.Diamond:
                    spell=Spell.Ice;Disc(t,1.41f);Arc(t,0,4.96f,49,2.42f);Arc(t,180,4.96f,49,2.42f);break;
            }
        }

        enum Shape { Fan, Mark, Scissors, Left, Reef, Quake, Cross, Cage,
            Crush, Piers, Wake, Right, Collapse, Diagonal, Hook, Gust,
            Return, Draw, Row, Stars, Ripple, Bells, Skewer, Crescent,
            Triple, Burst, Blades, Lattice, Petals, Fang, Iris, Meridian,
            Eclipse,
            Guides, Channel, Mirror, Sash, Tethers, Delta, Pool,
            Pin, Splash, Wall, Sounder, Well, Drop, Pierheads,
            RakeIn, Wedge, Split, Vice, Backwash, Ghosts, WingCut,
            Causeway, Flood, SeamLine, OuterBell, Eyelet, Chime, Echoes,
            Seal, Needle, Vane, AnvilGap, Scar, Rain, Teeth,
            AnvilHead, Chimneys, Wheel, Rupture, Procession, Heart, Silk,
            Briar, CindersEye, Fork, Bite, Spine, Blind, Hail,
            Comet, Binary, Orbit, Scope, Compass, StarGap, Solar,
            Shade, Sunset, Umbra, Ray, Sundown,
            Drift, Anchor, UndertowCut, Carillon, FurnaceSplit, RivetLine,
            SteamVents, RoseCross, Burrow, Judgement, Impact, Shardfall,
            ParallaxWheel, SunDisc, BrineHook, CoalNest, NoonHand, RockLine,
            CandleFire, Trapline }
        struct Blow {
            public Motion pose;
            public Shape shape;
            public float seconds;
            public int power;
            public bool aim;
            public float release;
            public Blow(Motion motion,Shape zone,int centiseconds,int rate,bool refocus=false,int shift=0){
                release=shift*.01f;
                pose=motion;shape=zone;seconds=centiseconds*.01f;power=rate;aim=refocus;
            }
        }
        // Consecutive designs use pairs of phase-exclusive combinations,
        // then finishers for the two wardens. Individual routines follow
        // in the order of the variations and counter arrays in StrikePlan.
        static readonly Blow[][] combinations={
            // Neris
            new[]{ // PearlDive
                new Blow(Motion.Pluck,Shape.Drift,117,3040,false,5),
                new Blow(Motion.Dive,Shape.Mark,82,3410,true,-11),
                new Blow(Motion.Skim,Shape.Channel,91,4100,false,-4)},
            new[]{ // NeedleReef
                new Blow(Motion.Grasp,Shape.Scissors,124,3190,false,6),
                new Blow(Motion.Reap,Shape.Left,78,3030,true,-10),
                new Blow(Motion.Backhand,Shape.Right,74,2890,false,-3),
                new Blow(Motion.Scoop,Shape.Reef,132,5190,true,7)},
            // Torv
            new[]{ // Ballast
                new Blow(Motion.Drawback,Shape.Anchor,158,4180,false,7),
                new Blow(Motion.Stomp,Shape.Quake,80,3480,false,-12),
                new Blow(Motion.Reel,Shape.Cross,100,3360,false,-6)},
            new[]{ // DeepKnell
                new Blow(Motion.Hammer,Shape.Fang,171,4810,false,8),
                new Blow(Motion.Swing,Shape.Right,76,2890,false,-11),
                new Blow(Motion.Lift,Shape.Draw,104,3480,false,-5),
                new Blow(Motion.Vault,Shape.Crush,145,4670,true,8)},
            // Breakwater
            new[]{ // Keelhaul
                new Blow(Motion.Scuttle,Shape.Piers,119,3300,false,-6),
                new Blow(Motion.Clasp,Shape.Vice,114,3730,false,7),
                new Blow(Motion.Ram,Shape.Wake,75,3840,false,-10)},
            new[]{ // DryDock
                new Blow(Motion.Hook,Shape.Left,94,3050,false,-6),
                new Blow(Motion.Backhand,Shape.Right,83,3020,true,-8),
                new Blow(Motion.Grasp,Shape.Fang,143,3540,true,7),
                new Blow(Motion.Stomp,Shape.Collapse,86,4390,false,-11)},
            // Vey
            new[]{ // FoamCut
                new Blow(Motion.Roll,Shape.UndertowCut,91,3090,false,-9),
                new Blow(Motion.Skim,Shape.Return,76,3180,false,-5),
                new Blow(Motion.Dive,Shape.Mark,123,4290,true,8)},
            new[]{ // Riptide
                new Blow(Motion.Preen,Shape.Gust,114,3180,false,8),
                new Blow(Motion.Wing,Shape.UndertowCut,74,2760,false,-11),
                new Blow(Motion.Roll,Shape.Hook,90,3350,true,1),
                new Blow(Motion.Pounce,Shape.Fang,106,4250,true,4)},
            // Drowned Bell
            new[]{ // Clapper
                new Blow(Motion.Sink,Shape.Draw,136,3810,false,4),
                new Blow(Motion.Lift,Shape.Chime,104,3020,false,-4),
                new Blow(Motion.Stomp,Shape.Row,91,3770,true,-8)},
            new[]{ // GraveChoir
                new Blow(Motion.Spiral,Shape.Carillon,149,3090,false,8),
                new Blow(Motion.Cry,Shape.Ripple,82,2820,false,-11),
                new Blow(Motion.Shiver,Shape.Carillon,97,3330,false,2),
                new Blow(Motion.Flare,Shape.Bells,128,5250,true,7)},
            // Serit
            new[]{ // Scorch
                new Blow(Motion.Thrust,Shape.Fang,98,3290,false,-7),
                new Blow(Motion.Swing,Shape.Left,77,2980,true,-10),
                new Blow(Motion.Lunge,Shape.FurnaceSplit,145,4670,false,8)},
            new[]{ // Pyre
                new Blow(Motion.Dive,Shape.Mark,119,3060,false,6),
                new Blow(Motion.Reap,Shape.Crescent,93,3370,false,-5),
                new Blow(Motion.Backhand,Shape.Right,73,2930,true,-12),
                new Blow(Motion.Flare,Shape.Cross,137,4930,false,7)},
            // Orren
            new[]{ // Rivets
                new Blow(Motion.Overarm,Shape.Fang,165,4680,false,8),
                new Blow(Motion.Backhand,Shape.Left,74,2990,false,-12),
                new Blow(Motion.Hammer,Shape.RivetLine,82,3760,false,-8)},
            new[]{ // DropForge
                new Blow(Motion.Brace,Shape.Cage,121,3090,false,3),
                new Blow(Motion.Reel,Shape.Draw,102,3140,false,-4),
                new Blow(Motion.Overarm,Shape.Fang,175,4840,true,8),
                new Blow(Motion.Stomp,Shape.Collapse,74,3220,false,-13)},
            // Last Crucible
            new[]{ // Purge
                new Blow(Motion.Rise,Shape.SteamVents,134,3450,false,6),
                new Blow(Motion.Fold,Shape.Cage,84,3240,false,-10),
                new Blow(Motion.Flare,Shape.Burst,116,4240,false,3)},
            new[]{ // Smelt
                new Blow(Motion.Coil,Shape.Stars,114,3040,false,-3),
                new Blow(Motion.Stomp,Shape.Quake,106,3760,false,6),
                new Blow(Motion.Shiver,Shape.SteamVents,79,2840,true,-10),
                new Blow(Motion.Spiral,Shape.Blades,123,4990,false,8)},
            // Bride
            new[]{ // Thorns
                new Blow(Motion.Grasp,Shape.Lattice,119,3510,false,4),
                new Blow(Motion.Pluck,Shape.Heart,86,2950,false,-9),
                new Blow(Motion.Reel,Shape.RoseCross,125,4130,true,6)},
            new[]{ // Shroud
                new Blow(Motion.Reap,Shape.Left,112,3120,false,6),
                new Blow(Motion.Roll,Shape.Right,73,2770,true,-10),
                new Blow(Motion.Fold,Shape.Petals,138,3820,false,8),
                new Blow(Motion.Unfurl,Shape.Mark,79,3670,false,-11)},
            // Ashmouth
            new[]{ // Gnash
                new Blow(Motion.Lunge,Shape.Fang,99,3840,false,-6),
                new Blow(Motion.Reel,Shape.Draw,125,3620,false,6),
                new Blow(Motion.Pounce,Shape.Fang,81,3720,true,-9)},
            new[]{ // SlagTrail
                new Blow(Motion.Sink,Shape.Burrow,144,3590,false,8),
                new Blow(Motion.Roll,Shape.Hook,82,2970,false,-11),
                new Blow(Motion.Scoop,Shape.Burrow,108,3510,true,3),
                new Blow(Motion.Dive,Shape.Bells,109,4540,false,6)},
            // Ophir
            new[]{ // Deafen
                new Blow(Motion.Reel,Shape.Ripple,139,3720,false,8),
                new Blow(Motion.Reap,Shape.Judgement,87,3470,true,-12),
                new Blow(Motion.Thrust,Shape.Fang,92,3940,true,-4)},
            new[]{ // Blindside
                new Blow(Motion.Snap,Shape.Skewer,93,3160,false,-8),
                new Blow(Motion.Spiral,Shape.Crescent,105,3290,false,3),
                new Blow(Motion.Hook,Shape.Left,76,3180,true,-9),
                new Blow(Motion.Flare,Shape.Lattice,132,4850,false,8)},
            // Comet
            new[]{ // IceRun
                new Blow(Motion.Roll,Shape.Diagonal,90,2760,false,-8),
                new Blow(Motion.Lunge,Shape.Return,74,2930,false,-10),
                new Blow(Motion.Dive,Shape.Impact,134,4490,true,8)},
            new[]{ // TailStar
                new Blow(Motion.Dive,Shape.Row,96,3190,false,-7),
                new Blow(Motion.Wing,Shape.Gust,83,3120,false,-5),
                new Blow(Motion.Cast,Shape.Impact,143,4110,true,8),
                new Blow(Motion.Vault,Shape.Triple,76,3380,false,-10)},
            // Empty Throne, alternating Crown and Veil
            new[]{ // Bastion
                new Blow(Motion.Stomp,Shape.Piers,136,3610,false,7),
                new Blow(Motion.Thrust,Shape.Fang,95,3230,true,-8),
                new Blow(Motion.Ram,Shape.Crush,101,3840,false,2)},
            new[]{ // GlassChoir
                new Blow(Motion.Shiver,Shape.Row,115,3280,false,-7),
                new Blow(Motion.Reel,Shape.Iris,132,3650,false,8),
                new Blow(Motion.Unfurl,Shape.Shardfall,96,3420,false,-4)},
            // Astronomer
            new[]{ // Apogee
                new Blow(Motion.Spiral,Shape.Blades,93,3140,false,-6),
                new Blow(Motion.Grasp,Shape.ParallaxWheel,138,4010,false,8),
                new Blow(Motion.Reel,Shape.Stars,78,3670,false,-12)},
            new[]{ // Transit
                new Blow(Motion.Rise,Shape.Ripple,117,3090,false,2),
                new Blow(Motion.Reap,Shape.Meridian,91,3110,false,-9),
                new Blow(Motion.Cast,Shape.ParallaxWheel,154,4580,true,8),
                new Blow(Motion.Flare,Shape.Cross,74,3670,false,-11)},
            // Sun
            new[]{ // Dusk
                new Blow(Motion.Wing,Shape.Petals,127,3520,false,5),
                new Blow(Motion.Reel,Shape.Eclipse,95,3010,false,-5),
                new Blow(Motion.Unfurl,Shape.SunDisc,155,5210,false,8)},
            new[]{ // Zenith
                new Blow(Motion.Flare,Shape.Iris,106,2910,false,-4),
                new Blow(Motion.Spiral,Shape.Blades,84,2910,false,-10),
                new Blow(Motion.Dive,Shape.SunDisc,166,5170,true,8),
                new Blow(Motion.Sweep,Shape.SunDisc,78,3670,false,-12)},
            // Salt Collector
            new[]{ // Brine
                new Blow(Motion.Lunge,Shape.Wake,112,3390,false,5),
                new Blow(Motion.Grasp,Shape.Scissors,87,2910,false,-9),
                new Blow(Motion.Skim,Shape.BrineHook,121,4280,true,4)},
            new[]{ // Whiteout
                new Blow(Motion.Roll,Shape.Hook,121,3210,false,7),
                new Blow(Motion.Lunge,Shape.Return,74,2720,false,-10),
                new Blow(Motion.Stomp,Shape.Bells,104,3160,true,2),
                new Blow(Motion.Sink,Shape.BrineHook,139,4600,false,8)},
            // Mother of Coals
            new[]{ // Hearthfire
                new Blow(Motion.Grasp,Shape.Bells,128,3360,false,6),
                new Blow(Motion.Flare,Shape.Piers,85,3140,false,-10),
                new Blow(Motion.Scoop,Shape.CoalNest,112,4350,false,5)},
            new[]{ // BlackCoal
                new Blow(Motion.Coil,Shape.Petals,135,3160,false,8),
                new Blow(Motion.Reel,Shape.Draw,88,2800,false,-10),
                new Blow(Motion.Stomp,Shape.Triple,111,3630,true,0),
                new Blow(Motion.Flare,Shape.CoalNest,130,4860,false,7)},
            // Noon
            new[]{ // Pendulum
                new Blow(Motion.Reap,Shape.Diagonal,140,3670,false,8),
                new Blow(Motion.Roll,Shape.Return,78,3030,false,-10),
                new Blow(Motion.Swing,Shape.NoonHand,117,3920,false,3)},
            new[]{ // LastHour
                new Blow(Motion.Spiral,Shape.Meridian,103,3170,false,-4),
                new Blow(Motion.Flare,Shape.Stars,96,3010,false,-5),
                new Blow(Motion.Reel,Shape.Eclipse,124,3940,false,5),
                new Blow(Motion.Sweep,Shape.NoonHand,92,4160,false,-9)},
            // Mirefang
            new[]{ // LowHunt
                new Blow(Motion.Grasp,Shape.Fang,128,3900,false,8),
                new Blow(Motion.Lunge,Shape.Skewer,82,3020,true,-8),
                new Blow(Motion.Pounce,Shape.Right,96,3660,true,-4)},
            new[]{ // Mudwake
                new Blow(Motion.Sink,Shape.Burrow,121,3500,false,4),
                new Blow(Motion.Reap,Shape.Left,86,3180,true,-9),
                new Blow(Motion.Roll,Shape.Wake,97,3370,false,-2)},
            // Escort
            new[]{ // Scissors
                new Blow(Motion.Reap,Shape.Scissors,123,3500,false,5),
                new Blow(Motion.Hook,Shape.Right,88,2970,true,-10),
                new Blow(Motion.Snap,Shape.Cross,98,4030,false,-2)},
            new[]{ // Seam
                new Blow(Motion.Thrust,Shape.Fang,84,3150,false,-10),
                new Blow(Motion.Roll,Shape.Hook,102,3590,false,2),
                new Blow(Motion.Grasp,Shape.Piers,137,4990,true,8)},
            // Quarryman
            new[]{ // Landslip
                new Blow(Motion.Stomp,Shape.Row,139,3250,false,8),
                new Blow(Motion.Hammer,Shape.Quake,89,3210,false,-10),
                new Blow(Motion.Lift,Shape.RockLine,102,3970,false,-6)},
            new[]{ // Rockfall
                new Blow(Motion.Grasp,Shape.Triple,122,3230,false,4),
                new Blow(Motion.Reel,Shape.Mark,81,2930,true,-11),
                new Blow(Motion.Vault,Shape.RockLine,151,5100,false,8)},
            // Candlekeeper
            new[]{ // Tallow
                new Blow(Motion.Flare,Shape.Bells,105,3160,false,-5),
                new Blow(Motion.Fold,Shape.Fan,127,4050,false,7),
                new Blow(Motion.Unfurl,Shape.CandleFire,85,3090,false,-9)},
            new[]{ // Backdraft
                new Blow(Motion.Coil,Shape.Piers,115,3430,false,4),
                new Blow(Motion.Spiral,Shape.Stars,88,3470,false,-10),
                new Blow(Motion.Flare,Shape.CandleFire,143,5260,true,8)},
            // Thorn Reader
            new[]{ // BriarWall
                new Blow(Motion.Wing,Shape.Lattice,133,3640,false,6),
                new Blow(Motion.Grasp,Shape.Crush,87,3340,true,-7),
                new Blow(Motion.Pluck,Shape.RoseCross,101,3850,false,-3)},
            new[]{ // Tangle
                new Blow(Motion.Reel,Shape.Scissors,99,2990,false,-6),
                new Blow(Motion.Reap,Shape.Meridian,85,3530,false,-9),
                new Blow(Motion.Stomp,Shape.Reef,140,5230,false,8)},
            // Briar
            new[]{ // HeelTurn
                new Blow(Motion.Roll,Shape.Right,120,3670,false,6),
                new Blow(Motion.Lunge,Shape.Fang,74,2900,true,-12),
                new Blow(Motion.Ram,Shape.Wedge,106,3810,false,3)},
            new[]{ // Thicket
                new Blow(Motion.Dive,Shape.Hook,115,3220,false,1),
                new Blow(Motion.Reap,Shape.Diagonal,88,3690,false,-10),
                new Blow(Motion.Flare,Shape.Cage,138,5020,true,8)},
            // Sable Watch
            new[]{ // Gallows
                new Blow(Motion.Snap,Shape.Skewer,97,3520,false,-7),
                new Blow(Motion.Reap,Shape.Crescent,135,4290,false,7),
                new Blow(Motion.Thrust,Shape.Fang,75,3030,true,-10)},
            new[]{ // BlackFlag
                new Blow(Motion.Rise,Shape.Quake,117,3210,false,4),
                new Blow(Motion.Grasp,Shape.Scissors,94,3630,false,-6),
                new Blow(Motion.Lunge,Shape.Diagonal,97,4790,true,-3)},
            // Bronze Judge
            new[]{ // Gavel
                new Blow(Motion.Stomp,Shape.Mark,146,3960,false,7),
                new Blow(Motion.Pound,Shape.Collapse,95,3580,false,-8),
                new Blow(Motion.Overarm,Shape.Fang,84,3640,true,-6)},
            new[]{ // Sentence
                new Blow(Motion.Left,Shape.Left,108,3320,false,2),
                new Blow(Motion.Right,Shape.Right,76,3080,false,-11),
                new Blow(Motion.Vault,Shape.Bells,144,5600,true,8)},
            // Red Veil
            new[]{ // Hem
                new Blow(Motion.Wing,Shape.Gust,104,3350,false,-6),
                new Blow(Motion.Spiral,Shape.Iris,124,3980,false,8),
                new Blow(Motion.Roll,Shape.UndertowCut,81,3370,false,-11)},
            new[]{ // ScarletGrief
                new Blow(Motion.Flare,Shape.Petals,135,3760,false,8),
                new Blow(Motion.Roll,Shape.Diagonal,73,2820,false,-12),
                new Blow(Motion.Reap,Shape.Return,91,3600,false,-5),
                new Blow(Motion.Hook,Shape.Left,101,3950,true,3)},
            // Bell Thief
            new[]{ // Pilfer
                new Blow(Motion.Grasp,Shape.Row,116,3830,false,5),
                new Blow(Motion.Reel,Shape.Ripple,94,3380,false,-8),
                new Blow(Motion.Pluck,Shape.Carillon,104,3760,true,-2)},
            new[]{ // Dirge
                new Blow(Motion.Flare,Shape.Bells,122,3820,false,5),
                new Blow(Motion.Spin,Shape.Crescent,86,3010,false,-9),
                new Blow(Motion.Stomp,Shape.Crush,112,3500,true,2),
                new Blow(Motion.Shiver,Shape.Chime,95,3970,false,-8)},
            // Morrow
            new[]{ // MoonBite
                new Blow(Motion.Lunge,Shape.Fang,93,3320,false,-6),
                new Blow(Motion.Dive,Shape.Mark,128,4060,true,6),
                new Blow(Motion.Hook,Shape.Right,74,3100,true,-11)},
            new[]{ // LongNight
                new Blow(Motion.Roll,Shape.Wake,101,3010,false,-5),
                new Blow(Motion.Spiral,Shape.Eclipse,132,3790,false,8),
                new Blow(Motion.Flare,Shape.Blades,78,3120,false,-11),
                new Blow(Motion.Pounce,Shape.Fang,99,3920,true,1)},
            // First Hunter
            new[]{ // Trailhead
                new Blow(Motion.Grasp,Shape.Cage,128,3560,false,7),
                new Blow(Motion.Lunge,Shape.Cross,83,3260,false,-10),
                new Blow(Motion.Thrust,Shape.Fang,90,3700,true,-7)},
            new[]{ // FinalHunt
                new Blow(Motion.Vault,Shape.Triple,109,3090,false,3),
                new Blow(Motion.Roll,Shape.Diagonal,82,2940,false,-8),
                new Blow(Motion.Lunge,Shape.Skewer,79,3020,true,-11),
                new Blow(Motion.Cast,Shape.Trapline,136,4840,false,8)},
            // Empty Throne final pair
            new[]{ // Edict
                new Blow(Motion.Grasp,Shape.Scissors,126,3260,false,5),
                new Blow(Motion.Stomp,Shape.Crush,104,3810,false,-3),
                new Blow(Motion.Reap,Shape.Crescent,138,5590,false,7)},
            new[]{ // WinterVigil
                new Blow(Motion.Wing,Shape.Gust,119,3250,false,4),
                new Blow(Motion.Spiral,Shape.Shardfall,106,3620,false,-6),
                new Blow(Motion.Flare,Shape.Row,134,5530,true,8)},
            // Neris
            new[]{ // ShipLights
                new Blow(Motion.Cast,Shape.Guides,123,3120,false,7),
                new Blow(Motion.Skim,Shape.Channel,82,4090,false,-9)},
            new[]{ // SeaGlass
                new Blow(Motion.Shiver,Shape.Mirror,103,5030)},
            new[]{ // LanternChain
                new Blow(Motion.Pluck,Shape.Sash,99,3980),
                new Blow(Motion.Scoop,Shape.Tethers,101,5130)},
            new[]{ // Undercurrent
                new Blow(Motion.Skim,Shape.Delta,93,2940),
                new Blow(Motion.Pluck,Shape.Reef,92,3240),
                new Blow(Motion.Sink,Shape.Pool,116,5200,true)},
            new[]{ // Smother
                new Blow(Motion.Pluck,Shape.Pin,104,3640)},
            // Torv
            new[]{ // Bilge
                new Blow(Motion.Lift,Shape.Splash,141,3740,false,7),
                new Blow(Motion.Swing,Shape.Anchor,87,3560,false,-8)},
            new[]{ // Capsize
                new Blow(Motion.Brace,Shape.Wall,108,3620),
                new Blow(Motion.Hammer,Shape.Crush,106,5130)},
            new[]{ // LeadLine
                new Blow(Motion.Cast,Shape.Sounder,116,4380),
                new Blow(Motion.Drawback,Shape.Cross,102,5400)},
            new[]{ // WaterHammer
                new Blow(Motion.Hammer,Shape.Well,111,3020),
                new Blow(Motion.Drawback,Shape.Ripple,94,3440),
                new Blow(Motion.Hammer,Shape.Splash,134,5950,true)},
            new[]{ // Sinker
                new Blow(Motion.Lift,Shape.Drop,113,3770)},
            // Breakwater
            new[]{ // SluiceGate
                new Blow(Motion.Brace,Shape.Pierheads,128,3110,false,6),
                new Blow(Motion.Clasp,Shape.Vice,94,3810,true,-7)},
            new[]{ // BlackClaw
                new Blow(Motion.Scoop,Shape.RakeIn,99,3570),
                new Blow(Motion.Clasp,Shape.Wedge,92,4600)},
            new[]{ // SnappingPier
                new Blow(Motion.Scuttle,Shape.Wall,103,3820),
                new Blow(Motion.Clasp,Shape.Channel,105,5120)},
            new[]{ // Flotsam
                new Blow(Motion.Clasp,Shape.Fang,109,3100),
                new Blow(Motion.Lift,Shape.Split,99,3650),
                new Blow(Motion.Hammer,Shape.Delta,122,5340,true)},
            new[]{ // DrydockCrack
                new Blow(Motion.Clasp,Shape.Vice,104,3640)},
            // Vey
            new[]{ // Slipstream
                new Blow(Motion.Skim,Shape.Sash,85,2910,false,-11),
                new Blow(Motion.Drawback,Shape.Backwash,124,4030,false,7)},
            new[]{ // Mirage
                new Blow(Motion.Fold,Shape.Ghosts,98,5590)},
            new[]{ // BrokenWing
                new Blow(Motion.Shiver,Shape.Mirror,87,3350),
                new Blow(Motion.Skim,Shape.WingCut,106,4900)},
            new[]{ // StillWater
                new Blow(Motion.Sink,Shape.Pool,110,3880),
                new Blow(Motion.Skim,Shape.Causeway,91,3300),
                new Blow(Motion.Flare,Shape.Flood,103,4290)},
            new[]{ // SeamRip
                new Blow(Motion.Skim,Shape.SeamLine,99,3630)},
            // Drowned Bell
            new[]{ // BronzeTongue
                new Blow(Motion.Swing,Shape.OuterBell,134,3370,false,7),
                new Blow(Motion.Shiver,Shape.Carillon,95,3820,false,-10)},
            new[]{ // Porcelain
                new Blow(Motion.Cast,Shape.Ghosts,103,3520),
                new Blow(Motion.Lift,Shape.Drop,112,4720)},
            new[]{ // Submerge
                new Blow(Motion.Sink,Shape.Eyelet,128,4070),
                new Blow(Motion.Unfurl,Shape.Pool,106,5060)},
            new[]{ // SilentProcession
                new Blow(Motion.Pluck,Shape.Guides,97,2990),
                new Blow(Motion.Swing,Shape.Chime,99,3210),
                new Blow(Motion.Sink,Shape.Echoes,132,5450)},
            new[]{ // Undertone
                new Blow(Motion.Swing,Shape.Chime,114,3510)},
            // Serit
            new[]{ // IronMark
                new Blow(Motion.Lift,Shape.Seal,109,3260,false,3),
                new Blow(Motion.Thrust,Shape.FurnaceSplit,85,3910,false,-10)},
            new[]{ // CinderCut
                new Blow(Motion.Skim,Shape.WingCut,96,3420),
                new Blow(Motion.Snap,Shape.Needle,89,4360)},
            new[]{ // Torchlight
                new Blow(Motion.Unfurl,Shape.Vane,101,3700),
                new Blow(Motion.Cast,Shape.Wedge,119,5240)},
            new[]{ // BrandChain
                new Blow(Motion.Hammer,Shape.Pin,99,3140),
                new Blow(Motion.Scoop,Shape.AnvilGap,91,3190),
                new Blow(Motion.Unfurl,Shape.Seal,118,5500,true)},
            new[]{ // Bowstring
                new Blow(Motion.Cast,Shape.Scar,107,3700)},
            // Orren
            new[]{ // DrawIron
                new Blow(Motion.Drawback,Shape.AnvilGap,163,3590,false,8),
                new Blow(Motion.Hammer,Shape.RivetLine,78,4220,false,-12)},
            new[]{ // ForgeTongs
                new Blow(Motion.Clasp,Shape.Vice,117,6540)},
            new[]{ // RivetRain
                new Blow(Motion.Cast,Shape.Rain,117,3810),
                new Blow(Motion.Lift,Shape.Splash,118,5330,true)},
            new[]{ // ColdIron
                new Blow(Motion.Brace,Shape.Teeth,113,3190),
                new Blow(Motion.Swing,Shape.Wall,103,3320),
                new Blow(Motion.Hammer,Shape.AnvilHead,129,5640)},
            new[]{ // Nail
                new Blow(Motion.Lift,Shape.Pin,106,3700)},
            // Last Crucible
            new[]{ // BoilOver
                new Blow(Motion.Sink,Shape.Pool,122,3010,false,5),
                new Blow(Motion.Unfurl,Shape.SteamVents,102,4210,false,-6)},
            new[]{ // Grinder
                new Blow(Motion.Swing,Shape.Wheel,112,6140)},
            new[]{ // MoltenRun
                new Blow(Motion.Scuttle,Shape.Wall,112,3790),
                new Blow(Motion.Unfurl,Shape.AnvilHead,117,5290)},
            new[]{ // CoalBed
                new Blow(Motion.Sink,Shape.Well,127,3550),
                new Blow(Motion.Pluck,Shape.Chimneys,108,3250),
                new Blow(Motion.Hammer,Shape.Quake,118,5240)},
            new[]{ // SlagFountain
                new Blow(Motion.Unfurl,Shape.Rupture,117,3710)},
            // Cinder Bride
            new[]{ // RedAisle
                new Blow(Motion.Skim,Shape.Procession,98,3040,false,-7),
                new Blow(Motion.Pluck,Shape.RoseCross,132,4540,true,8)},
            new[]{ // WidowsKiss
                new Blow(Motion.Pluck,Shape.Heart,106,3660),
                new Blow(Motion.Clasp,Shape.Vice,96,4280)},
            new[]{ // Train
                new Blow(Motion.Sweep,Shape.Silk,112,3770),
                new Blow(Motion.Drawback,Shape.Tethers,91,5170)},
            new[]{ // Unwedding
                new Blow(Motion.Swing,Shape.Briar,108,3260),
                new Blow(Motion.Clasp,Shape.Heart,106,3420),
                new Blow(Motion.Unfurl,Shape.CindersEye,124,4800)},
            new[]{ // LastDance
                new Blow(Motion.Sweep,Shape.Sash,107,3520)},
            // Ashmouth
            new[]{ // Tongue
                new Blow(Motion.Cast,Shape.Burrow,128,3530,false,6),
                new Blow(Motion.Drawback,Shape.Skewer,83,4070,false,-11)},
            new[]{ // BiteDown
                new Blow(Motion.Pounce,Shape.Bite,104,5940)},
            new[]{ // SmokeTongue
                new Blow(Motion.Sink,Shape.Mirror,106,3360),
                new Blow(Motion.Pounce,Shape.RakeIn,89,5420)},
            new[]{ // HotWind
                new Blow(Motion.Unfurl,Shape.Teeth,113,3370),
                new Blow(Motion.Skim,Shape.Channel,94,3620),
                new Blow(Motion.Pounce,Shape.Drop,115,5320,true)},
            new[]{ // CoalSpit
                new Blow(Motion.Cast,Shape.Rupture,109,3560)},
            // Ophir
            new[]{ // Knell
                new Blow(Motion.Swing,Shape.Chime,148,3750,false,8),
                new Blow(Motion.Reap,Shape.Judgement,81,4190,true,-12)},
            new[]{ // BlackScepter
                new Blow(Motion.Lift,Shape.Spine,115,6710)},
            new[]{ // Edgeless
                new Blow(Motion.Brace,Shape.OuterBell,110,3830),
                new Blow(Motion.Cast,Shape.Needle,98,5280)},
            new[]{ // FalseKing
                new Blow(Motion.Pluck,Shape.Ghosts,100,2840),
                new Blow(Motion.Swing,Shape.Blind,93,3200),
                new Blow(Motion.Lift,Shape.Spine,115,5310,true)},
            new[]{ // KingsBrand
                new Blow(Motion.Lift,Shape.Seal,112,3840)},
            // Pale Comet
            new[]{ // ColdFront
                new Blow(Motion.Snap,Shape.Needle,96,2480,false,-9),
                new Blow(Motion.Shiver,Shape.Hail,79,2170,false,-11),
                new Blow(Motion.Cast,Shape.Impact,129,3870,true,7)},
            new[]{ // Contrail
                new Blow(Motion.Skim,Shape.Comet,106,6390)},
            new[]{ // BlueFire
                new Blow(Motion.Cast,Shape.Rain,97,3830),
                new Blow(Motion.Skim,Shape.Backwash,89,5090)},
            new[]{ // Inversion
                new Blow(Motion.Pounce,Shape.Well,109,2990),
                new Blow(Motion.Roll,Shape.WingCut,91,3260),
                new Blow(Motion.Cast,Shape.Comet,110,5600,true)},
            new[]{ // BlueShard
                new Blow(Motion.Shiver,Shape.SeamLine,103,3570)},
            // Crown
            new[]{ // Crenel
                new Blow(Motion.Lift,Shape.Teeth,118,3180,false,5),
                new Blow(Motion.Stomp,Shape.Wedge,94,3690,false,-7)},
            new[]{ // Usurper
                new Blow(Motion.Hammer,Shape.AnvilHead,122,4340),
                new Blow(Motion.Lift,Shape.Fork,99,4880)},
            new[]{ // KingsBench
                new Blow(Motion.Clasp,Shape.Pierheads,114,3730),
                new Blow(Motion.Swing,Shape.Blind,111,5160)},
            new[]{ // BlackOath
                new Blow(Motion.Hammer,Shape.Drop,117,3230),
                new Blow(Motion.Brace,Shape.Wall,93,3350),
                new Blow(Motion.Unfurl,Shape.Wheel,119,5360)},
            // Astronomer
            new[]{ // Parallax
                new Blow(Motion.Cast,Shape.Binary,99,2860,false,-5),
                new Blow(Motion.Drawback,Shape.ParallaxWheel,140,4320,false,7)},
            new[]{ // Telescope
                new Blow(Motion.Cast,Shape.Scope,113,6320)},
            new[]{ // RedShift
                new Blow(Motion.Shiver,Shape.Compass,110,3740),
                new Blow(Motion.Drawback,Shape.Binary,104,5130)},
            new[]{ // BlackDwarf
                new Blow(Motion.Sink,Shape.StarGap,118,2790),
                new Blow(Motion.Lift,Shape.Vane,102,2980),
                new Blow(Motion.Pluck,Shape.Pin,92,2630),
                new Blow(Motion.Unfurl,Shape.Solar,107,4100)},
            new[]{ // PoleStar
                new Blow(Motion.Pluck,Shape.Scope,108,3650)},
            // Unsetting Sun
            new[]{ // FalseDawn
                new Blow(Motion.Unfurl,Shape.Solar,112,2870,false,2),
                new Blow(Motion.Sink,Shape.Shade,84,2610,false,-10),
                new Blow(Motion.Flare,Shape.SunDisc,149,4340,true,8)},
            new[]{ // HorizonFire
                new Blow(Motion.Cast,Shape.Sunset,133,6810)},
            new[]{ // Corona
                new Blow(Motion.Lift,Shape.Umbra,112,3520),
                new Blow(Motion.Swing,Shape.Wheel,106,3930),
                new Blow(Motion.Unfurl,Shape.Vane,100,4410)},
            new[]{ // NoTomorrow
                new Blow(Motion.Sink,Shape.Shade,117,2730),
                new Blow(Motion.Unfurl,Shape.Ray,94,2420),
                new Blow(Motion.Swing,Shape.Mirror,92,2880),
                new Blow(Motion.Pounce,Shape.Sundown,126,4890,true)},
            new[]{ // BlackSun
                new Blow(Motion.Sink,Shape.Sundown,123,3870)},
            // Salt Collector
            new[]{ // Brackish
                new Blow(Motion.Scoop,Shape.Delta,112,3120,false,4),
                new Blow(Motion.Drawback,Shape.BrineHook,89,4030,false,-9)},
            new[]{ // Dredge
                new Blow(Motion.Pounce,Shape.Bite,96,3580),
                new Blow(Motion.Drawback,Shape.Sounder,111,4520)},
            new[]{ // WhiteWake
                new Blow(Motion.Skim,Shape.Backwash,101,3650),
                new Blow(Motion.Clasp,Shape.RakeIn,111,5430)},
            new[]{ // BoneBeach
                new Blow(Motion.Lift,Shape.Pierheads,110,3240),
                new Blow(Motion.Cast,Shape.Rain,107,3380),
                new Blow(Motion.Pounce,Shape.Chime,118,5080,true)},
            new[]{ // BrinePool
                new Blow(Motion.Sink,Shape.Drop,106,3480)},
            // Mother of Coals
            new[]{ // TwinKilns
                new Blow(Motion.Lift,Shape.Chimneys,132,3210,false,7),
                new Blow(Motion.Cast,Shape.CoalNest,91,3940,false,-8)},
            new[]{ // CoalCradle
                new Blow(Motion.Brace,Shape.Binary,118,3790),
                new Blow(Motion.Clasp,Shape.Ghosts,103,4500)},
            new[]{ // Firebreak
                new Blow(Motion.Unfurl,Shape.Spine,119,3910),
                new Blow(Motion.Scoop,Shape.Chimneys,104,5210)},
            new[]{ // EmberRain
                new Blow(Motion.Pluck,Shape.Rain,113,3140),
                new Blow(Motion.Cast,Shape.Fork,97,3310),
                new Blow(Motion.Hammer,Shape.Rupture,122,5490,true)},
            new[]{ // CinderSpout
                new Blow(Motion.Unfurl,Shape.Scar,109,3610)},
            // Keeper of Noon
            new[]{ // SunClock
                new Blow(Motion.Spiral,Shape.Compass,104,3090,false,-6),
                new Blow(Motion.Sweep,Shape.NoonHand,124,4140,false,7)},
            new[]{ // ShortShadow
                new Blow(Motion.Sink,Shape.Umbra,113,3680),
                new Blow(Motion.Lift,Shape.Shade,107,4530)},
            new[]{ // Penumbral
                new Blow(Motion.Sweep,Shape.Sunset,119,3850),
                new Blow(Motion.Skim,Shape.Ray,104,5010)},
            new[]{ // SolarCage
                new Blow(Motion.Pluck,Shape.Binary,101,3120),
                new Blow(Motion.Swing,Shape.Wheel,98,3430),
                new Blow(Motion.Unfurl,Shape.Scope,117,5390)},
            new[]{ // TimeKnife
                new Blow(Motion.Sweep,Shape.SeamLine,105,3670)},
            // Mirefang
            new[]{ // BogSnap
                new Blow(Motion.Pounce,Shape.Fang,102,3040,false,-5),
                new Blow(Motion.Sink,Shape.Burrow,131,3990,true,6)},
            new[]{ // MarshRun
                new Blow(Motion.Skim,Shape.Channel,107,4830)},
            new[]{ // FeedingTrail
                new Blow(Motion.Cast,Shape.Fork,104,3390),
                new Blow(Motion.Pounce,Shape.Bite,95,4210)},
            new[]{ // Drown
                new Blow(Motion.Preen,Shape.Eyelet,116,3380),
                new Blow(Motion.Sink,Shape.Well,111,4340)},
            new[]{ // Bile
                new Blow(Motion.Cast,Shape.Drop,111,3450)},
            // Escort
            new[]{ // Scabbard
                new Blow(Motion.Drawback,Shape.Sash,134,3760,false,8),
                new Blow(Motion.Thrust,Shape.Needle,77,3420,false,-12)},
            new[]{ // Fencer
                new Blow(Motion.Snap,Shape.Needle,94,5460)},
            new[]{ // DoubleGuard
                new Blow(Motion.Brace,Shape.Wall,97,3320),
                new Blow(Motion.Lift,Shape.Teeth,101,4260)},
            new[]{ // DeadHand
                new Blow(Motion.Skim,Shape.Comet,99,3180),
                new Blow(Motion.Clasp,Shape.Heart,106,4740)},
            new[]{ // BloodLine
                new Blow(Motion.Scoop,Shape.SeamLine,111,3310)},
            // Quarryman
            new[]{ // Shear
                new Blow(Motion.Overarm,Shape.Spine,119,3100,false,4),
                new Blow(Motion.Scoop,Shape.RockLine,102,3770,true,-5)},
            new[]{ // FaultLine
                new Blow(Motion.Brace,Shape.Fork,105,5530)},
            new[]{ // TimberFall
                new Blow(Motion.Lift,Shape.Guides,118,3560),
                new Blow(Motion.Hammer,Shape.AnvilHead,111,4840)},
            new[]{ // Burial
                new Blow(Motion.Sink,Shape.Well,110,3260),
                new Blow(Motion.Cast,Shape.Rain,101,3530),
                new Blow(Motion.Hammer,Shape.Drop,120,4680,true)},
            new[]{ // Gravel
                new Blow(Motion.Lift,Shape.Scar,112,3470)},
            // Candlekeeper
            new[]{ // Wick
                new Blow(Motion.Pluck,Shape.Pin,97,3120,false,-8),
                new Blow(Motion.Flare,Shape.CandleFire,130,3830,false,8)},
            new[]{ // LampSmoke
                new Blow(Motion.Preen,Shape.Ghosts,109,5280)},
            new[]{ // CandleEnds
                new Blow(Motion.Skim,Shape.Procession,104,3470),
                new Blow(Motion.Cast,Shape.Guides,98,4350)},
            new[]{ // Extinguish
                new Blow(Motion.Lift,Shape.Chimneys,116,3630),
                new Blow(Motion.Sink,Shape.Flood,118,5030)},
            new[]{ // LastLight
                new Blow(Motion.Pluck,Shape.Rupture,109,3460)},
            // Thorn Reader
            new[]{ // Barbs
                new Blow(Motion.Wing,Shape.Briar,131,3330,false,7),
                new Blow(Motion.Grasp,Shape.Tethers,94,3720,false,-9)},
            new[]{ // NeedleRain
                new Blow(Motion.Cast,Shape.Rain,99,5210)},
            new[]{ // BindingVine
                new Blow(Motion.Scoop,Shape.Tethers,111,3170),
                new Blow(Motion.Clasp,Shape.Heart,103,4970)},
            new[]{ // Hedge
                new Blow(Motion.Pluck,Shape.Mirror,104,3140),
                new Blow(Motion.Sweep,Shape.Wedge,101,3400),
                new Blow(Motion.Unfurl,Shape.Briar,119,4800)},
            new[]{ // Burr
                new Blow(Motion.Cast,Shape.Pin,105,3590)},
            // Briar
            new[]{ // BoarRush
                new Blow(Motion.Rush,Shape.Channel,96,3150,false,-7),
                new Blow(Motion.Scoop,Shape.Split,124,3690,false,5)},
            new[]{ // Horn
                new Blow(Motion.Scoop,Shape.RakeIn,99,5460)},
            new[]{ // SwineRoot
                new Blow(Motion.Sink,Shape.Eyelet,104,3320),
                new Blow(Motion.Lift,Shape.Bite,109,4820)},
            new[]{ // Spines
                new Blow(Motion.Preen,Shape.Teeth,110,3410),
                new Blow(Motion.Roll,Shape.Briar,99,3640),
                new Blow(Motion.Pounce,Shape.Crush,114,4830,true)},
            new[]{ // Prickles
                new Blow(Motion.Preen,Shape.Scar,110,3400)},
            // Sable Watch
            new[]{ // Lash
                new Blow(Motion.Swing,Shape.Wall,112,3180,false,5),
                new Blow(Motion.Reel,Shape.Draw,81,3510,false,-9)},
            new[]{ // Noose
                new Blow(Motion.Clasp,Shape.Umbra,104,5470)},
            new[]{ // Seizure
                new Blow(Motion.Pluck,Shape.Mirror,99,3390),
                new Blow(Motion.Scoop,Shape.Tethers,106,4510)},
            new[]{ // Headsman
                new Blow(Motion.Drawback,Shape.Heart,110,3210),
                new Blow(Motion.Lift,Shape.Seal,101,3460),
                new Blow(Motion.Hammer,Shape.Spine,118,4900)},
            // Bronze Judge
            new[]{ // CourtOrder
                new Blow(Motion.Brace,Shape.Teeth,153,3740,false,8),
                new Blow(Motion.Hammer,Shape.Judgement,84,3680,false,-12)},
            new[]{ // SoundBlock
                new Blow(Motion.Hammer,Shape.AnvilHead,122,6550)},
            new[]{ // CrossExam
                new Blow(Motion.Swing,Shape.Sash,102,3820),
                new Blow(Motion.Hammer,Shape.Seal,111,4810)},
            new[]{ // TrialByFire
                new Blow(Motion.Cast,Shape.Spine,105,3290),
                new Blow(Motion.Clasp,Shape.Wedge,99,3180),
                new Blow(Motion.Lift,Shape.Well,116,5200,true)},
            new[]{ // Decree
                new Blow(Motion.Hammer,Shape.Scar,109,3520)},
            // Red Veil
            new[]{ // SilkStep
                new Blow(Motion.Skim,Shape.Silk,92,2900,false,-9),
                new Blow(Motion.Fold,Shape.Petals,118,4070,true,5)},
            new[]{ // RedRose
                new Blow(Motion.Unfurl,Shape.Heart,108,5600)},
            new[]{ // Burden
                new Blow(Motion.Drawback,Shape.Procession,110,3410),
                new Blow(Motion.Sweep,Shape.Sash,94,4580)},
            new[]{ // RedRibbons
                new Blow(Motion.Shiver,Shape.Mirror,107,3040),
                new Blow(Motion.Swing,Shape.Wedge,101,3330),
                new Blow(Motion.Unfurl,Shape.Briar,116,4920)},
            new[]{ // Rosebud
                new Blow(Motion.Pluck,Shape.Drop,107,3330)},
            // Bell Thief
            new[]{ // Resonance
                new Blow(Motion.Swing,Shape.Echoes,128,3390,false,7),
                new Blow(Motion.Shiver,Shape.Carillon,82,3470,false,-11)},
            new[]{ // StolenChime
                new Blow(Motion.Pluck,Shape.Chime,113,5500)},
            new[]{ // FalseNote
                new Blow(Motion.Preen,Shape.OuterBell,115,3350),
                new Blow(Motion.Clasp,Shape.Well,102,4590)},
            new[]{ // SecretKnell
                new Blow(Motion.Sink,Shape.Binary,103,3220),
                new Blow(Motion.Lift,Shape.Scope,98,3700),
                new Blow(Motion.Swing,Shape.Ripple,119,5160)},
            new[]{ // Clang
                new Blow(Motion.Swing,Shape.Rupture,107,3500)},
            // Morrow
            new[]{ // NightLunge
                new Blow(Motion.Pounce,Shape.Wedge,99,3110,false,-8),
                new Blow(Motion.Hook,Shape.Left,92,3760,true,-5)},
            new[]{ // Moonrise
                new Blow(Motion.Lift,Shape.Shade,117,5980)},
            new[]{ // LostTrail
                new Blow(Motion.Cast,Shape.Comet,101,3410),
                new Blow(Motion.Skim,Shape.Backwash,104,4620)},
            new[]{ // Devour
                new Blow(Motion.Sink,Shape.Ghosts,106,3240),
                new Blow(Motion.Drawback,Shape.Umbra,99,3460),
                new Blow(Motion.Pounce,Shape.Bite,112,4910,true)},
            new[]{ // FrostJaw
                new Blow(Motion.Pounce,Shape.Vice,103,3610)},
            // First Hunter
            new[]{ // WolfTrap
                new Blow(Motion.Grasp,Shape.Wedge,124,3270,false,6),
                new Blow(Motion.Cast,Shape.Trapline,105,3940,true,-4)},
            new[]{ // Fletching
                new Blow(Motion.Cast,Shape.Teeth,109,6010)},
            new[]{ // DragNet
                new Blow(Motion.Pluck,Shape.Guides,112,3420),
                new Blow(Motion.Drawback,Shape.Channel,102,4700)},
            new[]{ // Unseen
                new Blow(Motion.Lunge,Shape.Needle,103,2830),
                new Blow(Motion.Skim,Shape.WingCut,92,3000),
                new Blow(Motion.Brace,Shape.Spine,99,2730),
                new Blow(Motion.Cast,Shape.Rain,116,4200,true)},
            new[]{ // Pierce
                new Blow(Motion.Cast,Shape.Scope,111,3530)},
            // Veil warden
            new[]{ // SnowBlind
                new Blow(Motion.Shiver,Shape.Hail,106,3150,false,-6),
                new Blow(Motion.Unfurl,Shape.Shardfall,123,3920,false,6)},
            new[]{ // BlueVow
                new Blow(Motion.Pluck,Shape.Tethers,116,4220),
                new Blow(Motion.Sink,Shape.Ghosts,99,4940)},
            new[]{ // WhiteThrone
                new Blow(Motion.Cast,Shape.Procession,119,3810),
                new Blow(Motion.Lift,Shape.StarGap,101,5430)},
            new[]{ // LastVigil
                new Blow(Motion.Preen,Shape.Umbra,113,3230),
                new Blow(Motion.Sweep,Shape.Compass,99,3420),
                new Blow(Motion.Sink,Shape.Echoes,115,5270)},
        };
        // One target lock, body motion and visible floor contour per strike.
        // Shape construction never reads the live player position.
        void Combo(Move move,int b,int sign){
            var chain=combinations[(int)move-(int)Move.PearlDive];
            var cue=chain[b];
            bool closing=b==chain.Length-1;
            Timing(cue.pose,cue.seconds,cue.power,closing?(chain.Length==1?.64f:.76f):.37f,chain.Length);
            Vector3 p=origin,f=forward,s=side,t=prey;
            float lr=sign;
            windup=cue.release;
            if(move<=Move.WinterVigil || cue.release!=0){
                // A feint reads in the shoulder and a held pose has a
                // longer punish window. A fast reply still has its full
                // warning, and only turns at an authored re-aim point.
                if(closing)recovery=cue.seconds>=1.29f?1.19f:chain.Length==4?1.04f:.88f;
                else recovery=chain[b+1].seconds<.9f?.285f:.37f;
            }
            // Only the contact beats in a mixed string can be turned.
            melee=cue.shape==Shape.Fang || cue.shape==Shape.Left || cue.shape==Shape.Right;
            switch(cue.shape){
                // Drowned City. The outer lights mark the return trip.
                case Shape.Guides:
                    for(int j=-1;j<=1;j+=2){
                        Disc(t+s*j*2.34f,1.61f);Disc(t+s*j*1.22f+f*2.61f,1.29f);
                    }
                    Strip(p,t+f*1.02f,.64f);break;
                case Shape.Channel:
                    Strip(p,p+f*8.84f,1.31f);
                    for(int j=-1;j<=1;j+=2)Arc(p+f*4.6f,125*j,3.82f,32,2.18f);
                    break;
                case Shape.Mirror:
                    for(int j=-1;j<=1;j+=2){
                        Strip(t-s*j*2.98f,t+f*3.55f+s*j*1.6f,.68f);
                        Strip(t-s*j*2.98f,t-f*3.55f+s*j*1.6f,.68f);
                    }
                    Disc(t,1.06f);break;
                case Shape.Sash:
                    Strip(t-s*5.82f-f*2.35f,t+s*5.82f+f*2.35f,1.21f);
                    Disc(t+s*3.03f+f*1.23f,2.08f);break;
                case Shape.Tethers:
                    Disc(t,1.44f);
                    for(int j=-1;j<=1;j+=2)Strip(p+s*j*3.11f,t,.83f);
                    break;
                case Shape.Delta:
                    for(int j=-1;j<=1;j+=2)Strip(p,p+f*8.43f+s*j*5.73f,.84f);
                    Strip(p+f*4.85f-s*4.47f,p+f*4.85f+s*4.47f,.87f);break;
                case Shape.Pool:
                    Disc(t,4.67f,2.77f);Disc(t,1.06f);break;
                case Shape.Pin:
                    Disc(t,1.37f);
                    for(int j=-1;j<=1;j+=2)Disc(t+f*j*2.43f,.98f);
                    break;
                case Shape.Splash:
                    Disc(p+f*2.14f,2.16f);
                    Arc(p+f*2.14f,0,5.77f,76,4.04f);break;
                case Shape.Wall:
                    Strip(p+f*2.37f-s*5.48f,p+f*2.37f+s*5.48f,1.35f);
                    Strip(p+f*6.36f-s*5.48f,p+f*6.36f+s*5.48f,.73f);break;
                case Shape.Sounder:
                    Strip(p,p+f*8.38f,.91f);
                    Disc(p+f*6.31f,2.95f,1.48f);break;
                case Shape.Well:
                    Disc(t,2.28f);Disc(t,6.32f,4.61f);break;
                case Shape.Drop:
                    Disc(t,1.66f);Arc(t,180,3.83f,51,1.52f);break;
                case Shape.Pierheads:
                    for(int j=-1;j<=1;j+=2){
                        Disc(p+f*3.23f+s*j*2.88f,2.04f);
                        Strip(p+f*3.23f+s*j*2.88f,p+f*7.68f+s*j*.37f,.97f);
                    }break;
                case Shape.RakeIn:
                    Arc(p,85*lr,5.8f,92);
                    for(int j=0;j<2;j++)Strip(p-s*(1.61f+2.21f*j),p-s*(1.61f+2.21f*j)+f*5.73f,.68f);
                    break;
                case Shape.Wedge:
                    Arc(p,0,5.44f,37);
                    for(int j=-1;j<=1;j+=2)Arc(p,j*89,4.26f,21);
                    break;
                case Shape.Split:
                    for(int j=-1;j<=1;j+=2){
                        Arc(p,j*36,7.52f,21);
                        Disc(p+f*2.32f+s*j*.96f,1.47f);
                    }break;
                case Shape.Vice:
                    for(int j=-1;j<=1;j+=2)Arc(t+s*j*3.41f,-90*j*lr,4.37f,28);
                    break;
                case Shape.Backwash:
                    Strip(p+f*8.64f+s*2.81f,p-s*2.74f,1.04f);
                    Arc(p+f*3.38f,180,3.61f,97,1.49f);break;
                case Shape.Ghosts:
                    for(int j=0;j<3;j++)Disc(t+Dir(f,j*120+14)*2.46f,1.84f);
                    break;
                case Shape.WingCut:
                    Arc(p,43*lr,7.11f,54,1.95f);Arc(p,-72*lr,4.16f,52);break;
                case Shape.Eyelet:
                    for(int j=0;j<3;j++)Arc(t,j*120+24,5.87f,47,1.78f);break;
                case Shape.Causeway:
                    for(int j=-1;j<=1;j++)Strip(p+s*j*3.05f,p+f*8.54f+s*j*1.67f,.78f);break;
                case Shape.Flood:
                    Arc(p,0,8.3f,102,4.21f);
                    Arc(p,0,2.39f,123);break;
                case Shape.SeamLine:
                    Strip(t-s*4.8f+f*3.7f,t+s*4.8f-f*3.7f,1.01f);
                    Strip(t-s*4.8f-f*3.7f,t+s*4.8f+f*3.7f,.65f);break;
                case Shape.OuterBell:
                    Disc(p,7.34f,4.58f);Disc(p,2.17f);break;
                case Shape.Chime:
                    Disc(t,1.48f);
                    for(int j=-1;j<=1;j+=2)Disc(t+s*3.38f*j,2.15f,1.12f);
                    break;
                case Shape.Echoes:
                    for(int j=-1;j<=1;j+=2)Disc(t+f*j*2.47f,4.21f,2.16f);break;
                // Last Foundry. Channels and vents leave lateral lanes.
                case Shape.Seal:
                    Disc(t,1.66f);Strip(t-f*4.64f,t+f*4.64f,.76f);
                    Strip(t+s*3.26f+f*2.2f,t-s*3.26f+f*2.2f,.69f);break;
                case Shape.Needle:
                    Strip(p,p+f*10.1f,.7f);Disc(p+f*7.36f,1.76f);break;
                case Shape.Vane:
                    for(int j=0;j<4;j++){
                        Vector3 ray=Dir(f,j*90);
                        Strip(p+ray*1.23f,p+ray*6.87f+Dir(ray,90*lr)*3.18f,1.13f);
                    }break;
                case Shape.AnvilGap:
                    for(int j=-1;j<=1;j+=2)Strip(t+s*4.24f+f*j*2.15f,t-s*4.24f+f*j*2.15f,1.06f);
                    Strip(t-f*3.21f,t+f*3.21f,.83f);break;
                case Shape.Scar:
                    Strip(t-f*3.66f,t+f*3.66f,1.02f);
                    Disc(t+f*2.51f,1.71f);break;
                case Shape.Rain:
                    Disc(t,1.58f);
                    for(int j=0;j<4;j++)Disc(t+Dir(f,j*90+31)*3.49f,1.31f);break;
                case Shape.Teeth:
                    for(int j=-2;j<=2;j++)Disc(p+s*j*1.91f+f*(4.76f-.57f*j*j),1.41f);break;
                case Shape.AnvilHead:
                    Disc(p+f*2.84f,2.26f);Strip(p+f*2.84f-s*5.71f,p+f*2.84f+s*5.71f,1.14f);break;
                case Shape.Chimneys:
                    for(int j=-1;j<=1;j+=2){
                        Disc(p+f*3.36f+s*2.08f*j,1.83f);
                        Arc(p,j*29,8.21f,15,5.17f);
                    }break;
                case Shape.Wheel:
                    Disc(p,2.13f);
                    for(int j=0;j<5;j++)Arc(p,72*j,6.85f,14,2.12f);break;
                case Shape.Rupture:
                    Disc(t,1.58f);
                    for(int j=0;j<3;j++)Strip(t,t+Dir(f,j*120+17)*3.71f,.62f);break;
                case Shape.Procession:
                    Strip(p,p+f*9.13f,1.11f);
                    for(int j=-1;j<=1;j+=2)Strip(p+s*3.71f*j,p+f*8.38f+s*3.71f*j,.88f);
                    break;
                case Shape.Heart:
                    for(int j=-1;j<=1;j+=2)Disc(t+f*.97f+s*j*1.21f,1.97f);
                    Arc(t-f*2.18f,0,2.79f,37);break;
                case Shape.Silk:
                    for(int j=-1;j<=1;j+=2){
                        Strip(p+s*j*2.39f,p+f*3.26f,.86f);
                        Strip(p+f*3.26f,p+f*8.32f+s*j*3.9f,.86f);
                    }break;
                case Shape.Briar:
                    for(int j=0;j<5;j++)Arc(t,72*j+21,5.22f,19,1.38f);break;
                case Shape.CindersEye:
                    Disc(t,4.92f,2.71f);
                    for(int j=0;j<3;j++)Disc(t+Dir(f,j*120+33)*1.69f,.91f);break;
                case Shape.Fork:
                    Strip(p,p+f*3.71f,1.25f);
                    for(int j=-1;j<=1;j+=2)Strip(p+f*3.71f,p+f*8.64f+s*4.3f*j,1.03f);break;
                case Shape.Bite:
                    Arc(p,0,4.33f,59);Disc(p+f*4.31f,1.59f);break;
                // Vanished Sun. Astronomical shadows interrupt the rays.
                case Shape.Spine:
                    Strip(p-f*2.77f,p+f*9.2f,.89f);
                    for(int j=0;j<3;j++)Disc(p+f*(1.81f+2.99f*j),1.61f);break;
                case Shape.Blind:
                    Arc(p,lr*99,6.31f,129,1.18f);
                    Arc(p,-lr*54,5.46f,21,2.08f);break;
                case Shape.Hail:
                    for(int j=-2;j<=2;j++)Disc(t+s*j*2.09f+f*(j%2==0?0:1.99f),1.31f);break;
                case Shape.Comet:
                    Strip(p,p+f*9.83f,1.29f);
                    for(int j=-1;j<=1;j+=2)Strip(p+f*1.55f+s*j*4.4f,p+f*7.27f,.91f);break;
                case Shape.Binary:
                    for(int j=-1;j<=1;j+=2)Disc(t+s*j*2.11f,3.11f,1.33f);break;
                case Shape.Orbit:
                    for(int j=0;j<3;j++){
                        float angle=120*j;
                        Strip(p+Dir(f,angle)*4.21f,p+Dir(f,angle+120)*4.21f,.91f);
                    }break;
                case Shape.Scope:
                    Strip(p,t+f*2.13f,.76f);Disc(t,2.53f,1.22f);break;
                case Shape.Compass:
                    for(int j=0;j<4;j++)Arc(t,j*90,5.34f,17,.51f);break;
                case Shape.StarGap:
                    for(int j=0;j<5;j++)Strip(t+Dir(f,j*72)*4.15f,t+Dir(f,j*72+144)*4.15f,.58f);break;
                case Shape.Solar:
                    Disc(p,2.72f);
                    for(int j=0;j<5;j++)Arc(p,j*72+36,8.54f,17,2.36f);break;
                case Shape.Shade:
                    Arc(p,180,7.61f,158,1.57f);break;
                case Shape.Sunset:
                    Strip(t-s*6.71f,t+s*6.71f,1.18f);Arc(t,0,4.3f,89,2.14f);break;
                case Shape.Umbra:
                    Disc(p,2.36f);Disc(t,3.89f,2.18f);break;
                case Shape.Ray:
                    for(int j=-2;j<=2;j++)Arc(p,lr*(j*31+12),9.82f,8,.96f);break;
                case Shape.Sundown:
                    Disc(t,2.09f);
                    for(int j=0;j<4;j++)Arc(t,j*90+45,5.12f,24,2.27f);break;
                case Shape.Fan:
                    for(int j=-2;j<=2;j++)Arc(p,j*32,8.43f,9,.64f);
                    break;
                // The successive sweeps share their anchor unless the next
                // Blow has a fresh aim. Leave at least one short way out of
                // each trap even if the player has no invulnerability.
                case Shape.Drift:
                    for(int j=0;j<4;j++)
                        Disc(t+f*(j-1.5f)*1.66f+s*Mathf.Sin(j*1.86f)*1.44f,1.3f);
                    break;
                case Shape.Anchor:
                    spell=Spell.Pillar;
                    // A heavy bell swings from the far mark toward the body.
                    Strip(p,t+f*2f,1.09f);
                    Arc(t+f*2f,180,3.46f,63,1.59f);break;
                case Shape.UndertowCut:
                    Strip(t-s*4.6f-f*3.8f,t+s*4.6f+f*3.8f,1.05f);
                    Arc(t-s*2.94f,lr*56,4.7f,58,2.93f);break;
                case Shape.Carillon:
                    spell=Spell.Choir;
                    // Alternate the sounding bells in the same circle.
                    for(int j=0;j<4;j++)
                        Disc(t+Dir(f,90*j+(b==0?0:45)*lr)*2.77f,1.67f);
                    if(b==0)Disc(t,1.21f);
                    break;
                case Shape.FurnaceSplit:
                    Strip(p,p+f*5.09f,1.1f);
                    for(int j=-1;j<=1;j+=2)
                        Strip(p+f*4.13f,p+f*10.1f+s*j*2.85f,.86f);
                    break;
                case Shape.RivetLine:
                    spell=Spell.Pillar;
                    for(int j=0;j<5;j++)
                        Disc(p+f*(1.25f+1.97f*j)+s*(j%2==0?-.74f:.74f),1.43f);
                    break;
                case Shape.SteamVents:
                    spell=Spell.Pillar;
                    for(int j=-1;j<=1;j+=2){
                        Disc(t+s*j*2.52f+f*1.68f,1.49f);
                        Disc(t+s*j*1.24f-f*1.33f,1.57f);
                    }
                    Disc(t,.99f);break;
                case Shape.RoseCross:
                    spell=Spell.Briar;
                    for(int j=-1;j<=1;j+=2){
                        Strip(t-f*4.92f+s*j*2.6f,t+f*4.92f-s*j*2.6f,.86f);
                        Disc(t+s*j*2.94f,1.47f);
                    }break;
                case Shape.Burrow:
                    spell=Spell.Jaws;
                    // The jaw seams point towards the locked centre.
                    for(int j=-1;j<=1;j+=2){
                        Disc(t+f*j*2.29f+s*j*.88f,1.28f);
                        Disc(t+s*j*2.92f-f*j*.45f,1.11f);
                    }
                    Disc(t,1.62f);break;
                case Shape.Judgement:
                    Strip(t-s*5.1f,t+s*5.1f,1.02f);
                    Arc(t+f*1.21f,0,4.84f,75,1.43f);
                    Disc(t-f*2.88f,1.44f);break;
                case Shape.Impact:
                    spell=Spell.Ice;
                    Disc(t,1.94f);
                    for(int j=0;j<3;j++)
                        Strip(t,t+Dir(f,lr*25+120*j)*5.77f,.77f);
                    break;
                case Shape.Shardfall:
                    spell=Spell.Ice;
                    for(int j=-2;j<=2;j++)
                        Disc(t+s*j*2.46f+f*(j%2)*1.49f,1.52f);
                    break;
                case Shape.ParallaxWheel:
                    spell=Spell.Orbit;
                    for(int j=0;j<3;j++){
                        Arc(t,lr*27+j*120,5.28f,30,1.41f);
                        Disc(t+Dir(f,lr*87+j*120)*3.54f,1.19f);
                    }
                    break;
                case Shape.SunDisc:
                    spell=Spell.Halo;
                    // Zenith's final detonation swaps the eye and the rim.
                    if(b==3){
                        Disc(t,4.87f,2.06f);
                        for(int j=0;j<3;j++)Disc(t+Dir(f,120*j)*5.44f,1.01f);
                    }else{
                        Disc(t,1.93f);
                        for(int j=0;j<5;j++)Arc(t,72*j+lr*18,6.27f,20,1.66f);
                    }break;
                case Shape.BrineHook:
                    Arc(t-s*1.76f,lr*83,3.31f,115,1.29f);
                    Strip(t-s*1.65f-f*3.55f,t-s*1.65f+f*3.55f,.76f);break;
                case Shape.CoalNest:
                    spell=Spell.Coals;
                    Disc(t,1.51f);
                    for(int j=0;j<4;j++)
                        Disc(t+Dir(f,90*j+lr*17)*3.43f,1.77f);
                    break;
                case Shape.NoonHand:
                    spell=Spell.Orbit;
                    Strip(t-s*5.4f-f*1.8f,t+s*5.4f+f*1.8f,1.07f);
                    Arc(t,lr*149,5.38f,24,1.04f);
                    Disc(t+f*3.11f,1.37f);break;
                case Shape.RockLine:
                    spell=Spell.Pillar;
                    for(int j=-2;j<=2;j++)
                        Disc(t+s*j*2.13f+f*Mathf.Abs(j)*1.38f,1.65f);
                    break;
                case Shape.CandleFire:
                    spell=Spell.Coals;
                    Disc(t,1.59f);
                    for(int j=-1;j<=1;j+=2)
                        Disc(t+s*3.4f*j,2.28f,1.02f);
                    break;
                case Shape.Trapline:
                    spell=Spell.Briar;
                    for(int j=-1;j<=1;j+=2){
                        Strip(t-f*4.7f+s*1.84f*j,t+f*4.7f+s*1.84f*j,.72f);
                        Disc(t+f*2.82f*j,1.35f);
                    }
                    Disc(t,1.23f);break;
                case Shape.Mark:Disc(t,1.97f);break;
                case Shape.Scissors:
                    for(int j=-1;j<=1;j+=2)Strip(p+s*j*3.79f,p+f*8.3f-s*j*2.91f,.84f);
                    break;
                case Shape.Left:Arc(p,-56,4.14f,82);break;
                case Shape.Right:Arc(p,56,4.14f,82);break;
                case Shape.Reef:
                    for(int j=-2;j<=2;j++)Disc(t+s*j*2.76f+f*(j*j*.54f),1.56f);
                    break;
                case Shape.Quake:Disc(p,4.12f);break;
                case Shape.Cross:
                    Strip(t-s*4.85f,t+s*4.85f,.96f);
                    Strip(t-f*4.85f,t+f*4.85f,.96f);
                    break;
                case Shape.Cage:Disc(t,4.71f,1.79f);break;
                case Shape.Crush:Disc(p+f*3.07f,2.58f);break;
                case Shape.Piers:
                    for(int j=-1;j<=1;j+=2)Strip(p+s*2.85f*j,p+s*2.85f*j+f*8.8f,1.57f);
                    break;
                case Shape.Wake:
                    Strip(p,p+f*9.6f,1.29f);
                    Arc(p+f*1.28f,0,3.92f,56);
                    break;
                case Shape.Collapse:
                    Disc(p+f*1.8f,2.86f);
                    for(int j=-1;j<=1;j+=2)Strip(p+f*2.8f,p+f*8.9f+s*j*4.33f,.88f);
                    break;
                case Shape.Diagonal:Strip(p-s*2.49f,p+s*3.49f+f*9.2f,1.17f);break;
                case Shape.Return:Strip(p+s*3.46f,p-s*3.12f+f*9.2f,1.21f);break;
                case Shape.Hook:
                    Arc(p,lr*69,6.58f,77,1.16f);
                    Strip(p,p+f*6.7f,.76f);
                    break;
                case Shape.Gust:
                    for(int j=-1;j<=1;j+=2)Arc(p,56*j,8.67f,37,.84f);
                    break;
                case Shape.Draw:Disc(p,7.42f,3.65f);break;
                case Shape.Row:Strip(t-s*5.7f,t+s*5.7f,1.31f);break;
                case Shape.Stars:
                    for(int j=0;j<5;j++)Disc(p+Dir(f,j*72)*4.12f,1.87f);
                    break;
                case Shape.Ripple:
                    Disc(p,3.51f,1.32f);Disc(p,7.13f,5.15f);break;
                case Shape.Bells:
                    Disc(t,2.17f);
                    for(int j=-1;j<=1;j+=2)Disc(t+s*j*3.28f-f*1.87f,1.67f);
                    break;
                case Shape.Skewer:
                    Strip(p,p+f*10.25f,1.03f);break;
                case Shape.Crescent:Arc(p,lr*133,6.52f,126,.51f);break;
                case Shape.Triple:
                    for(int j=-1;j<=1;j++)Disc(t+s*j*3.18f,1.72f);
                    break;
                case Shape.Burst:
                    Disc(t,2.03f);
                    for(int j=0;j<4;j++){Vector3 ray=Dir(f,45+90*j);Strip(t,t+ray*4.54f,.58f);}
                    break;
                case Shape.Blades:
                    for(int j=0;j<4;j++)Arc(p,90*j+lr*23,7.87f,21,1.29f);
                    break;
                case Shape.Lattice:
                    for(int j=-1;j<=1;j+=2){
                        Strip(t+f*1.88f*j-s*4.67f,t+f*1.88f*j+s*4.67f,.84f);
                        Strip(t+s*1.88f*j-f*4.67f,t+s*1.88f*j+f*4.67f,.84f);
                    }break;
                case Shape.Petals:
                    for(int j=0;j<6;j++)Disc(t+Dir(f,60*j)*2.76f,1.44f);
                    break;
                case Shape.Fang:Arc(p,0,4.13f,62);break;
                case Shape.Iris:
                    for(int j=0;j<3;j++)Arc(p,120*j,7.28f,42,.94f);
                    break;
                case Shape.Meridian:
                    Strip(p-f*6.9f,p+f*6.9f,1.04f);
                    Strip(p-s*6.9f,p+s*6.9f,1.04f);break;
                case Shape.Eclipse:
                    Arc(p,180,8.21f,151,.92f);Disc(p+f*4.48f,1.56f);break;
            }
        }
        // A move describes the rules of a string. Its delivery belongs to
        // the creature. Morgan's original light bursts follow his hammer and
        // the Advocate follows a weapon cut with a blade wave. Keep the same
        // separation here between a contact and any later spell or shockwave.
        // The target is the snapshot from StartBeat. It never tracks a roll.
        void Cue(Motion gesture,float release,float delay=0){
            motion=gesture;
            windup=release;
            warning+=delay;
        }
        void Cut(Motion gesture,float angle,float half,float release,float delay=0){
            count=0;
            Cue(gesture,release,delay);
            Arc(origin,angle,4f,half);
        }
        void Jab(Motion gesture,float offset,float width,float release,float delay=0){
            count=0;
            Cue(gesture,release,delay);
            Strip(origin,origin+forward*4f+side*offset,width);
        }
        // Keep the effective reach inside the lock distance plus the width
        // of the contact piece. The slight overshoot covers the player's
        // centre at the start distance. Shears has two distinct claw lanes.
        void FitContact(int design){
            float edge=ContactRange(design)+.26f;
            for(int j=0;j<count;j++){
                var z=zones[j];
                z.radius=edge;
                zones[j]=z;
            }
        }

        // The world encounters teach lanes, nesting ground marks, then
        // rotating gaps. Contracts teach one family of counterplay each.
        void Field(int id,int sign){
            Vector3 p=origin,f=forward,s=side,t=prey;
            switch(id){
            case 15:
                if(kind==Move.Hunt)Jab(Motion.Pounce,.29f,.94f,-.08f);
                if(kind==Move.Maw)Cut(Motion.Clasp,12*sign,63,.057f,.15f);
                if(kind==Move.Wake){
                    count=0;Cue(Motion.Scoop,.072f,.14f);
                    for(int j=-1;j<=1;j+=2)Strip(p+s*j*2.18f,t-s*j*.57f+f*3.64f,.98f);
                }break;
            case 16:
                if(kind==Move.Forge){
                    count=0;Cue(Motion.Flare,-.07f);Disc(t,1.58f);
                    for(int j=-1;j<=1;j+=2)Disc(t+s*j*3.19f,2.41f,1.12f);
                    spell=Spell.Coals;
                }
                if(kind==Move.Drum){
                    count=0;Cue(beat==0?Motion.Lift:Motion.Scoop,beat==0?.075f:-.10f,beat==0?.27f:0);
                    Disc(t,1.45f);
                    Disc(t+s*(beat==1?-2.7f:2.7f),1.88f);
                    spell=Spell.Coals;
                }break;
            case 17:
                if(kind==Move.Sundial||kind==Move.Meridian){
                    count=0;Cue(beat==0?Motion.Drawback:Motion.Swing,beat==0?.069f:-.103f);
                    for(int j=0;j<3;j++)Arc(t,sign*(beat*54+120*j),6.17f,28,1.29f);
                    Disc(t,.91f);spell=Spell.Orbit;
                }
                if(kind==Move.Point)Cut(Motion.Thrust,9*sign,31,-.13f);break;
            case 18:
                if(kind==Move.Hunt)Jab(Motion.Pounce,.13f,1.03f,-.12f);
                if(kind==Move.Maw)Cut(Motion.Clasp,0,67,.062f,.18f);
                if(kind==Move.Snare){
                    count=0;Cue(Motion.Sink,.065f);
                    for(int j=-1;j<=1;j++)Disc(t+f*j*2.25f+s*j*(beat==0?1.8f:-1.8f),1.5f);
                    spell=Spell.Jaws;
                }break;
            case 19:
                if(kind==Move.Point)Jab(Motion.Thrust,-.27f,.75f,-.09f);
                if(kind==Move.Reverse)Cut(Motion.Backhand,31,59,.075f,.14f);
                if(kind==Move.Rake)Cut(Motion.Hook,-42,75,-.06f);break;
            case 20:
                if(kind==Move.Crush)Cut(Motion.Overarm,5,38,.072f,.36f);
                if(kind==Move.Rake)Cut(Motion.Swing,-56,85,-.112f);
                if(kind==Move.Drum)spell=Spell.Pillar;
                break;
            case 21:
                if(kind==Move.Clutch||kind==Move.Sparks){
                    count=0;Cue(beat==0?Motion.Flare:Motion.Fold,beat==0?.064f:-.09f);
                    for(int j=-1;j<=1;j++)Disc(t+s*j*2.78f+f*j*(beat==0?1.2f:-1.2f),1.52f);
                    spell=Spell.Coals;
                }break;
            case 22:
                if(kind==Move.Point)Jab(Motion.Pluck,-.19f,.82f,-.09f);
                if(kind==Move.Trine){
                    count=0;Cue(Motion.Grasp,.049f);
                    for(int j=-1;j<=1;j++)Strip(t+s*j*2.8f-f*4.23f,t+s*j*1.67f+f*4.23f,.76f);
                    spell=Spell.Briar;
                }break;
            case 23:
                if(kind==Move.Maw)Cut(Motion.Ram,7*sign,54,.068f,.09f);
                if(kind==Move.Hunt)Jab(Motion.Rush,-.37f,.91f,-.093f);
                if(kind==Move.Reverse)Cut(Motion.Scoop,37,64,.08f,.19f);break;
            case 24:
                if(kind==Move.Point)Jab(Motion.Reel,.27f,.68f,.065f,.16f);
                if(kind==Move.Rake)Cut(Motion.Sweep,-42,74,-.075f);
                if(kind==Move.Reverse)Cut(Motion.Reap,58,82,-.116f);break;
            case 25:
                if(kind==Move.Crush)Cut(Motion.Hammer,-11,48,.076f,.38f);
                if(kind==Move.Rake)Cut(Motion.Drawback,-19,46,-.117f);
                if(kind==Move.Kiln)spell=Spell.Pillar;break;
            case 26:
                if(kind==Move.Vow){
                    count=0;Cue(Motion.Skim,beat==0?.063f:-.085f);
                    float offset=beat==0?3.7f:-3.7f;
                    Strip(t+s*offset-f*4.3f,t-s*offset+f*4.3f,1.24f);
                    Disc(t+s*offset,1.59f);
                }break;
            case 27:
                if(kind==Move.Ripples||kind==Move.Bell){
                    count=0;Cue(Motion.Pluck,.073f,.18f);
                    Disc(t,1.36f);Disc(t,5.11f,3.38f);spell=Spell.Choir;
                }break;
            case 28:
                if(kind==Move.Hunt)Cut(Motion.Pounce,0,47,-.103f);
                if(kind==Move.Maw)Cut(Motion.Grasp,13,52,.062f,.16f);
                if(kind==Move.Icefall)spell=Spell.Ice;break;
            case 29:
                if(kind==Move.Point)Jab(Motion.Thrust,.19f,.72f,-.126f);
                if(kind==Move.Rake)Cut(Motion.Hook,-54,83,.067f,.13f);
                if(kind==Move.Reverse)Cut(Motion.Backhand,38,62,-.083f);break;
            }
        }

        void Shoals(int id,int sign){
            Vector3 p=origin,f=forward,s=side,t=prey;
            int b=beat;
            switch(id){
            case 0: // Neris cuts back with the free blade. The current splits behind the mark.
                switch(kind){
                case Move.HookCut:
                    if(b==0)Cut(Motion.Skim,sign*25,52,-.10f);
                    else Cut(Motion.Reap,-sign*46,75,.03f,.07f);
                    break;
                case Move.Rake:Cut(Motion.Hook,-39,62,-.089f);break;
                case Move.Reverse:Cut(Motion.Scoop,18,42,.042f,.12f);break;
                case Move.NeedleStep:
                    if(b==0)Jab(Motion.Lunge,.35f,.75f,-.063f,.08f);
                    else Cut(Motion.Backhand,-sign*37,61,.04f);
                    break;
                case Move.TwinReef:
                    count=0;Cue(b==0?Motion.Reel:Motion.Wing,b==0?-.07f:.04f);
                    if(b==0)Strip(p,p+f*10.7f,.97f);
                    else for(int k=-1;k<=1;k+=2)Strip(p+s*k*2.73f,p+f*10.72f-s*k*.84f,.91f);
                    break;
                case Move.Wake:
                    count=0;Cue(Motion.Dive,-.12f);
                    Strip(p,p+f*5,.97f);
                    for(int k=-1;k<=1;k+=2)Strip(p+f*5,p+f*9+s*k*3.57f,.86f);
                    break;
                case Move.Return:
                    if(b==0)Cue(Motion.Reel,-.11f);
                    else {
                        count=0;Cue(Motion.Unfurl,.062f);
                        for(int k=-1;k<=1;k+=2)Strip(p+f*9+s*k*3.8f,p+s*k*.56f,.81f);
                    }break;
                case Move.Snare:
                    if(b==0)Cue(Motion.Grasp,-.08f);
                    else {count=0;Cue(Motion.Sweep,.08f);Strip(t-s*3.9f-f*2,t+s*3.9f+f*2,1.27f);}
                    break;
                }
                break;
            case 1: // Torv's bell is carried on his right. Its ringing edge comes back across the body.
                switch(kind){
                case Move.HaftBash:Cut(Motion.Backhand,37,65,-.13f,.16f);break;
                case Move.Crush:Cut(Motion.Hammer,12,36,.069f,.10f);break;
                case Move.Point:Cut(Motion.Grasp,-18,43,-.08f);break;
                case Move.Reverse:Cut(Motion.Swing,49,74,-.06f,.13f);break;
                case Move.BellClap:Cut(Motion.Brace,0,51,.06f,-.08f);break;
                case Move.Anvil:
                    if(b==0)Cut(Motion.Hook,-36,61,-.04f);
                    else if(b==1)Cut(Motion.Sweep,55,79,-.14f,.15f);
                    else {count=0;Cue(Motion.Sink,.05f);Disc(t,1.85f);Disc(t,6.4f,4.4f);}
                    break;
                case Move.Drum:
                    count=0;
                    if(b<2){
                        Cue(b==0?Motion.Lift:Motion.Drawback,b==0?-.124f:.03f,b==0?.17f:0);
                        Disc(t+s*(b==0?1.1f:-1.1f),1.77f);
                    }else {Cue(Motion.Hammer,.065f);Disc(t,4.9f,1.76f);}
                    break;
                case Move.FaultRun:
                    count=0;
                    Cue(b==0?Motion.Roll:b==1?Motion.Reel:Motion.Pound,b==2?.06f:-.11f,b==2?.21f:0);
                    Arc(p,0,4.8f+b*3.1f,47,1.56f+b*3.1f);break;
                case Move.Ripples:
                    Cue(b==0?Motion.Lift:b==1?Motion.Flare:Motion.Shiver,b==2?.05f:-.14f);break;
                case Move.Bell:Cue(Motion.Sink,.06f,.12f);break;
                }
                break;
            case 2: // The Breakwater works sideways. The gap between the pincers closes on beat two.
                switch(kind){
                case Move.BodyCheck:Cut(Motion.Scuttle,sign*34,57,-.11f);break;
                case Move.Crush:Cut(Motion.Clasp,0,72,-.04f);break;
                case Move.Rake:Cut(Motion.Reel,-19,44,.01f);break;
                case Move.Reverse:Cut(Motion.Reap,51,76,-.09f);break;
                case Move.Shears:
                    if(b==0)Cue(Motion.Grasp,-.08f);
                    else Jab(Motion.Ram,0,1.03f,.045f,.08f);
                    break;
                case Move.Pincer:
                    count=0;Cue(Motion.Scuttle,-.085f);
                    for(int k=-1;k<=1;k+=2)Strip(p+s*k*2.85f,p+f*6.75f+s*k*.87f,1.1f);
                    break;
                case Move.Harpoon:
                    count=0;Cue(b==0?Motion.Clasp:Motion.Reel,b==0?-.08f:.052f);
                    if(b==0)for(int k=-1;k<=1;k+=2)Strip(p+s*k*1.72f,p+f*11-s*k*2.85f,.83f);
                    else Disc(t,2.3f);break;
                case Move.Breach:
                    count=0;Cue(Motion.Brace,.054f);
                    Arc(p,sign*26,6.16f,47);break;
                case Move.Sluice:
                    count=0;Cue(Motion.Scoop,-.075f);
                    for(int k=-1;k<=1;k++)Strip(p+s*k*3.48f,p+s*k*1.47f+f*8.71f,.76f);
                    break;
                }
                break;
            case 3: // Vey banks, glides past the hero and cuts the return path on a diagonal.
                switch(kind){
                case Move.WingClip:Cut(Motion.Wing,sign*58,79,-.11f);break;
                case Move.NeedleStep:
                    if(b==0)Cut(Motion.Dive,sign*25,46,.04f);
                    else Jab(Motion.Thrust,-.42f,.78f,-.13f);
                    break;
                case Move.SilkDraw:
                    if(b==0)Cut(Motion.Skim,-sign*49,72,-.123f);
                    else Cut(Motion.Lift,sign*21,37,.07f,.08f);
                    break;
                case Move.Reverse:Cut(Motion.Roll,41,65,-.109f);break;
                case Move.Wake:
                    count=0;Cue(Motion.Skim,-.073f);Strip(p-s*1.45f,p+f*9+s*2.49f,1.24f);break;
                case Move.Return:
                    count=0;Cue(b==0?Motion.Wing:Motion.Dive,b==0?-.12f:.041f);
                    if(b==0)Strip(p+s*1.42f,p+f*8-s*2.25f,1.06f);
                    else Strip(p+f*8+s*2.25f,p-s*1.42f,1.31f);break;
                case Move.Snare:
                    count=0;Cue(b==0?Motion.Preen:Motion.Unfurl,b==0?.06f:-.13f);
                    if(b==0)for(int k=-1;k<=1;k+=2)Strip(t+s*2.31f*k-f*4,t+s*2.31f*k+f*4,1.24f);
                    else Arc(t-f*2.72f,0,5.4f,32);break;
                case Move.CrossWind:Cue(b==0?Motion.Roll:Motion.Sweep,b==0?-.127f:.057f);break;
                }
                break;
            case 4: // The clapper reverses under the dome. Its echoes alternate in and out.
                switch(kind){
                case Move.BellClap:Cut(Motion.Sink,0,66,.077f,.15f);break;
                case Move.PendulumCut:
                    Cut(b==0?Motion.Reap:Motion.Backhand,sign*(b==0?-45:39),b==0?68:75,b==0?-.123f:.042f,b==0?.06f:-.09f);break;
                case Move.Drum:
                    count=0;Cue(b==0?Motion.Preen:b==1?Motion.Cry:Motion.Sink,b==2?.072f:-.07f);
                    if(b==1)Disc(t,5,1.64f);else Disc(t,b==0?1.56f:2.33f);break;
                case Move.Bell:count=0;Cue(Motion.Unfurl,-.11f);Disc(p,2.04f);Disc(p,7.29f,4.23f);break;
                case Move.Eye:count=0;Cue(Motion.Coil,.025f);Disc(t,2.13f);break;
                case Move.Ripples:count=0;Cue(b==2?Motion.Hammer:Motion.Coil,b==2?.07f:-.13f);
                    Disc(p,7.93f-2.42f*b,b==2?0:5.35f-2.42f*b);break;
                case Move.Lantern:
                    count=0;Cue(b==0?Motion.Shiver:Motion.Reel,b==0?.066f:-.088f);
                    if(b==0)for(int k=0;k<4;k++)Disc(t+Dir(f,k*90)*2.41f,1.42f);
                    else Disc(t,2.44f);break;
                }
                break;
            }
        }
        void Foundry(int id,int sign){
            Vector3 p=origin,f=forward,s=side,t=prey;
            int b=beat;
            switch(id){
            case 5: // Serit binds with one hand and drives the brand point-first with the other.
                switch(kind){
                case Move.HookCut:
                    if(b==0)Cut(Motion.Grasp,-19,42,.021f);
                    else Jab(Motion.Lunge,.14f,.72f,-.08f);
                    break;
                case Move.NeedleStep:
                    Jab(b==0?Motion.Brace:Motion.Thrust,b==0?-.43f:.41f,b==0?.81f:.69f,b==0?-.136f:.039f);break;
                case Move.Point:Jab(Motion.Thrust,.12f,.61f,.071f);break;
                case Move.Rake:Cut(Motion.Drawback,-29,47,-.069f);break;
                case Move.Reverse:Cut(Motion.Reap,44,71,-.101f,.094f);break;
                case Move.DoubleBrand:
                    if(b==0)Cut(Motion.Overarm,13,36,.04f);
                    else if(b==2){count=0;Cue(Motion.Sweep,-.085f);Arc(t-f*2.3f,0,4.9f,58);}
                    break;
                case Move.BurningSeam:
                    if(b==0)Cue(Motion.Lunge,.06f);
                    else {count=0;Cue(Motion.Hook,-.109f);Strip(t+s*4.6f-f*2.4f,t-s*4.6f+f*2.4f,.98f);}
                    break;
                case Move.Return:count=0;Cue(b==0?Motion.Cast:Motion.Drawback,b==0?.04f:-.11f);
                    if(b==0)Strip(p,p+f*10,.76f);else Disc(t,4.31f,1.29f);break;
                case Move.Cinders:
                    Cue(b==0?Motion.Left:b==1?Motion.Right:Motion.Thrust,b==2?.063f:-.038f);
                    if(b==2){count=0;Strip(p,p+f*9,1.11f);}break;
                }
                break;
            case 6: // Orren alternates hammer faces, then brings them together on the seam.
                switch(kind){
                case Move.HaftBash:Cut(Motion.Overarm,sign*13,39,.063f,.14f);break;
                case Move.Crush:Cut(Motion.Sink,0,58,-.128f,.19f);break;
                case Move.Reverse:Cut(Motion.Scoop,28,50,-.079f,.10f);break;
                case Move.Point:Jab(Motion.Ram,0,1.19f,.034f);break;
                case Move.Anvil:
                    if(b<2)Cut(b==0?Motion.Hammer:Motion.Hook,b==0?-14:35,b==0?39:60,b==0?.065f:-.121f,b==0?.115f:0);
                    else {count=0;Cue(Motion.Vault,-.066f);Disc(t,2.26f);Strip(p,p+f*9.32f,.63f);}break;
                case Move.AnvilDrop:
                    if(b==0)Jab(Motion.Hammer,0,1.11f,-.113f,.06f);
                    else {count=0;Cue(Motion.Lift,.07f);for(int k=-1;k<=1;k+=2)Strip(t+s*4.25f+f*2.1f*k,t-s*4.25f+f*2.1f*k,1.11f);}break;
                case Move.DoubleBrand:
                    if(b==0)Cut(Motion.Clasp,0,47,-.052f,.09f);
                    else {count=0;Cue(b==1?Motion.Stomp:Motion.Hammer,b==1?.06f:-.085f);
                        for(int k=-1;k<=1;k+=2)Disc(t+(b==1?f:s)*k*1.26f,1.65f);}
                    break;
                case Move.Drum:
                    count=0;Cue(b==0?Motion.Left:b==1?Motion.Right:Motion.Hammer,b==2?.057f:-.112f,b==2?.12f:0);
                    if(b<2)Strip(t-f*3,t+f*3+s*(b==0?1.46f:-1.46f),1.17f);
                    else {Disc(t,1.91f);Strip(t-s*5.4f,t+s*5.4f,.78f);}
                    break;
                case Move.FaultRun:
                    count=0;Cue(b==0?Motion.Hammer:b==1?Motion.Stomp:Motion.Lift,b==2?-.11f:.011f,b==2?.17f:0);
                    for(int k=-1;k<=1;k+=2)Disc(p+f*(2.1f+3.15f*b)+s*k*(1.94f-.64f*b),1.69f);
                    break;
                }
                break;
            case 7: // The crucible locks a corridor, vents to the sides and closes its doors.
                switch(kind){
                case Move.HaftBash:Cut(Motion.Ram,0,33,-.083f,.09f);break;
                case Move.Shears:
                    if(b==0)Cue(Motion.Scuttle,.053f);
                    else Cut(Motion.Clasp,0,63,-.131f,.16f);
                    break;
                case Move.Bulwark:
                    if(b==0)Cut(Motion.Fold,-sign*16,39,.047f);
                    else if(b==1)Cut(Motion.Swing,sign*49,74,-.105f);
                    else {count=0;Cue(Motion.Unfurl,-.12f);for(int k=-1;k<=1;k+=2)Arc(p,45*k,7.7f,26);}
                    break;
                case Move.Maw:Cut(Motion.Grasp,0,49,-.07f);break;
                case Move.AnvilDrop:
                    if(b==0)Cut(Motion.Stomp,0,61,.021f);
                    else {count=0;Cue(Motion.Flare,-.102f);Disc(p,7.33f,3.78f);Disc(p,1.64f);}
                    break;
                case Move.Pincer:Cue(Motion.Clasp,-.064f,.107f);break;
                case Move.Breach:count=0;Cue(Motion.Rush,-.124f);
                    Strip(p,p+f*6.58f,1.72f);break;
                case Move.Bell:count=0;Cue(Motion.Rise,-.115f);
                    for(int k=0;k<4;k++)Arc(p,k*90,7.51f,31,1.61f);break;
                case Move.Drum:
                    count=0;Cue(b==0?Motion.Fold:b==1?Motion.Lift:Motion.Stomp,b==2?.055f:-.094f);
                    if(b==0)Disc(p,3.33f);else if(b==1)Disc(p,6.41f,3.23f);
                    else for(int k=-1;k<=1;k++)Disc(p+Dir(f,k*59)*3.82f,1.8f);
                    break;
                case Move.BurningSeam:
                    count=0;Cue(b==0?Motion.Hammer:Motion.Fold,b==0?.05f:-.131f);
                    if(b==0)for(int k=-1;k<=1;k+=2)Strip(p+s*2.18f*k,p+f*10+s*2.18f*k,1.23f);
                    else Strip(p,p+f*10.53f,1.32f);break;
                case Move.Cinders:
                    count=0;Cue(b==2?Motion.Fold:Motion.Lift,b==2?.06f:-.055f);
                    if(b<2)Arc(p,(b*2-1)*62,7.42f,46,1.3f);else Disc(p,2.92f);
                    break;
                }
                break;
            case 8: // The train sweeps the aisle before the two sleeves catch its edges.
                switch(kind){
                case Move.Rake:Cut(Motion.Skim,-47,73,-.114f);break;
                case Move.Reverse:Cut(Motion.Sweep,54,76,.045f);break;
                case Move.WingClip:Cut(Motion.Unfurl,sign*35,62,.019f,.05f);break;
                case Move.SilkDraw:
                    if(b==0)Jab(Motion.Drawback,-.18f,.93f,.051f);
                    else Cut(Motion.Reap,sign*43,67,-.139f,.12f);
                    break;
                case Move.Veil:count=0;Cue(b==0?Motion.Unfurl:Motion.Clasp,b==0?-.096f:.042f);
                    if(b==0)for(int k=-1;k<=1;k+=2)Strip(p+s*3.13f*k,p+f*9-s*3.13f*k,.81f);
                    else Disc(t,2.06f);break;
                case Move.CrossWind:count=0;Cue(b==0?Motion.Skim:Motion.Sweep,b==0?.031f:-.133f);
                    if(b==0)Strip(p,p+f*10.55f,1.12f);
                    else for(int k=-1;k<=1;k+=2)Strip(t+s*4.21f+f*k*2.01f,t-s*4.21f-f*k*2.01f,.73f);break;
                case Move.ScissorRush:Cue(b==0?Motion.Wing:b==1?Motion.Hook:Motion.Reel,b==2?.045f:-.097f);break;
                case Move.BurningSeam:count=0;Cue(b==0?Motion.Cast:Motion.Skim,b==0?-.09f:.044f);
                    if(b==0)Strip(p,p+f*10+s*1.91f,1.18f);
                    else Strip(p,p+f*10-s*1.91f,1.31f);break;
                case Move.Snare:count=0;Cue(b==0?Motion.Preen:Motion.Fold,b==0?-.104f:.062f);
                    if(b==0)for(int k=0;k<4;k++)Arc(t,k*90+45,4.4f,33,1.13f);
                    else Disc(t,2.27f);break;
                case Move.Return:Cue(b==0?Motion.Pluck:Motion.Wing,b==0?.04f:-.133f);break;
                }
                break;
            case 9: // Ashmouth rears, lunges, then spits a trail that forks behind the target.
                switch(kind){
                case Move.JawSnap:Cut(Motion.Snap,0,39,.07f);break;
                case Move.BodyCheck:Cut(Motion.Pounce,0,47,-.096f);break;
                case Move.Maw:Cut(Motion.Reel,sign*17,49,-.042f,.08f);break;
                case Move.Crush:Cut(Motion.Dive,0,38,.048f,-.03f);break;
                case Move.Predator:
                    if(b==0)Jab(Motion.Lunge,0,1.17f,-.084f);
                    else if(b==1)Cut(Motion.Snap,sign*21,46,.055f);
                    else {count=0;Cue(Motion.Cry,-.089f);for(int k=-1;k<=1;k+=2)Arc(p,k*32,9.78f,21,1.92f);}
                    break;
                case Move.Harpoon:count=0;Cue(b==0?Motion.Snap:Motion.Cry,b==0?.029f:-.104f);
                    if(b==0)Strip(p,p+f*10.55f,1.25f);else {Disc(t,1.72f);for(int k=-1;k<=1;k+=2)Strip(t,t+f*3.73f+s*k*3.28f,.77f);}break;
                case Move.FaultRun:count=0;Cue(b==0?Motion.Rise:b==1?Motion.Fold:Motion.Cry,b==2?.053f:-.13f);
                    Disc(p+f*(9-b*3.34f),b==2?2.31f:1.92f);break;
                case Move.Kiln:count=0;Cue(b==0?Motion.Coil:Motion.Snap,b==0?-.111f:.041f);
                    if(b==0)Disc(p,6.76f,3.53f);else Arc(p,0,5.8f,65);break;
                case Move.BurningSeam:count=0;Cue(b==0?Motion.Rise:Motion.Snap,b==0?.017f:-.087f);
                    if(b==0)for(int k=0;k<4;k++)Disc(p+f*(2+2.51f*k),1.38f);
                    else for(int k=-1;k<=1;k+=2)Strip(p+f*2,p+f*10+s*k*4,.97f);break;
                }
                break;
            }
        }
        void VanishedSun(int id,int sign){
            Vector3 p=origin,f=forward,s=side,t=prey;
            int b=beat;
            switch(id){
            case 10: // Ophir fences with the front pair while the rear blades answer across the blind side.
                switch(kind){
                case Move.Rake:Cut(Motion.Reap,-51,72,-.137f);break;
                case Move.Reverse:Cut(Motion.Backhand,29,47,.064f);break;
                case Move.Point:Jab(Motion.Lunge,-.39f,.76f,-.108f);break;
                case Move.PendulumCut:
                    if(b==0)Jab(Motion.Brace,.36f,.82f,.051f);
                    else Cut(Motion.Swing,-sign*53,75,-.126f);
                    break;
                case Move.ShadowPin:
                    count=0;Cue(b==0?Motion.Hook:b==1?Motion.Backhand:Motion.Grasp,b==2?.065f:-.116f);
                    if(b<2)Strip(p+s*(b==0?1.68f:-1.68f),p+f*10+s*(b==0?-2.53f:2.53f),.92f);
                    else for(int k=-1;k<=1;k+=2)Arc(t+s*k*3.19f,-sign*k*90,4.46f,29);break;
                case Move.StormEye:
                    count=0;Cue(b==0?Motion.Spin:Motion.Fold,b==0?-.11f:.062f);
                    if(b==0)Disc(p,7.13f,2.66f);
                    else for(int k=0;k<4;k++)Arc(p,k*90,6.51f,26);break;
                case Move.Sundial:
                    count=0;Cue(b==2?Motion.Spin:Motion.Swing,b==0?-.132f:.061f);
                    for(int k=-1;k<=1;k+=2)Arc(p,sign*((b-1)*35+90*k),7.49f,42,1.77f);
                    break;
                case Move.Snare:count=0;Cue(b==0?Motion.Grasp:Motion.Reap,b==0?.05f:-.123f);
                    if(b==0)Disc(t,1.97f);else for(int k=-1;k<=1;k+=2)Strip(t+s*2*k-f*4,t+s*2*k+f*4,.93f);
                    break;
                }
                break;
            case 11: // Pale Comet pounces along one axis and fans its tail across the retreat.
                switch(kind){
                case Move.JawSnap:Cut(Motion.Lunge,sign*16,39,-.098f);break;
                case Move.WingClip:Cut(Motion.Skim,-sign*41,64,-.061f);break;
                case Move.Point:Jab(Motion.Pounce,0,.95f,.024f);break;
                case Move.Crush:Cut(Motion.Vault,0,47,-.082f);break;
                case Move.TwinReef:count=0;Cue(b==0?Motion.Dive:Motion.Wing,b==0?.041f:-.11f);
                    if(b==0)Strip(p,p+f*10.3f,1.12f);else for(int k=-1;k<=1;k+=2)Arc(p,k*39,9.2f,22,1.52f);break;
                case Move.ScissorRush:
                    count=0;Cue(b==0?Motion.Roll:b==1?Motion.Skim:Motion.Pounce,b==2?.055f:-.133f);
                    if(b<2)Strip(p+s*(b==0?-2.54f:2.54f),p+f*10+s*(b==0?2.86f:-2.86f),1.11f);
                    else Disc(t,2.35f);break;
                case Move.Icefall:count=0;Cue(b==0?Motion.Preen:b==1?Motion.Snap:Motion.Dive,b==2?.042f:-.069f);
                    if(b<2)Disc(t+f*(b==0?.83f:-.83f),1.72f);
                    else for(int j=-2;j<=2;j++)Disc(t+s*2*j+f*(.59f*j*j),1.31f);break;
                case Move.Return:
                    count=0;Cue(b==0?Motion.Pounce:Motion.Skim,b==0?.035f:-.11f);
                    if(b==0)Strip(p,p+f*9,.97f);
                    else {Strip(p+f*9,p,.66f);Disc(p+f*5.5f,2.27f,1.14f);}
                    break;
                case Move.Breach:count=0;Cue(Motion.Pounce,.011f);Strip(p,p+f*6.42f,1.08f);Disc(p+f*6.42f,1.65f);break;
                case Move.Ripples:count=0;Cue(b==0?Motion.Shiver:b==1?Motion.Cry:Motion.Lift,b==2?.046f:-.127f);
                    Arc(p,0,4.58f+2.43f*b,76,1.29f+2.43f*b);break;
                case Move.FaultRun:count=0;Cue(b==2?Motion.Snap:Motion.Wing,b==2?.04f:-.093f);
                    Disc(p+f*(2.52f+b*3.08f)+s*(b==1?1:-1),1.72f);break;
                }
                break;
            case 12: // Crown jabs from guard. A shoulder rush and a planted overhead hit have different tells.
                switch(kind){
                case Move.HaftBash:Jab(Motion.Thrust,.08f,.73f,.05f,-.02f);break;
                case Move.BodyCheck:Cut(Motion.Ram,sign*19,41,-.128f,.09f);break;
                case Move.Crush:Cut(Motion.Vault,0,44,-.073f,.08f);break;
                case Move.Sentinel:
                    if(b==0)Cut(Motion.Sweep,sign*32,62,-.113f);
                    else Cue(Motion.Rush,.068f);
                    break;
                case Move.Bulwark:
                    if(b==0)Jab(Motion.Brace,.31f,.87f,-.079f);
                    else if(b==1)Cut(Motion.Backhand,-sign*40,67,.029f);
                    else {count=0;Cue(Motion.Hammer,.076f,.13f);Strip(p,p+f*10.39f,1.05f);Disc(p+f*5.22f,1.91f);}
                    break;
                case Move.AnvilDrop:
                    if(b==0)Cut(Motion.Pound,sign*18,37,.065f);
                    else {count=0;Cue(Motion.Unfurl,-.114f);for(int k=-1;k<=1;k++)Arc(p,k*62,8,18,1.72f);}
                    break;
                case Move.Breach:count=0;Cue(Motion.Rush,-.05f);
                    Arc(p,0,6.29f,31);Disc(p+f*6.29f,1.41f);break;
                }
                break;
            case 13: // Each orbit answers a separate cast. Inner sweeps use the nearest satellite.
                switch(kind){
                case Move.SilkDraw:
                    if(b==0)Cut(Motion.Reel,-sign*27,48,.075f);
                    else Cut(Motion.Swing,sign*35,62,-.132f);
                    break;
                case Move.Point:Jab(Motion.Cast,0,.71f,.031f);break;
                case Move.NeedleStep:
                    if(b==0)Jab(Motion.Pluck,.17f,.71f,-.089f);
                    else Cut(Motion.Scoop,-sign*29,54,.03f);
                    break;
                case Move.ShadowPin:
                    count=0;Cue(b==1?Motion.Cast:Motion.Coil,b==1?.06f:-.076f);
                    Strip(p,p+f*10.4f,.71f);Disc(t+Dir(f,b*120)*2.23f,1.69f);break;
                case Move.Snare:
                    count=0;Cue(b==0?Motion.Shiver:Motion.Sink,b==0?.061f:-.122f);
                    for(int k=0;k<3;k++)Disc(t+Dir(f,k*120+60*b)*(b==0?2.73f:1.21f),1.55f);
                    break;
                case Move.Sundial:
                    count=0;Cue(b==2?Motion.Unfurl:Motion.Spiral,b==2?.041f:-.109f);
                    for(int k=0;k<3;k++)Arc(p,sign*(120*k+39*b),8.6f,25,1.35f);break;
                case Move.Return:count=0;Cue(b==0?Motion.Cast:Motion.Pluck,b==0?.03f:-.14f);
                    for(int j=-1;j<=1;j++)Strip(p+f*9+s*j*(b==0?3.86f:.43f),p+s*j*(b==0?.43f:3.86f),.66f);
                    break;
                case Move.ScissorRush:
                    count=0;Cue(b==2?Motion.Unfurl:Motion.Sweep,b==1?.03f:-.086f);
                    for(int k=0;k<3;k++)Strip(t+Dir(f,k*120+b*32)*3.9f,t+Dir(f,(k+1)*120+b*32)*3.9f,.81f);
                    break;
                case Move.GallowsTurn:
                    count=0;Cue(b==2?Motion.Flare:Motion.Spin,b==2?.067f:-.102f);
                    for(int k=0;k<3;k++)Arc(p,sign*(k*120+32*b),7.32f,38,1.99f);break;
                }
                break;
            case 14: // Sun opens three pairs of arms in sequence. Solar arcs turn between passes.
                switch(kind){
                case Move.PendulumCut:Cut(b==0?Motion.Swing:Motion.Lift,sign*(b==0?-39:21),b==0?59:51,b==0?-.118f:.035f);break;
                case Move.HookCut:Cut(b==0?Motion.Sweep:Motion.Clasp,sign*(b==0?41:-16),b==0?67:49,b==0?-.073f:.068f);break;
                case Move.Crown:
                    count=0;Cue(Motion.Unfurl,-.142f);
                    for(int j=0;j<6;j++)Arc(p,j*60+30,6.91f,19,1.23f);
                    break;
                case Move.Bell:
                    count=0;Cue(Motion.Flare,-.094f);
                    for(int j=0;j<6;j++)Arc(p,j*60+12,7.41f,17,2.6f);break;
                case Move.Eye:
                    count=0;Cue(Motion.Fold,.07f);Disc(p,2.51f);Disc(p,7.3f,4.66f);break;
                case Move.Sundial:
                    count=0;Cue(b==2?Motion.Unfurl:Motion.Spiral,b==0?-.117f:.027f);
                    for(int j=0;j<6;j++)Arc(p,sign*(60*j+20*b),8.83f,13,1.71f);break;
                case Move.BurningSeam:
                    count=0;Cue(b==0?Motion.Sink:Motion.Flare,b==0?.063f:-.116f);
                    for(int j=-1;j<=1;j++)Strip(p,p+Dir(f,j*36+b*18)*10.45f,.82f);break;
                case Move.HollowPeal:
                    count=0;Cue(b==0?Motion.Fold:b==1?Motion.Flare:Motion.Unfurl,b==1?.055f:-.142f);
                    if(b==0)Disc(p,2.63f);
                    else if(b==1)Disc(p,6.7f,2.62f);
                    else for(int j=0;j<6;j++)Arc(p,j*60,8.42f,17,1.2f);break;
                case Move.DoubleBrand:
                    if(b==0)Cut(Motion.Hook,sign*48,71,-.118f);
                    else {count=0;Cue(b==1?Motion.Spin:Motion.Cry,b==1?-.06f:.076f);
                        for(int j=0;j<3;j++)Arc(t,j*120+(b==1?0:60),4.72f,31);}
                    break;
                }
                break;
            case 30: // Veil gathers both palms into the mark and releases the outer halo on the return.
                switch(kind){
                case Move.Mourner:Cue(b==0?Motion.Fold:Motion.Unfurl,b==0?.079f:-.143f,b==0?.08f:-.08f);break;
                case Move.SilkDraw:
                    if(b==0)Cut(Motion.Reap,sign*38,62,-.113f);
                    else Jab(Motion.Pluck,-.39f,.8f,.058f);break;
                case Move.WingClip:Cut(Motion.Drawback,-sign*43,63,.06f);break;
                case Move.ShadowPin:
                    Cue(b==2?Motion.Lift:b==0?Motion.Drawback:Motion.Pluck,b==0?.066f:-.113f);
                    if(b==1){count=0;Strip(t-s*4.44f-f*1.62f,t+s*4.44f+f*1.62f,.94f);}
                    break;
                case Move.Icefall:
                    count=0;Cue(b==0?Motion.Preen:b==1?Motion.Lift:Motion.Fold,b==2?.057f:-.082f);
                    if(b==2)Disc(t,4.52f,1.63f);else for(int j=-1;j<=1;j+=2)Disc(t+(b==0?s:f)*j*1.13f,1.59f);break;
                case Move.ScissorRush:
                    count=0;Cue(b==0?Motion.Reap:b==1?Motion.Backhand:Motion.Unfurl,b==2?-.14f:.049f);
                    if(b<2)Arc(t-f*2.84f,sign*(b==0?-29:29),5.98f,48);
                    else Disc(t,4.78f,1.65f);break;
                case Move.StormEye:
                    count=0;Cue(b==0?Motion.Grasp:Motion.Cry,b==0?.031f:-.104f);
                    if(b==0)Disc(t,1.88f);else for(int k=-1;k<=1;k+=2)Arc(t,k*90,5.16f,66,1.63f);break;
                }
                break;
            }
        }
    }
}
