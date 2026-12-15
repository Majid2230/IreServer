using UnityEngine;

namespace Ire
{
    public sealed partial class BossArt
    {
        const int CrownId=181012,VeilId=181018;
        CourtClock courtClock;
        bool courtFrozen,pairedOnce;
        int lastCourtStage;
        BossArt partner;
        Quaternion iceFacing;
        Material ice;
        readonly Renderer[] courtParts=new Renderer[16];

        // The original deck alternates even/odd slots. Each boss now advances
        // its own half on completion, even while the other is staggered or dead.
        int DeckTurn { get { return design==12?CourtClock.Slot(turn,queen):turn; } }
        public static bool Sealed(MonsterController owner){
            if(owner==null || (owner.MonsterIndex!=CrownId && owner.MonsterIndex!=VeilId))return false;
            BossArt art=owner.GetComponent<BossArt>();
            return art!=null && art.actor==owner && art.driven && art.courtFrozen;
        }
        void EnterCourt(){
            courtClock=new CourtClock();
            lastCourtStage=-1;
            int n=queen?16:0;
            ice=new Material(finish);
            for(int i=0;i<16;i++)if(joints[n+i]!=null) courtParts[i]=joints[n+i].GetComponent<Renderer>();
            joints[n+15].gameObject.SetActive(false);
            ContactVolume(n,O,queen?.29f:.4f);
            ContactVolume(n,-Y*(queen?.67f:.52f),queen?.414f:.389f);
            ContactVolume(n+1,O,.207f);
            for(int j=3;j<=5;j+=2)ContactVolume(n+j,-Y*.356f,queen?.108f:.215f);
        }
        void ExitCourt(){
            if(ice!=null)Destroy(ice);
            ice=null;
            System.Array.Clear(courtParts,0,courtParts.Length);
            partner=null;courtClock=null;
            courtFrozen=pairedOnce=false;
            courtRime=0;
        }
        bool FindWarden(){
            if(gm==null)return false;
            int other=queen?CrownId:VeilId;
            if(partner==null || partner.gm!=gm || !partner.driven ||
               partner.actor==null || partner.actor.MonsterIndex!=other){
                partner=null;
                foreach(var enemy in gm.Enemies){
                    if(enemy==null||enemy.MonsterIndex!=other)continue;
                    BossArt art=enemy.GetComponent<BossArt>();
                    if(art==null||!art.driven||art.gm!=gm||art.actor!=enemy)continue;
                    partner=art;
                    break;
                }
            }
            if(partner==null || !partner.isActiveAndEnabled || partner.actor.HP==null ||
               !partner.actor.HP.IsAlive)return false;
            if(queen)courtClock=partner.courtClock;
            pairedOnce=true;
            return true;
        }
        void SealCourt(bool frozen){
            if(courtFrozen==frozen)return;
            courtFrozen=frozen;
            if(casting)Leave(false);
            StopRoute();
            Hold(frozen);
            wind=follow=strike=run=flinch=burst=ritual=0;
            extended=connected=deliver=false;
            anchored=0;
            if(frozen){
                iceFacing=body.rotation;
                warningRenderer.enabled=false;
                if(glints!=null)glints.enabled=false;
                if(voice!=null)voice.Stop();
            }else{
                stepLength=rest=queen?.42f:.32f;
                Cue(2,.46f,queen?1.38f:.79f);
            }
            for(int i=0;i<16;i++)if(courtParts[i]!=null)
                courtParts[i].sharedMaterial=frozen?ice:finish;
            UnityEngine.Debug.Log("[Ire] throne "+(frozen?"freeze ":"thaw ")+actor.MonsterIndex);
        }
        bool TickCourt(float dt,bool alive){
            bool paired=alive && FindWarden();
            bool playing=paired && !gm.IsSuspend && gm.LocalPlayer!=null &&
                         actor.DetectDistance>0 && partner.actor.DetectDistance>0;
            courtClock.Advance(Time.frameCount,Time.deltaTime,playing);
            if(!paired||courtClock.Stage!=2)sharedBeat=false;
            if(playing && !queen && lastCourtStage!=courtClock.Stage){
                lastCourtStage=courtClock.Stage;
                UnityEngine.Debug.Log("[Ire] throne window "+lastCourtStage);
            }
            // Cover a one-frame spawn skew. A missing companion can never
            // leave a solitary survivor waiting for a clock that cannot start.
            bool entering=queen && !pairedOnce && age<.8f;
            bool freeze=alive && (entering||courtClock.Frozen(queen,paired));
            SealCourt(freeze);
            if(gm!=null && !gm.IsSuspend)
                courtRime=Mathf.MoveTowards(courtRime,freeze?1:0,dt*(freeze?4.6f:2.9f));
            Transform seal=joints[queen?31:15];
            bool visible=alive && (freeze||courtRime>0);
            if(seal.gameObject.activeSelf!=visible)seal.gameObject.SetActive(visible);
            if(visible){
                float grow=Ease(courtRime);
                seal.localScale=V(.8f+.2f*grow,.04f+.96f*grow,.8f+.2f*grow);
                float split=freeze?Ease(1-courtClock.Remaining/.75f):1-grow;
                ice.color=Color.Lerp(new Color(.31f,.68f,.94f,1),Color.white,split);
                if(ice.HasProperty("_Emission"))
                    ice.SetColor("_Emission",new Color(.09f,.32f,.54f,1)+Color.white*(split*.48f));
                courtParts[15].sharedMaterial=ice;
            }
            if(!courtFrozen)return false;
            if(playing){
                var hero=gm.LocalPlayer;
                var view=hero.CameraMan;
                // Leave manual free-camera play alone. A lock held on the
                // outgoing actor follows the newly active one at the handoff.
                // Autoplay searches the camera lock before checking targetability.
                // Force updates its controller too, otherwise it can keep swinging
                // at the outgoing frozen warden until the next manual selection.
                if(view!=null && view.FocusedMonster==actor && PlayerHUD.Instance!=null)
                    view.SetTargetMonster(partner.actor,hero.UseAI);
            }
            Hold(true);
            body.rotation=iceFacing;
            last=actor.transform.position;
            oldHP=actor.HP.NormalizedHP;
            age+=dt;
            RestorePose();
            CourtPose();
            PaintAura(false);
            DrawAttackFX();
            return true;
        }
        void SeparateCourtHits(){
            if(partner==null||!partner.casting||partner.landed||partner.courtFrozen||
               !partner.driven||!partner.isActiveAndEnabled||partner.actor==null||
               partner.actor.HP==null||!partner.actor.HP.IsAlive)return;
            plan.warning=CourtClock.Separate(plan.warning,partner.plan.warning-partner.timer);
        }
    }
}
