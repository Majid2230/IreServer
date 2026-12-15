using UnityEngine;
namespace Ire
{
    public sealed partial class BossArt
    {
        // Low relief only. The encounter remains in its original arena.
        // Paving stays below the attack layer at .079. Only the outer
        // edge of the relief carries broken ribs, teeth or standing stones.
        void Inlay(int ink,Vector3 a,Vector3 b,float width){
            Vector3 edge=Vector3.Cross(b-a,Y).normalized*width;
            var rise=Y*.027f;
            Quad(ink,a+rise+edge,a+rise-edge,b+rise-edge,b+rise+edge,Y);
        }
        void VenueBuild(){
            if(design==12){
                // Two inlaid processional aisles split at the empty dais.
                for(int side=-1;side<=1;side+=2){
                    Vector3 axis=X*side;
                    int metal=side<0?Rust:Steel;
                    for(int j=-4;j<4;j++){
                        Vector3 a=axis*1.52f+Z*(j*1.35f);
                        Inlay(metal,a,a+Z*1.19f,.071f);
                        Inlay(metal,a-Z*.06f,a-axis*.63f+Z*.42f,.039f);
                        Inlay(Shell,a-axis*.63f+Z*.42f,a+Z*1.19f,.041f);
                        Vector3 stone=axis*(5.86f-.082f*j*j)+Z*(j*1.09f);
                        Cast(metal,stone,stone+Y*.16f,.34f,.26f);
                        Leaf(side<0?Trim:Rim,stone,stone+Y*(j%2==0?.49f:.32f),X*.15f,Z*.15f,.38f);
                    }
                }
                return;
            }
            if(design==2||design==15){
                // Broken keel beams pushed up from each side of the wreck.
                for(int i=-1;i<=1;i+=2)for(int j=-4;j<=4;j++){
                    Vector3 d=X*i,w=Z*(j*1.12f);
                    Vector3 a=w+d*(2.03f+.23f*Mathf.Abs(j)),b=d*(5.62f-.117f*j*j)+w+Z*.23f;
                    Inlay(j%3==0?Rust:Leather,a,b,.105f);
                    Inlay(Shell,a+d*.38f+Z*.18f,b+Z*.19f,.042f);
                    Sinew(j%2==0?Bone:Rust,b,b+d*.36f+Y*.077f,b+d*.7f+Y*(.46f-.052f*Mathf.Abs(j)),.13f);
                }
                return;
            }
            // Broken astrolabes, kiln grates, tide lines and quarry trails.
            int spokes=design==13?12:design==14?16:design==17?8:6+design%4;
            for(int j=0;j<spokes;j++){
                float angle=(j+.137f*design)*Tau/spokes;
                Vector3 d=V(Mathf.Sin(angle),0,Mathf.Cos(angle)),t=Vector3.Cross(d,Y);
                if(design==13 || design==14 || design==17){
                    float r=design==13?3.37f+(j%3)*.63f:4.58f;
                    Inlay(Trim,d*r,d*5.62f,j%2==0?.058f:.027f);
                    Inlay(Steel,d*4.79f-t*.43f,d*4.79f+t*.43f,.048f);
                    if(design==13){
                        Vector3 node=d*r;
                        for(int q=0;q<6;q++){
                            float a=q*Tau/6f,b=(q+1)*Tau/6f;
                            Inlay(Trim,node+d*.28f*Mathf.Cos(a)+t*.28f*Mathf.Sin(a),
                                node+d*.28f*Mathf.Cos(b)+t*.28f*Mathf.Sin(b),.043f);
                        }
                    }else{
                        Vector3 stem=d*5.86f;
                        Leaf(j%2==0?Steel:Trim,stem-d*.4f,stem+d*.54f+Y*.32f,t*.21f,Y*.15f,.46f);
                    }
                }else if(design>=18){
                    // Three uneven scratches at each turn of the hunt.
                    for(int q=-1;q<=1;q++){
                        Vector3 h=t*(.21f*q);
                        Inlay(q==0?Rust:Dark,d*(3.3f+.33f*(j%3))+h,d*(5.62f-.21f*q)+h+t*.64f,.043f);
                    }
                }else if(house[design]==1){
                    Vector3 a=d*3.19f,b=d*5.7f;
                    Inlay(Rust,a,b,.09f);
                    for(int q=0;q<5;q++){
                        Vector3 p=a+d*(q*.53f);
                        Inlay(Shell,p,p+t*(.88f+q*.091f),.055f);
                    }
                    if(design==7||design==16){
                        Cast(Dark,b,b+d*.42f+Y*.32f,.27f,.176f);
                        Cast(Rust,b+Y*.08f,b+d*.43f+Y*.36f,.152f,.111f);
                    }
                }else{
                    float r=3.54f+.49f*(j%3);
                    for(int q=0;q<2;q++){
                        Vector3 a=d*(r+.43f*q);
                        Inlay(Steel,a-t*.91f,a+d*.24f,.054f);
                        Inlay(q==0?Rim:Shell,a+d*.24f,a+t*1.13f,.041f);
                    }
                }
            }
        }
    }
}
