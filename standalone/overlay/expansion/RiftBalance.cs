namespace Ire
{
    public static class RiftBalance
    {
        // Recovery is a fraction of the white bar per second, after grace.
        // Paired fights already tax the player's uptime. Keep their base drain.
        public static float Recovery(int actor){
            switch(actor){
            case 181000: return .055f; // Neris
            case 181001: return .070f;
            case 181002: return .050f;
            case 181003: return .075f;
            case 181004: return .060f;
            case 181005: return .070f;
            case 181006: return .085f;
            case 181007: return .055f;
            case 181008: return .080f;
            case 181009: return .060f;
            case 181010: return .080f;
            case 181011: return .090f;
            case 181013: return .075f;
            case 181014: return .070f;
            default: return .065f;
            }
        }

        // The cue includes all timing adjustments. Never boost a quick
        // follow-up or a setup hit, and leave persistent zone damage alone.
        public static int ImpactRate(int actor,int rate,int beat,int count,int phase,float warning,bool signature){
            if(!signature)rate=Finisher(actor,rate,beat,count,phase);
            if(warning<.75f || beat+1!=count || count<1 || rate<3800)return rate;
            int pct;
            switch(actor){
            case 181000: pct=28;break;
            case 181001: pct=25;break;
            case 181002: pct=6;break;
            case 181003: pct=25;break;
            case 181004: pct=32;break;
            case 181005: pct=36;break;
            case 181006: pct=25;break;
            case 181007: pct=10;break;
            case 181008: pct=37;break;
            case 181009: pct=6;break;
            case 181010: pct=31;break;
            case 181011: pct=31;break;
            case 181018: pct=18;break;
            case 181013: pct=32;break;
            case 181014: pct=45;break;
            default:return rate;
            }
            if(phase==0)pct/=2;
            return (rate*(100+pct)+50)/100;
        }

        public static int Finisher(int actor,int rate,int beat,int count,int phase){
            if(count<3 || beat+1!=count || rate<=0 || rate>=5500)return rate;
            // Budget in the original strike's units, before physical conversion.
            // Already heavy contacts and persistent hazards keep their own power.
            int pct=actor==181004 ? 8 : (actor==181010 && phase>0 ? 6 : 0);
            int adjusted=(rate*(100+pct)+50)/100;
            return adjusted>5500 ? 5500 : adjusted;
        }
    }
}
