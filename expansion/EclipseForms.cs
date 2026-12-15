using UnityEngine;

namespace Ire
{
    public sealed partial class BossArt
    {
        // Six cursed bodies. Each has a separate hierarchy. The joint origins
        // are the pivots of the animated pieces, in their parent's rest frame.
        void EclipseBuild()
        {
            switch(design)
            {
                case 10: EclipseKing(); break;
                case 11: EclipseDrake(); break;
                case 12: CourtBuild(); break;
                case 13: EclipseSeer(); break;
                case 14: EclipseSeraph(); break;
                case 17: EclipseClock(); break;
            }
        }

        void EclipsePose()
        {
            switch(design)
            {
                case 10: EclipseKingPose(); break;
                case 11: EclipseDrakePose(); break;
                case 12: CourtPose(); break;
                case 13: EclipseSeerPose(); break;
                case 14: EclipseSeraphPose(); break;
                case 17: EclipseClockPose(); break;
            }
        }

        // Engraved, tapering mail. The bright line is raised slightly from the
        // surface, so it catches light even from a nearly overhead camera.
        void EclipsePlate(Vector3 a, Vector3 b, float w, int paint)
        {
            Vector3 d=b-a;
            Vector3 side=Vector3.Cross(Y,d);
            if(side.sqrMagnitude<.0001f)side=X;
            else side.Normalize();
            Vector3 n=Vector3.Cross(d,side).normalized;
            if(n.z<-.35f)n=-n;
            Leaf(paint,a,b,side*w,n*(w*.56f),.34f);
            Leaf(Trim,a+n*w*.08f,b+n*w*.05f,side*w*.21f,n*(w*.58f),.34f);
        }

        // The jaw and cheekbones wrap around a recess. A strip of soaked
        // cloth is tied over the sockets of the blind king and his trophies.
        void EclipseSkull(Vector3 p,float r,bool blind)
        {
            Knot(Bone,p+Y*.22f*r,V(.83f,.95f,.94f)*r);
            Knot(Dark,p+Z*.61f*r,V(.77f,.52f,.53f)*r);
            Knot(Blood,p+V(0,-.69f,.53f)*r,V(.47f,.38f,.49f)*r);
            for(int s=-1;s<=1;s+=2){
                Sinew(Bone,p+V(s*.67f,.01f,.54f)*r,p+V(s*.59f,-.46f,.83f)*r,p+V(s*.23f,-.56f,1.12f)*r,.24f*r);
                Cast(Bone,p+V(s*.74f,.47f,.43f)*r,p+V(s*.057f,.125f,1.23f)*r,.24f*r,.108f*r);
                if(!blind)Knot(Light,p+V(s*.35f,.015f,1.096f)*r,V(.095f,.036f,.047f)*r);
            }
            for(int i=-2;i<=2;i++){
                Vector3 t=p+V(i*.166f,-.49f,1.073f-.045f*Mathf.Abs(i))*r;
                if(!blind)Cast(Bone,t,t+V(i*.03f,-.26f+.067f*(i%2),.044f)*r,.074f*r,.027f*r);
            }
            if(blind){
                Band(Blood,p,-.179f*r,.271f*r,.96f*r,1.01f*r,1.31f);
                Rag(Cloth,p+V(-.87f,.203f,-.26f)*r,p+V(-1.08f,-1.91f,-.51f)*r,.39f*r);
            }
        }

        void EclipseRibs(Vector3 p,float r)
        {
            Knot(Blood,p,V(.91f,.99f,.75f)*r);
            for(int s=-1;s<=1;s+=2)for(int k=0;k<5;k++){
                float w=1.04f-.049f*k;
                Vector3 a=p+V(s*w,.49f-k*.256f,-.213f)*r;
                Vector3 b=p+V(s*w*.71f,.427f-k*.246f,.62f)*r;
                Vector3 c=p+V(s*(k==3&&s<0?.56f:.109f),.33f-k*.209f,.818f)*r;
                Sinew(k==3&&s>0?Flesh:Bone,a,b,c,(.128f-.008f*k)*r);
            }
            Cast(Rust,p+V(0,.51f,.815f)*r,p+V(.042f,-.64f,.849f)*r,.136f*r,.055f*r);
        }

        void EclipseClaw(float size,int s)
        {
            Knot(Leather,O,V(.89f,.91f,.73f)*size);
            Band(Rust,O,.1f*size,.35f*size,size*.94f,size,.94f);
            for(int k=-1;k<=1;k++){
                Vector3 a=V(.49f*k,-.43f,.12f)*size;
                Vector3 b=V(.83f*k,-1.58f+.21f*k*k,.63f)*size;
                Sinew(Flesh,a,(a+b)*.5f-Z*.3f*size,b,.32f*size);
                Cast(Bone,b,b+V(-.36f*k,-.21f,.83f)*size,.19f*size,0);
            }
            Sinew(Bone,V(-.73f*s,.03f,.02f)*size,V(-1.23f*s,-.25f,.88f)*size,V(-.56f*s,-.65f,1.26f)*size,.32f*size);
        }

        void EclipseBlade(float length, float width, int s, bool blade)
        {
            Wire(Leather,Y*(-.14f),Y*.13f,.026f);
            for(int k=-1;k<=1;k+=2)
                Sinew(Rust,Y*.11f,V(k*width*1.63f,.098f,0),V(width*k*2.13f,.236f,.02f),.048f);
            Vector3 upper=V(length*.11f*s,length+.13f,0);
            Leaf(blade?Rim:Bone,Y*.13f,upper,X*width,Z*(width*.54f),.24f);
            Leaf(Steel,Y*.15f,upper-Y*.05f,X*width*.71f,Z*width*.61f,.24f);
            Leaf(Blood,Y*.15f,upper-Y*.03f,X*width*.19f,Z*width*.67f,.24f);
            for(int k=0;k<3;k++){
                Vector3 point=V(width*s*.81f+length*.015f*s*k,.25f+.105f*k,0);
                Prism(k==0?Blood:Rust,point-X*(.05f*s),point+V(.04f*s,.145f,0),width*.33f,.019f);
            }
        }

