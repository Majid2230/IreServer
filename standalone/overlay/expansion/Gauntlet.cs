using System;
using System.Collections;
using BMNet;
using UnityEngine;

namespace Ire
{
    // One panel on the camp. NormalQuestMgr owns fights, rewards and exits.
    public sealed class Gauntlet : MonoBehaviour
    {
        static Gauntlet panel;
        static int mode;
        static bool returning;
        static InGameData mission;
        static int life,power,token,health,aura;
        static string caption;
        static Texture2D tokens;
        static string[] tab={"Boss Rush","Endless Abyss","Nightmare","NG+ March"};
        static string[] help={
            "Five pairs of bosses. Carry your health and two flasks through the whole run. Recover 10% between fights.",
            "Enemies grow stronger on every floor. Defeat a pair of bosses every fifth floor for a key. Defeat ends the run.",
            "Four changing maps. A new patrol, boss draw and curse in every room. Survive all four for Greater Amber and a key.",
            "Twelve chapters with new ambushes. Death keeps your checkpoint. Unlock Cinder, Tide and Dawn at chapters 4, 8 and 12."};
        static int[] art={19,11,17,20};
        static Color[] tones={Ink(0xff9979),Ink(0x89dfe7),Ink(0xd6aeff),Ink(0xffce7d)};
        static Color Ink(int c){return new Color32((byte)(c>>16),(byte)(c>>8),(byte)c,255);}
        bool visible,waiting,confirm;
        string warning="",map="";
        string[] card;
        GUIStyle label,button;
        int seq;
        float opening;
        public static bool Active(){return panel!=null&&panel.visible;}
        public static void Camp(CampMgr camp){
            if(camp==null)return;
            // The former arena button opens these four local modes directly.
            if(camp.arena!=null){
                camp.arena.IsEnabled=true;
            }
            if(camp.arenaCondition!=null)camp.arenaCondition.IsVisible=false;
            panel=camp.GetComponent<Gauntlet>();
            if(panel==null)panel=camp.gameObject.AddComponent<Gauntlet>();
            if(returning){
                returning=false;mission=null;
                panel.StartCoroutine(panel.Resume());
            }
        }
        IEnumerator Resume(){
            yield return new WaitForSeconds(.55f);
            if(!Active()&&PopupMgr.curPopup==null&&!Journey.Blocked())Open();
        }
        public static void OpenCamp(CampMgr camp){
            if(camp==null||camp.IsTutorial||PopupMgr.curPopup!=null||Journey.Blocked())return;
            Open();
        }
        public static void Open(){
            if(CampMgr.Instance==null||CampMgr.Instance.IsTutorial||Active())return;
            if(panel==null)Camp(CampMgr.Instance);
            panel.visible=true;
            panel.Refresh(0);
        }
        void Refresh(int tap){
            if(waiting)return;
            confirm=false;warning="";
            StartCoroutine(Request(tap));
        }
        IEnumerator Request(int tap){
            waiting=true;
            string packet="{\"pid\":91541,\"packet\":{\"profile\":\""+LocalServices.Profile()+
                "\",\"mode\":"+mode+",\"seq\":"+seq+",\"tap\":"+tap+"}}";
            using(var w=new WWW(LocalServices.Region,System.Text.Encoding.UTF8.GetBytes(packet))){
                float end=Time.realtimeSinceStartup+12;
                while(!w.isDone&&Time.realtimeSinceStartup<end)yield return null;
                try{
                    if(!w.isDone||!String.IsNullOrEmpty(w.error))throw new Exception("Route unavailable");
                    var parts=w.text.Split('|');
                    if(parts.Length!=21||int.Parse(parts[1])!=mode)throw new Exception("Invalid route");
                    seq=int.Parse(parts[0]);card=parts;
                    if(N(9)>0){
                        string name=Util.LocalizedNameString(card[9]);
                        map=String.IsNullOrEmpty(name)?"Map "+(N(9)-20000):String.Format(name,"").Trim();
                    }
                }catch(Exception e){
                    Debug.LogWarning("[Ire] "+e.Message);
                    card=null;warning="Could not read your routes. Check the local server.";
                }
            }
            waiting=false;
        }
        int N(int index){return int.Parse(card[index]);}
        void Fight(){
            if(Player.Instance.InvenMgr.IsMax){warning="Free an inventory slot at camp.";return;}
            if(!Util.IsClearedQuest(N(9),1)){warning="Clear this map in the campaign first.";return;}
            waiting=true;opening=Time.realtimeSinceStartup+30;
            WebController.Instance.CreateQuest(N(9),(byte)(41+mode),StartFight);
        }
        void StartFight(object data){
            var response=data as Res_CreateQuest;
            waiting=false;
            if(response==null||!visible||opening<=0){warning="Could not start this stage.";return;}
            opening=0;
            GameMgr.QuestData=SystemDataMgr.Instance.QuestMgr.Find(N(9),1);
            mission=GameMgr.game_data;
            mission.LimitTime=N(16);mission.RecoveryPotion=N(15);
            // The Challenge recovery uses HP's extra life. No paid popup or timer reset.
            mission.ReviveLimit=mission.RevivePotion=0;
            mission.EnableAutoFight=mission.eco=false;
            panelFloor=N(7);token=seq;life=N(12);power=N(13);health=N(14);aura=N(18);
            caption=tab[mode]+"   /   "+card[7]+"   /   "+card[10];
            returning=true;visible=false;
            GameMgr.response=response;
            // Bind before the first spawn. A rush may start below full life,
            // even when the first monster waits behind a distant trigger.
            var observer=new GameObject("March observer");
            DontDestroyOnLoad(observer);
            observer.AddComponent<GauntletBattle>().Configure(health,aura,caption);
            CampMgr.Instance.GoToGame();
        }
        public static bool Fighting(){
            return mission!=null&&GameMgr.game_data==mission;
        }
        public static string RouteName(){return Fighting()?caption:null;}
        // QuestHUD inherits the story objective from the host map. Preserve its
        // bonus objectives, which still award XP, but name the actual encounter.
        public static void Title(QuestHUD hud){
            if(!Fighting()||hud==null)return;
            if(hud.scene_name!=null)hud.scene_name.Text=caption;
            if(hud.titlePanel==null)return;
            foreach(dfControl control in hud.titlePanel.Controls){
                var label=control as dfLabel;
                if(label==null)continue;
                if(control.name=="Title")label.Text=caption;
                if(control.name=="Goal")label.Text=mode==0||mode==1&&panelFloor%5==0?
                    "Defeat both bosses":"Defeat the leaders";
            }
        }
        static int panelFloor;
        public static void Scale(MonsterController actor){
            if(!Fighting()||actor==null||actor.MonsterIndex<182100||actor.MonsterIndex>=182720)return;
            // Reset has just copied the actor's catalog row into this instance.
            if(actor.HP!=null)actor.HP.health=actor.HP.maxHealth=actor.HP.maxHealth*(life*.01f);
            var a=actor.Ability;
            if(a!=null){a.AttackPower*=power*.01f;a.ElementPower*=power*.01f;}
        }
        public static bool[] ResultFlags(bool[] source){
            if(!Fighting())return source;
            var result=new bool[46];
            if(source!=null)Array.Copy(source,result,Math.Min(5,source.Length));
            var gm=Util.GetGameManager();
            int hp=Mathf.Clamp(Mathf.RoundToInt(gm.LocalPlayer.HP.NormalizedHP*1000),1,1000);
            for(int j=0;j<31;j++)result[5+j]=(token&(1<<j))!=0;
            for(int j=0;j<10;j++)result[36+j]=(hp&(1<<j))!=0;
            return result;
        }
        void Update(){
            if(visible&&waiting&&opening>0&&Time.realtimeSinceStartup>opening){
                waiting=false;opening=0;warning="Start timed out. Return to camp and reconnect.";
            }
            if(visible&&!waiting&&Gamepad.BackKey()){
                if(confirm)confirm=false;
                else visible=false;
            }
        }
        static void Fill(float x,float y,float w,float h,Color c){
            GUI.color=c;GUI.DrawTexture(new Rect(x,y,w,h),Texture2D.whiteTexture);GUI.color=Color.white;
        }
        void Write(float x,float y,float w,float h,string value,int size,Color c){
            label.fontSize=size;label.normal.textColor=c;
            GUI.Label(new Rect(x,y,w,h),value,label);
        }
        bool Button(float x,float y,float w,float h,string value,bool hot,int size){
            var r=new Rect(x,y,w,h);
            Color edge=hot?tones[mode]:Ink(0x80614d);
            Fill(x,y,w,h,edge);Fill(x+2,y+2,w-4,h-4,hot?Ink(0x442c32):Ink(0x28202b));
            Write(x,y,w,h,value,size,hot?tones[mode]:Ink(0xf2e4cc));
            return !waiting&&GUI.Button(r,"",button);
        }
        void Draw(){
            var tone=tones[mode];
            var paper=Ink(0xf2e4cc);
            var quiet=Ink(0xc6bbad);
            Write(25,8,170,63,"SOLO   /   04",18,quiet);
            Write(197,7,566,64,"Challenges",36,paper);
            if(Button(796,12,138,56,"Camp",false,22)){visible=false;return;}
            for(int i=0;i<4;i++){
                if(Button(25+i*230,80,220,60,tab[i],mode==i,22)&&mode!=i){
                    mode=i;card=null;Refresh(0);return;
                }
            }
            if(waiting){Write(0,194,960,145,"Loading route...",26,tone);return;}
            if(card==null){
                Write(0,176,960,105,warning,23,paper);
                if(Button(305,310,350,72,"Reconnect",true,24))Refresh(0);
                return;
            }
            int icon=art[mode];
            Fill(25,154,267,298,Ink(0x231e29));
            if(tokens!=null)GUI.DrawTextureWithTexCoords(new Rect(54,169,208,208),tokens,
                new Rect((icon%8)/8f,(2-icon/8)/3f,.125f,1f/3f));
            Write(32,380,253,61,"Best   "+card[4]+"     /     "+(mode==1?"Pairs":"Wins")+"   "+card[5],20,paper);
            Fill(309,154,626,298,Ink(0x1c1922));
            bool run=N(7)>0;
            string title=run?(mode==1?"Floor ":mode==3?"Chapter ":"Stage ")+card[7]+(mode==1?"":" / "+card[8])+"    "+card[10]:card[3];
            Write(316,157,612,58,title,28,tone);
            if(run){
                Write(315,210,613,47,map+"   /   "+card[11],19,paper);
                Write(315,254,613,34,"Enemy HP "+card[12]+"%   /   Attack "+card[13]+"%   /   "+card[16]+"s",20,quiet);
                Write(315,292,613,34,"HP "+(N(14)/10)+"%   /   "+card[15]+" flasks   /   1 revive at 50% HP",19,paper);
                Write(315,329,613,49,card[17],19,tone);
            }else{
                Write(345,213,555,125,help[mode],23,paper);
                Write(320,337,603,41,"Solo   /   Level 100+   /   1 half-HP revive per fight",19,quiet);
            }
            Write(312,375,620,71,warning!=""?warning:confirm?"Retire this run and keep your rewards?":card[6],21,tone);
            if(N(20)>0){
                if(Button(25,471,405,72,"Aura  /  "+card[19],false,18))Refresh(3);
            }else Write(25,467,405,80,"Unlock auras in NG+ March",21,quiet);
            if(N(2)==0)return;
            if(run&&Button(449,471,167,72,confirm?"Keep run":"Retire",false,21))confirm=!confirm;
            if(Button(run?634:449,471,run?301:486,72,confirm?"Confirm retirement":run?"Enter battle":"Begin route",true,24)){
                if(confirm)Refresh(2);
                else if(run)Fight();
                else Refresh(1);
            }
        }
        void OnGUI(){
            if(!visible)return;
            if(label==null){
                label=new GUIStyle(GUI.skin.label);label.fontStyle=FontStyle.Bold;label.wordWrap=true;
                label.alignment=TextAnchor.MiddleCenter;label.padding=new RectOffset(0,0,0,0);
                button=new GUIStyle();
            }
            if(tokens==null)using(var stream=typeof(Gauntlet).Assembly.GetManifestResourceStream("Ire.Tokens.png")){
                if(stream!=null){
                    tokens=new Texture2D(2,2,TextureFormat.RGBA32,false);
                    tokens.LoadImage(new System.IO.BinaryReader(stream).ReadBytes((int)stream.Length));
                    tokens.filterMode=FilterMode.Point;
                }
            }
            var old=GUI.matrix;var tint=GUI.color;int depth=GUI.depth;
            GUI.depth=-5100;
            Fill(0,0,Screen.width,Screen.height,Ink(0x110f17));
            float scale=Mathf.Min(Screen.width/960f,Screen.height/570f);
            GUI.matrix=Matrix4x4.TRS(new Vector3((Screen.width-960*scale)/2,(Screen.height-570*scale)/2,0),
                Quaternion.identity,new Vector3(scale,scale,1));
            Draw();
            GUI.matrix=old;GUI.color=tint;GUI.depth=depth;
        }
    }
}
