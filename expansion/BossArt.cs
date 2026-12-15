using System;
using System.Collections.Generic;
using UnityEngine;

namespace Ire
{
    // Retain the original health, status and quest lifecycle.
    // The new body controls attack timing, location and moving contact volumes.
    public sealed partial class BossArt : MonoBehaviour
    {
        const int Dark=0, Shell=1, Steel=2, Rim=3, Trim=4, Light=5, Hot=6, Cloth=7;
        const float Tau=6.28318530718f;
        static readonly Vector3 X=Vector3.right, Y=Vector3.up, Z=Vector3.forward, O=Vector3.zero;
        static Vector3 V(float x,float y,float z) { return new Vector3(x,y,z); }

        // The same monster can return in another encounter. Resolve the costume
        // from the encounter ID rather than the shared model or animation name.
        internal static int Design(int id)
        {
            switch(id){
                // Floor 30 rematches, floor 40 duels, then the three Keepers.
                case 350306:return 3; case 360306:return 8; case 370306:return 11;
                case 350406:return 0; case 360406:return 5; case 370406:return 2;
                case 350506:return 4; case 360506:return 6; case 370506:return 10;
            }
            if(id==181018)return 12; // Veil owns a separate monster record.
            if(id>=181000 && id<181015)return id-181000;
            if(id>=182000 && id<182003)return id-182000;
            int w=id-181101;
            if(w>=0 && w<55 && w%20<15)return 15+w/20;
            if(id>=182901 && id<=182912)return 18+id-182901;
            return -1;
        }

        static readonly int[] rigs={0,1,2,3,4, 5,1,2,6,7, 0,8,1,9,5, 7,6,9,
                                    7,10,11,6,9,7,10,11,6,9,7,10};
        const int Blood=8, Flesh=9, Bone=10, Rot=11, Leather=12, Rust=13;
        static readonly int[] accents={
            0xa4c1b5,0xde9d56,0x9cb1b8,0x7ba19c,0xbabd89,
            0xbe5e3c,0xd9a254,0xd7985d,0xbc3a28,0xd78646,
            0xae93a4,0xadbac7,0xb6919e,0x899da5,0xd7ac67,
            0xbbbbaa,0xbd6535,0xb09a99,
            0x939a70,0xd69962,0xb58659,0xdda659,0x8c8965,0xb74e38,
            0xa68e93,0xdd9451,0xc94131,0x90aeab,0xada4b0,0xcc8643
        };
        static readonly int[] house={0,0,0,0,0,1,1,1,1,1,2,2,2,2,2,0,1,2,
                                      0,2,1,1,0,0,2,1,1,0,2,1};

        int design=-1, rig;
        MonsterController actor;
        Material finish;
        float age;
        bool pending;
        readonly List<GameObject> parts=new List<GameObject>();
        readonly List<Mesh> meshes=new List<Mesh>();
        readonly List<Vector3> points=new List<Vector3>(4096);
        readonly List<Vector2> texels=new List<Vector2>(4096);

        public static void Attach(MonsterController who)
        {
            if(who==null)return;
            ReturnEncounter.Attach(who);
            if(who.MonsterIndex==183547) WesternVigil.Attach(who);
            int d=Design(who.MonsterIndex);
            BossArt a=who.GetComponent<BossArt>();
            if(d<0) { if(a!=null)a.Clear(); return; }
            if(a==null)a=who.gameObject.AddComponent<BossArt>();
            if(a==null)return;
            a.Clear();
            a.actor=who; a.design=d; a.rig=rigs[d]; a.age=0;
            a.enabled=true; a.pending=true;
            a.RememberHost();
        }

        void Clear()
        {
            RestoreHost();
            ReleaseBody();
            for(int i=0;i<parts.Count;i++)
                if(parts[i]!=null) { parts[i].SetActive(false); Destroy(parts[i]); }
            for(int i=0;i<meshes.Count;i++) if(meshes[i]!=null) Destroy(meshes[i]);
            if(finish!=null)Destroy(finish);
            FreeSkin();
            parts.Clear(); meshes.Clear(); points.Clear(); texels.Clear();
            finish=null; meshesSeed=0;
            pending=false; design=-1;
        }
        void OnDestroy(){ Clear(); }

        static Color RGB(int value)
        {
            return new Color(((value>>16)&255)/255f,((value>>8)&255)/255f,(value&255)/255f,1f);
        }
        // Each house has its own 1024-square skin. UVs address sixteen rows
        // of materials, eight light values, then their blood-soaked twins.
        // Keep just one copy per active house, including multi-actor rooms.
        static readonly Texture2D[] skins=new Texture2D[3];
        static readonly int[] uses=new int[3];
        int skinIndex=-1;
        bool stained;
        void FreeSkin()
        {
            if(skinIndex<0)return;
            if(--uses[skinIndex]==0){
                if(skins[skinIndex]!=null)Destroy(skins[skinIndex]);
                skins[skinIndex]=null;
            }
            skinIndex=-1;
        }
        bool Metal()
        {
            Shader shader=Shader.Find("Legacy Shaders/VertexLit");
            if(shader==null || !shader.isSupported)shader=Shader.Find("Legacy Shaders/Diffuse");
            if(shader==null || !shader.isSupported)return false;
            skinIndex=house[design];uses[skinIndex]++;
            if(skins[skinIndex]==null){
                using(var s=typeof(BossArt).Assembly.GetManifestResourceStream("Ire.Hide"+skinIndex+".png")){
                    if(s==null)throw new System.IO.IOException("Missing encounter skin");
                    var bytes=new System.IO.BinaryReader(s).ReadBytes((int)s.Length);
                    var sheet=new Texture2D(2,2,TextureFormat.RGB24,false);
                    skins[skinIndex]=sheet;
                    if(!sheet.LoadImage(bytes)||sheet.width!=1024||sheet.height!=1024)
                        throw new System.IO.IOException("Invalid encounter skin");
                    sheet.wrapMode=TextureWrapMode.Clamp;
                    sheet.filterMode=FilterMode.Bilinear;
                    sheet.hideFlags=HideFlags.HideAndDontSave;
                    sheet.Apply(false,true);
                }
            }
            finish=new Material(shader);
            finish.mainTexture=skins[skinIndex];
            stained=false;
            finish.color=new Color(.73f,.73f,.73f,1);
            if(finish.HasProperty("_Emission"))finish.SetColor("_Emission",new Color(.34f,.33f,.32f,1));
            if(finish.HasProperty("_SpecColor"))finish.SetColor("_SpecColor",new Color(.11f,.10f,.085f,1));
            return true;
        }

