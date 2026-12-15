using UnityEngine;
using Move=Ire.StrikePlan.Move;

namespace Ire
{
    public sealed partial class BossArt
    {
        CombatView lens;
        Exchange exchange;
        Fracture fracture;
        bool sharedBeat,pairedStrike;
        Vector3 courtCenter,courtAxis;

        void OpenExchange(){
            lens=CombatView.Enter(gm);
            if(lens!=null)SunChainView.Attach(gm,actor);

            exchange=new Exchange();
            fracture=new Fracture();
            sharedBeat=pairedStrike=false;
            if(prelude)return;
            if(design==2){
                ContactVolume(10,Z*.39f,.247f);
                ContactVolume(19,Z*.39f,.225f);
            }else if(design==1)ContactVolume(13,Z*.65f,.264f);
        }

        void TakeBlow(Affect_Damage hit){
            if(prelude||gm==null||gm.IsSuspend||gm.LocalPlayer==null||
               hit.Creator!=gm.LocalPlayer||hit.IsDot||hit.IsGuarded()||hit.IsEvaded()||
               actor.HP==null||actor.HP.maxHealth<=0||!(hit.GetPhysicalDamage()>0))return;
            exchange.Strike();
            Vector3 aim=hit.Creator.CachedTransform.position-body.position;
            aim.y=0;
            float lateral=BodyContact.Bearing(actor,Vector3.Dot(aim.normalized,body.right));
            int n=fracture.Strike(design,lateral,hit.GetPhysicalDamage()/actor.HP.maxHealth);
            if(n<0)return;
            if(design==2)joints[n==0?10:19].gameObject.SetActive(false);
            if(design==1)joints[13].gameObject.SetActive(false);
            if(design==8)joints[30].gameObject.SetActive(false);
            if(design==14)for(int j=3;j<=4;j++)joints[j].gameObject.SetActive(false);
            StopHazard();
            if(!trial.active&&casting)Leave(false);
            Cue(3,.89f,.62f);flinch=1;
            Journey.BreakPart(actor.MonsterIndex,n);
        }

        bool MissingHand(int side){
            return fracture!=null&&(design==1||design==2)&&fracture.Missing(side<0?0:1);
        }
        void ReadExchange(float dt,Vector3 delta){
            if(prelude||lens==null)return;
            exchange.Advance(dt,delta.magnitude,lens.Rolls);
            if(casting&&(!landed||timer-plan.warning<.27f)){
                if(plan.count>=2||trial.active||plan.count==1&&plan.zones[0].radius>=5.7f)
                    lens.Wide(.23f);
            }
            if(JointWindow())lens.Wide(.29f);
        }
        // The shared clock stops when a warden falls. Stage alone can
        // stay at two for the entire rest of a solo fight.
        bool JointWindow(){
            return design==12&&courtClock.Stage==2&&partner!=null&&partner.isActiveAndEnabled&&
                partner.courtClock==courtClock&&partner.actor!=null&&partner.actor.HP!=null&&
                partner.actor.HP.IsAlive&&partner.actor.DetectDistance>0;
        }

        // Both wardens keep their own decks. Rendezvous after their current
        // recoveries for one shared attack per joint window. Never abort a
        // parry, interrupt a transformation, or wait for a fallen companion.
        bool ReadyPair(){
            return !courtFrozen&&!casting&&rest<=0&&transition<=0&&!broken.Active&&
                groggyWeight<=0&&actor!=null&&actor.HP!=null&&actor.HP.IsAlive&&
                !actor.IsFalling&&!actor.IsPartAttacking&&!actor.IsBackAttacking&&
                actor.Status!=null&&!actor.Status.IsGroggy&&
                !actor.Status.IsAbnormalActivate(AbnormalType.Stun)&&
                !actor.Status.IsAbnormalActivate(AbnormalType.Explosion);
        }
        bool PairAttack(Vector3 target){
            if(!JointWindow()||sharedBeat||courtClock.Remaining<3.2f||partner.sharedBeat)return false;
            if(!ReadyPair()||!partner.ReadyPair()){
                if(courtClock.Remaining<6.2f)return false;
                StopRoute();return true;
            }
            var crown=queen?partner:this;
            var veil=queen?this:partner;
            Vector3 axis=target-crown.actor.CachedTransform.position;axis.y=0;
            if(axis.sqrMagnitude<.01f)axis=Z;
            Vector3 center=Util.GetGroundContact(target);
            crown.Together(center,axis.normalized);
            veil.Together(center,Vector3.Cross(Y,axis.normalized));
            return true;
        }
        void Together(Vector3 center,Vector3 axis){
            courtCenter=center;courtAxis=axis;
            pairedStrike=sharedBeat=true;
            StartBeat(queen?Move.CrossWind:Move.SplitSky,0,actor.CachedTransform.position,center);
        }
        void ModifyBeat(){
            if(trial.active||plan.beat!=0||extended||prelude)return;
            if(pairedStrike){
                Concert.Together(plan,queen,courtCenter,courtAxis);
                return;
            }
            if(turn<2||plan.beats>1||JointWindow())return;
            var response=exchange.Pick((plan.prey-plan.origin).magnitude);
            if(response==Exchange.Answer.None)return;
            Exchange.Shape(plan,response,design,queen,chapter);
            Cue(0,.37f,.66f);
        }
    }
}
