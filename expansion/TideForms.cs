using UnityEngine;

namespace Ire
{
    public sealed partial class BossArt
    {
        // In water the bell pulse, fins and ribbons lead or trail the centre
        // of mass. The terrestrial rigs have separate near and far footfalls.
        void TideBuild()
        {
            switch (design) {
                case 0: TideSiren(); break;
                case 1: TideDiver(); break;
                case 2: TideCitadel(); break;
                case 3: TideSkate(); break;
                case 4: TideMedusa(); break;
                case 15: TideWolf(); break;
            }
        }

        void TidePose()
        {
            float t=age*(1.88f+.13f*phase);
            switch (design) {
                case 0: TideDance(t); break;
                case 1: TideSound(t); break;
                case 2: TideCharge(t); break;
                case 3: TideDive(t); break;
                case 4: TideToll(t); break;
                case 15: TidePounce(t); break;
            }
        }

        // Salt-swollen joints where the hide meets a surviving strip of armor.
        void TideJoint(Vector3 q,float r,int ink)
        {
            Knot(ink,q,V(r,r*.97f,r));
            Knot(Blood,q+V(.16f*r,-r*.21f,r*.64f),V(r*.62f,r*.44f,r*.48f));
            Sinew(Leather,q-r*.87f*X,q+Z*1.1f*r+Y*.16f*r,q+X*r-Y*.47f*r,.22f*r);
        }

        // Fluted barnacles with a black hollow and a fractured lip.
        void TideScabs(Vector3 p,Vector3 normal,float r)
        {
            Vector3 u=Vector3.Cross(normal,Mathf.Abs(normal.y)>.96f?Z:Y).normalized;
            Vector3 v=Vector3.Cross(normal,u);
            for(int k=0;k<4;k++){
                float a=2.42f*k, w=r*(1.05f-.16f*k);
                Vector3 d=u*Mathf.Cos(a)+v*Mathf.Sin(a);
                Vector3 b=p+d*(k==0?0:r*(1.17f+.26f*k));
                Vector3 tip=b+(normal+d*.26f)*w;
                Cast(k==1?Rust:Rot,b-normal*w*.49f,tip,w,w*.71f);
                Cast(k==3?Blood:Dark,tip,tip+normal*w*.094f,w*.48f,w*.46f);
            }
        }

        void TideSkull(Vector3 p,float r)
        {
            Vector3 x=X*r,y=Y*r,z=Z*r;
            Knot(Bone,p+y*.16f,V(.81f*r,.96f*r,.87f*r));
            Knot(Rot,p-y*.45f+z*.38f,V(.48f*r,.49f*r,.55f*r));
            for(int s=-1;s<=1;s+=2){
                Vector3 eye=p+x*(s*.35f)+z*.73f;
                Knot(Dark,eye,V(r*.29f,r*.34f,r*.18f));
                Sinew(Bone,eye-x*.28f*s+y*.11f,eye+y*.29f+z*.22f,eye+x*.57f*s,.135f*r);
                Sinew(s<0?Bone:Flesh,p+x*.68f*s,eye+x*.28f*s-y*.32f,p+x*.32f*s-y*.76f+z*.59f,.19f*r);
            }
            Prism(Dark,p+z*.89f,p-y*.64f+z,.15f*r,.08f*r);
            for(int i=-2;i<3;i++){
                Vector3 a=p+x*(.143f*i)+z*.79f-y*.72f;
                Cast(i==2?Blood:Bone,a,a+z*.06f-y*(i==-1?.09f:.19f),r*.078f,r*.024f);
            }
        }

        // Neris. A fluke supports the long tapered tail. Coral sabres are
        // grown from her wrists, with swing weights on the antler branches.
        void TideSiren()
        {
            Knot(Leather,-Y*.115f,V(.178f,.29f,.153f));
            Knot(Flesh,Y*.072f,V(.297f,.223f,.223f));
            Knot(Blood,Z*.18f,V(.136f,.211f,.084f));
            Band(Rust,O,-.252f,-.192f,.184f,.208f,.93f);
            for(int s=-1;s<=1;s+=2) {
                for(int i=0;i<5;i++) {
                    Vector3 a=V((.019f+.011f*i)*s,-.075f*i+.158f,.258f-.014f*i);
                    Vector3 b=V((.29f-.024f*i)*s,.206f-.062f*i,-.064f);
                    Sinew(i==2&&s<0?Blood:Bone,b,V(s*(.236f-.012f*i),.084f-.066f*i,.193f),a,.047f-.004f*i);
                }
                for(int i=0;i<4;i++){
                    Vector3 a=V((.152f+.041f*i)*s,.158f,-.096f);
                    Vector3 b=V((.36f+.152f*i)*s,-.84f+.19f*i,-.61f-.094f*i);
                    Rag(i==1?Blood:Cloth,a,b,.16f);
                    Sinew(Rot,a,a+V(s*.124f,.26f-.042f*i,-.15f),b,.036f);
                }
            }
            Cast(Rot,Y*.119f,Y*.408f+Z*.078f,.14f,.091f);
            Node(0,-1,Y*1.435f);
            TideSkull(O,.172f);
            for(int s=-1;s<=1;s+=2) {
                Knot(Light,V(s*.062f,.008f,.159f),V(.016f,.006f,.007f));
                Vector3 root=V(s*.095f,.082f,-.022f);
                Sinew(Rust,root,V(s*.286f,.209f,-.054f),V(s*.374f,.486f,-.154f),.061f);
                for(int k=0;k<4;k++){
                    Vector3 a=root+V((.095f+.043f*k)*s,.077f+.065f*k,-.024f*k);
                    Sinew(k==0?Rust:Rot,a,a+V(.105f*s,.061f,-.033f),a+V((.211f-.028f*k)*s,.126f+.073f*(k%3),-.092f),.042f);
                }
            }
            Node(1,0,V(0,.414f,.096f));
            // Veil of tangled weed moves behind the skull.
            for(int i=0;i<3;i++){
                for(int k=0;k<5;k++){
                    float x=(k-2)*.043f;
                    Sinew(k==1?Blood:k==3?Leather:Dark,X*x,V(x*1.48f,-.264f,-.146f-.029f*k),
                          V(x*1.86f,-.43f-.092f*k,-.304f-.024f*i),.045f);
                }
                Node(18+i,1,V((i-1)*.102f,.094f,-.074f));
            }
            // Scaled, segmented lower body with an articulated fork.
            for(int j=0;j<3;j++) {
                float radius=.19f-.039f*j;
                Band(Cloth,O,-.325f,.034f,radius*.63f,radius,.95f);
                Band(Blood,O,-.044f,.041f,radius,radius*1.08f,.98f);
                for(int k=0;k<8;k++) {
                    Vector3 d=V(Mathf.Sin(k*Tau/8),0,Mathf.Cos(k*Tau/8));
                    Leaf(k%2==0?Steel:Shell,d*radius,d*radius*.75f-Y*.34f,
                        Vector3.Cross(d,Y)*radius*.46f,d*.055f,.35f);
                }
                if(j==2)for(int s=-1;s<=1;s+=2){
                    for(int k=0;k<4;k++){
                        Vector3 a=V(0,-.24f,-.032f);
                        Vector3 b=V(s*(.55f-.11f*k),-.43f-.1f*k,-.28f-.13f*k);
                        Prism(k==0?Rot:k==3?Blood:Leather,a,b,.082f,.048f);
                        Sinew(Bone,a,(a+b)*.5f+Z*.042f,b,.024f);
                    }
                }
                Node(2+j,j==0?0:1+j,-Y*(j==0?.271f:.305f));
            }
            for(int s=-1;s<=1;s+=2){
                int j=s<0?5:9;
                TideJoint(O,.126f,Steel);
                Cast(Flesh,O,-Y*.371f,.104f,.063f);
                Sinew(Blood,Y*.051f,V(.108f*s,-.188f,.061f),-Y*.352f,.044f);
                Prism(Rim,V(0,.092f,.085f),V(s*.21f,-.18f,-.11f),.086f,.055f);
                Node(j,0,V(.304f*s,.131f,0));
                TideJoint(O,.088f,Rot);
                Cast(Steel,O,-Y*.32f,.107f,.063f);
                Band(Trim,O,-.316f,-.278f,.083f,.092f,1);
                TideJoint(-Y*.367f,.075f,Shell);
                Node(j+1,j,-Y*.365f);
                Knot(Leather,Z*.023f,V(.089f,.098f,.168f));
                for(int k=0;k<4;k++){
                    Vector3 a=V(.009f*s*k,.05f*k-.078f,.095f);
                    Vector3 knuckle=V(.049f*s*k,.067f*k-.161f,.41f+.068f*k);
                    Vector3 b=V(.081f*s*k,.126f*k-.233f,k==1?1.02f:.798f-.059f*k);
                    Sinew(k==2?Blood:Flesh,a,knuckle-Z*.192f,knuckle,.056f);
                    Sinew(k==2?Rust:Bone,knuckle-Z*.043f,knuckle+Z*.215f+Y*.056f,b,.05f);
                }
                Node(j+2,j+1,-Y*.369f);
                Wire(Trim,O,-Y*.264f,.009f);
                Lamp(-Y*.365f,.094f);
                Rag(Blood,-Y*.263f,-Y*.665f,.071f);
                // The knot follows the third antler fork as the skull turns.
                Node(j+3,1,V(.381f*s,.350f,-.103f));
            }
            for(int k=0;k<5;k++) {
                float a=(k-2)*.56f;
                Vector3 d=V(Mathf.Sin(a),0,Mathf.Cos(a));
                Leaf(Cloth,O,d*.34f-Y*.73f,Vector3.Cross(Y,d)*.113f,d*.065f,.59f);
                Rag(k==1?Blood:Leather,O,d*.305f-Y*(.612f+.086f*(k%3)),.122f);
                Node(13+k,0,-Y*.258f+d*.158f);
            }
        }

