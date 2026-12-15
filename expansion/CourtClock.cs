namespace Ire
{
    // One clock per pair, shared only by the two actors in the same room.
    // Both LateUpdates can sample it. Neither frame order nor hit interruptions
    // can double the rate or change whose ten-second window is running.
    public sealed class CourtClock
    {
        int last=-1;
        double elapsed;
        public int Stage {get{return elapsed<10?0:elapsed<20?1:2;}}
        public float Remaining {get{return (float)((Stage+1)*10-elapsed);}}
        public void Advance(int frame,float dt,bool playing){
            if(last==frame||!playing||dt<=0)return;
            last=frame;
            elapsed=(elapsed+dt)%30;
            // Snap only sub-millisecond float drift at exact frame boundaries.
            if(elapsed>29.99999)elapsed=0;
            else if(elapsed>19.99999&&elapsed<20)elapsed=20;
            else if(elapsed>9.99999&&elapsed<10)elapsed=10;
        }
        public bool Frozen(bool veil,bool paired){
            return paired && Stage==(veil?0:1);
        }
        public static int Slot(int turn,bool veil){return 2*turn+(veil?1:0);}
        public static float Separate(float windup,float otherRemaining){
            // Two visible swings can overlap but never land on the same roll.
            // Extend only the new windup. Do not move an existing target.
            const float gap=.55f;
            if(otherRemaining>0 && System.Math.Abs(windup-otherRemaining)<gap)
                return otherRemaining+gap;
            return windup;
        }
    }
}
