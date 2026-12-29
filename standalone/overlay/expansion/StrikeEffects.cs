using UnityEngine;
using Spell=Ire.StrikePlan.Spell;
using Motion=Ire.StrikePlan.Motion;
namespace Ire
{
    public sealed partial class BossArt
    {
        // These are mesh sockets, in the local units of each moving joint.
        // A claw draws its own wake, even if the hero moves after aim locks.
        enum Trace { Spray, Arc, Iron, Shroud, Flame, Thorn, Ember, Astral, Fang }
        struct Stroke {
            public readonly int left,right;
            public readonly Vector3 tip;
            public readonly Color tint;
            public readonly Trace form;
            public readonly int rays;
            public Stroke(int a,int b,Vector3 point,int rgb,Trace kind,int count){
                left=a;right=b;tip=point;tint=RGB(rgb);form=kind;rays=count;
            }
        }
        static readonly Stroke[] sockets={
            new Stroke(7,11,Z*.85f,0x56dec6,Trace.Spray,3),   // Neris, fingers
            new Stroke(7,13,Z*.62f,0xf3be58,Trace.Arc,2),     // Torv, bell hammer
            new Stroke(10,19,Z*.38f,0xa4c9d6,Trace.Iron,4),   // Breakwater, pincers
            new Stroke(3,8,X*.54f,0xa780ce,Trace.Shroud,2),   // Vey, wing spars
            new Stroke(13,5,-Y*.42f,0xbac873,Trace.Spray,5),  // Bell, tendrils
            new Stroke(7,14,Z*.39f,0xef4626,Trace.Flame,2),   // Serit
            new Stroke(7,13,-Y*.44f,0xffce61,Trace.Arc,4),     // Orren
            new Stroke(10,20,Z*.4f,0xff7e34,Trace.Ember,5),   // Crucible
            new Stroke(22,28,-Y*.22f,0xf73d43,Trace.Flame,4), // Bride, ends of the train
            new Stroke(4,5,Z*.31f,0xeeb174,Trace.Fang,3),      // Ashmouth, split jaw
            new Stroke(8,16,Y*1.03f,0xbc6f97,Trace.Shroud,4), // Ophir, raised blades
            new Stroke(6,9,Z*.24f,0x96dbff,Trace.Arc,3),      // Pale Comet
            new Stroke(3,5,-Y*.5f,0xe1b25a,Trace.Iron,3),    // Crown
            new Stroke(13,16,Z*.15f,0x988aff,Trace.Astral,3), // Astronomer
            new Stroke(7,10,Z*.31f,0xff933e,Trace.Flame,6),  // Unsetting Sun
            new Stroke(11,17,Z*.24f,0xb5d5cc,Trace.Fang,5),  // Salt Collector
            new Stroke(7,16,Y*.15f,0xff5e27,Trace.Ember,4),  // Mother of Coals
            new Stroke(9,12,Z*.16f,0xcd98ef,Trace.Astral,6),  // Keeper of Noon
            new Stroke(4,9,-Y*.33f,0x9cae56,Trace.Fang,2),   // Mirefang
            new Stroke(5,10,Z*.95f,0x9157b5,Trace.Shroud,2), // Escort
            new Stroke(5,10,Z*.58f,0x9ed0ff,Trace.Arc,2),    // Quarryman
            new Stroke(5,10,Y*.42f,0xffdc75,Trace.Spray,3),  // Candlekeeper
            new Stroke(5,10,Y*.32f,0xeb7129,Trace.Thorn,4),  // Thorn Reader
            new Stroke(4,9,-Y*.42f,0x95b551,Trace.Thorn,3),  // Briar
            new Stroke(5,10,Z*1.08f,0x9895ed,Trace.Shroud,3),// Sable Watch
            new Stroke(5,10,Z*.62f,0xe6a54e,Trace.Arc,5),    // Judge
            new Stroke(5,10,Y*.49f,0xdc3c41,Trace.Spray,4),  // Red Veil
            new Stroke(5,10,Y*.21f,0xff9734,Trace.Ember,3),  // Bell Thief
            new Stroke(4,9,-Y*.48f,0xa7cbd4,Trace.Fang,4),   // Morrow
            new Stroke(5,10,Z*1.24f,0xce586b,Trace.Thorn,5), // First Hunter
            new Stroke(19,21,-Y*.59f,0xb09aec,Trace.Astral,4)// Veil, floating seals
        };