        void TideDance(float t)
        {
            float sw=Mathf.Sin(t), wave=Mathf.Sin(t*1.39f), turn=variant==1?-1f:1f;
            float twist=turn*(wind*51-strike*43-follow*25);
            P(0,9*run-17*wind+16*strike+74*death,twist+sw*8,6*wave-20*flinch,
                V(.065f*sw,.087f*wave+.226f*ritual-.16f*strike-.81f*death,.24f*strike-.14f*flinch));
            P(1,11+6*sw-23*ritual+23*flinch,-twist*.52f,9*wave);
            for(int i=0;i<3;i++)P(18+i,13*run-18*strike+8*sw,19*Mathf.Sin(t-i*.59f),21*(i-1)+16*wave);
            for(int k=0;k<3;k++){
                float a=t*1.25f-k*.98f;
                P(k+2,11+8*Mathf.Sin(a)+run*13+7*wind,-6*sw,17*Mathf.Cos(a)+twist*.11f);
            }
            for(int s=-1;s<=1;s+=2) {
                int j=s<0?5:9;
                float leading=variant==2 || s==turn ? 1:.33f, slash=leading*strike;
                P(j,-16+6*wave*s+wind*43*leading-63*slash-94*ritual,
                    s*(13*wind-41*slash-28*follow),
                    s*(32+phase*7+6*sw+47*wind+15*slash+35*ritual-31*death));
                P(j+1,-27+7*sw-31*wind+14*slash-22*burst,s*(-18-26*slash),-s*(14+31*slash));
                P(j+2,23+7*wave-48*wind+31*slash+20*follow-37*ritual,s*(37*wind-36*slash),s*13);
                P(j+3,9*sw-28*strike+13*run,0,s*(11*wave+26*burst+11*ritual));
            }
            for(int k=0;k<5;k++)P(13+k,12*run-12*sw,7*wave,10*Mathf.Sin(k*.77f+t)+(k-2)*12*(ritual+burst));
        }

