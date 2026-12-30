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

        // Only original expansion actors in IV-VI use these contact weights.
        // Leave fast returns, phase mechanics and already-heavy attacks alone.
        // The per-player health and overlapping-hit limits still apply afterwards.
        public static int CommittedRate(int actor,int rate,int beat,int count,int phase,float warning,bool signature){
            int basis=ImpactRate(actor,rate,beat,count,phase,warning,signature);
            int power=DrawnRate(actor,basis,beat,count,warning,signature);
            if(signature || power<1500 || power>=7000 || warning<.5f || count<1)return power;
            // Only the 16 authored Rift forms. Raise the weaker ordinary swings,
            // with less on strings and a smooth taper near the heavy-hit ceiling.
            int gain;
            switch(actor){
            case 181000:gain=30;break;
            case 181001:gain=26;break;
            case 181002:case 181004:gain=18;break;
            case 181003:case 181007:case 181009:gain=24;break;
            case 181005:gain=46;break;
            case 181006:gain=45;break;
            case 181008:gain=38;break;
            case 181010:gain=55;break;
            case 181011:gain=52;break;
            case 181012:gain=23;break; // Crown
            case 181018:gain=30;break; // Veil
            case 181013:gain=43;break;
            case 181014:gain=62;break;
            default:return power;
            }
            if(warning<.60f)gain=gain*2/3;
            if(count>=3 && beat+1<count)gain=gain*2/3;
            return power+System.Math.Min((power*gain+50)/100,(7000-power)*9/10);
        }

        // World bounty XII. An aimed thrust can be punished or parried.
        // Keep unmarked hits, fast returns and the lure at their original rates.
        public static int HunterRate(int actor,int rate,int beat,int count,float warning,bool signature){
            if(actor!=182912 || signature || rate<1500 || rate>=7000 || warning<.5f || count<1)return rate;
            int gain=warning<.60f?20:beat+1==count?45:39;
            return rate+System.Math.Min((rate*gain+50)/100,(7000-rate)*2/3);
        }

        // Original separate windup adjustment. Kept as a baseline for timing tests.
        public static int DrawnRate(int actor,int basis,int beat,int count,float warning,bool signature){
            if(signature || basis<1500 || basis>=7000 || warning<.5f || count<1)return basis;
            int gain;
            switch(actor){
            case 181000: gain=42;break; // Neris
            case 181001: gain=36;break;
            case 181002: gain=21;break;
            case 181003: gain=39;break;
            case 181004: gain=27;break;
            case 181005: gain=48;break;
            case 181006: gain=43;break;
            case 181007: gain=26;break;
            case 181008: gain=34;break;
            case 181009: gain=28;break;
            case 181010: gain=46;break;
            case 181011: gain=44;break;
            case 181012: case 181018: gain=18;break; // shared room
            case 181013: gain=35;break;
            case 181014: gain=48;break;
            default:return basis;
            }
            if(warning<.60f)gain/=2;
            if(count>=3 && beat+1<count)gain=gain*2/3;
            // Flatten the curve near the old heavy-hit range without inverting it.
            int extra=(basis*gain+50)/100;
            return basis+System.Math.Min(extra,(7000-basis)*2/3);
        }

        // Light follows the moving hand and marks the committed aim, with
        // no change to the hit clock, retargeting or recovery.
        public static float TellLead(float warning,bool melee){
            return System.Math.Min(warning,melee?.53f:.66f);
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