        // Project the same grain across adjacent facets of a plate. When
        // crossing a tile edge, shift the entire triangle rather than wrapping
        // its vertices independently, which would stretch the stain.
        void Face(int ink,Vector3 a,Vector3 b,Vector3 c,Vector3 outwards)
        {
            Vector3 n=Vector3.Cross(b-a,c-a);
            if(n.sqrMagnitude<1e-13f)return;
            if(Vector3.Dot(n,outwards)<0){Vector3 tmp=b;b=c;c=tmp;n=-n;}
            n.Normalize();
            // Keep downward faces in occlusion. The three-quarter key catches
            // upper cheek planes and exposed plate edges, leaving room for
            // the arena's lights and the brief white flinch pass.
            float h=.356f+n.y*.385f+n.z*.143f-n.x*.175f;
            ink=Palette(ink);
            int key=Mathf.RoundToInt(Mathf.Clamp01(h)*7f);
            float nx=Mathf.Abs(n.x),ny=Mathf.Abs(n.y),nz=Mathf.Abs(n.z);
            Vector3 u=nx>nz?Z:X,v=ny>Mathf.Max(nx,nz)?(nx>nz?X:Z):Y;
            Vector2 p=Project(a,u,v),q=Project(b,u,v),r=Project(c,u,v);
            Vector2 lo=new Vector2(Mathf.Min(p.x,Mathf.Min(q.x,r.x)),Mathf.Min(p.y,Mathf.Min(q.y,r.y)));
            Vector2 hi=new Vector2(Mathf.Max(p.x,Mathf.Max(q.x,r.x)),Mathf.Max(p.y,Mathf.Max(q.y,r.y)));
            Vector2 center=(lo+hi)*.5f;
            float scale=.91f/Mathf.Max(1.15f,Mathf.Max(hi.x-lo.x,hi.y-lo.y));
            Vector2 margin=(hi-lo)*(.5f*scale);
            Vector2 baseUV=new Vector2(key+.5f,ink+.5f)+new Vector2(
                Mathf.Clamp(center.x*scale-Mathf.RoundToInt(center.x*scale),margin.x-.47f,.47f-margin.x),
                Mathf.Clamp(center.y*scale-Mathf.RoundToInt(center.y*scale),margin.y-.47f,.47f-margin.y));
            points.Add(a);points.Add(b);points.Add(c);
            texels.Add((baseUV+(p-center)*scale)/16f);
            texels.Add((baseUV+(q-center)*scale)/16f);
            texels.Add((baseUV+(r-center)*scale)/16f);
        }
        Vector2 Project(Vector3 p,Vector3 u,Vector3 v)
        {
            return new Vector2(Vector3.Dot(p,u)+design*.137f+meshesSeed*.37f,
                               Vector3.Dot(p,v)+design*.316f+meshesSeed*.61f);
        }
        int meshesSeed;

        // An uneven three-ring volume for muscle, knuckles, bone sockets and
        // folds of skin. End points are biased in opposite directions.
        static Vector3 Lobe(Vector3 p,Vector3 r,int i,int j)
        {
            float theta=(i%8)*Tau/8f+.14f*j;
            float size=(j==0?1f:.72f)*(.971f+.08f*Mathf.Sin(theta*3f+1.7f*j+p.y*4f));
            return p+V((Mathf.Cos(theta)*size+.05f*j)*r.x,(.69f*j+.048f*Mathf.Cos(theta*2f))*r.y,
                       Mathf.Sin(theta)*size*r.z);
        }
        void Knot(int ink,Vector3 center,Vector3 radius)
        {
            Vector3 cap=center+V(.083f*radius.x,radius.y,0),foot=2f*center-cap;
            Vector3 a=Lobe(center,radius,0,-1),b=Lobe(center,radius,0,0),c=Lobe(center,radius,0,1);
            for(int i=1;i<=8;i++){
                Vector3 x=Lobe(center,radius,i,-1),y=Lobe(center,radius,i,0),z=Lobe(center,radius,i,1);
                Vector3 n=b+y-center*2f;
                Face(ink,foot,x,a,-Y);Quad(ink,a,x,y,b,n);Quad(ink,b,y,z,c,n);Face(ink,cap,c,z,Y);
                a=x;b=y;c=z;
            }
        }
        void Sinew(int ink,Vector3 start,Vector3 mid,Vector3 end,float r)
        {
            Vector3 d=(end-start).normalized;
            Vector3 u=Vector3.Cross(d,Mathf.Abs(d.y)>.9f?X:Y).normalized*r;
            Vector3 v=Vector3.Cross(d,u)*.78f,prev=u;
            for(int i=1;i<=6;i++){
                float a=i*Tau/6f;
                Vector3 q=u*Mathf.Cos(a)+v*Mathf.Sin(a),n=q+prev;
                Quad(ink,start+prev,start+q,mid+q*.76f,mid+prev*.76f,n);
                Quad(ink,mid+prev*.76f,mid+q*.76f,end+q*.14f,end+prev*.14f,n);
                prev=q;
            }
        }
        // Double-sided cloth with three unequal tails and a folded hem.
        void Rag(int ink,Vector3 top,Vector3 bottom,float width)
        {
            Vector3 a=top-X*(width*.50f),b=Vector3.Lerp(top,bottom,.69f)-X*(width*.35f);
            for(int i=0;i<3;i++){
                Vector3 c=top+X*((i-.5f)*width/3f)+Z*((i==0?.12f:0)*width);
                Vector3 d=Vector3.Lerp(top,bottom,i==0?.61f:.73f)+X*((i-.5f)*width*.277f)+Z*((i==1?-.17f:.1f)*width);
                Vector3 tip=Vector3.Lerp(top,bottom,i==0?.93f:i==1?.81f:1f)+V(.30f*(i-1),0,.06f*(i-1))*width;
                int tail=i==1?Blood:ink;
                Quad(ink,a,c,d,b,Z);Quad(ink,a,c,d,b,-Z);
                Face(tail,b,d,tip,Z);Face(tail,b,d,tip,-Z);a=c;b=d;
            }
        }
        void Quad(int ink,Vector3 a,Vector3 b,Vector3 c,Vector3 d,Vector3 outwards)
        {
            Face(ink,a,b,c,outwards); Face(ink,a,c,d,outwards);
        }
        // A beveled elliptical section. Adjacent sections can share boundaries.
        void Turn(int ink,Vector3 p,float low,float high,float r,float s,float aspect,int sides,bool caps)
        {
            Vector3 a=p+Y*low, b=p+Y*high;
            Vector3 prev=V(0,0,aspect);
            for(int k=1;k<=sides;k++)
            {
                float t=k*Tau/sides;
                Vector3 u=V(Mathf.Sin(t),0,Mathf.Cos(t)*aspect);
                Quad(ink,a+r*prev,a+r*u,b+s*u,b+s*prev,u+prev);
                if(caps){Face(ink,a,a+r*u,a+r*prev,-Y);Face(ink,b,b+s*prev,b+s*u,Y);}
                prev=u;
            }
        }
        void Band(int ink,Vector3 p,float lo,float hi,float r,float s,float aspect)
        { Turn(ink,p,lo,hi,r,s,aspect,12,true); }