        // Torv. The two hoses travel from his tank past the brass cage.
        // His sounding weight recoils on a telescoping piston.
        void TideDiver()
        {
            Knot(Leather,-Y*.097f,V(.423f,.394f,.381f));
            Knot(Steel,Y*.103f,V(.556f,.315f,.397f));
            Knot(Blood,V(-.059f,-.08f,.337f),V(.226f,.254f,.088f));
            Band(Rust,O,-.403f,-.316f,.358f,.405f,1);
            for(int s=-1;s<=1;s+=2) {
                Vector3 q=V(.225f*s,-.063f,-.33f);
                Band(Rust,q,-.32f,.426f,.151f,.151f,1);
                Band(Steel,q,-.25f,.308f,.162f,.162f,1);
                Knot(Rust,q+Y*.414f,V(.136f,.112f,.137f));
                Arc(Leather,V(.31f*s,.30f,0),Z,Y,-48,s>0?224:154,.403f,.054f);
                if(s<0)Sinew(Blood,q+Y*.386f,q+V(-.188f,.599f,-.078f),q+V(-.31f,.077f,-.214f),.066f);
                for(int i=0;i<5;i++) {
                    Vector3 d=V((.065f+.022f*i)*s,.21f-i*.103f,.389f-i*.005f);
                    Vector3 e=d+V(.38f*s-.034f*s*i,.06f,-.214f);
                    if(i==2 || (s<0&&i==3)) {
                        Sinew(Bone,e,e+V(-.15f*s,-.087f,.186f),d,.049f);
                    }else{
                        Leaf(i==0?Rust:Steel,d-Y*.01f,e+Y*.055f,Y*.113f,V(.082f*s,0,.098f),.49f);
                        Sinew(Rust,e,d+V(.202f*s,-.051f,.022f),d,.026f);
                    }
                }
                Sinew(Leather,V(.416f*s,.31f,.11f),V(.121f*s,.165f,.451f),V(-.322f*s,-.336f,.265f),.048f);
            }
            Cast(Rust,Z*.392f,Z*.455f,.087f,.06f);
            TideScabs(V(.347f,.225f,.256f),V(.46f,.53f,.71f),.065f);
            Node(0,-1,Y*1.36f);
            // A broken brass grille exposes the drowned face and one eye.
            Knot(Shell,O,V(.309f,.294f,.273f));
            Cast(Rust,Z*.114f,Z*.275f,.254f,.239f);
            Cast(Dark,Z*.276f,Z*.282f,.214f,.209f);
            TideSkull(Z*.247f-Y*.018f,.145f);
            Knot(Light,V(-.052f,-.012f,.38f),V(.018f,.007f,.009f));
            Ring(Rust,Z*.311f,.233f,.038f);
            for(int k=-3;k<=3;k++) {
                float x=.064f*k,h=.238f-.011f*k*k;
                Sinew(Steel,V(x,h,.315f),V(x,.074f,.408f),V(x+.015f,k<0?(.045f+.021f*k):-h,k<0?.462f:.336f),.029f);
                if(k<0)Cast(Rust,V(x,-h,.316f),V(x+.012f,-.116f,.401f),.021f,.012f);
            }
            Band(Rust,O,-.274f,-.176f,.347f,.299f,1);
            for(int s=-1;s<=1;s+=2)Cast(Rust,X*.21f*s,X*.364f*s,.126f,.092f);
            TideScabs(V(.113f,.23f,.105f),V(.33f,.83f,.38f),.061f);
            Node(1,0,V(0,.472f,.105f));
            for(int i=0;i<4;i++){
                Vector3 a=V(i*.182f-.273f,-.36f,.393f-.038f*Mathf.Abs(i-1.5f));
                Vector3 end=V(i*.052f-.093f,-.447f-.094f*(i%3),.083f);
                Rag(i==2?Blood:Leather,O,end,.219f);
                Rag(i==1?Rust:Cloth,Y*.037f+Z*.011f,end*.68f+Z*.028f,.19f);
                Node(15+i,0,a);
            }
            Sinew(Leather,O,-Y*.22f+X*.052f,-Y*.358f,.032f);
            TideSkull(-Y*.406f,.132f);
            Rag(Blood,-Y*.434f,-Y*.788f+X*.091f,.10f);
            Node(19,0,V(-.37f,-.236f,.201f));
            for(int s=-1;s<=1;s+=2) {
                int j=s<0?2:8;
                Cast(Dark,O,V(0,-.388f,.065f),.153f,.12f);
                Band(Trim,O,-.28f,-.234f,.165f,.173f,1);
                TideJoint(V(0,-.33f,.075f),.163f,Steel);
                Node(j,0,V(.244f*s,-.376f,-.006f));
                Band(Shell,O,-.47f,-.079f,.166f,.135f,1.11f);
                for(int k=0;k<3;k++)Band(k==1?Leather:Rust,O,-.222f-.06f*k,-.186f-.06f*k,.176f,.176f,1);
                Cast(Steel,Y*.036f+Z*.123f,V(0,-.442f,.144f),.084f,.065f);
                Node(j+1,j,V(0,-.352f,.047f));
                Band(Leather,Z*.073f,-.129f,.026f,.205f,.196f,1.64f);
                Band(Shell,Z*.083f,-.062f,.074f,.215f,.15f,1.56f);
                for(int k=-1;k<=1;k++)Prism(Steel,V(.088f*k,.03f,.18f),V(.125f*k,-.077f,.411f),.079f,.059f);
                Node(j+2,j+1,V(0,-.493f,-.068f));
                TideJoint(O,.257f,Flesh);
                Cast(Cloth,O,-Y*.45f,.192f,.124f);
                if(s==1) {
                    for(int i=0;i<3;i++)Band(i==1?Rust:Steel,O,-.11f*i-.022f,.066f-.11f*i,.286f-.026f*i,.27f-.02f*i,.97f);
                    for(int i=0;i<5;i++){
                        Vector3 a=V(.19f,.106f,.181f-.091f*i);
                        Sinew(Steel,a,a+V(.107f,.121f,-.045f),a+V(.231f,.149f+.059f*(i%3),-.167f),.074f);
                    }
                    TideScabs(V(.151f,.143f,.113f),V(.53f,.76f,.38f),.071f);
                }else{
                    Knot(Flesh,-Y*.17f,V(.245f,.254f,.233f));
                    for(int k=0;k<7;k++){
                        float a=k*.596f-.166f;
                        Vector3 d=V(-Mathf.Sin(a),0,Mathf.Cos(a));
                        Sinew(k%3==0?Blood:Rot,d*.144f+Y*.136f,d*.319f-Y*.126f,d*.127f-Y*.433f,.05f);
                    }
                    Sinew(Leather,V(-.094f,.21f,.061f),V(-.344f,-.04f,.163f),V(.018f,-.35f,.196f),.052f);
                }
                Node(j+3,0,V(s*.55f,.119f,0));
                TideJoint(O,.163f,Dark);
                Band(Steel,O,-.47f,-.06f,.179f,.157f,1);
                for(int k=0;k<3;k++)Band(k==1?Blood:Rust,O,-.369f-.071f*k,-.32f-.071f*k,.193f,.185f,1);
                Node(j+4,j+3,-Y*.428f);
                if(s==1) {
                    Wire(Trim,-Z*.391f,Z*.647f,.069f);
                    Band(Steel,Z*.654f,-.33f,.346f,.24f,.24f,.94f);
                    for(int k=-1;k<=1;k++){
                        Band(Rust,Z*.654f,.318f*k-.064f,.318f*k+.064f,.296f,.296f,1);
                        Band(k==0?Blood:Leather,Z*.654f,.318f*k-.016f,.318f*k+.016f,.309f,.309f,1);
                    }
                    for(int i=0;i<8;i++){
                        float a=i*Tau/8;
                        Vector3 d=V(Mathf.Sin(a),0,Mathf.Cos(a));
                        Vector3 a0=Z*.654f+d*.256f;
                        Cast(i%3==0?Blood:Rust,a0,a0+d*(.091f+.034f*(i%3))-.05f*Y,.067f,.022f);
                    }
                    TideScabs(Z*.781f+Y*.384f,Y,.065f);
                }else{
                    for(int i=-1;i<=1;i++){
                        Vector3 a=V(i*.179f,-.283f,.13f);
                        Cast(Flesh,O,a,.071f,.064f);
                        Sinew(Bone,a,a+V(-i*.044f,0,.144f),a+V(-i*.066f,.119f,.26f),.069f);
                    }
                    Wire(Rim,O,Y*.488f,.029f);
                    Rag(Blood,Y*.491f,V(-.171f,-.278f,-.091f),.158f);
                }
                TideJoint(O,.138f,Shell);
                Node(j+5,j+4,Y*(-.542f));
            }
            for(int k=0;k<4;k++) {
                float a=k*Tau/4;
                Vector3 d=V(Mathf.Sin(a),Mathf.Cos(a),0);
                Wire(Trim,O,d*.201f,.027f);
                Knot(Rust,d*.215f,V(.052f,.046f,.051f));
            }
            Ring(Rust,O,.19f,.028f);
            Node(14,0,V(0,-.024f,-.501f));
        }

        void TideSound(float t)
        {
            float a=Mathf.Sin(stride)*run, c=Mathf.Cos(stride)*run;
            float w=Mathf.Sin(t), raise=variant==2?.55f:1f;
            P(0,8+7*run+20*strike-13*wind-22*ritual-71*death-10*flinch,10*a+32*wind-26*strike,-6*c-12*flinch,
               V(.096f*c,.018f*w-.071f*Mathf.Abs(a)-.018f*run-.007f*strike-.826f*death,.17f*strike));
            P(1,-4-10*wind-6*w+12*flinch,-6*a-17*wind+21*strike,6*w);
            for(int s=-1;s<=1;s+=2) {
                int j=s<0?2:8;
                float lift=Mathf.Max(0,s*c),lead=s==1?raise:1f-raise*.74f;
                P(j,-37*a*s-19*lift-16*strike+12*wind,4*s,4*s);
                P(j+1,9+30*lift+18*strike+35*death,0,0);
                P(j+2,37*a*s-15*lift-7-7*run,7*s,-4*s);
                P(j+3,s*a*21-8-119*wind*lead-46*strike*lead-11*follow-65*ritual,
                    s*(19*wind-32*strike),s*(11+21*ritual+15*burst+11*wind+4*w));
                P(j+4,-31-8*w-28*wind+21*strike-29*ritual,-6*s,0);
                P(j+5,s==1?22-44*wind+23*strike+41*follow:-8*phase-30*ritual,0,-s*11,-Y*(lead*.215f*strike));
            }
            P(14,0,0,age*(39+phase*18)+190*ritual+65*burst);
            for(int i=0;i<4;i++)P(15+i,-16-12*a*(i-1.5f)-33*strike-21*ritual,4*w,8*c+4*(i-1.5f));
            P(19,-8-27*a-27*strike+9*w,21*w,-14-12*c-18*ritual);
        }

