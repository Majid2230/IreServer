using UnityEngine;

namespace Ire {
    public sealed class RematchTiming : MonoBehaviour {
        Animator anim;
        int family,slot;
        float applied=1f;
        bool wasBlending;
        int attack;
        float previous;
        RiftDance dance;
        RematchBeat active;
        static bool Eligible(int id) {
            return (id>=183505&&id<=183593)||(id>=184012&&id<=184624&&id%10>=2);
        }
        public static void Bind(MonsterController who) {
            int id=who.MonsterIndex;
            var t=who.GetComponent<RematchTiming>();
            if(t!=null){t.ResetRate();t.enabled=false;}
            if(!Eligible(id))return;
            int kind=RematchScore.Family(id);
            if(kind==0||GameMgr.game_data==null||Gauntlet.Fighting())return;
            if(id>=184000){
                if(GameMgr.game_data.QuestLevel!=6 || GameMgr.game_data.Index!=20000+(id-184000)/10)return;
            }else if(EditionMap.RiftDepth(GameMgr.game_data.Index)<4)return;
            if(t==null)t=who.gameObject.AddComponent<RematchTiming>();
            t.attack=0; t.previous=0f; t.wasBlending=false;
            t.slot=id;
            t.family=kind;
            t.dance=who.GetComponent<RiftDance>();
            t.anim=null;
            t.enabled=true;
        }
        public static float Scale(MonsterController who) {
            if(who==null||!Eligible(who.MonsterIndex))return 1f;
            var t=who.GetComponent<RematchTiming>();
            return t!=null && t.enabled && t.slot==who.MonsterIndex?t.applied:1f;
        }
        public static void Step(MonsterController who) {
            if(!Eligible(who.MonsterIndex))return;
            var t=who.GetComponent<RematchTiming>();
            if(t!=null && t.enabled && t.slot==who.MonsterIndex)t.UpdateClock(who);
        }
        void UpdateClock(MonsterController who) {
            if(who.CharacterAnimation==null)return;
            if(anim==null)anim=who.CharacterAnimation.GetComponent<Animator>();
            if(anim==null)return;
            var game=Attire.CurrentGame;
            if(game==null||game.IsSuspend||!anim.isActiveAndEnabled||anim.speed<=0f||
               who.HP==null||!who.HP.IsAlive||who.IsPartAttacking||who.IsBackAttacking||
               who.Status==null||who.Status.IsGroggy||who.Status.IsAbnormalActivate(AbnormalType.Stun)||
               (anim.speed!=1f && anim.speed!=applied)) {
                ResetRate();return;
            }
            // Follow the incoming state as soon as Unity starts blending it.
            // In particular, a charge after a bite skips 0.52 s of its intro.
            bool blend=anim.IsInTransition(0);
            var state=blend?anim.GetNextAnimatorStateInfo(0):anim.GetCurrentAnimatorStateInfo(0);
            var plan=RematchScore.Plan(family,state.fullPathHash).ForActor(slot);
            if(slot<184000){
                plan=RiftScore.Shape(slot,state.fullPathHash,plan,dance!=null && dance.Enraged);
                bool sequence=dance!=null && dance.Chaining(state.fullPathHash);
                plan=RiftScore.Pace(slot,state.fullPathHash,plan,sequence,sequence && dance.Following);
            }
            float elapsed=state.normalizedTime*plan.Duration;
            if(attack!=state.fullPathHash || elapsed+.001f<previous || (blend&&!wasBlending)){
                active=plan.Enter(elapsed);
                attack=state.fullPathHash;
            }
            previous=elapsed;
            wasBlending=blend;
            plan=active;
            // Morgan keeps his quicker pursuit, while back-to-back contacts,
            // time on the ground and hit recovery retain native spacing.
            float rate=plan.Duration>0?plan.StepRate(elapsed,blend):
                (!blend&&(state.fullPathHash==Run||state.fullPathHash==Walk)?
                    (family==532?1.30f:RiftScore.Pursue(slot)?1.20f:1f):1f);
            if(anim.speed!=rate)anim.speed=rate;
            applied=rate;
        }
        static readonly int Run=Animator.StringToHash("Base Layer.Run");
        static readonly int Walk=Animator.StringToHash("Base Layer.Walk");
        void ResetRate(){
            if(anim!=null&&applied!=1f&&anim.speed==applied)anim.speed=1f;
            applied=1f;
        }
        void OnDisable(){ResetRate();}
    }
}
