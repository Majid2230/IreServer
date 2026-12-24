using UnityEngine;

namespace Ire
{
    public sealed partial class BossArt
    {
        ChapterClock chapterClock;
        bool heldForPose,released;
        Mesh shatter;
        Material glint;
        MeshRenderer glints;
        readonly Vector3[] facets=new Vector3[24*6];
        static readonly int[] dyes={
            0x50e1cd,0xf1ac43,0xa8cced,0x47cbb9,0xeb8942,
            0xef6641,0x80cbff,0xffac30,0xe42642,0xde7358,
            0x9f64e0,0xd4ebff,0x4fbdf1,0xe688de,0xff8215,
            0x87d4d1,0xec3823,0xd6b669,0x9bd3a6,0xccaade,
            0xdd9857,0xf4d996,0x74d3bb,0xe37547,0xd185db,
            0xe7aa53,0xf54e3f,0x74dfd5,0xaaa2d3,0xf8d379
        };
        // Mirror Base Layer.Phase on the actual visible model. Never set a
        // sticky HP flag on a pooled monster or cancel another immunity.
        public static bool PhaseGuard(MoveController owner){
            if(RiftDance.Protected(owner))return true;
            var art=Encounter(owner);
            return art!=null && art.actor==owner && art.isActiveAndEnabled &&
                (art.courtFrozen || art.chapterClock.Active) && owner.HP!=null && owner.HP.IsAlive;
        }
        public static bool UsesEncounterPhase(MoveController owner){
            var art=Encounter(owner);
            return art!=null && art.actor==owner && art.isActiveAndEnabled;
        }
        void ClearChapters(){
            FreeAura();
            chapterClock=new ChapterClock();
            heldForPose=released=false;
            broken=new BreakMotion();
            groggyWeight=0;
            if(glints!=null)glints.enabled=false;
            if(glint!=null)Destroy(glint);
            glint=null;glints=null;shatter=null;
        }
        void BuildShards(){
            var go=new GameObject("Fracture");
            go.layer=actor.gameObject.layer;
            go.transform.SetParent(body,false);
            shatter=new Mesh();
            meshes.Add(shatter);
            shatter.vertices=facets;
            var faces=new int[24*24];
            int cursor=0;
            for(int n=0;n<24;n++)for(int j=0;j<4;j++){
                int k=n*6,from=k+2+j,to=k+2+(j+1)%4;
                faces[cursor++]=k;faces[cursor++]=to;faces[cursor++]=from;
                faces[cursor++]=k+1;faces[cursor++]=from;faces[cursor++]=to;
            }
            shatter.triangles=faces;
            go.AddComponent<MeshFilter>().sharedMesh=shatter;
            glint=new Material(finish.shader);
            glint.mainTexture=Texture2D.whiteTexture;
            glints=go.AddComponent<MeshRenderer>();
            glints.sharedMaterial=glint;glints.enabled=false;
            glints.receiveShadows=false;
            glints.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
        }
        void Shards(float t,float life,float light){
            if(glints==null)BuildShards();
            Color dye=Color.Lerp(RGB(dyes[design]),Color.white,light*.39f);
            glint.color=dye;
            if(glint.HasProperty("_Emission"))glint.SetColor("_Emission",dye*(.44f+.43f*light));
            if(finish.HasProperty("_Emission"))
                finish.SetColor("_Emission",new Color(.34f,.33f,.32f,1)+dye*(.21f*life+.32f*light));
            for(int j=0;j<24;j++){
                int k=j*6;
                Vector3 at=Awakening.Mote(design,phase,t,j);
                float r=(.036f+.008f*(j%4))*life;
                float angle=t*Tau+j*2.39996f;
                Vector3 axis=V(Mathf.Sin(angle),0,Mathf.Cos(angle));
                Vector3 right=V(axis.z,0,-axis.x)*r;
                Vector3 tip=(Y*.9f+axis*.58f)*(r*(2.6f+light));
                facets[k]=at+tip;facets[k+1]=at-tip;
                facets[k+2]=at+right;facets[k+3]=at+axis*r;
                facets[k+4]=at-right;facets[k+5]=at-axis*r;
            }
            shatter.vertices=facets;
            shatter.RecalculateNormals();shatter.RecalculateBounds();
            glints.enabled=true;
        }
        void ChapterPose(ref CombatPose pose){
            bool fracture=broken.Active||groggyWeight>0;
            if(glints!=null&&(fracture||transition<=0)&&glints.enabled)glints.enabled=false;
            if(fracture){
                Collapse(ref pose,Mathf.Max(groggyWeight,broken.Weight));return;
            }
            if(transition<=0)return;
            float t=1-transition;
            Awakening fx=Awakening.At(design,phase,t);
            // Keep the gesture clear of the preceding attack or flinch.
            pose.angles=fx.trunk;pose.shift=fx.shift;
            pose.left=fx.left;pose.right=fx.right;pose.head=fx.mask;
            if(design==12 && queen){
                // The Veil rises and opens both hands. The Crown keeps
                // the heavy salute with a planted stance.
                pose.shift.y+=fx.life*.17f;
                pose.angles.y*=-1;
                pose.left.z-=fx.charge*38;
                pose.right.z+=fx.charge*38;
            }
            Shards(t,fx.life,fx.flare);
            if(!released&&t>=.42f){
                released=true;
                Cue(1,.84f,phase==1?.74f:.61f);
            }
        }
        void TickChapter(int step,float dt,bool alive,bool pinned){
            if(!alive){
                if(glints!=null)glints.enabled=false;
                broken=new BreakMotion();
                groggyWeight=transition=0;return;
            }
            if(gm==null||gm.IsSuspend)return;
            var status=actor.Status;
            bool down=status!=null&&status.IsGroggy;
            // A yellow knockdown takes over a white recoil immediately.
            if(down && broken.Active)broken=new BreakMotion();
            if(status!=null && !pinned && !chapterClock.Active)
                broken.Recover(ref status.stability,status.MaxStability,dt,
                    gm is TimeCrackMgr && !prelude && !trial.active ?
                    RiftBalance.Recovery(actor.MonsterIndex) : .065f);
            broken.Advance(dt);
            groggyWeight=Mathf.Clamp01(groggyWeight+(down?6:-4)*dt);
            // Save earned openings. Once a protected gesture starts, only a
            // real game pause can stop its clock, never the hidden AI.
            bool blocked=!chapterClock.Active && (pinned||broken.Active||groggyWeight>0||
                actor.IsFalling||actor.DetectDistance<=0||
                (status!=null&&status.IsAbnormalActivate(AbnormalType.Explosion)));
            if(!blocked && step>phase && casting && !trial.active && (phase==0||turn>0))
                Leave(false);
            bool ready=!casting&&openTime<=0;
            if(chapterClock.Advance(step,dt,Awakening.Span(design,phase),ready,blocked,turn>0)){
                flinch=0;
                phase=chapterClock.Chapter;
                released=false;
                anchored=0;
                StopRoute();
            }
            transition=chapterClock.Remaining;
        }
    }
}
