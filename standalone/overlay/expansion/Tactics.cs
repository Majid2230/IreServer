using UnityEngine;
using Move=Ire.StrikePlan.Move;

namespace Ire
{
    // Pick from remaining cards in response to the last exchange.
    // The phase opener and each warden's first attack stay in place.
    // Interrupted moves return to the end of their own warden’s list.
    public sealed class Tactics
    {
        public enum Intent { Neutral, Retreat, Pressure, FlankLeft, FlankRight, Camp }
        readonly Move[] cards=new Move[38];
        int level=-1;
        int design=-1,phase=-1,first,size,stride,position,pick;
        Vector3 previous,bearing;
        int deferred=-1;
        int family=-1,streak;
        Move actual;
        Intent lastRead,observed;
        int repeats;
        static int Family(Move m){return StrikePlan.CloseMove(m)?0:StrikePlan.FarMove(m)?1:2;}
        // Evaluate the authored opener against the last observed bearing.
        // Score a possible flank from the previous turn only. Once a beat
        // starts, its contact zone cannot follow movement or a dodge.
        readonly StrikePlan probe=new StrikePlan();
        int lastShape=-1,lastTempo,lastLength;
        int hand;
        static int Shape(StrikePlan p){
            if(p.melee)return p.zones[0].Lane?0:1;
            var z=p.zones[0];
            return p.spell!=StrikePlan.Spell.None?8+(int)p.spell:
                z.Lane?p.count>1?2:3:z.inner>0?4:z.halfAngle<180?5:p.count>1?6:7;
        }
        static int Tempo(StrikePlan p){
            return p.warning>=1.22f||p.windup>=.06f?1:p.warning<=.96f||p.windup<-.08f?-1:0;
        }
        void Preview(Move m){
            probe.SetFor(design,design==12&&position%2==1,m,0,phase,
                         Vector3.zero,bearing,3.42f,hand);
        }
        int Score(Move m,Intent context){
            int weight=Weight(m,context);
            // Offer the new set early when the range fits. Avoid wearing
            // out the player with two long strings in succession.
            if(m>=Move.LanternFord&&position<6*stride)weight+=3;
            Preview(m);
            int shape=Shape(probe),pace=Tempo(probe);
            if(lastLength>=4&&probe.beats>=4)weight-=10;
            if(Family(m)==family)weight-=streak>=2?12:1;
            if(shape==lastShape)weight-=4;
            // Prefer the rig's real contact cards when the hero actually is
            // within reach. Keep phase leads, warden parity and deck variety.
            if(probe.melee&&bearing.sqrMagnitude<=11.56f&&family!=0)
                weight+=6;
            if(!probe.melee&&family!=0&&streak>=2)weight-=6;
            if(pace*lastTempo<0)weight+=2;
            if(context==Intent.Neutral)return weight;
            bool inReach=probe.Hits(bearing);
            if(inReach)weight+=context==Intent.Camp?4:2;
            else if(probe.melee && context==Intent.Retreat)weight-=4;
            if(context==Intent.FlankLeft||context==Intent.FlankRight){
                float sign=context==Intent.FlankLeft?-1:1;
                Vector3 lateral=new Vector3(bearing.z,0,-bearing.x).normalized*sign;
                if(probe.Hits(bearing+lateral*1.72f))weight+=4;
            }
            // Recognise a repeated exit only after two completed turns.
            // Prefer a counter that leaves a different lane open. Do not
            // change the selected card's geometry, target lock or parry.
            if(context==lastRead && repeats>0){
                Vector3 back=bearing.normalized*2.48f;
                Vector3 right=new Vector3(back.z,0,-back.x);
                Vector3 exit=context==Intent.FlankLeft?right*(-1f):
                    context==Intent.FlankRight?right:context==Intent.Retreat?back:Vector3.zero;
                if(exit.sqrMagnitude>.1f && probe.Hits(bearing+exit) &&
                   (!probe.Hits(bearing+right)||!probe.Hits(bearing-right)||!probe.Hits(bearing+back)))
                    weight+=level>=7?6:4;
            }
            // Returning to the same spot invites an aimed delayed finish.
            if(context==Intent.Camp && probe.ReaimNext())weight+=2;
            if(context==Intent.Pressure && probe.melee && pace<0)weight++;
            return weight;
        }
        public void Interrupt(){
            if(size<1 || position<0 || position>=size)return;
            // Move the missed string to the back of the remaining cards,
            // without changing whose turn it is in the two-warden duel.
            deferred=(int)cards[pick];
            Move interrupted=cards[pick];
            int j=pick;
            for(;j+stride<size;j+=stride)cards[j]=cards[j+stride];
            cards[j]=interrupted;
        }
        public static int Count(int id,int stage){
            return StrikePlan.Deck(id,stage);
        }
        public void Reset(){design=phase=deferred=-1;previous=Vector3.zero;family=lastShape=-1;lastTempo=lastLength=streak=repeats=0;lastRead=Intent.Neutral;}
        public static Intent Read(Vector3 now,Vector3 last,float standing){
            now.y=last.y=0;
            float distance=now.magnitude;
            bool known=last.sqrMagnitude>.01f;
            if(distance>5.65f || (known&&distance-last.magnitude>1.18f))return Intent.Retreat;
            if(known){
                var flank=Vector3.Dot(now,new Vector3(last.z,0,-last.x).normalized);
                if(Mathf.Abs(flank)>1.04f)return flank>0?Intent.FlankRight:Intent.FlankLeft;
            }
            if(standing>=1.85f)return Intent.Camp;
            if(distance<2.27f || (known&&last.magnitude-distance>1.12f))return Intent.Pressure;
            return Intent.Neutral;
        }
        static int Weight(Move m,Intent context){
            if(context==Intent.FlankLeft && m==Move.Rake || context==Intent.FlankRight && m==Move.Reverse)return 5;
            if(StrikePlan.CloseMove(m))return context==Intent.Pressure?7:context==Intent.Retreat?-6:context==Intent.Camp?3:1;
            if(StrikePlan.FarMove(m))return context==Intent.Retreat?7:context==Intent.Pressure?-2:context==Intent.Camp?4:1;
            if(context==Intent.Neutral)return 0;
            switch(m){
                case Move.Kiln:
                case Move.Eclipse:
                    return context==Intent.Pressure?4:context==Intent.Retreat?-2:0;
                case Move.Wake:case Move.Salt:case Move.Trail:
                case Move.Forge:case Move.Undertow:case Move.Return:
                    return context==Intent.Retreat?4:context==Intent.Camp?2:0;
                case Move.Drum:case Move.Icefall:case Move.Clutch:case Move.Cinders:
                case Move.Mourner:case Move.Snare:case Move.Trine:
                    return context==Intent.Camp?4:context==Intent.Retreat?3:1;
                case Move.Pincer:case Move.Crown:case Move.Sundial:case Move.Vow:
                case Move.Veil:case Move.Sluice:case Move.Sparks:case Move.UndertowFan:
                    return context==Intent.FlankLeft||context==Intent.FlankRight?3:0;
                case Move.Bilge:case Move.IronMark:case Move.BiteDown:
                case Move.LowHunt:case Move.RivetRain:case Move.Unwedding:
                case Move.BoneBeach:case Move.CourtOrder:case Move.BlackClaw:
                case Move.MoltenRun:case Move.Crenel:case Move.KingsBench:
                    return context==Intent.Pressure?4:1;
                case Move.Contrail:case Move.Slipstream:case Move.LeadLine:
                case Move.Pyre:case Move.SmokeTongue:case Move.Torchlight:
                case Move.CinderCut:case Move.Telescope:case Move.ColdFront:
                case Move.Fletching:case Move.BoarRush:
                case Move.Dredge:case Move.BlackScepter:case Move.HorizonFire:
                    return context==Intent.Retreat?5:1;
                case Move.Undercurrent:case Move.Capsize:case Move.Mirage:
                case Move.Firebreak:case Move.BlueVow:case Move.NeedleRain:
                case Move.Burial:case Move.Corona:case Move.Train:
                case Move.LanternChain:case Move.RedShift:
                    return context==Intent.Camp?4:1;
                default:return 1;
            }
        }
        public Move Choose(int id,int chapter,int turn,bool veil,Vector3 delta,float standing){
            return Choose(id,chapter,turn,veil,delta,standing,StrikePlan.Difficulty(id,181101));
        }
        public Move Choose(int id,int chapter,int turn,bool veil,Vector3 delta,float standing,int difficulty){
            int n=StrikePlan.Deck(id,chapter,difficulty),start=turn-turn%n;
            if(design!=id || phase!=chapter || first!=start || level!=difficulty){
                level=difficulty;
                deferred=-1;
                if(design!=id){previous=Vector3.zero;family=lastShape=-1;lastTempo=lastLength=streak=repeats=0;lastRead=Intent.Neutral;}
                first=start;design=id;phase=chapter;size=n;stride=id==12?2:1;
                for(int i=0;i<n;i++)cards[i]=StrikePlan.Select(id,chapter,i,difficulty);
            }
            bearing=delta;bearing.y=0;
            hand=(turn+chapter)%2==0?1:-1;
            observed=Read(delta,previous,standing);
            int local=turn-first;
            pick=position=id==12?(local/2)*2+(veil?1:0):local;
            // On a fresh stage, show the newly unlocked sequences before
            // older range counters can compete with them. In later loops
            // read the player immediately after the opener.
            if(position<stride || (start==0&&chapter>0&&position<2*stride))return actual=cards[position];
            var intent=observed;
            int best=Score(cards[position],intent);
            int scan=3+difficulty/4+chapter;
            if(intent!=Intent.Neutral && intent==lastRead && repeats>0)scan+=2;
            if(intent==Intent.Retreat || intent==Intent.Pressure)scan+=2;
            for(int j=position+stride;j<size && j<=position+scan*stride;j+=stride){
                if((int)cards[j]==deferred)continue;
                int quality=Score(cards[j],intent);
                if(quality>best){pick=j;best=quality;}
            }
            return actual=cards[pick];
        }
        // A range tag can also describe a deliberate safe eye. Do not choose
        // it as a pursuit if a retreating player can stand still through all
        // beats. This is a dry run at the opening snapshot, not live tracking.
        public bool CanReach(Move m){
            Preview(m);
            int beats=probe.beats;
            for(int k=0;k<beats;k++){
                if(k>0)probe.SetFor(design,design==12&&position%2==1,m,k,phase,
                                    Vector3.zero,bearing,3.42f,hand);
                if(probe.Hits(bearing))return true;
            }
            return false;
        }
        public Move AtRange(int id,bool veil,int turn){
            int selected=-1,best=int.MinValue;
            for(int j=position;j<size;j+=stride){
                if(!StrikePlan.FarMove(cards[j])||!CanReach(cards[j]))continue;
                int quality=Score(cards[j],Intent.Retreat);
                if(quality>best){selected=j;best=quality;}
            }
            if(selected>=0){
                pick=selected;
                return actual=cards[pick];
            }
            // With all ranged cards spent, consume this turn as a pursuit
            // variation. Never loop indefinitely on the last close strike.
            for(int k=0;k<4;k++){
                var move=StrikePlan.PursuitMove(id,veil,turn+k*stride);
                if(CanReach(move))return actual=move;
            }
            return actual=StrikePlan.PursuitMove(id,veil,turn);
        }
        public void Complete(){
            Preview(actual);lastShape=Shape(probe);lastTempo=Tempo(probe);lastLength=probe.beats;
            repeats=observed==lastRead?repeats+1:1;
            lastRead=observed;
            previous=bearing;deferred=-1;
            int next=Family(actual);
            streak=next==family?streak+1:1;
            family=next;
            Move chosen=cards[pick];
            for(int j=pick;j>position;j-=stride)cards[j]=cards[j-stride];
            cards[position]=chosen;
        }
    }
}