        // Ophir. A human stride below four shoulders. The two veiled arms
        // answer the nearer blades a beat later. Three cloth tails trail him.
        void EclipseKing()
        {
            Band(Cloth,O,-.15f,.12f,.245f,.18f,.8f);
            Band(Leather,O,-.02f,.046f,.258f,.238f,.76f);
            EclipseSkull(Z*.18f,.089f,false);
            for(int k=-2;k<=2;k++)
                Rag(k%2==0?Cloth:Blood,V(k*.088f,0,.215f-.028f*Mathf.Abs(k)),V(k*.167f,-.49f+.095f*k,.24f),.127f);
            Node(0,-1,Y*.926f);

            Knot(Leather,Y*.18f,V(.208f,.298f,.171f));
            EclipseRibs(Y*.387f,.304f);
            Cast(Flesh,Y*.55f,V(.013f,.803f,.16f),.133f,.107f);
            for(int s=-1;s<=1;s+=2){
                Cast(Shell,V(.014f*s,.445f,.271f),V(.341f*s,.62f,-.033f),.096f,.134f);
                Sinew(Trim,V(.023f*s,.443f,.361f),V(.24f*s,.507f,.218f),V(.381f*s,.721f,-.126f),.031f);
                Rag(Cloth,V(s*.261f,.65f,-.112f),V(s*.417f,-.161f,-.372f),.33f);
            }
            Node(1,0,Y*.084f);
            EclipseSkull(O,.166f,true);
            Band(Rust,O,.084f,.136f,.169f,.19f,1.05f);
            for(int k=-3;k<=3;k++){
                Vector3 root=V(.049f*k,.12f,.152f-.036f*Mathf.Abs(k));
                Sinew(k==-2?Blood:Trim,root,root+V(.024f*k,.071f,0),
                    root+V(.038f*k,k==-2?.089f:.285f-.036f*Mathf.Abs(k),-.041f),.047f);
            }
            Node(2,1,V(0,.802f,.152f));
            Arc(Rust,O,X,Y,122,285,.37f,.027f);
            for(int k=0;k<11;k++){
                Vector3 d=Ray((k*.075f+.344f)*Tau);
                Cast(k%2==0?Bone:Steel,d*.34f,d*(.454f+.065f*(k%3))-Z*.086f,.038f,0);
            }
            Node(3,1,V(0,.727f,-.259f));

            for(int side=0; side<2; side++)
            {
                int s=side*2-1, j=4+side*8;
                Cast(Cloth,O,-Y*.44f,.123f,.085f);
                Band(Trim,O,-.251f,-.194f,.115f,.118f,.98f);
                Prism(Steel,V(0,.052f,.074f),V(.052f*s,-.39f,.105f),.121f,.064f);
                Node(j,0,V(.145f*s,-.044f,0));
                Cast(Shell,O,-Y*.371f,.101f,.076f);
                Prism(Trim,V(0,.089f,.077f),V(0,-.321f,.084f),.114f,.076f);
                Knot(Rust,V(0,-.029f,.122f),V(.118f,.123f,.079f));
                Cast(Steel,V(0,-.35f,-.053f),V(0,-.372f,.232f),.096f,.057f);
                Leaf(Rim,V(0,-.326f,.035f),V(0,-.378f,.301f),X*.096f,Y*.051f,.48f);
                Node(j+1,j,-Y*.438f);

                for(int rear=0;rear<2;rear++)
                {
                    int k=j+2+3*rear;
                    float r=rear==0?.13f:.097f;
                    Cast(Flesh,O,-Y*.367f,r,.08f);
                    Knot(rear==1?Blood:Shell,O,V(r*1.48f,r*1.39f,r*1.38f));
                    Sinew(Blood,Z*r,V(.06f*s,-.20f,r),V(.04f*s,-.392f,.039f),.046f);
                    Cast(Trim,O,-Y*.096f,r*1.16f,r*1.38f);
                    for(int i=0;i<3;i++)
                    {
                        Vector3 p=V(.052f*s,-i*.077f,0);
                        Prism(i==0?Trim:Steel,p-Y*.111f,p+V((.20f-.038f*i)*s,.224f-i*.025f,-.06f),.115f,.1f);
                        Cast(Bone,p,p+V(.291f*s,.264f-.076f*i,-.14f*i),.063f,0);
                    }
                    Node(k,1,V((.333f-rear*.052f)*s,.535f-rear*.225f,.043f-.24f*rear));
                    Cast(Trim,O,-Y*.302f,.079f,.095f);
                    Band(Steel,O,-.24f,-.07f,.104f,.118f,.85f);
                    Prism(Blood,Z*.107f,-Y*.26f+Z*.096f,.038f,.032f);
                    Node(k+1,k,-Y*.353f);
                    EclipseClaw(.091f,s);
                    EclipseBlade(rear==0?.95f:.50f,rear==0?.09f:.061f,s,rear==0);
                    Node(k+2,k+1,V(0,-.316f,.013f));
                }
            }
            for(int i=-1;i<=1;i++)
            {
                for(int b=0;b<3;b++)
                {
                    Vector3 a=V((b-1)*.082f,0,0);
                    Vector3 c=V((b-1)*.168f+i*.104f,-.86f+.036f*b,-.355f-.041f*b);
                    Rag(b==1?Blood:Cloth,a,c,.219f);
                    Wire(b==1?Trim:Shell,a-Z*.049f,c,.014f);
                }
                Node(21+i,0,V(i*.158f,.081f,-.13f));
            }
        }

        void EclipseKingPose()
        {
            float walk=Mathf.Sin(stride)*run, pulse=Mathf.Sin(1.92f*age);
            float turn=variant==0?1:variant==1?-1:.18f;
            float twist=turn*(-47*wind+33*strike+64*follow);
            float fall=death*death;
            P(0,4*run+11*strike-10*flinch-71*fall,twist*.26f+walk*6,15*death,
              V(.069f*walk,-.06f*Mathf.Abs(walk)-.09f*wind+.035f*ritual-.636f*death,.127f*strike));
            P(1,11+3*pulse-15*wind+14*strike-17*ritual+31*flinch+19*death,twist*.74f-14*walk,-9*turn*wind);
            P(2,-11-7*pulse-7*run-17*burst+16*wind+38*death,-.58f*twist+10*walk,6*pulse);
            P(3,6+7*pulse+62*death,16*Mathf.Sin(age)-16*wind,17*pulse+phase*11+60*burst-37*ritual,Y*(ritual*.18f-burst*.11f));
            for(int side=0;side<2;side++)
            {
                int s=2*side-1, j=4+8*side;
                float lift=Mathf.Max(0,Mathf.Cos(stride)*s)*run;
                float push=side==variant?strike:0;
                P(j,-27*s*walk-33*lift-24*push-6-16*wind,6*s,8*s);
                P(j+1,11+42*lift+8*wind+14*push,7*s,0);
                for(int rear=0;rear<2;rear++)
                {
                    int k=j+rear*3+2;
                    bool main=variant==side||variant==2;
                    float force=main?1f:.312f;
                    float thrust=force*(rear==0?strike:follow*.79f+strike*.21f);
                    float ready=force*(rear==0?wind:wind*.45f+strike*.55f);
                    float sweep=force*(rear==0?follow:follow*.63f);
                    float reach=rear==0?0:35f;
                    P(k,12+s*walk*18+ready*47-thrust*89-sweep*46+flinch*23,
                        -s*(7+thrust*13+36*sweep),
                        s*(16+reach+5*pulse+ready*55+sweep*16+ritual*69+burst*25-22*death));
                    P(k+1,-47-12*rear+18*walk*s-30*ready+32*thrust-47*ritual+death*56,
                        s*(11+reach*.62f),-s*(19*thrust+16*sweep-13*burst));
                    P(k+2,109+14*rear+4*pulse-59*ready+60*thrust+102*sweep-66*ritual+40*burst,
                        -s*(7+34*ready+46*sweep),s*(-25+11*rear+38*ready-16*thrust));
                }
            }
            for(int i=-1;i<=1;i++)P(21+i,run*24+7*Mathf.Sin(age*2.43f+i)+21*wind+39*burst-33*death,
                                       -.34f*twist,-11*Mathf.Sin(age*1.8f+i)+i*(12+15*ritual));
        }