        // The mesh, hit test, follow-through and trail all use the same pair
        // of sockets. Freeze the aim at the start of the attack, never the arm.
        Stroke EquippedStroke { get { return sockets[design==12&&queen?30:design]; } }
        int StrokeJoint(int side){
            var item=EquippedStroke;
            return side<0?item.left:item.right;
        }
        Vector3 LocalStrokeTip(int side){
            if(design==1&&side<0)return Z*.25f;
            if(design==5)return Z*(side<0?.21f:1.38f);
            Vector3 local=EquippedStroke.tip;
            if(side<0)local.x=-local.x;
            return local;
        }
        Vector3 StrokeBase(int side){
            return joints[StrokeJoint(side)].position;
        }
        Vector3 StrokeTip(int side){
            return joints[StrokeJoint(side)].TransformPoint(LocalStrokeTip(side));
        }

        // Fixed vertex budget, shared by both hands, casts and landing effects.
        // Vertices are in world space relative to the locked attack origin.
        const int trailFacets=400,history=18;
        Mesh sweepMesh;
        Material sweepMaterial;
        MeshRenderer sweepDraw;
        Transform sweepNode;
        Vector3[] flight;
        Color32[] inkFlight;
        Vector3 lookFX,acrossFX,upFX;
        int drawn,lastDrawn,trailCount;
        float previousTime;
        Vector3[] paths,hilts;
        float[] times;
        void OpenStrokes(){
            var go=new GameObject("Attack trails");
            go.layer=actor.gameObject.layer;
            parts.Add(go);
            sweepNode=go.transform;
            sweepNode.SetParent(actor.transform,false);
            Vector3 scale=actor.transform.lossyScale;
            sweepNode.localScale=V(1/Mathf.Max(.001f,Mathf.Abs(scale.x)),1/Mathf.Max(.001f,Mathf.Abs(scale.y)),1/Mathf.Max(.001f,Mathf.Abs(scale.z)));
            sweepMesh=new Mesh();
            meshes.Add(sweepMesh);
            sweepMesh.MarkDynamic();
            paths=new Vector3[history*2];hilts=new Vector3[history*2];times=new float[history];
            flight=new Vector3[trailFacets*4];inkFlight=new Color32[trailFacets*4];
            int[] order=new int[trailFacets*6];
            for(int i=0;i<trailFacets;i++){
                int n=i*4,m=i*6;
                order[m]=n;order[m+1]=n+1;order[m+2]=n+2;
                order[m+3]=n;order[m+4]=n+2;order[m+5]=n+3;
            }
            sweepMesh.vertices=flight;sweepMesh.colors32=inkFlight;sweepMesh.triangles=order;
            go.AddComponent<MeshFilter>().sharedMesh=sweepMesh;
            sweepMaterial=new Material(warningMat.shader);
            sweepMaterial.mainTexture=Texture2D.whiteTexture;
            if(particle)sweepMaterial.SetColor("_TintColor",Color.white);
            else sweepMaterial.color=Color.white;
            sweepDraw=go.AddComponent<MeshRenderer>();
            sweepDraw.sharedMaterial=sweepMaterial;
            sweepDraw.receiveShadows=false;
            sweepDraw.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            sweepDraw.enabled=false;
        }
        void CloseStrokes(){
            if(sweepMaterial!=null)Destroy(sweepMaterial);
            if(sweepDraw!=null)sweepDraw.enabled=false;
            sweepDraw=null;sweepMesh=null;sweepMaterial=null;sweepNode=null;
            flight=paths=hilts=null;times=null;inkFlight=null;trailCount=drawn=lastDrawn=0;
        }
        void StrokeStrip(Vector3 a,Vector3 b,Vector3 c,Vector3 d,Color u,Color v){
            if(drawn+4>flight.Length)return;
            int n=drawn;drawn+=4;
            flight[n]=a;flight[n+1]=b;flight[n+2]=c;flight[n+3]=d;
            inkFlight[n]=inkFlight[n+1]=u;inkFlight[n+2]=inkFlight[n+3]=v;
        }
        void RayFX(Vector3 a,Vector3 b,float wa,float wb,Color start,Color end){
            Vector3 n=Vector3.Cross(lookFX,b-a).normalized;
            StrokeStrip(a+n*wa,a-n*wa,b-n*wb,b+n*wb,start,end);
        }
        static Color Opacity(Color color,float amount){color.a=Mathf.Clamp01(amount);return color;}
        void GlintFX(Vector3 pos,float radius,Color color,float strength){
            Color hot=Opacity(Color.Lerp(color,Color.white,.8f),strength);
            Color fade=Opacity(color,0);
            Vector3 w=acrossFX*radius,h=upFX*radius;
            StrokeStrip(pos-h*.18f,pos+h*.18f,pos+w,pos+w,hot,fade);
            StrokeStrip(pos+h*.18f,pos-h*.18f,pos-w,pos-w,hot,fade);
            StrokeStrip(pos-w*.20f,pos+w*.20f,pos+h*.92f,pos+h*.92f,hot,fade);
            StrokeStrip(pos+w*.20f,pos-w*.20f,pos-h*.92f,pos-h*.92f,hot,fade);
        }
        void BladeFX(int side,Vector3 tip,Vector3 root,Color tint,float heat){
            int off=side*history;
            for(int j=trailCount-1;j>0;j--){
                paths[off+j]=paths[off+j-1];hilts[off+j]=hilts[off+j-1];
            }
            paths[off]=tip;hilts[off]=root;
            if(heat<=.005f)return;
            // Only the moving blade leaves a trail.
            // Like the original player's trail, draw the surface swept by
            // two moving endpoints. Never paint a slash across an empty lane.
            for(int j=1;j<trailCount;j++){
                float f=1-(timer-times[j])/(plan.melee?.143f:.19f);
                if(f<=0)break;
                int m=off+j;
                Vector3 p=paths[m-1],q=paths[m];
                if((p-q).sqrMagnitude<.00001f)continue;
                float k=f*f*heat;
                if(plan.melee){
                    float h=ContactFraction;
                    Vector3 a=Vector3.Lerp(p,hilts[m-1],h),b=Vector3.Lerp(q,hilts[m],h);
                    StrokeStrip(p,a,b,q,Opacity(tint,k*.38f),Opacity(tint,k*.24f));
                }
                RayFX(p,q,.095f*f,.079f*f,Opacity(tint,.68f*k),Opacity(tint,.45f*k));
                RayFX(p,q,.024f*f,.015f*f,Opacity(Color.white,.94f*k),Opacity(tint,k));
            }
        }
        void ContactFX(Vector3 point,Color tint,float dt,int direction){
            float t=Mathf.Clamp01(dt/.21f);
            float alpha=1-Ease(t);
            GlintFX(point,.63f*(1-t)+.08f,tint,alpha);
            int rays=design==12&&!queen?8:6;
            for(int i=0;i<rays;i++){
                float a=i*Tau/rays+direction*.61f;
                Vector3 spread=acrossFX*Mathf.Cos(a)+upFX*Mathf.Sin(a);
                float speed=.45f+.32f*Mathf.Sin(i*5.4f+design);
                Vector3 offset=plan.forward*t*.31f-Y*(.34f*t*t);
                Vector3 p=point+offset+spread*(speed*t);
                Vector3 q=p+spread*(.19f+speed*.23f)*(1-t);
                RayFX(p,q,.047f*(1-t),.004f,Opacity(Color.white,alpha),Opacity(tint,alpha*.68f));
            }
        }
        // A cast is released by the moving limb. Aimed bolts reach the
        // far end at contact. Overhead casts descend on the locked point.
        void FlightFX(Vector3 source,Vector3 end,Stroke style,float u,int seed,float gain,bool overhead){
            float scale=style.form==Trace.Ember?.24f:style.form==Trace.Arc?.096f:.158f;
            bool lightning=style.form==Trace.Arc;
            int steps=plan.count>=4?6:lightning?10:7;
            float start=lightning?0:Mathf.Max(0,u-.53f);
            Vector3 previous=source;
            for(int j=0;j<=steps;j++){
                float a=j/(float)steps,t=Mathf.Lerp(start,u,a);
                Vector3 here=Vector3.Lerp(source,end,t);
                float arch=t*(1-t)*4;
                float phi=seed*2.1f+design+t*Tau+(int)plan.motion*.65f;
                if(lightning){
                    here+=arch*(Y*(.12f+.24f*Mathf.Sin(j*22.53f+phi))+
                        plan.side*(.28f*Mathf.Sin(j*2.31f+seed+Mathf.Floor(age*25))));
                }else if(overhead)here+=Y*(arch*2.67f);
                else if(style.form==Trace.Shroud||style.form==Trace.Astral)
                    here+=arch*.55f*(plan.side*Mathf.Cos(phi)+Y*Mathf.Sin(phi));
                else if(style.form==Trace.Spray)here+=arch*(Y*.57f+.24f*plan.side*Mathf.Cos(phi*2));
                else here+=arch*Y*(style.form==Trace.Flame?.78f:.23f);
                if(j>0){
                    Color glow=Opacity(style.tint,gain*(lightning?.86f:.73f*a));
                    float w=scale*(lightning?.68f:a);
                    RayFX(previous,here,w,w*1.1f,glow,glow);
                    RayFX(previous,here,w*.2f,w*.33f,Opacity(Color.white,gain*a),Opacity(Color.white,gain));
                }
                previous=here;
            }
            GlintFX(previous,scale*2.7f,style.tint,gain);
        }
        // A ranged skill discharges its full marked lane, fan or ring at
        // impact. The light leading into it cannot pass through the hero
        // before damage. The target is the one stored in the strike plan.
        Vector3 ReleasePoint(StrikeZone z){
            Vector3 delta=plan.prey-z.center;
            if(z.Lane){
                float distance=Mathf.Clamp(Vector3.Dot(delta,z.axis),.05f,z.radius);
                float side=Mathf.Clamp(Vector3.Dot(delta,z.Right),-z.width*.74f,z.width*.74f);
                return z.center-plan.origin+z.axis*distance+z.Right*side+Y*.96f;
            }
            if(z.halfAngle>=180&&z.inner==0)return z.center-plan.origin+Y*.17f;
            float angle=Mathf.Atan2(Vector3.Dot(delta,z.Right),Vector3.Dot(delta,z.axis));
            float limit=z.halfAngle*Mathf.Deg2Rad;
            angle=Mathf.Clamp(angle,-limit,limit);
            return z.center-plan.origin+(z.axis*Mathf.Cos(angle)+z.Right*Mathf.Sin(angle))*
                   Mathf.Clamp(delta.magnitude,Mathf.Lerp(z.inner,z.radius,.18f),z.radius*.99f)+Y*.72f;
        }
        void Discharge(StrikeZone z,Stroke style,float dt){
            if(dt<0||dt>=.235f)return;
            float fade=1-Ease(dt/.235f);
            float h=.86f+.45f*dt;
            Color ink=Opacity(style.tint,.78f*fade),core=Opacity(Color.white,.86f*fade);
            if(z.Lane){
                Vector3 a=z.center-plan.origin+Y*h;
                Vector3 b=a+z.axis*z.radius;
                float width=Mathf.Min(.26f,z.width*.24f);
                RayFX(a,b,width,width*.78f,ink,ink);
                RayFX(a,b,width*.22f,width*.16f,core,ink);
                for(int i=0;i<4;i++){
                    float t=(i+.5f)/4;
                    Vector3 p=Vector3.Lerp(a,b,t)+z.Right*(i%2==0?1:-1)*z.width*(.6f+dt);
                    RayFX(p-Y*.66f,p+Y*.31f,width*.55f,.02f,ink,Opacity(style.tint,0));
                }
                return;
            }
            int slices=z.halfAngle>=180?(plan.count>=4?10:18):9;
            Vector3 previous=O;
            for(int k=0;k<=slices;k++){
                float t=k/(float)slices;
                float height=z.halfAngle<180?h:.36f;
                Vector3 point=z.Point(t,.7f+dt*.68f)-plan.origin+Y*(height+.18f*Mathf.Sin(t*Tau*2));
                if(k>0){
                    RayFX(previous,point,.12f,.11f,ink,Opacity(style.tint,.46f*fade));
                    RayFX(previous,point,.029f,.018f,core,ink);
                }
                previous=point;
            }
        }
        void Eruption(StrikeZone z,Vector3 center,Stroke style,float elapsed,int seed,int count){
            float u=Mathf.Clamp01(elapsed/.35f);
            float alpha=1-Ease(u);
            float spread=Ease(u*1.66f);
            for(int j=0;j<count;j++){
                float s=(j+.5f)/count;
                float f=.5f+.48f*Mathf.Sin((seed+1)*51.77f+j*2.43f);
                float h=.75f+f*.62f;
                Vector3 at,dir;
                if(z.Lane){
                    dir=z.Right*(j%2==0?1:-1);
                    at=center+z.axis*(s*z.radius)+dir*((.15f+.58f*f)*z.width);
                }else{
                    float theta=(2*s-1)*z.halfAngle*Mathf.Deg2Rad;
                    dir=Mathf.Cos(theta)*z.axis+Mathf.Sin(theta)*z.Right;
                    at=center+dir*Mathf.Lerp(z.inner,z.radius,.25f+f*.61f);
                }
                Vector3 end;
                float width=.094f;
                switch(style.form){
                case Trace.Iron:case Trace.Fang:
                    at+=dir*.53f*u+Y*(h*(u*3.1f-3.38f*u*u));
                    end=at+dir*(.09f+.22f*f)+Y*(.21f-.33f*u);
                    width=style.form==Trace.Iron?.13f:.057f;break;
                case Trace.Arc:
                    end=at+Y*h*(1.1f-u*.75f);
                    Vector3 corner=(end+at)*.5f+dir*(.28f*Mathf.Cos(age*37+j));
                    RayFX(end,corner,.021f,.062f,Opacity(Color.white,alpha),Opacity(style.tint,alpha));
                    end=corner;width=.066f;break;
                case Trace.Spray:
                    end=at+Y*h*.77f+dir*(spread*.64f);
                    at+=Y*(.46f*u)+dir*.32f*u;width=.16f;break;
                case Trace.Flame:case Trace.Ember:
                    end=at+Y*(h*(.55f+spread)) +dir*(.27f*Mathf.Sin(j+u*5));
                    width=style.form==Trace.Flame?.26f:.17f;break;
                case Trace.Thorn:
                    end=at+(Y*h*1.31f+dir*.45f)*(.33f+.67f*spread);
                    width=.19f;break;
                default:
                    at+=dir*.15f*u+Y*(h*u);
                    end=at+Y*(h*.5f)+dir*.25f;
                    width=style.form==Trace.Astral?.11f:.16f;break;
                }
                RayFX(at,end,width,.004f,Opacity(style.tint,alpha*.93f),Opacity(style.tint,alpha*.34f));
                RayFX(at,end,width*.38f,.008f,Opacity(Color.white,alpha),Opacity(style.tint,alpha*.8f));
                if(j%3==1)GlintFX(end,.22f,style.tint,alpha);
            }
        }
        // Summons are visual children of the current beat. All positions
        // come from the locked strike zones, so a cancel, parry or phase
        // change also removes the summon. Only Impact can deal damage.
        void SummonFX(StrikeZone zone,Stroke style,int index,float dt){
            float flight=Mathf.Min(.68f,plan.warning);
            if(dt<=-flight||dt>=.245f)return;
            float u=Mathf.Clamp01(1+dt/flight);
            float charge=Ease((u-.09f)/.47f);
            float snap=Ease((dt+.21f)/.21f);
            float glow=charge*(1-Ease(dt/.245f));
            if(glow<.002f)return;
            Vector3 point=ReleasePoint(zone);
            Vector3 floor=point;floor.y=.1f;
            Vector3 s=plan.side,f=plan.forward;
            Color tint=style.tint,hot=Color.Lerp(tint,Color.white,.73f);
            Color shade=Opacity(tint,.32f*glow),light=Opacity(hot,.92f*glow);
            float phi=(index+1)*2.41f;
            switch(plan.spell){
            case Spell.Fireline:
            case Spell.Breaker:{
                // Only render the moving wave and its wake. The complete
                // fire line appears on impact, never as a pre-drawn strip.
                bool flame=plan.spell==Spell.Fireline;
                int n=flame?10:8;
                Vector3 across=zone.Right;
                float sweep=Ease((u-.1f)/.74f);
                var color=flame?Color.Lerp(tint,new Color(1,.19f,.03f),.7f):tint;
                Color baseLight=Opacity(color,.72f*glow);
                for(int j=0;j<n;j++){
                    float along=(j+.5f)/n;
                    if(dt<0&&(along>sweep+.05f||along<sweep-.23f))continue;
                    float lit=Ease((sweep-along+.12f)/.16f);
                    float flicker=.5f+.5f*Mathf.Sin(j*7.32f+age*14+phi);
                    Vector3 root=zone.Point(.5f,along)-plan.origin+Y*.13f;
                    float h=charge*(.055f+lit*.18f)+snap*(.5f+flicker*.92f);
                    Vector3 peak=root+Y*h+across*((flicker-.5f)*zone.width*snap);
                    if(flame){
                        RayFX(root,peak,.19f+.12f*snap,.012f,baseLight,light);
                        RayFX(root,Vector3.Lerp(root,peak,.66f),.086f,.02f,light,shade);
                    }else{
                        var half=zone.axis*(zone.radius*.51f/n);
                        var crest=peak+across*zone.width*(.62f-.93f*snap);
                        StrokeStrip(root-half,root+half,crest+half,crest-half,shade,light);
                        RayFX(crest-half,crest+half,.041f,.065f,light,shade);
                    }
                }
                if(dt>=0)GlintFX(zone.Point(.5f,sweep)-plan.origin+Y*.24f,.22f,color,glow);
                break;}
            case Spell.Jaws:{
                // A seam runs under each mark. Teeth emerge in opposed
                // banks and snap inwards on the frame the floor breaks.
                Vector3 axis=f*Mathf.Cos(phi)+s*Mathf.Sin(phi);
                Vector3 cross=Vector3.Cross(axis,Y);
                float t=Ease(u*1.45f),r=zone.radius*.76f;
                for(int j=-1;j<=1;j+=2){
                    Vector3 lip=floor+axis*(j*r*(1-.85f*snap));
                    for(int k=-1;k<=1;k++){
                        Vector3 root=lip+cross*(r*k*.42f);
                        float h=(k==0?1.26f:.85f)*snap+.19f*charge;
                        Vector3 tip=root+Y*h-axis*(.26f*j*snap);
                        RayFX(root,tip,.135f*charge,.012f,shade,light);
                    }
                    RayFX(floor+cross*(r*j),floor+cross*(r*j*(1-t)),.067f,.029f,shade,light);
                }
                break;}
            case Spell.Pillar:{
                // A fixed conductor rises, then discharges vertically.
                Vector3 top=floor+Y*(2.35f+.39f*Mathf.Sin(phi))*charge;
                for(int j=-1;j<=1;j+=2){
                    var elbow=Vector3.Lerp(floor,top,.72f)+s*j*.22f;
                    RayFX(floor,elbow,.075f,.105f,shade,light);
                    RayFX(elbow,top,.105f,.025f,light,shade);
                }
                GlintFX(top,.28f+snap*.29f,tint,glow);
                if(snap>0){
                    Vector3 prev=top;
                    for(int j=1;j<=6;j++){
                        float v=j*snap/6;
                        Vector3 q=Vector3.Lerp(top,floor,v)+s*(4*v*(1-v)*.29f*
                            Mathf.Sin(phi+j*11+Mathf.Floor(age*23)));
                        RayFX(prev,q,.052f,.041f,light,light);prev=q;
                    }
                }
                break;}
            case Spell.Halo:
            case Spell.Orbit:{
                bool sun=plan.spell==Spell.Halo;
                // One descending disc per marked sector. On the return,
                // the pupil vanishes and the surrounding rim ignites.
                float angle=phi+u*Tau;
                float r=(sun?.66f:.37f)*(1-.56f*snap);
                Vector3 hub=point+Y*((sun?3.24f:2.4f)*(1-snap));
                Vector3 prev=O;
                for(int j=0;j<=8;j++){
                    float a=angle+j*Tau/8;
                    var q=hub+r*(acrossFX*Mathf.Cos(a)+upFX*Mathf.Sin(a));
                    if(j>0)RayFX(prev,q,.046f,.064f,shade,light);
                    if(sun&&j%2==0)RayFX(q,q+(q-hub)*.6f,.066f,.012f,light,shade);
                    prev=q;
                }
                GlintFX(hub,.24f+.45f*snap,tint,glow);
                break;}
            case Spell.Ice:{
                float speed=Ease((u-.4f)/.6f);
                Vector3 edge=point+(Y*3.83f+s*Mathf.Sin(phi)*1.18f)*(1-speed);
                Vector3 tail=edge+Y*1.38f+s*Mathf.Sin(phi)*.37f;
                Vector3 middle=Vector3.Lerp(edge,tail,.7f);
                for(int j=-1;j<=1;j+=2){
                    Vector3 ridge=middle+acrossFX*j*.18f;
                    StrokeStrip(tail,ridge,edge,edge,shade,light);
                }
                GlintFX(edge,.26f,tint,glow);break;}
            case Spell.Coals:
            case Spell.Choir:{
                bool chime=plan.spell==Spell.Choir;
                float h=chime?1.24f+.12f*Mathf.Sin(age*10+phi):.28f;
                for(int k=0;k<4;k++){
                    float a=phi+k*Tau*.25f+(chime?.42f:2.16f)*u;
                    Vector3 v=s*Mathf.Cos(a)+f*Mathf.Sin(a);
                    Vector3 root=floor+Y*(h*(1-snap))+.37f*v;
                    Vector3 peak=floor+Y*(h+(chime?.69f:1.36f)*(snap+.33f*charge));
                    RayFX(root,peak,chime?.067f:.16f,.022f,light,shade);
                }
                GlintFX(floor+Y*h*(1-snap),.31f,tint,glow);
                break;}
            case Spell.Briar:{
                int n=zone.Lane?5:3;
                for(int j=0;j<n;j++){
                    Vector3 root=zone.Lane?zone.Point(.5f,(j+.5f)/n)-plan.origin:floor+s*((j-1)*.44f);
                    Vector3 stem=root+Y*(.28f*charge+.93f*snap)+s*(j%2==0?-.27f:.27f)*snap;
                    RayFX(root,stem,.11f,.019f,shade,light);
                    RayFX(Vector3.Lerp(root,stem,.62f),stem+f*.38f,.067f,.01f,light,shade);
                }break;}
            }
        }
        // Ranged travel is reserved for deliberate casts. A tremor starts
        // at the floor. Sparks creep along its fissures before the impact.
        static bool Thrown(StrikePlan.Move move){
            switch(move){
                case StrikePlan.Move.CoalSpit:case StrikePlan.Move.BlueShard:
                case StrikePlan.Move.NeedleRain:case StrikePlan.Move.Fletching:
                case StrikePlan.Move.EmberRain:return true;
                default:return false;
            }
        }
        void GroundTrace(StrikeZone z,Color tint,float u){
            float heat=Ease(Mathf.Clamp01(u));
            if(heat<=.01f)return;
            int count=z.Lane?7:z.halfAngle<180?8:14;
            for(int j=0;j<count;j++){
                float k=(j+.55f)/count;
                float leaf=.16f+.82f*Mathf.Abs(Mathf.Sin(j*53.36f+plan.beat));
                float across=z.Lane?leaf:k;
                float radial=z.Lane?k:.32f+.59f*leaf;
                Vector3 a=z.Point(across,radial)-plan.origin+Y*.07f;
                Vector3 b=a+Y*(heat*(.09f+.27f*leaf))+z.Right*(.09f*(leaf-.5f));
                RayFX(a,b,.048f*heat,.012f*heat,Opacity(tint,heat*.91f),Opacity(tint,.12f*heat));
            }
        }
        void TraceAim(StrikeZone z,Color tint,float load,float release){
            int count=z.Lane?6:(z.halfAngle>=180?14:8);
            float h=.09f+.25f*load+.19f*release;
            for(int n=0;n<count;n++){
                float k=(n+.5f)/count;
                int sides=z.Lane||z.inner>.01f?2:1;
                for(int j=0;j<sides;j++){
                    Vector3 foot=z.Point(z.Lane?j:k,z.Lane?k:1-j)-plan.origin+Y*.085f;
                    Color c=Color.Lerp(tint,Color.white,.38f*release);
                    RayFX(foot,foot+Y*h,.046f,.009f,Opacity(c,load*.84f),Opacity(c,.05f*load));
                }
            }
        }
        void DrawAttackFX(){
            if(!casting||!fill||plan.power<=0||plan.count<1||transition>0||broken.Active||
               groggyWeight>0||death>0||courtFrozen||gm==null||gm.IsSuspend||Camera.main==null){
                if(sweepDraw!=null)sweepDraw.enabled=false;
                trailCount=0;
                return;
            }
            if(sweepDraw==null)OpenStrokes();
            var view=Camera.main.transform;
            lookFX=view.forward;upFX=view.up;acrossFX=view.right;
            sweepNode.position=plan.origin;sweepNode.rotation=Quaternion.identity;
            drawn=0;
            var style=EquippedStroke;
            var tint=plan.melee?Color.Lerp(style.tint,RGB(0xc9f5ff),.68f):style.tint;
            float dt=timer-plan.warning;
            if(timer<previousTime||timer-previousTime>.17f)trailCount=0;
            previousTime=timer;
            if(newStroke){trailCount=0;newStroke=false;shotReleased=false;}
            trailCount=Mathf.Min(history,trailCount+1);
            for(int j=trailCount-1;j>0;j--)times[j]=times[j-1];
            times[0]=timer;
            int direction=trial.active?hand:strokes.Lead;
            Vector3 start=O;
            // Keep ranged effects attached to the surviving hand. With
            // both pincers gone, Breakwater casts from its moving jaws.
            if(!plan.melee&&MissingHand(direction)){
                if(!MissingHand(-direction))direction=-direction;
                else if(design==2)start=joints[1].TransformPoint(Z*.36f)-plan.origin;
            }
            bool rift=gm is TimeCrackMgr;
            float leadTime=rift?RiftBalance.TellLead(plan.warning,plan.melee):.25f;
            float load=Ease((dt+leadTime)/(leadTime*.34f));
            float release=Ease((dt+.22f)/.18f);
            float heat=Ease((dt+.25f)/.2f)*(1-Ease((dt-.083f)/.23f));
            if(rift&&!landed)heat=Mathf.Max(heat,load*.62f);
            for(int n=0;n<2;n++){
                int side=n*2-1;
                if(MissingHand(side))continue;
                Vector3 tip=StrokeTip(side)-plan.origin;
                bool lead=side==direction;
                // Make even a stationary windup readable. The light is attached
                // to the attacking socket, never to an invented hit volume.
                if(rift && !landed && load>0 && (lead || (plan.melee&&DualContact))){
                    float light=load*(1f-Ease((dt+.065f)/.065f));
                    Vector3 root=StrokeBase(side)-plan.origin;
                    Color edge=plan.melee?RGB(0xc9f5ff):style.tint;
                    RayFX(root,tip,.034f,.058f,Opacity(edge,.17f*light),Opacity(edge,.88f*light));
                    GlintFX(tip,.23f+.19f*release,edge,light*(.6f+.33f*release));
                }
                BladeFX(n,tip,StrokeBase(side)-plan.origin,tint,heat*((lead||plan.melee&&DualContact)?1:plan.melee?.28f:.58f));
                if(lead)start=tip;
            }
            if(plan.melee){
                if(landed&&dt>=0&&dt<.21f){
                    if((contactSides&1)!=0)ContactFX(contactLeft-plan.origin,tint,dt,-1);
                    if((contactSides&2)!=0)ContactFX(contactRight-plan.origin,tint,dt,1);
                }
            }else{
                if(design==9||design==11||design==15||design==18||design==23||design==28){
                    int j=design==9?3:design==11||design==15?2:1;
                    if(joints[j]!=null)start=joints[j].position-plan.origin+plan.forward*.54f;
                }
                bool overhead=plan.motion==Motion.Hammer||plan.motion==Motion.Pound||
                    plan.motion==Motion.Overarm||plan.motion==Motion.Lift||plan.motion==Motion.Stomp;
                float flightTime=Mathf.Min(.46f,plan.warning*.59f);
                float u=Mathf.Clamp01(1+dt/flightTime);
                float intensity=Ease(u*4)*(1-Ease(dt/.17f));
                for(int i=0;i<plan.count;i++){
                    StrikeZone z=plan.zones[i];
                    Vector3 center=z.center-plan.origin;
                    bool plunge=!z.Lane&&z.halfAngle>=180&&z.inner<=0;
                    // Embers on the outer edges follow the real attack shape.
                    // Rings also show their safe inner edge. No screen overlay.
                    if(rift && !landed && load>0)TraceAim(z,tint,load,release);
                    if(passage.Throwing){
                        // Latch the wrist in plan space at release so the
                        // projectile is independent of the arm's recovery.
                        if(!landed)GroundTrace(z,tint,u*.84f);
                        if(u>0&&dt<.17f){
                            if(!shotReleased){releaseSocket=start;shotReleased=true;}
                            FlightFX(releaseSocket,ReleasePoint(z),style,u,i,intensity,
                                passage.key.field==Choreography.Field.Lob);
                        }
                    }
                    else if(plan.spell!=Spell.None)SummonFX(z,style,i,dt);
                    else if(!trial.active&&!passage.active&&Thrown(plan.kind)&&u>0&&dt<.17f){
                        Vector3 end=ReleasePoint(z);
                        FlightFX(start,end,style,u,i,intensity,overhead||plunge);
                    }
                    else if(!landed&&u>0)GroundTrace(z,tint,u);
                    if(landed&&dt>=0&&dt<.35f){
                        if(passage.Throwing||plan.spell!=Spell.None||Thrown(plan.kind))Discharge(z,style,dt);
                        else GroundTrace(z,tint,1f-dt/.35f);
                        Eruption(z,center,style,dt,i,plan.count>=3?5:5+style.rays);
                    }
                }
            }
            if(lastDrawn>drawn)System.Array.Clear(flight,drawn,lastDrawn-drawn);
            lastDrawn=drawn;
            sweepMesh.vertices=flight;
            sweepMesh.colors32=inkFlight;
            sweepMesh.RecalculateBounds();
            sweepDraw.enabled=drawn>0;
        }
        Vector3 releaseSocket;
        bool shotReleased,newStroke;
    }
}
