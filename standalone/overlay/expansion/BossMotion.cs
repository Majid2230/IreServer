using System;
using System.Collections.Generic;
using UnityEngine;

namespace Ire
{
    public sealed partial class BossArt
    {
        // Distances in the authored rigs use a common stage, with feet at y=0.
        // Calibrated to the original collision volumes in each encounter.
        static readonly float[] heights={3.5f,4.8f,3.2f,2.9f,4f,4.15f,4.7f,3.4f,4.2f,4.4f,
             3.6f,3.85f,4.85f,3.25f,4.4f,4.1f,4.35f,3.4f,4f,4.4f,3.1f,4.25f,3.1f,4.1f,4.55f,3f,4.2f,3.15f,4.1f,4.45f};
        readonly Transform[] joints=new Transform[32];
        readonly Vector3[] anchors=new Vector3[32];
        readonly List<Renderer> original=new List<Renderer>();
        Transform body;
        Animator clock;
        BossDance dance;
        GameMgr gm;
        Vector3 last;
        float run,stride,strike,wind,follow,ritual,burst,flinch,death;
        int phase,variant;
        int lastState,attackNumber,frames,contactCount;
        float oldHP, swingTime, impactTime, transition, oldRitual;
        bool anticipating,activeMotion;
        int family;

        void ReleaseBody()
        {
            RestorePose();
            ReleaseEncounter();
            for(int i=0;i<original.Count;i++)
                if(original[i]!=null) original[i].enabled=true;
            original.Clear();
            clock=null; dance=null; gm=null;
            if(body!=null){body.gameObject.SetActive(false); Destroy(body.gameObject);}
            body=null;
            Array.Clear(joints,0,joints.Length);
        }

        void Node(int id,int parent,Vector3 center,float size=1f)
        {
            Silhouette(id);
            if(joints[id]!=null || (parent>=0 && joints[parent]==null))
                throw new InvalidOperationException("Joint order "+id+" parent "+parent);
            var go=new GameObject("Articulation "+id);
            go.layer=actor.gameObject.layer;
            Transform t=go.transform;
            joints[id]=t; anchors[id]=center; meshesSeed=id+1;
            t.SetParent(parent<0 ? body : joints[parent],false);
            t.localPosition=center;
            t.localScale=Vector3.one*size;
            if(points.Count==0)return;
            if(points.Count>65535 || points.Count%3!=0) throw new InvalidOperationException("Bad joint geometry");
            var mesh=new Mesh();
            meshes.Add(mesh);
            mesh.name="Encounter "+design+" joint "+id;
            var ids=new int[points.Count];
            for(int i=0;i<ids.Length;i++)ids[i]=i;
            mesh.vertices=points.ToArray(); mesh.uv=texels.ToArray(); mesh.triangles=ids;
            mesh.RecalculateNormals(); mesh.RecalculateBounds();
            points.Clear(); texels.Clear();
            go.AddComponent<MeshFilter>().sharedMesh=mesh;
            MeshRenderer renderer=go.AddComponent<MeshRenderer>();
            renderer.sharedMaterial=finish;
            if(!GameCore.UseShadow)renderer.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            renderer.receiveShadows=false;
        }

        void P(int id,float pitch,float yaw,float roll)
        { P(id,pitch,yaw,roll,O); }
        void P(int id,float pitch,float yaw,float roll,Vector3 displacement)
        {
            Transform t=joints[id];
            t.localPosition=anchors[id]+displacement;
            t.localRotation=Quaternion.Euler(pitch,yaw,roll);
        }

        void Sculpt()
        {
            family=design>=18?3:design>=15?design-15:design/5;
            switch(family){
                case 0:TideBuild();break;
                case 1:ForgeBuild();break;
                case 2:EclipseBuild();break;
                default:HuntBuild();break;
            }
        }
        void Animate()
        {
            switch(family){
                case 0:TidePose();break;
                case 1:ForgePose();break;
                case 2:EclipsePose();break;
                default:HuntPose();break;
            }
        }

