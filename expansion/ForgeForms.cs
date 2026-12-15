using UnityEngine;

namespace Ire
{
    public sealed partial class BossArt
    {
        // All six foundry creatures have independent joint hierarchies. The
        // animation clock supplies strike/cast envelopes, never limb matrices.
        void ForgeBuild()
        {
            switch (design)
            {
                case 5: ForgeBrand(); break;
                case 6: ForgeSmith(); break;
                case 7: ForgeVessel(); break;
                case 8: ForgeRose(); break;
                case 9: ForgeDrake(); break;
                case 16: ForgeMatron(); break;
            }
        }

        void ForgePose()
        {
            switch (design)
            {
                case 5: ForgeBrandPose(); break;
                case 6: ForgeSmithPose(); break;
                case 7: ForgeVesselPose(); break;
                case 8: ForgeRosePose(); break;
                case 9: ForgeDrakePose(); break;
                case 16: ForgeMatronPose(); break;
            }
        }

        // Stripped hide bunched under the iron bands, with a single
        // unprotected seam running down the length of each limb.
        void ForgeLink(Vector3 end,float r,float tip)
        {
            Vector3 side=Vector3.Cross(end,Mathf.Abs(end.normalized.z)>.84f?X:Z).normalized;
            Vector3 front=Vector3.Cross(side,end).normalized;
            Cast(Leather,O,end,r*.84f,tip*.77f);
            Cast(Rot,O,.32f*end,.91f*r,1.15f*r);
            Cast(Flesh,.32f*end,.73f*end,1.14f*r,.86f*tip);
            Sinew(Blood,side*.53f*r,.43f*end+side*(1.1f*r),end+side*.43f*tip,.39f*r);
            Sinew(Rot,.10f*end,.29f*end+front*r,.76f*end,.61f*r);
            Sinew(Leather,O,.39f*end-side*r,end,.5f*r);
            Cast(Rust,end*.14f,end*.25f,r*1.15f,r*1.28f);
            Cast(Shell,end*.60f,end*.86f,r*1.07f,tip*1.06f);
            Cast(Trim,end*.59f,end*.63f,r*1.10f,r*1.10f);
            Cast(Steel,end*.86f,end*.89f,tip*1.12f,tip*1.09f);
            Knot(Leather,end,Vector3.one*tip);
        }

        void ForgeHeart(Vector3 p,float r)
        {
            Knot(Dark,p,V(r,1.22f*r,r*.66f));
            Knot(Blood,p+.33f*r*Z,V(.84f*r,1.02f*r,.6f*r));
            for(int k=-1;k<=1;k++){
                Vector3 a=V(k*.47f,.55f-k*.28f,.56f);
                Sinew(k==0?Light:Flesh,p+r*a,p+r*V(k*.31f,.19f,1f),p+r*V(.47f*k-.24f,-.79f,.66f),r*.18f);
            }
        }

        // A scorched ring of embers, with only the heart still alight.
        void ForgeBlaze(Vector3 p,float r,float h)
        {
            for(int k=0;k<5;k++){
                float a=k*Tau/5;
                Vector3 d=V(Mathf.Sin(a),0,Mathf.Cos(a));
                Sinew(k==1?Light:k==3?Rust:Blood,p+.5f*r*d,p+.65f*r*d+h*.16f*Y,
                    p+1.12f*r*d+h*(.33f+.18f*(k%3))*Y,.42f*r);
            }
            Sinew(Light,p,p+Y*h*.34f,p+Y*h-Z*(r*.68f),r*.49f);
            Jewel(Hot,p+.16f*h*Y,r*.29f);
        }

        // The sockets, cheekbones, missing teeth and broken septum remain
        // visible even on the heads that are sewn into a hood.
        void ForgeSkull(Vector3 p,float r,int skin,bool hood)
        {
            Vector3 a=r*X,b=r*Y,c=r*Z;
            Knot(skin,p+b*.24f,V(.85f,1,.83f)*r);
            Knot(Dark,p-.25f*b+.59f*c,V(.73f,.74f,.42f)*r);
            Knot(Leather,p-.87f*b+.62f*c,V(.51f,.25f,.39f)*r);
            for(int s=-1;s<=1;s+=2){
                Vector3 cheek=p+s*.61f*a-.29f*b+.68f*c;
                Knot(skin,cheek,V(.239f,.221f,.264f)*r);
                Sinew(skin,cheek-.04f*c,cheek-.45f*b-.07f*c,p-.94f*b+.65f*c,.214f*r);
                Vector3 socket=cheek+.37f*b-.25f*a*s+.17f*c;
                Knot(Dark,socket,V(.305f,.25f,.198f)*r);
                if(!hood)Knot(s<0?Light:Hot,socket+.19f*c,r*V(.093f,.043f,.051f));
                Sinew(skin,p+.16f*b+1.04f*c,socket+.235f*b+.09f*c,p+s*.82f*a+.39f*c,.183f*r);
                if(hood){
                    Rag(Cloth,p+.76f*s*a+.92f*b,p+1.41f*s*a-(2.5f+s*.46f)*b-.86f*c,r*.78f);
                    Rag(Blood,cheek-.39f*c,p+1.12f*s*a-1.93f*b-.51f*c,r*.326f);
                }
            }
            Prism(skin,p+.43f*b+.92f*c,p-.41f*b+1.24f*c,r*.20f,r*.17f);
            for(int k=-3;k<=3;k++){
                Vector3 q=p+.132f*k*a-.361f*b+c*(1.051f-.018f*k*k);
                if(!hood)Cast(k==2?Blood:Bone,q,q-b*(k==2?.067f:k%2==0?.14f:.202f),.063f*r,.028f*r);
            }
            if(hood) {
                Knot(Cloth,p+.79f*b-.21f*c,r*V(1.07f,.791f,1.03f));
                Sinew(Leather,p+.77f*a+.08f*b+.58f*c,p+.71f*b+.995f*c,p-.89f*a+.26f*b+.62f*c,.295f*r);
            }
        }

        // Rough bands of bone close over an exposed cavity.
        void ForgeCage(Vector3 p,float width,float h)
        {
            Knot(Blood,p,V(width*.55f,h,.093f));
            for(int s=-1;s<=1;s+=2)
                for(int k=0;k<5;k++){
                    float r=(k-2)*h*.36f;
                    Vector3 q=p+V(s*width*.93f,r+.045f,-width*.51f);
                    Vector3 m=p+V(s*width*.59f,r+.031f,.021f);
                    Vector3 e=p+V(s*width*(.11f+.071f*((k+3+s)%3)),r-.054f,.112f);
                    Cast(k==0?Blood:Bone,q,m,.042f,.028f);
                    Cast(k==3&&s==1?Blood:Bone,m,e,.031f,.009f);
                }
        }

