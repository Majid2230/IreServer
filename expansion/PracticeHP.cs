using UnityEngine;

namespace Ire
{
    // Local character test option. The preference lives in the Android profile
    // and never changes the character record, item rolls or base HP table.
    public sealed class PracticeHP : MonoBehaviour
    {
        const long TestCharacter=10000L;
        const string Key="ire.solo.practice.hp.10000";
        static int state=-1;
        static int samples;
        GameMgr game;
        GUIStyle label;

        static bool Active {
            get {
                if(state<0)state=PlayerPrefs.GetString(Key,"on")=="on"?1:0;
                return state==1;
            }
        }

        static bool Eligible(GameMgr gm)
        {
            if(gm==null || gm is PrologueMgr || gm is NetMatchMgr || gm.LocalPlayer==null)return false;
            var web=WebController.Instance;
            return web!=null && web.character_sn==TestCharacter;
        }

        // Only PlayerController's normal damage call is routed here. The HP
        // component's suspended-hit path still plays effects, while the caller
        // retains hit stun, abnormal status, combat recording and HUD updates.
        // Fall recovery, scripted events and time limits use separate paths.
        // Part-release and stagger finishers normally call OnDie directly,
        // independently of the HP damage path. Preserve end-of-run handling.
        public static void Release(PlayerController who,Affect_Damage hit){
            var gm=Util.GetGameManager();
            if(Active && Eligible(gm) && gm.LocalPlayer==who && who.HP!=null && who.HP.IsAlive){
                if(who.HP.health<who.HP.maxHealth)who.HP.AddHP(who.HP.maxHealth-who.HP.health);
                Debug.Log("[Ire] Practice HP prevented a finisher");
                return;
            }
            who.OnDie(hit);
        }

        public static void Hit(HP hp,Affect_Damage hit,bool suspended,GameMgr gm)
        {
            bool protect=!suspended && Active && Eligible(gm) && gm.LocalPlayer.HP==hp && hp.IsAlive;
            hp.OnDamage(hit,suspended || protect);
            if(!protect)return;
            if(hp.health<hp.maxHealth)hp.AddHP(hp.maxHealth-hp.health);
            if(samples<3 && hit.GetPhysicalDamage()>0f){
                samples++;
                Debug.Log("[Ire] Practice HP absorbed "+hit.GetPhysicalDamage()+" remaining "+hp.health+"/"+hp.maxHealth);
            }
        }

        public static void Open(GameMgr gm)
        {
            if(gm.CurProcess!=GameMgr.GameProcess.Pause || !Eligible(gm))return;
            var ui=gm.GetComponent<PracticeHP>();
            if(ui==null)ui=gm.gameObject.AddComponent<PracticeHP>();
            ui.game=gm;
            ui.enabled=true;
        }

        public static bool Enabled { get {return Active;} }
        public static void Set(bool on){
            state=on?1:0;
            PlayerPrefs.SetString(Key,on?"on":"off");
            PlayerPrefs.Save();
            samples=0;
        }

        void OnGUI()
        {
            if(game==null || game.CurProcess!=GameMgr.GameProcess.Pause){
                enabled=false;
                return;
            }
            if(!Eligible(game) || PopupMgr.curPopup!=null)return;
            var hud=PlayerHUD.Instance;
            if(hud==null || hud.menu==null || !hud.menu.IsVisible)return;
            float w=Screen.width,h=Screen.height;
            Rect rect=new Rect(.023f*w,.035f*h,.275f*w,.087f*h);
            if(label==null){
                label=new GUIStyle(GUI.skin.label);
                label.alignment=TextAnchor.MiddleCenter;
                label.fontStyle=FontStyle.Bold;
                label.wordWrap=false;
                label.padding=new RectOffset(0,0,0,0);
            }
            label.fontSize=Mathf.Max(10,Mathf.RoundToInt(Mathf.Min(h*.040f,w*.028f)));
            bool on=Active;
            Color old=GUI.color;
            Color ink=on?new Color(.96f,.80f,.51f,1):new Color(.80f,.75f,.69f,1);
            GUI.color=ink;
            GUI.DrawTexture(rect,Texture2D.whiteTexture);
            GUI.color=on?new Color(.30f,.066f,.053f,1):new Color(.109f,.099f,.093f,1);
            GUI.DrawTexture(new Rect(rect.x+1,rect.y+1,rect.width-2,rect.height-2),Texture2D.whiteTexture);
            GUI.color=Color.white;
            label.normal.textColor=ink;
            bool flip=GUI.Button(rect,on?"Infinite HP   ON":"Infinite HP   OFF",label);
            GUI.color=old;
            if(!flip)return;
            Set(!on);
            HP hp=game.LocalPlayer.HP;
            if(!on && hp!=null && hp.IsAlive && hp.health<hp.maxHealth)hp.AddHP(hp.maxHealth-hp.health);
            Debug.Log("[Ire] Practice HP "+(on?"off":"on"));
        }
    }
}
