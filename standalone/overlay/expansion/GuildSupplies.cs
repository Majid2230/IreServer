using System;
using System.Collections;
using UnityEngine;

namespace Ire {
    // The native guild button is retained. Only the obsolete one-level popup is replaced.
    public sealed class GuildSupplies : MonoBehaviour {
        static GuildSupplies current;
        static float guard;
        static readonly Color gold = new Color(.96f,.76f,.40f), text = new Color(.97f,.92f,.83f),
            ready = new Color(.46f,.87f,.75f), dim = new Color(.71f,.66f,.59f),
            edge = new Color(.33f,.26f,.19f), ink = new Color(.068f,.061f,.061f),
            panel = new Color(.115f,.10f,.089f), warn = new Color(1f,.60f,.46f);
        GuildInfoTabControl source;
        GUIStyle label,button;
        bool open,busy,levels,sync;
        int page,level,claimed,wait;
        long character;
        float received;
        string error="",status="";
        string[] state;
        public static bool Blocked(){
            return (current!=null && current.open) || Time.realtimeSinceStartup<guard;
        }
        public static void Boost(GuildInfoTabControl tab){
            // The shipping Guild scene has two ComingSoon labels. Leave the hidden timer alone.
            if(tab==null || GuildGUI.Instance==null || GuildGUI.Instance.Guild==null)return;
            Transform t=tab.transform.Find("GuildBuff/ComingSoon");
            if(t==null)return;
            dfLabel boost=t.GetComponent<dfLabel>();
            if(boost!=null)boost.Text="Guild Lv "+GuildGUI.Instance.Guild.guild_lev+"   /   Daily gold bonus";
        }
        public static void Open(GuildInfoTabControl source){
            if(Blocked() || source==null || WebController.Instance==null) return;
            var ui=source.GetComponent<GuildSupplies>();
            if(ui==null) ui=source.gameObject.AddComponent<GuildSupplies>();
            current=ui;
            ui.character=WebController.Instance.character_sn;
            ui.source=source;ui.useGUILayout=false;
            ui.open=true;ui.levels=false;ui.page=-1;ui.state=null;
            ui.Request(0);
        }
        void OnDisable(){
            open=false;busy=false;
            StopAllCoroutines();
        }
        void Close(){
            if(busy)return;
            open=false;
            guard=Time.realtimeSinceStartup+.25f;
        }
        void Update(){
            if(!open || busy)return;
            if(Gamepad.BackKey()){Close();return;}
            if(error=="" && wait>0 && Remaining()==0)Request(0);
        }
        void OnApplicationPause(bool paused){
            if(!paused && open && !busy)Request(0);
        }
        int Remaining(){
            return Math.Max(0,wait-(int)(Time.realtimeSinceStartup-received));
        }
        void Request(int action){
            if(busy)return;
            error="";busy=true;
            status=action==0?"Checking supplies...":"Collecting supplies...";
            string packet="{\"pid\":91550,\"packet\":{\"profile\":\""+LocalServices.Profile()+
                "\",\"character\":"+character+",\"action\":"+action+
                ",\"revision\":"+(action==0?"0":state[1])+"}}";
            if(action!=0)sync=true;
            StartCoroutine(Submit(packet));
        }
        int N(int index){return int.Parse(state[index]);}
        string Amount(int index){return long.Parse(state[index]).ToString("N0");}
        void Bind(string[] data){
            state=data;
            level=N(2);wait=N(9);claimed=N(11);
            if(page<0)page=Math.Min(4,claimed/30);
            received=Time.realtimeSinceStartup;
            var guild=GuildGUI.Instance.Guild;
            guild.guild_lev=N(3);guild.coin=N(7);guild.fame=long.Parse(state[8]);guild.reward_level=N(10);
            Boost(source);
            source.guildCoin.Text=Amount(7)+" / 10,000";
            source.guildPoint.Text="("+Amount(8)+")";
            if(sync){
                var p=Player.Instance;
                p.Gold=N(12);p.Gem=N(13);
                CampMgr.Instance.SetPlayerData();
            }
        }
        IEnumerator Submit(string packet){
            float deadline=Time.realtimeSinceStartup+25f;
            string reply="";
            using(var web=new WWW(LocalServices.Region,System.Text.Encoding.UTF8.GetBytes(packet))){
                while(!web.isDone && Time.realtimeSinceStartup<deadline)yield return null;
                if(web.isDone && string.IsNullOrEmpty(web.error))reply=web.text;
            }
            if(!open || WebController.Instance==null || character!=WebController.Instance.character_sn){
                busy=false;open=false;yield break;
            }
            try{
                string[] data=reply.Split('|');
                if(data.Length==2 && data[0]=="E")error=data[1];
                else if(data.Length==40 && data[0]=="G")Bind(data);
                else throw new FormatException();
            }catch(Exception ex){
                Debug.LogWarning("Supply refresh failed "+ex.GetType().Name);
                error="Could not confirm your supplies. Refresh to check the result.";
            }
            if(error=="" && sync){
                bool done=false;
                status="Updating inventory...";
                WebController.Instance.GetInventory(delegate(object unused){done=true;});
                deadline=Time.realtimeSinceStartup+20f;
                while(!done && Time.realtimeSinceStartup<deadline)yield return null;
                if(done)sync=false;
                else error="Inventory sync timed out. Refresh to check your supplies.";
            }
            busy=false;
        }
        static void Fill(float x,float y,float w,float h,Color c){
            GUI.color=c;GUI.DrawTexture(new Rect(x,y,w,h),Texture2D.whiteTexture);GUI.color=Color.white;
        }
        void Line(float x,float y,float w,float h,string s,int size,Color c,bool center=false){
            label.fontSize=size;label.normal.textColor=c;
            label.alignment=center?TextAnchor.MiddleCenter:TextAnchor.MiddleLeft;
            GUI.Label(new Rect(x,y,w,h),s,label);
        }
        bool Button(float x,float y,float w,float h,string s,Color c,bool enabled=true){
            Color tone=enabled?c:dim;
            Fill(x,y,w,h,enabled?c:edge);Fill(x+2,y+2,w-4,h-4,ink);
            Line(x+4,y,w-8,h,s,18,tone,true);
            return GUI.Button(new Rect(x,y,w,h),"",button) && enabled && !busy;
        }
        void Daily(){
            Fill(49,149,862,116,panel);
            Line(70,156,820,38,Amount(15)+" gold    +    "+state[17]+" Guild Coins",24,gold);
            Line(70,197,820,54,state[18],20,text);
            Line(55,279,838,36,"Guild Lv "+state[3]+"     /     "+Amount(4)+
                (N(5)>0?" of "+Amount(5)+" lifetime tribute":" lifetime tribute     /     MAX"),20,gold);
            Line(55,321,838,34,"Guild bonus     +"+Amount(16)+" gold  ("+state[6]+"%)",19,text);
            Line(55,361,838,34,(wait>0?"Next supply     ":"Total today     ")+(N(15)+N(16)).ToString("N0")+" gold"+
                (N(23)>0?"     /     "+Amount(23)+" Guild Coins in reserve":""),20,ready);
            int left=Remaining();
            string clock=(left/3600).ToString("00")+":"+((left/60)%60).ToString("00")+":"+(left%60).ToString("00");
            Line(55,438,540,52,"Daily supplies refresh 24 hours after collection.",17,dim);
            if(Button(622,438,285,55,left==0?"Claim daily":"Ready in "+clock,ready,left==0))Request(2);
        }
        void Milestones(){
            for(int i=0;i<3;i++){
                int index=page*3+i, n=(index+1)*10, y=142+i*70;
                Color c=n<=claimed?dim:n<=level?ready:gold;
                Fill(49,y,862,66,panel);
                Line(61,y,111,32,"Lv "+n,20,c);
                Line(61,y+29,110,28,n<=claimed?"Claimed":n<=level?"Ready":"Locked",16,c);
                Line(175,y+1,719,64,state[25+index],n==150?16:18,text);
            }
            if(Button(49,357,72,42,"<",gold,page>0))page--;
            Line(125,356,80,42,(page+1)+" / 5",17,text,true);
            if(Button(208,357,72,42,">",gold,page<4))page++;
            Line(302,355,608,45,"S+ boxes give Normal weapons, armour, accessories or skill shards.",16,dim);
            bool pending=N(10)<=level || N(19)>0;
            string levelsDue=N(10)<=level?"Level supplies "+state[10]+" - "+level+"    /    +"+Amount(22)+" tribute    +"+Amount(21)+" coins":"All regular level supplies collected.";
            Line(52,437,580,29,levelsDue,16,dim);
            Line(52,466,580,32,"Milestones    +"+Amount(19)+" gold     +"+Amount(20)+" gems",18,gold);
            if(Button(647,438,260,55,pending?"Claim all earned":"All claimed",ready,pending))Request(1);
        }
        void Draw(){
            Fill(24,14,912,512,edge);Fill(26,16,908,508,ink);Fill(24,14,912,3,gold);
            Line(50,26,456,49,"Guild Supply",27,gold);
            if(!busy && Button(838,28,70,46,"X",dim)){Close();return;}
            if(busy){Line(50,192,860,110,status,22,ready,true);return;}
            if(error!=""){
                Line(63,166,834,136,error,21,warn,true);
                if(Button(343,370,274,60,"Refresh",ready))Request(0);
                return;
            }
            Line(513,27,319,48,"Player Lv "+level+"     /     Guild Lv "+state[3],19,text,true);
            if(Button(49,83,424,48,"Daily supply",levels?dim:gold))levels=false;
            if(Button(483,83,428,48,"Level rewards    "+(claimed/10)+" / "+state[14]+(N(10)<=level || N(19)>0?"   (ready)":""),levels?gold:dim))levels=true;
            if(levels)Milestones();else Daily();
            if(state[24]!="")Line(53,402,855,30,state[24],17,ready);
        }
        void OnGUI(){
            if(!open)return;
            if(label==null){
                label=new GUIStyle(GUI.skin.label);label.wordWrap=true;label.richText=false;
                button=new GUIStyle();
            }
            var old=GUI.matrix;var color=GUI.color;int depth=GUI.depth;GUI.depth=-5560;
            float scale=Mathf.Min(Screen.height/540f,Screen.width/960f);
            try{
                GUI.matrix=Matrix4x4.identity;
                Fill(0,0,Screen.width,Screen.height,new Color(.01f,.01f,.01f,.89f));
                var origin=new Vector3((Screen.width-960*scale)*.5f,(Screen.height-540*scale)*.5f,0);
                GUI.matrix=Matrix4x4.TRS(origin,Quaternion.identity,new Vector3(scale,scale,1));
                Draw();
            }finally{GUI.matrix=old;GUI.color=color;GUI.depth=depth;}
        }
    }
}