        // Comet is a low, running drake. Its forequarters and haunches twist
        // in opposition, and its articulated tail carries the wake of a turn.
        void EclipseDrake()
        {
            Knot(Blood,-Z*.053f,V(.254f,.228f,.479f));
            Knot(Rot,V(0,.041f,-.216f),V(.305f,.317f,.291f));
            for(int i=0;i<6;i++){
                float z=-.284f+.095f*i, y=.237f+.091f*Mathf.Abs(i-3)/3f;
                Knot(Bone,V(0,y,z),V(.084f,.063f,.062f));
                Sinew(Bone,V(0,y,z),V(.018f,y+.109f,z-.092f),V(.032f,y+.14f+i*.019f,z-.269f),.058f);
                for(int s=-1;s<=1;s+=2)
                    Sinew((s==1&&i==4)?Blood:Bone,V(s*.026f,y,z),V(s*.315f,.064f,z+.047f),
                        V(s*(s<0&&i==3?.293f:.175f),-.193f,z-.055f),.063f);
            }
            Node(0,-1,V(0,.821f,0));
            Knot(Rot,Z*.054f,V(.367f,.342f,.346f));
            Cast(Flesh,-Z*.1f,V(0,.23f,.44f),.31f,.195f);
            for(int s=-1;s<=1;s+=2){
                Sinew(Blood,V(.19f*s,.24f,.39f),V(.267f*s,-.031f,.26f),V(.18f*s,-.27f,.06f),.084f);
                for(int i=0;i<4;i++){
                    Vector3 p=V(s*.165f,i*.079f,.22f);
                    Vector3 tip=p+V(s*(.295f-i*.061f),.123f+i*.071f,-.393f-.046f*i);
                    EclipsePlate(p,tip,.138f,i%2==0?Leather:Shell);
                    Sinew(Bone,p,(p+tip)*.5f+Z*.047f,tip+Y*.086f,.042f);
                }
            }
            Node(1,0,Z*.241f);
            Knot(Rot,V(0,.045f,.091f),V(.249f,.211f,.221f));
            Cast(Bone,V(0,.064f,.097f),V(0,-.018f,.409f),.165f,.116f);
            Knot(Dark,V(0,-.008f,.448f),V(.13f,.094f,.072f));
            for(int s=-1;s<=1;s+=2){
                Knot(Dark,V(.163f*s,.063f,.212f),V(.082f,.086f,.104f));
                Prism(Light,V(.206f*s,.032f,.27f),V(.237f*s,.091f,.164f),.027f,.027f);
                Sinew(Bone,V(.123f*s,.085f,.351f),V(.257f*s,.153f,.10f),V(.21f*s,.326f,-.163f),.061f);
                Sinew(Blood,V(.189f*s,-.061f,.086f),V(.143f*s,-.083f,.283f),V(.081f*s,-.077f,.446f),.059f);
                for(int j=0;j<3;j++){
                    Vector3 a=V(.138f*s,.199f-.074f*j,.06f-.044f*j);
                    Vector3 b=V((.216f+j*.142f)*s,.476f-j*.105f,-.35f);
                    Vector3 e=b+V(-.081f*s,s==-1&&j==1?.031f:.196f,-.212f);
                    Cast(j==1?Blood:Bone,a,b,.101f,.048f);
                    Cast(Bone,b,e,.048f,j==1&&s<0?.029f:0);
                }
                for(int j=0;j<7;j++){
                    Vector3 tooth=V(s*(.173f-.012f*j),-.078f,.126f+j*.05f);
                    Cast(Bone,tooth,tooth+V(-.017f*s,j==4?-.191f:-.081f-.032f*(j%2),.029f),.032f,0);
                }
            }
            Node(2,1,V(0,.245f,.36f));
            Cast(Blood,O,Z*.373f,.102f,.052f);
            for(int s=-1;s<=1;s+=2){
                Sinew(Bone,.083f*s*X,V(.09f*s,-.051f,.227f),V(0,.004f,.389f),.054f);
                for(int k=0;k<4;k++){
                    Vector3 t=V(.086f*s,-.008f,.093f+k*.093f);
                    Cast(Bone,t,t+V(.012f*s,.074f,.039f),.022f,0);
                }
            }
            Node(3,2,V(0,-.139f,.089f));

            for(int i=0;i<4;i++){
                int s=(i%2)*2-1, j=4+3*i;
                float bend=i<2?1:-1;
                Vector3 knee=V(.072f*s,-.341f,-.137f*bend);
                Cast(Rot,O,knee,.159f,.107f);
                Knot(i==2?Blood:Rot,knee*.28f,V(.167f,.242f,.183f));
                Sinew(Blood,X*s*.15f,V(.209f*s,-.211f,-.027f),knee,.058f);
                EclipsePlate(V(.085f*s,-.27f,-.153f*bend),V(.29f*s,.253f,-.173f),.149f,Steel);
                Node(j,i<2?1:0,V(.214f*s,.037f,i<2?.219f:-.297f));
                Cast(Leather,O,V(0,-.404f,bend*.168f),.115f,.069f);
                Knot(Bone,O,V(.115f,.112f,.102f));
                Sinew(Flesh,X*.089f*s,V(.111f*s,-.14f,-.026f*bend),V(.032f*s,-.434f,bend*.164f),.069f);
                EclipsePlate(V(.096f*s,-.35f,.145f*bend),V(.126f*s,.17f,-.17f),.076f,Rust);
                Node(j+1,j,knee);
                Knot(Rot,V(0,-.021f,.069f),V(.143f,.076f,.156f));
                for(int k=-1;k<=1;k++){
                    Vector3 t=V(.096f*k,-.021f,.172f-.034f*k*k);
                    Knot(Leather,t,V(.064f,.079f,.102f));
                    Sinew(Bone,t,t+V(.018f*k,.03f,.105f),t+V(.037f*k,-.097f,.172f),.051f);
                }
                Node(j+2,j+1,V(0,-.404f,bend*.168f));
            }
            for(int i=0;i<4;i++){
                Cast(i==3?Bone:Flesh,O,-Z*.317f,.137f-.021f*i,.123f-.027f*i);
                Knot(Bone,O,Vector3.one*(.142f-.021f*i));
                for(int s=-1;s<=1;s+=2)
                    Sinew(Bone,Z*.035f,V(.144f*s,.019f,-.116f),V(.234f*s,.119f,-.373f),.069f);
                Node(16+i,i==0?0:15+i,-Z*(i==0?.21f:.299f));
            }
            // Uneven pinions stitched by remnants of membrane. The outer
            // finger on the right is broken at its first joint.
            for(int i=0;i<2;i++){
                int s=i*2-1;
                Vector3 elbow=V(s*.381f,.495f,-.432f);
                Cast(Rot,O,elbow,.125f,.073f);
                Knot(Blood,elbow,V(.106f,.114f,.119f));
                Sinew(Bone,elbow,elbow+V(.072f*s,.232f,0),elbow+V(.021f*s,.352f,.158f),.063f);
                Vector3 prev=O;
                for(int k=0;k<6;k++){
                    Vector3 knuckle=elbow+V(s*(.118f*k-.12f),.126f-.081f*k,-.18f+.103f*k);
                    Vector3 tip=knuckle+V(s*(.137f+.046f*k),.183f-.094f*k,-.816f+.089f*k);
                    if(i==1&&k==4)tip=knuckle+V(s*.144f,-.12f,-.14f);
                    Cast(Flesh,elbow,knuckle,.067f,.057f);
                    Sinew(k==4&&i==1?Blood:Bone,knuckle,(knuckle+tip)*.5f+Y*.072f,tip,.058f);
                    if(k>0){
                        Vector3 v=Vector3.Lerp(prev,tip,.55f);
                        v=Vector3.Lerp(v,elbow,k%2==0?.43f:.17f);
                        Vector3 outwards=Vector3.Cross(prev-elbow,tip-elbow);
                        for(int j=-1;j<=1;j+=2){
                            Face(Leather,elbow,prev,v,j*outwards);
                            Face(k%2==0?Blood:Rot,elbow,v,tip,j*outwards);
                            Face(Leather,O,elbow,knuckle,j*outwards);
                        }
                    }
                    prev=tip;
                }
                Node(20+i,1,V(.196f*s,.16f,-.089f));
            }
            Sinew(Flesh,O,V(.011f,-.055f,.095f),V(.037f,-.146f,.188f),.041f);
            Node(22,3,Z*.313f);
        }
        void EclipseDrakePose()
        {
            float h=Mathf.Sin(2.41f*age), kick=Mathf.Sin(stride)*run;
            int dir=variant==0?1:variant==1?-1:0;
            float slash=dir*(42*wind-29*strike-55*follow);
            P(0,4*h+4*kick-19*wind+11*strike+5*flinch+10*death,slash*.53f,81*death,
              V(.058f*kick,-.092f*wind+.08f*Mathf.Abs(kick)+.027f*h-.49f*death,.225f*strike-.094f*wind));
            P(1,-26*ritual-13*wind+17*strike+10*burst,slash*.47f+7*kick,6*h);
            P(2,9-4*h-17*wind-38*ritual+16*follow-27*flinch+43*death,-8*kick+slash*.34f,5*kick-21*follow*dir);
            P(3,7+3*h+41*wind+25*ritual+18*burst+11*flinch,0,0);
            P(22,9*Mathf.Sin(4.1f*age)-31*wind+18*strike-16*run,15*h,6*kick);
            for(int i=0;i<4;i++){
                int s=i%2*2-1, j=4+3*i;
                float t=stride+(i>=2?Mathf.PI:0f)+s*1.31f;
                float shaft=Mathf.Sin(t)*run;
                float lift=Mathf.Max(0,Mathf.Cos(t))*run;
                float claw=i<2?((i==variant||variant==2)?1f:.24f):0f;
                P(j,-41*shaft-35*lift+21*wind-86*strike*claw-43*ritual*claw+37*death,0,s*(12+23*wind*claw));
                P(j+1,25*shaft+48*lift-43*wind+27*follow+46*death,0,0);
                P(j+2,16*shaft-13*lift-14*claw*strike+28*wind,0,0);
            }
            for(int i=0;i<4;i++)P(16+i,7+7*Mathf.Sin(age*2.43f-i*.59f)+13*wind-3*death,
                (13+4*phase)*Mathf.Sin(age*2.81f-i*.65f)-9*kick-slash*.39f,0);
            for(int i=0;i<2;i++){
                int s=i*2-1;
                P(20+i,12*run-33*wind+22*follow,s*(15*run-24*ritual-44*burst),
                  s*(9*h+8*run+27*ritual+14*wind-27*strike-41*death));
            }
        }

