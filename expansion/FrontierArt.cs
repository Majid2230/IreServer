using UnityEngine;
using System;

namespace Ire
{
    // A separate orthographic stage above Camp. The angled floor keeps the
    // combat plane and the painted warnings in the same world coordinates.
    public sealed class FrontierArt
    {
        GameObject root;
        Mesh mesh;
        Camera eye;
        Material mat;
        const int Budget=2400;
        readonly Vector3[] verts=new Vector3[Budget*4];
        readonly Color32[] ink=new Color32[Budget*4];
        readonly int[] indices=new int[Budget*6];
        int n,previous;
        static readonly int[] Dyes={0xad3446,0x2dc2ad,0xad74e5,0xfbb44d,0xf0e6cf,0x3957aa};
        static readonly int[] Banners={0xdd6942,0xc47737,0x5bb0bd,0x9583d9,0xed833d,0xef7894,0xe8cea0,0xf7df80,0x57cabc,0xff7b32,0xc692ff};
        static readonly int[] Stones={0x33303c,0x372833,0x253443,0x272439,0x3c302e,0x342939,0x323440,0x433434,0x203941,0x43282b,0x332945};
        public FrontierArt(){
            root=new GameObject("The Outer Court");root.layer=28;
            root.transform.position=new Vector3(0,5000,0);
            mesh=new Mesh();
            for(int i=0;i<Budget;i++){
                int k=6*i,j=4*i;
                indices[k]=j;indices[k+1]=j+1;indices[k+2]=j+2;indices[k+3]=j;indices[k+4]=j+2;indices[k+5]=j+3;
            }
            mesh.vertices=verts;mesh.triangles=indices;
            root.AddComponent<MeshFilter>().sharedMesh=mesh;
            var renderer=root.AddComponent<MeshRenderer>();
            mat=new Material(Shader.Find("Sprites/Default"));mat.mainTexture=Texture2D.whiteTexture;
            renderer.sharedMaterial=mat;renderer.receiveShadows=false;
            renderer.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            var view=new GameObject("Court eye");
            view.transform.SetParent(root.transform,false);
            view.transform.localRotation=Quaternion.Euler(53f,0,0);
            view.transform.localPosition=-(view.transform.forward*20f)+new Vector3(0,.05f,0);
            eye=view.AddComponent<Camera>();
            eye.depth=3000;eye.cullingMask=1<<28;eye.orthographic=true;
            eye.clearFlags=CameraClearFlags.SolidColor;eye.backgroundColor=Tint(0x100f18,1);
        }
        public void Close(){
            if(eye!=null)eye.enabled=false;
            if(root!=null)UnityEngine.Object.Destroy(root);
            if(mesh!=null)UnityEngine.Object.Destroy(mesh);
            if(mat!=null)UnityEngine.Object.Destroy(mat);
        }
        static Color32 Tint(int c,float k){
            return new Color32((byte)Mathf.Min(255,((c>>16)&255)*k),(byte)Mathf.Min(255,((c>>8)&255)*k),(byte)Mathf.Min(255,(c&255)*k),255);
        }
        void Quad(Vector3 a,Vector3 b,Vector3 c,Vector3 d,int color,float shade){
            Color32 col=Tint(color,shade);
            if(n>=verts.Length)return;
            verts[n]=a;verts[n+1]=b;verts[n+2]=c;verts[n+3]=d;
            ink[n]=ink[n+1]=ink[n+2]=ink[n+3]=col;n+=4;
        }
        void Plate(float x,float z,float w,float d,int col,float k){
            Quad(new Vector3(x-w,0,z-d),new Vector3(x-w,0,z+d),new Vector3(x+w,0,z+d),new Vector3(x+w,0,z-d),col,k);
        }
        void Block(float x,float y,float z,float w,float h,float d,int col){
            Vector3 a=new Vector3(x-w,y+h,z-d),b=new Vector3(x-w,y+h,z+d),c=new Vector3(x+w,y+h,z+d),e=new Vector3(x+w,y+h,z-d);
            Quad(a,a-Vector3.up*h*2,e-Vector3.up*h*2,e,col,.62f);
            Quad(a,b,c,e,col,1);
        }
        void Arc(float x,float z,float r,float width,int color,float k,float start=0,float length=6.283185f){
            Vector3 origin=new Vector3(x,.021f,z);
            Vector3 old=new Vector3(Mathf.Cos(start),0,Mathf.Sin(start));
            for(int j=1;j<=44;j++){
                float a=start+length*j/44;
                Vector3 next=new Vector3(Mathf.Cos(a),0,Mathf.Sin(a));
                Quad(origin+old*r,origin+next*r,origin+next*(r-width),origin+old*(r-width),color,k);old=next;
            }
        }
        void Rod(Vector3 a,Vector3 b,float width,int color){
            Vector3 side=Vector3.Cross(b-a,eye.transform.forward).normalized*width;
            Quad(a-side,a,b,b-side,color,.66f);Quad(a,a+side,b+side,b,color,1);
        }
        void Figure(float x,float z,float target,float tz,int type,int cloth,float stride,float swing,float now,bool rival,bool flash){
            Vector3 h=new Vector3(x,.44f+.04f*Mathf.Abs(stride),z),up=Vector3.up;
            Vector3 f=new Vector3(target-x,0,tz-z).normalized;
            if(f.sqrMagnitude<.2f)f=Vector3.right;
            Vector3 lateral=Vector3.Cross(f,up);
            int steel=rival?0x99767c:0x93a9b4,bright=flash?0xffb55f:rival?0xf19966:0xe8f6f2;
            Vector3 shoulder=h+up*.36f+f*swing*.14f;
            for(int i=-1;i<=1;i+=2){
                Vector3 boot=h+lateral*.16f*i+f*(stride*.20f*i)-up*(.36f-Mathf.Max(0,stride*i)*.09f);
                Rod(h,boot,.102f,steel);
                Block(boot.x,boot.y,boot.z,.115f,.09f,.1f,0x3e404e);
            }
            var tail=h-f*(.55f+.05f*Mathf.Sin(now*7))-up*.21f;
            Quad(shoulder+lateral*.22f,shoulder-lateral*.22f,tail-lateral*.39f,tail+lateral*.25f,cloth,.94f);
            Rod(tail-lateral*.39f,tail+lateral*.25f,.028f,0xe5b563);
            Rod(h,shoulder,.242f,steel);
            Rod(shoulder-lateral*.31f,shoulder+lateral*.31f,.135f,bright);
            Vector3 helm=shoulder+up*.245f;
            Block(helm.x,helm.y,helm.z,.155f,.172f,.16f,steel);
            Block(helm.x,helm.y-.03f,helm.z-.16f,.144f,.041f,.028f,0x231d28);
            Block(helm.x,helm.y-.03f,helm.z-.19f,.081f,.021f,.021f,bright);
            Rod(helm+up*.125f,helm+up*.36f-f*.25f,.067f,cloth);
            for(int i=-1;i<=1;i+=2){
                Vector3 elbow=shoulder+lateral*i*.25f;
                Vector3 hand=elbow+f*(.23f+swing*.21f)-up*(.23f-swing*.12f);
                Rod(elbow,hand,.106f,steel);
                if(type==1){Block(hand.x,hand.y,hand.z,.174f,.155f,.163f,bright);continue;}
                if(i==-1&&type==6){Block(hand.x,hand.y,hand.z,.26f,.32f,.16f,cloth);Block(hand.x,hand.y,hand.z,.13f,.13f,.18f,bright);continue;}
                if(i<0&&type!=3)continue;
                float angle=.77f-1.76f*swing;
                Vector3 axis=(f*Mathf.Cos(angle)+lateral*Mathf.Sin(angle)*i+up*.39f).normalized;
                Vector3 end=hand+axis*(type==2?1.57f:type==3?.53f:type==5?1.2f:.85f);
                Rod(hand-axis*.18f,hand+axis*.19f,.057f,0xe4b05c);
                Rod(hand+axis*.17f,end,type==2?.032f:type==5?.047f:.075f,type==4||type==2?0x9a7855:bright);
                if(type==4)Block(end.x,end.y,end.z,.22f,.218f,.2f,bright);
                if(type==2)Rod(end-axis*.3f,end+axis*.16f,.089f,bright);
            }
        }
        void Court(FrontierRound s,float now){
            int stone=Stones[s.op],cloth=Banners[s.op];
            for(int j=-4;j<=4;j++)for(int i=-8;i<=8;i++){
                float x=i*.8f,z=j*.68f;
                Plate(x,z,.391f,.329f,stone,1+((i*13+j*37+300)%5)*.045f);
            }
            for(int side=-1;side<=1;side+=2){
                Plate(0,side*2.70f,6,.035f,cloth,1);Plate(side*6,0,.035f,2.7f,cloth,1);
                for(int j=-2;j<=2;j++){
                    float x=6.44f*side,z=j*1.38f;
                    Block(x,.13f,z,.31f,.19f,.32f,stone);Block(x,.51f,z,.19f,.29f,.19f,0x695769);
                    Block(x,.85f,z,.27f,.067f,.25f,0x938579);
                    if((j+s.room)%2==0)Block(x,1.06f,z,.084f,.147f+.053f*Mathf.Sin(now*9+j),.08f,cloth);
                }
            }
            for(int j=-4;j<=4;j++){
                float x=j*1.44f,z=3.11f;
                Block(x,.20f,z,.694f,.26f,.27f,stone);
                if((j&1)==0)Block(x,.58f,z,.31f,.27f,.18f,cloth);
            }
            // Route landmarks and family crests remain outside the combat hit plane.
            if(s.op==8){
                for(int i=-2;i<=2;i++){
                    float x=2.5f*i;
                    for(int j=-1;j<=1;j+=2){
                        Block(x+j*.44f,.72f,3.13f,.10f,.72f,.12f,0x536573);
                        Rod(new Vector3(x+j*.44f,1.45f,3.13f),new Vector3(x,1.84f,3.13f),.091f,0x6b7e84);
                    }
                    Block(x,.62f,3.10f,.18f,.21f,.13f,cloth);
                    Plate(x,0,.012f,2.61f,cloth,.50f);
                }
                for(int j=0;j<20;j++){
                    float x=-5.8f+(j*7.61f+now*.35f)%11.6f;
                    Plate(x,(j%5-2)*.37f,.21f,.02f,0x62afbd,.68f);
                }
            }else if(s.op==9){
                for(int i=-1;i<=1;i++){
                    float x=3*i;
                    for(int j=-2;j<=2;j++){
                        Block(x+j*.27f,.69f,3.1f,.122f,.62f-.089f*Math.Abs(j),.16f,0x935543);
                        Block(x+j*.27f,.71f,3.0f,.041f,.39f,.04f,cloth);
                    }
                    for(int j=-1;j<=1;j+=2)Plate(x+j*.93f,0,.034f,2.61f,0xc36a39,.55f);
                }
            }else if(s.op==10){
                for(int i=-3;i<=3;i++){
                    float x=1.72f*i,y=1.24f+.092f*Mathf.Sin(now*1.8f+i);
                    for(int j=-1;j<=1;j+=2){
                        var b=new Vector3(x+j*.35f,y,3.02f);
                        Rod(b,new Vector3(x,y+.68f,3.02f),.063f,0xbe9add);
                        Rod(b,new Vector3(x,y-.68f,3.02f),.063f,0x8960bb);
                    }
                    Block(x,y,3.02f,.048f,.295f,.05f,0xe5d5fd);
                }
                for(int j=-1;j<=1;j+=2)Plate(0,j*1.35f,5.85f,.022f,cloth,.5f);
            }else{
                for(int j=0;j<8;j++){
                    float t=j*.785398f+s.op*.21f;
                    var a=new Vector3(Mathf.Cos(t),0,Mathf.Sin(t));
                    var b=new Vector3(-a.z,0,a.x);
                    Quad(a*2.07f,a*1.77f+b*.12f,a*1.2f,a*1.77f-b*.12f,cloth,.45f);
                }
            }
            Arc(0,0,2.23f,.025f,cloth,.54f);Arc(0,0,2.12f,.05f,cloth,.34f);
            if(s.op>=8){
                if(s.t%50>=34){
                    float k=.48f+(s.t%50-34)*.031f;
                    if(s.op==8)Plate(0,0,6,.88f,0xb63c47,k);
                    if(s.op==9)Plate(((s.t/50+1)%3-1)*3,0,.95f,2.7f,0xe45131,k);
                    if(s.op==10)for(int i=-1;i<=1;i+=2)Plate(0,2.03f*i,6,.68f,0xcf354b,k);
                }
                for(int i=0;i<2;i++){
                    float x=i==0?-2.6f:2.45f,z=(i+s.room)%2==0?1.82f:-1.82f;
                    bool lit=(s.marks&(1<<i))!=0;
                    Arc(x,z,.82f,.065f,lit?0x42bea8:0xffbe47,1);
                    if(!lit){Arc(x,z,.61f,.1f,0xffe28f,1,now*2,4);Block(x,.31f,z,.084f,.2f,.08f,0xffc65a);}
                }
            }
        }
        public void Draw(FrontierRound s,int tint,Vector2 hero,Vector2 enemy,float stride,float swing,float attack,bool flash){
            eye.orthographicSize=4.22f*Mathf.Max(1,Screen.height*960f/(570f*Screen.width));
            n=0;
            float time=Time.realtimeSinceStartup;
            Court(s,time);
            float x=hero.x,z=hero.y,u=enemy.x,v=enemy.y;
            if(s.lamp>0){
                float a=s.lx*.01f,b=s.ly*.01f;
                Arc(a,b,2.35f,.045f,0x56ced3,1);Arc(a,b,2.32f,.07f,0xa8f1ce,1,time*2,1.4f);
                Block(a,.28f,b,.15f,.24f,.15f,0xffc449);Block(a,.54f,b,.2f,.048f,.2f,0x70544e);
            }
            if(s.wind>0){
                int red=s.Danger()?0xff5b46:0xcd4b47;
                float k=.45f+.19f*Mathf.Sin(time*13);
                if(s.shape==1){Plate(0,s.ty*.01f,6,.75f,red,k);Plate(0,s.ty*.01f-.75f,6,.04f,red,1);Plate(0,s.ty*.01f+.75f,6,.04f,red,1);}
                else{
                    float a=s.shape==2?s.tx*.01f:u,b=s.shape==2?s.ty*.01f:v,r=s.shape==2?1.35f:s.shape==0?1.95f:3.45f;
                    Arc(a,b,r,s.shape==3?1.92f:r,red,k);Arc(a,b,r,.065f,red,1);
                    if(s.shape==3)Arc(a,b,1.55f,.05f,red,1);
                }
            }
            Arc(x,z,.424f,.411f,0x15121c,1);
            Arc(x,z,.46f,.054f,s.safe>0?0xffdb7d:0x6fe6e0,1);
            if(swing>.05f)Arc(x,z,FrontierRound.Reach[s.cls]*.01f,.06f,0xffe59d,1);
            // Offset shoulders when the two feet occupy a single point.
            // Feet, attack rings and the red strike center remain exact.
            float model=u;
            if(Mathf.Abs(u-x)<.66f&&Mathf.Abs(v-z)<.53f)model=x+(u<x?-.65f:.65f);
            if(s.foe>0){
                if(s.guard==3)Arc(u,v,.74f,.109f,0x7fc8f3,1);
                Arc(u,v,.46f,.45f,0x18121d,1);Arc(u,v,.49f,.053f,0xef6957,1);
                if(v>z)Figure(model,v,x,z,s.style,Banners[s.op],s.wind>0?0:Mathf.Sin(time*9),attack,time,true,s.wind>0);
            }
            Figure(x,z,model,v,s.cls,Dyes[tint],stride,swing,time,false,flash);
            if(s.foe>0&&v<=z)Figure(model,v,x,z,s.style,Banners[s.op],s.wind>0?0:Mathf.Sin(time*9),attack,time,true,s.wind>0);
            for(int i=n;i<previous;i++)verts[i]=Vector3.zero;
            previous=n;
            mesh.vertices=verts;mesh.colors32=ink;mesh.RecalculateBounds();
        }
    }
}
