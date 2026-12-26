using UnityEngine;

namespace Ire {
    // Temporarily borrow an idle controller. The stock animator delivers
    // movement, contact, projectile, audio and trail events. Never replay a
    // damage event, attach a second hitbox or steer a committed attack.
    public sealed class RiftDance : MonoBehaviour {
        MonsterController actor;
        Animator anim;
        int id,card,remaining,last,expected;
        bool borrowed,seen,transition;
        float cooldown,age;
        RematchBeat beat;
        Material glow;
        LineRenderer left,right;
        bool tried;
        public bool Following {get;private set;}
        public bool Chaining(int state){return borrowed && !transition && expected==state;}
        public bool Enraged {get;private set;}

        public static void Bind(MonsterController who){
            var d=who.GetComponent<RiftDance>();
            if(d!=null){d.Clear();d.enabled=false;}
            var q=GameMgr.game_data;
            if(q==null||!RiftPatterns.Match(who.MonsterIndex,q.Index)||Gauntlet.Fighting())return;
            if(d==null)d=who.gameObject.AddComponent<RiftDance>();
            d.id=who.MonsterIndex;d.card=q.Index;d.actor=who;d.cooldown=d.id==183548?2.25f:4;
            d.enabled=true;
        }
        public static bool Protected(MoveController who){
            var m=who as MonsterController;
            if(m==null||!RiftPatterns.HasPhase(m.MonsterIndex))return false;
            var d=m.GetComponent<RiftDance>();
            return d!=null && d.actor==m && d.id==m.MonsterIndex && d.transition &&
                d.isActiveAndEnabled && m.HP!=null && m.HP.IsAlive;
        }
        public static bool Busy(MonsterController who){
            var d=who.GetComponent<RiftDance>();
            return d!=null&&d.isActiveAndEnabled&&d.borrowed;
        }
        void Release(){
            bool resume=borrowed;
            if(resume && !transition && expected!=RiftPatterns.Wake)cooldown=Mathf.Max(3.25f,cooldown);
            Following=borrowed=transition=seen=false;remaining=expected=0; age=0;
            if(resume && actor!=null && actor.MonsterIndex==id && actor.isActiveAndEnabled &&
               actor.HP!=null && actor.HP.IsAlive && actor.behaviorTree!=null && actor.behaviorTree.IsPaused)
                actor.behaviorTree.resumeBehavior(false);
        }
        void Clear(){
            Release();
            if(left!=null)Destroy(left.gameObject);
            if(right!=null)Destroy(right.gameObject);
            if(glow!=null)Destroy(glow);
            actor=null;anim=null;left=right=null;glow=null;tried=Enraged=false;last=0;
        }
        void OnDisable(){Clear();}
        void Aura(){
            if(!tried){
                tried=true;glow=CombatView.Glow();
                if(glow==null)return;
                left=CombatView.Ribbon(transform,glow,16,.088f,Color.red);
                right=CombatView.Ribbon(transform,glow,16,.088f,Color.red);
                left.useWorldSpace=right.useWorldSpace=true;
            }
            if(left==null||right==null)return;
            float height=id==183511?2.35f:id==183512?3.6f:3f;
            float time=Time.time*(transition?4.8f:2.4f);
            Color hot=new Color(1,.086f,.018f,transition?.96f:.51f);
            Color cold=new Color(.78f,0,0,0);
            left.SetColors(cold,hot);right.SetColors(cold,hot);
            Vector3 center=actor.CachedTransform.position;
            for(int j=0;j<16;j++){
                float v=j/15f, a=time+v*2.15f;
                float r=height*(.29f+.053f*Mathf.Sin(time*2+v))*(transition?1.25f:1);
                Vector3 offset=new Vector3(Mathf.Cos(a)*r,0,Mathf.Sin(a)*r);
                Vector3 p=center+Vector3.up*(height*(.08f+.52f*v+.05f*Mathf.Sin(a*2)));
                left.SetPosition(j,p+offset);right.SetPosition(j,p-offset);
            }
        }
        void StartClip(int state,Vector3 face){
            actor.commandQueue.Clear();
            actor.CharacterAnimation.ClearAll();
            if(face.sqrMagnitude>.01f)actor.CachedTransform.rotation=Quaternion.LookRotation(face);
            expected=state;age=0;seen=false;
            beat=RiftPatterns.Timing(id,state,Enraged);
            // A short crossfade ends before even Mot's initial teleport.
            // The non-damaging transition rejoins its own Idle automatically.
            if(transition)anim.CrossFade(state,.05f,0,id==183512?.31f:.10f);
            else {
                float seconds=id==183548?.045f:.115f;
                float source=Mathf.Max(.25f,anim.GetCurrentAnimatorStateInfo(0).length);
                anim.CrossFade(state,seconds/source,0,0f);
            }
        }
        void EndTransition(){
            transition=false;Enraged=true;cooldown=.32f;
            Debug.Log("[Ire] Rift phase 2 "+id);
            Release();
        }
        void LateUpdate(){
            try {Tick();}
            catch(System.Exception ex){
                Debug.LogWarning("[Ire] Rift sequence "+id+" "+ex);
                enabled=false;
            }
        }
        void Tick(){
            var q=GameMgr.game_data;
            if(q==null||q.Index!=card||actor==null||actor.MonsterIndex!=id||
               actor.HP==null||!actor.HP.IsAlive){enabled=false;return;}
            var gm=Attire.CurrentGame;
            if(gm==null||gm.IsSuspend||Time.deltaTime<=0)return;
            if(!(gm is TimeCrackMgr || (id==183548 && gm is GuildRaidMgr))||
               gm.CurProcess!=GameMgr.GameProcess.Play||actor.DetectDistance<=0||
               gm.LocalPlayer==null||gm.LocalPlayer.HP==null||!gm.LocalPlayer.HP.IsAlive||
               actor.CharacterAnimation==null||actor.behaviorTree==null){
                Release();return;
            }
            if(anim==null)anim=actor.CharacterAnimation.GetComponent<Animator>();
            if(transition||Enraged)Aura();
            if(anim==null||!anim.isActiveAndEnabled||actor.Status==null||
               actor.IsFalling||actor.IsPartAttacking||actor.IsBackAttacking||actor.Status.IsGroggy||
               actor.Status.IsAbnormalActivate(AbnormalType.Stun)||
               actor.Status.IsAbnormalActivate(AbnormalType.Explosion)){
                if(borrowed){cooldown=2.5f;Release();}
                return;
            }
            float dt=Time.deltaTime;
            cooldown-=dt;
            Vector3 face=gm.LocalPlayer.CachedTransform.position-actor.CachedTransform.position;
            face.y=0;
            bool blend=anim.IsInTransition(0);
            var state=anim.GetCurrentAnimatorStateInfo(0);
            if(borrowed){
                age+=dt;
                if(!actor.behaviorTree.IsPaused || age>(transition?5.1f:beat.Duration*2+.65f)){
                    // Failure to enter a state must never strand AI or immunity.
                    cooldown=2;Release();return;
                }
                if(state.fullPathHash!=expected){
                    if(!seen && age<.48f && (!blend||anim.GetNextAnimatorStateInfo(0).fullPathHash==expected))return;
                    if(transition && seen && actor.CharacterAnimation.IsNeutral())EndTransition();
                    else {cooldown=Mathf.Max(cooldown,2);Release();}
                    return;
                }
                seen=true;
                if(transition){
                    if(blend||state.normalizedTime>=.998f)EndTransition();
                    return;
                }
                // Don't cut active frames or interrupt a native exit. Let
                // the finisher recover in full for a punish opportunity.
                if(blend){Release();return;}
                if(remaining!=0 && state.normalizedTime*beat.Duration>=beat.RecoverAt+.03f){
                    if(face.sqrMagnitude>144||!gm.LocalPlayer.IsTargetable()){Release();return;}
                    Following=true;
                    StartClip(RiftPatterns.Next(id,ref remaining),face);
                }
                return;
            }
            bool change=RiftPatterns.HasPhase(id)&&!Enraged;
            if(change ? actor.HP.NormalizedHP>.55f : cooldown>0)return;
            if(blend||anim.speed<=0||!actor.CharacterAnimation.IsNeutral()||actor.behaviorTree.IsPaused||
               !gm.LocalPlayer.IsTargetable() || (id==183548&&ReturnEncounter.EchoLive(actor)))return;
            if(!change && face.sqrMagnitude>(id==183548?144:id==183547?81:49))return;
            borrowed=true;
            actor.behaviorTree.pauseBehavior(true);
            if(change){
                transition=true;
                StartClip(RiftPatterns.Wake,face);
                return;
            }
            last=remaining=RiftPatterns.Choose(id,last,Random.Range(0,6));
            Debug.Log("[Ire] Rift chain "+id+" "+last);
            cooldown=Random.Range(5f,8f);
            StartClip(RiftPatterns.Next(id,ref remaining),face);
        }
    }
}