        // The Empty Throne advances on six reversing buttresses. Its nave
        // opens to expose the rift while the two bell towers swing like fists.
        void EclipseCitadel()
        {
            Knot(Rot,O,V(.524f,.244f,.431f));
            Knot(Blood,-Y*.128f,V(.437f,.225f,.362f));
            for(int k=0;k<11;k++){
                Vector3 a=V(Mathf.Cos(Tau*k/11),0,Mathf.Sin(Tau*k/11));
                Sinew(k%4==0?Flesh:Bone,a*.326f+Y*.058f,a*.526f-Y*.176f,a*.394f-Y*(.373f+.059f*(k%3)),.086f);
            }
            Node(0,-1,Y*.856f);

            // The ceremonial seat is visibly vacant between the two horns
            // of the high back. The congregation has grown into the plinth.
            Turn(Leather,O,0,.146f,.565f,.562f,.876f,8,true);
            Turn(Shell,O,.138f,.609f,.47f,.356f,.81f,8,true);
            Turn(Rust,O,.096f,.144f,.586f,.575f,.875f,8,true);
            Knot(Blood,Y*.63f,V(.279f,.081f,.264f));
            for(int k=-3;k<=3;k++){
                float h=1.11f-.077f*Mathf.Abs(k)+.068f*(k%2);
                Vector3 a=V(.127f*k,.142f,-.301f+.035f*Mathf.Abs(k));
                Cast(Leather,a,a+Y*h,.128f,.089f);
                Cast(k%2==0?Steel:Rust,a+Z*.079f,a+Z*.079f+Y*h,.036f,.031f);
                Sinew(k%3==0?Bone:Steel,a+Y*h,a+Y*(h+.149f)+X*.036f*k,
                    a+Y*(h+.21f+.049f*(k%3))+V(.063f*k,0,-.15f),.089f);
            }
            for(int s=-1;s<=1;s+=2){
                Vector3 post=V(.317f*s,.596f,.176f);
                Cast(Shell,post-Y*.334f,post+Y*.196f,.103f,.097f);
                Cast(Rust,post+Y*.166f+Z*.116f,post+Y*.181f-Z*.439f,.094f,.078f);
                EclipseSkull(post+V(0,.17f,.09f),.108f,true);
                for(int k=0;k<3;k++){
                    Vector3 a=V((.474f-k*.062f)*s,.126f,.088f+k*.091f);
                    Sinew(k==1?Blood:Bone,a,a+Y*(.43f-k*.056f),V(.262f*s,.693f-.063f*k,.074f+k*.091f),.073f);
                    Rag(k==1?Leather:Cloth,a+Y*.191f,a+V(.139f*s,-.539f+.11f*k,.138f),.172f);
                }
            }
            Cast(Dark,V(0,.427f,.31f),V(0,.427f,.398f),.239f,.24f);
            Knot(Blood,V(0,.428f,.378f),V(.183f,.196f,.066f));
            Node(1,0,Y*.112f);

            for(int side=0;side<2;side++){
                int s=2*side-1,j=2+side*4;
                // Hinge is at the outer jamb. Each shutter swings away from center.
                for(int k=0;k<5;k++){
                    Vector3 a=V(-.055f*s*k,0,0);
                    float h=.361f+.039f*k;
                    Cast(k%2==0?Steel:Shell,a,a+Y*h,.049f,.041f);
                    Sinew(k%2==0?Bone:Rust,a+Z*.05f,a+V(.02f*s,h*.39f,.074f),a+V(0,h,.05f),.033f);
                    if(k%2==0)Rag(Blood,a+Z*.086f+Y*.218f,a+V(-.024f*s,-.323f+.035f*k,.089f),.098f);
                    Cast(Bone,a+Y*h,a+Y*(h+.104f),.046f,0);
                }
                Node(j,1,V(s*.253f,.143f,.46f));
                Cast(Shell,O,V(s*.344f,-.114f,0),.145f,.113f);
                Knot(Flesh,V(.17f*s,-.051f,0),V(.19f,.163f,.179f));
                for(int k=-1;k<=1;k++){
                    Vector3 a=V(s*(.186f+.089f*k),.027f,.063f*k);
                    Sinew(Bone,a,a+V(.124f*s,.185f,0),a+V(.107f*s,.399f-.09f*k,-.189f),.067f);
                }
                Node(j+1,1,V(.43f*s,.448f,-.079f));
                for(int k=-1;k<=1;k++)Wire(Trim,V(0,0,.086f*k),V(0,-.337f,.086f*k),.024f);
                Sinew(Blood,O,V(s*.106f,-.17f,.111f),-Y*.37f,.079f);
                Node(j+2,j+1,V(.344f*s,-.114f,0));
                Turn(Steel,O,-.259f,.05f,.217f,.14f,.92f,8,true);
                Turn(Trim,O,-.294f,-.22f,.236f,.226f,.92f,8,true);
                for(int k=0;k<6;k++){
                    Vector3 a=V(Mathf.Cos(Tau*k/6),0,Mathf.Sin(Tau*k/6));
                    Cast(Rim,a*.148f,a*.256f-Y*.405f,.058f,0);
                }
                EclipseSkull(V(0,-.176f,.139f),.141f,false);
                Node(j+3,j+2,Y*-.315f);
            }
            for(int i=0;i<6;i++){
                int s=i%2*2-1, j=10+i*2;
                Vector3 tip=V(s*.328f,.066f,(i/2-1)*.21f);
                Cast(Trim,O,tip,.134f,.103f);
                Knot(Rot,tip,V(.156f,.154f,.155f));
                Sinew(Bone,tip,tip+V(.16f*s,.164f,0),tip+V(.221f*s,.274f,-.081f),.093f);
                Node(j,0,V(s*.318f,-.073f,(i/2-1)*.276f));
                Vector3 foot=V(.16f*s,-.738f,(i/2-1)*.127f);
                Cast(Shell,O,foot,.113f,.068f);
                Cast(Leather,O,foot*.68f,.157f,.119f);
                Sinew(Blood,X*.089f*s,foot*.316f+X*.187f*s,foot,.099f);
                Cast(Trim,foot*.49f,foot*.68f,.15f,.14f);
                Cast(Steel,foot+Y*.097f,foot-.08f*Y,.075f,.143f);
                Knot(Steel,V(.077f*s,-.254f,.121f),V(.096f,.166f,.091f));
                Node(j+1,j,tip);
            }
            EclipseSkull(O,.145f,false);
            Node(22,1,V(0,.419f,.361f));
        }
        void EclipseCitadelPose()
        {
            float piston=Mathf.Abs(Mathf.Sin(stride))*run, breath=Mathf.Sin(age*1.85f);
            float open=Mathf.Clamp01(ritual+.4f*burst+.25f*phase+.12f*(1+breath));
            P(22,19*breath-36*ritual+15*burst,12*breath,8*flinch,Z*(.29f*open-.081f));
            P(0,6*run-9*wind+14*strike-14*flinch+16*death,3*breath,8*flinch,
              V(0,.052f*piston-.116f*wind+.154f*ritual-.67f*death,.132f*strike));
            P(1,1.3f*breath-12*ritual+7*burst+17*death,(variant==0?1:-1)*(28*wind-31*strike-18*follow),9*death,Y*(-.22f*death));
            for(int side=0;side<2;side++){
                int j=2+side*4, s=2*side-1;
                float w=side==variant||variant==2?1f:.273f;
                P(j,0,s*(99*open+26*death),0);
                P(j+1,-21*strike*w-12*ritual,0,s*(6*breath+64*wind*w+22*ritual-33*death));
                P(j+2,12*Mathf.Sin(age*2.61f+s)-113*wind*w-46*strike*w+22*follow*w-83*ritual+18*burst,
                  s*(23*wind-18*strike),s*(15*wind*w+21*ritual+12*death));
                P(j+3,44*w*wind+16*breath-23*w*strike+23*burst,17*s*age,12*s*run);
            }
            for(int i=0;i<6;i++){
                int s=i%2*2-1,j=10+i*2;
                float t=stride+(i/2)*Mathf.PI+(s<0?Mathf.PI:0);
                float lift=Mathf.Max(0,Mathf.Cos(t))*run;
                float step=Mathf.Sin(t)*run;
                P(j,0,-s*22*step,s*(22*lift+14*wind-13*ritual+27*death));
                P(j+1,-15*step,0,s*(-19*lift+18*strike+27*death));
            }
        }

