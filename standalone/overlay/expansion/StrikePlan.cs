using System;
using UnityEngine;
namespace Ire
{
    // Dimensions are floor distances, in the same space as the two actors.
    // Positive inner radius makes a safe eye. Bearings are measured from
    // the locked line of sight. A lane is measured from its near edge.
    public struct StrikeZone
    {
        public Vector3 center, axis;
        public float radius, inner, halfAngle, width;
        public bool Lane { get {return width>0;} }
        public Vector3 Right {get{return new Vector3(axis.z,0,-axis.x);}}
        public bool Contains(Vector3 feet)
        {
            Vector3 d=feet-center;
            if(Mathf.Abs(d.y)>1.65f)return false;
            float ahead=Vector3.Dot(d,axis),side=Vector3.Dot(d,Right);
            const float grace=.065f;
            if(Lane)return ahead>=grace && ahead<=radius-grace && Mathf.Abs(side)<=width-grace;
            float r=Mathf.Sqrt(ahead*ahead+side*side);
            if(r>radius-grace || (inner>0 && r<inner+grace))return false;
            if(halfAngle>=180)return true;
            float a=halfAngle*Mathf.Deg2Rad;
            return r>grace && ahead>r*Mathf.Cos(a)+grace*Mathf.Sin(a);
        }
        public Vector3 Point(float across,float outwards)
        {
            if(Lane)return center+axis*(radius*outwards)+Right*(width*(across*2-1));
            float a=(across*2-1)*halfAngle*Mathf.Deg2Rad;
            return center+(axis*Mathf.Cos(a)+Right*Mathf.Sin(a))*Mathf.Lerp(inner,radius,outwards);
        }
    }

    // Charge elapsed seconds, not frames. Sample at the end of the exact
    // windup and deliver at most once, even if a frame crosses it.
    // A camera cut resets uninterrupted exposure to the attacking body.
    public struct BeatClock
    {
        public enum Event { Waiting, Land, Cancel, Recovery }
        double elapsed,exposed;
        int frames;
        bool closed;
        public int Frames {get{return frames;}}
        public float Time {get{return (float)elapsed;}}
        public float SampleTime {get;private set;}
        public Event Advance(float dt,float warning,bool visible){
            SampleTime=0;
            if(dt<=0)return closed?Event.Recovery:Event.Waiting;
            if(closed){elapsed+=dt;return Event.Recovery;}
            SampleTime=(float)Math.Min(warning-elapsed,dt);
            elapsed+=dt;
            if(visible){exposed+=SampleTime;frames++;}
            else {exposed=0;frames=0;}
            if(elapsed+.000001<warning)return Event.Waiting;
            elapsed=warning;
            closed=true;
            return frames>=4 && exposed>=.24-.000001?Event.Land:Event.Cancel;
        }
    }