        // A wreck, half digested by a shore crab. The old ribs of the hull
        // and its tattered pennants still jut from the shell like a parapet.
        void TideCitadel()
        {
            Knot(Dark,O,V(.803f,.477f,.724f));
            Knot(Flesh,V(0,-.073f,.344f),V(.62f,.354f,.413f));
            Knot(Shell,V(.06f,.21f,-.19f),V(.781f,.458f,.651f));
            for(int i=0;i<13;i++){
                float a=(i+1)*Tau/14, h=.36f+.075f*(i%4);
                Vector3 d=V(Mathf.Sin(a),0,.86f*Mathf.Cos(a));
                Vector3 w=Vector3.Cross(Y,d);
                Vector3 tip=d*(.85f+.049f*(i%3))-Y*(.113f+.052f*(i%3));
                Leaf(i%3==1?Steel:Shell,d*.31f+Y*h,tip,w*.267f,d*.203f+Y*.093f,.61f);
                Sinew(i%3==2?Blood:Rust,d*.37f+Y*(h-.037f),d*.817f+Y*.319f,tip,.071f);
                if(i%2==0)TideScabs(d*.792f+Y*.187f,d,.069f);
            }
            for(int s=-1;s<=1;s+=2){
                for(int i=0;i<6;i++){
                    float z=.291f-i*.178f;
                    float h=.72f+.133f*(i%3)+.063f*s;
                    Vector3 a=V(s*.194f,.344f,z), b=V(s*(.528f-.036f*i),.619f,z-.084f);
                    Vector3 c=V(s*(.686f-.061f*i),h,z-.184f);
                    Cast(Leather,a,b,.137f,.116f);
                    Cast(i%3==0?Rot:Rust,b,c,.127f,.056f);
                    Sinew(i==3?Blood:Bone,b,b+X*.064f*s,c+V(.038f*s,.184f-.052f*(i%3),-.113f),.056f);
                    if(i==2 || i==5)Rag(Blood,c,c+V(.21f*s,-.59f,-.129f),.164f);
                }
                for(int i=0;i<3;i++){
                    Vector3 p=V(s*(.506f+.042f*i),.563f+.068f*i,.288f);
                    Sinew(i==1?Leather:Steel,p,p+V(-.113f*s,.038f,-.562f),p+V(-.202f*s,-.131f,-1.052f),.067f);
                }
            }
            TideScabs(V(-.225f,.549f,.336f),V(-.12f,.81f,.494f),.093f);
            Node(0,-1,Y*.936f);
            // The head is tucked between the gate-claws. Four eye stalks
            // look down past the bony brow and the two mandibles.
            Knot(Blood,-Y*.072f+Z*.114f,V(.336f,.237f,.251f));
            Knot(Shell,Y*.069f,V(.416f,.254f,.322f));
            Knot(Dark,-Y*.115f+Z*.267f,V(.273f,.148f,.121f));
            for(int s=-1;s<=1;s+=2) {
                Vector3 root=V(.103f*s,.105f,.163f);
                Sinew(Rust,root,V(.261f*s,.312f,.131f),V(.344f*s,.511f,-.156f),.099f);
                for(int i=0;i<2;i++){
                    Vector3 p=V(s*(.154f+.141f*i),.049f+.076f*i,.325f-.085f*i);
                    Cast(Leather,root,p,.069f,.047f);
                    Knot(Dark,p,V(.084f,.077f,.071f));
                    Knot(Light,p+Z*.052f,V(.033f,.011f,.022f));
                    Sinew(Steel,p-X*.123f*s,p+Y*.096f+Z*.079f,p+X*.172f*s+Y*.094f-Z*.081f,.05f);
                }
                for(int i=0;i<4;i++){
                    Vector3 p=V(s*(.034f+.056f*i),-.01f,.358f-.016f*i);
                    Cast(i==1?Blood:Bone,p,p+V(.015f*s,-.05f-.04f*(i%3),.031f),.024f,0);
                }
            }
            Node(1,0,V(0,.137f,.628f));
            // Listing mast and the remains of the city watch.
            Vector3 mast=V(.203f,.703f,-.171f);
            Cast(Leather,-Y*.124f,mast,.14f,.067f);
            Cast(Rust,mast*.742f,mast*.819f,.124f,.113f);
            Cast(Rot,mast,mast+V(.069f,.099f,-.087f),.061f,.014f);
            Cast(Rust,mast*.676f-X*.418f+Y*.064f,mast*.676f+X*.296f-Y*.084f,.047f,.035f);
            TideSkull(mast*.62f+Z*.105f,.154f);
            Node(2,0,V(0,.478f,-.299f));
            for(int s=-1;s<=1;s+=2){
                Vector3 hook=V(-.168f*s,-.183f,.288f);
                Knot(Rot,O,V(.088f,.092f,.124f));
                Sinew(Flesh,O,V(.027f*s,-.139f,.102f),hook,.093f);
                Sinew(Bone,hook+V(.057f*s,.014f,-.104f),hook,hook+V(-.133f*s,.126f,.067f),.069f);
                Sinew(Blood,-Y*.047f,V(.122f*s,-.256f,.118f),V(-.093f*s,-.391f,.204f),.032f);
                Node(s<0?21:22,1,V(.233f*s,-.081f,.229f));
                Rag(s<0?Blood:Cloth,O,V(.091f*s,s<0?-.593f:-.339f,-.162f),.194f);
                Rag(Leather,Y*.019f,V(.032f*s,-.347f,-.105f),.127f);
                Node(s<0?23:24,2,mast*.676f+X*(s<0?-.348f:.234f)-Y*.061f*s);
            }
            for(int s=-1;s<=1;s+=2){
                int j=s<0?3:12;
                for(int k=0;k<3;k++){
                    Vector3 upper=V(.52f*s,.184f-.026f*k,.215f*(k-1));
                    TideJoint(O,.14f,Dark);
                    Cast(Steel,O,upper,.137f,.107f);
                    Sinew(Flesh,Z*.082f,upper*.53f+Z*.155f,upper+Z*.091f,.077f);
                    Sinew(Rot,Y*.091f,upper*.56f+Y*.155f,upper+Y*.092f,.052f);
                    TideJoint(upper,.154f,Leather);
                    Node(j+2*k,0,V(s*(k==1?.532f:.444f),-.124f,(k-1)*.361f));
                    Vector3 end=V(s*(.164f+.055f*k),-.98f+.026f*k,.157f*(k-1));
                    Cast(Shell,O,end,.148f,.018f);
                    Cast(Blood,end*.62f,end,.094f,.007f);
                    Sinew(Rot,Z*.083f,end*.51f+V(.126f*s,0,.051f),end,.107f);
                    Prism(Rim,O+Z*.072f,end*.91f+Z*.034f,.11f,.046f);
                    Sinew(Rust,-Y*.202f,X*(.156f*s)+Y*.053f,X*(.249f*s)+Y*(.091f+.066f*k),.096f);
                    Node(j+2*k+1,j+2*k,upper);
                }
                Cast(Steel,O,Z*.464f,.166f,.143f);
                TideJoint(O,.221f,Shell);
                Sinew(Flesh,X*.118f*s,V(.207f*s,.048f,.237f),Z*.473f,.102f);
                TideJoint(Z*.473f,.195f,Leather);
                Node(j+6,0,V(.608f*s,.145f,.409f));
                Cast(Blood,O,V(.231f*s,.05f,.404f),.167f,.209f);
                Knot(Shell,V(.204f*s,.049f,.421f),V(s<0?.255f:.202f,s<0?.266f:.217f,.372f));
                TideScabs(V(.231f*s,.259f,.321f),Y,.078f);
                Vector3 tip=V(.04f*s,.133f,.862f);
                Cast(Steel,V(.231f*s,.05f,.404f),tip,.20f,.036f);
                Sinew(Bone,tip-Z*.12f,tip+Z*.09f,tip+V(-.195f*s,-.076f,.153f),.082f);
                for(int i=0;i<4;i++){
                    Vector3 p=V(.20f*s,.17f,.245f+i*.119f);
                    Sinew(i==1?Rust:Rot,p,p+V(.093f*s,.144f,-.049f),p+V(.16f*s,.204f+.073f*(i%3),-.147f),.091f);
                    Vector3 tooth=p-Y*.175f-X*.114f*s;
                    Cast(i==2?Blood:Bone,tooth,tooth+V(-.148f*s,-.081f,.043f),.063f,0);
                }
                Node(j+7,j+6,Z*.474f);
                Cast(Shell,O,V(-s*.19f,-.09f,.316f),.141f,.107f);
                Cast(Rust,V(-s*.19f,-.09f,.316f),V(s*.124f,0,.733f),.11f,.014f);
                for(int i=0;i<3;i++){
                    Vector3 p=V(-.091f*s,-.064f,.14f+.136f*i);
                    Cast(i==1?Blood:Bone,p,p+V(s*.116f,.173f,.037f),.06f,0);
                }
                Node(j+8,j+7,V(-s*.09f,-.056f,.034f));
            }
        }