        // Serit. The iron brand is held along the forward axis when she
        // lunges. Two layered wings lock shut behind the point on impact.
        void ForgeBrand()
        {
            Band(Shell,O,-.15f,.04f,.23f,.16f,.85f);
            Band(Trim,O,.02f,.10f,.19f,.18f,.85f);
            for(int i=-2;i<=2;i++){
                Vector3 p=V(.089f*i,-.07f,-.13f);
                Rag(i==-1?Blood:Cloth,p,p+V(.14f*i,-.86f+.15f*Mathf.Abs(i),-.39f),.21f);
            }
            for(int i=0;i<5;i++){
                Vector3 p=V(.078f*i-.139f,-.025f,.155f);
                Rag(i==1?Blood:Leather,p,p+V(.046f*i-.109f,-.49f+.15f*Mathf.Sin(i*2),.087f),.117f);
            }
            Node(0,-1,Y*1.025f);
            Band(Cloth,O,-.03f,.55f,.164f,.30f,.70f);
            Band(Steel,O,.40f,.58f,.323f,.275f,.76f);
            Band(Dark,O,.56f,.70f,.162f,.126f,1);
            for(int s=-1;s<=1;s+=2)
                for(int k=0;k<4;k++){
                    Vector3 p=V(.016f*s,.075f+.116f*k,.164f+.023f*k);
                    Vector3 q=V((.22f+.05f*k)*s,.21f+.117f*k,.014f);
                    Prism(k%2==0?Shell:Steel,p,q,.102f,.076f);
                    Wire(Trim,p-.02f*Y,q+.065f*Z,.016f);
                }
            ForgeCage(V(0,.288f,.188f),.306f,.224f);
            ForgeHeart(V(0,.455f,.246f),.084f);
            Node(1,0,Y*.067f);
            ForgeSkull(O,1f,Bone,true);
            for(int s=-1;s<=1;s+=2){
                Vector3 root=V(s*.61f,.87f,0);
                Vector3 bend=root+V(s*.81f,.59f,-.48f);
                Cast(Rust,root,bend,.421f,.255f);
                Cast(s==-1?Rim:Blood,bend,bend+V(s*.23f,s==-1?1.41f:.46f,.51f),.26f,s==-1?0:.169f);
            }
            Node(2,1,V(0,.781f,.077f),.161f);
            for(int i=0;i<2;i++){
                int s=2*i-1, b=3+i*7;
                ForgeLink(V(0,-.46f,.065f),.112f,.091f);
                Prism(Steel,V(s*.046f,.01f,0),V(s*.134f,-.447f,.081f),.089f,.076f);
                Node(b,0,V(.142f*s,-.04f,0));
                ForgeLink(V(0,-.438f,-.065f),.091f,.066f);
                Prism(Trim,V(0,.13f,.126f),V(0,-.39f,.016f),.10f,.049f);
                Cast(Shell,V(0,-.431f,-.077f),V(0,-.451f,.165f),.075f,.051f);
                Node(b+1,b,V(0,-.46f,.065f));
                ForgeLink(-Y*.343f,.081f,.081f);
                for(int n=0;n<3;n++)
                    Prism(n==0?Trim:Steel,-Y*(n*.06f),V(s*(.27f-n*.024f),.17f-.125f*n,-.19f),.11f,.076f);
                Node(b+2,1,V(s*.321f,.507f,0));
                ForgeLink(-Y*.33f,.103f,.068f);
                Jewel(Steel,-Y*.36f,.112f);
                Node(b+3,b+2,-Y*.34f);
                if(i==1){
                    Wire(Shell,-Z*.61f,Z*.91f,.038f);
                    for(int k=0;k<5;k++)
                        Wire(Trim,V(0,0,.13f+.146f*k),V(0,0,.16f+.146f*k),.059f);
                    Prism(Trim,-.5f*Z,-.75f*Z,.081f,.088f);
                    for(int t=-1;t<=1;t+=2){
                        Vector3 a=V(t*.148f,0,1.04f);
                        Cast(Steel,Z*.76f,a,.061f,.055f);
                        Cast(Rust,a,Z*1.38f,.058f,.007f);
                    }
                    Cast(Light,Z*.85f,Z*1.47f,.028f,0);
                }else{
                    for(int k=-1;k<=1;k++){
                        Vector3 a=V(.051f*k,.084f,0);
                        Cast(Trim,a,a+V(.04f*k,.085f,.14f),.033f,.018f);
                        Cast(Bone,a+V(.04f*k,.085f,.14f),a+Z*.246f,.025f,0);
                    }
                }
                Node(b+4,b+3,-Y*.36f);
                Vector3 elbow=V(s*.52f,.43f,-.10f);
                ForgeLink(elbow,.088f,.076f);
                for(int k=0;k<4;k++){
                    Vector3 root=k*elbow*.24f;
                    Rag(k==1?Blood:Leather,root,root+V(.29f*s,-.42f-.09f*k,-.16f),.203f);
                }
                Node(b+5,1,V(.11f*s,.49f,-.168f));
                Knot(Rot,O,V(.12f,.102f,.08f));
                Vector3 prev=O;
                for(int k=0;k<7;k++){
                    Vector3 p=V(s*.024f*k,-k*.033f,0);
                    Vector3 e=p+V(s*(.84f-.071f*k),.359f-k*.19f,-.33f);
                    if(s==1 && (k==1||k==4))e*=.51f;
                    Vector3 bend=e*.69f+.17f*Y;
                    Cast(Rust,p,bend,.067f,.034f);
                    Sinew(k==1?Blood:Bone,bend,e,e+V(.071f*s,-.16f,.012f),.042f);
                    if(k>0){
                        Vector3 tear=(prev+e)*.441f;
                        int skin=k==3?Blood:k%2==0?Leather:Rot;
                        Quad(skin,p,prev*.89f,tear,e*.84f,Z);
                        Quad(skin,p,prev*.89f,tear,e*.84f,-Z);
                        Rag(k%2==0?Cloth:Blood,tear,tear+V(-s*.109f,-.19f-.047f*k,.04f),.108f);
                    }
                    prev=e;
                }
                Node(b+6,b+5,elbow);
                Rag(Blood,O,V(.069f*s,-.41f-s*.085f,-.09f),.089f);
                Sinew(Flesh,O,V(.02f*s,-.17f,.02f),V(.09f*s,-.51f,-.03f),.041f);
                Node(17+i,b+6,V(.39f*s,-.32f,-.19f));
            }
        }

        void ForgeBrandPose()
        {
            float breath=Mathf.Sin(age*3.1f), step=Mathf.Sin(stride);
            float drive=strike-.74f*wind, cast=ritual-burst;
            float cut=variant==1?1:variant==2?-1:0;
            P(0,5*run+7*drive+77*death,6*step*run-9*wind,9*flinch,
              V(0,.016f*breath+.037f*run*Mathf.Abs(step)-.12f*wind-.13f*flinch-.83f*death,.20f*drive));
            P(1,7*drive-14*cast-16*flinch,-12+31*wind-22*strike-20*follow+cut*(52*wind-55*follow),-6*wind+10*follow);
            P(2,-8*drive+10*cast-3*breath,13-19*wind+14*strike,5*breath+22*death);
            for(int i=0;i<2;i++){
                int s=i*2-1,b=3+7*i;
                float f=run*step*s,lift=run*Mathf.Max(0,s*Mathf.Cos(stride));
                P(b,-8+33*f-24*lift-20*wind+17*drive*s,7*s,s*(8+25*death));
                P(b+1,10+44*lift+29*wind-25*death,0,0);
                P(b+2,(i==1?-21-49*drive-69*ritual+27*follow:-33-51*wind+41*strike-96*cast)-18*f,
                  i==1?cut*(22*wind-49*follow):0,s*(14+11*breath+23*ritual+20*death));
                P(b+3,(i==1?-39+18*strike-34*wind:-28-33*strike)+22*death,0,-14*s);
                P(b+4,i==1?26+22*wind+53*strike-15*follow+66*ritual:56+35*strike,
                  i==1?12-28*wind+cut*53*strike:0,-s*9);
                P(b+5,13*breath+17*wind,s*(13+44*strike-23*ritual+55*death),s*(8*breath+phase*5+17*wind-25*strike+24*ritual-51*death));
                P(17+i,-12+21*Mathf.Sin(age*4.6f+s)+36*run+52*strike-17*follow,11*breath,s*(15*wind-17*burst));
                P(b+6,7*breath,s*(12+29*strike),s*(-17+12*Mathf.Sin(age*3.1f-.74f)+18*burst-45*death));
            }
        }

