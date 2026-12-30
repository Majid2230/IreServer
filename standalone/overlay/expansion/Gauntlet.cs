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
        static int token,health,aura;
        static string caption;
        static Texture2D tokens;
        static string[] tab={"Boss Rush","Endless Abyss","Nightmare","NG+ March"};
        static readonly string[] help={
            "Carry HP and flasks. Recover 15% per win. Refill and save at 5 and 10.",
            "Defeat waves. Bosses every fifth floor. After 15, keep climbing for supplies.",
            "Read the arena rules before entering. Defeat ends this run.",
            "Clear patrols and ambushes. Auras at 4, 8 and 12. Every stage saves."};
        static readonly string[] exclusive={"Executioner's Ring","Abyssal Necklace","Nightmare Bracelet","Wanderer's Cloak"};
        float readTime;
        bool details;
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
                    if(parts.Length!=42||int.Parse(parts[1])!=mode)throw new Exception("Invalid route");
                    seq=int.Parse(parts[0]);card=parts;readTime=Time.realtimeSinceStartup;
                    Player.Instance.Gem=N(36);map="";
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
            panelFloor=N(7);token=seq;health=N(14);aura=N(18);
            caption=tab[mode]+"   /   "+card[7]+"   /   "+card[10];
            returning=true;visible=false;
            GameMgr.response=response;
            // Bind before the first spawn. A rush may start below full life,
            // even when the first monster waits behind a distant trigger.
            var observer=new GameObject("March observer");
            DontDestroyOnLoad(observer);
            observer.AddComponent<GauntletBattle>().Configure(health,aura,caption);
            observer.AddComponent<TrialArena>().Setup(card);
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
                if(control.name=="Title")label.Text=caption.Length>43?tab[mode]+"   /   "+panelFloor:caption;
                if(control.name=="Goal")label.Text=mode==1&&panelFloor>=15&&panelFloor%5==0?"Defeat all three champions":mode==0||mode==1&&panelFloor%5==0?
                    "Defeat both bosses":"Defeat the leaders";
            }
        }
        static int panelFloor;
        public static void Scale(MonsterController actor){
            if(Fighting()&&actor!=null)TrialArena.Scale(actor);
        }
        public static bool[] ResultFlags(bool[] source){
            if(!Fighting())return source;
            var result=new bool[46];
            if(source!=null)Array.Copy(source,result,Math.Min(5,source.Length));
            var gm=Util.GetGameManager();
            int hp=Mathf.Clamp(Mathf.RoundToInt(gm.LocalPlayer.HP.NormalizedHP*1000),1,1000);
            result[35]=TrialArena.Caught;
            for(int j=0;j<30;j++)result[5+j]=(token&(1<<j))!=0;
            for(int j=0;j<10;j++)result[36+j]=(hp&(1<<j))!=0;
            return result;
        }
        void Update(){
            if(visible&&!waiting&&card!=null&&N(21)>0&&Seconds()==0)Refresh(0);
            if(visible&&waiting&&opening>0&&Time.realtimeSinceStartup>opening){
                waiting=false;opening=0;warning="Start timed out. Return to camp and reconnect.";
            }
            if(visible&&!waiting&&Gamepad.BackKey()){
                if(details)details=false;
                else if(confirm)confirm=false;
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
        int Seconds(){
            return Mathf.Max(0,N(21)-Mathf.FloorToInt(Time.realtimeSinceStartup-readTime));
        }
        string Countdown(){
            int t=Seconds();
            return t==0?"Finishing previous rotation":String.Format("Refresh in {0:00}h {1:00}m {2:00}s",t/3600,t/60%60,t%60);
        }
        static string Cash(int n){return n.ToString("#,0");}
        void Draw(){
            var tone=tones[mode];var paper=Ink(0xf4e6d1);var quiet=Ink(0xcbb39c);
            var gold=Ink(0xffd179);
            Fill(0,0,960,64,Ink(0x191518));
            Write(20,2,211,60,"Challenges",30,paper);
            if(card!=null){
                Write(233,4,290,56,Countdown(),20,quiet);
                Write(527,4,248,56,Cash(N(40))+" / 5,000 gems",21,gold);
            }
            if(Button(807,8,127,48,"Camp",false,22)){visible=false;details=false;return;}
            for(int i=0;i<4;i++){
                if(Button(24+i*230,74,221,54,tab[i],mode==i,22)&&mode!=i){
                    mode=i;details=false;card=null;Refresh(0);return;
                }
            }
            if(waiting){Write(0,194,960,145,"Loading route...",26,tone);return;}
            if(card==null){
                Write(0,176,960,105,warning,23,paper);
                if(Button(305,310,350,72,"Reconnect",true,24))Refresh(0);
                return;
            }
            int stage=N(38),paid=N(37);
            string tier=stage<=5?"Medium":stage<=10?"Endgame":stage<=15?"Extreme":"Endless";
            bool run=N(7)>0;
            Fill(24,141,248,301,Ink(0x211d20));
            Fill(284,141,651,301,Ink(0x1b181c));
            if(tokens!=null){
                int icon=art[mode];
                GUI.DrawTextureWithTexCoords(new Rect(92,150,112,112),tokens,
                    new Rect((icon%8)/8f,(2-icon/8)/3f,.125f,1f/3f));
            }
            Write(30,261,236,37,tier+"   /   "+stage+(mode==1?"":" of 15"),22,tone);
            for(int i=0;i<15;i++){
                int x=41+14*i+4*(i/5);
                Fill(x,305,10,12,(paid&(1<<i))!=0?gold:i==stage-1?tone:Ink(0x554143));
            }
            Write(29,320,238,34,"Best "+card[4]+"    /    "+(mode==1?"Pairs ":"Wins ")+card[5],17,quiet);
            Write(35,356,226,80,help[mode],17,paper);
            if(details){
                Write(294,151,631,35,"First clear per rotation",25,gold);
                Write(298,191,620,84,"5     200 gems + Normal S+ weapon or armour box\n10     350 gems + 10 Memory IV + 3 Refined Amber\n15     700 gems + 10 V, 5 VI and 2 VII Memories",19,paper);
                Write(298,280,620,38,exclusive[mode]+"   /   "+card[39]+" of 10 final attempts",21,tone);
                Write(299,318,618,53,"5% on stage 10, 15% on stage 15. Guaranteed on the tenth final attempt without a drop.",17,quiet);
                Write(302,372,610,63,"The displayed reward is locked. Repeats pay 20% gold and XP. One free revive at 50% HP each battle.",18,paper);
            }else{
                Write(295,145,629,42,card[10],card[10].Length>42?20:25,paper);
                Write(294,184,631,36,"Weak to   "+card[24],card[24].Length>42?16:19,tone);
                Write(294,221,631,78,card[11],19,paper);
                Write(294,300,631,33,(run?map+"    /    ":"")+N(14)/10+"% HP    /    "+N(15)+" flasks    /    1 revive at 50%",17,quiet);
                Fill(304,337,611,1,Ink(0x705546));
                string prize=Cash(N(25))+" gold     "+Cash(N(26))+" XP"+(N(27)>0?"     "+card[27]+" gems":"");
                Write(291,340,637,38,(N(28)==0?"Repeat     ":"")+prize,21,gold);
                string loot=card[17];
                if((N(22)&(1<<19))!=0&&N(28)>0)loot+="   ·   Courier +2 Refined Amber";
                Write(298,375,620,61,loot,loot.Length>64?16:19,gold);
            }
            Write(25,442,910,34,warning!=""?warning:confirm?"Retire and restart from 1? Earned rewards stay claimed.":card[6],18,tone);
            if(Button(24,479,158,60,details?"Encounter":"Rewards",false,19))details=!details;
            if(N(20)>0){
                if(Button(192,479,297,60,card[19],false,17))Refresh(3);
            }else Write(191,478,298,62,"Auras unlock in NG+ March",17,quiet);
            if(run&&Button(499,479,139,60,confirm?"Cancel":"Retire",false,19))confirm=!confirm;
            if((N(2)!=0||confirm)&&Button(run?648:499,479,run?287:436,60,confirm?"Confirm retirement":run?"Enter battle":"Begin route",true,22)){
                details=false;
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