        void TideCharge(float t)
        {
            float tick=Mathf.Sin(t*.87f), step=Mathf.Sin(stride)*run;
            P(0,3*step-19*wind+17*strike-13*ritual+14*flinch+22*death,4*step+9*flinch,
                5*step+19*death,V(.067f*step,.032f*tick+.082f*Mathf.Abs(step)+.267f*wind-.041f*strike+.153f*ritual+.117f*flinch-.619f*death,.18f*strike));
            P(1,9*tick+18*wind-14*strike,12*tick,-3*step,Z*(.158f*strike-.18f*flinch));
            P(2,-4*tick+7*wind-9*strike,5*step+18*ritual,8*flinch-31*death,Y*(.094f*ritual-.091f*death));
            for(int side=-1;side<=1;side+=2){
                P(side<0?21:22,12*wind+14*ritual-18*strike,side*(13+8*Mathf.Sin(4*t+side)+28*wind-19*strike+24*ritual),-6*step);
                P(side<0?23:24,15*tick+22*run-37*strike,21*step,side*(18+15*tick+14*wind)+8*step);
            }
            for(int s=-1;s<=1;s+=2){
                int j=s<0?3:12;
                for(int k=0;k<3;k++){
                    float sign=k==1?-s:s;
                    float up=Mathf.Max(0,sign*Mathf.Cos(stride)*run);
                    P(j+2*k,0,-17*step*sign*s,
                       s*(23*up+11*strike-14*wind+28*death));
                    P(j+2*k+1,-19*sign*step,0,s*(6*up+28*death-16*ritual));
                }
                float action=variant==0 || (variant==1)==(s==1)?1f:.31f;
                P(j+6,-6+step*s*9-39*wind*action+6*strike-22*ritual, s*(18+47*wind*action-39*strike*action-16*follow),
                    s*(15*tick-12*flinch));
                P(j+7,-6-22*wind+23*strike+28*follow,s*(-12-10*strike),s*(-28*ritual+14*wind));
                P(j+8,16+6*tick-4*phase+26*wind+17*ritual-25*strike,-s*(16+32*wind+23*ritual-27*strike),0);
            }
        }

        // Each web of skin wraps a bent spar. The cut edges have a second,
        // shorter set of fibers so that a tear remains visible on the upstroke.
        void TideWeb(int s,int seg,Vector3 a,Vector3 b)
        {
            Vector3 oldBase=O,oldBend=O,oldEdge=O;
            for(int k=0;k<=16;k++) {
                float u=k/16f;
                float wave=Mathf.Sin(u*Tau*.5f);
                float l=seg==0?1.078f+.118f*wave:1.034f*(1-u)+.048f;
                float cut=Mathf.Sin((k+s)*5.71f+seg)*.131f+(k%2)*.134f;
                Vector3 p=Vector3.Lerp(a,b,u)+V(0,.052f*wave,.089f*wave);
                Vector3 bend=p+V(.041f*s*l,.066f*l-.029f*(k%2),-.492f*l);
                Vector3 edge=p+V(.147f*s*l,(-.242f+.094f*wave)*l,(-1.037f+cut)*l);
                if(k!=0){
                    int ink=(k+s+seg)%7==1?Flesh:Leather;
                    for(int f=-1;f<=1;f+=2){
                        Quad(ink,oldBase,p,bend,oldBend,Y*f);
                        if(!((k==6 && s==1)||(k==9 && s<0)))Quad(k%5==1?Blood:ink,oldBend,bend,edge,oldEdge,Y*f);
                    }
                    if(k%2==0)Sinew(k%4==0?Rot:Blood,p,bend+Y*.024f,edge-Z*(.096f*l),.032f);
                }
                if(k%4==0){
                    Sinew(k%8==0?Shell:Rot,p,p+V(s*.056f,.15f,.042f),p+V(s*.172f,.224f,.026f),.071f);
                    Knot(Flesh,p,V(.079f,.081f,.083f));
                }
                oldBase=p;oldBend=bend;oldEdge=edge;
            }
            Sinew(Rot,a,(a+b)*.5f+V(0,.053f,.093f),b,seg==0?.102f:.078f);
            Sinew(Blood,a+Y*.055f,(a+b)*.5f+V(0,.107f,.121f),b,.047f);
        }

        void TideSkate()
        {
            Knot(Shell,-Z*.131f,V(.413f,.287f,.681f));
            Knot(Flesh,-Y*.111f+Z*.188f,V(.349f,.224f,.429f));
            for(int s=-1;s<=1;s+=2){
                for(int j=0;j<7;j++){
                    Vector3 a=V(s*.051f,.276f-j*.021f,.296f-j*.134f);
                    Vector3 b=a+V((.324f-.033f*j)*s,-.218f,-.127f);
                    Sinew(j==2?Blood:Rot,a,a+V((.273f-.028f*j)*s,.013f,-.098f),b,.063f);
                }
                Sinew(Rot,V(.179f*s,-.11f,.262f),V(.394f*s,-.218f,.553f),V(s*.237f,-.168f,.967f),.112f);
            }
            for(int j=0;j<7;j++){
                Vector3 a=V(0,.226f-.033f*j,.15f-.112f*j);
                Sinew(j==3?Rust:Bone,a,a+V(.022f,.243f-.019f*j,-.072f),a+V(-.031f,.387f-.035f*j,-.329f),.089f);
            }
            Node(0,-1,Y*1.389f);
            // The mouth hangs underneath a blind, serrated rostrum.
            Knot(Rot,O,V(.293f,.145f,.236f));
            Knot(Blood,V(0,-.074f,.068f),V(.256f,.106f,.197f));
            for(int s=-1;s<=1;s+=2){
                for(int i=0;i<3;i++){
                    Vector3 p=V(s*(.093f+.057f*i),.079f,.14f-.056f*i);
                    Knot(Dark,p,V(.047f,.051f,.044f));
                    Knot(i==1?Blood:Light,p+Y*.015f+Z*.039f,V(.019f,.008f,.011f));
                }
                Sinew(Steel,V(.083f*s,.072f,.18f),V(.211f*s,.184f,.059f),V(.386f*s,.121f,-.161f),.074f);
            }
            for(int i=-5;i<=5;i++){
                Vector3 p=V(.04f*i,-.061f,.255f-i*i*.003f);
                Cast(i%3==1?Blood:Bone,p,p+V(-.009f*i,-.079f-.042f*(i%2),.021f),.019f,0);
            }
            Node(1,0,V(0,.021f,.531f));
            Knot(Blood,V(0,-.016f,.146f),V(.214f,.069f,.18f));
            for(int s=-1;s<=1;s+=2){
                Sinew(Rot,V(s*.181f,0,0),V(s*.181f,-.023f,.248f),Z*.331f,.078f);
                for(int i=0;i<4;i++){
                    Vector3 p=V(s*(.054f+.038f*i),0,.272f-.018f*i);
                    Cast(Bone,p,p+V(-.021f*s,.051f+.017f*(i%2),.028f),.019f,0);
                }
            }
            Node(15,1,V(0,-.177f,-.07f));
            for(int s=-1;s<=1;s+=2) {
                int j=s<0?2:7;
                for(int seg=0;seg<2;seg++) {
                    float z0=seg==0?.367f:.112f;
                    float z1=seg==0?.112f:-.427f;
                    float w=seg==0?.66f:.787f;
                    Vector3 a=Z*z0, b=V(w*s,0,z1);
                    TideWeb(s,seg,a,b);
                    Node(j+seg,seg==0?0:j,seg==0?V(.203f*s,0,0):V(.659f*s,0,0));
                }
                for(int k=0;k<3;k++){
                    Vector3 q=V(.069f*s,-.227f,-.226f);
                    Cast(k==0?Flesh:Blood,O,q,.061f-k*.012f,.048f-k*.01f);
                    Sinew(Rot,O,q*.46f+X*.071f*s,q,.038f);
                    Knot(Flesh,q,V(.053f,.072f,.069f));
                    if(k==2)Sinew(Bone,q,q+V(.084f*s,-.118f,-.081f),q+V(.061f*s,-.172f,-.297f),.061f);
                    Node(j+2+k,k==0?0:j+1+k,k==0?V(.286f*s,-.09f,.216f):q);
                }
            }
            for(int k=0;k<3;k++){
                Cast(Shell,O,-Z*.37f,.129f-.028f*k,.10f-.028f*k);
                Cast(Flesh,O,-Z*.093f,.139f-.031f*k,.131f-.031f*k);
                for(int s=-1;s<=1;s+=2)
                    Leaf(k==2?Blood:Rot,O,V((.266f-.048f*k)*s,.05f,-.545f),X*.083f,Y*.053f,.453f);
                if(k==2)Sinew(Bone,-Z*.29f,-Z*.54f+Y*.054f,-Z*.729f+Y*.246f,.091f);
                Node(k+12,k==0?0:11+k,-Z*(k==0?.61f:.337f));
            }
        }