        // Orren. A pair of travelling power hammers hangs from giant
        // counterweighted shoulders. Each telescoping ram has its own recoil.
        void ForgeSmith()
        {
            Band(Shell,O,-.108f,.126f,.32f,.286f,.79f);
            Band(Trim,O,.078f,.16f,.324f,.32f,.8f);
            for(int j=-2;j<=2;j++){
                Vector3 p=V(.131f*j,0,.20f-.029f*Mathf.Abs(j));
                Rag(j%2==0?Leather:Blood,p,p+V(.061f*j,-.61f+.13f*Mathf.Abs(j),.16f),.211f);
            }
            Node(0,-1,Y*.85f);
            Knot(Leather,V(0,.206f,0),V(.377f,.332f,.341f));
            Knot(Flesh,V(0,.49f,0),V(.558f,.341f,.35f));
            Knot(Rot,V(-.08f,.633f,-.16f),V(.578f,.366f,.36f));
            for(int s=-1;s<=1;s+=2){
                Vector3 chest=V(.223f*s,.49f,.245f);
                Knot(s<0?Flesh:Rot,chest,V(.312f,.24f,.162f));
                Sinew(Leather,V(.368f*s,.765f,.183f),chest+.18f*Z,V(.092f*s,.056f,.266f),.126f);
                // Uneven rivets along the exposed edge of the harness.
                for(int j=0;j<4;j++){
                    float f=.154f+.059f*j;
                    Jewel(Trim,V(s*f,.274f+j*.115f,.472f-.014f*j),.031f);
                }
                Vector3 root=V(.24f*s,.53f,-.312f);
                Vector3 knee=root+V(s*.15f,.329f,-.22f);
                Vector3 flue=knee+V(s*.11f,.383f+.087f*s,.12f);
                Cast(Leather,root,knee,.212f,.168f);
                Cast(Rust,knee,flue,.17f,.107f);
                Cast(Steel,flue-.121f*Y,flue,.141f,.119f);
                Cast(Dark,flue,flue+.02f*Y,.096f,.092f);
                Sinew(Blood,root-.142f*Z,knee-.153f*Z,flue,.062f);
            }
            // A slashed hide apron buckled under the exposed sternum.
            Rag(Leather,V(.015f,.379f,.443f),V(.015f,-.09f,.323f),.484f);
            Cast(Shell,V(-.237f,.103f,.333f),V(.241f,.171f,.398f),.069f,.057f);
            for(int k=-2;k<=2;k++){
                Jewel(k==-1?Rim:Rust,V(.102f*k,.136f+.014f*k,.425f+.013f*k),.039f);
            }
            ForgeHeart(V(0,.403f,.409f),.12f);
            Node(1,0,Y*.088f);
            ForgeSkull(O,1.03f,Rot,false);
            // A smith's broken jaw held closed by a lopsided iron guard.
            for(int k=-3;k<=3;k++){
                float ax=.218f*k;
                Vector3 hook=V(ax,-.74f,1.15f-.024f*k*k);
                Cast(k<0?Steel:Rust,hook,hook+V(ax*.161f,.57f-.09f*k,.16f),.116f,.054f);
                if(k%2==0) Sinew(Blood,hook,hook-.34f*Y,hook+V(-.246f,-.72f-k*.104f,-.39f),.093f);
            }
            Cast(Shell,V(-.806f,-.52f,1.073f),V(.771f,-.63f,1.10f),.161f,.158f);
            Node(2,1,V(0,.786f,.349f),.183f);
            for(int i=0;i<2;i++){
                int s=i*2-1,b=3+6*i;
                ForgeLink(-Y*.36f,.168f,.147f);
                Cast(Steel,V(.171f*s,0,0),V(.171f*s,-.30f,.06f),.076f,.095f);
                Node(b,0,V(s*.197f,-.017f,0));
                ForgeLink(-Y*.36f,.14f,.108f);
                Band(Trim,V(0,-.322f,.058f),-.114f,-.034f,.169f,.166f,1.38f);
                Band(Shell,V(0,-.322f,.058f),-.035f,.093f,.17f,.12f,1.35f);
                Jewel(Steel,V(0,-.037f,.139f),.142f);
                Node(b+1,b,-Y*.36f);
                Vector3 q=V(.245f*s,-.41f,0);
                ForgeLink(q,.225f,.157f);
                Knot(Flesh,q*.45f,V(.247f,.309f,.281f));
                if(i==0){
                    Knot(Shell,V(-.096f,.037f,0),V(.364f,.272f,.344f));
                    for(int k=0;k<4;k++){
                        Vector3 basePoint=V(-.171f-.062f*k,.19f-.069f*k,.21f-.12f*k);
                        Cast(k==1?Rust:Steel,basePoint,basePoint+V(-.229f,.362f-.053f*k,-.057f),.112f,.008f);
                    }
                } else {
                    Sinew(Blood,V(.025f,.047f,.221f),V(.147f,-.105f,.293f),q+.12f*Z,.079f);
                    Knot(Rot,V(.16f,.09f,-.004f),V(.235f,.192f,.261f));
                    Cast(Bone,V(.193f,.116f,0),V(.314f,.33f,.066f),.092f,.046f);
                }
                Node(b+2,1,V(.512f*s,.524f,0));
                Cast(Trim,-X*.19f,X*.19f,.16f,.16f);
                ForgeHeart(V(0,0,.148f),.11f);
                Band(Shell,O,-.42f,0,.153f,.162f,1);
                for(int k=0;k<4;k++) Band(k==2?Rust:Steel,O,-.155f-.089f*k,-.108f-.089f*k,.19f,.19f,1);
                Node(b+3,b+2,q);
                Wire(Rim,Y*.57f,-Y*.16f,.087f);
                Turn(Trim,O,-.075f,.045f,.259f,.175f,1,8,true);
                Turn(Steel,O,-.365f,-.072f,.28f,.26f,1,8,true);
                for(int k=0;k<8;k++){
                    float a=k*Tau/8f;
                    Vector3 d=V(Mathf.Cos(a),0,Mathf.Sin(a));
                    Wire(k%2==0?Rust:Trim,d*.269f-.321f*Y,d*.254f-.116f*Y,.021f);
                    if(k%3!=1)Sinew(Blood,d*.297f-.282f*Y,d*.317f-.41f*Y,d*.31f-.526f*Y,.038f);
                }
                Band(Dark,O,-.43f,-.36f,.309f,.287f,1);
                Band(Rim,O,-.502f,-.43f,.304f,.31f,1);
                Band(Blood,O,-.511f,-.503f,.29f,.27f,1);
                Node(b+4,b+3,-Y*.405f);
                ForgeBlaze(O,.094f,.249f);
                Node(b+5,1,V(.50f*s,1.269f+s*.087f,-.412f));
            }
            // The broken yoke. A captive skull hangs from each end.
            Cast(Rust,V(-.707f,.249f,-.155f),V(.714f,.143f,-.04f),.109f,.072f);
            Cast(Leather,V(.082f,-.251f,0),V(.039f,.434f,-.17f),.119f,.081f);
            for(int i=-1;i<=1;i+=2){
                Cast(Bone,V(.674f*i,.186f,-.093f),V(.855f*i,.40f+.09f*i,-.11f),.084f,.012f);
            }
            Node(15,1,V(0,.73f,-.39f));
            for(int i=0;i<2;i++){
                int s=2*i-1;
                Wire(Rust,O,-Y*.279f,.02f);
                ForgeSkull(-Y*.338f,.112f,Bone,false);
                Rag(Blood,-Y*.398f,V(.093f*s,-.701f,-.063f),.103f);
                Node(16+i,15,V(.707f*s,.19f,-.106f));
            }
            Rag(Leather,O,V(-.032f,-.643f,.121f),.399f);
            Rag(Blood,V(-.069f,0,.04f),V(.082f,-.505f,.119f),.136f);
            Node(18,0,V(0,.017f,.323f));
        }

        void ForgeSmithPose()
        {
            float walk=Mathf.Sin(stride), breath=Mathf.Sin(age*2.64f);
            float bias=variant==2?0:variant==0?1:-1;
            P(0,4*run-10*wind+13*strike+36*death,7*run*walk,4*walk*run-12*death,
              V(.064f*run*walk,.026f*breath+.057f*run*Mathf.Abs(walk)-.147f*strike-.088f*burst-.56f*death,.103f*strike));
            P(1,4+7*run-14*wind+9*strike-26*flinch+28*death,bias*(37*wind-28*strike-15*follow),bias*(-11*wind+13*strike));
            P(2,-4+4*breath+12*wind-17*strike+17*death,-15*bias*wind,6*flinch);
            for(int i=0;i<2;i++){
                int s=i*2-1,b=3+6*i;
                float near=s*bias<0?.21f:1;
                float lift=run*Mathf.Max(0,s*Mathf.Cos(stride));
                float pull=near*wind, hit=near*strike;
                P(b,-13+28*run*walk*s-18*lift-22*strike-47*death,6*s,s*9);
                P(b+1,18+38*lift+22*strike+61*death,-5*s,0);
                P(b+2,5-21*run*walk*s-116*pull-31*hit-109*ritual+23*follow-12*phase,
                    s*(8-30*hit),s*(14+26*pull-14*hit+16*ritual+14*death));
                P(b+3,-33-12*breath-14*pull+21*hit-39*ritual+24*burst+23*death,0,-11*s);
                P(b+4,-11*hit+16*follow,0,0,Y*(.213f*pull-.325f*hit-.29f*burst+.082f*follow));
                P(b+5,9*breath,age*71*s,8*breath,Y*(.025f*Mathf.Sin(age*14+s)+.051f*ritual));
                P(16+i,-9+19*run*walk*s+32*strike-16*follow,127+35*Mathf.Sin(age*2.5f+s),
                   s*(23+12*breath+17*wind+22*burst));
            }
            P(15,4*breath,0,3*breath-6*bias*(strike-wind));
            P(18,-6-14*run*Mathf.Abs(walk)-25*strike-17*burst,11*bias*wind,7*walk*run);
        }

