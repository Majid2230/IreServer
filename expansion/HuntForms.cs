using UnityEngine;

namespace Ire
{
    public sealed partial class BossArt
    {
        // Five anatomies for the twelve bounty grades. The different contracts
        // of a family share locomotion, but change the hunting implements.
        void HuntBuild()
        {
            int pattern=(design-18)%5, trim=(design-18)/5;
            bool beast=pattern==0, flies=pattern>=3;
            float wide=pattern==2?.49f:beast?.33f:.265f;
            float high=beast?1.02f:flies?1.50f:1.15f;
            if(beast) {

                // Hunched hounds carry their bulk over the forelegs. The
                // dorsal plates leave exposed gaps around the spine.
                Knot(Rot,-Z*.21f,V(.321f,.30f,.65f));
                Knot(Flesh,V(0,.06f,.18f),V(.402f,.401f,.40f));
                for(int k=0;k<6;k++){
                    float t=k/5f;
                    Vector3 a=V(.06f*Mathf.Sin(k),.18f+.15f*t,t-.66f);
                    Knot(k%3==1?Blood:Shell,a,V(.16f+.12f*t,.14f,.168f));
                    Sinew(k==3?Rust:Bone,a,a+V(.034f,.208f,-.13f),
                        a+V(.063f,.27f+.12f*Mathf.Cos(k)+.055f*trim,-.4f),.08f);
                    for(int side=-1;side<=1;side+=2){
                        Sinew(k==2?Blood:Bone,a,a+V((.31f+t*.09f)*side,-.12f,.03f),
                            a+V((.26f+t*.08f)*side,-.39f,-.09f),.047f);
                    }
                }
            }else{
                // Torn half-cuirass. The sides deliberately have a different fall.
                Knot(Leather,Y*.11f,V(wide,.447f,wide*.77f));
                Knot(Blood,V(0,.248f,wide*.41f),V(wide*.89f,.26f,wide*.6f));
                Knot(Shell,V(0,.355f,-.06f),V(wide*1.34f,.208f,wide*.89f));
                for(int side=-1;side<=1;side+=2){
                    Knot(side<0?Steel:Flesh,V(side*wide*.52f,.34f,.085f),V(.69f*wide,.161f,.73f*wide));
                    for(int k=0;k<4;k++){
                        float h=.106f*k;
                        Vector3 a=V(.89f*wide*side,.30f-h,0);
                        Sinew(side<0?Steel:k==1?Rust:Bone,a,a+V(.04f*side,-.053f,wide*.84f),
                            V(wide*side*(.15f+.07f*k),.148f-h,wide*(1.12f-.106f*k)),.06f);
                    }
                    Sinew(Leather,V(wide*side,.47f,.06f),V(wide*side*.52f,.24f,wide*1.14f),
                        V(-.68f*side*wide,-.156f,wide*.72f),.049f);
                    for(int k=0;k<3;k++)
                        Rag(k==0?Leather:Cloth,V(side*(k+.5f)*wide*.33f,-.13f,.16f-.03f*k),
                            V(side*(k+.27f)*wide*.53f,-.50f-.104f*k-.065f*side,.18f-.075f*k),.164f);
                }
                Band(Leather,O,-.195f,-.087f,wide*.98f,wide*.99f,.86f);
                Knot(Rust,V(-.051f,-.081f,wide*.83f),V(.101f,.081f,.041f));
                Knot(Dark,V(.016f,.28f,wide*1.15f),V(.074f,.096f,.04f));
                Sinew(Blood,V(.017f,.32f,wide*1.18f),V(.032f,.238f,wide*1.33f),V(.046f,.02f,wide*1.05f),.039f);
            }
            Node(0,-1,Y*high);
            HuntMask(pattern,trim);
            Node(1,0,beast?V(0,.074f,.63f):V(0,.602f,.105f),beast?.238f:.163f);
            // Hanging mandible follows the skull instead of the chest.
            float reach=beast?1.94f:.91f;
            Knot(beast?Blood:Dark,V(0,-.15f,reach*.60f),V(.49f,.21f,reach*.47f));
            for(int side=-1;side<=1;side+=2){
                Sinew(beast?Bone:Shell,V(.63f*side,0,0),V(.47f*side,-.31f,reach*.77f),V(0,-.25f,reach),.173f);
                for(int i=0;i<4;i++){
                    var q=V(.44f*side,-.094f,reach*(.25f+.188f*i));
                    if(beast)Cast(i==0?Blood:Bone,q,q+V(.04f*side,.21f+.09f*Mathf.Cos(i*4),.04f),.071f,0);
                }
            }
            Node(13,1,V(0,beast?-.39f:-.58f,beast?-.11f:.44f));
            for(int i=0;i<4;i++){
                float x=(i-1.5f)*.133f;
                Rag(i==1?Blood:i==2?Leather:Cloth,V(x,0,0),
                    V(x*1.73f,-(beast?.38f:.67f)-.12f*Mathf.Sin(design+i*3.1f),beast?-.27f:-.17f),.196f);
            }
            Node(14,0,beast?V(0,.097f,-.65f):V(0,.242f,-wide*.84f));
            Relic(); Node(2,0,beast?V(0,.38f,-.12f):V(0,.45f,-.29f),.27f);
            for(int q=0;q<2;q++){
                int s=2*q-1, j=3+q*5;
                if(!beast){
                    Knot(s<0?Shell:Rust,O,V(.172f,.187f,.198f));
                    Knot(s>0?Rot:Flesh,V(.058f*s,-.228f,0),V(.142f,.21f,.122f));
                    Sinew(Blood,V(0,0,.165f),V(.08f*s,-.15f,.139f),V(.12f*s,-.43f,.085f),.046f);
                    Rag(Cloth,V(.11f*s,.04f,-.093f),V(.24f*s,s<0?-.57f:-.37f,-.217f),.19f);
                    for(int k=0;k<3;k++)
                        Prism(k==2?Trim:Steel,V(-s*.055f,.11f,.02f),V(s*(.27f+.064f*k),.32f-.155f*k,-.10f),.107f,.125f);
                    Knot(Bone,V(.135f*s,.096f,.110f),V(.069f,.071f,.073f));
                    Node(j,0,V((wide+.056f)*s,.403f,0));
                    Band(Shell,O,-.404f,0,.116f,.147f,1f);
                    Band(Trim,O,-.425f,-.37f,.122f,.132f,1f);
                    Knot(Leather,-Y*.41f,V(.101f,.125f,.10f));
                    for(int k=0;k<4;k++){
                        Vector3 a=V(.082f*s,-.35f-.041f*k,.032f);
                        Sinew(k==2?Blood:Bone,a,a+V(.028f*s,-.014f,.076f),a+V(-.142f*s,-.04f,.065f),.036f);
                    }
                    for(int k=0;k<3;k++)
                        Band(k==2?Rust:Leather,O,-.233f+.053f*k,-.207f+.053f*k,.134f,.136f,1f);
                    Node(j+1,j,V(.085f*s,-.385f,0));
                    if(pattern==2){
                        // Counterbalanced heads on opposing swings.
                        Wire(Trim,-Z*.32f,Z*.49f,.047f);
                        Cast(Steel,V(0,-.226f,.5f),V(0,.32f,.50f),.175f,.205f);
                        Band(Trim,Z*.50f,.225f,.335f,.217f,.217f,1f);
                        Knot(Blood,Z*.686f,V(.132f,.156f,.079f));
                    }else if(pattern==3){
                        if(trim==0)Stack(O,.175f,.38f);
                        else Rosette(O,.23f,8);
                        for(int k=0;k<5;k++){
                            float f=(k-2)*.21f;
                            Prism(k==2?Light:Trim,O,V(f,.54f-.15f*Mathf.Abs(k-2),.09f),.056f,.048f);
                        }
                    }else if(pattern==4){
                        if(trim==0)Branch(O,s,.38f,true);
                        else Bell(O,.24f,true);
                        Wire(Trim,-Y*.23f,Y*.34f,.026f);
                    }else{
                        Arc(Trim,O,X,Y,30,295,.167f,.03f);
                        Wire(Dark,-Z*.30f,Z*.32f,.047f);
                        Prism(Rim,Z*.14f,V(s*.075f,.15f,.92f+.17f*trim),.136f,.059f);
                        Prism(Blood,Z*.21f+Y*.048f,Z*.79f+Y*.144f,.04f,.024f);
                    }
                    Node(j+2,j+1,-Y*.427f);
                }else{
                    HuntLeg(j,V(s*wide,.084f,.28f),-.105f);
                    Cast(Shell,O,-Z*.45f,.125f,.083f);
                    Prism(Trim,-Z*.215f,-Z*.883f+V(s*.24f,.21f,0),.145f,.078f);
                    if(trim==1)Branch(-Z*.55f,s,.32f,true);
                    if(trim==2)Knot(Flesh,-Z*.56f,V(.128f,.113f,.18f));
                    Node(j+2,0,V(s*.089f,0,-.615f));
                }
                if(flies){
                    for(int t=0;t<6;t++){
                        float x=t*.073f*s;
                        Leaf(t==4?Trim:Cloth,O,V(x,-1f-.17f*Mathf.Sin(t),.24f-t*.12f),
                            V(.056f,.03f,.121f),V(.062f,0,-.067f),.5f);
                    }
                    Node(j+3,0,V(s*.105f,-.14f,-.045f));
                    for(int k=0;k<8;k++){
                        var v=V((.61f+.075f*k)*s,.75f-.195f*k,-.26f);
                        v.y+=.077f*Mathf.Sin(design+2.8f*k);
                        v.x*=.91f+.15f*Mathf.Cos(1.8f*k+s);
                        Sinew(k==0?Rust:k%2==0?Bone:Rot,O,.69f*v+Y*.13f,v,.079f);
                        if(k<6)Rag(k%2==0?Blood:Cloth,.71f*v,v-Y*(.31f+.19f*Mathf.Sin(k+s)),.128f);
                    }
                    Node(j+4,0,V(.195f*s,.375f,-.173f));
                }else HuntLeg(j+3,V(s*wide*.64f,beast?.08f:-.05f,beast?-.48f:0),.128f);
            }
        }
        void HuntMask(int p,int grade)
        {
            bool beast=p==0;
            Knot(beast?Rot:Dark,V(0,.09f,-.085f),V(.95f,1.011f,1.056f));
            Knot(Bone,V(0,.135f,.4f),V(.81f,.847f,.68f));
            if(beast){
                Knot(Blood,V(0,-.096f,1.02f),V(.689f,.486f,1.15f));
                Knot(Bone,V(0,.16f,1.08f),V(.62f,.476f,1.046f));
                Knot(Dark,V(0,.10f,2.027f),V(.39f,.231f,.22f));
            }else{
                Band(p==2?Rust:Steel,O,.392f,.823f,1.07f,.805f,1.1f);
                Sinew(Bone,Y*.36f+Z*.9f,Z*1.26f,V(.04f,-.376f,1.24f),.181f);
                if(design==26 || design==21){
                    for(int k=-2;k<=2;k++)Rag(k==0?Blood:Cloth,V(.39f*k,.75f,1.08f-.08f*k*k),
                        V(.61f*k,-.81f-.68f*Mathf.Abs(k),1.55f-.27f*k*k),.60f);
                }
            }
            for(int side=-1;side<=1;side+=2){
                float eye=beast?.733f:.442f,z=beast?.738f:.99f;
                Knot(Dark,V(eye*side,.13f,z),V(.375f,.265f,.249f));
                if((beast || design==20 || design==29) && (side<0 || grade!=1))Knot(Light,V((eye+.02f)*side,.128f,z+.233f),V(.097f,.034f,.063f));
                Sinew(Rust,V(.061f*side,.244f,1.111f),V(.72f*side,.413f,1.027f),V(1.27f*side,.59f,.041f),.18f);
                Sinew(Bone,V(.829f*side,.067f,.77f),V(.93f*side,-.29f,.86f),V(.59f*side,-.61f,1.09f),.179f);
                if(p==4&&grade==0 || design==23)Branch(V(side*.71f,.64f,-.15f),side,.78f,true);
                else if(p==2){
                    Prism(grade==0?Steel:Trim,V(.36f*side,.2f,.67f),V(1.24f*side,1.54f,-.35f),.57f,.41f);
                    Rag(Leather,V(.83f*side,.022f,.29f),V(1.07f*side,-1.71f,-.21f),.51f);
                }else{
                    float len=side>0?1.27f:.81f+.12f*grade;
                    Sinew(grade==1?Rust:Bone,V(.59f*side,.51f,0),V(1.168f*side,.91f,-.213f),
                        V(1.41f*side,1.49f*len,-.821f),.269f);
                }
                for(int k=0;k<4;k++){
                    var a=beast?V((.64f-.064f*k)*side,-.22f,.55f+.412f*k):V((.13f+.13f*k)*side,-.32f,1.12f-.05f*k);
                    if(beast)Cast(k==1?Blood:Bone,a,a+V(.022f*side,k==3?-.50f:-.27f,.064f),.079f,0);
                }
            }
        }
        void HuntLeg(int j,Vector3 pos,float bend)
        {
            Knot(Rot,V(0,-.206f,bend*.45f),V(.172f,.302f,.156f));
            Knot(Shell,V(0,-.437f,bend),V(.146f,.13f,.16f));
            Sinew(Blood,V(.081f,0,.09f),V(.17f,-.28f,.083f),V(.117f,-.53f,bend),.05f);
            Prism(Steel,Z*.113f,V(0,-.55f,.14f+bend),.145f,.089f);
            Node(j,0,pos);
            Band(Shell,O,-.5f,0,.08f,.135f,1f);
            Band(Trim,O,-.08f,.032f,.15f,.14f,1f);
            Knot(Leather,V(0,-.497f,.048f),V(.139f,.108f,.192f));
            for(int i=0;i<3;i++)Band(i==1?Blood:Leather,O,-.34f+i*.066f,-.287f+i*.066f,.105f+.009f*i,.115f+.009f*i,1.08f);
            for(int k=-1;k<=1;k++)Cast(Rim,V(.049f*k,-.51f,.162f),V(.089f*k,-.59f,.36f),.044f,0);
            Node(j+1,j,V(0,-.5f,bend));
        }
        void HuntPose()
        {
            int p=(design-18)%5;
            float a=age*(1.9f+.071f*(design-18)), pulse=Mathf.Sin(a);
            float walk=run*Mathf.Sin(stride), hop=run*Mathf.Sin(stride*2f);
            float side=variant==1?-1:1;
            float charge=Mathf.Max(ritual,wind),swing=Mathf.Max(burst,strike);
            float dip=(p==0?.88f:p>=3?1.27f:1f)*death;
            P(0,p==0?hop*6-17*charge+19*swing:3*pulse+22*swing-13*charge-16*flinch+45*death,
                6*walk+side*(32*charge-26*swing-18*follow),-6*walk+18*death,
                V(0,pulse*(p>=3?.098f:.023f)+hop*.042f-dip,.20f*swing));
            P(1,-7*pulse-13*charge+16*flinch+20*death,-9*walk+11*side*swing,3*Mathf.Sin(a*.8f));
            P(13,8f+6f*pulse+25f*charge+12f*flinch-6f*swing+14f*death,2*walk,4*side*swing);
            P(14,8f+6f*Mathf.Sin(a-.7f)+30f*run+24f*swing-18f*charge,9*walk,7*follow*side);
            P(2,12*charge,8*pulse,(p==1?age*31f:8*pulse)+side*42*swing,V(0,.07f*pulse+.15f*charge,0));
            for(int q=0;q<2;q++){
                int s=q*2-1,j=3+q*5;
                float amount=variant==2||s==side?1f:.36f;
                if(p==0){
                    P(j,35*walk*s+35*charge-48*swing,0,8*s);
                    P(j+1,-14*run+18*swing,0,0);
                    P(j+2,17+21*pulse,19*Mathf.Sin(a+.9f)+16*s,0);
                }else{
                    float reach=(p==2?112:p==3?60:85)*amount;
                    P(j,s*23*walk-13+reach*charge-55*swing*amount,28*s*charge,
                        s*(p>=3?50+11*pulse+39*charge:12+23*charge)-s*37*death);
                    P(j+1,-28-17*charge+21*swing,-s*17*follow,s*(13*flinch+7*charge));
                    P(j+2,-17+24*charge-46*swing+16*follow,s*18*pulse,p>=3?a*45:16*s*swing);
                }
                if(p>=3){
                    P(j+3,10*Mathf.Sin(a+1f)+26*run,18*s,-s*(9+9*pulse+16*charge));
                    P(j+4,4,s*(26+16*pulse-27*swing),s*(11*charge-39*death-5*pulse));
                }else{
                    P(j+3,-s*33*walk+13*charge-14*death,0,s*(6+14*death));
                    P(j+4,35*Mathf.Max(0,s*Mathf.Cos(stride))*run+29*charge+50*death,0,0);
                }
            }
        }
    }
}