        // The Astronomer. The skirt dissolves into separate pennants with a
        // slight time lag. Armillary tracks carry the three stars to the cast.
        void EclipseSeer()
        {
            Band(Cloth,O,-.339f,.024f,.285f,.13f,.872f);
            Band(Leather,O,-.087f,.011f,.17f,.151f,.96f);
            Band(Rust,O,-.075f,-.039f,.187f,.16f,.944f);
            EclipseSkull(V(0,-.063f,.156f),.072f,true);
            Node(0,-1,Y*1.121f);
            Band(Leather,O,0,.43f,.122f,.237f,.87f);
            EclipseRibs(Y*.261f,.229f);
            Band(Cloth,O,.409f,.509f,.26f,.128f,.83f);
            Cast(Blood,Y*.436f,V(0,.718f,.085f),.117f,.079f);
            for(int s=-1;s<=1;s+=2){
                Sinew(Leather,V(.094f*s,.223f,-.086f),V(.324f*s,.591f,-.117f),V(.318f*s,.913f,-.316f),.12f);
                for(int i=0;i<3;i++){
                    Vector3 a=V(s*(.183f-.053f*i),.531f-i*.051f,-.092f-.042f*i);
                    Sinew(Bone,a,a+V(.084f*s,.197f,-.12f),a+V(.179f*s,.37f+.085f*i,-.261f),.064f);
                    Rag(i==1?Blood:Cloth,a,a+V(.225f*s,-1.02f+.116f*i,-.283f),.207f);
                }
            }
            Node(1,0,O);

            // An empty veil beneath a split mitre. The missing eyes hang
            // from the orbits on the three broken brass tracks.
            Knot(Cloth,V(0,.031f,-.048f),V(.198f,.242f,.185f));
            Knot(Dark,Z*.079f,V(.144f,.153f,.103f));
            for(int s=-1;s<=1;s+=2){
                Vector3 p=V(s*.108f,.093f,.144f);
                Cast(Shell,p,p+V(.085f*s,.335f+.055f*s,-.186f),.108f,.019f);
                Sinew(Rust,p,p+V(.019f*s,.21f,0),p+V(.077f*s,.342f+.052f*s,-.17f),.039f);
                Rag(Cloth,p,p+V(.079f*s,-.48f,.011f),.094f);
                for(int k=0;k<3;k++){
                    Vector3 t=p+V(-.047f*k*s,.021f,.033f);
                    Rag(k==0?Blood:Leather,t,t+V(.053f*s,-.397f+.037f*k,.107f),.062f);
                }
            }
            Prism(Light,V(0,.026f,.195f),V(0,.131f,.184f),.017f,.014f);
            Node(2,1,V(0,.667f,.083f));
            for(int i=0;i<8;i++){
                float a=Tau*i/8;
                Vector3 d=V(Mathf.Cos(a),0,Mathf.Sin(a)), u=Vector3.Cross(Y,d);
                Vector3 foot=d*(.318f+.052f*(i%2))-Y*(.771f-.108f*(i%3));
                Leaf(i%2==0?Leather:Cloth,O,foot,u*.208f,d*.109f,.56f);
                Sinew(i%3==0?Blood:Rust,d*.044f,foot*.566f+d*.084f,foot,.038f);
                for(int k=-1;k<=1;k++){
                    Vector3 root=foot*.476f+u*k*.13f;
                    Vector3 hem=foot+u*k*.181f+d*.097f+Y*(.083f*(k-i%2));
                    Rag(k==0&&i%3==0?Blood:Cloth,root,hem,.158f);
                }
                Node(3+i,0,d*.161f-Y*.147f);
            }
            for(int side=0;side<2;side++){
                int j=11+side*3, s=2*side-1;
                Cast(Flesh,O,-Y*.365f,.096f,.062f);
                Knot(Leather,O,V(.132f,.142f,.148f));
                for(int k=-1;k<=1;k++){
                    Prism(k==0?Trim:Steel,V(.014f*s,-.11f,.055f*k),V(.234f*s,.239f-.085f*k*k,.135f*k),.064f,.059f);
                }
                Node(j,1,V(s*.246f,.414f,0));
                Cast(Cloth,O,-Y*.34f,.074f,.128f);
                Band(Trim,O,-.344f,-.292f,.139f,.124f,.91f);
                Rag(Blood,Z*.086f,-Y*.369f+Z*.146f,.089f);
                Sinew(Rust,Z*.089f,V(.081f*s,-.147f,.083f),-Y*.36f+Z*.128f,.031f);
                Node(j+1,j,-Y*.35f);
                EclipseClaw(.073f,s);
                Arc(Trim,-Y*.199f,X,Y,151f,238f,.118f,.019f);
                Knot(Blood,-Y*.196f,V(.067f,.099f,.055f));
                Node(j+2,j+1,Y*-.345f);
            }
            for(int i=0;i<3;i++){
                float r=.804f+i*.105f;
                Arc(i==1?Bone:Rust,O,X,Z,-126,246,r,.016f);
                for(int j=-3;j<=3;j++){
                    Vector3 d=V(Mathf.Cos(Tau*j/10),0,Mathf.Sin(Tau*j/10));
                    Cast(Rust,d*(r-.037f),d*(r+.081f),.028f,.003f);
                }
                Node(17+2*i,1,V(0,.512f,-.077f));
                Knot(Blood,O,V(.146f,.132f,.146f));
                Knot(Bone,Z*.034f,V(.123f,.114f,.139f));
                Knot(Dark,Z*.154f,V(.059f,.062f,.024f));
                Prism(Light,Z*.179f-Y*.049f,Z*.181f+Y*.05f,.016f,.011f);
                for(int k=0;k<3;k++)
                    Sinew(k==1?Blood:Flesh,-Z*.101f,V(.076f*k,-.119f,-.184f),V(.107f*k,.023f,-.297f-.075f*k),.039f);
                Node(18+2*i,17+2*i,X*r);
            }
        }
        void EclipseSeerPose()
        {
            float wave=Mathf.Sin(age*1.83f), drift=Mathf.Cos(age*1.416f);
            float fall=death*death;
            float turn=variant==1?-1:1;
            P(0,13*run-17*wind+23*strike-9*flinch+44*death,13*drift+turn*(42*wind-57*follow),8*wave+22*flinch,
              V(.073f*drift,.092f*wave+.143f*ritual-.09f*burst-.873f*death,.12f*strike));
            P(1,-6*wave-11*ritual+12*burst+25*death,turn*(22*wind-21*strike),-7*wave);
            P(2,-13*run+10*wave+8*flinch+21*death,-9*drift-turn*(36*wind-24*follow),-6*drift);
            for(int i=0;i<8;i++){
                float a=Tau*i/8;
                float ripple=7*Mathf.Cos(age*2.25f+a)+18*ritual+27*burst+38*death;
                P(3+i,-ripple*Mathf.Sin(a)+14*run+9*strike,18*wave,ripple*Mathf.Cos(a));
            }
            for(int side=0;side<2;side++){
                int s=side*2-1,j=11+3*side;
                float w=(side==variant||variant==2)?1f:.25f;
                P(j,6*drift+17*wind-79*strike*w,-s*(27*follow+20*burst),s*(46+12*wave+35*wind*w+51*ritual-34*death));
                P(j+1,-49-13*wave-47*wind*w+43*strike*w-34*ritual,14*s,0);
                P(j+2,-24+24*drift-13*strike,60*s,-23*s*burst);
            }
            for(int i=0;i<3;i++){
                int j=17+2*i; float a=Tau*i/3;
                float lash=variant==i?strike:0;
                float t=age*(i==1?-46:32)+120*i;
                P(j,45*Mathf.Sin(a+.78f)+11*drift+44*ritual-23*burst,t+81*wind-62*strike+51*phase,23*wave+38*fall,Y*(-.16f*death));
                P(j+1,18*wave,-t-81*wind+62*strike-51*phase,34*drift,V(.424f*lash-.32f*ritual+.34f*burst-.833f*death,0,0));
            }
        }

