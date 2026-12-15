using UnityEngine;
using Rite=Ire.BossTrial.Rite;
namespace Ire
{
    public sealed partial class BossArt
    {
        readonly BossTrial trial=new BossTrial();
        int nextTrial,trialMirror;
        bool struck,eligible;
        float openTime;
        const float opening=3.2f;
        Material gold,dull;
        readonly Transform[] lights=new Transform[3];
        readonly MeshRenderer[] lamps=new MeshRenderer[3];

        // HP, hit feedback and death continue through MonsterController.
        // DecreaseDamage takes a multiplier in basis points (10000 is neutral).
        static bool ValidHit(Affect_Damage damage){
            // The client's "physical" total includes elemental damage. A
            // fully resisted strike may still inflict a status buildup.
            float amount=damage.GetPhysicalDamage();
            if(!(amount>=0) || float.IsInfinity(amount))return false;
            bool hit=amount>0;
            for(int i=0;i<4;i++){
                float status=damage.GetAbnormalDamage((AbnormalType)i);
                if(!(status>=0) || float.IsInfinity(status))return false;
                hit|=status>0;
            }
            return hit;
        }
        public static Affect_Damage Exploit(MonsterController monster,Affect_Damage damage){
            if(damage==null||monster==null)return damage;
            BridgeUI.Outgoing(monster,damage);
            if(CombatView.Return(monster.MonsterIndex)){
                ReturnEncounter.Hit(monster,damage);
                return damage;
            }
            if(Design(monster.MonsterIndex)<0)return damage;
            var art=monster.GetComponent<BossArt>();
            if(art==null||!art.driven||art.gm==null||art.gm.IsSuspend||
                art.gm.LocalPlayer==null||damage.Creator!=art.gm.LocalPlayer||!ValidHit(damage))return damage;
            if(art.trial.active&&!art.landed)art.struck=true;
            if(art.lens!=null)art.lens.Riposte(damage);
            if(art.openTime>0)damage.DecreaseDamage(13500);
            return damage;
        }
        void OpenTrial(){
            nextTrial=1;trialMirror=1;openTime=0;struck=false;trial.Reset();
            eligible=BossTrial.Applies(design,actor.MonsterIndex);
        }
        void CloseTrial(){
            eligible=false;openTime=0;trial.Reset();
            if(gold!=null)Destroy(gold);
            if(dull!=null)Destroy(dull);
            gold=dull=null;
            for(int i=0;i<3;i++){lights[i]=null;lamps[i]=null;}
        }
        void HideLights(){
            for(int j=0;j<3;j++)if(lamps[j]!=null)lamps[j].enabled=false;
        }
        bool TryTrial(Vector3 src){
            if(!eligible||turn<nextTrial||gm.LocalPlayer==null||gm.LocalPlayer.HP==null||!gm.LocalPlayer.HP.IsAlive)return false;
            var hero=gm.LocalPlayer.CachedTransform.position;
            if((hero-src).sqrMagnitude>69)return false;
            trial.Begin(design,chapter,trialMirror,Util.GetGroundContact(src),hero);
            // Signatures are bonus turns. Never evict an ordinary move or
            // repeat a just-interrupted signature after the player staggers it.
            int cadence=chapter==2?3:4;
            if(design==20||design==25||design==29)cadence++;
            nextTrial=turn+cadence;
            trialMirror=-trialMirror;struck=false;
            return true;
        }
        void Expose(){
            UnityEngine.Debug.Log("[Ire] countered "+trial.kind+" opening "+opening);
            Leave(true);Hold(true);openTime=opening;rest=.16f;
            wind=strike=ritual=burst=follow=0;
        }
        // The hollow ring and its floating double diamond use the same local
        // radius as the collection check. Unlit stars mark the future route.
        Mesh SignMesh(){
            const int n=44;
            Vector3[] vertices=new Vector3[n*2+6];
            int[] tri=new int[n*6+24];
            for(int j=0;j<n;j++){
                Vector3 ray=V(Mathf.Sin(Tau*j/n),0,Mathf.Cos(Tau*j/n));
                int k=2*j,l=(k+2)%(2*n),h=6*j;
                vertices[k]=ray*.92f;vertices[k+1]=ray;
                tri[h]=k;tri[h+1]=k+1;tri[h+2]=l+1;
                tri[h+3]=k;tri[h+4]=l+1;tri[h+5]=l;
            }
            int m=n*2;
            vertices[m]=Y*.16f;vertices[m+1]=Y*.84f;
            for(int j=0;j<4;j++){
                int h=n*6+j*6,k=m+2+j,l=m+2+(j+1)%4;
                vertices[k]=Y*.49f+V(Mathf.Sin(j*Tau*.25f),0,Mathf.Cos(j*Tau*.25f))*.185f;
                tri[h]=m;tri[h+1]=l;tri[h+2]=k;
                tri[h+3]=m+1;tri[h+4]=k;tri[h+5]=l;
            }
            Mesh mesh=new Mesh();meshes.Add(mesh);
            mesh.vertices=vertices;mesh.triangles=tri;
            mesh.RecalculateNormals();mesh.RecalculateBounds();return mesh;
        }
        void MakeLights(){
            Mesh shape=SignMesh();
            gold=new Material(finish.shader);
            gold.color=new Color(1,.85f,.26f,1);
            dull=new Material(finish.shader);
            dull.color=new Color(.33f,.33f,.39f,1);
            if(gold.HasProperty("_Emission")){
                gold.SetColor("_Emission",new Color(1,.66f,.095f,1));
                dull.SetColor("_Emission",new Color(.14f,.15f,.21f,1));
            }
            for(int j=0;j<3;j++){
                var go=new GameObject("Counter "+j);
                parts.Add(go);go.layer=actor.gameObject.layer;
                lights[j]=go.transform;lights[j].SetParent(actor.transform,false);
                go.AddComponent<MeshFilter>().sharedMesh=shape;
                var r=go.AddComponent<MeshRenderer>();
                lamps[j]=r;r.receiveShadows=false;r.enabled=false;
                r.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            }
        }
        void UpdateLights(){
            if(trial.marks>0 && gold==null)MakeLights();
            if(gold==null)return;
            for(int j=0;j<3;j++){
                bool on=j<trial.marks&&trial.lit[j]&&!landed;
                lamps[j].enabled=on;
                if(!on)continue;
                float r=trial.radii[j];
                lights[j].position=trial.lights[j]+Y*.114f;
                lights[j].rotation=Quaternion.Euler(0,113*age+43*j,0);
                lights[j].localScale=V(r,.95f+.19f*Mathf.Sin(age*5+j),r);
                lamps[j].sharedMaterial=trial.Ordered(j)?gold:dull;
            }
        }
        void RitePose(float a,float b,float c){
            Transform root=joints[0];
            if(openTime>0){
                float fall=Ease((opening-openTime)/.25f)*Ease(openTime/.35f);
                root.localPosition-=Y*(.23f*fall);
                root.localRotation*=Quaternion.Euler(29*fall,0,trialMirror*12*fall);
                if(finish.HasProperty("_Emission"))finish.SetColor("_Emission",new Color(.42f,.37f,.27f,1)+new Color(.18f,.1f,.025f,1)*fall);
                return;
            }
            UpdateLights();
            float t=Mathf.Clamp01(timer/plan.warning);
            float wave=Mathf.Sin(t*Tau)*a,draw=Mathf.Sin(t*Mathf.PI)*a;
            Vector3 rot=O,shift=O;
            switch(trial.kind){
            case Rite.FalseScent:rot=V(14*draw,27*wave,0);shift=Z*(-.22f*draw);break;
            case Rite.Cord:rot=V(-7*a,-31*wave,11*draw);shift=X*(hand*.15f*draw);break;
            case Rite.Fault:rot=V(-14*a,0,hand*15*draw);shift=Y*(.1f*draw-.12f*b);break;
            case Rite.Wick:rot=V(8*a,27*wave,12*wave);shift=Y*(.25f*draw);break;
            case Rite.Bramble:rot=V(16*a,51*wave,0);shift=X*(.155f*wave);break;
            case Rite.Hook:shift=Z*(.11f*a-.17f*draw);rot=V(-12*a,36*wave,5*draw);break;
            case Rite.Watch:rot=V(-6*a,hand*36*draw,0);shift=X*(hand*.18f*draw);break;
            case Rite.Scales:rot=V(-19*draw,0,23*wave);shift=Y*(.06f*wave);break;
            case Rite.Severance:rot=V(5*a,hand*142*draw,-14*wave);shift=Y*(.19f*draw);break;
            case Rite.Chime:rot=V(17*wave,0,19*wave);shift=Z*(.13f*draw);break;
            case Rite.Nightfall:rot=V(11*draw-13*b,31*wave,0);shift=Y*(.12f*trial.step*draw);break;
            case Rite.Quarry:rot=V(-15*a,hand*37*draw,8*wave);shift=Z*(-.24f*draw);break;
            case Rite.Lanterns:rot=V(7*wave,42*wave,-18*wave);shift=X*.22f*wave;break;
            case Rite.Sounding:rot=V((trial.step+1)*4*(b-a),0,12*wave);break;
            case Rite.Rampart:shift=Y*(-.16f*a)+Z*.15f*b;rot=V(5*a,0,7*wave);break;
            case Rite.Footsteps:shift=V(.31f*wave,.16f*draw,-.24f*draw);rot=V(6*a,-28*wave,12*draw);break;
            case Rite.Silence:rot=V(0,18*wave,24*Mathf.Sin(t*Tau*2)*a);break;
            case Rite.Brand:rot=V(-9*a,22*wave,8*draw);shift=Y*.19f*draw;break;
            case Rite.NineSparks:rot=V(8*b,-18*wave,trial.step==0?17*a:-17*a);break;
            case Rite.Crucible:shift=Y*(.041f*Mathf.Sin(t*Tau*7)*a);rot=V(-14*a,26*draw,0);break;
            case Rite.Vows:rot=V(-8*a,trial.step==0?28*a:-28*a,13*wave);shift=X*.24f*wave;break;
            case Rite.Hunger:shift=Z*(.25f*draw-.13f*b);rot=V(19*draw,14*wave,0);break;
            case Rite.Listening:rot=V(13*draw,-49*wave,9*wave);break;
            case Rite.Comet:shift=Y*.28f*draw;rot=V(-12*draw,0,18*wave);break;
            case Rite.Stars:rot=V(-5*a,360*Ease(t),0);shift=Y*.27f*draw;break;
            case Rite.Sun:rot=V(0,0,(trial.step-1)*35*draw);break;
            case Rite.Salt:rot=V(17*a,23*wave,0);shift=Y*(-.12f*draw);break;
            case Rite.Hearth:rot=V(-13*a,31*wave,14*wave);break;
            case Rite.Noon:rot=V(6*wave,0,(trial.step==1?-27:27)*draw);break;
            }
            root.localPosition+=shift;root.localRotation*=Quaternion.Euler(rot);
        }
    }
}
