using UnityEngine;
using Move=Ire.StrikePlan.Move;

namespace Ire
{
    // These rooms keep their native controllers and quest spawners.
    // The ward never changes permanent defence or touches a shared status.
    public sealed class ReturnEncounter : MonoBehaviour
    {
        const int Morgan=183532,Mot=183548,Sword=183592,Spear=183593;
        int id,cycle;
        MonsterController owner,sword,spear;
        GameMgr gm;
        CombatView view;
        KnightWard ward;
        LineRenderer first,second,shield;
        Material lightMat;
        BossArt echo;
        float summon;

        public static void Attach(MonsterController actor){
            int index=actor.MonsterIndex;
            var r=actor.GetComponent<ReturnEncounter>();
            if(r!=null){r.Clear();r.enabled=false;}
            if(!CombatView.Return(index))return;
            var game=Util.GetGameManager();
            var lens=CombatView.Enter(game);
            if(lens==null)return;
            lens.rematch=true;
            if(index!=Morgan&&index!=Mot)return;
            if(r==null)r=actor.gameObject.AddComponent<ReturnEncounter>();
            r.owner=actor;r.gm=game;r.id=index;r.view=lens;
            r.summon=3.7f;r.cycle=0;r.ward=new KnightWard();r.enabled=true;
        }
        public static void Hit(MonsterController target,Affect_Damage hit){
            var game=Attire.CurrentGame;
            if(game==null||game.IsSuspend)return;
            int id=target.MonsterIndex;
            var lens=CombatView.ForGame(game);
            if(lens!=null)lens.Riposte(hit);
            if(id==Morgan){
                var pilot=target.GetComponent<ReturnEncounter>();
                if(pilot!=null&&pilot.isActiveAndEnabled&&pilot.ward.Shielded&&
                   pilot.Conducts(pilot.sword,Sword)&&pilot.Conducts(pilot.spear,Spear))
                    hit.DecreaseDamage(5200);
            }
        }
        public static void Interrupt(MonsterController knight,Affect_Damage hit){
            int n=knight.MonsterIndex;
            if(n!=Sword&&n!=Spear||hit.IsDot||hit.IsEvaded()||hit.IsGuarded()||
               !(hit.GetPhysicalDamage()>0))return;
            var game=Attire.CurrentGame;
            if(game==null||game.IsSuspend||hit.Creator!=game.LocalPlayer||game.Enemies==null)return;
            foreach(var m in game.Enemies){
                if(m==null||m.MonsterIndex!=Morgan)continue;
                var r=m.GetComponent<ReturnEncounter>();
                if(r!=null&&r.isActiveAndEnabled){r.ward.Interrupt();r.Hide();}
            }
        }
        bool Conducts(MonsterController k,int expected){
            return k!=null&&k.MonsterIndex==expected&&k.isActiveAndEnabled&&k.HP!=null&&
                k.HP.IsAlive&&!k.IsFalling&&k.Status!=null&&!k.Status.IsGroggy&&
                !k.Status.IsAbnormalActivate(AbnormalType.Stun)&&
                (k.CachedTransform.position-owner.CachedTransform.position).sqrMagnitude<121;
        }
        void Ward(float dt){
            if(gm.Enemies==null){Hide();return;}
            if(sword==null||spear==null)foreach(var m in gm.Enemies){
                if(m==null)continue;
                if(m.MonsterIndex==Sword)sword=m;
                if(m.MonsterIndex==Spear)spear=m;
            }
            if(lightMat==null){
                lightMat=CombatView.Glow();
                if(lightMat==null)return;
                first=CombatView.Ribbon(transform,lightMat,2,.065f,Color.white);
                second=CombatView.Ribbon(transform,lightMat,2,.065f,Color.white);
                shield=CombatView.Ribbon(transform,lightMat,33,.12f,Color.white);
                first.useWorldSpace=second.useWorldSpace=shield.useWorldSpace=true;
            }
            ward.Advance(dt,Conducts(sword,Sword),Conducts(spear,Spear));
            if(!ward.Linked){Hide();return;}
            first.enabled=second.enabled=shield.enabled=true;
            var chest=owner.CachedTransform.position+Vector3.up*1.23f;
            first.SetPosition(0,chest);first.SetPosition(1,sword.CachedTransform.position+Vector3.up);
            second.SetPosition(0,chest);second.SetPosition(1,spear.CachedTransform.position+Vector3.up);
            var c=ward.Shielded?new Color(.25f,.86f,1,.86f):new Color(1,.72f,.23f,.63f);
            first.SetColors(c,c);second.SetColors(c,c);shield.SetColors(c,c);
            for(int j=0;j<=32;j++){
                float a=j*.19634954f*ward.Charge+Time.time;
                shield.SetPosition(j,chest+new Vector3(Mathf.Cos(a),Mathf.Sin(a*2)*.16f,Mathf.Sin(a))*1.37f);
            }
        }
        internal static bool EchoLive(MonsterController actor){
            var r=actor.GetComponent<ReturnEncounter>();
            return r!=null && r.enabled && r.echo!=null;
        }
        void Summon(float dt){
            if(RiftDance.Busy(owner)){summon=Mathf.Max(1.8f,summon);return;}
            if(echo!=null){
                view.Wide(.26f);
                if(!echo.PlayEcho(dt,view))Dismiss();
                return;
            }
            summon-=dt;
            if(summon>0)return;
            var target=gm.LocalPlayer.CachedTransform.position;
            var forward=target-owner.CachedTransform.position;
            forward.y=0;
            if(forward.sqrMagnitude>196)return;
            if(forward.sqrMagnitude<.1f)forward=Vector3.forward;
            Vector3 side=Vector3.Cross(Vector3.up,forward.normalized);
            if(cycle%2==1)side=-side;
            NavMeshHit hit;
            if(!NavMesh.SamplePosition(target+side*3.45f, out hit,1.32f,-1)&&
               !NavMesh.SamplePosition(target-side*3.45f, out hit,1.32f,-1)||
               Mathf.Abs(hit.position.y-target.y)>1.25f){
                summon=.8f;return;
            }
            var go=new GameObject("Mot echo");
            go.layer=owner.gameObject.layer;
            echo=go.AddComponent<BossArt>();
            echo.enabled=false;
            echo.BeginEcho(owner,gm,cycle,hit.position,target);
            cycle++;
            summon=owner.HP.NormalizedHP<.4f?5.35f:7.1f;
        }
        void LateUpdate(){
            if(owner==null||owner.MonsterIndex!=id||gm==null){Clear();enabled=false;return;}
            if(owner.HP==null||!owner.HP.IsAlive||gm.LocalPlayer==null||
               gm.LocalPlayer.HP==null||!gm.LocalPlayer.HP.IsAlive){
                Hide();Dismiss();return;
            }
            if(gm.IsSuspend||Time.deltaTime<=0)return;
            if(owner.DetectDistance<=0){Hide();Dismiss();return;}
            float dt=Mathf.Min(.12f,Time.deltaTime);
            try{
                if(id==Mot){
                    if(owner.Status!=null&&owner.Status.IsGroggy){Dismiss();return;}
                    Summon(dt);
                }else if(id==Morgan)Ward(dt);
            }catch(System.Exception ex){
                Debug.LogWarning("[Ire] rematch "+id+" "+ex);Clear();enabled=false;
            }
        }
        void Hide(){
            // Breaking the visual link also ends its protection. Keep
            // any existing interruption timer, even across disengagement.
            if(ward!=null)ward.Advance(0,false,false);
            if(first!=null)first.enabled=false;
            if(second!=null)second.enabled=false;
            if(shield!=null)shield.enabled=false;
        }
        void Dismiss(){
            if(echo!=null){echo.gameObject.SetActive(false);Destroy(echo.gameObject);}
            echo=null;
        }
        void OnDisable(){Hide();Dismiss();}
        void OnDestroy(){Clear();}
        void Clear(){
            Dismiss();Hide();
            if(first!=null)Destroy(first.gameObject);
            if(second!=null)Destroy(second.gameObject);
            if(shield!=null)Destroy(shield.gameObject);
            if(lightMat!=null)Destroy(lightMat);
            lightMat=null;first=second=shield=null;sword=spear=null;
        }
    }

