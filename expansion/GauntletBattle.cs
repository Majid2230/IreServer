using UnityEngine;

namespace Ire
{
    public sealed class GauntletBattle : MonoBehaviour
    {
        int health,aura;
        string caption;
        bool started;
        GameMgr game;
        Material glow;
        LineRenderer[] arcs;
        public void Configure(int hp,int color,string name){
            health=hp;aura=color;caption=name;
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
            if(!Gauntlet.Fighting()){Destroy(gameObject);return;}
            if(game==null)game=Util.GetGameManager() as NormalQuestMgr;
            if(game==null||game.LocalPlayer==null)return;
            if(!started&&game.CurProcess==GameMgr.GameProcess.Play&&game.LocalPlayer.HP!=null)Begin(game.LocalPlayer);
            if(arcs!=null){
                transform.position=game.LocalPlayer.transform.position;
                transform.rotation=Quaternion.Euler(0,Time.time*(aura==2?-47:47),0);
            }
            // Never send a campaign Retry/Next packet from a route payout.
            var win=PopupMgr.curPopup as QuestSuccess;
            if(win!=null){win.retry.IsEnabled=false;win.next.IsEnabled=false;}
            var fail=PopupMgr.curPopup as QuestFail;
            if(fail!=null)fail.retry.IsEnabled=false;
        }
        void OnDestroy(){if(glow!=null)Destroy(glow);}
    }
}
