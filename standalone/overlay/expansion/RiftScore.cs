// Timings in clip seconds, from the 2.5.1 controllers. The first damaging
// action (including projectiles) and final cleanup delimit the protected span.
namespace Ire {
 public static class RiftScore {
    // These are the ends of the final body, movement, weapon or shot
    // events plus a buffer, taken from the original 2.5.1 clips. Unknown
    // states and short tails retain their original timing.
    static float RecoveryStart(int id,int state){
        switch(id){
        case 183505: // Rifthound
            switch(state){
            case 957770038:return 2.93058f; // Skill4
            case 1309759904:return 5.14236f; // Skill5
            case -1485636459:return 2.09149f; // Skill3
            case -1176119011:return 3.30717f; // Attack_1_1
            case 552372391:return 2.01867f; // Attack_1_2
            }
            break;
        case 183506: // ShadowSoldier
            switch(state){
            case -1485636459:return 3.42000f; // Skill3
            case 957770038:return 1.71833f; // Skill4
            case -686290918:return 1.37900f; // Skill6
            case -1150098905:return 1.71000f; // Attack_1
            }
            break;
        case 183507: // Faint
            switch(state){
            case -797586429:return 2.64191f; // Skill2
            case -1485636459:return 3.52869f; // Skill3
            case -686290918:return 5.43476f; // Skill6
            case -504847919:return 2.87617f; // Attack_01_1
            }
            break;
        case 183532: // Morgan
            switch(state){
            case 1232903609:return 3.00600f; // Skill1
            case -797586429:return 3.52834f; // Skill2
            case 957770038:return 2.12667f; // Skill4
            case -504847919:return 1.82400f; // Attack_01_1
            }
            break;
        case 183545: // Vidar
            switch(state){
            case -797586429:return 3.70949f; // Skill2
            case 957770038:return 6.07475f; // Skill4
            case -686290918:return 2.24500f; // Skill6
            case 1309759904:return 2.35320f; // Skill5
            }
            break;
        case 183546: // DestroyerOverwatch
            switch(state){
            case -1146919100:return 3.01334f; // Attack_2_1
            case 1232903609:return 1.54363f; // Skill1
            }
            break;
        case 183590: // FalseGodHorse
            switch(state){
            case 1232903609:return 2.37530f; // Skill1
            case 1309759904:return 3.20407f; // Skill5
            case -797586429:return 2.19660f; // Skill2
            }
            break;
        case 183591: // Lyrius
            switch(state){
            case 1232903609:return 6.81433f; // Skill1
            case -504847919:return 1.46667f; // Attack_01_1
            case -475127928:return 1.38524f; // Attack_02_1
            }
            break;
        case 183592: // LostKnightSword
            switch(state){
            case -2057648119:return 2.28584f; // Skill4(N)
            case 1665565554:return 2.97853f; // Skill1(G)
            case -1299957701:return 1.75567f; // Skill1(N)
            case -1607362603:return 3.47680f; // Skill2(N)
            }
            break;
        case 183593: // LostKnightHalberd
            switch(state){
            case 1665565554:return 1.99666f; // Skill1(G)
            case 1911762076:return 3.93360f; // Skill2(G)
            case -1607362603:return 3.48200f; // Skill2(N)
            case -1299957701:return 1.75567f; // Skill1(N)
            }
            break;
        }
        return 0f;
    }
    public static RematchBeat Pace(int id,int state,RematchBeat b,bool sequence,bool follow){
        if(id<183505||id>183593||b.Duration<=0f)return b;
        if(sequence){
            // Keep the opener and the punish window on the finisher.
            // Enter still enforces the contact budget on shortened entries.
            if(follow && b.Contact>=.90f)
                b.Rate=System.Math.Max(b.Rate,System.Math.Min(1.60f,System.Math.Max(1.23f,b.Rate*1.32f)));
            return b;
        }
        float start=b.RecoverAt>0f?b.RecoverAt:RecoveryStart(id,state);
        if(start>0f && start>=b.Contact+.14f && b.Duration-start>.48f){
            b.RecoverAt=start;
            b.RecoveryRate=System.Math.Max(b.RecoveryRate, b.Duration-start>1.25f?1.46f:1.32f);
        }
        return b;
    }
    public static bool Pursue(int id){
        return id==183513||id==183525||id==183526||id==183527||id==183547;
    }
    public static RematchBeat Shape(int id,int state,RematchBeat b,bool second){
        switch(id){
        case 183511:
            switch(state){
            case 1232903609: // Skill1
                return Beat(b,4.66667f,1.49506f,2.30664f,second?0.84f:1.22f,second?1.28f:1.16f);
            case -797586429: // Skill2
                return Beat(b,4.96667f,0.95469f,2.11138f,second?1.32f:0.89f,second?1.28f:1.16f);
            case -1485636459: // Skill3
                return Beat(b,4.53333f,1.67017f,1.88804f,second?1.37f:1.28f,second?1.28f:1.16f);
            case 957770038: // Skill4
                return Beat(b,5.13334f,1.79667f,1.79667f,second?0.91f:1.32f,second?1.28f:1.16f);
            case 1309759904: // Skill5
                return Beat(b,5.2f,1.52313f,3.37943f,second?1.35f:0.84f,second?1.28f:1.16f);
            case -504847919: // Attack_01_1
                return Beat(b,3.73333f,1.17846f,1.43935f,second?0.88f:1.19f,second?1.28f:1.16f);
            case -475127928: // Attack_02_1
                return Beat(b,3.83333f,1.69958f,1.83582f,second?1.29f:0.87f,second?1.28f:1.16f);
            }
            break;
        case 183512:
            switch(state){
            case 1232903609: // Skill1
                return Beat(b,7.42424f,2.40501f,3.63082f,second?1.37f:1.27f,second?1.28f:1.16f);
            case -797586429: // Skill2
                return Beat(b,5.15152f,1.41631f,2.11058f,second?1.34f:0.86f,second?1.28f:1.16f);
            case -1485636459: // Skill3
                return Beat(b,6.53333f,1.76099f,6.17458f,second?0.92f:1.22f,second?1.28f:1.16f);
            case 957770038: // Skill4
                return Beat(b,4.75362f,1.37299f,2.06288f,second?0.84f:1.27f,second?1.28f:1.16f);
            case 1309759904: // Skill5
                return Beat(b,6.15385f,1.93852f,3.27249f,second?1.33f:0.88f,second?1.28f:1.16f);
            case -686290918: // Skill6
                return Beat(b,4.72222f,1.54417f,2.20103f,second?1.39f:1.31f,second?1.28f:1.16f);
            case -504847919: // Attack_01_1
                return Beat(b,4.96667f,1.92449f,1.97991f,second?0.88f:1.19f,second?1.28f:1.16f);
            case -475127928: // Attack_02_1
                return Beat(b,3.5f,0.85515f,0.86125f,second?1.29f:0.87f,second?1.28f:1.16f);
            }
            break;
        case 183510:
            switch(state){
            case -797586429: // Skill2
                return Beat(b,2.7f,1.3186f,1.88371f,second?1.29f:0.86f,second?1.28f:1.16f);
            case 1232903609: // Skill1
                return Beat(b,4.16667f,1.13433f,2.36771f,second?0.87f:1.19f,second?1.28f:1.16f);
            case -1485636459: // Skill3
                return Beat(b,4.26667f,0.99388f,3.11215f,second?1.26f:1.22f,second?1.28f:1.16f);
            case 957770038: // Skill4
                return Beat(b,5.33333f,1.92f,3.5969f,second?1.33f:0.84f,second?1.28f:1.16f);
            case -504847919: // Attack_01_1
                return Beat(b,2.05882f,0.73148f,0.91558f,second?0.88f:1.19f,second?1.28f:1.16f);
            case -475127928: // Attack_02_1
                return Beat(b,1.37255f,0.51362f,0.61897f,second?1.29f:0.87f,second?1.28f:1.16f);
            }
            break;
        case 183531:
            switch(state){
            case -797586429: // Skill2
                return Beat(b,2.7f,1.3186f,1.88371f,second?0.91f:1.26f,second?1.28f:1.16f);
            case 1232903609: // Skill1
                return Beat(b,4.16667f,1.13433f,2.36771f,second?1.34f:0.88f,second?1.28f:1.16f);
            case -1485636459: // Skill3
                return Beat(b,4.26667f,0.99388f,3.11215f,second?1.36f:1.28f,second?1.28f:1.16f);
            case 957770038: // Skill4
                return Beat(b,5.33333f,1.92f,3.5969f,second?1.39f:1.24f,second?1.28f:1.16f);
            case -504847919: // Attack_01_1
                return Beat(b,2.05882f,0.73148f,0.91558f,second?0.88f:1.19f,second?1.28f:1.16f);
            case -475127928: // Attack_02_1
                return Beat(b,1.37255f,0.51362f,0.61897f,second?1.29f:0.87f,second?1.28f:1.16f);
            }
            break;
        case 183513:
            switch(state){
            case 1232903609: // Skill1
                return Beat(b,6.00001f,2.34f,4.50001f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -797586429: // Skill2
                return Beat(b,5.06667f,2.69547f,3.71093f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -1485636459: // Skill3
                return Beat(b,7.66667f,5.65877f,6.13334f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -504847919: // Attack_01_1
                return Beat(b,3.56667f,0.5202f,0.71205f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -475127928: // Attack_02_1
                return Beat(b,3.33334f,1.20324f,1.93117f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case 2028073067: // Attack_01_2
                return Beat(b,4.26667f,0.29551f,1.38791f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case 266780925: // Attack_01_3
                return Beat(b,3.33334f,0.65657f,1.8759f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            }
            break;
        case 183525:
            switch(state){
            case 1232903609: // Skill1
                return Beat(b,7.91667f,3.08338f,6.63433f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -797586429: // Skill2
                return Beat(b,5.7f,0.6441f,1.75896f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case 957770038: // Skill4
                return Beat(b,1.46667f,1.02353f,1.085f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -504847919: // Attack_01_1
                return Beat(b,3.33333f,1.06397f,1.28667f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -475127928: // Attack_02_1
                return Beat(b,2.9f,1.10217f,1.20524f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case 2028073067: // Attack_01_2
                return Beat(b,2.68333f,0.76829f,0.89065f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case 266780925: // Attack_01_3
                return Beat(b,4.01667f,0.89021f,1.1458f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case 2057784882: // Attack_02_2
                return Beat(b,3.66667f,0.3681f,0.85939f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -1873403199: // Skill4_1
                return Beat(b,3.8f,0.49822f,0.75928f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case 157250427: // Skill4_2
                return Beat(b,3.8f,0.6889f,1.0111f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -1853729442: // Attack_01_4
                return Beat(b,2.9f,0.812f,0.812f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case 228621988: // Attack_02_3
                return Beat(b,2.9f,0.58f,0.79045f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            }
            break;
        case 183526:
            switch(state){
            case -797586429: // Skill2
                return Beat(b,7.56667f,1.3104f,6.93069f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -1485636459: // Skill3
                return Beat(b,5.23334f,2.09334f,2.09334f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case 957770038: // Skill4
                return Beat(b,5.03333f,1.35598f,1.94528f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case 1309759904: // Skill5
                return Beat(b,6.76667f,0.67667f,4.06f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -686290918: // Skill6
                return Beat(b,7.36667f,1.84167f,5.81252f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case 375151054: // Skill1
                return Beat(b,6.6f,0.51209f,4.95f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            }
            break;
        case 183527:
            switch(state){
            case 1309759904: // Skill5
                return Beat(b,1.96667f,1.17813f,1.17813f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case 957770038: // Skill4
                return Beat(b,2.4f,0.384f,1.0416f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -504847919: // Attack_01_1
                return Beat(b,2.53333f,0.3572f,0.646f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -475127928: // Attack_02_1
                return Beat(b,2.8f,0.56f,0.826f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case 2028073067: // Attack_01_2
                return Beat(b,2.96667f,0.8188f,1.16293f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case 266780925: // Attack_01_3
                return Beat(b,3.66667f,0.98633f,1.749f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case 2057784882: // Attack_02_2
                return Beat(b,2.96667f,0.7387f,0.97307f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case 228621988: // Attack_02_3
                return Beat(b,3.66667f,0.89804f,1.04133f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -686290918: // Skill6
                return Beat(b,3.0f,0.24f,2.4f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -1485636459: // Skill3
                return Beat(b,4.33333f,0.66517f,2.03381f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -797586429: // Skill2
                return Beat(b,3.36667f,0.67333f,1.48133f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -1982708473: // Skill2-1
                return Beat(b,2.76667f,0.30433f,1.328f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            }
            break;
        case 183547:
            switch(state){
            case -1953170594: // Skill1-1
                return Beat(b,5.23333f,0.785f,1.62233f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -1982708473: // Skill2-1
                return Beat(b,4.05556f,0.85167f,1.12765f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -2012205264: // Skill3-1
                return Beat(b,5.36667f,1.932f,2.08763f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -1923139147: // Skill4-1
                return Beat(b,4.72728f,0.42546f,1.73018f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -1935846526: // Skill5-1
                return Beat(b,4.30002f,0.3698f,1.35021f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -1898189349: // Skill6-1
                return Beat(b,5.93333f,1.12733f,1.958f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case 1064704383: // Attack_01
                return Beat(b,2.4f,0.5616f,1.272f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            case -1501607739: // Attack_02
                return Beat(b,2.40741f,0.33463f,1.02315f,(b.Rate>0f?b.Rate:1f)*1.20f,1.20f);
            }
            break;
        case 183548:
            switch(state){
            case -797586429: // Skill2
                return Beat(b,4.66667f,1.63333f,2.485f,b.Rate,1f);
            case -1485636459: // Skill3
                return Beat(b,3.33333f,1.0f,2.23333f,b.Rate,1f);
            case 957770038: // Skill4
                return Beat(b,2.76667f,0.86597f,1.494f,b.Rate,1f);
            }
            break;
        }
        return b;
    }
    static RematchBeat Beat(RematchBeat b,float duration,float contact,float last,float rate,float tail){
        if(b.Duration<=0f)b=new RematchBeat(duration,contact,1f,0,0);
        b.Contact=contact;
        // Short native jabs stay at native pace. If the original move was
        // deliberately slowed, never accelerate it past its contact budget.
        b.Rate=contact<.785f?System.Math.Min(1f,rate):rate;
        if(b.Rate<=0f)b.Rate=1f;
        b.RecoverAt=last+.15f;b.RecoveryRate=tail;
        return b;
    }
 }
}