        // Tapered hexagonal casting with a sharpened point or a flat end.
        void Cast(int ink,Vector3 a,Vector3 b,float r,float s)
        {
            Vector3 axis=(b-a).normalized;
            Vector3 u=Vector3.Cross(axis,Mathf.Abs(axis.y)>.92f?X:Y).normalized;
            Vector3 v=Vector3.Cross(axis,u), prev=u;
            for(int k=1;k<=6;k++)
            {
                float t=k*Tau/6f;
                Vector3 next=Mathf.Cos(t)*u+Mathf.Sin(t)*v;
                Quad(ink,a+prev*r,a+next*r,b+next*s,b+prev*s,next+prev);
                if(r>0)Face(ink,a,a+prev*r,a+next*r,-axis);
                if(s>0)Face(ink,b,b+next*s,b+prev*s,axis);
                prev=next;
            }
        }
        void Wire(int ink,Vector3 a,Vector3 b,float r){Cast(ink,a,b,r,r);}

        // Convex kite with four ridges, used for plates, cut gems and fins.
        void Leaf(int ink,Vector3 a,Vector3 b,Vector3 halfWidth,Vector3 relief,float at)
        {
            Vector3 m=Vector3.Lerp(a,b,at), l=m-halfWidth,r=m+halfWidth, top=m+relief, back=m-relief;
            Face(ink,a,l,top,relief); Face(ink,l,b,top,relief);
            Face(ink,b,r,top,relief); Face(ink,r,a,top,relief);
            Face(ink,a,l,back,-relief); Face(ink,l,b,back,-relief);
            Face(ink,b,r,back,-relief); Face(ink,r,a,back,-relief);
        }
        void Prism(int ink,Vector3 a,Vector3 b,float width,float depth)
        {
            Vector3 w=Vector3.Cross(b-a,Z).normalized;
            if(w.sqrMagnitude<.5f)w=X;
            Leaf(ink,a,b,w*width,Vector3.Cross(w,b-a).normalized*depth,.39f);
        }
        void Jewel(int ink,Vector3 p,float r)
        { Leaf(ink,p-Y*r,p+Y*r,X*(.73f*r),Z*(.72f*r),.5f); }
        void Arc(int ink,Vector3 p,Vector3 right,Vector3 up,float from,float span,float radius,float thick)
        {
            // Square, bevel-lit section. The gaps in the arcs are intentional.
            int seg=Mathf.CeilToInt(32f*Mathf.Abs(span)/360f);
            Vector3 normal=Vector3.Cross(right,up).normalized;
            Vector3 prior=O;
            for(int i=0;i<=seg;i++)
            {
                float a=(from+span*i/seg)*Mathf.Deg2Rad;
                Vector3 radial=right*Mathf.Cos(a)+up*Mathf.Sin(a);
                if(i!=0)
                {
                    Vector3 a0=p+prior*(radius-thick), a1=p+prior*(radius+thick);
                    Vector3 b0=p+radial*(radius-thick),b1=p+radial*(radius+thick), n=normal*(thick*.86f);
                    Quad(ink,a0+n,a1+n,b1+n,b0+n,normal);
                    Quad(ink,a0-n,a1-n,b1-n,b0-n,-normal);
                    Quad(ink,a1-n,a1+n,b1+n,b1-n,prior+radial);
                    Quad(ink,a0-n,a0+n,b0+n,b0-n,-prior-radial);
                    if(i==1)Quad(ink,a0-n,a1-n,a1+n,a0+n,prior-radial);
                    if(i==seg)Quad(ink,b0-n,b1-n,b1+n,b0+n,radial-prior);
                }
                prior=radial;
            }
        }
        void Ring(int ink,Vector3 p,float radius,float thick)
        { Arc(ink,p,X,Y,0,360,radius,thick); }