    // Animation and damage advance on one clock. A sequence
    // can lock on at its first beat, or take a new snapshot per beat.
    public sealed partial class StrikePlan
    {
        public enum Move { Rake, Reverse, Point, Crush, Drum, Snare, Bell, Return, Eye, Wake, Undertow,
            Pincer, Breach, Ripples, Lantern, UndertowFan, Forge, Sparks, Anvil, Kiln, Sluice, Veil,
            Vow, Maw, Cinders, Crown, Sundial, Icefall, Trail, Sentinel, Mourner, Orrery, Trine,
            Eclipse, Dawn, Salt, Cradle, Meridian, Hunt, Clutch, Watchpoint,
            PearlDive, NeedleReef, Ballast, DeepKnell, Keelhaul, DryDock, FoamCut,
            Riptide, Clapper, GraveChoir, Scorch, Pyre, Rivets, DropForge,
            Purge, Smelt, Thorns, Shroud, Gnash, SlagTrail, Deafen,
            Blindside, IceRun, TailStar, Bastion, GlassChoir, Apogee, Transit,
            Dusk, Zenith, Brine, Whiteout, Hearthfire, BlackCoal, Pendulum,
            LastHour, LowHunt, Mudwake, Scissors, Seam, Landslip, Rockfall,
            Tallow, Backdraft, BriarWall, Tangle, HeelTurn, Thicket, Gallows,
            BlackFlag, Gavel, Sentence, Hem, ScarletGrief, Pilfer, Dirge,
            MoonBite, LongNight, Trailhead, FinalHunt, Edict, WinterVigil,
            ShipLights, SeaGlass, LanternChain, Undercurrent, Smother, Bilge, Capsize,
            LeadLine, WaterHammer, Sinker, SluiceGate, BlackClaw, SnappingPier, Flotsam,
            DrydockCrack, Slipstream, Mirage, BrokenWing, StillWater, SeamRip, BronzeTongue,
            Porcelain, Submerge, SilentProcession, Undertone, IronMark, CinderCut, Torchlight,
            BrandChain, Bowstring, DrawIron, ForgeTongs, RivetRain, ColdIron, Nail,
            BoilOver, Grinder, MoltenRun, CoalBed, SlagFountain, RedAisle, WidowsKiss,
            Train, Unwedding, LastDance, Tongue, BiteDown, SmokeTongue, HotWind,
            CoalSpit, Knell, BlackScepter, Edgeless, FalseKing, KingsBrand, ColdFront,
            Contrail, BlueFire, Inversion, BlueShard, Crenel, Usurper, KingsBench,
            BlackOath, Parallax, Telescope, RedShift, BlackDwarf, PoleStar, FalseDawn,
            HorizonFire, Corona, NoTomorrow, BlackSun, Brackish, Dredge, WhiteWake,
            BoneBeach, BrinePool, TwinKilns, CoalCradle, Firebreak, EmberRain, CinderSpout,
            SunClock, ShortShadow, Penumbral, SolarCage, TimeKnife, BogSnap, MarshRun,
            FeedingTrail, Drown, Bile, Scabbard, Fencer, DoubleGuard, DeadHand,
            BloodLine, Shear, FaultLine, TimberFall, Burial, Gravel, Wick,
            LampSmoke, CandleEnds, Extinguish, LastLight, Barbs, NeedleRain, BindingVine,
            Hedge, Burr, BoarRush, Horn, SwineRoot, Spines, Prickles,
            Lash, Noose, Seizure, Headsman, CourtOrder, SoundBlock, CrossExam,
            TrialByFire, Decree, SilkStep, RedRose, Burden, RedRibbons, Rosebud,
            Resonance, StolenChime, FalseNote, SecretKnell, Clang, NightLunge, Moonrise,
            LostTrail, Devour, FrostJaw, WolfTrap, Fletching, DragNet, Unseen,
            Pierce, SnowBlind, BlueVow, WhiteThrone, LastVigil,
            HookCut, HaftBash, BellClap, BodyCheck, Shears, WingClip, PendulumCut, SilkDraw, JawSnap, RibBreaker, SickleStep, NeedleStep, TwinReef, FaultRun, Harpoon, CrossWind, BurningSeam, ShadowPin, RingingWake, TidalTurn, AnvilDrop, Bulwark, HollowPeal, DoubleBrand, Predator, DragBack, ScissorRush, StormEye, Riposte, SplitSky, GallowsTurn, Aftershock, StarWheel, CoronalBreak,
            // Two techniques for each rig. The paired warden uses rig 30.
            LanternFord, UndertowNet,
            KeelKnock, SoundingDepth,
            HingedGate, BrokenJetty,
            WakeMirror, Estuary,
            TollingPool, Soundless,
            FireWriting, Cautery,
            CopperPosts, Ninefold,
            FurnaceMouth, PouringIron,
            WeddingMarch, Unpicked,
            SmokeStack, AshBreath,
            BlindArc, BlindSpot,
            MeteorWake, TwinTails,
            ShieldCourt, Censure,
            NorthStar, GrandOrbit,
            Daybreak, SixSuns,
            BrineComb, SaltPan,
            Kindling, KilnRoad,
            NoonCrossing, VanishingHour,
            MireTrap, ReedJaw,
            FeintCut, LastEscort,
            LooseStone, Sunder,
            VigilFlame, Relight,
            ThornBed, Brambles,
            TuskHook, RootRun,
            Manacle, Scaffold,
            Plea, Retrial,
            RibbonDance, Unravel,
            ChimeTheft, Discord,
            BrokenMoon, PackHunt,
            BarbedShot, QuarryTrail,
            WinterCourt, RimeLoom }
        public enum Motion { Left, Right, Snap, Pound, Rise, Coil, Rush, Cry, Fold, Spin,
            Vault, Dive, Grasp, Reap, Roll, Wing, Stomp, Flare, Lunge, Spiral, Reel,
            Cast, Skim, Shiver, Pluck, Scoop, Sink, Lift,
            Brace, Hammer, Drawback, Clasp, Scuttle, Swing, Unfurl,
            Sweep, Pounce, Preen, Hook, Backhand, Ram, Thrust, Overarm }
        // The ordinary moves are mixed with the bespoke strings below.
        // Each monster has a different ordered repertoire.
        static readonly Move[][] books={
            new[]{Move.Lantern,Move.Rake,Move.Reverse,Move.Wake,Move.Return,Move.Snare,Move.Undertow,Move.Trine},
            new[]{Move.Drum,Move.Crush,Move.Bell,Move.Point,Move.Ripples,Move.Reverse,Move.Anvil,Move.Eye},
            new[]{Move.Pincer,Move.Breach,Move.Rake,Move.Crush,Move.Reverse,Move.Sluice,Move.Vow,Move.Maw},
            new[]{Move.Undertow,Move.Wake,Move.UndertowFan,Move.Return,Move.Snare,Move.Reverse,Move.Trail,Move.Bell},
            new[]{Move.Bell,Move.Eye,Move.Ripples,Move.Lantern,Move.Drum,Move.Clutch,Move.Meridian,Move.Cradle},
            new[]{Move.Forge,Move.Point,Move.Rake,Move.Return,Move.Cinders,Move.Reverse,Move.Sparks,Move.Vow},
            new[]{Move.Anvil,Move.Crush,Move.Reverse,Move.Sparks,Move.Drum,Move.Point,Move.Sluice,Move.Kiln},
            new[]{Move.Kiln,Move.Pincer,Move.Breach,Move.Drum,Move.Bell,Move.Cinders,Move.Maw,Move.Forge},
            new[]{Move.Veil,Move.Rake,Move.Reverse,Move.Vow,Move.Snare,Move.Return,Move.Sparks,Move.Cradle},
            new[]{Move.Maw,Move.Cinders,Move.Hunt,Move.Sluice,Move.Kiln,Move.Crush,Move.UndertowFan,Move.Sparks},
            new[]{Move.Crown,Move.Rake,Move.Reverse,Move.Sundial,Move.Point,Move.Snare,Move.Trine,Move.Eye},
            new[]{Move.Trail,Move.Icefall,Move.Point,Move.Return,Move.Breach,Move.Ripples,Move.UndertowFan,Move.Crush},
            new[]{Move.Sentinel,Move.Mourner,Move.Breach,Move.Icefall,Move.Crush,Move.Veil,Move.Sundial,Move.Trine},
            new[]{Move.Trine,Move.Orrery,Move.Point,Move.Snare,Move.Sundial,Move.Return,Move.Crown,Move.Meridian},
            new[]{Move.Eclipse,Move.Dawn,Move.Bell,Move.Eye,Move.Sundial,Move.Crown,Move.Ripples,Move.Meridian},
            new[]{Move.Salt,Move.Hunt,Move.Maw,Move.Wake,Move.Sluice,Move.Return,Move.Pincer,Move.Lantern},
            new[]{Move.Cradle,Move.Forge,Move.Veil,Move.Sparks,Move.Drum,Move.Vow,Move.Anvil,Move.Cinders},
            new[]{Move.Meridian,Move.Bell,Move.Sundial,Move.Eye,Move.Point,Move.Orrery,Move.Eclipse,Move.Trine},
            // Contracts use their own eight-move repertoires. A phase starts
            // with the newly unlocked move, even on an interrupted sequence.
            new[]{Move.Hunt,Move.Maw,Move.Wake,Move.Rake,Move.Salt,Move.Snare,Move.Pincer,Move.Ripples},
            new[]{Move.Reverse,Move.Vow,Move.Rake,Move.Point,Move.Pincer,Move.Veil,Move.Return,Move.Cradle},
            new[]{Move.Crush,Move.Breach,Move.Drum,Move.Rake,Move.Anvil,Move.Ripples,Move.Kiln,Move.Sluice},
            new[]{Move.Clutch,Move.Cinders,Move.Forge,Move.Sparks,Move.Lantern,Move.Eye,Move.Dawn,Move.Cradle},
            new[]{Move.Snare,Move.Trine,Move.Pincer,Move.Point,Move.Crown,Move.Veil,Move.Ripples,Move.UndertowFan},
            new[]{Move.Maw,Move.Hunt,Move.Snare,Move.Reverse,Move.Wake,Move.Breach,Move.Return,Move.Undertow},
            new[]{Move.Point,Move.Reverse,Move.Breach,Move.Eye,Move.Rake,Move.Sundial,Move.Trail,Move.Crown},
            new[]{Move.Anvil,Move.Rake,Move.Crush,Move.Drum,Move.Sparks,Move.Kiln,Move.Bell,Move.Sluice},
            new[]{Move.Veil,Move.Vow,Move.Clutch,Move.Reverse,Move.Cradle,Move.Cinders,Move.Lantern,Move.Forge},
            new[]{Move.Bell,Move.Wake,Move.Ripples,Move.Clutch,Move.Undertow,Move.Salt,Move.Trine,Move.Orrery},
            new[]{Move.Trail,Move.Hunt,Move.Maw,Move.Return,Move.Icefall,Move.Dawn,Move.Eclipse,Move.Meridian},
            new[]{Move.Point,Move.Trail,Move.Rake,Move.Reverse,Move.Hunt,Move.Breach,Move.Sundial,Move.Return}
        };
        static readonly Move[,] variations={
            {Move.ShipLights, Move.SeaGlass, Move.LanternChain, Move.Undercurrent}, // Neris
            {Move.Bilge, Move.Capsize, Move.LeadLine, Move.WaterHammer}, // Torv
            {Move.SluiceGate, Move.BlackClaw, Move.SnappingPier, Move.Flotsam}, // Breakwater
            {Move.Slipstream, Move.Mirage, Move.BrokenWing, Move.StillWater}, // Vey
            {Move.BronzeTongue, Move.Porcelain, Move.Submerge, Move.SilentProcession}, // Drowned Bell
            {Move.IronMark, Move.CinderCut, Move.Torchlight, Move.BrandChain}, // Serit
            {Move.DrawIron, Move.ForgeTongs, Move.RivetRain, Move.ColdIron}, // Orren
            {Move.BoilOver, Move.Grinder, Move.MoltenRun, Move.CoalBed}, // Last Crucible
            {Move.RedAisle, Move.WidowsKiss, Move.Train, Move.Unwedding}, // Cinder Bride
            {Move.Tongue, Move.BiteDown, Move.SmokeTongue, Move.HotWind}, // Ashmouth
            {Move.Knell, Move.BlackScepter, Move.Edgeless, Move.FalseKing}, // Ophir
            {Move.ColdFront, Move.Contrail, Move.BlueFire, Move.Inversion}, // Pale Comet
            {Move.Crenel, Move.Usurper, Move.KingsBench, Move.BlackOath}, // Crown
            {Move.Parallax, Move.Telescope, Move.RedShift, Move.BlackDwarf}, // Astronomer
            {Move.FalseDawn, Move.HorizonFire, Move.Corona, Move.NoTomorrow}, // Unsetting Sun
            {Move.Brackish, Move.Dredge, Move.WhiteWake, Move.BoneBeach}, // Salt Collector
            {Move.TwinKilns, Move.CoalCradle, Move.Firebreak, Move.EmberRain}, // Mother of Coals
            {Move.SunClock, Move.ShortShadow, Move.Penumbral, Move.SolarCage}, // Keeper of Noon
            {Move.BogSnap, Move.MarshRun, Move.FeedingTrail, Move.Drown}, // Mirefang
            {Move.Scabbard, Move.Fencer, Move.DoubleGuard, Move.DeadHand}, // Escort
            {Move.Shear, Move.FaultLine, Move.TimberFall, Move.Burial}, // Quarryman
            {Move.Wick, Move.LampSmoke, Move.CandleEnds, Move.Extinguish}, // Candlekeeper
            {Move.Barbs, Move.NeedleRain, Move.BindingVine, Move.Hedge}, // Thorn Reader
            {Move.BoarRush, Move.Horn, Move.SwineRoot, Move.Spines}, // Briar
            {Move.Lash, Move.Noose, Move.Seizure, Move.Headsman}, // Sable Watch
            {Move.CourtOrder, Move.SoundBlock, Move.CrossExam, Move.TrialByFire}, // Bronze Judge
            {Move.SilkStep, Move.RedRose, Move.Burden, Move.RedRibbons}, // Red Veil
            {Move.Resonance, Move.StolenChime, Move.FalseNote, Move.SecretKnell}, // Bell Thief
            {Move.NightLunge, Move.Moonrise, Move.LostTrail, Move.Devour}, // Morrow
            {Move.WolfTrap, Move.Fletching, Move.DragNet, Move.Unseen}, // First Hunter
            {Move.SnowBlind, Move.BlueVow, Move.WhiteThrone, Move.LastVigil}, // Veil warden
        };
        static readonly Move[] counters={
            Move.Smother, Move.Sinker, Move.DrydockCrack, Move.SeamRip, Move.Undertone, Move.Bowstring, Move.Nail,
            Move.SlagFountain, Move.LastDance, Move.CoalSpit, Move.KingsBrand, Move.BlueShard, Move.Watchpoint, Move.PoleStar,
            Move.BlackSun, Move.BrinePool, Move.CinderSpout, Move.TimeKnife, Move.Bile, Move.BloodLine, Move.Gravel,
            Move.LastLight, Move.Burr, Move.Prickles, Move.Watchpoint, Move.Decree, Move.Rosebud, Move.Clang,
            Move.FrostJaw, Move.Pierce
        };
        // Keep the complete deck accessible to the eleven two-phase actors.
        public static int FinalStage(int id){
            return id==0||id==1||id==2||id==5||(id>=18&&id<=24)?1:2;
        }
        static int OriginalCount(int id,int stage){
            if(id==12)return stage==0?10:stage==1?14:20;
            return stage==0?8:stage>=FinalStage(id)?14:11;
        }
        // Ordered for control at close, mid and long range. The two wardens
        // never borrow from each other's hand, even on an interrupted turn.
        static readonly Move[,] patterns={
            {Move.HookCut,Move.NeedleStep,Move.TwinReef,Move.TidalTurn,Move.SilkDraw,Move.StormEye,Move.Aftershock,Move.CrossWind},
            {Move.HaftBash,Move.BellClap,Move.FaultRun,Move.AnvilDrop,Move.DragBack,Move.CrossWind,Move.SplitSky,Move.GallowsTurn},
            {Move.BodyCheck,Move.Shears,Move.Harpoon,Move.Bulwark,Move.RibBreaker,Move.TwinReef,Move.Aftershock,Move.SplitSky},
            {Move.WingClip,Move.NeedleStep,Move.CrossWind,Move.SilkDraw,Move.TidalTurn,Move.StormEye,Move.ScissorRush,Move.Aftershock},
            {Move.BellClap,Move.PendulumCut,Move.RingingWake,Move.HollowPeal,Move.SickleStep,Move.SplitSky,Move.DragBack,Move.CrossWind},
            {Move.NeedleStep,Move.HookCut,Move.BurningSeam,Move.DoubleBrand,Move.CrossWind,Move.Riposte,Move.Aftershock,Move.GallowsTurn},
            {Move.HaftBash,Move.RibBreaker,Move.FaultRun,Move.AnvilDrop,Move.DoubleBrand,Move.Bulwark,Move.HollowPeal,Move.SplitSky},
            {Move.Shears,Move.HaftBash,Move.BurningSeam,Move.Bulwark,Move.AnvilDrop,Move.Aftershock,Move.FaultRun,Move.SplitSky},
            {Move.SilkDraw,Move.WingClip,Move.CrossWind,Move.ScissorRush,Move.BurningSeam,Move.DoubleBrand,Move.GallowsTurn,Move.Riposte},
            {Move.JawSnap,Move.BodyCheck,Move.Harpoon,Move.Predator,Move.FaultRun,Move.BurningSeam,Move.DragBack,Move.StormEye},
            {Move.SickleStep,Move.PendulumCut,Move.ShadowPin,Move.GallowsTurn,Move.StormEye,Move.DragBack,Move.Riposte,Move.SplitSky},
            {Move.JawSnap,Move.WingClip,Move.TwinReef,Move.Predator,Move.ScissorRush,Move.FaultRun,Move.CrossWind,Move.Aftershock},
            {Move.HaftBash,Move.BodyCheck,Move.Harpoon,Move.Bulwark,Move.AnvilDrop,Move.RibBreaker,Move.SplitSky,Move.FaultRun},
            {Move.SilkDraw,Move.NeedleStep,Move.ShadowPin,Move.StormEye,Move.GallowsTurn,Move.ScissorRush,Move.TwinReef,Move.StarWheel},
            {Move.PendulumCut,Move.HookCut,Move.BurningSeam,Move.HollowPeal,Move.DoubleBrand,Move.Riposte,Move.StarWheel,Move.CoronalBreak},
            {Move.BodyCheck,Move.JawSnap,Move.TwinReef,Move.Predator,Move.TidalTurn,Move.DragBack,Move.Harpoon,Move.Bulwark},
            {Move.WingClip,Move.SilkDraw,Move.BurningSeam,Move.ScissorRush,Move.DoubleBrand,Move.CrossWind,Move.HollowPeal,Move.Aftershock},
            {Move.PendulumCut,Move.BellClap,Move.ShadowPin,Move.StormEye,Move.GallowsTurn,Move.RingingWake,Move.StarWheel,Move.CoronalBreak},
            {Move.JawSnap,Move.HookCut,Move.Harpoon,Move.Predator,Move.DragBack,Move.TidalTurn,Move.StormEye,Move.Aftershock},
            {Move.NeedleStep,Move.SickleStep,Move.CrossWind,Move.Riposte,Move.ScissorRush,Move.GallowsTurn,Move.TwinReef,Move.StarWheel},
            {Move.HaftBash,Move.BodyCheck,Move.FaultRun,Move.AnvilDrop,Move.RibBreaker,Move.Bulwark,Move.SplitSky,Move.Aftershock},
            {Move.WingClip,Move.PendulumCut,Move.BurningSeam,Move.HollowPeal,Move.TidalTurn,Move.DoubleBrand,Move.GallowsTurn,Move.StarWheel},
            {Move.SilkDraw,Move.Shears,Move.ShadowPin,Move.ScissorRush,Move.StormEye,Move.TwinReef,Move.CrossWind,Move.DragBack},
            {Move.BodyCheck,Move.RibBreaker,Move.FaultRun,Move.Predator,Move.Bulwark,Move.Harpoon,Move.SplitSky,Move.Aftershock},
            {Move.HookCut,Move.NeedleStep,Move.Harpoon,Move.DragBack,Move.Riposte,Move.CrossWind,Move.ShadowPin,Move.GallowsTurn},
            {Move.RibBreaker,Move.HaftBash,Move.RingingWake,Move.AnvilDrop,Move.Bulwark,Move.HollowPeal,Move.FaultRun,Move.Aftershock},
            {Move.SilkDraw,Move.HookCut,Move.BurningSeam,Move.DoubleBrand,Move.ScissorRush,Move.CrossWind,Move.Riposte,Move.StarWheel},
            {Move.BellClap,Move.WingClip,Move.RingingWake,Move.TidalTurn,Move.HollowPeal,Move.Predator,Move.GallowsTurn,Move.TwinReef},
            {Move.JawSnap,Move.SickleStep,Move.ShadowPin,Move.Predator,Move.DragBack,Move.CrossWind,Move.TwinReef,Move.Riposte},
            {Move.NeedleStep,Move.BodyCheck,Move.Harpoon,Move.ScissorRush,Move.DragBack,Move.ShadowPin,Move.Riposte,Move.StarWheel},
            {Move.SilkDraw,Move.WingClip,Move.ShadowPin,Move.ScissorRush,Move.StormEye,Move.SickleStep,Move.TwinReef,Move.StarWheel}
        };
        public static Move PursuitMove(int id,bool veil,int turn){
            int form=id==12&&veil?30:id;
            // Each hunter cycles through four different reach patterns.
            // Always keep the two wardens' repertoires separate.
            int step=(id==12?turn/2:turn)%4;
            Move home=patterns[form,2];
            if(step==0)return home;
            if(form==12)return step==1?Move.SplitSky:step==2?Move.FaultRun:Move.RingingWake;
            if(form==30)return step==1?Move.TwinReef:step==2?Move.CrossWind:Move.StormEye;
            switch(home){
                case Move.CrossWind:case Move.TwinReef:
                    return step==1?Move.StormEye:step==2?Move.Harpoon:home==Move.TwinReef?Move.CrossWind:Move.TwinReef;
                case Move.FaultRun:case Move.RingingWake:
                    return step==1?Move.SplitSky:step==2?Move.BurningSeam:home==Move.FaultRun?Move.RingingWake:Move.FaultRun;
                case Move.BurningSeam:return step==1?Move.CrossWind:step==2?Move.StarWheel:Move.Harpoon;
                case Move.ShadowPin:return step==1?Move.StormEye:step==2?Move.RingingWake:Move.TwinReef;
                default:return step==1?Move.FaultRun:step==2?Move.TwinReef:Move.ShadowPin;
            }
        }
        public static int Difficulty(int design,int actor){
            // Map each of the 15 grades independently. The top world fights
            // get the same movement budget as the deepest Rift.
            if(design>=15 && design<=17)return Mathf.Clamp((actor-181101)%20,0,14);
            // The First Hunter now uses the last tested movement tier. Going
            // beyond 14 would overrun the eight pattern choices in phase three.
            if(design==29)return 14;
            if(design>=18)return design-18;
            return actor>=182000 && actor<182003?0:design;
        }
        static int Extra(int id,int phase,int difficulty){
            if(id==12)return 5+phase;
            int tier=difficulty/3;
            return (phase<FinalStage(id)?3:4)+tier;
        }
        // Add the longer technique only in the final phase.
        static int NewCards(int id,int phase){return phase>=FinalStage(id)?2:1;}
        public static int Deck(int id,int stage){return Deck(id,stage,Difficulty(id,181101));}
        public static int Deck(int id,int stage,int difficulty){
            return OriginalCount(id,stage)+(Extra(id,stage,difficulty)+NewCards(id,stage))*(id==12?2:1);
        }
        public static Move Select(int id,int phase,int turn){return Select(id,phase,turn,Difficulty(id,181101));}
        public static Move Select(int id,int phase,int turn,int difficulty){
            int step=id==12?2:1, slot=turn%Deck(id,phase,difficulty), side=slot%step;
            int k=slot/step,n=Extra(id,phase,difficulty),form=side==1?30:id;
            // Retain each original lead. Introduce the new attacks near
            // the front so the tactics scan can respond to a short fight.
            int added=NewCards(id,phase);
            Move firstNew=(Move)((int)Move.LanternFord+2*form);
            int intro=phase==0?1:2;
            if(k==intro)return added==1?firstNew:(Move)((int)firstNew+1);
            if(added==2&&k==intro+4)return firstNew;
            if(added==2&&k>intro+4)k--;
            if(k>intro)k--;
            slot=k*step+side;
            // New contact strings appear between the opening specials, never
            // hidden behind an entire rotation of old moves.
            int first=phase>0?2:1;
            if(k<first)return Original(id,phase,slot);
            int before=Mathf.Min(n,(k-first+1)/2);
            int last=OriginalCount(id,phase)/step;
            if(k-before>=last){int p=k-last;return patterns[form,phase>0?(p+n-1)%n:p];}
            if(k==first+before*2 && before<n){
                int pick=phase>0?(before+n-1)%n:before;
                return patterns[form,pick];
            }
            return Original(id,phase,(k-before)*step+side);
        }
        public static Move Counter(int id){
            return counters[id];
        }
        public static bool Pressure(int id,int phase,int turn,int beats,float still){
            return phase>0 && id!=12 && beats<3 && turn%3==2 && still>=1.85f;
        }
        public static Move Choose(int id,int phase,int turn,bool veil){
            int index=id==12?(turn/2)*2+(veil?1:0):turn;
            return Select(id,phase,index);
        }
        static Move Original(int id,int phase,int turn){
            var book=books[id];
            int k=turn%OriginalCount(id,phase);
            if(id==12){
                int pair=k/2,v=k%2,actor=v==0?12:30;
                if(phase==0){
                    if(pair==1||pair==2)return variations[actor,pair-1];
                    return book[pair==0?v:k-4];
                }
                if(pair==0)return phase==1 ?
                    (v==0?Move.Bastion:Move.GlassChoir) : (v==0?Move.Edict:Move.WinterVigil);
                if(pair==1)return variations[actor,phase+1];
                if(phase==2){
                    if(pair==2)return v==0?Move.Bastion:Move.GlassChoir;
                    if(pair==3)return variations[actor,2];
                    if(pair==4)return book[6+v];
                    pair-=3;
                }
                if(pair==2||pair==3)return variations[actor,pair-2];
                return book[(pair-4)*2+v];
            }
            Move signature=(Move)((int)Move.PearlDive+id*2);
            if(phase==0){
                if(k==0)return variations[id,0];
                if(k==2)return variations[id,1];
                return book[k==1?0:k-2];
            }
            if(phase<FinalStage(id)){
                if(k==0)return signature;
                if(k==1)return variations[id,2];
                if(k==2)return book[6];
                if(k<5)return variations[id,k-3];
                return book[k-5];
            }
            if(k==0)return phase==1?signature:(Move)((int)signature+1);
            if(k==1)return phase==1?(Move)((int)signature+1):variations[id,3];
            if(k==2)return phase==1?variations[id,3]:book[7];
            if(k==3)return phase==1?book[7]:signature;
            if(k==4)return variations[id,2];
            if(k==5)return book[6];
            if(k<8)return variations[id,k-6];
            return book[k-8];
        }
        // A disconnected string resolves where the player was standing,
        // unless its next beat explicitly takes a fresh snapshot.
        // Paired contacts use a single snapshot. Match by actor as well as
        // card, since these moves also appear in earlier Rifts and the Bridge.
        public bool Twin {get;private set;}
        public bool Link {get{return Twin&&beat==0;}}
        public void PairTiming(int actor,bool allowed){
            Twin=false;
            if(!allowed||!melee||beat>1||beats<2)return;
            // The first recoil lasts 200 ms. The remainder is the return
            // stroke. Do not speed up a third blow, a field, or a joint cast.
            float gap=0;
            switch(actor){
            case 181010:
                gap=kind==Move.PendulumCut?.520f:kind==Move.BlindSpot?.500f:kind==Move.Riposte?.535f:0f;break;
            case 181011:
                if(kind==Move.Predator)gap=.500f;break;
            case 181012:
                gap=kind==Move.Bulwark?.540f:kind==Move.Censure?.520f:0f;break;
            case 181018:
                if(kind==Move.SilkDraw)gap=.505f;break;
            case 181013:
                gap=kind==Move.NeedleStep?.500f:kind==Move.SilkDraw?.530f:0f;break;
            case 181014:
                gap=kind==Move.PendulumCut?.530f:kind==Move.HookCut?.500f:kind==Move.Riposte?.515f:0f;break;
            }
            if(gap<=0)return;
            Twin=true;
            // The original slow sweeps can cover both flanks. Draw each
            // arc toward the committed line. The animation solver uses
            // these exact axes, retaining the handedness of each cut.
            for(int i=0;i<count;i++){
                var z=zones[i];
                if(z.Lane)continue;
                float angle=Mathf.Atan2(Vector3.Dot(z.axis,new Vector3(forward.z,0,-forward.x)),
                                      Vector3.Dot(z.axis,forward))*Mathf.Rad2Deg;
                z.axis=Dir(forward,Mathf.Clamp(angle,-22f,22f));
                z.halfAngle=Mathf.Min(z.halfAngle,38f);
                zones[i]=z;
            }
            if(beat==0){
                warning=Mathf.Clamp(warning,.675f,.700f);
                recovery=.2f;
            }else{
                warning=gap-.2f;
                // Let the return come directly from the recoil, avoiding
                // another long hold and a last-frame snap to contact.
                windup=Mathf.Min(windup,-.075f);
                recovery=Mathf.Max(recovery,beats==2?.82f:.44f);
            }
        }
        public bool ReaimNext(){
            if(Link)return false;
            if(kind>=Move.LanternFord){
                var path=techniques[(int)kind-(int)Move.LanternFord];
                return beat+1<path.Length && path[beat+1].aim;
            }
            if(kind>=Move.HookCut){
                // Retarget at a visible windup only. Return waves, crosses
                // and rotating gaps keep the previous ground anchor.
                return kind==Move.Riposte||kind==Move.Predator||kind==Move.NeedleStep||
                    kind==Move.SilkDraw||kind==Move.DragBack||kind==Move.CoronalBreak||
                    (kind==Move.ShadowPin && beat==0)||(kind==Move.SplitSky && beat==1)||
                    (kind==Move.Bulwark && beat==1)||(kind==Move.DoubleBrand && beat==0)||
                    (kind==Move.Aftershock && beat==1);
            }
            int chain=(int)kind-(int)Move.PearlDive;
            if(chain<0)return Refocus;
            var sequence=combinations[chain];
            return beat+1<sequence.Length && sequence[beat+1].aim;
        }
        public static int ContactRate(int basis,float physical,float element){
            if(physical<=0 || element<=0)return basis;
            return Mathf.RoundToInt(basis*(1+element/physical));
        }
        public bool melee;
        // These are ordinary contacts, not a separate skill check. A player
        // who parries a blue swing cancels the rest of that string.
        public static bool CloseMove(Move m){
            if(m>=Move.LanternFord)return techniques[(int)m-(int)Move.LanternFord][0].contact;
            switch(m){
                case Move.DeepKnell:case Move.Scorch:case Move.Rivets:case Move.Seam:
                case Move.DryDock:case Move.Shroud:case Move.Gnash:case Move.Flotsam:
                case Move.LowHunt:case Move.HeelTurn:case Move.Sentence:case Move.MoonBite:case Move.BogSnap:
                case Move.Rake:case Move.Reverse:case Move.Crush:case Move.Maw:
                case Move.Eye:case Move.Anvil:case Move.Hunt:case Move.Sentinel:
                case Move.Breach:case Move.Point:return true;
            }
            return m>=Move.HookCut && m<=Move.NeedleStep || m==Move.AnvilDrop ||
                m==Move.Riposte || m==Move.DoubleBrand || m==Move.Predator || m==Move.Bulwark;
        }
        public static bool FarMove(Move m){
            // Tactics.CanReach still tests every beat against the snapshot.
            if(m>=Move.LanternFord)return !CloseMove(m);
            return (m>=Move.TwinReef && m<=Move.RingingWake) || m==Move.StormEye ||
                m==Move.CrossWind || m==Move.SplitSky || m==Move.StarWheel || m==Move.CoronalBreak;
        }
        void Hand(Motion pose,float seconds,int rate,int length){
            melee=true;
            Timing(pose,seconds,rate,beat+1==length?.77f:.32f,length);
        }
        void Field(Motion pose,float seconds,int rate,int length){
            Timing(pose,seconds,rate,beat+1==length?.79f:.34f,length);
        }
        // Sweeps have a safe side. Gaps in later patterns move between beats
        // but the displayed geometry stays locked until that beat has resolved.
        void Chain(int sign,float reach){
            Vector3 p=origin,f=forward,t=prey,s=side;
            int b=beat;
            float r=Mathf.Clamp(reach,3.06f,3.85f);
            switch(kind){
            case Move.HookCut:
                Hand(b==0?Motion.Hook:Motion.Backhand,b==0?.82f:.69f,b==0?3770:4080,2);
                Arc(p,sign*(b==0?38:-49),r+(b==0?.22f:.49f),b==0?61:72);break;
            case Move.HaftBash:
                Hand(Motion.Ram,.83f,5180,1);Strip(p,p+f*(r+.52f),1.19f);break;
            case Move.BellClap:
                Hand(Motion.Clasp,1.03f,6310,1);Arc(p,0,r+.37f,101);break;
            case Move.BodyCheck:
                Hand(Motion.Ram,.96f,5700,1);
                Arc(p,sign*17,r+.88f,42);break;
            case Move.Shears:
                Hand(b==0?Motion.Scuttle:Motion.Clasp,b==0?.90f:.78f,3880,2);
                if(b==0){for(int k=-1;k<=1;k+=2)Strip(p+s*k*1.48f,p+f*r+s*k*.95f,.72f);}
                else Arc(p,0,r+.64f,38);break;
            case Move.WingClip:
                Hand(Motion.Wing,.86f,4790,1);Arc(p,sign*68,r+.61f,89);break;
            case Move.PendulumCut:
                Hand(b==0?Motion.Hook:Motion.Sweep,b==0?.88f:1.03f,b==0?3390:5290,2);
                Arc(p,sign*(b==0?-26:49),r+.44f,b==0?69:96);break;
            case Move.SilkDraw:
                Hand(b==0?Motion.Backhand:Motion.Thrust,b==0?.87f:.72f,3840,2);
                if(b==0)Arc(p,-sign*38,r+.13f,73);else Strip(p,p+f*(r+1),.82f);break;
            case Move.JawSnap:
                Hand(Motion.Snap,.79f,4930,1);Arc(p,0,r+.41f,51);break;
            case Move.RibBreaker:
                Hand(Motion.Overarm,1.11f,7210,1);Arc(p,-sign*13,r+.23f,47);break;
            case Move.SickleStep:
                Hand(Motion.Reap,.83f,4560,1);Arc(p,sign*44,r+.23f,74);break;
            case Move.NeedleStep:
                Hand(Motion.Thrust,b==0?.81f:.67f,b==0?3230:3900,2);
                Strip(p,p+f*(r+.77f)+s*(b==0?.39f:-.27f),.82f);break;
            case Move.TwinReef:
                Field(b==0?Motion.Lift:Motion.Sink,b==0?1.1f:.87f,4530,2);
                if(b==0)Strip(p,p+f*11,.97f);
                else for(int k=-1;k<=1;k+=2)Strip(p+s*k*1.56f,p+f*11+s*k*2.7f,1.15f);break;
            case Move.FaultRun:
                Field(Motion.Stomp,b==0?1.09f:.73f,4090,3);
                Disc(p+f*(2.11f+b*3.41f),2.06f);break;
            case Move.Harpoon:
                Field(b==0?Motion.Cast:Motion.Reel,b==0?.96f:.84f,4610,2);
                if(b==0)Strip(p,p+f*11,.81f);else Strip(t-s*3.5f+f,t+s*3.5f-f,1.08f);break;
            case Move.CrossWind:
                Field(b==0?Motion.Wing:Motion.Skim,b==0?1.03f:.81f,4130,2);
                for(int k=-1;k<=1;k+=2)Strip(p+s*k*(b==0?2.51f:.22f),p+f*11-s*k*(b==0?3.66f:4.22f),.86f);break;
            case Move.BurningSeam:
                Field(b==0?Motion.Drawback:Motion.Flare,b==0?.96f:.92f,4220,2);
                if(b==0)Strip(p,p+f*11.4f,1.22f);
                else for(int k=-1;k<=1;k+=2)Strip(t+s*k*2.45f-f*5,t+s*k*2.45f+f*5,1.48f);break;
            case Move.ShadowPin:
                Field(b==1?Motion.Cast:Motion.Pluck,b==0?1.02f:b==1?.73f:.94f,b==2?4920:3110,3);
                if(b<2)Strip(p,p+f*11+s*(b==0?.28f:-.46f),.94f);
                else Disc(t,4.95f,1.72f);break;
            case Move.RingingWake:
                Field(b==0?Motion.Cry:Motion.Stomp,b==0?1.14f:.88f,4350,2);
                if(b==0)Disc(t,1.89f);
                else {Strip(p,p+f*11,.85f);Disc(t,5.13f,3.02f);}break;
            case Move.TidalTurn:
                Field(b==1?Motion.Spin:Motion.Skim,b==0?1.08f:.87f,3780,3);
                Arc(p,sign*(b==0?38:b==1?-51:140),8.4f,b==2?88:72,1.61f);break;
            case Move.AnvilDrop:
                if(b==0){Hand(Motion.Overarm,1.02f,5120,2);Arc(p,0,r+.55f,58);}
                else {Field(Motion.Stomp,.88f,4340,2);Disc(p,7.14f,3.21f);}break;
            case Move.Bulwark:
                if(b<2){Hand(b==0?Motion.Ram:Motion.Backhand,b==0?.91f:.69f,3350,3);
                    Arc(p,sign*(b==0?21:-39),r+.48f,b==0?39:71);}
                else {Field(Motion.Brace,.93f,4910,3);Strip(p,p+f*9.74f,1.38f);}break;
            case Move.HollowPeal:
                Field(b==1?Motion.Fold:Motion.Unfurl,b==0?1.18f:b==1?.99f:.85f,4190,3);
                if(b==0)Disc(p,8.4f,3.16f);else if(b==1)Disc(p,3.26f);
                else {Disc(p,2.21f);Disc(p,8.16f,4.29f);}break;
            case Move.DoubleBrand:
                if(b==0){Hand(Motion.Thrust,.85f,4140,3);Strip(p,p+f*(r+.95f),.99f);}
                else {Field(b==1?Motion.Sink:Motion.Rise,b==1?.90f:.80f,3560,3);
                    if(b==1)Disc(t,1.83f);else Strip(t-s*4.6f,t+s*4.6f,1.32f);}break;
            case Move.Predator:
                if(b==0){Hand(Motion.Pounce,.92f,4400,3);Arc(p,0,r+1,38);}
                else if(b==1){Hand(Motion.Snap,.68f,3240,3);Arc(p,-sign*24,r+.52f,52);}
                else {Field(Motion.Cry,1.04f,4670,3);Arc(p,0,9.84f,35,2.41f);}break;
            case Move.DragBack:
                if(b==0){Field(Motion.Reel,1.04f,4470,2);Disc(p,8.6f,2.59f);}
                else {Hand(Motion.Hook,.91f,5160,2);Arc(p,sign*34,r+.2f,84);}break;
            case Move.ScissorRush:
                Field(b==1?Motion.Scuttle:Motion.Skim,b==0?1.08f:b==1?.74f:.93f,3760,3);
                if(b<2){float cut=b==0?1:-1;Strip(t-f*5-s*cut*3.5f,t+f*5+s*cut*3.5f,.94f);}
                else Disc(t,4.62f,1.49f);break;
            case Move.StormEye:
                Field(b==0?Motion.Spiral:Motion.Coil,b==0?1.15f:.93f,4280,2);
                if(b==0)Disc(t,5.41f,1.65f);
                else for(int k=0;k<3;k++)Arc(t,sign*120*k,5.41f,36);break;
            case Move.Riposte:
                Hand(b==0?Motion.Thrust:b==1?Motion.Backhand:Motion.Overarm,b==0?.81f:b==1?.65f:1.05f,b==2?4970:2980,3);
                if(b==0)Strip(p,p+f*(r+.81f),.87f);
                else Arc(p,b==1?-sign*57:sign*13,r+.29f,b==1?74:43);break;
            case Move.SplitSky:
                Field(b==2?Motion.Hammer:Motion.Drawback,b==0?1.08f:b==1?.81f:1.1f,3980,3);
                if(b<2)for(int k=-1;k<=1;k++)Strip(p,p+Dir(f,sign*(k*37+19*b))*10.47f,.73f);
                else Disc(t,2.26f);break;
            case Move.GallowsTurn:
                Field(b==1?Motion.Sweep:Motion.Reap,b==0?1.14f:b==1?.91f:.77f,4110,3);
                Arc(p,sign*(b==0?80:b==1?-85:174),7.22f,b==2?131:94,1.53f);break;
            case Move.Aftershock:
                Field(b==1?Motion.Stomp:Motion.Lift,b==0?1.08f:.87f,3700,3);
                if(b==0)Disc(t,1.72f);
                else if(b==1)Disc(t,4.96f,1.86f);
                else for(int k=-1;k<=1;k++)Disc(t+s*2.87f*k,1.45f);break;
            case Move.StarWheel:
                Field(b==3?Motion.Flare:Motion.Spiral,b==0?1.14f:b==3?1.01f:.77f,b==3?4340:2770,4);
                if(b==3)Disc(p,3.32f);
                else for(int k=0;k<4;k++)Arc(p,sign*(k*90+b*29),9.27f,16,1.26f);break;
            case Move.CoronalBreak:
                if(b==1){Hand(Motion.Backhand,.82f,3640,4);Arc(p,-sign*31,r+.31f,68);}
                else {Field(b==0?Motion.Unfurl:b==2?Motion.Rise:Motion.Flare,b==0?1.13f:b==2?.95f:1.09f,b==3?4820:3340,4);
                    if(b==0)Disc(p,9.04f,3.02f);
                    else if(b==2)Strip(p,p+f*10.84f,1.12f);
                    else for(int k=0;k<5;k++)Arc(p,k*72+sign*36,9.72f,23,1.47f);}
                break;
            default:throw new InvalidOperationException("Unassigned attack "+kind);
            }
        }
        // Timing is a property of the encounter, never of the animation
        // speed. The rendered pose and the damage pulse share BeatClock.
        public void Tune(int difficulty,int phase,bool prelude){
            float pressure=difficulty/14f;
            float speed=prelude?1f:1f-.166f*pressure-.048f*phase;
            float minimum=melee?.61f:.70f;
            if(beat==0)minimum+=.055f;
            if(!prelude && kind<Move.PearlDive)speed+=phase*.032f; // already phased
            // Keep the windup and contact on one clock. Quicker openers and
            // alternating releases discourage rolling on a fixed metronome.
            // The rhythm depends only on the move, never on current input.
            float pace=prelude?.045f:.073f+.062f*pressure+.009f*phase;
            if(beat>0 && beats>2)pace*=beat%2==1?1.22f:.68f;
            warning=Mathf.Max(minimum,warning*speed*(1f-pace));
            if(prelude)return;
            bool last=beat+1==beats;
            recovery=last?Mathf.Max(.54f,recovery*(1-.105f*pressure)):
                Mathf.Max(.266f,recovery*(1-.19f*pressure-.05f*phase));
            if(last && beats>=3)recovery=Mathf.Max(.73f,recovery);
        }
        public readonly StrikeZone[] zones=new StrikeZone[6];
        public int count, beats;
        public Motion motion;
        public float warning,recovery;
        public int power;
        public Vector3 origin,forward,side,prey;
        public Move kind;
        public int beat;
        public float travel;
        // Fractional shift of the shoulder release, never of the damage event.
        public float windup;
        public enum Spell { None, Jaws, Pillar, Orbit, Halo, Ice, Coals, Choir, Briar, Fireline, Breaker }
        public Spell spell;
        public static float ContactRange(int design){
            return design==2||design==4||design==13?3.4f:3.7f;
        }
        // StartBeat knows the rig. Set remains the catalogue definition of
        // the beats, their damage, their tracking and their parry windows.
        public void SetFor(int design,bool veil,Move move,int step,int stage,Vector3 src,Vector3 target,float reach,int sign){
            Set(move,step,stage,src,target,reach,sign);
            if(design<5)Shoals(design,sign);
            else if(design<10)Foundry(design,sign);
            else if(design<15)VanishedSun(design==12&&veil?30:design,sign);
            else Field(design,sign);
            if(melee)FitContact(design);
        }
        public bool Hits(Vector3 feet){for(int i=0;i<count;i++)if(zones[i].Contains(feet))return true;return false;}
        public bool Refocus {get{return kind==Move.Anvil||kind==Move.Icefall||kind==Move.Drum||kind==Move.Cinders;}}
        static Vector3 Dir(Vector3 axis,float deg)
        {
            float r=deg*Mathf.Deg2Rad;
            return axis*Mathf.Cos(r)+new Vector3(axis.z,0,-axis.x)*Mathf.Sin(r);
        }
        internal void Arc(Vector3 p,float angle,float r,float half,float inside=0){
            zones[count++]=new StrikeZone{center=p,axis=Dir(forward,angle),radius=r,inner=inside,halfAngle=half};
        }
        internal void Disc(Vector3 p,float r,float safe=0){Arc(p,0,r,180,safe);}
        internal void Strip(Vector3 a,Vector3 b,float w){
            Vector3 path=b-a;path.y=0;
            zones[count++]=new StrikeZone{center=a,axis=path.normalized,width=w,radius=path.magnitude};
        }
        internal void Timing(Motion pose,float delay,int basis,float pause,int length=1){
            // Trials also call Timing directly on a pooled strike.
            spell=Spell.None;windup=0;motion=pose;warning=delay;power=basis;recovery=pause;beats=length;
        }
        public void Set(Move move,int step,int stage,Vector3 src,Vector3 target,float reach,int sign)
        {
            Twin=false;melee=false;count=0;beat=step;kind=move;origin=src;prey=target;travel=0;
            Vector3 dir=target-src;dir.y=0;
            forward=dir.sqrMagnitude<.0001f?Vector3.forward:dir.normalized;
            side=Dir(forward,90)*sign;
            Vector3 f=forward,s=side,p=src,t=target;
            float r=reach,spread=1+.07f*stage;
            int b=step;
            if(move>=Move.LanternFord){Technique(move,step,sign);return;}
            if(move>=Move.HookCut){Chain(sign,reach);return;}
            if((int)move>=(int)Move.PearlDive){Combo(move,b,sign);return;}
            melee=move==Move.Rake || move==Move.Reverse || move==Move.Point ||
                move==Move.Maw || move==Move.Hunt || move==Move.Crush ||
                (move==Move.Sentinel && b==0) || (move==Move.Anvil && b<2);
            switch(move){
                case Move.Watchpoint:
                    Timing(Motion.Grasp,1.23f,3680,.68f);
                    Disc(t,1.73f);break;
                case Move.Rake: case Move.Reverse:
                    bool back=move==Move.Reverse;
                    Timing(back?Motion.Right:Motion.Left,.90f,6000,.55f);
                    Arc(p,back?26:-26,r+.49f,66);break;
                case Move.Point:
                    Timing(Motion.Snap,.91f,7100,.62f);Strip(p,p+f*(r+.94f),.88f);break;
                case Move.Crush:
                    Timing(Motion.Pound,1.22f,9200,.86f);Arc(p,0,r+.56f,53);break;
                case Move.Drum:
                    Timing(Motion.Pound,b==2?1.13f:.88f,b==2?6700:3700,.63f,3);
                    Disc(t,b==2?2.36f:1.48f);break;
                case Move.Snare:
                    Timing(Motion.Coil,1.04f,4700,.49f,2);
                    if(b==0)Disc(t,4.4f,2.04f);else Disc(t,2.04f);break;
                case Move.Bell:
                    Timing(Motion.Cry,1.08f,6300,.72f);Disc(p,6.6f,2.72f);break;
                case Move.Return:
                    Timing(b==0?Motion.Snap:Motion.Fold,.94f,5100,.54f,2);
                    if(b==0)Strip(p,p+f*9,1.15f);
                    else for(int j=-1;j<=1;j+=2)Strip(p+f*9+s*j*2.04f,p+s*j*2.04f,.89f);
                    break;
                case Move.Eye:
                    Timing(Motion.Fold,1.02f,6500,.72f);Disc(p,3.4f);break;
                case Move.Wake:
                    Timing(Motion.Rush,1.12f,7700,.88f);Strip(p,p+f*8.3f,1.32f);travel=2.25f;break;
                case Move.Undertow:
                    Timing(b==0?Motion.Fold:Motion.Rise,.96f,5250,.85f,2);
                    if(b==0)Disc(t,1.92f);else Strip(t-s*5.2f,t+s*5.2f,1.16f);break;
                case Move.Pincer:
                    Timing(Motion.Snap,1.20f,6900,.75f);
                    for(int j=-1;j<=1;j+=2)Strip(p+s*j*2.47f,p+f*6.25f+s*j*1.94f,1.12f);
                    break;
                case Move.Breach:
                    Timing(Motion.Rush,1.13f,7900,.86f);Arc(p,0,r+2.56f,24);travel=1.52f;break;
                case Move.Ripples:
                    Timing(Motion.Cry,b==0?1.2f:.86f,4320,.7f,3);
                    Disc(p,3.25f+2.04f*b,b==0?0:1.18f+2.04f*b);break;
                case Move.Lantern:
                    Timing(b==0?Motion.Left:Motion.Right,1.04f,4850,.62f,2);
                    if(b==0)for(int j=-1;j<=1;j++)Disc(t+s*2.68f*j,1.39f);
                    else Strip(p,p+f*9.25f,1.18f);break;
                case Move.UndertowFan:
                    Timing(Motion.Spin,1.26f,6500,.8f);
                    for(int j=-1;j<=1;j++)Arc(p,j*62,7.42f,14,1.34f);
                    break;
                case Move.Forge:
                    Timing(b==0?Motion.Snap:Motion.Rise,b==0?1.10f:.85f,5350,.71f,2);
                    if(b==0)Strip(p,p+f*9,.96f);
                    else for(int j=0;j<3;j++)Disc(p+f*(2+j*2.65f),1.64f);
                    break;
                case Move.Sparks:
                    Timing(Motion.Cry,1.24f,5850,.86f);
                    for(int j=-2;j<=2;j++)Strip(p,p+Dir(f,j*33f)*8,.60f);
                    break;
                case Move.Anvil:
                    Timing(b==0?Motion.Left:b==1?Motion.Right:Motion.Pound,b==2?1.28f:.88f,b==2?7200:3700,.92f,3);
                    if(b<2)Arc(p,(b==0?-1:1)*35,r+.62f,54);
                    else {Disc(t,2.15f);Strip(t-s*4,t+s*4,.68f);}
                    break;
                case Move.Kiln:
                    Timing(b==0?Motion.Rise:Motion.Pound,1.23f,6100,.81f,2);
                    if(b==0){for(int j=0;j<4;j++)Disc(p+Dir(f,j*90)*3.85f,1.69f);}
                    else Disc(p,6.53f,2.7f);break;
                case Move.Sluice:
                    Timing(Motion.Fold,1.14f,6800,.7f);
                    for(int j=-1;j<=1;j++)Strip(p+s*j*3.43f,p+s*j*3.43f+f*9,.88f);
                    break;
                case Move.Veil:
                    Timing(b==0?Motion.Left:Motion.Right,.99f,5300,.6f,2);
                    if(b==0)for(int j=-1;j<=1;j+=2)Strip(p+s*2.5f*j,p+s*2.5f*j+f*8.36f,1.5f);
                    else Strip(t-s*5.3f,t+s*5.3f,1.24f);
                    break;
                case Move.Vow:
                    Timing(Motion.Spin,1.32f,7250,.77f);
                    for(int j=-1;j<=1;j+=2)Strip(p+s*3.7f*j,p-s*3.7f*j+f*8,.99f);break;
                case Move.Maw:
                    Timing(Motion.Snap,.98f,7900,.86f);Arc(p,0,r+.56f,46);break;
                case Move.Cinders:
                    Timing(b==0?Motion.Left:b==1?Motion.Right:Motion.Cry,.96f,4120,.8f,3);
                    if(b<2)Arc(p,(b*2-1)*30,6.94f,41);
                    else for(int j=-1;j<=1;j+=2)Arc(p,j*36,8.10f,23);
                    break;
                case Move.Crown:
                    Timing(Motion.Spin,1.36f,7600,.91f);
                    Arc(p,sign*152,6.28f,145,1.36f);break;
                case Move.Sundial:
                    Timing(b==1?Motion.Right:Motion.Left,.94f,4380,.74f,3);
                    Vector3 arm=Dir(f,sign*(b-1)*49f);
                    Strip(p-arm*6.62f,p+arm*6.62f,1.05f);break;
                case Move.Icefall:
                    Timing(Motion.Rise,b==0?1.13f:.83f,4120,.64f,3);Disc(t,1.52f*spread);
                    if(b==2){Disc(t+s*3.1f,1.35f);Disc(t-s*3.1f,1.35f);}break;
                case Move.Trail:
                    Timing(b==0?Motion.Rush:Motion.Fold,1.09f,5840,.7f,2);
                    if(b==0){Strip(p,p+f*9.6f,1.21f);travel=2.41f;}
                    else Strip(p+f*9.6f+s*2.34f,p-s*1.79f,1.1f);
                    break;
                case Move.Sentinel:
                    Timing(b==0?Motion.Pound:Motion.Rush,b==0?1.19f:.95f,5800,.62f,2);
                    if(b==0)Arc(p,0,4.52f,88);else {Strip(p,p+f*7.67f,1.29f);travel=1.85f;}
                    break;
                case Move.Mourner:
                    Timing(Motion.Cry,1.17f,5500,.72f,2);
                    if(b==0)Disc(t,1.98f);else Disc(t,5.28f,2.01f);
                    break;
                case Move.Orrery:
                    Timing(Motion.Spin,1.07f,5300,.61f,2);
                    for(int j=0;j<3;j++)Arc(p,j*120+60*b,6.74f,29,1.45f);
                    break;
                case Move.Trine:
                    Timing(b==0?Motion.Coil:Motion.Fold,1.25f,5450,.71f,2);
                    for(int j=0;j<3;j++){
                        Vector3 a=t+Dir(f,j*120)*3.78f;
                        if(b==0)Disc(a,1.77f);
                        else Strip(a,t+Dir(f,(j+1)*120)*3.78f,.79f);
                    }break;
                case Move.Eclipse:
                    Timing(b==0?Motion.Cry:Motion.Fold,1.32f,6870,.74f,2);
                    if(b==0)Disc(p,7.26f,3.32f);else Disc(p,3.36f);
                    break;
                case Move.Dawn:
                    Timing(Motion.Rise,1.38f,7200,.91f);
                    for(int j=0;j<6;j++)Arc(p,j*60,7.5f,13,1.16f);
                    break;
                case Move.Salt:
                    Timing(Motion.Rush,1.14f,6750,.81f);travel=1.82f;
                    for(int j=-1;j<=1;j++)Strip(p,p+f*8.4f+s*j*4.91f,.76f);
                    break;
                case Move.Cradle:
                    Timing(Motion.Coil,1.13f,4940,.69f,2);
                    for(int j=-1;j<=1;j+=2)Disc(t+s*j*2.24f,2.72f,b==0?1.38f:0);
                    break;
                case Move.Meridian:
                    Timing(Motion.Spin,1.06f,5300,.84f,2);
                    for(int j=0;j<2;j++){Vector3 v=Dir(f,45*b+j*90)*7.49f;Strip(p-v,p+v,.92f);}
                    break;
                case Move.Hunt:
                    Timing(Motion.Rush,.95f,6450,.72f);travel=1.5f;Arc(p,0,r+.98f,41);break;
                case Move.Clutch:
                    Timing(Motion.Fold,1.12f,6230,.69f);
                    for(int j=0;j<4;j++)Disc(t+Dir(f,j*90)*1.81f,1.65f);
                    break;
            }
            warning=Mathf.Max(.79f,warning-stage*.048f);
            // Basic strings used to sit at full recovery between every
            // hit. Only the last beat now has the long retaliation window.
            recovery*=1-stage*.078f;
            if(step+1<beats)recovery=Mathf.Max(.37f,recovery*.69f);
        }
    }
}