        // The Last Crucible. A foundry vat carried on two opposing tripods.
        // Its crown splits to release the last unconsumed prisoner.
        void ForgeVessel()
        {
            Band(Dark,O,-.17f,.14f,.375f,.602f,.93f);
            Band(Trim,O,.07f,.153f,.611f,.625f,.93f);
            Band(Shell,O,.15f,.69f,.604f,.682f,.93f);
            Band(Steel,O,.66f,.79f,.705f,.721f,.93f);
            Band(Trim,O,.77f,.853f,.742f,.731f,.93f);
            Knot(Blood,V(0,.778f,0),V(.666f,.164f,.641f));
            for(int k=0;k<16;k++){
                float a=k*Tau/16;
                Vector3 d=V(Mathf.Cos(a),0,.93f*Mathf.Sin(a));
                Vector3 seam=.68f*d+.427f*Y;
                Knot(k%3==0?Rot:Flesh,seam,V(.152f,.277f,.143f));
                Sinew(Blood,.63f*d+.79f*Y,seam+d*.127f,.662f*d+.138f*Y,.073f);
                Cast(k%2==0?Steel:Rust,.633f*d+.09f*Y,.795f*d+.69f*Y,.077f,.045f);
                Jewel(Trim,.787f*d+.55f*Y,.049f);
                if(k%2==0) Cast(k==6?Blood:Bone,.69f*d+.76f*Y,.822f*d+(1.048f+.12f*Mathf.Cos(k))*Y,.118f,.016f);
                if(k%3==0) Rag(k==3?Leather:Blood,seam+.11f*d,seam+.141f*d-Y*(.643f+.143f*Mathf.Sin(k)),.169f);
            }
            // Jagged portcullis bolted to the front of the vat.
            for(int t=-3;t<=3;t++){
                Vector3 q=V(t*.128f,.701f,.771f-.011f*t*t);
                Cast(Rust,q,q+V(.012f*t,-.297f+.045f*Mathf.Abs(t),.096f),.079f,.011f);
                Jewel(Trim,q+.079f*Z,.041f);
            }
            ForgeHeart(V(0,.38f,.72f),.213f);
            Node(0,-1,Y*.935f);
            Knot(Rot,V(0,.06f,0),V(.273f,.321f,.198f));
            ForgeCage(V(0,.11f,.158f),.246f,.198f);
            ForgeBlaze(V(0,.174f,-.178f),.235f,.52f);
            Node(1,0,Y*.88f);
            ForgeSkull(O,.143f,Flesh,false);
            Node(22,1,V(0,.421f,.024f));
            for(int k=0;k<2;k++){
                int side=k*2-1;
                Vector3 bend=V(.143f*side,.133f,-.058f);
                Vector3 palm=V(.108f*side,.389f,.115f);
                Cast(Flesh,O,bend,.087f,.043f);
                Cast(Bone,bend,palm,.054f,.037f);
                Sinew(Blood,O,bend+.052f*Z,palm,.037f);
                Knot(Rot,palm,V(.055f,.077f,.057f));
                for(int n=-2;n<=2;n++){
                    Vector3 tip=palm+V(.053f*n,.163f-.031f*Mathf.Abs(n),.017f*n);
                    Sinew(Bone,palm,tip,tip+.035f*Z,.021f);
                }
                Node(23+k,1,V(.201f*side,.233f,0));
            }
            for(int i=0;i<2;i++){
                int s=2*i-1,b=2+10*i;
                for(int leg=0;leg<3;leg++){
                    int f=leg-1;
                    Vector3 knee=V(s*(.52f-.12f*Mathf.Abs(f)),.25f,.34f*f);
                    ForgeLink(knee,.127f,.122f);
                    Prism(Steel,.08f*Y,knee+.24f*Y,.17f,.127f);
                    Node(b+2*leg,0,V(.43f*s,.053f,.325f*f));
                    Vector3 foot=V(.12f*s,-1.228f,.19f*f);
                    ForgeLink(foot,.149f,.037f);
                    Cast(Trim,.07f*Y,.272f*Y+.09f*s*X,.134f,0);
                    Prism(Steel,knee*.204f,foot*.84f,.103f,.132f);
                    Node(b+2*leg+1,b+2*leg,knee);
                }
                // Two sculpted halves of the crowned horned cover.
                Vector3 axis=X*s*.39f;
                for(int k=-6;k<6;k++){
                    float a=k*Tau/24,c=(k+1)*Tau/24;
                    Vector3 m=V(s*Mathf.Cos(a),0,Mathf.Sin(a)), n=V(s*Mathf.Cos(c),0,Mathf.Sin(c));
                    Vector3 p=.626f*m-axis,q=.626f*n-axis,r=.366f*n+.33f*Y-axis,t=.366f*m+.33f*Y-axis;
                    Quad(k%2==0?Shell:Steel,p,q,r,t,m+Y);
                    Face(Trim,r,t,.34f*Y-axis,Y);
                    Face(Dark,p,q,-axis,-Y);
                    Wire(Rim,p,q,.029f);
                }
                Vector3 horn=V(.47f*s,.439f,-.116f);
                Cast(Trim,O,horn,.194f,.103f);
                Cast(Bone,horn,V(.591f*s,s<0?.819f:.568f,.07f),.112f,s<0?0:.059f);
                for(int j=0;j<5;j++){
                    Vector3 a=V(-s*.341f,.26f,.184f*j-.337f);
                    Sinew(Flesh,a,a+.125f*s*X+.115f*Y,a+.274f*s*X,.074f);
                    Cast(Bone,a,a+V(-s*.045f,-.31f-.04f*Mathf.Sin(j),.019f),.039f,.008f);
                }
                Prism(Dark,V(-.41f*s,.224f,.459f),V(.18f*s,.254f,.364f),.105f,.11f);
                Sinew(Blood,V(-.337f*s,.156f,.541f),V(-.166f*s,.224f,.511f),V(.126f*s,.247f,.424f),.055f);
                Node(b+6,0,V(.39f*s,.87f,0));

                // Segmented claws lower from the lip to catch the player.
                Vector3 fore=V(.227f*s,-.28f,.485f);
                ForgeLink(fore,.159f,.127f);
                Node(b+7,0,V(.455f*s,.49f,.414f));
                for(int n=0;n<2;n++){
                    float dir=n==0?-1:1;
                    Vector3 a=V(.155f*dir,-.031f,.37f);
                    Cast(Steel,O,a,.154f,.098f);
                    Cast(Trim,a,V(.047f*dir,-.017f,.746f),.11f,0);
                    Sinew(Blood,V(.046f*dir,.054f,.21f),a+.075f*Y,V(.057f*dir,0,.677f),.057f);
                    for(int t=0;t<4;t++) {
                        Vector3 root=a+V(-.029f*t*dir,0,.069f*t);
                        Cast(Bone,root,root-.113f*dir*X+.064f*Z,.037f,.006f);
                    }
                    Node(b+8+n,b+7,fore);
                }
            }
        }

