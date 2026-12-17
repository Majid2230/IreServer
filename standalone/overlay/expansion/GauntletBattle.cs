using UnityEngine;

namespace Ire
{
    public sealed class GauntletBattle : MonoBehaviour
    {
        int health,aura;
        string caption;
        bool started,spent,pending,finished;
        float downTime;
        static GauntletBattle current;
        InGameData mission;
        GameMgr game;
        Material glow;
        LineRenderer[] arcs;
        public void Configure(int hp,int color,string name){
            health=hp;aura=color;caption=name;
            mission=GameMgr.game_data;
            current=this;
        }
        bool Active(){
            return current==this && mission==GameMgr.game_data && Gauntlet.Fighting();
        }
        // Called only on the native lethal-damage branch. Leave an unused
        // skill-30 life intact, including its original recovery amount.
        public static void Arm(HP hp,ref float extra){
            var battle=current;
            if(battle==null || battle.spent || extra>0f || hp.health>0f ||
               hp.maxHealth<=0f || !battle.Active())return;
            var gm=Attire.CurrentGame as NormalQuestMgr;
            if(gm==null || gm.IsSuspend || gm.CurProcess!=GameMgr.GameProcess.Play ||
               gm.LocalPlayer==null || gm.LocalPlayer.HP!=hp)return;
            battle.spent=battle.pending=true;
            extra=hp.maxHealth*.5f;
        }
        public static void Recovered(HP hp){
            var battle=current;
            if(battle==null || !battle.pending || !battle.Active())return;
            var gm=Attire.CurrentGame as NormalQuestMgr;
            if(gm==null || gm.LocalPlayer==null || gm.LocalPlayer.HP!=hp)return;
            battle.pending=false;
            // Use the game's timed protection against the rest of a combo.
            hp.Invincible(1.5f);
            var hud=PlayerHUD.Instance as QuestHUD;
            if(hud!=null)hud.AddToast("Revived at 50% HP");
        }
        void Begin(PlayerController hero){
            started=true;
            var hp=hero.HP;
            if(health<1000)hp.health=Mathf.Max(1,Mathf.Min(hp.health,hp.maxHealth*(health*.001f)));
            var hud=PlayerHUD.Instance as QuestHUD;
            if(hud!=null){
                hud.AddToast(caption);
                if(hud.scene_name!=null)hud.scene_name.Text=caption;
            }
            if(aura==0)return;
            glow=CombatView.Glow();
            if(glow==null)return;
            Color hue=aura==1?new Color(1,.38f,.15f,.86f):aura==2?new Color(.23f,.84f,1,.85f):new Color(1,.82f,.27f,.85f);
            arcs=new LineRenderer[aura+1];
            for(int i=0;i<arcs.Length;i++){
                var line=arcs[i]=CombatView.Ribbon(transform,glow,21,.034f,hue);
                line.SetWidth(.006f,.048f);
                for(int j=0;j<=20;j++){
                    float angle=(i+j*.035f)*Mathf.PI*2/arcs.Length;
                    float r=.49f+.09f*Mathf.Sin(j*.314159f);
                    line.SetPosition(j,new Vector3(r*Mathf.Cos(angle),.08f+.08f*j/20,r*Mathf.Sin(angle)));
                }
            }
        }
        void Update(){
            if(!Active()){Destroy(gameObject);return;}
            if(game==null)game=Util.GetGameManager() as NormalQuestMgr;
            if(game==null)return;
            var hero=game.LocalPlayer;
            var hp=hero==null?null:hero.HP;
            // If the last leader dies on the same hit, WaitEnd no longer
            // accepts EndPlayerDie. Resolve a dead hero before SuccessQuest
            // can pack a positive carry-over or dereference a despawned hero.
            if(!finished && game.CurProcess==GameMgr.GameProcess.WaitEnd &&
               (hp!=null ? !hp.IsAlive : downTime>0f)){
                finished=true;
                game.FailQuest();
                return;
            }
            if(!finished && game.CurProcess==GameMgr.GameProcess.Play){
                if(hp!=null && hp.IsAlive){
                    downTime=0;
                    if(!started)Begin(hero);
                }else if(hp!=null || started){
                    // CheckTime exits at zero HP. EndPlayerDie normally runs
                    // from PlayerController.OnEnd after decay. Recover only
                    // if that callback was lost, including a despawned hero.
                    downTime+=Mathf.Min(.5f,Time.unscaledDeltaTime);
                    if(downTime>=9f){
                        finished=true;
                        game.EndPlayerDie();
                    }
                }
            }
            if(arcs!=null && hero!=null){
                transform.position=game.LocalPlayer.transform.position;
                transform.rotation=Quaternion.Euler(0,Time.time*(aura==2?-47:47),0);
            }
            // Never send a campaign Retry/Next packet from a route payout.
            var win=PopupMgr.curPopup as QuestSuccess;
            if(win!=null){win.retry.IsEnabled=false;win.next.IsEnabled=false;}
            var fail=PopupMgr.curPopup as QuestFail;
            if(fail!=null)fail.retry.IsEnabled=false;
        }
        void OnDestroy(){
            if(current==this)current=null;
            if(glow!=null)Destroy(glow);
        }
    }
}