        void Lamp(Vector3 p,float r)
        {
            Band(Trim,p,-r,-.66f*r,.18f*r,.60f*r,1);
            Band(Light,p,-.66f*r,.48f*r,.49f*r,.53f*r,1);
            Band(Steel,p,.48f*r,.9f*r,.69f*r,.16f*r,1);
            for(int i=0;i<4;i++)
            {
                float a=(i+.5f)*Tau/4;
                Vector3 q=p+V(Mathf.Cos(a),0,Mathf.Sin(a))*(.51f*r);
                Wire(Trim,q-.64f*r*Y,q+.49f*r*Y,r*.075f);
            }
            Jewel(Hot,p+.52f*r*Z,.32f*r);
        }
        void Bell(Vector3 p,float r,bool lit)
        {
            Band(Trim,p,-r,-.74f*r,r,.82f*r,.94f);
            Band(lit?Light:Dark,p,-.75f*r,-.63f*r,.82f*r,.76f*r,.94f);
            Band(Shell,p,-.64f*r,.47f*r,.78f*r,.60f*r,.94f);
            Band(Steel,p,.46f*r,.82f*r,.62f*r,.34f*r,.94f);
            Band(Rim,p,.81f*r,.92f*r,.35f*r,.33f*r,1);
            Jewel(Trim,p-r*Y,.29f*r);
            for(int i=0;i<6;i++)
            {
                float a=Tau*i/6;
                Vector3 d=V(Mathf.Sin(a),0,Mathf.Cos(a));
                Prism(Trim,p+r*(.79f*d-.67f*Y),p+r*(.6f*d+.5f*Y),r*.082f,r*.07f);
            }
        }
        void Stack(Vector3 p,float size,float height)
        {
            float t=size;
            Band(Shell,p,0,height,.97f*t,.68f*t,1);
            Band(Steel,p,height*.44f,height*.50f,.94f*t,.88f*t,1);
            Band(Trim,p,height-.24f*t,height+.15f*t,.75f*t,.92f*t,1);
            Band(Dark,p,height+.16f*t,height+.20f*t,.80f*t,.80f*t,1);
            Band(Light,p,height+.21f*t,height+.22f*t,.59f*t,.59f*t,1);
            for(int i=0;i<4;i++)
            {
                float angle=i*Tau/4;
                Vector3 d=V(Mathf.Sin(angle),0,Mathf.Cos(angle));
                Cast(Trim,p+d*t*.96f,p+Y*height+d*t*.67f,.092f*t,.052f*t);
            }
        }
        void Branch(Vector3 p,int side,float size,bool twig)
        {
            Vector3 f=X*(side*size), y=Y*size, z=Z*size;
            Vector3 a=p+.47f*f+.58f*y-.2f*z, b=a+.7f*f+.20f*y, c=b+.2f*f+.73f*y-.18f*z;
            Cast(Steel,p,a,size*.19f,size*.15f);
            Cast(Rim,a,b,size*.155f,size*.101f);
            Cast(Rim,b,c,.108f*size,.02f*size);
            Cast(Trim,a,a+y*.79f-f*.11f+z*.10f,.107f*size,.021f*size);
            Vector3 fork=b+.59f*f+.38f*y;
            Cast(Trim,b,fork,.104f*size,.025f*size);
            if(twig){
                Cast(Rim,a+.42f*y,a+.26f*f+.87f*y-.25f*z,.069f*size,.012f*size);
                Cast(Rim,b+(c-b)*.6f,c+.32f*f-.19f*y,.061f*size,0);
                Cast(Steel,b,b+.22f*f-.31f*y+z*.23f,.084f*size,0);
            }
            Jewel(Light,c,.14f*size); Jewel(Light,fork,.12f*size);
        }
        void Tower(Vector3 p,float size,float height,bool spire)
        {
            Turn(Steel,p,0,height,.88f*size,.69f*size,.85f,8,true);
            Turn(Trim,p,height*.63f,height*.69f,.89f*size,.88f*size,.9f,8,true);
            Turn(Rim,p,height*.88f,height,.72f*size,.97f*size,.9f,8,true);
            Prism(Light,p+Z*size*.76f+Y*height*.17f,p+Z*size*.61f+Y*height*.58f,
                  size*.16f,.08f*size);
            if(spire){
                Cast(Shell,p+Y*height,p+Y*(height+size*2.3f),size*.86f,.035f*size);
                Jewel(Light,p+Y*(height+size*2.25f),.24f*size);
            }else for(int i=0;i<4;i++){
                float a=i*Tau/4;
                Vector3 g=p+V(Mathf.Sin(a)*size*.71f,height,Mathf.Cos(a)*size*.66f);
                Cast(Rim,g,g+Y*.45f*size,size*.28f,size*.27f);
            }
        }
        void Rosette(Vector3 p,float radius,int count)
        {
            for(int i=0;i<count;i++)
            {
                float a=i*Tau/count;
                Vector3 v=X*Mathf.Cos(a)+Y*Mathf.Sin(a);
                Leaf(i%2==0?Cloth:Light,p,p+v*radius+Z*(.13f*radius),
                     Vector3.Cross(v,Z)*(.255f*radius),Z*(.19f*radius),.63f);
            }
            Jewel(Hot,p+Z*(.23f*radius),radius*.36f);
        }