        void TideDive(float t)
        {
            float beat=t*1.59f, glide=Mathf.Sin(beat);
            float side=variant==0?1f:-1f;
            float bank=side*(47*wind-14*strike-29*follow);
            P(0,-7*glide-28*wind+33*strike-18*follow-16*ritual,
                14*Mathf.Sin(t)+18*side*wind,bank+8*glide+16*flinch+96*death,
                V(.141f*Mathf.Sin(t),.107f*glide+.27f*wind-.176f*strike+.207f*ritual-.66f*death,.41f*strike-.138f*flinch));
            P(1,12*glide+21*wind-14*strike,9*Mathf.Sin(t),-bank*.5f);
            P(15,12+7*Mathf.Sin(t*3.1f)+42*wind+32*ritual-16*strike+22*flinch,4*glide,7*wind);
            for(int s=-1;s<=1;s+=2) {
                int j=s<0?2:7;
                P(j,-9*run+13*burst,s*(11*run+21*wind),
                   s*(13+23*Mathf.Sin(beat-.64f)+34*ritual-14*strike-28*death));
                P(j+1,12*run+8*flinch,s*(11+24*wind-23*strike),s*(32*Mathf.Sin(beat-1.31f)+24*wind-24*burst+72*death));
                for(int k=0;k<3;k++)
                    P(j+2+k,8+11*Mathf.Sin(beat-k)-17*burst-7*strike+8*run,6*s*glide,s*(10+14*Mathf.Sin(t-k*.83f)));
            }
            for(int k=0;k<3;k++) P(k+12,11+13*Mathf.Sin(beat-k*.73f)+14*wind+11*ritual,-22*Mathf.Sin(t-k*.862f)+side*31*strike,0);
        }

        // The Drowned Bell. A cracked bell housing has become the mantle
        // of a cnidarian. The clapper is still alive, straining on its rope.
        void TideMedusa()
        {
            Band(Dark,O,-.274f,.227f,.606f,.377f,1f);
            Knot(Flesh,Y*.183f,V(.432f,.319f,.431f));
            Band(Rust,O,.373f,.44f,.302f,.213f,1f);
            Band(Rust,O,-.304f,-.223f,.665f,.603f,1f);
            Band(Blood,O,-.343f,-.301f,.651f,.661f,1f);
            Band(Shell,O,-.392f,-.337f,.704f,.667f,1f);
            for(int i=0;i<16;i++){
                float a=Tau*i/16;
                Vector3 d=V(Mathf.Sin(a),0,Mathf.Cos(a)), w=Vector3.Cross(d,Y);
                Vector3 basePoint=d*.595f-Y*.218f;
                Vector3 top=d*.277f+Y*.371f;
                Vector3 tip=d*(.715f+.039f*(i%2))-Y*(.439f+.067f*(i%3));
                if(i!=2 && i!=11 && i!=12){
                    Leaf(i%2==0?Steel:Shell,basePoint-Y*.121f,top,w*.172f,d*.091f,.391f);
                    Sinew(Rust,basePoint,d*.533f+Y*.081f,top,.052f);
                    Sinew(i%4==2?Rust:Rot,basePoint,tip+Y*.092f,tip+d*.136f,.061f);
                }else{
                    Sinew(Flesh,top,d*.611f,tip+.184f*w-Y*.18f,.128f);
                    Sinew(Blood,basePoint,d*.622f+Y*.05f,top-w*.049f,.057f);
                }
                if(i%4==1)TideScabs(basePoint,d,.054f);
                if(i%2==0) {
                    Vector3 p=d*.467f+Y*.115f;
                    Knot(Rust,p,V(.107f,.138f,.107f));
                    Knot(Dark,p+d*.055f,V(.081f,.094f,.08f));
                    Jewel(i==0?Light:Blood,p+d*.129f,.058f);
                }
            }
            Arc(Rust,Y*.537f,X,Y,18,233,.151f,.041f);
            Node(0,-1,Y*1.791f);
            Cast(Leather,O,-Y*.371f,.077f,.043f);
            Sinew(Blood,X*.089f,V(.124f,-.233f,.105f),-Y*.472f,.047f);
            TideSkull(-Y*.467f,.203f);
            for(int i=0;i<5;i++){
                Vector3 p=V(.058f*(i-2),-.544f,.04f);
                Sinew(i==2?Blood:Flesh,p,p+V(.022f,-.223f,.053f),p+V(-.118f,-.373f+.05f*(i%3),-.026f),.046f);
            }
            Node(1,0,-Y*.341f);
            for(int k=0;k<8;k++) {
                float a=Tau*(k+.5f)/8;
                Vector3 d=V(Mathf.Sin(a),0,Mathf.Cos(a)), u=Vector3.Cross(d,Y);
                Cast(Flesh,O,-Y*.528f,.111f,.058f);
                Sinew(Blood,u*.062f,d*.119f-Y*.212f,-Y*.574f-u*.069f,.059f);
                Sinew(Rot,-u*.088f,d*.113f-Y*.253f-u*.074f,-Y*.516f+u*.081f,.042f);
                for(int i=0;i<3;i++){
                    Vector3 p=-Y*(.075f+.16f*i)+d*(.086f-.013f*i);
                    Sinew(i==0?Rust:Bone,p,p+d*.094f-Y*.071f,p+d*.119f-Y*.191f,.053f);
                    if(i!=1)Cast(Leather,p-d*.086f,p-d*.086f-Y*.062f,.129f-.018f*i,.139f-.016f*i);
                }
                Node(2+k*2,0,d*.494f-Y*.37f);
                Cast(Flesh,O,-Y*.372f,.079f,.052f);
                Sinew(Blood,d*.065f,d*.126f-Y*.249f,d*.07f-Y*.434f,.047f);
                if(k%3==0) {
                    Bell(-Y*.438f,.117f,false);
                    Sinew(Blood,-Y*.527f,-Y*.671f+u*.089f,-Y*.764f+d*.082f,.034f);
                }else{
                    Vector3 p=-Y*.42f+d*.093f;
                    Knot(Blood,p,V(.083f,.138f,.091f));
                    Sinew(Rot,-Y*.24f,p,p-Y*.27f+d*.159f,.073f);
                    for(int j=-1;j<=1;j+=2)
                        Sinew(Bone,p,p-Y*.17f+u*.117f*j,p-Y*(.322f+.048f*j)-d*.079f,.059f);
                }
                Node(3+k*2,2+k*2,-Y*.514f);
            }
            // A buried choir, half submerged in bronze, rocks against the
            // shoulder of the bell. Its torsos lean at different angles.
            for(int i=-1;i<=1;i++){
                Vector3 p=V(i*.278f,.029f-.06f*Mathf.Abs(i),.347f-.102f*Mathf.Abs(i));
                Knot(Leather,p-Y*.104f,V(.145f,.193f,.101f));
                TideSkull(p,.141f-.029f*Mathf.Abs(i));
                Rag(i==0?Blood:Leather,p-Y*.11f,p+V(.037f,-.461f,.217f),.137f);
                Sinew(Rust,p-X*.036f,p+Y*.18f-Z*.041f,p+V(.077f,.266f-.08f*Mathf.Abs(i),-.129f),.056f);
            }
            Node(18,0,Y*.209f);
            for(int s=-1;s<=1;s+=2){
                Cast(Leather,O,V(s*.345f,.041f,-.021f),.103f,.068f);
                Sinew(Rust,V(s*.252f,.028f,-.015f),V(s*.411f,.108f,.012f),V(s*.62f,.323f,-.059f),.079f);
            }
            Node(19,0,V(0,.563f,-.06f));
            for(int s=-1;s<=1;s+=2){
                Cast(Rust,O,-Y*.219f,.026f,.018f);
                Bell(-Y*.302f,.137f,false);
                Rag(Blood,-Y*.392f,V(.071f*s,-.734f,.037f),.106f);
                Node(s<0?20:21,19,V(s*.437f,.139f,-.031f));
            }
        }