        void Build()
        {
            if(!Metal())throw new InvalidOperationException("No available material for body");
            var skins=actor.GetComponentsInChildren<SkinnedMeshRenderer>(true);
            var rigid=actor.GetComponentsInChildren<MeshRenderer>(true);
            var anim=actor.CharacterAnimation;
            clock=anim==null ? null : anim.GetComponent<Animator>();
            if(clock!=null) {clock.cullingMode=AnimatorCullingMode.AlwaysAnimate;}
            var go=new GameObject("Ire body "+design);
            go.layer=actor.gameObject.layer;
            body=go.transform;
            body.SetParent(actor.transform,false);
            body.localPosition=O;
            body.localScale=Vector3.one*(heights[design]/2.35f);
            dance=actor.GetComponent<BossDance>(); gm=Util.GetGameManager();
            last=actor.transform.position;
            death=run=stride=strike=wind=follow=ritual=burst=flinch=transition=oldRitual=0f;
            phase=variant=frames=lastState=attackNumber=contactCount=0;
            anticipating=activeMotion=false;
            oldHP=actor.HP==null?1f:actor.HP.NormalizedHP;
            impactTime=-10f; swingTime=-10f;
            queen=actor.MonsterIndex==VeilId;
            Sculpt();
            if(meshes.Count<2 || points.Count!=0)throw new InvalidOperationException("Incomplete body "+design);
            RestorePose();
            Animate();
            PrepareEncounter();
            foreach(var s in skins)if(s!=null && s.enabled)original.Add(s);
            // The native ground decal is a separate mesh named Shadow. Keep
            // it so the player can judge distance even when a creature hovers.
            foreach(var s in rigid)
                if(s!=null && s.enabled && s.gameObject.name!="Shadow")original.Add(s);
            foreach(var s in original)s.enabled=false;
            RetireHost();
            UnityEngine.Debug.Log("[Ire] body "+actor.MonsterIndex+" articulated meshes "+meshes.Count+" retired "+original.Count);
        }

        public static Command Intent(MonsterController source,Command cmd)
        {
            if(source==null || Design(source.MonsterIndex)<0)return cmd;
            if(cmd!=Command.Attack1 && cmd!=Command.Attack2 && (cmd<Command.Skill1 || cmd>Command.Skill6))return cmd;
            var a=source.GetComponent<BossArt>();
            if(a!=null && !a.driven && a.design>=0 && !a.anticipating && a.age-a.impactTime>.17f)
                a.Windup();
            return cmd;
        }
        void Windup()
        {
            swingTime=age; anticipating=true;
            variant=(design+attackNumber++)%3;
        }
        // Use the actual damaging action instead of estimating a hit from
        // distance. This also covers chains that change speed between phases.
        public static SDataAction Contact(SDataAction action,MoveController source)
        {
            var boss=source as MonsterController;
            if(boss!=null && action!=null && Design(boss.MonsterIndex)>=0 && (int)action.Target!=1){
                var a=boss.GetComponent<BossArt>();
                if(a!=null && !a.driven && a.design>=0 && a.age-a.impactTime>.08f){
                    if(!a.anticipating)a.Windup();
                    a.impactTime=a.age; a.anticipating=false;
                    if(a.contactCount++<3) UnityEngine.Debug.Log("[Ire] contact "+boss.MonsterIndex+" motion "+a.variant+" "+action.Name);
                }
            }
            return action;
        }

        static float Ease(float v){v=Mathf.Clamp01(v);return v*v*(3f-2f*v);}
        static float Chase(float a,float b,float speed,float dt)
        {return Mathf.Lerp(a,b,Mathf.Clamp01(dt*speed));}