        void Visor()
        {
            // Visor sits proud of the old face. The lower edge is articulated
            // into separate cheek guards so the narrow jaws keep a dark recess.
            bool heavy=design==1 || design==2 || design==4 || design==7 || design==12;
            int shell=design==11 || design==15 ? Rim:design==8 || design==24?Cloth:Shell;
            float width=heavy?1.25f:1.06f;
            Band(shell,O,-.84f,-.28f,.54f,width,1.07f);
            Band(Dark,O,-.30f,.29f,width*1.04f,width,.99f);
            Band(shell,O,.25f,.84f,width*1.06f,width*.86f,1.03f);
            Band(Steel,O,.83f,1.18f,width*.86f,.43f,1.03f);
            Band(Trim,O,.22f,.32f,width*1.07f,width*1.08f,1.04f);
            Band(Rim,O,.77f,.84f,width*.91f,width*.91f,1.02f);
            for(int side=-1;side<=1;side+=2)
            {
                float s=width*side;
                Prism(Steel,V(.36f*s,-1.06f,.74f),V(.92f*s,.43f,.51f),.32f,.34f);
                Prism(Trim,V(.4f*s,-.9f,.93f),V(.92f*s,.31f,.75f),.078f,.16f);
                if(design!=10 && design!=12 && design!=14 && design!=1){
                    Prism(Light,V(.08f*s,-.125f,width*1.105f),V(.9f*s,.153f,.75f*width),.128f,.13f);
                    Jewel(Hot,V(.32f*s,-.017f,width*1.108f),.088f);
                }
                if(!heavy)Prism(Trim,V(.04f*s,.12f,1.36f),V(1.32f*s,.66f,.06f),.13f,.19f);
            }
            Prism(heavy?Steel:Rim,V(0,-1.06f,.88f),V(0,.6f,width*1.18f),heavy?.31f:.145f,.21f);
            Jewel(Light,V(0,.60f,width*1.1f),.20f);
        }

        void Hound()
        {
            // The animal's long axis runs from Head to HeadNub, unlike the
            // upright masks. Keep the underside open for the jaw animation.
            Cast(Shell,-Z*1.95f+Y*.19f,Z*.51f+Y*.14f,1.05f,.82f);
            Cast(Steel,Z*.49f+Y*.14f,Z*1.81f,.84f,.58f);
            Cast(Dark,Z*1.77f,Z*1.97f,.62f,.47f);
            for(int s=-1;s<=1;s+=2){
                Prism(Rim,V(s*.19f,.62f,1.89f),V(s*.86f,.86f,-1.32f),.24f,.25f);
                Prism(Light,V(s*.63f,.43f,.87f),V(s*1.1f,.48f,-.41f),.15f,.15f);
                Cast(Steel,V(s*.79f,.39f,-1.12f),V(s*1.42f,1.48f,-1.7f),.38f,0);
                for(int k=0;k<5;k++){
                    Vector3 p=V(s*(.82f-.065f*k),-.17f,-.19f+k*.45f);
                    Cast(k%2==0?Rim:Trim,p,p+V(.10f*s,k==3?-.96f:-.56f,.24f),.17f,0);
                }
                if(design==15 || design==28)for(int k=0;k<5;k++){
                    Vector3 a=V(.51f*s,.56f,-1.6f+k*.42f);
                    Cast(k%2==0?Rim:Steel,a,a+V(s*(1.6f-.22f*k),1.46f-k*.21f,-.9f),.34f,.016f);
                }
            }
            Prism(Trim,V(0,.61f,1.86f),V(0,1.24f,-1.70f),.30f,.19f);
            Jewel(Light,V(0,1.07f,-.11f),.25f);
        }
        void Helm()
        {
            if(rig==7)Hound();else Visor();
            switch(design)
            {
                case 0: // Coral antlers with pearl ends
                case 22:
                case 23:
                    for(int s=-1;s<=1;s+=2)Branch(V(.66f*s,.46f,-.25f),s,1.12f,true);
                    Prism(Rim,V(0,.28f,1.11f),V(0,2.17f,.18f),.26f,.24f);
                    break;
                case 1: // Deep diver's grilled port
                    Cast(Trim,Z*1.05f,Z*1.59f,1.05f,.92f);
                    Cast(Dark,Z*1.60f,Z*1.66f,.84f,.84f);
                    Cast(Light,Z*1.67f,Z*1.70f,.74f,.74f);
                    Ring(Rim,Z*1.68f,.78f,.092f);
                    for(int j=-1;j<=1;j++){
                        float x=.38f*j,upper=j==0?.76f:.65f;
                        Wire(Steel,V(x,upper,1.76f),V(x,-upper,1.76f),.065f);
                    }
                    for(int s=-1;s<=1;s+=2)Cast(Trim,X*s,X*s*1.58f,.53f,.39f);
                    break;
                case 2:
                case 12:
                    for(int k=-2;k<=2;k++){
                        float h=(design==12?1.82f:1.18f)-.24f*Mathf.Abs(k);
                        Tower(V(k*.49f,.51f,.23f-.16f*Mathf.Abs(k)),.30f,h,design==12);
                    }
                    if(design==12){
                        Cast(Dark,Z*1.37f,Z*1.61f,.92f,.85f);
                        Ring(Trim,Z*1.61f,.88f,.05f);
                        Prism(Hot,V(0,-.46f,1.65f),V(0,.41f,1.65f),.075f,.05f);
                    }
                    break;
                case 3:
                case 11:
                    for(int s=-1;s<=1;s+=2)
                        for(int j=0;j<5;j++){
                            Vector3 a=V(.7f*s,.55f-j*.18f,-.12f);
                            Vector3 b=design==3?V((2.5f+.29f*j)*s,1.74f-.57f*j,-1.2f):
                                V(s*(.44f+.42f*j),3.18f-.53f*j,-2.19f);
                            Prism(j%2==0?Rim:Light,a,b,.29f,.28f);
                            Cast(Trim,a,b,.09f,0);
                        }
                    break;
                case 4:
                case 27:
                    Bell(Y*1.55f,1.46f,true);
                    Ring(Trim,Y*3.12f,.37f,.08f);
                    break;
                case 5:
                case 26:
                    for(int s=-1;s<=1;s+=2){
                        Vector3 a=V(s*1.16f,1.31f,.43f);
                        Cast(Steel,V(.70f*s,.33f,.32f),a,.36f,.22f);
                        Cast(Light,a,V(s*.81f,2.61f,-.27f),.19f,0);
                        Wire(Trim,V(.0f,-.57f,1.43f),V(s*.56f,.48f,1.38f),.098f);
                        Wire(Light,V(s*.56f,.48f,1.38f),V(0,1.45f,1.11f),.084f);
                    }
                    Wire(Hot,V(0,-.41f,1.54f),V(0,1.81f,1.11f),.06f);
                    break;
                case 6:
                case 25:
                    Turn(Steel,O,.51f,1.17f,.91f,1.95f,.51f,8,true);
                    Turn(Trim,O,1.17f,1.31f,1.97f,1.98f,.52f,8,true);
                    for(int s=-1;s<=1;s+=2)
                        Cast(Trim,V(.84f*s,.29f,.11f),V(2.46f*s,1.48f,.25f),.35f,.01f);
                    break;
                case 7:
                    Band(Shell,O,.48f,1.37f,.95f,1.71f,1);
                    Band(Trim,O,1.31f,1.56f,1.81f,1.81f,1);
                    Band(Light,O,1.57f,1.59f,1.60f,1.59f,1);
                    for(int i=0;i<8;i++){
                        float z=i*Tau/8f;
                        Vector3 d=V(Mathf.Cos(z),0,Mathf.Sin(z));
                        Cast(Steel,d*1.6f+Y*1.38f,d*2.11f+Y*(i%2==0?2.51f:1.98f),.28f,.03f);
                    }
                    break;
                case 8:
                case 16:
                case 21:
                    for(int s=-1;s<=1;s+=2){
                        Rosette(V(.9f*s,.67f,.70f),.78f,9);
                        for(int j=0;j<4;j++){
                            Vector3 p=V(s*(1+.17f*j),.35f,.35f-.30f*j);
                            Prism(j%2==0?Cloth:Steel,p,p+V(.49f*s,-1.88f-j*.48f,-.76f),.24f,.075f);
                        }
                    }
                    Rosette(V(0,1.08f,.53f),.63f,8);
                    break;
                case 9:
                case 15:
                case 18:
                case 28:
                    for(int s=-1;s<=1;s+=2){
                        Vector3 a=V(1.51f*s,.81f,-1.24f);
                        Cast(Trim,V(.42f*s,.39f,-.46f),a,.35f,.23f);
                        Cast(design==15?Rim:Steel,a,V(1.83f*s,1.39f,.22f),.24f,.02f);
                    }
                    break;
                case 10:
                    Band(Cloth,O,-.24f,.34f,1.27f,1.22f,1.14f);
                    Band(Trim,O,-.3f,-.21f,1.26f,1.26f,1.16f);
                    for(int k=-3;k<=3;k++){
                        if(k==1)continue;
                        Prism(k%2==0?Trim:Steel,V(.33f*k,.59f,.30f),
                            V(.51f*k,k==0?2.50f:1.75f+.23f*(k%2),-.17f),.27f,.30f);
                    }
                    break;
                case 13:
                case 17:
                    for(int s=-1;s<=1;s+=2)
                        for(int j=0;j<3;j++)
                            Prism(j==1?Trim:Rim,V(.73f*s,.36f-j*.22f,0),
                                  V((2.05f-.26f*j)*s,1.63f-j*.62f,-.80f),.24f,.17f);
                    Ring(Trim,V(0,1.17f,.52f),.58f,.075f);
                    Jewel(Hot,V(0,1.17f,.52f),.36f);
                    break;
                case 14:
                    Cast(Dark,V(0,.14f,1.03f),V(0,.14f,1.53f),1.12f,1.12f);
                    Ring(Hot,V(0,.14f,1.56f),1.12f,.065f);
                    Ring(Trim,V(0,.14f,1.55f),.76f,.038f);
                    Jewel(Hot,V(0,.14f,1.63f),.21f);
                    break;
                default:
                    for(int s=-1;s<=1;s+=2){
                        Cast(Rim,V(.63f*s,.29f,.17f),V(1.26f*s,2.22f,-.46f),.37f,0);
                        Ring(Trim,V(1.24f*s,.1f,.56f),.47f,.09f);
                    }
                    break;
            }
        }

