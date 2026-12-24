namespace Ire
{
    // One entry per weapon lineage, including retired drops and the solo
    // workshop blade. Never infer the effect from a localized display name.
    public static partial class Relics
    {
        public struct Strike
        {
            public float life,enemy,energy,gap,sinceHurt,sinceCrit,sinceCombo;
            public int chain,ordinal;
            public bool critical,combo,ailing,staggered,switched;
        }

        // The same branch supplies the explanation and the actual bonus.
        // Values in basis points. No random rolls or extra hit events.
        public static int Invoke(int root,Strike s,out string text)
        {
            switch(root){
            case 3026160: text="Kiln door   +7% for 3s after taking a hit"; return s.sinceHurt<=3?700:0;
            case 3026200: text="Thunderhead   +5% each third hit, +8% each ninth"; return s.ordinal%9==0?800:s.ordinal%3==0?500:0;
            case 3026240: text="Ash oath   +6% below 50% life"; return s.life<.50f?600:0;
            case 3026320: text="Hot iron   +7% against the first 30% of enemy life"; return s.enemy>.70f?700:0;
            case 3046160: text="Black sun   +6% while stamina is below 45%"; return s.energy<.45f?600:0;
            case 3046200: text="Impact   +8% on the first blow after a 2s pause"; return s.gap>=2?800:0;
            case 3046240: text="Half moon   +5% when enemy life is 25-75%"; return s.enemy>=.25f&&s.enemy<=.75f?500:0;
            case 3046320: text="Twinned ward   +5% on even hits against one foe"; return s.chain%2==0?500:0;
            case 3046360: text="Halo   +7% on a new target or a critical hit"; return s.switched||s.critical?700:0;
            case 3048000: text="Eventide   +9% below 35% enemy life"; return s.enemy<.35f?900:0;
            case 3048040: text="Lost time   +8% for 2s after a critical hit"; return s.sinceCrit<=2?800:0;
            case 3048080: text="Spindle   +6% on hits 3-5 of each five"; return (s.ordinal-1)%5>=2?600:0;
            case 3048120: text="Daybreak   +7% above 80% or below 25% enemy life"; return s.enemy>.80f||s.enemy<.25f?700:0;
            case 3126400: text="Sovereign   +5% above 80% life"; return s.life>.80f?500:0;
            case 3127200: text="Rising tide   +1% per fast chain hit, up to 5%"; return 100*System.Math.Min(5,s.chain);
            case 3128000: text="Gate watch   +6% while stamina exceeds 70%"; return s.energy>.70f?600:0;
            case 3128800: text="Blood scent   +6% if your life % exceeds the foe's"; return s.life>s.enemy?600:0;
            case 3129600: text="Fumes   +7% vs afflicted foes, +2% otherwise"; return s.ailing?700:200;
            case 3132000: text="Bell toll   +8% on staggered foes or every fourth hit"; return s.staggered||s.ordinal%4==0?800:0;
            case 3132400: text="Aftershock   +9% on staggered foes or super combos"; return s.staggered||s.combo?900:0;
            case 3132800: text="Watchpost   +5% after 5s without taking a hit"; return s.sinceHurt>=5?500:0;
            case 3133200: text="Sentinel   +7% at full life or for 2s after a hit taken"; return s.life>=1||s.sinceHurt<=2?700:0;
            case 3133600: text="Nightfall   +6% when enemy life is below half"; return s.enemy<.5f?600:0;
            case 3134000: text="Sunset   +8% for 4s after a super combo"; return s.sinceCombo<=4?800:0;
            case 3134400: text="Death knell   +8% on critical hits"; return s.critical?800:0;
            case 3134440: text="Grasp   +6% on chain hits two and three"; return s.chain==2||s.chain==3?600:0;
            case 3134480: text="Pale reach   +6% when your life % trails the foe's"; return s.life<s.enemy?600:0;
            case 3134520: text="Widow   +5% on odd hits in a chain"; return s.chain%2==1?500:0;
            case 3134800: text="Requiem   +9% on crits or below 30% own life"; return s.critical||s.life<.30f?900:0;
            case 3134840: text="Undertaker   +7% from chain hit four onward"; return s.chain>=4?700:0;
            case 3134880: text="Ferryman   +8% while either fighter is below 30%"; return System.Math.Min(s.life,s.enemy)<.30f?800:0;
            case 3134920: text="Double toll   +8% on hits four and five of each five"; return (s.ordinal-1)%5>=3?800:0;
            case 3138800: text="Stone oath   +7% on a super combo or a chain opener"; return s.combo||s.chain==1?700:0;
            case 3139200: text="Fault line   +9% on a crit or each third chain hit"; return s.critical||s.chain%3==0?900:0;
            case 3230000: text="Gravebind   +7% on ailing foes at half life or less"; return s.ailing&&s.enemy<=.5f?700:0;
            case 3230040: text="Kindle   +6% on the next strike after a 1-2s pause"; return s.gap>=1&&s.gap<=2?600:0;
            case 3230080: text="Snap   +6% on every third fast chain hit"; return s.chain>0&&s.chain%3==0?600:0;
            case 3230120: text="Carrion   +6% on ailing foes from chain hit two"; return s.ailing&&s.chain>=2?600:0;
            case 3230160: text="Static   +6% for 2s after a crit at over 40% stamina"; return s.sinceCrit<=2&&s.energy>.4f?600:0;
            case 3230200: text="Reed   +7% for 2s after a hit taken below half life"; return s.sinceHurt<=2&&s.life<.5f?700:0;
            case 3230240: text="Forge   +8% on stagger or below 30% stamina"; return s.staggered||s.energy<.3f?800:0;
            case 3230280: text="Tempest   +8% after a hit taken for 2s or on a crit"; return s.sinceHurt<=2||s.critical?800:0;
            case 3230320: text="Cinder   +8% on ailing foes above half stamina"; return s.ailing&&s.energy>.5f?800:0;
            case 3230360: text="Thunder   +8% on chain hits two and five"; return s.chain==2||s.chain==5?800:0;
            default: text=""; return 0;
            }
        }

        public static int Suit(int index,int slot,int key)
        {
            if(slot<0||slot>4)return 0;
            if(index>=3200501&&index<=3200930&&(index-3200500)/100==slot)return 3200500;
            if(key<=0)return 0;
            if(index>=3230400 && index<3231600)return key-40*slot;
            if(index>=3120000 && index<3150000)return key-40*slot;
            if(index>=3000000 && index<3090000){
                int depth=(index-3000000)/20000;
                int piece=((index-3000000)%2000)/40;
                return 3000000+depth*100+piece-slot;
            }
            if(key==56200||key==56600||key==57100)return 0; // standalone helms
            return key-(key>=180000?1:5000)*slot;
        }

        public static int Boost(int passive,bool full,int rank){
            return System.Math.Min(1400,passive+100*System.Math.Min(3,rank)+(full?200:0));
        }
        public static int Ward(int pairs,bool full,int ranks){
            return (full?500:200*System.Math.Min(2,pairs))+25*System.Math.Min(15,ranks);
        }
    }
}
