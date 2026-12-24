// Generated from 2.5.1 controller full-path IDs and native contact events.
namespace Ire {
 public struct RematchBeat {
    public float Duration,Contact,Rate,Second,Rest,RecoverAt,RecoveryRate;
    float returnRate;
    public RematchBeat(float duration,float contact,float rate,float second,float rest){
        Duration=duration; Contact=contact; Rate=rate; Second=second; Rest=rest; returnRate=.56f; RecoverAt=RecoveryRate=0f;
    }
    public RematchBeat ForActor(int id){
        var b=this;
        // Only the Western Shadow in Rift VI. Keep both native body windows
        // and the shot at 1x. Move faster only through the empty frames.
        if(id==183547 && Second>0f)b.returnRate=1.12f;
        return b;
    }
    // Some combinations skip part of the clip on entry. Keep the
    // original minimum reaction budget on these shorter approaches.
    public RematchBeat Enter(float elapsed){
        var b=this;
        if(Rate>0f && Rate!=1f && elapsed>=0f && elapsed<Contact-.105f) {
            float available=(Contact-elapsed-.105f)/(.785f-.105f);
            if(available<Rate)b.Rate=System.Math.Max(.42f,available);
        }
        return b;
    }
    public float StepRate(float elapsed,bool blending){
        float speed=Speed(elapsed);
        return blending && speed>1f?1f:speed;
    }
    // Play at the original rate from just before the native contact onward.
    // The twin cut opens a pocket between EndBodyAction and the next swing.
    public float Speed(float elapsed){
        if(elapsed < Contact-.105f) return Rate;
        if(Second>0f && elapsed>=Rest && elapsed<Second-.10f)return returnRate;
        if(RecoverAt>0f && elapsed>=RecoverAt && elapsed<Duration-.13f)return RecoveryRate;
        return 1f;
    }
 }
 public static class RematchScore {
    public static int Family(int id) {
        switch(id) {
        case 183505: case 184062: case 184093: case 184122: return 505;
        case 183506: case 184053: case 184272: case 184303: case 184323: case 184332: case 184342: case 184372: return 506;
        case 183507: case 184164: case 184172: case 184193: case 184212: case 184234: return 507;
        case 183510: case 184082: case 184102: case 184132: return 510;
        case 183511: return 511;
        case 183512: return 512;
        case 183513: return 513;
        case 183525: case 184582: return 525;
        case 183526: case 184142: return 526;
        case 183527: case 184402: case 184422: case 184463: case 184473: case 184482: return 527;
        case 183531: return 531;
        case 183532: case 184252: return 532;
        case 183545: case 184573: return 545;
        case 183546: case 184392: case 184572: return 546;
        case 183547: case 184522: case 184552: case 184564: case 184622: return 547;
        case 183548: case 184603: return 548;
        case 183590: case 184602: return 590;
        case 183591: case 184284: case 184292: case 184312: case 184333: case 184362: case 184583: return 591;
        case 183592: case 184022: case 184052: return 592;
        case 183593: case 184162: case 184173: case 184182: case 184222: case 184233: case 184242: return 593;
        case 184512: case 184523: case 184533: case 184562: return 601;
        case 184623: return 602;
        default:return 0;
        }
    }
    public static RematchBeat Plan(int family,int state){
        switch(family){
        case 505: // Rifthound
            switch(state){
            case 957770038:return new RematchBeat(5.16667f,1.97134f,0.81f,0.0f,0.0f); // Skill4
            case 1309759904:return new RematchBeat(6.5f,2.1125f,0.81f,0.0f,0.0f); // Skill5
            case -1485636459:return new RematchBeat(4.4f,1.00984f,1.11f,0.0f,0.0f); // Skill3
            case -1176119011:return new RematchBeat(4.16667f,1.51596f,0.81f,0.0f,0.0f); // Attack_1_1
            case 552372391:return new RematchBeat(4.4f,1.32194f,1.11f,0.0f,0.0f); // Attack_1_2
            }
            break;
        case 506: // ShadowSoldier
            switch(state){
            case -1485636459:return new RematchBeat(6.0f,2.16f,1.11f,0.0f,0.0f); // Skill3
            case 957770038:return new RematchBeat(4.33333f,0.975f,0.81f,0.0f,0.0f); // Skill4
            case -686290918:return new RematchBeat(3.63333f,1.01733f,1.11f,0.0f,0.0f); // Skill6
            case -1150098905:return new RematchBeat(3.0f,0.9f,0.81f,0.0f,0.0f); // Attack_1
            }
            break;
        case 507: // Faint
            switch(state){
            case -797586429:return new RematchBeat(7.40001f,1.73774f,1.11f,0.0f,0.0f); // Skill2
            case -1485636459:return new RematchBeat(6.73333f,3.06064f,0.81f,0.0f,0.0f); // Skill3
            case -686290918:return new RematchBeat(8.88334f,1.38518f,0.81f,0.0f,0.0f); // Skill6
            case -504847919:return new RematchBeat(7.11667f,2.51617f,1.11f,0.0f,0.0f); // Attack_01_1
            }
            break;
        case 510: // Santa
            switch(state){
            case 1232903609:return new RematchBeat(4.16667f,1.13433f,0.81f,0.0f,0.0f); // Skill1
            case -1485636459:return new RematchBeat(4.26667f,0.99388f,1.11f,0.0f,0.0f); // Skill3
            case 957770038:return new RematchBeat(5.33333f,1.92f,0.81f,0.0f,0.0f); // Skill4
            }
            break;
        case 511: // Dainn
            switch(state){
            case 1232903609:return new RematchBeat(4.66667f,1.49506f,1.11f,0.0f,0.0f); // Skill1
            case -1485636459:return new RematchBeat(4.53333f,1.67017f,0.81f,0.0f,0.0f); // Skill3
            case 1309759904:return new RematchBeat(5.2f,1.52313f,1.11f,0.0f,0.0f); // Skill5
            case -475127928:return new RematchBeat(3.83333f,1.69958f,0.81f,0.0f,0.0f); // Attack_02_1
            }
            break;
        case 512: // Bloodwed
            switch(state){
            case 1232903609:return new RematchBeat(7.42424f,2.40501f,0.81f,0.0f,0.0f); // Skill1
            case -797586429:return new RematchBeat(5.15152f,1.41631f,1.11f,0.0f,0.0f); // Skill2
            case 957770038:return new RematchBeat(4.75362f,1.37299f,1.11f,0.0f,0.0f); // Skill4
            case 1309759904:return new RematchBeat(6.15385f,1.93852f,0.81f,0.0f,0.0f); // Skill5
            }
            break;
        case 513: // Kerr
            switch(state){
            case 1232903609:return new RematchBeat(6.00001f,2.34f,1.11f,0.0f,0.0f); // Skill1
            case -797586429:return new RematchBeat(5.06667f,2.69547f,0.81f,0.0f,0.0f); // Skill2
            case -1485636459:return new RematchBeat(7.66667f,5.65877f,0.81f,0.0f,0.0f); // Skill3
            case -475127928:return new RematchBeat(3.33334f,1.20324f,1.11f,0.0f,0.0f); // Attack_02_1
            }
            break;
        case 525: // Lyrius
            switch(state){
            case 1232903609:return new RematchBeat(7.91667f,3.08338f,0.81f,0.0f,0.0f); // Skill1
            case 957770038:return new RematchBeat(1.46667f,1.02353f,1.11f,0.0f,0.0f); // Skill4
            case -504847919:return new RematchBeat(3.33333f,1.06397f,0.81f,0.0f,0.0f); // Attack_01_1
            case -475127928:return new RematchBeat(2.9f,1.10217f,1.11f,0.0f,0.0f); // Attack_02_1
            }
            break;
        case 526: // Dust
            switch(state){
            case -797586429:return new RematchBeat(7.56667f,1.3104f,0.81f,0.0f,0.0f); // Skill2
            case -1485636459:return new RematchBeat(5.23334f,2.09334f,0.81f,0.0f,0.0f); // Skill3
            case 957770038:return new RematchBeat(5.03333f,1.35598f,1.11f,0.0f,0.0f); // Skill4
            case -686290918:return new RematchBeat(7.36667f,1.84167f,1.11f,0.0f,0.0f); // Skill6
            }
            break;
        case 527: // Aker
            switch(state){
            case 1309759904:return new RematchBeat(1.96667f,1.17813f,1.11f,0.0f,0.0f); // Skill5
            case 266780925:return new RematchBeat(3.66667f,0.98633f,1.11f,0.0f,0.0f); // Attack_01_3
            case -1485636459:return new RematchBeat(4.33333f,0.66517f,0.81f,0.0f,0.0f); // Skill3
            case -797586429:return new RematchBeat(3.36667f,0.67333f,0.81f,0.0f,0.0f); // Skill2
            }
            break;
        case 531: // Santa
            switch(state){
            case 1232903609:return new RematchBeat(4.16667f,1.13433f,1.16f,0.0f,0.0f); // Skill1
            case -1485636459:return new RematchBeat(4.26667f,0.99388f,0.81f,0.0f,0.0f); // Skill3
            case 957770038:return new RematchBeat(5.33333f,1.92f,1.16f,0.0f,0.0f); // Skill4
            case -504847919:return new RematchBeat(2.05882f,0.73148f,0.81f,0.0f,0.0f); // Attack_01_1
            }
            break;
        case 532: // Morgan
            switch(state){
            case 1232903609:return new RematchBeat(5.23333f,0.628f,0.81f,0.0f,0.0f); // Skill1
            case -797586429:return new RematchBeat(5.44445f,1.30667f,1.3f,0.0f,0.0f); // Skill2
            case -1485636459:return new RematchBeat(1.4f,0.0f,1.0f,0.0f,0.0f); // Skill3
            case 957770038:return new RematchBeat(3.53334f,1.76667f,0.81f,0.0f,0.0f); // Skill4
            case 1309759904:return new RematchBeat(4.15152f,1.53606f,1.0f,0.0f,0.0f); // Skill5
            case 202401278:return new RematchBeat(3.9f,0.858f,1.0f,0.0f,0.0f); // Skill3_2
            case -504847919:return new RematchBeat(4.56667f,1.32433f,1.3f,0.0f,0.0f); // Attack_01_1
            case -475127928:return new RematchBeat(4.13333f,0.33067f,1.0f,0.0f,0.0f); // Attack_02_1
            case 2028073067:return new RematchBeat(4.8f,0.096f,1.0f,0.0f,0.0f); // Attack_01_2
            case 2057784882:return new RematchBeat(3.53333f,0.67133f,1.0f,0.0f,0.0f); // Attack_02_2
            case 228621988:return new RematchBeat(3.40001f,0.204f,1.0f,0.0f,0.0f); // Attack_02_3
            case 266780925:return new RematchBeat(4.13334f,0.87222f,1.0f,0.0f,0.0f); // Attack_01_3
            case -2054380665:return new RematchBeat(5.44445f,1.30667f,1.0f,0.0f,0.0f); // Skill3_1-1
            }
            break;
        case 545: // Vidar
            switch(state){
            case -797586429:return new RematchBeat(5.33333f,3.34949f,1.16f,0.0f,0.0f); // Skill2
            case 957770038:return new RematchBeat(8.33334f,2.89584f,0.76f,0.0f,0.0f); // Skill4
            case -686290918:return new RematchBeat(4.83334f,0.91833f,1.16f,0.0f,0.0f); // Skill6
            case 1309759904:return new RematchBeat(5.03333f,1.81703f,0.76f,0.0f,0.0f); // Skill5
            }
            break;
        case 546: // DestroyerOverwatch
            switch(state){
            case -1176119011:return new RematchBeat(3.51852f,1.31944f,1.16f,0.0f,0.0f); // Attack_1_1
            case -1146919100:return new RematchBeat(5.55556f,2.55f,0.76f,0.0f,0.0f); // Attack_2_1
            case 1232903609:return new RematchBeat(3.0303f,1.17879f,1.16f,0.0f,0.0f); // Skill1
            case 957770038:return new RematchBeat(6.33333f,2.32433f,0.76f,0.0f,0.0f); // Skill4
            }
            break;
        case 547: // EasternAdvocate
            switch(state){
            case -1953170594:return new RematchBeat(5.23333f,0.785f,0.76f,1.40777f,0.967f); // Skill1-1
            case -1982708473:return new RematchBeat(4.05556f,1.03417f,1.16f,0.0f,0.0f); // Skill2-1
            case -2012205264:return new RematchBeat(5.36667f,1.932f,0.76f,0.0f,0.0f); // Skill3-1
            case -1898189349:return new RematchBeat(5.93333f,1.12733f,1.16f,0.0f,0.0f); // Skill6-1
            }
            break;
        case 548: // FalseGod
            switch(state){
            case 1232903609:return new RematchBeat(3.06667f,0.9568f,1.16f,0.0f,0.0f); // Skill1
            case -797586429:return new RematchBeat(4.66667f,1.63333f,0.81f,0.0f,0.0f); // Skill2
            case -1485636459:return new RematchBeat(3.33333f,1.0f,1.16f,0.0f,0.0f); // Skill3
            case 957770038:return new RematchBeat(2.76667f,0.86597f,0.81f,0.0f,0.0f); // Skill4
            }
            break;
        case 590: // FalseGodHorse
            switch(state){
            case 957770038:return new RematchBeat(3.88889f,1.41944f,1.16f,0.0f,0.0f); // Skill4
            case 1232903609:return new RematchBeat(2.9f,0.9193f,1.16f,0.0f,0.0f); // Skill1
            case 1309759904:return new RematchBeat(4.25926f,0.93704f,0.81f,0.0f,0.0f); // Skill5
            case -797586429:return new RematchBeat(2.85186f,0.67304f,0.81f,0.0f,0.0f); // Skill2
            }
            break;
        case 591: // Lyrius
            switch(state){
            case 1232903609:return new RematchBeat(7.91667f,3.08338f,1.16f,0.0f,0.0f); // Skill1
            case 957770038:return new RematchBeat(1.46667f,1.02353f,0.81f,0.0f,0.0f); // Skill4
            case -504847919:return new RematchBeat(3.33333f,1.06397f,1.16f,0.0f,0.0f); // Attack_01_1
            case -475127928:return new RematchBeat(2.9f,1.10217f,0.81f,0.0f,0.0f); // Attack_02_1
            }
            break;
        case 592: // LostKnightSword
            switch(state){
            case -2057648119:return new RematchBeat(4.43335f,1.86201f,1.16f,0.0f,0.0f); // Skill4(N)
            case 1665565554:return new RematchBeat(4.63333f,1.96917f,1.16f,0.0f,0.0f); // Skill1(G)
            case -1299957701:return new RematchBeat(5.43334f,0.978f,0.81f,0.0f,0.0f); // Skill1(N)
            case -1607362603:return new RematchBeat(5.2f,2.9952f,0.81f,0.0f,0.0f); // Skill2(N)
            }
            break;
        case 593: // LostKnightHalberd
            switch(state){
            case 1665565554:return new RematchBeat(3.63333f,1.01733f,0.81f,0.0f,0.0f); // Skill1(G)
            case 1911762076:return new RematchBeat(6.8f,3.0396f,0.81f,0.0f,0.0f); // Skill2(G)
            case -1607362603:return new RematchBeat(5.2f,2.86f,1.16f,0.0f,0.0f); // Skill2(N)
            case -1299957701:return new RematchBeat(5.43334f,0.92367f,1.16f,0.0f,0.0f); // Skill1(N)
            }
            break;
        case 601: // StormHound
            switch(state){
            case 957770038:return new RematchBeat(5.16667f,1.97134f,0.76f,0.0f,0.0f); // Skill4
            case -1485636459:return new RematchBeat(4.4f,1.00984f,1.16f,0.0f,0.0f); // Skill3
            case -797586429:return new RematchBeat(9.66667f,2.50686f,0.76f,0.0f,0.0f); // Skill2
            case -686290918:return new RematchBeat(4.8f,2.2033f,1.16f,0.0f,0.0f); // Skill6
            case -1176119011:return new RematchBeat(4.16667f,1.51596f,0.76f,0.0f,0.0f); // Attack_1_1
            case 552372391:return new RematchBeat(4.4f,1.32194f,1.16f,0.0f,0.0f); // Attack_1_2
            }
            break;
        case 602: // EasternAdvocate
            switch(state){
            case -1953170594:return new RematchBeat(5.23333f,0.785f,0.76f,1.40777f,0.967f); // Skill1-1
            case -1982708473:return new RematchBeat(4.05556f,1.03417f,0.76f,0.0f,0.0f); // Skill2-1
            case -2012205264:return new RematchBeat(5.36667f,1.932f,1.16f,0.0f,0.0f); // Skill3-1
            case -1898189349:return new RematchBeat(5.93333f,1.12733f,1.16f,0.0f,0.0f); // Skill6-1
            }
            break;
        }
        return new RematchBeat();
    }
 }
}