        // The Unsetting Sun. A void set in a rotating aureole above six
        // articulated hands. The two fans open in opposite directions.
        void EclipseSeraph()
        {
            Knot(Leather,O,V(.296f,.247f,.237f));
            Band(Rust,O,-.073f,-.017f,.303f,.298f,.83f);
            for(int i=0;i<9;i++){
                float a=Tau*i/9;
                Vector3 d=V(Mathf.Cos(a),0,Mathf.Sin(a));
                Vector3 root=d*.239f-Y*.102f, foot=d*.326f-Y*(.777f-.11f*(i%3));
                EclipsePlate(root,foot,.164f,i%2==0?Cloth:Leather);
                Rag(i%3==0?Blood:Cloth,root,foot+d*.197f-Y*.121f,.263f);
                Sinew(Rust,root,(root+foot)*.5f+d*.106f,foot,.038f);
            }
            EclipseSkull(V(0,-.123f,.22f),.09f,true);
            Node(0,-1,Y*1.015f);

            // A starving giant suspended beneath a cage of interlocking ribs.
            // Its newest arms are raw and unarmored at the shoulder.
            Knot(Rot,V(0,.341f,-.044f),V(.296f,.388f,.23f));
            EclipseRibs(V(0,.318f,.05f),.326f);
            Cast(Blood,Y*.484f,V(0,.821f,.035f),.161f,.104f);
            for(int s=-1;s<=1;s+=2){
                Sinew(Bone,V(.029f*s,.424f,.296f),V(.295f*s,.579f,.158f),V(.427f*s,.722f,-.29f),.073f);
                for(int k=0;k<3;k++){
                    Vector3 a=V(s*.226f,.472f,.098f-.116f*k);
                    Sinew(k==0?Rust:Bone,a,a+V(s*.197f,.114f,-.12f),a+V((.397f-.04f*k)*s,.213f+.123f*k,-.271f),.073f);
                    Rag(k==1?Blood:Cloth,a,a+V(.219f*s,-.821f+.13f*k,-.412f),.181f);
                }
            }
            Knot(Blood,V(.027f,.311f,.341f),V(.108f,.152f,.085f));
            Sinew(Flesh,V(0,.145f,.298f),V(.077f,.331f,.424f),V(.043f,.473f,.309f),.031f);
            Node(1,0,O);

            // The eclipse is an open maw. A second, fractured bone ring
            // counter-rotates behind the black disk. The teeth part on cast.
            Knot(Dark,O,V(.297f,.309f,.135f));
            Arc(Blood,O,X,Y,0,360,.258f,.052f);
            Arc(Bone,O,X,Y,36,157,.305f,.026f);
            Arc(Rust,O,X,Y,215,134,.322f,.019f);
            for(int s=-1;s<=1;s+=2){
                Sinew(Bone,V(s*.092f,.083f,.136f),V(s*.243f,.181f,.111f),V(s*.357f,.213f,.023f),.058f);
                Prism(Light,V(.041f*s,.039f,.145f),V(.196f*s,.124f,.123f),.016f,.014f);
            }
            Node(2,1,V(0,.901f,.093f));
            for(int i=0;i<2;i++){
                float r=i==0?.369f:.442f;
                Arc(i==0?Rust:Shell,O,X,Y,i*107,276,r,.023f);
                for(int k=0;k<10;k++){
                    Vector3 d=Ray(k*Tau/10+i*Tau/20), c=Vector3.Cross(Z,d);
                    Vector3 a=d*.273f;
                    Vector3 b=d*(r+.087f)+c*.046f;
                    Vector3 tip=d*(r+.161f+.081f*((k+i)%3))-c*.079f-Z*.114f;
                    Cast(i==0?Blood:Bone,a,b,.069f,.042f);
                    Sinew(i==0?Bone:Rust,b,(b+tip)*.5f+c*.033f,tip,.046f);
                    if((k+i)%3==0)Sinew(Flesh,b,b+c*.096f,d*(r+.063f)+c*.179f,.026f);
                }
                Node(3+i,2,-Z*(.074f+i*.053f));
            }
            for(int i=0;i<6;i++){
                int s=i%2*2-1,j=5+3*i;
                float row=(float)(i/2);
                Cast(Rot,O,-Y*.342f,.102f,.066f);
                Knot(i<2?Shell:i<4?Leather:Blood,O,V(.129f,.128f,.126f));
                Knot(i<4?Rot:Flesh,V(.024f*s,-.154f,.026f),V(.105f,.142f,.099f));
                Sinew(Blood,Z*.112f,V(-.052f*s,-.179f,.126f),V(0,-.359f,.053f),.038f);
                Band(Rust,O,-.272f,-.201f,.097f,.119f,.92f);
                Node(j,1,V(.267f*s,.488f-.174f*row,.052f-.078f*row));
                Cast(Flesh,O,-Y*.33f,.081f,.07f);
                Sinew(Bone,X*.052f*s,V(.098f*s,-.149f,.033f),V(.051f*s,-.327f,.041f),.043f);
                if(i!=4){
                    Band(i<2?Leather:Shell,O,-.246f,-.093f,.104f,.098f,.91f);
                    Band(Rust,O,-.279f,-.246f,.102f,.111f,.92f);
                    Prism(Steel,V(.083f*s,-.299f,.031f),V(.157f*s,.093f,-.026f),.079f,.064f);
                }
                Node(j+1,j,Y*-.337f);
                EclipseClaw(.106f,s);
                if(i<2){
                    Arc(Rust,-Y*.205f,X,Y,107,262,.156f,.024f);
                    EclipseSkull(-Y*.221f,.111f,false);
                }
                else if(i>=4){
                    Sinew(Bone,-Y*.081f,V(.115f*s,-.297f,.071f),V(.049f*s,-.605f,.191f),.083f);
                    Sinew(Flesh,-Y*.081f,V(.095f*s,-.294f,.109f),V(.077f*s,-.477f,.169f),.039f);
                }
                Node(j+2,j+1,-Y*.337f);
            }
            for(int i=0;i<2;i++){
                int s=2*i-1;
                Arc(Blood,O,X,Y,16+180*i,148,.219f,.039f);
                for(int k=-4;k<=4;k++){
                    Vector3 d=Ray((.25f+.041f*k)*Tau)*s;
                    Vector3 t=d*.218f;
                    Cast(k==3&&i==1?Blood:Bone,t,t*.56f+V(.007f*k,-.026f*s*(k%2),.061f),.031f,.003f);
                }
                Node(23+i,2,Z*.096f);
            }
        }
        void EclipseSeraphPose()
        {
            float breath=Mathf.Sin(age*2.1f);
            float arc=variant==0?1f:variant==1?-1f:0;
            P(0,11*run-7*wind+14*strike,arc*(34*wind-53*follow),5*breath-8*flinch,
              V(.049f*Mathf.Sin(stride)*run,.046f*breath+.178f*ritual-.115f*burst-.77f*death,.134f*strike));
            P(1,3*breath-16*ritual-14*flinch+15*burst+46*death,12*arc*strike,0);
            P(2,-9*run-14*wind+21*strike+21*death,7*breath-22*arc*wind,0,Y*(-.32f*death+.042f*breath));
            float gape=.046f*ritual+.029f*wind+.031f*burst+.008f*breath;
            P(23,31*ritual+9*wind,0,6*flinch,Y*gape);
            P(24,-12*ritual-7*wind,0,-6*flinch,-Y*gape);
            P(3,6*breath,0,age*13+44*ritual+94*burst-94*death);
            P(4,-6*breath,0,-age*8-39*wind-57*strike+94*death);
            for(int i=0;i<6;i++){
                int j=5+3*i,s=i%2*2-1,k=i/2;
                float sway=Mathf.Sin(age*2.33f-k*.92f+s*.45f);
                float arm=variant==k?1f:.26f;
                float loft=128-46*k;
                float hit=arm*strike;
                P(j,18*run+4*sway+14*wind-98*hit-19*follow,
                    s*(14*sway-29*hit-25*burst),s*(loft*(1-death)+sway*9+14*phase*wind+22*ritual-22*burst-loft*hit*.84f));
                P(j+1,-24+11*sway-38*wind*arm+26*hit-34*ritual+19*burst,s*12,s*(17*sway-24*wind+23*burst));
                P(j+2,-19+9*breath+19*hit,56*s,s*(17*ritual-11*follow+28*flinch));
            }
        }