        void Pauldron(int side)
        {
            // The upper arm points along the length of the overlapping scales.
            bool massive=design==2 || design==7 || design==12 || design==20 || design==25;
            float r=massive?1.44f:1.18f;
            for(int k=0;k<3;k++){
                float y=.74f*k-.77f,w=r-.135f*k;
                Band(k==1?Steel:Shell,O,y,y+.88f,w*.72f,w,1.03f);
                Band(k==1?Trim:Rim,O,y+.75f,y+.90f,w*1.02f,w*1.02f,1.03f);
                for(int j=0;j<5;j++){
                    float a=(j+.5f*k)*Tau/5;
                    Jewel(k==1?Light:Trim,V(w*Mathf.Sin(a),y+.53f,w*Mathf.Cos(a)),.104f);
                }
            }
            for(int i=-1;i<=1;i++){
                Vector3 a=V(side*.44f,-.49f,.56f*i);
                Vector3 b=a+V(side*(1.08f-.15f*Mathf.Abs(i)),massive?-1.47f:-1.08f,.31f*i);
                if(design==4 || design==1 || design==21 || design==27)
                    Cast(Trim,a,b*.88f,.39f,.11f);
                else if(design==8 || design==16 || design==26)
                    Rosette(V(.72f*side,.3f*i,.81f),.58f,7);
                else
                    Cast(i==0?Trim:Steel,a,b,.39f,0);
            }
        }