        void ForgeVesselPose()
        {
            float steam=Mathf.Sin(age*4.1f);
            float open=ritual+.43f*wind+.06f*phase+.035f*steam;
            float mode=variant==1?1:variant==0?-1:0;
            P(0,-5*wind+9*strike+6*burst+25*death,mode*(16*wind-13*strike),flinch*9,
                V(0,.024f*steam+.04f*run*Mathf.Abs(Mathf.Sin(stride))-.137f*wind-.111f*burst-.71f*death,.194f*strike));
            float heave=Mathf.Clamp01(open+.29f*burst);
            P(1,8*steam-27*heave,17*steam+11*flinch,6*steam,Y*(-.388f+.615f*heave-.265f*death));
            P(22,22-61*heave+11*steam+19*flinch,19*Mathf.Sin(age*8),13*steam);
            for(int k=0;k<2;k++){
                int side=2*k-1;
                float spasm=Mathf.Sin(age*11.27f+3*k);
                P(23+k,12*spasm-63*(1-heave)+22*burst,side*(11*steam+16*wind),side*(36-64*heave+11*spasm));
            }
            for(int i=0;i<2;i++){
                int s=2*i-1,b=2+10*i;
                for(int leg=0;leg<3;leg++){
                    float a=stride+i*Mathf.PI+leg*Mathf.PI;
                    float lift=run*Mathf.Max(0,Mathf.Cos(a));
                    P(b+2*leg,0,s*Mathf.Sin(a)*run*22f,s*(lift*17+15*wind-29*death));
                    P(b+2*leg+1,12*run*Mathf.Sin(a),0,s*(-26*lift-6*wind+69*death));
                }
                P(b+6,0,0,-s*(56*open+71*death),V(.18f*open*s,.08f*burst,0));
                float bite=mode*s<0?.26f:1;
                P(b+7,-13*steam-68*wind*bite+9*strike+44*death,
                    s*(17*wind-21*strike*bite+39*ritual-8*follow),s*(8*steam+29*wind),
                    V(0,0,bite*(.173f*strike-.19f*wind)));
                for(int n=0;n<2;n++) P(b+8+n,9*follow,(n*2-1)*(11+28*wind+17*ritual-16*strike-8*burst),0);
            }
        }

        // The Cinder Bride. The train is a tangle of half-buried,
        // jointed roots. The torn veil is nailed to the back of the skull.
        void ForgeRose()
        {
            Knot(Cloth,V(0,-.108f,0),V(.247f,.314f,.203f));
            Knot(Leather,V(0,.224f,0),V(.16f,.201f,.121f));
            Knot(Rot,V(0,.439f,0),V(.236f,.157f,.164f));
            ForgeCage(V(0,.333f,.121f),.249f,.173f);
            Sinew(Flesh,V(-.131f,.054f,.107f),V(.054f,.261f,.219f),V(.089f,.476f,.172f),.047f);
            for(int s=-1;s<=1;s+=2){
                Vector3 shoulder=V(s*.236f,.52f,.033f);
                Knot(s<0?Flesh:Cloth,shoulder,V(.132f,.098f,.14f));
                for(int k=0;k<3;k++){
                    Vector3 p=V(s*(.114f+.066f*k),.435f,.126f-.091f*k);
                    Rag(k==1?Blood:Cloth,p,p+V(.23f*s,-.391f-.156f*k,-.297f),.187f);
                    Cast(Rust,shoulder-.071f*k*Z,shoulder+V(.12f*s,.228f-.039f*k,-.135f*k),.041f,.008f);
                }
            }
            ForgeHeart(V(0,.361f,.207f),.092f);
            Cast(Flesh,Y*.513f,Y*.716f,.088f,.057f);
            Node(0,-1,Y*1.13f);
            ForgeSkull(O,1f,Bone,true);
            for(int t=0;t<3;t++){
                Vector3 left=V(-.792f,.48f-.21f*t,.613f);
                Vector3 mid=V(.073f,.323f-.213f*t,1.061f);
                Vector3 right=V(.792f,.203f-.113f*t,.626f);
                Cast(t==1?Blood:Leather,left,mid,.102f,.143f);
                Cast(t==1?Blood:Leather,mid,right,.143f,.112f);
            }
            Rag(Blood,V(.341f,.24f,.923f),V(.694f,-1.669f,1.23f),.21f);
            Node(1,0,V(0,.737f,.086f),.147f);
            for(int k=0;k<8;k++){
                float a=k*Tau/8;
                Vector3 d=V(Mathf.Sin(a),0,Mathf.Cos(a));
                Vector3 side=Vector3.Cross(d,Y);
                Vector3 knee=d*.25f-Y*.477f;
                Leaf(k%2==0?Cloth:Leather,.16f*Y,knee-Y*.112f,side*.229f,d*.138f,.67f);
                Sinew(k==0?Blood:Rot,O,knee*.46f+.11f*d,knee,.109f);
                Knot(k%3==0?Blood:Leather,knee,V(.098f,.079f,.108f));
                if(k%2==0)Rag(Cloth,O,knee-.18f*Y+d*.031f,.232f);
                Node(2+2*k,0,d*.182f);
                Vector3 hem=(.112f+.052f*Mathf.Sin(k))*d-.552f*Y;
                Leaf(k%3==0?Blood:Cloth,.17f*Y,hem,side*.218f,d*.091f,.44f);
                Sinew(k==3?Rot:Bone,O,.5f*hem+.064f*d,hem,.079f);
                for(int t=-1;t<=1;t+=2){
                    Vector3 bramble=.137f*t*side+.087f*d-.23f*Y;
                    Vector3 spur=hem+.151f*d+.104f*t*side;
                    Sinew(t==1?Leather:Blood,O,bramble,spur,.041f);
                    Cast(Bone,bramble,bramble+.12f*d+.051f*Y,.028f,0);
                    Rag(k%3==0?Cloth:Blood,bramble,spur+.065f*Y,.087f);
                }
                Node(3+2*k,2+2*k,knee);
            }
            for(int i=0;i<2;i++){
                int s=2*i-1,b=18+i*6;
                Vector3 arm=V(s*.156f,-.262f,0);
                ForgeLink(arm,.059f,.041f);
                Node(b,0,V(.278f*s,.485f,0));
                ForgeLink(-Y*.309f,.075f,.045f);
                for(int k=0;k<3;k++)
                    Rag(k==2?Blood:Cloth,O,V(.087f*s,-.519f+.11f*k,-.18f+.09f*k),.11f);
                Node(b+1,b,arm);
                for(int n=0;n<3;n++){
                    Vector3 e=V(.114f*s,-.271f,-.014f);
                    Sinew(Leather,O,.55f*e+.057f*Z,e,.069f);
                    Cast(Blood,O,e,.035f,.043f);
                    Cast(Bone,.5f*e,.5f*e+X*(s*.117f)+.064f*Y,.038f,0);
                    if(n==2){
                        Knot(Blood,e,V(.124f,.144f,.117f));
                        for(int j=0;j<9;j++){
                            Vector3 dir=Ray(j*Tau/9);
                            Vector3 bent=e+dir*.166f;
                            Cast(j%2==0?Rust:Flesh,e,bent,.069f,.038f);
                            Cast(Bone,bent,bent-(.12f+.053f*Mathf.Sin(j))*Y+.034f*Z,.039f,.005f);
                        }
                        ForgeHeart(e+.114f*Z,.067f);
                    }
                    Node(b+2+n,b+1+n,n==0?-Y*.31f:e);
                }
                for(int k=0;k<5;k++){
                    Vector3 p=V(.039f*k*s,0,-.025f*k);
                    Vector3 e=p+V(.117f*k*s,-1.049f-.104f*k,-.49f-k*.071f);
                    Rag(k==1?Blood:k==4?Leather:Cloth,p,e,.236f);
                    Sinew(k%3==0?Blood:Dark,p,.66f*e+.073f*Z,e-.084f*Y,.045f);
                }
                Node(b+5,0,V(.12f*s,.807f,-.089f));
            }
            // A shattered iron wreath, held in place by straining tendons.
            Arc(Rust,O,X,Y,-19,111,.489f,.027f);
            Arc(Steel,O,X,Y,111,104,.493f,.022f);
            for(int j=0;j<13;j++){
                if(j==5||j==9)continue;
                Vector3 d=Ray(j*.285f-.071f);
                Vector3 tip=d*(.654f+.113f*Mathf.Sin(7*j))-.074f*Z;
                Cast(j==2?Bone:Rust,d*.44f,tip,.047f,.009f);
                if(j%2==0) Rag(j==2?Blood:Cloth,d*.46f,d*.461f-(.41f+.201f*Mathf.Sin(j))*Y-.13f*Z,.072f);
            }
            Node(30,0,V(0,.594f,-.207f));
            Knot(Blood,O,V(.153f,.091f,.064f));
            for(int i=-3;i<=3;i++){
                Vector3 q=V(.039f*i,0,.091f-.005f*i*i);
                Cast(Bone,q,q+V(.008f*i,.117f-.019f*Mathf.Abs(i),.017f),.016f,.004f);
                if(i%2==0) Rag(i==2?Flesh:Blood,q,q+V(.024f*i,-.323f+.045f*i,.087f),.061f);
            }
            Node(31,0,V(0,-.147f,.252f));
        }