        // Keeper of Noon. The waist is a reversible hourglass. The blood
        // inside travels independently of the case. Each wing folds twice.
        void EclipseClock()
        {
            // Two prisoners fused at the waist in a corroded iron cage.
            // Both halves have a face. Blood counts the seconds as it turns.
            Knot(Blood,O,V(.162f,.216f,.179f));
            for(int k=0;k<4;k++){
                float t=k*Tau*.25f+Tau*.125f;
                Vector3 d=V(Mathf.Cos(t),0,Mathf.Sin(t));
                Wire(Rust,d*.418f+Y*.561f,d*.418f-Y*.561f,.029f);
                for(int s=-1;s<=1;s+=2){
                    Vector3 p=d*.427f+Y*(s*.439f);
                    Sinew(Bone,p,p+d*.031f+Y*(s*.173f),p+d*.186f+Y*(s*.311f),.067f);
                    Sinew(Flesh,p,d*.421f+Y*(s*.187f),d*.087f+Y*(s*.023f),.064f);
                }
            }
            for(int s=-1;s<=1;s+=2){
                Vector3 p=Y*(s*.542f);
                Band(Rust,p,-.059f,.059f,.454f,.454f,.87f);
                Band(Shell,p,-.032f,.032f,.467f,.467f,.87f);
                Cast(Rot,Y*(s*.047f),Y*(s*.49f),.073f,.237f);
                Knot(Blood,Y*(s*.347f),V(.246f,.212f,.207f));
                for(int side=-1;side<=1;side+=2){
                    for(int i=0;i<4;i++){
                        float h=(.446f-.089f*i)*s;
                        float w=.267f-.026f*i;
                        Sinew(i==1&&s<0?Blood:Bone,V(side*w,h,-.162f),V(side*(w+.033f),h-.017f*s,.121f),
                            V(.041f*side,h-.056f*s,w*.89f),.047f);
                    }
                    Vector3 outstretched=V(.36f*side,.33f*s,.174f);
                    Sinew(Leather,V(side*.126f,.428f*s,0),outstretched,V(side*.311f,.093f*s,.309f),.096f);
                    Knot(Flesh,V(side*.311f,.097f*s,.313f),V(.081f,.089f,.073f));
                    for(int j=-1;j<=1;j++)
                        Cast(Bone,V(side*.304f,.083f*s,.323f),V(side*(.291f+.046f*j),-.053f*s,.361f),.026f,.018f);
                }
            }
            Node(0,-1,Y*1.243f);
            for(int i=0;i<3;i++){
                Knot(Blood,O,V(.041f,.077f,.041f));
                Cast(Flesh,Y*.038f,Y*.117f,.022f,0);
                Node(i+1,0,V((i-1)*.061f,0,.277f));
            }

            Arc(Rust,O,X,Y,71,259,.761f,.036f);
            Arc(Bone,O,X,Y,322,90,.753f,.022f);
            for(int k=0;k<24;k++){
                Vector3 d=Ray(k*Tau/24);
                Vector3 c=Vector3.Cross(Z,d);
                Sinew(k%2==0?Steel:Bone,d*.727f,d*.824f+c*.028f,d*(k%2==0?.932f:.848f)-c*.027f,.047f);
                if(k%4==0)Sinew(Blood,d*.756f,d*.589f+Z*.071f,d*.461f+Z*.311f,.036f);
            }
            Node(4,0,-Z*.478f);
            for(int i=0;i<2;i++){
                float r=i==0?.849f:.628f;
                Wire(Steel,Y*-.184f,Y*r,.022f);
                Prism(Bone,Y*(r-.212f),Y*(r+.174f),.065f,.047f);
                Prism(Rust,Y*(r-.21f)+Z*.029f,Y*(r+.153f)+Z*.011f,.039f,.035f);
                Knot(i==0?Rust:Blood,O,V(.069f,.069f,.051f));
                Node(5+i,0,Z*(.429f+i*.082f));
            }
            for(int i=0;i<2;i++){
                int s=i*2-1,j=i*3+7;
                Vector3 h=V(.476f*s,.245f,0);
                Knot(Rot,O,V(.157f,.174f,.158f));
                Cast(Flesh,O,h,.121f,.088f);
                Sinew(Bone,Y*.089f,h*.5f+Y*.116f,h,.082f);
                for(int k=0;k<5;k++){
                    Vector3 p=h*(k*.227f), end=p+V(.044f*s,-.517f+.027f*k,-.058f*k);
                    Rag(k%2==0?Blood:Cloth,p,end,.203f);
                    Sinew(k%2==0?Rot:Leather,p,(p+end)*.5f+X*.042f*s,end,.059f);
                }
                Knot(Blood,h,V(.103f,.104f,.123f));
                Node(j,0,V(s*.361f,.221f,-.119f));
                Vector3 b=V(.393f*s,.354f,-.084f);
                Cast(Bone,O,b,.088f,.053f);
                Sinew(Blood,O,b*.49f+Y*.117f,b,.07f);
                for(int k=0;k<4;k++){
                    Vector3 p=b*(k*.247f);
                    Vector3 end=p+V(s*(.148f+.067f*k),-.675f+.096f*k,-.37f);
                    Rag(k==2?Blood:Cloth,p,end,.181f);
                    Sinew(k%2==0?Leather:Rust,p,(p+end)*.5f+Z*.073f,end,.073f);
                }
                Node(j+1,j,h);
                Knot(Rot,O,V(.117f,.112f,.126f));
                for(int k=0;k<5;k++){
                    Vector3 knee=V(s*(.287f+.033f*k),.124f-.126f*k,-.061f);
                    Vector3 end=V((.471f+.044f*k)*s,.367f-.258f*k,-.167f-.091f*k);
                    if(s<0&&k==1)end=knee+X*s*.102f;
                    EclipsePlate(O,knee,.118f,k%2==0?Rot:Leather);
                    Sinew(Flesh,O,knee*.46f+Z*.046f,knee,.082f);
                    Sinew(k==1&&s<0?Blood:Bone,knee,(end+knee)*.5f+Y*.076f,end,.071f);
                }
                Node(j+2,j+1,b);
            }
            Wire(Rust,O,-Y*.199f,.021f);
            Bell(-Y*.244f,.113f,false);
            Node(13,0,V(0,-.66f,-.221f));
            for(int i=0;i<2;i++){
                EclipseSkull(O,.179f,i==1);
                for(int s=-1;s<=1;s+=2){
                    Sinew(Bone,X*.119f*s,V(.233f*s,.277f,-.136f),V(.137f*s,.391f,-.154f),.058f);
                    Rag(Cloth,V(.113f*s,.089f,-.014f),V(.21f*s,-.391f,.083f),.123f);
                }
                Node(14+i,0,V(0,i==0?.696f:-.696f,.125f));
            }
        }

