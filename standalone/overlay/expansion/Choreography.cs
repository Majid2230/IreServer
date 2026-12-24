using UnityEngine;
using Motion=Ire.StrikePlan.Motion;
using Move=Ire.StrikePlan.Move;
namespace Ire
{
    // A sequence locks a world-space mark. A new foot plant is allowed only
    // between beats. The telegraph, real controller and contact solver use
    // one clock. Only the airborne part of a jump is local to the skeleton.
    public sealed class Choreography
    {
        public enum Field { None, Echo, Wake, Ring, Core, Slag, Fork, Cross, Turn, Dart, Lob }
        public struct Key {
            public readonly Motion motion;
            public readonly Field field;
            public readonly float seconds,reach,bend,lift,dip,bank;
            public Key(Motion a,int ms,float reach,float bend,float lift,float dip,float bank) {
                motion=a;seconds=ms*.001f;field=Field.None;
                this.reach=reach;this.bend=bend;this.lift=lift;this.dip=dip;this.bank=bank;
            }
            public Key(Field f,int ms):this(f==Field.Echo?Motion.Pound:f==Field.Wake?Motion.Stomp:
                f==Field.Dart?Motion.Cast:f==Field.Lob?Motion.Pluck:
                f==Field.Core?Motion.Sink:f==Field.Slag?Motion.Fold:f==Field.Cross?Motion.Wing:
                f==Field.Fork?Motion.Pluck:f==Field.Turn?Motion.Spin:Motion.Unfurl,ms,0,0,0,0,0) {field=f;}
        }
        static readonly Key[][] sequences={
            // Neris of the Shoals   /   Tide hook
            new Key[]{new Key(Motion.Hook,805,1.9f,1.18f,0.07f,-0.16f,0.32f), new Key(Motion.Reap,680,2.04f,-0.41f,0.0f,0.0f,-0.35f)},
            // Torv the Sounder   /   The sounding weight
            new Key[]{new Key(Motion.Hammer,1130,2.25f,0.04f,0.0f,-0.36f,0.12f), new Key(Field.Echo,820)},
            // The Breakwater   /   Scissor gate
            new Key[]{new Key(Motion.Scuttle,855,2.05f,-1.28f,0.0f,-0.21f,-0.42f), new Key(Motion.Clasp,720,1.82f,0.15f,0.0f,-0.22f,0.0f)},
            // Vey of the Undertow   /   Keel dive
            new Key[]{new Key(Motion.Dive,830,1.96f,1.04f,0.98f,-0.14f,0.4f), new Key(Motion.Wing,680,2.32f,-0.65f,0.05f,0.0f,-0.41f), new Key(Field.Wake,845)},
            // The Drowned Bell   /   The hollow toll
            new Key[]{new Key(Motion.Grasp,960,1.83f,-0.29f,0.18f,-0.29f,-0.2f), new Key(Field.Ring,860), new Key(Motion.Pound,785,2.08f,0.26f,0.0f,-0.21f,0.0f)},
            // Serit the Brand   /   Brand across the ribs
            new Key[]{new Key(Motion.Thrust,735,2.34f,-0.55f,0.19f,0.0f,-0.33f), new Key(Motion.Backhand,585,2.05f,0.63f,0.0f,-0.08f,0.33f)},
            // Orren Nine Sparks   /   Nine sparks
            new Key[]{new Key(Motion.Overarm,987,2.01f,0.18f,0.0f,-0.26f,0.16f), new Key(Motion.Hammer,630,2.07f,-0.32f,0.0f,-0.14f,-0.17f), new Key(Motion.Stomp,950,2.27f,0.0f,0.11f,-0.39f,0.0f)},
            // The Last Crucible   /   Boiling over
            new Key[]{new Key(Motion.Ram,975,2.18f,-0.14f,0.07f,-0.34f,0.0f), new Key(Field.Slag,847), new Key(Motion.Lift,688,2.36f,0.49f,0.0f,-0.26f,0.14f)},
            // The Cinder Bride   /   The wedding train
            new Key[]{new Key(Motion.Swing,862,2.25f,1.25f,0.22f,0.0f,0.54f), new Key(Motion.Spin,746,2.39f,-0.85f,0.03f,0.0f,-0.53f), new Key(Field.Echo,815)},
            // Ashmouth   /   Smoke hound
            new Key[]{new Key(Motion.Pounce,728,1.96f,-0.53f,0.55f,-0.34f,0.14f), new Key(Motion.Snap,603,1.86f,0.16f,0.0f,-0.19f,0.0f), new Key(Field.Wake,813)},
            // Ophir the Blind   /   The blind count
            new Key[]{new Key(Motion.Drawback,959,2.09f,-0.26f,0.0f,-0.07f,-0.29f), new Key(Motion.Thrust,513,2.39f,0.09f,0.0f,0.0f,0.0f), new Key(Motion.Sweep,808,2.37f,0.76f,0.0f,-0.16f,0.35f)},
            // The Pale Comet   /   Broken orbit
            new Key[]{new Key(Motion.Skim,742,2.04f,-1.31f,0.07f,-0.23f,-0.62f), new Key(Motion.Pounce,691,2.02f,0.91f,0.88f,-0.22f,0.51f), new Key(Motion.Dive,750,1.91f,0.18f,0.63f,0.0f,-0.13f)},
            // Crown   /   Kneel
            new Key[]{new Key(Motion.Brace,897,2.2f,0.0f,0.0f,-0.36f,0.0f), new Key(Motion.Pound,720,2.01f,0.08f,0.21f,-0.36f,0.1f), new Key(Field.Ring,840)},
            // The Astronomer   /   Eccentric orbit
            new Key[]{new Key(Motion.Spiral,888,2.48f,-0.92f,0.22f,0.0f,-0.38f), new Key(Field.Ring,780), new Key(Field.Core,835)},
            // The Unsetting Sun   /   The dying sun
            new Key[]{new Key(Motion.Rush,715,2.05f,0.21f,0.07f,-0.17f,0.1f), new Key(Motion.Clasp,547,1.87f,-0.16f,0.0f,0.0f,-0.07f), new Key(Field.Slag,873), new Key(Motion.Overarm,740,2.1f,0.49f,0.37f,-0.12f,0.08f)},
            // The Salt Collector   /   Salt plough
            new Key[]{new Key(Motion.Ram,1008,2.33f,-0.23f,0.0f,-0.33f,-0.1f), new Key(Motion.Scoop,749,2.18f,0.57f,0.0f,-0.35f,0.3f), new Key(Field.Wake,902)},
            // Mother of Coals   /   Two hearths
            new Key[]{new Key(Motion.Fold,945,1.97f,0.44f,0.08f,-0.16f,0.13f), new Key(Field.Slag,888), new Key(Motion.Grasp,830,1.8f,-0.27f,0.15f,0.0f,-0.1f)},
            // Keeper of Noon   /   Sundial
            new Key[]{new Key(Motion.Wing,922,2.38f,1.16f,0.25f,0.0f,0.36f), new Key(Field.Cross,860), new Key(Field.Turn,787)},
            // Mirefang   /   Bog ambush
            new Key[]{new Key(Motion.Sink,1040,1.8f,0.25f,0.0f,-0.52f,0.13f), new Key(Motion.Pounce,696,1.75f,-0.57f,0.66f,-0.26f,-0.3f)},
            // The Widow's Escort   /   The second knife
            new Key[]{new Key(Motion.Thrust,849,2.14f,-0.67f,0.0f,-0.11f,-0.26f), new Key(Motion.Hook,696,1.78f,0.73f,0.0f,-0.03f,0.49f)},
            // The Quarryman   /   Fault line
            new Key[]{new Key(Motion.Overarm,1160,2.22f,0.08f,0.0f,-0.33f,0.11f), new Key(Field.Wake,925)},
            // Candlekeeper   /   Snuff the light
            new Key[]{new Key(Motion.Lift,945,2.15f,-0.62f,0.31f,-0.22f,0.14f), new Key(Field.Core,915)},
            // The Thorn Reader   /   Split briar
            new Key[]{new Key(Motion.Hook,863,1.95f,0.94f,0.18f,-0.13f,0.24f), new Key(Field.Fork,890)},
            // Briar   /   Root and toss
            new Key[]{new Key(Motion.Scoop,898,2.06f,-0.21f,0.0f,-0.38f,-0.07f), new Key(Motion.Rush,729,1.79f,0.27f,0.0f,-0.15f,0.2f)},
            // The Sable Watch   /   Crossed guard
            new Key[]{new Key(Motion.Brace,976,2.1f,0.12f,0.0f,-0.19f,0.18f), new Key(Motion.Right,595,2.08f,0.48f,0.0f,-0.04f,-0.22f)},
            // The Bronze Judge   /   Final verdict
            new Key[]{new Key(Motion.Hammer,1052,2.23f,0.48f,0.0f,-0.21f,0.16f), new Key(Field.Ring,804), new Key(Motion.Hammer,825,1.97f,-0.37f,0.0f,-0.34f,-0.16f)},
            // The Red Veil   /   Blood ribbon
            new Key[]{new Key(Motion.Reap,713,2.07f,-1.11f,0.16f,0.0f,-0.41f), new Key(Motion.Backhand,684,1.92f,0.91f,0.21f,0.0f,0.53f), new Key(Field.Fork,828)},
            // The Bell Thief   /   Stolen chime
            new Key[]{new Key(Motion.Pluck,891,1.96f,-0.46f,0.24f,0.0f,0.33f), new Key(Field.Echo,893), new Key(Motion.Wing,682,2.23f,-0.59f,0.04f,0.0f,-0.26f)},
            // Morrow   /   Moon vault
            new Key[]{new Key(Motion.Vault,792,2.04f,0.69f,0.91f,-0.25f,0.28f), new Key(Motion.Snap,608,1.9f,-0.44f,0.0f,-0.2f,-0.27f), new Key(Motion.Pounce,873,1.72f,-0.75f,0.57f,-0.39f,-0.15f)},
            // The First Hunter   /   The last pursuit
            new Key[]{new Key(Motion.Lunge,735,2.36f,-0.37f,0.03f,-0.12f,-0.23f), new Key(Motion.Hook,630,1.9f,0.67f,0.0f,0.0f,0.22f), new Key(Motion.Thrust,762,2.35f,0.0f,0.0f,-0.16f,0.0f)},
            // Veil   /   Off the throne
            new Key[]{new Key(Motion.Pluck,780,2.32f,1.34f,0.19f,0.0f,0.51f), new Key(Motion.Reap,623,2.09f,-0.81f,0.11f,0.0f,-0.46f), new Key(Field.Echo,881)}
        };
        public int rig,hand;
        public Vector3 mark,start,source,end,bearing;
        // Scores are ordered by first available phase. One letter is a physical
        // strike and one digit a field or a missile. Capital letters and * ask
        // for a new facing at the next plant. + holds, - snaps. Parse only once,
        // never on a frame. Index zero is the original motion study for this rig.
        sealed class Form {
            internal readonly string beats;
            internal readonly int held, snap, plant;
            internal readonly bool ranged;
            internal Form(string score) {
                string line="";
                foreach(char c in score) {
                    int bit=1<<line.Length;
                    if(c=='+'){held|=bit;continue;}
                    if(c=='-'){snap|=bit;continue;}
                    if(c=='*'){plant|=bit;continue;}
                    if(c>='A'&&c<='Z')plant|=bit;
                    if(c=='8'||c=='9')ranged=true;
                    line+=char.ToLowerInvariant(c);
                }
                beats=line;
            }
        }
        sealed class Book {
            internal readonly Form[] list;
            internal readonly int first,second;
            internal Book(string a,string b,string c) {
                string[] scores=(a+" "+b+(c==""?"":" "+c)).Split(' ');
                first=1+a.Split(' ').Length;second=first+b.Split(' ').Length;
                list=new Form[scores.Length+1];
                for(int j=0;j<scores.Length;j++)list[j+1]=new Form(scores[j]);
            }
            internal int Size(int stage){return stage==0?first:stage==1?second:list.Length;}
        }
        static readonly Book[] library={
            new Book("h +r tw j-b 8 rH h1", "+whB bjR t-b+H 9J h-rJs", ""), // Neris of the Shoals
            new Book("+m z sw m0 o-u +gz 1", "+smZ f+M0 o-bM 0*mZ m-s+M3", ""), // Torv the Sounder
            new Book("x +c xn qc x-b 5 c3", "+xcN xXc a+Q3 s-bXc q5*0", ""), // The Breakwater
            new Book("k y d-s 9 2 ky", "vD k1 8K d+y3", "y-kDy v9*d k-sVd y2*0"), // Vey of the Undertow
            new Book("+g q lz 2 8 3", "20 3+2 g+M 9*6", "l-zG3 2*0+3 +czL 9G0"), // The Drowned Bell
            new Book("t b +j tb 8 w-r j1 hT", "+tbJ f+tB t-bHr 9+j rT-tW t+bJt", ""), // Serit the Brand
            new Book("u h o-b fh 3 h-u 8", "+fuH b-hO a3 l+oZ f-uB", "h-bUhO +o3U b+H-uZ o-uBh+O"), // Orren Nine Sparks
            new Book("a +z 4 am 8 3", "z4 +aU 40 m+z1 9*0", "a-zM3 4A+z 3+2*0 m-bAzM z1*4A"), // The Last Crucible
            new Book("r i +w r-b 2 9 wi", "+irB w1 b+iH 8R s-w3", "r-iWsR 2r+I bW-rI w+2*0R i-rB7"), // The Cinder Bride
            new Book("n +a p-n eg a-s 1 8", "e+P n-bP xNn p3 g+Qn", "a-nXpQ eP-n3 n+gP-bN p1*A a-sP+g"), // Ashmouth
            new Book("+t j h-b f+t 8 rt j-s t1", "+frB j+tH 9T t-bR w+rJt hT-bH", "+thB-rJ j-bRt+H f+trB1 b-sHjR-t +wjT-hR t+H-bWjT"), // Ophir the Blind
            new Book("y p k-n +d 8 vk 2 y-s", "k+Dp y2 9*k v-kD n+Py 1P", "k-yPdN +vD-yKp y-sP1*0 v+dyK-nP 2D+kY k-nVk-dS"), // The Pale Comet
            new Book("f +m h-u z3 cg 8 f-o a+b", "+fhU 2*3 u-bO z+gC h-zM1 9M", "o-bUh+M f+maZ3 c-gHoZ +azM-bU o-uBh+mZ 3+fOhM"), // Crown
            new Book("i 2 k-s 8 +l 6 yi 9", "7*0 8K 2+3 h+Li 5*1 kR-y", "9*7+2 i-yKl+z 6+7*0 r+I-yK3 l2*0K 8k+Y6 iR-yKb+I"), // The Astronomer
            new Book("a +m o-b 2 8 fh u-z 3 w+r", "2*0 m+hU 4A o-uB3 9*1 h+rOi a-zM+2 b-uHoZ", "+moB-uH3 3+2*0A o-bUh+Mz r-iWmB-u 4*1A+M3 8O-bU+z h-bOh+MuZ a-zMo-bUh+M"), // The Unsetting Sun
            new Book("a q +l ag q-u 5 8", "+qaL z-sA a+g3 5*0 lQb", "q-aLz3 +gQcA z+Am1 q-uAb+Z a5+Q"), // The Salt Collector
            new Book("+z m 4 9 g 3 l-o", "8*4 40 2+3 m+gZ z-l3", "3*0+2 g-lOoZ 9+4*0 +ozM3 l4*1G"), // Mother of Coals
            new Book("y +s iw 6 7 8 2", "6+7 9*6 +wiS 2*0 b-yI", "7*0+6 y-iWbS +s6*7 w-bIy+Z 2s+R1"), // Keeper of Noon
            new Book("e p an +q 1 8", "e+nP pqN a-sE +eg3 p-nQn", ""), // Mirefang
            new Book("t +h b-r jt 8 t+B", "r-hJ b+tR 9H t-bJr h+tB-j", ""), // The Widow's Escort
            new Book("+o m z-s 1 fm 8", "f+oz o-bM z1*0 +omA m-sZ+o 1+A3", ""), // The Quarryman
            new Book("l +g 2 9 lz 0", "8*0 g+L3 2+g l-bM 0*2*0 9Lz", ""), // Candlekeeper
            new Book("h r 5 8 +g rh", "5*0 1*5 9G h-rL g+H3 r5+J", ""), // The Thorn Reader
            new Book("q a n-s 1 +z 8", "a+Qn n-bA q-zU +anQ3 z1*A qA-n+S", ""), // Briar
            new Book("f t +r jh 8 fb t-b", "+ftJ r+tB b-hR f9 1T j+tRh b-rJt f+hB-tW", ""), // The Sable Watch
            new Book("+m f oz 3 h-b 8", "f+M z+o1 a-mH m2", "+fhM3 m-bOzM z+amU o-hB+z"), // The Bronze Judge
            new Book("r +w ir 8 2 b-h", "h+Ir 9W s-bI w+r1", "i-rHbW 2*0R hW+iR r-bIs+H"), // The Red Veil
            new Book("g h +l 8 2 gb", "9*2 l+bH g-bJ 3+2", "h-gBlJ 2*0+J l-zG3 +gbH-j"), // The Bell Thief
            new Book("v p +n vd 1 9", "p-nV v+Dn a-vS 8P p1", "v-dNpV n+Pv3 +vdK-nP p-nV+dS v1*0D"), // Morrow
            new Book("j t +h bj 8 ft th", "+jtB t-hJ 9+j f+tH j-bT1", "h-tJbR t+bJh+T f+hjB t-rHjT +jhB-sJ"), // The First Hunter
            new Book("h 8 +r 2 iw 9 rs 5", "8*7 r2 +whI 9*0 6+7 i-bR", "5*1+0 h-rIbW 8r+H i+2*0R 9*6+7 w-bIh+R"), // Veil
        };
        public int selection;
        int level,lastMove=-1,lastStage=-1;
        bool longLast,shotLast;
        uint used,seed;
        public static int Available(int model,int phase){return library[model].Size(phase);}
        public static bool Missiles(int model,int slot){return slot>0&&library[model].list[slot].ranged;}
        public static int Length(int model,int phase,int slot){
            return slot==0?Count(model,phase):library[model].list[slot].beats.Length;
        }
        public bool Throwing {get{return active&&(key.field==Field.Dart||key.field==Field.Lob);}}
        public bool Plant(int beat){
            return selection==0?Reacquire(rig,beat):(library[rig].list[selection].plant&(1<<beat))!=0;
        }
        public void Reset(int salt) {
            used=0;seed=(uint)salt|1u;lastMove=lastStage=-1;shotLast=longLast=false;
        }
        int Noise(){
            seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;
            return (int)(seed&31u);
        }
        public void Select(int slot,int grade){selection=slot;level=Mathf.Clamp(grade,0,14);}
        // Choose at an open guard, never in response to the current input.
        // A long string or a cast buys a shorter, physical exchange next.
        // When only long patterns remain, insert a short rest without losing
        // the unplayed finishers. There is no shared loot RNG.
        public void Draw(int phase,int grade,float distance,bool delay,bool reach,bool pushBack){
            Book book=library[rig];
            int n=book.Size(phase),best=-1,score=-999;
            bool change=lastStage!=phase;
            if(change||used==((1u<<n)-1))used=0;
            for(int pass=0;pass<2&&best<0;pass++){
                for(int j=0;j<n;j++){
                    if(j==lastMove||pass==0&&(used&(1u<<j))!=0)continue;
                    Form f=book.list[j];
                    int length=Length(rig,phase,j);
                    if(longLast&&length>=4||shotLast&&Missiles(rig,j))continue;
                    char first=j==0?' ':f.beats[0];
                    bool missile=first=='8'||first=='9';
                    bool close=first=='2'||first=='3';
                    bool rush=first=='p'||first=='a'||first=='j'||first=='x'||first=='v'||first=='d';
                    int weight=Noise();
                    if(first=='3'&&distance>2.42f||first=='2'&&(distance<2.51f||distance>4.65f))weight-=50;
                    if(missile)weight+=distance>4.6f||reach?40:-14;
                    if(distance>3.6f&&rush)weight+=23;
                    if(pushBack&&close&&distance<2.4f)weight+=33;
                    if(delay&&j>0&&(f.held&1)!=0)weight+=38;
                    if(change&&(phase==0?j==0:j>=book.Size(phase-1)))weight+=135;
                    if(change&&phase>0&&j==0)weight+=48;
                    if(weight>score){best=j;score=weight;}
                }
            }
            if(best<0)best=lastMove==0?1:0;
            Select(best,grade);
            lastStage=phase;lastMove=best;used|=1u<<best;
            longLast=Length(rig,phase,best)>=4;shotLast=Missiles(rig,best);
        }
        // Bend is the lateral distance of a planted approach, in world units.
        // The root and socket use the same time. A held stroke sells the
        // hesitation with its weight, never a pause in the damage clock.
        Key Physical(char c,int ms){
            switch(c){
                case 'h':return new Key(Motion.Hook,ms,1.87f,1.18f,.06f,-.14f,.34f);
                case 'b':return new Key(Motion.Backhand,ms,1.92f,-.58f,.02f,-.08f,-.28f);
                case 'r':return new Key(Motion.Reap,ms,2.08f,-1.16f,.10f,-.12f,-.4f);
                case 's':return new Key(Motion.Sweep,ms,2.11f,.54f,0,-.21f,.3f);
                case 'w':return new Key(Motion.Swing,ms,2.16f,1.03f,.19f,0,.38f);
                case 't':return new Key(Motion.Thrust,ms,2.29f,-.24f,0,-.12f,.08f);
                case 'j':return new Key(Motion.Lunge,ms,2.32f,.43f,.08f,-.23f,-.16f);
                case 'f':return new Key(Motion.Brace,ms,1.99f,-.15f,0,-.35f,.12f);
                case 'i':return new Key(Motion.Spin,ms,2.12f,-1.21f,.21f,-.09f,-.47f);
                case 'g':return new Key(Motion.Grasp,ms,1.88f,.46f,0,-.16f,.26f);
                case 'c':return new Key(Motion.Clasp,ms,1.95f,.13f,0,-.25f,-.07f);
                case 'l':return new Key(Motion.Lift,ms,2.09f,-.44f,.23f,-.32f,-.31f);
                case 'o':return new Key(Motion.Overarm,ms,2.13f,.45f,.14f,-.14f,.24f);
                case 'u':return new Key(Motion.Rise,ms,1.81f,-.36f,.14f,-.36f,-.27f);
                case 'z':return new Key(Motion.Stomp,ms,1.83f,-.12f,.23f,-.12f,.10f);
                case 'm':return new Key(Motion.Hammer,ms,2.16f,.08f,.08f,-.28f,.18f);
                case 'p':return new Key(Motion.Pounce,ms,1.87f,.82f,.61f,-.23f,.31f);
                case 'a':return new Key(Motion.Ram,ms,2.03f,.17f,.04f,-.27f,-.14f);
                case 'q':return new Key(Motion.Scoop,ms,2.02f,-.51f,.05f,-.4f,-.18f);
                case 'e':return new Key(Motion.Sink,ms,1.87f,.61f,.03f,-.54f,.25f);
                case 'x':return new Key(Motion.Scuttle,ms,2.07f,-1.34f,0,-.19f,-.21f);
                case 'n':return new Key(Motion.Snap,ms,1.81f,-.24f,0,-.19f,.11f);
                case 'v':return new Key(Motion.Vault,ms,2.02f,-.92f,1.02f,-.28f,-.34f);
                case 'y':return new Key(Motion.Wing,ms,2.22f,1.12f,.38f,-.14f,.39f);
                case 'k':return new Key(Motion.Skim,ms,2.09f,-1.22f,.07f,-.18f,-.39f);
                case 'd':return new Key(Motion.Dive,ms,1.94f,.67f,.92f,-.16f,.32f);
                default:throw new System.ArgumentException("Unrecognized gesture");
            }
        }
        static readonly Field[] fields={Field.Echo,Field.Wake,Field.Ring,Field.Core,Field.Slag,Field.Fork,Field.Cross,Field.Turn,Field.Dart,Field.Lob};
        Key Read(Form f,int beat,int phase){
            int mask=1<<beat;
            char c=f.beats[beat];
            bool field=c<='9',hold=(f.held&mask)!=0,snap=(f.snap&mask)!=0;
            bool heavy=c=='o'||c=='m'||c=='z'||c=='e'||c=='v'||c=='g';
            int ms=beat==0?756:504;
            ms+=heavy?116:field?85:c=='b'||c=='n'||c=='t'?-47:0;
            ms+=(rig*23+selection*43+beat*29)%69-34;
            ms-=level*6+phase*23;
            if(hold)ms+=beat==0?264:224;
            if(snap)ms-=87;
            if(beat>=2&&beat%3==0)ms+=110;
            int minimum=beat==0?580:field?520:Plant(beat)?505:level>=10&&phase==2?355:402;
            ms=Mathf.Max(minimum,ms);
            if(field)return new Key(fields[c-'0'],Mathf.Max(c=='9'?750:c=='8'?640:0,ms));
            return Physical(c,ms);
        }
        public Key key;
        public bool active;
        public float push;
        int mirror;
        Vector3 bend;
        public static int Count(int rig,int chapter){
            return Mathf.Min(sequences[rig].Length,chapter+1+(rig==14&&chapter==2?1:0));
        }
        public static bool Reacquire(int rig,int step){
            return step>0 && (rig==11&&step==2||rig==14&&step==3||rig==16&&step==2||
                rig==18||rig==23||rig==25&&step==2||rig==27&&step==2||rig==28&&step==2||rig==29&&step==2);
        }
        public static bool FieldAllows(int design,bool field){return !field||design==14;}
        public static bool MayBegin(int turn,int next,bool broken,bool together,bool prelude,bool bridge,float distance){
            return !broken&&!together&&!prelude&&!bridge&&turn>=next&&distance<=6.85f&&distance>=.85f;
        }
        static float Smooth(float a){a=Mathf.Clamp01(a);return a*a*(3-2*a);}
        public void Begin(int id,bool veil,int sign,Vector3 feet,Vector3 target){
            selection=0;active=true;rig=veil?30:id;mirror=sign;mark=target;mark.y=feet.y;source=feet;
            bearing=(mark-source).normalized;
            if(bearing.sqrMagnitude<.5f)bearing=Vector3.forward;
        }
        public bool Prepare(StrikePlan plan,int beat,int chapter,Vector3 feet,Vector3 hero) {
            int n=Length(rig,chapter,selection);
            if(!active||beat<0||beat>=n)return false;
            key=selection==0?sequences[rig][beat]:Read(library[rig].list[selection],beat,chapter);start=feet;
            if(Plant(beat)){
                mark=hero;mark.y=feet.y;
                if((mark-start).sqrMagnitude>.09f)bearing=(mark-start).normalized;
            }
            Vector3 delta=mark-start;delta.y=0;
            float range=delta.magnitude;
            Vector3 f=range>.08f?delta.normalized:bearing;
            Vector3 s=new Vector3(f.z,0,-f.x)*mirror;
            bool contact=key.field==Field.None;
            if(contact&&(range>6.85f||range<.55f))return false;
            hand=beat%2==0?mirror:-mirror;
            if(rig==1)hand=1;
            if(rig==5)hand=beat%2==0?1:-1;
            // End within the genuine rig's reach. A lateral arc ends on a
            // tangent, so the wind-up and the follow-through have weight.
            float side=key.bend*Mathf.Clamp01(range/2.85f);
            float advance=contact?Mathf.Max(0f,range-key.reach):0f;
            end=start+f*advance+s*(side*.31f);
            bend=s*side;
            push=(end-start).magnitude;
            float sweep=push+Mathf.Abs(side)*1.45f;
            plan.Set(Move.Point,0,chapter,end,mark,3,hand);
            plan.beat=beat;plan.count=0;plan.melee=contact;
            float clock=Mathf.Max(key.seconds,.295f+sweep/11f);
            // Slower openings and full recoveries. No inherited parry stun
            // can lock a player into an untelegraphed second hit.
            float rest=beat+1==n?(key.seconds>.94f?1.07f:.89f):.285f;
            int rate=beat==0?3390:beat+1==n?4100:2880;
            if(selection!=0){
                bool last=beat+1==n;
                // A fresh plant is readable for at least half a second. A
                // committed quick return only follows the locked last mark.
                if(last)rest=n>=4?1.05f:key.seconds>.89f?.88f:.65f;
                else rest=beat%3==2?.317f:level>=10&&chapter==2?.181f:level>=5?.206f:.233f;
                if(!last&&!contact)rest=Mathf.Max(rest,.245f);
                rate=last?(n>1?3950:key.seconds>=.89f?4490:3590):
                    n>=6?1650:n>=4?2080:2690;
                if(!contact)rate=rate*86/100;
            }
            plan.Timing(key.motion,clock,rate,rest,n);
            plan.windup=contact?Mathf.Clamp((key.seconds-.8f)*.42f,-.08f,.105f):0f;
            if(contact){
                float width=key.motion==Motion.Thrust||key.motion==Motion.Lunge||key.motion==Motion.Snap?27:
                      key.motion==Motion.Spin||key.motion==Motion.Wing||key.motion==Motion.Sweep?78:48;
                plan.Arc(end,0,3.28f,width);
                return true;
            }
            Vector3 sideAxis=new Vector3(bearing.z,0,-bearing.x)*mirror;
            switch(key.field){
                // Missile impact only. Neither flight trail nor launch socket
                // damages the player. The falling shot has the wider burst.
                case Field.Dart:plan.Disc(mark,.88f);break;
                case Field.Lob:plan.Disc(mark,1.28f);break;
                case Field.Echo:plan.Disc(mark,1.48f);break;
                case Field.Ring:plan.Disc(end,4.65f,2.51f);break;
                case Field.Core:plan.Disc(end,2.42f);break;
                case Field.Wake:plan.Strip(source-bearing*.35f,mark+bearing*1.80f,.86f);break;
                case Field.Fork:case Field.Slag:
                    for(int j=-1;j<=1;j+=2){
                        Vector3 off=sideAxis*j;
                        if(key.field==Field.Slag)plan.Strip(end+off*1.53f,mark+off*1.53f+bearing*2.95f,.79f);
                        else plan.Strip(mark-bearing*2f+off*.98f,mark+bearing*3.55f+off*2.57f,.58f);
                    }
                    break;
                case Field.Cross:case Field.Turn:
                    Vector3 a=key.field==Field.Turn?(bearing+sideAxis).normalized:bearing;
                    Vector3 b=new Vector3(a.z,0,-a.x);
                    plan.Strip(mark-a*3.48f,mark+a*3.48f,.58f);
                    plan.Strip(mark-b*3.48f,mark+b*3.48f,.58f);
                    break;
            }
            return plan.count>0;
        }
        float Progress(float a){
            float wait=Mathf.Clamp(.33f+.62f*(key.seconds-.77f)-push*.028f,.13f,.59f);
            if(selection!=0&&push>2.5f)wait=Mathf.Min(wait,.22f);
            return Smooth((a-wait)/(.965f-wait));
        }
        public Vector3 At(float a){
            float t=Progress(a);
            return start+(end-start)*t+bend*(4*t*(1-t));
        }
        public bool OnCourse(Vector3 actual,float progress) {
            Vector3 missed=actual-At(progress);
            return Mathf.Abs(missed.y)<.72f && missed.x*missed.x+missed.z*missed.z<.28f*.28f;
        }
        // Change the silhouette during anticipation, then hand the striking
        // wrist back to the calibrated socket solver at exact contact.
        public void Pose(CombatStrokes strokes,StrikePlan p,float t,float scale){
            if(!active||t<=0||t>=p.warning||!p.melee)return;
            float a=t/p.warning,v=Progress(a),flight=4*v*(1-v);
            float gather=Smooth(a/.29f)*(1-Smooth(v*2f));
            float sway=flight*key.bank*mirror;
            int root=rig==30?16:0;
            var k=strokes.keys[root];
            if(k.weight<=0)return;
            float lean=p.motion==Motion.Ram||p.motion==Motion.Rush?18f:p.motion==Motion.Dive?23f:
                       p.motion==Motion.Pounce||p.motion==Motion.Vault?-17f:7f;
            k.angles+=new Vector3(flight*(lean+v*key.lift*21f)+key.dip*gather*27f,-sway*42f,sway*36f);
            k.offset.y+=(flight*key.lift+gather*key.dip)/Mathf.Max(.1f,scale);
            strokes.keys[root]=k;
        }
    }
}