        void ForgeRosePose()
        {
            float breathe=Mathf.Sin(2.3f*age), sway=Mathf.Sin(stride);
            float hand=variant==1?-1:1;
            float dance=hand*(63*wind-49*strike-86*follow);
            P(0,3+16*run+14*strike-18*wind-23*flinch+33*death,dance+7*sway*run+9*breathe,
              3*breathe+hand*(9*wind-14*strike)+16*death,V(.06f*breathe,.053f*breathe+.188f*ritual-.13f*burst-.94f*death,.167f*strike));
            P(1,-8*breathe-10*run+11*wind-6*strike,-.49f*dance,7*breathe+17*flinch+22*death);
            for(int k=0;k<8;k++){
                float a=k*Tau/8, x=Mathf.Sin(a), z=Mathf.Cos(a);
                float turn=Mathf.Sin(3.41f*age-k*.83f), wave=Mathf.Sin(3.41f*age-k*.83f-.64f);
                float flare=4*turn+9*run+4*phase+47*ritual+22*strike+46*death;
                float tip=7*wave+24*burst-7*run+7*death;
                P(2+2*k,-z*flare,18*strike-6*run+9*ritual,x*flare);
                P(3+2*k,-z*tip,17*follow+9*wave,x*tip);
            }
            for(int i=0;i<2;i++){
                int s=i*2-1,b=18+i*6;
                float lead=(s==hand||variant==2)?1:.23f;
                P(b,16*run-58*wind*lead-61*strike*lead-91*ritual+33*death,
                    s*(4-26*strike),s*(14+7*breathe+33*wind+16*strike+48*ritual-14*death));
                P(b+1,-32-38*lead*strike-23*ritual+27*death,-s*23*strike,s*13);
                for(int n=0;n<3;n++){
                    float wave=Mathf.Sin(age*3.2f-.72f*n+i);
                    P(b+2+n,16+10*wave+13*run-9*lead*wind-16*lead*strike+13*n*follow+18*death,
                        s*(11*wave-38*lead*strike+18*ritual),s*(5*wave-14+13*ritual+17*follow));
                }
                P(b+5,2+8*run+3*breathe+14*strike+23*ritual,
                    -.43f*dance,s*(-11+6*breathe+9*ritual+6*strike+39*death));
            }
            P(30,6*breathe,0,-11+5*breathe+19*ritual+46*death);
            float shudder=Mathf.Sin(8.33f*age);
            P(31,-14*shudder+49*wind+27*ritual,11*breathe,7*shudder,
                V(.019f*shudder,-.121f*wind-.052f*ritual,.058f*strike));
        }

        // Ashmouth. Six walking legs, a long feeding neck, independently
        // hinged mandibles and a tail of linked cinder baskets.
        void ForgeDrake()
        {
            Knot(Rot,V(0,-.026f,-.082f),V(.468f,.47f,.806f));
            Knot(Flesh,V(-.124f,.079f,.121f),V(.393f,.441f,.498f));
            for(int k=0;k<7;k++){
                float r=.457f-.022f*k;
                Vector3 p=V(0,0,.39f-.172f*k);
                Knot(k%2==1?Leather:Shell,p+.298f*Y,V(.274f,.211f,.14f));
                for(int s=-1;s<=1;s+=2){
                    Vector3 rib=p+V(r*s,.032f,.078f);
                    Vector3 end=p+V(.292f*s,-.406f+.097f*Mathf.Sin(k+s),-.031f);
                    Knot(s==1&&k==3?Blood:Rot,rib-.08f*s*X,V(.155f,.238f,.153f));
                    Sinew(Blood,p+.361f*Y,rib+.069f*X*s,end,.096f);
                    if(s==1&&k==3)continue;
                    Cast(k==1?Rust:Bone,p+V(.113f*s,.381f,0),rib+.113f*s*X,.098f,.063f);
                    Cast(Bone,rib+.113f*s*X,end,.064f,.014f);
                    if(k%2==0)Prism(Steel,p+V(.095f*s,.358f,0),p+V((r+.223f)*s,.15f,-.288f),.141f,.114f);
                }
                Cast(Rust,p+.34f*Y,p+V(.068f*Mathf.Cos(k),.731f-.04f*k,-.19f),.098f,0);
            }
            Node(0,-1,Y*.911f);
            for(int k=0;k<2;k++){
                Vector3 e=V(0,.199f,.228f);
                ForgeLink(e,.321f-.047f*k,.28f-.051f*k);
                for(int s=-1;s<=1;s+=2)Cast(Trim,V(.096f*s,.116f,.062f),V(.374f*s,.474f,-.21f),.11f,0);
                Node(k+1,k,k==0?Z*.314f:e);
            }
            Knot(Rot,V(0,.011f,.107f),V(.363f,.333f,.361f));
            Knot(Bone,V(0,.035f,.369f),V(.277f,.247f,.41f));
            Cast(Leather,.395f*Z,.459f*Z,.274f,.254f);
            Cast(Dark,.743f*Z,.804f*Z,.148f,.115f);
            for(int s=-1;s<=1;s+=2){
                Knot(Dark,V(.269f*s,.114f,.288f),V(.098f,.094f,.155f));
                Knot(Dark,V(.069f*s,.046f,.783f),V(.042f,.073f,.058f));
                Sinew(Bone,V(.182f*s,.162f,.456f),V(.374f*s,.242f,.107f),V(.45f*s,.341f,-.144f),.093f);
                Sinew(Blood,V(.309f*s,-.063f,.127f),V(.255f*s,-.094f,.433f),V(.115f*s,-.063f,.781f),.097f);
                Prism(Hot,V(.212f*s,.068f,.418f),V(.311f*s,.166f,.116f),.029f,.027f);
                Jewel(Hot,V(.368f*s,.102f,.288f),.023f);
                for(int k=0;k<3;k++){
                    Vector3 h=V(.166f*s,.124f,.127f-.098f*k);
                    Vector3 knuckle=h+V(.228f*s,.261f-.077f*k,-.319f);
                    Cast(k==0?Bone:Rust,h,knuckle,.124f,.08f);
                    Cast(k==0?Bone:Steel,knuckle,knuckle+V(.103f*s,.14f-(s==-1?.08f:.03f)*k,-.311f),.081f,0);
                }
                for(int k=0;k<7;k++){
                    float r=.247f-.02f*k;
                    Vector3 q=V(s*r,-.058f,.279f+.079f*k);
                    if(k==3&&s<0)continue;
                    Vector3 tip=q+V(.021f*s,k==5?-.242f:-.153f+.043f*Mathf.Sin(k*s),.044f);
                    Cast(k==3?Blood:Bone,q,tip,.028f,.009f);
                    if(k==5) Cast(Bone,tip,tip+V(-.048f*s,-.087f,-.057f),.016f,0);
                }
            }
            Sinew(Rust,V(0,.328f,.052f),V(-.023f,.281f,.427f),V(0,.157f,.776f),.085f);
            Node(3,2,V(0,.223f,.245f));
            for(int i=0;i<2;i++){
                int s=2*i-1;
                Vector3 e=V(-s*.064f,-.042f,.516f);
                Cast(Shell,O,e,.124f,.071f);
                Cast(Blood,.092f*Y,.048f*Y+e,.082f,.038f);
                Sinew(Flesh,O,V(.103f*s,-.092f,.331f),e,.111f);
                for(int k=0;k<6;k++){
                    Vector3 q=e*(.137f+.151f*k)+.06f*Y+.051f*s*X;
                    Cast(Bone,q,q+V(.023f*s,k==4?.178f:.118f,.026f),.036f,0);
                }
                Node(4+i,3,V(s*.153f,-.207f,.181f));
            }
            ForgeBlaze(O,.185f,.544f);
            Node(6,3,V(0,-.124f,.245f));
            for(int j=0;j<3;j++){
                float r=.207f-.046f*j;
                ForgeLink(-.341f*Z,r,r-.061f);
                for(int s=-1;s<=1;s+=2)
                    Cast(Steel,.062f*Y,V(.183f*s,.281f,-.216f),r*.5f,0);
                if(j==2){
                    Band(Steel,-.34f*Z,-.12f,.132f,.127f,.188f,1);
                    ForgeBlaze(-.34f*Z+.136f*Y,.13f,.309f);
                }
                Node(j+7,j==0?0:j+6,-Z*(j==0?.73f:.34f));
            }
            for(int i=0;i<2;i++){
                int s=2*i-1;
                for(int k=0;k<3;k++){
                    int b=10+6*i+2*k;
                    Vector3 joint=V(.295f*s,-.263f,k==1?.146f:-.13f);
                    ForgeLink(joint,.181f,.11f);
                    Prism(Steel,V(.034f*s,-.161f,.076f),V(s*.282f,.237f,-.145f),.161f,.117f);
                    Node(b,0,V(s*(.344f-.041f*k),-.012f,.398f-.482f*k));
                    Vector3 pad=V(-.088f*s,-.514f,k==1?-.079f:.141f);
                    ForgeLink(pad,.134f,.09f);
                    Band(Steel,pad,-.087f,.06f,.159f,.111f,1.26f);
                    for(int t=-1;t<=1;t++)
                        Cast(Rim,pad+V(t*.093f,0,.045f),pad+V(t*.128f,-.078f,.313f-.061f*Mathf.Abs(t)),.079f,0);
                    Node(b+1,b,joint);
                }
                for(int k=0;k<3;k++){
                    Vector3 root=V(0,-.046f,.206f-.246f*k);
                    Vector3 stem=root+V(.122f*s,.479f-.081f*k,-.147f);
                    Vector3 tip=root+V(.073f*s,.823f-.152f*k+.054f*s,-.242f);
                    Knot(Flesh,root,V(.221f,.207f,.166f));
                    Cast(Rust,root,stem,.16f,.083f);
                    Cast(Bone,stem,tip,.102f,.049f);
                    Sinew(Blood,root+.138f*X*s,stem+.081f*X*s,tip,.049f);
                    Cast(Leather,stem-.067f*Y,stem+.03f*Y,.117f,.101f);
                }
                Node(22+i,0,V(s*.207f,.295f,-.149f));
                for(int k=0;k<3;k++)
                    ForgeBlaze(V(.073f*s,.777f-.152f*k+.054f*s,-.036f-.246f*k),.053f,.18f);
                Node(24+i,22+i,O);
            }
            Sinew(Blood,O,V(0,-.043f,.21f),V(0,-.169f,.497f),.123f);
            Node(26,3,V(0,-.156f,.279f));
            Sinew(Flesh,O,V(.036f,-.127f,.129f),V(.095f,-.302f,.088f),.051f);
            Node(27,26,V(0,-.154f,.443f));
        }