        void EclipseClockPose()
        {
            float tick=Mathf.Sin(age*3.24f), sway=Mathf.Sin(age*1.62f);
            float sweep=(variant==1?-1:1);
            float collapse=death*death;
            P(0,12*run+3*sway+22*strike-18*wind-17*ritual+48*collapse,
                16*sway+sweep*(48*wind-73*strike-92*follow),
                5*tick+17*flinch+153*ritual-34*burst+73*collapse,
                V(.11f*sway,.089f*tick+.175f*ritual-.267f*burst-.866f*death,.248f*strike));
            for(int i=0;i<3;i++){
                float d=age*1.23f+i/3f;
                float h=.42f-.84f*(d-Mathf.Floor(d));
                P(i+1,0,0,0,V(0,h,.25f*Mathf.Abs(h)));
            }
            P(4,0,0,-11*age+56*wind-16*strike+63*follow, Z*.118f*death);
            P(5,0,0,-12*age+16*tick+123*wind-109*strike-173*follow);
            P(6,0,0,78-3*age-43*wind+84*strike+112*follow);
            for(int i=0;i<2;i++){
                int s=i*2-1,j=7+i*3;
                float flap=Mathf.Sin(age*3.24f+.54f*s*run);
                float cut=variant==i||variant==2?1f:.15f;
                float wing=flap*(14+16*run)+33*wind-16*follow;
                P(j,3*sway,s*(26*run+31*wind-66*cut*strike-26*burst),s*(wing+21*ritual-32*burst-61*death));
                P(j+1,9*flap,s*(17*flap+21*wind-35*cut*strike),s*(16*tick-16*run-11*burst+22*ritual-43*death));
                P(j+2,0,s*(12*tick-19*cut*strike),s*(23*sway-39*run+7*phase-41*death));
            }
            P(13,15*run+17*wind-31*strike,0,27*tick+24*sway-91*ritual);
            P(14,12*tick-22*wind-13*ritual,17*sway-26*strike,11*flinch);
            P(15,-9*tick-29*ritual,19*sway+22*strike,180+7*flinch-13*sway);
        }
    }
}
