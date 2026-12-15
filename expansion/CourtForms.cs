using UnityEngine;
namespace Ire
{
    public sealed partial class BossArt
    {
        // Two separate skeletons. Each has an independent hip, a head,
        // shoulders, elbows, a train and a seal of ice at the feet.
        float courtRime;
        bool queen;
        void CourtBuild(){
            int n=queen?16:0;
            bool q=queen;
            if(!q){
                Band(Shell,O,-.28f,.34f,.27f,.43f,.72f);
                for(int j=0;j<4;j++){
                    float h=.096f*j;
                    Band(j%2==0?Steel:Shell,O,h-.16f,h-.057f,.31f+h*.44f,.344f+h*.44f,.73f);
                    Band(Rust,O,h-.073f,h-.052f,.349f+h*.44f,.348f+h*.44f,.74f);
                }
                for(int j=-3;j<=3;j++){
                    float x=j*.085f;
                    Prism(j==0?Blood:Rim,V(x,.28f,.34f-Mathf.Abs(x)*.3f),V(x*.61f,-.21f+Mathf.Abs(x)*.83f,.272f),.044f,.03f);
                }
                for(int i=-1;i<=1;i+=2){
                    Knot(Leather,V(i*.173f,-.38f,0),V(.148f,.245f,.15f));
                    Cast(Steel,V(i*.187f,-.47f,0),V(i*.255f,-.87f,.05f),.156f,.11f);
                    Knot(Shell,V(i*.255f,-.904f,.13f),V(.15f,.085f,.241f));
                    Prism(Trim,V(i*.17f,-.51f,.123f),V(i*.26f,-.852f,.17f),.12f,.06f);
                }
            }else{
                Knot(Cloth,O,V(.221f,.47f,.181f));
                Band(Leather,O,-.26f,.25f,.101f,.23f,.88f);
                Band(Trim,O,-.17f,-.1f,.144f,.16f,1.13f);
                for(int j=0;j<12;j++){
                    float a=j*Tau/12f;Vector3 v=V(Mathf.Cos(a),0,Mathf.Sin(a));
                    Rag((j%4==0)?Rim:Cloth,v*.124f-Y*.18f,v*(j%3==0?.46f:.31f)-Y*(.94f+j%4*.07f)-Z*.22f,.103f);
                    Cast(Trim,v*.13f-Y*.16f,v*.24f-Y*.51f-Z*.065f,.022f,.003f);
                }
                for(int j=0;j<5;j++)Jewel(j==2?Hot:Trim,V(0,j*.091f-.12f,.157f+.017f*j),j==2?.058f:.032f);
            }
            Node(n,-1,Y*(q?1.22f:.984f));
            if(q){
                Knot(Cloth,O,V(.168f,.244f,.163f));
                Band(Dark,O,-.075f,.19f,.138f,.106f,1.4f);
                for(int j=-3;j<=3;j++){
                    float x=j*.042f;
                    Rag(j%3==0?Rim:Steel,V(x,.12f,.173f),V(x*.97f,-.23f+Mathf.Abs(x)*.74f,.21f),.024f);
                }
                Arc(Trim,-Z*.14f,X,Y,-24,228,.352f,.026f);
                for(int j=-3;j<=3;j++){
                    Vector3 v=V(Mathf.Sin(j*.43f),Mathf.Cos(j*.43f),0);
                    Prism(Rim,v*.297f-Z*.14f,v*(j%2==0?.556f:.47f)-Z*.14f,.053f,.021f);
                }
            }else{
                Band(Shell,O,-.203f,.203f,.176f,.191f,1.13f);
                Band(Dark,O,-.048f,.033f,.209f,.212f,1.16f);
                Band(Trim,O,.126f,.18f,.209f,.225f,1.13f);
                for(int j=0;j<9;j++){
                    Vector3 v=V(Mathf.Sin(j*Tau/9),0,Mathf.Cos(j*Tau/9));
                    Cast(j%3==0?Trim:Steel,v*.195f+Y*.15f,v*.284f+Y*(j%3==0?.443f:.273f),.069f,.037f);
                }
                for(int i=-1;i<=1;i+=2){
                    Jewel(Hot,V(i*.066f,-.008f,.23f),.027f);
                    Prism(Steel,V(i*.146f,.05f,.156f),V(i*.07f,-.213f,.195f),.092f,.061f);
                }
            }
            Node(n+1,n,Y*.499f+Z*.046f);
            for(int j=0;j<2;j++){
                int i=j*2-1;
                int b=n+2+2*j;
                if(q){
                    Cast(Leather,O,-Y*.342f,.094f,.051f);
                    for(int l=0;l<3;l++)Rag(l==0?Trim:Cloth,Y*.04f,V(i*(.31f+.115f*l),-.42f-.17f*l,-.32f),.092f);
                }else{
                    Band(Shell,O,-.16f,.174f,.267f,.245f,1.08f);
                    Band(Trim,O,.095f,.137f,.286f,.27f,1.02f);
                    for(int l=-1;l<=1;l++)
                        Cast(Steel,V(.17f*i,.139f,.129f*l),V(.32f*i,.418f-.06f*l,.173f*l),.092f,.045f);
                    Cast(Leather,O,-Y*.396f,.149f,.117f);
                }
                Node(b,n,V(i*(q?.24f:.496f),.289f,0));
                Cast(q?Rim:Steel,O,-Y*.356f,q?.052f:.13f,q?.036f:.224f);
                if(q){
                    for(int l=-2;l<=2;l++)Cast(Rim,-Y*.346f,V(l*.043f,-.554f+Mathf.Abs(l)*.027f,.06f),.019f,.002f);
                    Arc(Trim,-Y*.59f,X,Z,0,360,.182f,.016f);
                    Jewel(Light,-Y*.59f,.071f);
                }else{
                    Band(Rust,O,-.338f,-.257f,.234f,.216f,1.04f);
                    Knot(Shell,-Y*.43f,V(.217f,.186f,.247f));
                    for(int l=-1;l<=1;l++)
                        Prism(Rim,V(i*.18f,-.255f,l*.11f),V(i*.234f,-.68f,l*.14f),.088f,.038f);
                }
                Node(b+1,b,-Y*(q?.342f:.38f));
                for(int l=0;l<4;l++){
                    float x=i*(.19f-l*.066f);
                    Rag(l==1?Blood:q?Rim:Cloth,V(x,0,0),V(x*2.5f,-1.1f-.07f*l,-.35f-l*.081f),.112f);
                }
                Node(n+6+j,n,V(i*.15f,.24f,-.19f));
            }
            // The ice seal is hidden when that warden can move.
            for(int j=0;j<11;j++){
                float a=j*Tau/11f;
                Vector3 d=V(Mathf.Sin(a),0,Mathf.Cos(a));
                float h=.53f+.27f*(j%3)+.35f*(1-d.z);
                Prism(j%3==1?Light:Rim,d*.283f,d*.63f+Y*h,.169f,.121f);
                Prism(Steel,d*.44f,d*.77f+Y*h*.6f,.107f,.075f);
            }
            Node(n+15,n,-Y*(q?1.213f:.98f));
        }
        void CourtPose(){
            bool q=queen;
            int n=q?16:0;
            float sealedPose=Ease(courtRime);
            float live=1-sealedPose;
            float w=wind*live,h=strike*live,r=follow*live;
            float lift=q?.05f*Mathf.Sin(age*2.66f)*live:0;
            float sway=run*Mathf.Sin(stride)*live;
            P(n,live*(q?5-16*w+19*h:-8*w+17*h+6*r)+death*66+8*sealedPose,
              live*(w*26-h*18)+sway*6,flinch*live*7+death*(q?37:-37),
              V(.045f*sway,lift-.45f*death-.094f*w-.11f*sealedPose,.18f*h));
            P(n+1,live*(8*w-14*h+9*flinch)+sealedPose*21,live*(-19*w+17*h),q?-11:0);
            for(int j=0;j<2;j++){
                int i=j*2-1;
                int b=n+2+2*j;
                float lead=variant==2||variant==j?1:.46f;
                float sweep=(q?18:6)*i*sway;
                // On a seal the Crown braces his fists against his chest,
                // while the Veil folds her arms down over her mantle.
                P(b,(q?32:11)+sweep+(q?38:126)*w*lead+(q?83:42)*h+28*r+
                  (q?-21:31)*sealedPose,live*i*(w*23-h*13),
                  i*((q?32+76*w-19*h:11+31*w+7*r)-(q?23:19)*sealedPose));
                P(b+1,(q?18:23)+59*w-16*h+16*r+sealedPose*(q?12:64),-i*sealedPose*34,0);
                P(n+6+j,live*(14+6*Mathf.Sin(age*3+i)+39*h+18*r+18*run),12*i,4*i+live*11*w*i);
            }
        }
    }
}