        void ForgeDrakePose()
        {
            float breath=Mathf.Sin(age*3.7f), bias=variant==2?0:variant==1?1:-1;
            float snap=wind-strike;
            P(0,4*run*Mathf.Cos(stride)-9*snap-8*ritual+12*death,
                6*run*Mathf.Sin(stride)+18*bias*snap,8*flinch+67*death,
                V(0,.037f*breath-.153f*wind+.081f*run*Mathf.Abs(Mathf.Cos(stride))-.50f*death,.32f*strike));
            P(1,-9*wind+13*strike-19*ritual+20*death,18*snap*bias-7*breath,0,Y*(.037f*breath-.067f*wind));
            P(2,-8+21*strike-11*ritual-14*flinch+22*death,
                bias*(11*wind-28*follow)+7*breath,0,V(0,.051f*wind,.127f*strike-.069f*wind));
            P(3,17+7*breath-12*wind-22*ritual+23*burst-13*flinch+37*death,
                -13*bias*follow,9*breath+17*flinch);
            for(int i=0;i<2;i++){
                int s=i*2-1;
                float gape=4+3*breath+54*wind+31*ritual+24*burst+5*phase+11*death;
                P(4+i,gape,s*(gape*.29f-4),s*(gape*.19f));
                for(int k=0;k<3;k++){
                    int b=10+6*i+2*k;
                    float a=stride+i*Mathf.PI+k*2.29f;
                    float lift=run*Mathf.Max(0,Mathf.Cos(a));
                    P(b,27*run*Mathf.Sin(a)-16*lift+6*wind,0,s*(17*lift+28*death));
                    P(b+1,37*lift-16*wind+32*death,0,s*(-6*lift+22*death));
                }
                P(22+i,4*breath-12*ritual+5*burst,0,-s*(11+4*breath+17*ritual+43*death));
                P(24+i,3*breath,0,2*breath,Y*(.044f*Mathf.Sin(age*13+i)+.123f*ritual-.144f*death));
            }
            float pant=.5f+.5f*Mathf.Sin(age*6.41f);
            P(26,5+11*pant+28*wind-21*strike-19*ritual,7*breath,6*pant,Z*(-.284f+.24f*wind+.136f*ritual));
            P(27,-17+21*breath+42*strike,27*bias*wind,12*pant+22*follow);
            P(6,79+7*breath-24*ritual,0,0,Z*(-.205f+.18f*wind+.118f*ritual+.32f*burst));
            for(int k=0;k<3;k++){
                float tail=age*3.89f-k*.62f;
                P(7+k,-4+5*Mathf.Sin(tail)+14*wind-15*follow,14*Mathf.Cos(tail)-19*bias*snap,6*breath);
            }
        }