    public sealed partial class BossArt
    {
        // A temporary spectral body with one ranged cast. No controller,
        // HP, loot record, target lock, collision, or quest membership.
        internal void BeginEcho(MonsterController mot,GameMgr game,int cycle,Vector3 src,Vector3 target){
            actor=mot;gm=game;
            design=Concert.Form(cycle);
            rig=rigs[design];
            if(!Metal())throw new System.InvalidOperationException("No echo material");
            finish.color=new Color(.21f,.47f,.72f,1);
            if(finish.HasProperty("_Emission"))finish.SetColor("_Emission",new Color(.12f,.35f,.62f,1));
            transform.position=src;
            body=new GameObject("Apparition").transform;
            body.SetParent(transform,false);
            body.localScale=Vector3.one*(heights[design]/3.46f);
            Sculpt();
            OpenWarning();
            warningRenderer.transform.SetParent(transform,false);
            hand=cycle%2==0?1:-1;
            Concert.Echo(plan,design,src,target,hand);
            body.rotation=Quaternion.LookRotation(plan.forward);
            casting=true;landed=false;warningRenderer.enabled=false;
        }
        internal bool PlayEcho(float dt,CombatView view){
            var next=beatClock.Advance(dt,plan.warning,OnScreen());
            if(next==BeatClock.Event.Cancel)return false;
            age=timer=beatClock.Time;
            float ratio=Mathf.Clamp01(timer/plan.warning);
            wind=Mathf.Sin(ratio*2.65f);
            strike=1-Ease(Mathf.Abs(timer-plan.warning)/.21f);
            follow=Ease((timer-plan.warning)/.28f);
            body.localPosition=Y*(-1.76f*(1-Ease(timer/.39f))-1.94f*follow);
            RestorePose();Animate();ApplyPose();
            if(next==BeatClock.Event.Land){
                landed=true;
                PaintImpact();
                var feet=gm.LocalPlayer.CachedTransform.position;
                if(plan.Hits(feet))FloorHit(actor,gm.LocalPlayer,feet-plan.origin,plan.power,view);
            }
            if(landed)ImpactColor(strike,ratio,Mathf.Max(0,timer-plan.warning));
            return timer<plan.warning+plan.recovery;
        }
    }
}