        void TideToll(float t)
        {
            float peal=Mathf.Sin(t*1.58f), pitch=13*peal-36*wind+26*strike-12*follow;
            float facing=variant==1?-1f:1f;
            P(0,pitch+6*run+55*death,7*peal,facing*(5*Mathf.Cos(t)+12*wind)-22*flinch,
                V(0,.079f*peal+.2f*ritual+.089f*wind-.247f*burst-.24f*strike-1.257f*death,.159f*strike));
            P(1,-pitch*2.15f-57*strike-34*burst,0,23*Mathf.Sin(t*.96f)*facing);
            for(int i=0;i<8;i++){
                float a=Tau*(i+.5f)/8, sx=Mathf.Sin(a), cz=Mathf.Cos(a);
                float lag=t*1.78f+a;
                float rake=variant==0?.78f:Mathf.Clamp01(.68f+sx*facing*.55f);
                float spread=16+5*phase+15*Mathf.Sin(lag)+31*ritual+34*wind+37*death;
                float curl=18*Mathf.Cos(lag)+17*wind-26*ritual+41*burst;
                P(2+i*2,-cz*spread-pitch*.63f+14*run-68*strike*rake,5*peal,sx*spread);
                P(3+i*2,-cz*curl+17*Mathf.Sin(lag-.93f)-14*follow-18*strike,10*peal,sx*curl);
            }
            P(18,-6+7*peal+31*wind-22*strike,13*Mathf.Sin(t*1.36f),4*Mathf.Cos(t),Y*(.022f*peal+.057f*ritual-.044f*burst));
            P(19,-pitch*.39f,11*peal+21*burst,13*Mathf.Cos(t*1.38f));
            for(int i=-1;i<=1;i+=2)P(i<0?20:21,-pitch*.58f+17*Mathf.Sin(2.6f*t+i)+31*strike,4*peal,i*(21+13*peal+23*ritual));
        }