        // Mother of Coals. The torso is an opening hearth. Her shrouded
        // face travels on a long flue and each hand carries a live coal.
        void ForgeMatron()
        {
            Knot(Leather,V(0,-.404f,0),V(.429f,.341f,.325f));
            Knot(Rot,V(0,.13f,-.036f),V(.46f,.414f,.347f));
            Knot(Dark,V(0,.006f,.238f),V(.333f,.33f,.183f));
            for(int k=-5;k<=5;k++){
                float a=k*.578f;
                Vector3 d=V(Mathf.Sin(a),0,-Mathf.Cos(a));
                Vector3 e=.571f*d-Y*(.848f+.094f*Mathf.Sin(k*2));
                Vector3 root=.373f*d+.176f*Y;
                Rag(k%2==0?Cloth:Leather,root,e,.316f);
                Sinew(k%3==0?Blood:Flesh,root,.457f*d-.312f*Y,e+.103f*d,.054f);
                if(k%2==0) Rag(Blood,.47f*d-.306f*Y,e+.072f*d,.137f);
            }
            Cast(Leather,V(0,.321f,0),V(0,.601f,0),.201f,.11f);
            Node(0,-1,Y*1.008f);
            Cast(Rot,-Y*.201f,Y*.04f,.078f,.139f);
            Sinew(Flesh,O,V(-.051f,.139f,.089f),V(0,.416f,.049f),.139f);
            for(int k=0;k<5;k++) {
                Vector3 mid=V(-.021f*Mathf.Sin(k),k*.075f,.048f);
                Knot(k%2==0?Bone:Rot,mid,V(.111f,.076f,.112f));
                if(k==2)Band(Rust,mid,-.032f,.032f,.134f,.131f,1);
            }
            Node(1,0,Y*.482f);
            ForgeSkull(O,.94f,Rot,true);
            // The crown grows into the hood on one side, then breaks free.
            Arc(Rust,-.379f*Z,X,Y,-12,74,1.356f,.096f);
            Arc(Steel,-.379f*Z,X,Y,87,134,1.32f,.087f);
            for(int k=0;k<11;k++){
                Vector3 d=Ray(.152f+k*.285f);
                Vector3 p=.782f*d-.277f*Z;
                Vector3 bend=1.307f*d-.246f*Z;
                Vector3 tip=(1.72f+.305f*Mathf.Sin(k*2))*d+.062f*Z;
                Cast(k==1?Blood:Leather,p,bend,.132f,.103f);
                Cast(k%3==0?Bone:Rust,bend,tip,.129f,.016f);
            }
            Node(2,1,V(0,.437f,.049f),.167f);
            for(int i=0;i<2;i++){
                int s=i*2-1,b=3+i*9;
                // Two gates cut from the Matron's own ribs.
                for(int k=-3;k<=3;k++){
                    Vector3 p=V(.042f*s,.067f*k,-.095f);
                    Vector3 bend=V(-s*.105f,.081f*k,.066f);
                    Vector3 tip=V(-s*(.25f-.012f*Mathf.Abs(k)),k*.082f-.049f,.103f);
                    if(k==1&&s<0)tip=bend-.043f*s*X;
                    Knot(Flesh,p,V(.069f,.048f,.08f));
                    Cast(k==2?Blood:Bone,p,bend,.042f,.028f);
                    Cast(k==1?Rust:Bone,bend,tip,.031f,.006f);
                }
                Sinew(Blood,V(-.094f*s,.19f,.063f),V(-.211f*s,-.04f,.126f),V(-.127f*s,-.317f,.094f),.048f);
                Node(b,0,V(.289f*s,.054f,.417f));
                Vector3 arm=V(.268f*s,-.326f,-.02f);
                ForgeLink(arm,.142f,.087f);
                for(int n=0;n<3;n++){
                    Vector3 a=V(.092f*s*n,-.085f*n,0);
                    Rag(n==0?Blood:Cloth,a+.13f*Y,a+V(.146f*s,-.333f-.104f*n,-.412f),.197f);
                    Cast(Rust,a,a+V(.231f*s,.164f,-.169f),.12f,.009f);
                }
                Node(b+1,0,V(.339f*s,.331f,0));
                Vector3 wrist=V(.031f*s,-.044f,.449f);
                ForgeLink(wrist,.114f,.084f);
                for(int k=0;k<3;k++)
                    Rag(k==1?Leather:Blood,k*wrist*.25f,k*wrist*.25f+V(.092f*s,-.40f-.087f*k,-.131f),.147f);
                Node(b+2,b+1,arm);
                Knot(Leather,O,V(.154f,.105f,.18f));
                Knot(Flesh,V(0,.081f,0),V(.137f,.058f,.144f));
                Node(b+3,b+2,wrist);
                Knot(Blood,O,V(.135f,.147f,.129f));
                Sinew(Light,V(-.106f,0,.047f),V(.012f,.075f,.123f),V(.114f,-.016f,.102f),.043f);
                Jewel(Hot,V(.016f,.078f,.128f),.039f);
                Node(b+4,b+3,.251f*Y);
                for(int k=0;k<2;k++){
                    Vector3 root=V(.217f*s*k,0,-.082f*k);
                    Vector3 bend=root+V(s*.12f,.547f-.161f*k,-.201f);
                    Vector3 tip=root+V(-s*.043f,.946f-.311f*k,-.269f);
                    Cast(Leather,root,bend,.234f-.059f*k,.127f);
                    Cast(Rust,bend,tip,.134f,.063f);
                    Cast(Steel,tip-.103f*Y,tip,.101f,.121f);
                    Sinew(Blood,root+.202f*s*X,bend+.122f*s*X,tip,.082f);
                    for(int j=0;j<3;j++){
                        Vector3 p=bend+Y*(.098f*j);
                        Cast(Bone,p,p+V(.313f*s,.21f-.054f*j,.109f),.094f,.009f);
                    }
                }
                Node(b+5,0,V(.332f*s,.242f,-.182f));
                ForgeBlaze(O,.128f,.316f);
                ForgeBlaze(V(s*.217f,-.311f,-.082f),.096f,.211f);
                Node(b+6,b+5,V(-s*.043f,.946f,-.269f));
                for(int k=0;k<3;k++){
                    Vector3 p=V(.146f*k*s,0,-.075f*k);
                    Vector3 e=p+V(.142f*s,-.469f-.079f*k,-.122f);
                    Rag(k==1?Blood:Cloth,p,e,.237f);
                    Sinew(Leather,p,Vector3.Lerp(p,e,.53f)-.103f*Z,e,.046f);
                }
                Node(b+7,0,V(.258f*s,-.326f,-.176f));
                Sinew(Rust,O,V(s*.283f,.137f,.14f),V(s*.361f,-.215f,.125f),.062f);
                ForgeSkull(V(s*.355f,-.198f,.119f),.126f,Bone,false);
                Rag(Blood,V(s*.355f,-.281f,.12f),V(s*.519f,-.637f,.115f),.127f);
                Node(b+8,0,V(.437f*s,.697f,-.39f));
                for(int k=0;k<5;k++){
                    Vector3 basePoint=V(s*(.148f-.022f*k*k),.061f,.072f*(k-2));
                    Vector3 bend=basePoint+V(.061f*s,.146f-.012f*k,.043f);
                    Vector3 tip=bend+V(-.075f*s,.105f-.011f*k,-.067f);
                    Cast(Rot,basePoint,bend,.045f,.035f);
                    Cast(Bone,bend,tip,.038f,.006f);
                }
                Node(21+i,b+3,O);
            }
            ForgeHeart(O,.274f);
            Sinew(Blood,.056f*Z,V(-.24f,.191f,.176f),V(-.302f,.251f,-.082f),.103f);
            Node(23,0,V(0,.062f,.29f));
        }

        void ForgeMatronPose()
        {
            float breathe=Mathf.Sin(age*2.31f);
            float tilt=variant==0?1:variant==1?-1:0;
            float chant=ritual-.66f*burst;
            P(0,4*run-12*wind+13*strike-7*ritual-14*flinch+44*death,
               10*breathe+tilt*(17*wind-29*strike),-4*breathe+5*run*Mathf.Sin(stride)+12*death,
               V(0,.061f*breathe+.186f*ritual-.085f*strike-.783f*death,.102f*strike));
            P(1,-13*wind+23*strike-16*ritual+34*death,-9*breathe,0,Y*(.061f*breathe+.134f*ritual));
            P(2,9*wind-19*strike+6*breathe+33*death,-17*tilt*strike,10*flinch);
            for(int i=0;i<2;i++){
                int s=i*2-1,b=3+i*9;
                float which=s*tilt<0?.48f:1f;
                float up=wind*which, thrust=strike*which;
                float roll=Mathf.Sin(age*3.8f+s*.92f);
                P(b,0,s*(14+6*roll+77*ritual+42*wind+15*phase+11*strike),0);
                P(b+1,-13+9*roll-84*up-46*thrust-82*chant+42*death,s*(9+11*up-51*thrust),
                    s*(17+28*up+11*ritual+25*follow-18*death));
                P(b+2,-7+44*up+54*thrust+36*chant+9*breathe+49*death,-s*17*thrust,0);
                P(b+3,17+38*up+17*thrust+39*chant-11*roll,0,-s*(17+23*up+16*ritual));
                P(b+4,23*roll,age*109*s,9*roll,V(0,.053f*roll+.183f*ritual,.54f*thrust+.275f*burst));
                P(b+5,-8+6*breathe+12*strike,0,-s*(11+4*roll+24*ritual+26*death));
                P(b+6,8*breathe,0,3*roll,Y*(.023f*Mathf.Sin(age*16+s)+.029f*ritual+.008f*phase));
                P(b+7,3*roll+26*run,5*breathe,s*(13*roll+25*wind+36*ritual+43*death));
                P(b+8,7*roll,s*(20*ritual+14*strike),s*(7*breathe+26*ritual+12*wind+85*death));
                P(21+i,-9*roll+14*thrust,6*roll,s*(9+6*breathe-26*up-45*thrust-26*burst));
            }
            float pulse=Mathf.Pow(Mathf.Max(0,Mathf.Sin(7.12f*age)),4);
            P(23,3*breathe,12*pulse,6*breathe,V(0,.018f*pulse,.055f*pulse+.132f*ritual-.048f*flinch));
        }
    }
}