        void Mantle()
        {
            bool heavy=design==2 || design==7 || design==12;
            int field=design==8 || design==13 || design==26 ? Cloth:Shell;
            // Tapered breastplate, raised keel, layered side panels and edging.
            Band(field,O,-1.2f,-.82f,.69f,.88f,.94f);
            Band(Trim,O,-.85f,-.75f,.92f,.93f,.94f);
            Band(Shell,O,-.76f,.33f,.88f,1.08f,.96f);
            Band(Steel,O,.30f,.57f,1.10f,.88f,.97f);
            Band(Trim,O,.53f,.62f,.95f,.88f,.97f);
            for(int s=-1;s<=1;s+=2){
                for(int i=0;i<3;i++){
                    float y=.44f-i*.29f;
                    Prism(i==1?Steel:field,V(.035f*s,y-.56f,1.09f-.06f*i),
                          V(1.10f*s,y+.16f,.28f),.19f,.22f);
                    Wire(i==1?Trim:Rim,V(0,y-.59f,1.19f-.06f*i),V(s*1.03f,y+.06f,.53f),.045f);
                }
                for(int k=0;k<3;k++){
                    Vector3 basePoint=V(s*(.45f+.24f*k),-.55f,.64f-.39f*k);
                    Prism(k==1?Trim:field,basePoint,basePoint+V(.25f*s,-.97f-.25f*k,-.32f),
                          .27f,.13f);
                }
            }
            Prism(Trim,V(0,-1.11f,.9f),V(0,.68f,1.05f),.26f,.29f);
            Jewel(Dark,V(0,.12f,1.25f),.35f);
            Jewel(Light,V(0,.12f,1.39f),.22f);
            if(heavy)for(int k=-2;k<=2;k++)
                Prism(k%2==0?Steel:Shell,V(k*.31f,-.69f,.91f),
                      V(k*.50f,-2.24f+.28f*Mathf.Abs(k),.52f),.28f,.14f);
            // Silhouette extends above the shoulders, leaving hands, ground
            // markers and breakable parts clear from the raised chase camera.
            for(int s=-1;s<=1;s+=2){
                Vector3 root=V(.61f*s,.26f,-.75f);
                switch(design){
                    case 0:
                    case 22:
                    case 23:
                        Branch(root,s,design==22?.90f:1.04f,true);
                        Wire(Trim,root,V(1.66f*s,1.23f,-1.10f),.07f);
                        break;
                    case 1:
                    case 4:
                    case 27:
                        Cast(Steel,root,V(s*1.60f,1.03f,-.78f),.19f,.12f);
                        Bell(V(s*1.57f,.66f,-.8f),design==4?.76f:.48f,true);
                        break;
                    case 2:
                    case 12:
                        for(int k=0;k<2;k++){
                            float h=(design==2?1.88f:2.36f)-k*.66f;
                            Tower(V(s*(1.00f+.64f*k),-.11f,-.79f),.42f,h,design==12);
                        }
                        if(design==12){
                            Prism(Steel,V(s*.61f,-.20f,-1.0f),V(s*.55f,2.8f,-1.16f),.47f,.18f);
                            Wire(Trim,V(0,3.37f,-1.20f),V(s*1.15f,2.12f,-1.20f),.095f);
                        }
                        break;
                    case 3:
                    case 11:
                        for(int i=0;i<6;i++){
                            Vector3 tip=design==3 ? V(s*(3.05f-.23f*i),1.53f-.58f*i,-1.05f-.09f*i)
                                                  : V(s*(1.25f+.29f*i),2.31f-.49f*i,-2.2f+.14f*i);
                            Prism(i%2==0?Steel:Cloth,root-.18f*i*Y,tip,.41f,.145f);
                            Prism(i%2==0?Light:Rim,root-.18f*i*Y+Z*.14f,tip,.095f,.06f);
                        }
                        break;
                    case 5:
                    case 29:
                        for(int k=0;k<3;k++){
                            float x=s*(1f+.4f*k);
                            Vector3 top=V(x,2.33f-k*.48f,-1.09f);
                            Vector3 foot=V(x*.74f,-.54f,-.88f);
                            Prism(Steel,foot,top,.26f,.15f);
                            Wire(Light,foot+Z*.18f,top+Z*.05f,.04f);
                            Jewel(Hot,top,.15f);
                        }
                        break;
                    case 6:
                    case 20:
                    case 25:
                        for(int j=0;j<3;j++){
                            Vector3 p=V(s*(.74f+.40f*j),-.14f,-.8f);
                            Stack(p,.30f,1.56f-.25f*j);
                            Turn(Trim,p,1.40f-.25f*j,1.73f-.25f*j,.19f,.37f,1,6,true);
                        }
                        break;
                    case 7:
                    case 16:
                        Band(Trim,root,.1f,1.27f,.52f,.72f,1);
                        Band(Shell,root,.23f,1.15f,.57f,.75f,1);
                        Band(Light,root,1.28f,1.30f,.66f,.66f,1);
                        for(int f=0;f<6;f++){
                            Vector3 d=V(Mathf.Sin(Tau*f/6),0,Mathf.Cos(Tau*f/6));
                            Cast(Steel,root+d*.55f,root+Y*1.43f+d*.81f,.13f,.04f);
                        }
                        break;
                    case 8:
                    case 21:
                    case 26:
                        for(int i=0;i<5;i++){
                            Vector3 a=V(s*(.27f+.19f*i),.72f,-.59f);
                            Vector3 b=V((.3f+.37f*i)*s,-2.99f+.43f*i,-1.54f);
                            Prism(i%2==0?Cloth:Shell,a,b,.37f,.11f);
                            Wire(Trim,a+Z*.11f,b+Z*.05f,.033f);
                            Jewel(Light,b,.11f);
                        }
                        Rosette(V(1.01f*s,.49f,-.56f),.76f,9);
                        break;
                    case 9:
                        for(int i=0;i<3;i++)
                            Stack(V(s*(.56f+i*.33f),-.38f,-.84f-.22f*i),.35f,1.91f-.42f*i);
                        break;
                    case 10:
                    case 19:
                    case 24:
                        for(int i=0;i<4;i++){
                            Vector3 p=V(s*(.58f+i*.31f),.76f-.37f*i,-.96f);
                            Arc(i%2==0?Trim:Steel,p,X,Y,-85,293,.68f-.09f*i,.084f);
                            Jewel(Light,p,.16f);
                        }
                        break;
                    case 15:
                    case 18:
                    case 28:
                        for(int k=0;k<7;k++){
                            Vector3 p=V(.42f*s,.36f-k*.08f,-.45f);
                            Vector3 b=V(s*(.53f+.27f*k),1.69f-.26f*k,-1.31f);
                            Cast(k%2==0?Rim:Steel,p,b,.29f,.025f);
                            Jewel(Light,b,.118f);
                        }
                        break;
                    default:
                        for(int i=0;i<5;i++){
                            Vector3 a=V(.77f*s,.17f-i*.15f,-.67f);
                            Vector3 b=V(s*(2.02f-.21f*i),1.38f-.49f*i,-1.16f);
                            Prism(i%2==0?Rim:Steel,a,b,.23f,.19f);
                            Jewel(Trim,b,.12f);
                        }
                        break;
                }
            }
        }