        // Salt Collector. A narrow waist lets the two muscular sections
        // of the trunk counter-rotate. The jaw pivots behind the eye line.
        void TideWolf()
        {
            Knot(Flesh,V(0,.058f,.163f),V(.427f,.46f,.549f));
            Knot(Blood,V(0,-.067f,-.19f),V(.294f,.267f,.463f));
            Cast(Leather,-Z*.694f-Y*.066f,Z*.117f,.241f,.309f);
            for(int s=-1;s<=1;s+=2){
                for(int k=0;k<8;k++){
                    float z=.403f-.117f*k;
                    Vector3 start=V(.079f*s,.409f-.024f*k,z);
                    Vector3 end=V((.284f-.021f*k)*s,-.39f+.027f*k,z-.157f);
                    Vector3 bend=V((.486f-.024f*k)*s,.084f-.014f*k,z-.072f);
                    Sinew((k==3 && s<0)?Blood:Bone,start,bend,end,.073f-.003f*k);
                    if(k<4) {
                        Leaf(k==1?Rust:Steel,start+Y*.103f,bend+X*.062f*s-Y*.194f,Z*.159f,X*(.115f*s)+Y*.127f,.49f);
                        Sinew(Rust,bend,bend+V(.076f*s,.193f,-.055f),bend+V(.157f*s,.401f-.061f*k,-.25f),.098f);
                    }
                }
                Sinew(Leather,V(.193f*s,.49f,.177f),V(.482f*s,-.051f,.049f),V(.16f*s,-.368f,-.074f),.075f);
            }
            for(int k=0;k<10;k++){
                float h=.557f-.031f*k+.043f*(k%2);
                Vector3 a=V(0,.392f-.034f*k,.443f-.116f*k);
                Knot(k==3?Blood:Rot,a,V(.122f,.131f,.087f));
                Sinew(k==3?Rust:Bone,a,a+V(.042f*(k%3-1),h*.63f,-.092f),a+V(.061f*(k%3-1),h,-.296f),.084f);
            }
            Node(0,-1,Y*1.031f);
            // A wet mane drapes over the remains of an iron collar.
            Knot(Flesh,V(0,.146f,.213f),V(.362f,.403f,.364f));
            Cast(Rust,Y*.161f+Z*.119f,Y*.21f+Z*.221f,.429f,.445f);
            for(int j=0;j<21;j++){
                float a=Tau*j/21;
                Vector3 d=V(Mathf.Sin(a),Mathf.Cos(a),0);
                Vector3 root=V(0,.214f,.207f)+d*.294f;
                Vector3 tip=root+d*(.262f+.051f*(j%3))-Z*(.226f+.101f*(j%4))-Y*.153f;
                Sinew(j%4==1?Leather:Dark,root,d*.212f+root-Z*.084f,tip,.107f);
                Sinew(j%6==1?Blood:Rot,root+Z*.033f,d*.233f+root-Z*.057f,tip+Y*.054f,.039f);
            }
            Node(1,0,Z*.302f+Y*.08f);
            // Skull, undercut brow and the upper half of the split muzzle.
            Knot(Rot,O,V(.348f,.302f,.359f));
            Knot(Dark,V(0,-.048f,.239f),V(.271f,.177f,.318f));
            Knot(Bone,V(0,.074f,.269f),V(.208f,.149f,.29f));
            Knot(Blood,V(0,-.076f,.333f),V(.194f,.097f,.237f));
            Knot(Dark,V(0,.036f,.531f),V(.144f,.106f,.09f));
            for(int s=-1;s<=1;s+=2) {
                Vector3 eye=V(s*.217f,.096f,.249f);
                Knot(Dark,eye,V(.101f,.097f,.094f));
                Knot(Light,eye+V(s*.026f,.006f,.079f),V(.029f,.011f,.019f));
                Sinew(Steel,eye-X*.136f*s+Z*.127f,eye+Y*.137f+Z*.078f,V(.352f*s,.271f,-.112f),.084f);
                Sinew(Bone,V(s*.183f,.196f,-.048f),V(s*.407f,.341f,-.181f),V(s*.423f,s<0?.469f:.637f,-.519f),.127f);
                Sinew(Rust,V(.148f*s,.051f,.392f),V(.314f*s,.021f,.041f),V(.51f*s,-.113f,-.237f),.093f);
                for(int i=0;i<7;i++){
                    Vector3 q=V(s*(.228f-.015f*i),-.092f,.051f+.071f*i);
                    float h=i==5?.295f:.118f+.025f*(i%3);
                    Sinew(i==1?Blood:Bone,q,q+V(s*.019f,-.52f*h,.042f),q+V(-s*.014f,-h,-.011f),i==5?.06f:.039f);
                }
            }
            TideScabs(V(.033f,.264f,.037f),Y,.048f);
            Node(2,1,V(0,.272f,.555f));
            Knot(Blood,V(0,-.058f,.248f),V(.197f,.092f,.327f));
            for(int s=-1;s<=1;s+=2){
                Sinew(Bone,X*.193f*s,V(.172f*s,-.113f,.382f),Z*.591f-Y*.076f,.081f);
                for(int k=0;k<5;k++){
                    Vector3 q=V(s*(.174f-.011f*k),-.037f,.162f+.091f*k);
                    Cast(k==1?Blood:Bone,q,q+V(.018f*s,k==4?.177f:.087f,.03f),.036f,0);
                }
            }
            Node(3,1,V(0,.141f,.514f));
            Sinew(Flesh,O,V(.011f,-.062f,.256f),V(-.041f,-.163f,.407f),.08f);
            Node(21,3,V(0,.021f,.26f));
            Knot(Leather,O,V(.338f,.319f,.342f));
            for(int s=-1;s<=1;s+=2)for(int i=0;i<4;i++) {
                Vector3 q=V(.173f*s,.113f,.121f-.082f*i);
                Sinew(i==1?Rust:Rot,q,q+V(.091f*s,.206f-i*.035f,-.051f),q+V(.139f*s,.376f-i*.055f,-.257f),.092f);
            }
            Node(4,0,V(0,-.079f,-.604f));
            for(int k=0;k<4;k++){
                float r=.13f-k*.019f;
                Cast(Blood,O,-Z*.247f,r,r-.026f);
                Knot(Rot,-Z*.132f,V(r*1.18f,r*1.13f,.087f));
                for(int s=-1;s<=1;s+=2){
                    Sinew(k==3?Rust:Bone,O,V(.126f*s,.038f,-.159f),V(.154f*s,.121f,-.318f),.057f);
                }
                Node(5+k,k==0?4:4+k,V(0,k==0?.138f:0,-.214f));
            }
            for(int s=-1;s<=1;s+=2){
                Sinew(Leather,O,Y*(-.207f),V(.071f*s,-.34f,-.008f),.029f);
                if(s==1)TideSkull(V(.083f,-.37f,.008f),.129f);
                else for(int i=0;i<3;i++)Rag(i==2?Blood:Cloth,O,V(-.151f*i,-.567f+.078f*i,-.168f*i),.152f);
                Node(22+(s+1)/2,1,V(.351f*s,-.065f,.169f));
            }
            for(int s=-1;s<=1;s+=2)for(int k=0;k<2;k++){
                int j=(s==-1?9:15)+k*3;
                bool front=k==0;
                Vector3 elbow=V(0,-.407f,front?-.134f:.18f);
                Vector3 ankle=V(0,front?-.43f:-.38f,front?.169f:-.227f);
                TideJoint(O,front?.219f:.181f,Flesh);
                Knot(Leather,elbow*.34f,V(front?.213f:.189f,.241f,.191f));
                Cast(Flesh,O,elbow,front?.197f:.179f,.112f);
                Leaf(Steel,O+X*(.227f*s)+Y*.158f,elbow+X*(.109f*s),Z*.216f,X*.092f,.439f);
                Sinew(Rust,Y*.141f+X*(.184f*s),elbow*.41f+X*(.296f*s),elbow+X*(.123f*s),.063f);
                Sinew(Blood,Z*.15f,elbow*.44f+Z*.194f,elbow+Z*.093f,.061f);
                Node(j,front?0:4,V(s*(front?.338f:.25f),front?-.051f:-.019f,front?.33f:0));
                TideJoint(O,.114f,Flesh);
                Cast(Rot,O,ankle,.118f,.089f);
                Sinew(Leather,O-Z*.066f,ankle*.53f-Z*.151f,ankle,.069f);
                Cast(Steel,ankle*.42f,ankle*.95f,front?.172f:.127f,.14f);
                Sinew(Rust,ankle*.85f,ankle*.35f-Z*.171f,ankle*.12f-Z*.242f,.106f);
                Node(j+1,j,elbow);
                Knot(Leather,V(0,-.048f,.068f),V(front?.192f:.155f,.094f,.193f));
                for(int i=-1;i<=1;i++){
                    Vector3 p=V(.099f*i,-.056f,.179f);
                    Knot(Flesh,p,V(.072f,.083f,.109f));
                    Sinew(i==0?Bone:Rot,p,p+V(.037f*i,.016f,.132f),p+V(.041f*i,-.079f,.211f),.063f);
                }
                Node(j+2,j+1,ankle);
            }
        }

        void TidePounce(float t)
        {
            float gait=Mathf.Sin(stride)*run,step=Mathf.Cos(stride)*run;
            float snarl=Mathf.Sin(2.19f*t),side=variant==1?-1f:1f;
            P(0,6*gait-11*wind+12*strike+5*flinch,4*step+7*side*strike,
                5*step-9*flinch+71*death,
                V(.048f*step,.023f*snarl+.046f*Mathf.Abs(gait)+.043f*wind+.134f*strike-.684f*death,
                  -.128f*wind+.228f*strike));
            P(1,-5*snarl-29*ritual+11*wind+9*follow-13*strike,
                side*(23*wind-31*strike-14*follow),-6*gait+13*flinch,
                Z*(.134f*strike-.11f*wind));
            P(2,6+5*snarl-17*wind-26*ritual+19*strike+11*death,8*Mathf.Sin(t),5*step+15*flinch);
            P(3,13+6*snarl+41*wind+32*ritual-13*strike+13*burst,-3*step,4*step);
            P(21,6*snarl+23*ritual-33*strike,11*Mathf.Sin(t*2.68f),11*step,-Z*(.222f*strike));
            for(int s=-1;s<=1;s+=2)P(22+(s+1)/2,16*gait+9*snarl+12*run-29*strike,14*step,s*(13+7*snarl+17*wind));
            P(4,-9*gait+15*wind,6*step,-6*step,Y*(.081f*gait-.071f*strike));
            for(int k=0;k<4;k++) {
                float wave=t*1.667f-.68f*k;
                P(5+k,7+11*Mathf.Cos(wave)+11*ritual+8*wind-12*strike,23*Mathf.Sin(wave),0);
            }
            for(int s=-1;s<=1;s+=2)for(int k=0;k<2;k++){
                int j=(s==-1?9:15)+k*3;
                float pair=k==0?s:-s;
                float lift=Mathf.Max(0,step*pair);
                float knee=(k==0?1:-1)*(28*lift+12*wind+37*death);
                float reach=k==0?(s==side?.88f:1.22f):-.44f;
                float pitch=-32*gait*pair-36*strike*reach+14*wind-15*lift-9*follow;
                P(j,pitch,7*s*strike,s*(4+17*death));
                P(j+1,knee,0,0);
                P(j+2,-pitch-knee+17*lift-12*strike,4*s,0);
            }
        }
    }
}