        internal static bool CanRestInTrial(MonsterController actor){
            if(Design(actor.MonsterIndex)<0)return true;
            var art=actor.GetComponent<BossArt>();
            return art==null||!art.driven||(!art.casting&&!art.passage.active&&art.transition<=0);
        }
        void Tick()
        {
            if(actor.HP==null)return;
            float dt=Mathf.Min(Time.deltaTime,.12f);
            if(dt<=0f || (gm!=null && gm.CurProcess==GameMgr.GameProcess.Pause))return;
            CharacterAnimation anim=actor.CharacterAnimation;
            bool alive=actor.HP.IsAlive;
            if(alive&&TrialArena.Dormant(actor))return;
            if(alive && anim!=null && anim.IsPause() && (!driven || gm==null || gm.IsSuspend))return;
            if(driven && design==12 && TickCourt(dt,alive))return;
            bool pinned=alive && (actor.IsBackAttacking || actor.IsPartAttacking ||
                (actor.Status!=null && (actor.Status.IsGroggy || actor.Status.IsAbnormalActivate(AbnormalType.Stun))));
            bool stagger=pinned || (alive && anim!=null && anim.IsHitState());
            float hp=actor.HP.NormalizedHP;
            if(hp<oldHP-.0002f)flinch=1f;
            oldHP=hp;
            age+=dt;
            int step=BossDance.StageFor(design,hp,actor.MonsterIndex>=182000&&actor.MonsterIndex<=182002);
            if(driven)TickChapter(step,dt,alive,pinned);
            else if(step>phase && alive){phase=step;transition=1;}
            else transition=Mathf.Max(0,transition-dt/Awakening.Span(design,phase));
            flinch=stagger ? Mathf.Max(.72f,flinch-dt*4f) : Mathf.Max(0f,flinch-dt*4f);
            if(!alive)death=Mathf.Min(1f,death+dt*.92f);
            else death=0;
            Vector3 pos=actor.transform.position,delta=pos-last;
            last=pos; delta.y=0f;
            float distance=Mathf.Min(delta.magnitude,dt*10f);
            float speed=distance/dt;
            run=Chase(run,alive && !stagger?Mathf.Clamp01(speed*.43f):0,10,dt);
            stride+=distance*Tau/(heights[design]*.74f)+.44f*dt*run;

            if(driven){
                // Normal hit reaction is already visible in flinch. Letting
                // it restart every windup traps the boss on its opener.
                // Hard crowd control, knockouts and grapples still interrupt.
                AdvanceEncounter(dt,alive,pinned);
                HazardStep(dt,alive,pinned);
            }
            else {
                int state=anim!=null?anim.GetCurrentStateNameHash():0;
                bool busy=alive && !stagger && anim!=null && !anim.IsNeutral() && !anim.IsUntouchable();
                if(busy && (state!=lastState || !activeMotion) && !anticipating && age-impactTime>.21f)Windup();
                lastState=state;activeMotion=busy;
                if(!alive || stagger || age-swingTime>2.25f || (!busy && age-swingTime>.24f)) anticipating=false;
                float elapsed=age-impactTime;
                wind=Chase(wind,anticipating ? Ease((age-swingTime)*4.1f):0,anticipating?14f:27f,dt);
                strike=alive && !stagger ? 1f-Ease((elapsed-.055f)/.23f) : 0;
                follow=alive && !stagger ? Ease(elapsed/.19f)*(1f-Ease((elapsed-.20f)/.34f)) : 0;
                if(!anticipating && busy && strike<.1f && elapsed>1.0f) wind=Mathf.Max(wind,.26f);
                float charge=alive && dance!=null ? dance.Casting:0;
                float release=alive && dance!=null ? dance.Discharge:0;
                if(charge>0 && oldRitual==0)UnityEngine.Debug.Log("[Ire] cast windup "+actor.MonsterIndex);
                oldRitual=charge;
                ritual=Chase(ritual,Mathf.Max(Ease(charge*1.6f),Mathf.Sin(transition*Mathf.PI)),11,dt);
                burst=Mathf.Max(release,Mathf.Max(0f,burst-dt*2.7f));

                if(alive && !stagger && !busy && distance<.008f)stride+=dt*.04f;
            }
            Color ink=RGB(accents[design]);
            // The two halves use identical wear maps. Only the spread of
            // blood changes, so no seams move and no new texture is needed.
            if(!stained && hp<.52f){
                stained=true;finish.mainTextureOffset=new Vector2(.5f,0);
            }
            float flash=.13f*strike+.19f*burst+.10f*ritual;
            finish.color=Color.Lerp(new Color(.74f,.73f,.71f,1f),new Color(.99f,.87f,.78f,1),flinch);
            if(finish.HasProperty("_Emission"))
                finish.SetColor("_Emission",new Color(.285f,.265f,.254f,1f)+ink*flash+Color.white*(flinch*.11f));
            if(++frames==2)UnityEngine.Debug.Log("[Ire] motion ready "+actor.MonsterIndex);
            RestorePose();
            Animate();
            if(driven){PoseEncounter();PaintAura(alive);DrawAttackFX();}
        }

        void LateUpdate()
        {
            if(design<0)return;
            if(actor==null || Design(actor.MonsterIndex)!=design){Clear();return;}
            try{
                if(pending){pending=false;Build();}
                for(int i=0;i<original.Count;i++){
                    var s=original[i];if(s!=null && s.enabled)s.enabled=false;
                }
                RefreshHost();
                Tick();
                if(!courtFrozen)VoiceStep();
            }catch(Exception ex){
                UnityEngine.Debug.LogWarning("[Ire] body fallback "+design+" "+ex);
                Clear();
            }
        }
    }
}