        // Moving ornaments are batched separately from the breastplate. All
        // offsets are relative to the bone, never independent world objects.
        static Vector3 Ray(float a){return V(Mathf.Cos(a),Mathf.Sin(a),0);}
        void Relic()
        {
            switch(design){
                case 0: case 22: case 23:
                    for(int s=-1;s<=1;s+=2){
                        Vector3 p=V(1.82f*s,1.01f,0);
                        Wire(Trim,p,p-Y*.56f,.032f);
                        Lamp(p-Y*.90f,.37f);
                    }
                    break;
                case 1: case 4: case 27:
                    for(int j=0;j<3;j++)
                        Arc(j==1?Light:Trim,Y*(1.05f+j*.37f),X,V(0,.29f,.96f),
                            j*53,300,2.27f-j*.34f,.047f);
                    break;
                case 2: case 12: case 20: case 25:
                    for(int s=-1;s<=1;s+=2){
                        Vector3 top=V(s*1.56f,1.15f,0);
                        for(int k=0;k<5;k++){
                            if(k%2==0) Ring(Trim,top-Y*k*.28f,.19f,.046f);
                            else Arc(Steel,top-Y*k*.28f,Z,Y,0,360,.19f,.046f);
                        }
                        Prism(Light,top-1.19f*Y,top-1.97f*Y,.14f,.14f);
                    }
                    break;
                case 3: case 11: case 15: case 18: case 28:
                    for(int s=-1;s<=1;s+=2)
                        for(int k=0;k<4;k++){
                            Vector3 p=V(s*(1.1f+.37f*k),.79f-.28f*k,-.17f*k);
                            Prism(k%2==0?Light:Rim,p,p+V(s*.38f,-.73f,-.42f),.117f,.085f);
                        }
                    break;
                case 5: case 29:
                    for(int s=-1;s<=1;s+=2){
                        Wire(Light,V(0,2.76f,0),V(1.53f*s,1.29f,0),.06f);
                        Wire(Trim,V(1.53f*s,1.29f,0),V(0,-.28f,0),.084f);
                        Jewel(Hot,V(s*1.53f,1.29f,0),.21f);
                    }
                    break;
                case 6: case 7: case 9: case 16: case 21:
                    int sparks=design==6?9:13;
                    for(int k=0;k<sparks;k++){
                        float a=(.04f+.92f*k/(sparks-1))*Mathf.PI;
                        Vector3 d=Ray(a);
                        Vector3 p=d*(k%2==0?2.16f:1.88f)+.5f*Y;
                        Prism(Light,p-.33f*d,p+.31f*d,.145f,.15f);
                        Jewel(Hot,p+.12f*Z,.092f);
                    }
                    break;
                case 8: case 26:
                    for(int s=-1;s<=1;s+=2){
                        for(int k=0;k<3;k++){
                            Vector3 p=V(s*(.63f+k*.44f),.23f-k*.26f,-.31f*k);
                            Vector3 a=p+V(.37f*s,-1.15f,-.26f);
                            Vector3 b=a+V(-.2f*s,-1.7f+.32f*k,-.55f);
                            Prism(Cloth,p,a,.24f,.10f);
                            Prism(k==1?Light:Cloth,a,b,.19f,.09f);
                            Jewel(Hot,b,.10f);
                        }
                    }
                    break;
                case 10: case 19: case 24:
                    for(int i=0;i<5;i++){
                        Arc(Trim,O,X,Y,i*72,57,1.78f,.088f);
                        Vector3 d=Ray(i*Tau/5);
                        Prism(Rim,d*1.56f,d*2.29f,.137f,.11f);
                        Jewel(Light,d*1.85f+Z*.13f,.124f);
                    }
                    break;
                case 13:
                    for(int k=0;k<3;k++){
                        Vector3 d=Ray(Tau*k/3f),w=Vector3.Cross(Z,d);
                        Arc(k==0?Rim:Trim,O,d,w*.34f+Z*.94f,0,360,1.88f,.055f);
                        Jewel(Light,d*1.88f,.25f);
                        Jewel(Hot,-d*1.88f,.14f);
                    }
                    Ring(Light,O,1.54f,.051f);
                    break;
                case 14:
                    Ring(Trim,O,1.63f,.136f); Ring(Hot,O,1.79f,.042f);
                    for(int j=0;j<24;j++){
                        Vector3 d=Ray(j*Tau/24);
                        float h=j%2==0?2.67f:2.19f;
                        Prism(j%2==0?Trim:Light,d*1.54f,d*h,.16f,.09f);
                        if(j%2==0)Jewel(Hot,d*1.97f+Z*.09f,.089f);
                    }
                    break;
                case 17:
                    Ring(Trim,O,2.04f,.102f);
                    Ring(Light,O,1.78f,.041f);
                    for(int s=-1;s<=1;s+=2){
                        Vector3 a=V(1.16f*s,1.37f,0);
                        Wire(Rim,a,-a,.08f);
                        Wire(Trim,a,V(-1.16f*s,1.37f*s,0),.11f);
                        Jewel(Hot,a,.21f);
                        Jewel(Hot,-a,.21f);
                    }
                    break;
            }
        }

    }
}
