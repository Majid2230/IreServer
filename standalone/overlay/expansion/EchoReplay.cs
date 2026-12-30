using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
using BMNet;

namespace Ire {
    // Calls enter from the native relic, stage guides and statue, after their data
    // has been bound. Keep a fixed selection for the entire quote and receipt.
    public sealed class EchoReplay : MonoBehaviour {
        static EchoReplay current;
        static float guard;
        static bool native;
        static readonly string[] names={"Campaign","Expeditions","World Bosses","Rift I","Rift II","Rift III","Rift IV","Rift V","Rift VI"};
        static readonly int[] grants={100,7,20,15,10,5,3,2,1};
        static readonly Color amber=new Color(.97f,.76f,.40f), ivory=new Color(.95f,.91f,.83f),
            jade=new Color(.42f,.87f,.77f), muted=new Color(.65f,.63f,.60f), red=new Color(1f,.61f,.47f),
            ink=new Color(.067f,.061f,.067f), line=new Color(.30f,.245f,.194f);
        CampMgr camp;
        Component source;
        dfPanel panel;
        GateOfEcoTaskViewer gate;
        int mode,id,level,preset,slot,count,limit,page,price,item,action;
        long revision,ticket,character;
        float confirmAt,quotedAt;
        int autoWait,replayWait,autoPrice,quotedGems;
        bool riftUpdated;
        bool open,busy,confirm,refresh,overflow,unknown;
        string title="",error="",note="",progress="",packet="";
        int[] stock=new int[9];
        List<string> lines=new List<string>();
        GUIStyle label,button;
        static T Data<T>(object o,string name) where T:class {
            var f=o.GetType().GetField(name, BindingFlags.Instance|BindingFlags.NonPublic);
            return f==null?null:f.GetValue(o) as T;
        }
        public static void Camp(CampMgr c) {
            var ui=c.GetComponent<EchoReplay>();
            if(ui==null)ui=c.gameObject.AddComponent<EchoReplay>();
            ui.camp=c;ui.useGUILayout=false;current=ui;
        }
        public static bool Modal {get{return current!=null&&current.open;}}
        public static bool Blocked() {
            if(Modal||Time.realtimeSinceStartup<guard)return true;
            if(current!=null&&Input.GetMouseButtonDown(0)&&current.Visible()){
                var m=Input.mousePosition;
                if(current.Trigger().Contains(new Vector2(m.x*540f/Screen.height,540-m.y*540f/Screen.height))){
                    guard=Time.realtimeSinceStartup+.25f;return true;
                }
            }
            return false;
        }
        bool Visible(){
            return camp!=null&&source!=null&&panel!=null&&panel.IsVisible&&panel.gameObject.activeInHierarchy&&
                PopupMgr.curPopup==null&&!camp.IsTutorial&&(!(source is Section)||camp.CurSection==source);
        }
        void Bind(Component owner,dfPanel guide,int type,int index,int grade,string name){
            if(open)return;
            source=owner;panel=guide;mode=type;id=index;level=grade;title=Plain(name);gate=null;
        }
        public static void Stage(QuestGuide g){
            var d=Data<SDataQuest>(g,"quest");
            if(current!=null&&d!=null&&d.Index>=20001&&d.Index<=20063)
                current.Bind(g,g.panel,1,d.Index,d.QuestLevel,g.questName.Text);
        }
        public static void DungeonStage(DungeonGuide g){
            var d=Data<SDataDungeon>(g,"dungeon");
            if(current!=null&&d!=null)current.Bind(g,g.panel,2,d.Index,(int)Util.GetDungeonGrade(),Title(d.Index.ToString()));
        }
        public static void Statue(WorldBossSection g){
            var d=Data<SDataWorldBoss>(g,"boss");
            if(current!=null&&d!=null)current.Bind(g,g.panel,3,d.Index,d.BossGrade,g.quest_name.Text+"   "+g.boss_level.Text);
        }
        public static void Rift(CrackSection g){
            var d=Data<SDataCrack>(g,"selected_data");
            if(current!=null&&d!=null)current.Bind(g,g.crackInfo,4,d.Index,1,g.quest_name.Text);
        }
        public static int RechargePrice(SDataExpedition facility){
            // Only the Auto Play price belongs in the native confirmation.
            if(native && current!=null && current.mode==0 && current.autoPrice>0)return current.autoPrice;
            // The tutorial can enter the original popup directly.
            int paid=Player.Instance.BuyEco;
            return paid<=0?facility.UpgradeGem:paid==1?500:2000;
        }
        public static bool Offer(GateOfEcoTaskViewer viewer){
            if(native||current==null||current.camp.IsTutorial||viewer.Task==null)return false;
            if(!Modal){
                current.Bind(viewer,null,0,185040,1,"Echo's Relic");
                current.gate=viewer;current.Begin();
            }
            return true;
        }
        void Begin(){
            open=true;refresh=false;riftUpdated=false;unknown=false;count=1;page=0;confirm=false;
            error=note="";lines.Clear();
            character=WebController.Instance.character_sn;
            if(mode==3&&source is WorldBossSection){
                var statue=(WorldBossSection)source;
                title=Plain(statue.quest_name.Text+"   "+statue.boss_level.Text);
            }
            var bag=Player.Instance.InvenMgr;
            preset=mode==0||bag.ItemPreset==null?-1:bag.preset;
            revision=0;ticket=0;price=0;
            Send(0);
        }
        void Close(){
            if(busy)return;
            open=false;guard=Time.realtimeSinceStartup+.25f;
            if(refresh&&camp!=null&&camp.CurSection!=null){
                // Return to the current list, including the same cleared Rift
                // depth. Discard stale buttons when a paid summon was used.
                var section=camp.CurSection;
                source=null;panel=null;
                if(mode==4&&section is CrackSection&&riftUpdated){
                    var r=(CrackSection)section;
                    camp.Close();
                    if(camp.CurSection==r&&r.tab_control!=null)r.tab_control.Reset();
                }else if((mode==1&&section is Altar)||(mode==2&&section is Dungeon)){
                    camp.Close();
                }else if(mode==3&&section is WorldBossSection){
                    // The grade never advances. Re-read entry and bonus labels.
                    var viewer=Data<WorldBossTaskViewer>(section,"viewer");
                    if(viewer!=null){
                        section.HideSection();
                        ((WorldBossSection)section).Init(viewer);
                        section.ViewSection();
                    }else camp.CloseSection();
                }else camp.CloseSection();
            }
        }
        void Update(){
            if(!open||busy)return;
            if(Gamepad.BackKey()){Close();return;}
            // At a reset, replace the quote and clear any pending confirmation.
            if(mode==0&&action==0&&error==""&&Expired())Begin();
        }
        int Elapsed(){return Math.Max(0,(int)(Time.realtimeSinceStartup-quotedAt));}
        bool Expired(){
            int age=Elapsed();
            return (autoWait>0&&age>=autoWait)||(replayWait>0&&age>=replayWait);
        }
        string FreeIn(int seconds,string ready){
            if(seconds==0)return ready;
            int left=Math.Max(0,seconds-Elapsed());
            return "Free in "+(left/3600).ToString("00")+":"+((left/60)%60).ToString("00")+":"+(left%60).ToString("00");
        }
        void Send(int a){
            if(busy)return;
            action=a;error=note="";unknown=false;busy=true;progress=a==0?"Checking requirements...":a==1?"Storing replays...":"Resolving "+count+(count==1?" victory...":" victories...");
            packet="{\"pid\":91549,\"packet\":{\"profile\":\""+LocalServices.Profile()+"\",\"character\":"+character+
                ",\"action\":"+a+",\"mode\":"+mode+",\"index\":"+id+",\"level\":"+level+",\"preset\":"+preset+
                ",\"count\":"+(a==0?0:count)+",\"revision\":"+revision+",\"price\":"+price+",\"ticket\":"+ticket+"}}";
            StartCoroutine(Submit());
        }
        IEnumerator Submit(){
            float start=Time.realtimeSinceStartup;
            string reply="";
            using(var w=new WWW(LocalServices.Region,System.Text.Encoding.UTF8.GetBytes(packet))){
                while(!w.isDone&&Time.realtimeSinceStartup-start<30f)yield return null;
                if(w.isDone&&string.IsNullOrEmpty(w.error))reply=w.text;
            }
            if(!open||WebController.Instance==null||character!=WebController.Instance.character_sn){
                busy=false;open=false;yield break;
            }
            bool sync=false;
            try{
                string[] r=reply.Split('|');
                if(r[0]=="E"&&r.Length>1)error=r[1];
                else if(r[0]=="V"&&r.Length==(mode==0?16:13)&&action==0)Quote(r);
                else if(r[0]=="R"&&r.Length==16&&action!=0){Receipt(r);sync=mode!=0;}
                else throw new FormatException();
            }catch(Exception e){
                Debug.LogWarning("Echo reply: "+e.GetType().Name);
                error="Could not confirm the result. Retry this request safely.";unknown=true;
            }
            if(sync){
                bool ready=false;
                progress="Updating inventory...";
                WebController.Instance.GetInventory(delegate(object unused){ready=true;});
                float deadline=Time.realtimeSinceStartup+20f;
                while(!ready&&Time.realtimeSinceStartup<deadline)yield return null;
                if(ready&&mode==4&&camp.CurSection is CrackSection){
                    var r=(CrackSection)camp.CurSection;
                    bool done=false;
                    WebController.Instance.GetCrack(delegate(object data){
                        var list=data as Res_CrackList;
                        if(list!=null&&r!=null&&camp!=null&&camp.CurSection==r&&list.cracks_data!=null){
                            r.Cracks=list.cracks_data;riftUpdated=true;
                        }
                        done=true;
                    });
                    while(!done&&Time.realtimeSinceStartup<deadline)yield return null;
                }
                // Boss replays stay in camp. Read the settled wins, offerings
                // and tokens once per batch, after the normal inventory sync.
                if(ready && (mode==3 || mode==4))Festival.Refresh(camp);
                if(!ready)note="Rewards saved. Reopen the game to refresh inventory.";
                while(Time.realtimeSinceStartup-start<1.6f)yield return null;
            }
            busy=false;
        }
        void Balances(string raw){
            var parts=raw.Split(',');
            for(int i=0;i<9;i++)stock[i]=int.Parse(parts[i]);
        }
        void Quote(string[] v){
            revision=long.Parse(v[1]);Balances(v[2]);slot=int.Parse(v[3]);price=int.Parse(v[4]);
            item=int.Parse(v[5]);ticket=long.Parse(v[6]);limit=int.Parse(v[7]);note=v[8];overflow=v[10]=="1";
            if(mode==0){
                quotedGems=int.Parse(v[11]);
                Player.Instance.BuyEco=int.Parse(v[12]);
                autoWait=int.Parse(v[13]);replayWait=int.Parse(v[14]);autoPrice=int.Parse(v[15]);
                quotedAt=Time.realtimeSinceStartup;
                if(gate!=null&&gate.Task!=null)gate.Task.remain_sec=autoWait;
                if(limit==0&&note=="")note="Not enough gems to refill Echo Replay.";
            }
            if(mode==4&&v[9]!="")foreach(string key in v[9].Split(','))lines.Add(Title(key));
        }
        void Receipt(string[] v){
            Balances(v[2]);note=v[9];page=0;lines.Clear();
            var p=Player.Instance;
            p.Gold=int.Parse(v[10]);p.EXP=long.Parse(v[11]);p.Bone=int.Parse(v[12]);p.Gem=int.Parse(v[13]);
            p.BuyEco=int.Parse(v[15]);
            if(mode!=0){
                refresh=true;count=int.Parse(v[3]);
                progress=count+" cleared     +"+long.Parse(v[4]).ToString("N0")+" gold     +"+long.Parse(v[5]).ToString("N0")+" XP";
                if(v[6]!="0")progress+="     "+v[6]+" Bones";
                if(v[7]!="0")progress+="     +"+v[7]+" gems";
                summary=progress;
                if(v[8]!="")foreach(string pair in v[8].Split(',')){
                    var fields=pair.Split(':');lines.Add(Item(int.Parse(fields[0]))+"   x "+fields[1]);
                }
            }
            camp.SetPlayerData();
        }
        string summary="";
        // Native dfLabel embeds its own colour tags. IMGUI draws plain text.
        static string Plain(string raw){
            if(string.IsNullOrEmpty(raw))return "";
            int start;
            while((start=raw.IndexOf("[color ",StringComparison.OrdinalIgnoreCase))>=0){
                int end=raw.IndexOf(']',start);
                if(end<0)break;
                raw=raw.Remove(start,end+1-start);
            }
            return raw.Replace("[/color]","").Replace("[/Color]","").Trim();
        }
        static string Title(string key){
            try{return Plain(Util.LocalizedNameString(key).Replace("{0}",""));}catch{return key;}
        }
        static string Item(int index){
            try{
                var d=SystemDataMgr.Instance.ItemMgr.Find(index,false);
                if(d!=null){
                    string grade=(int)d.Category<=2?(d.Rarity=="OtherWorldly"?"Otherworldly":d.Rarity)+" "+Util.GetItemGradeString(d.Grade,0)+"   ":"";
                    bool upgradeShard=(index>=97002 && index<=97027 || index>=97102 && index<=97127) && index%5==2;
                    if(d.Category==ItemCategory.Shard || upgradeShard){
                        string rarity=d.Category==ItemCategory.Shard && d.Rarity=="OtherWorldly"?"Otherworldly ":"";
                        grade=rarity+Util.GetItemGradeString(d.Grade,0)+"   ";
                    }
                    return grade+Title(d.Localize);
                }
            }catch{}
            return "Item "+index;
        }
        static void Fill(float x,float y,float w,float h,Color color){
            GUI.color=color;GUI.DrawTexture(new Rect(x,y,w,h),Texture2D.whiteTexture);GUI.color=Color.white;
        }
        void Text(float x,float y,float w,float h,string s,int size,Color tint,TextAnchor align=TextAnchor.MiddleLeft){
            label.fontSize=size;label.normal.textColor=tint;label.alignment=align;
            GUI.Label(new Rect(x,y,w,h),s,label);
        }
        bool Btn(float x,float y,float w,float h,string s,Color tint,bool enabled=true){
            Color c=enabled?tint:muted;
            Fill(x,y,w,h,c);Fill(x+2,y+2,w-4,h-4,ink);
            Text(x+3,y,w-6,h,s,19,c,TextAnchor.MiddleCenter);
            return GUI.Button(new Rect(x,y,w,h),"",button)&&enabled&&!busy;
        }
        void Grid(){
            for(int i=0;i<9;i++){
                int x=54+i%3*290,y=132+i/3*75;
                Fill(x,y,272,63,new Color(.118f,.106f,.103f));
                Text(x+13,y+1,188,33,names[i],18,ivory);
                Text(x+13,y+31,199,27,stock[i]+" / "+(grants[i]*3)+" stored",16,muted);
                if(action==0){
                    int add=Math.Min(grants[i],grants[i]*3-stock[i]);
                    Text(x+188,y,72,60,"+"+add,24,add<grants[i]?red:jade,TextAnchor.MiddleRight);
                }
            }
        }
        static string Cost(int cost){return cost==0?"Free":cost.ToString("N0")+" gems";}
        void Relic(){
            Text(54,76,855,46,action==1?"Replays saved. Choose a cleared encounter to spend them.":"Echo Replay     /     One refill adds the amounts shown. Stored replays never expire.",19,ivory);
            Grid();
            if(action==1){
                Text(54,360,850,50,"Your Auto Play time and price are unchanged. Normal entry costs still apply.",18,amber);
                if(Btn(640,431,265,58,"Done",jade))Close();
                return;
            }
            bool canAuto=gate!=null&&gate.Task!=null&&gate.Task.expedition_status==0&&quotedGems>=autoPrice;
            string tip=note!=""?note:overflow?"Some pools are nearly full. Only the amounts shown will be added.":
                "Each mode has its own prices. Extra charges cost 200, then 500, then 2,000 gems each.";
            Text(54,348,850,38,tip,17,note!=""||overflow?red:muted);
            Text(54,387,406,35,quotedGems<autoPrice?"Not enough gems for Auto Play":FreeIn(autoWait,"Free every 6 hours"),18,quotedGems<autoPrice?red:amber,TextAnchor.MiddleCenter);
            Text(477,387,428,35,FreeIn(replayWait,"Free once a day"),18,jade,TextAnchor.MiddleCenter);
            if(Btn(54,425,406,66,"Auto Play  2h    /    "+Cost(autoPrice),amber,canAuto&&!Expired())){
                // GetReward chooses free or paid via the native task clock.
                // Restore the server quote if the map timer drifted while open.
                gate.Task.remain_sec=Math.Max(0,autoWait-Elapsed());
                Close();native=true;try{gate.GetReward();}finally{native=false;}
                return;
            }
            if(Btn(477,425,428,66,(confirm?"Confirm refill":"Refill Replay")+"    /    "+Cost(price),jade,note==""&&limit>0&&!Expired())){
                if(!confirm){confirm=true;confirmAt=Time.realtimeSinceStartup+.32f;}else if(Time.realtimeSinceStartup>=confirmAt)Send(1);
            }
        }
        void Rows(int y,int rows){
            int step=rows*2,pages=Math.Max(1,(lines.Count+step-1)/step);
            for(int n=0;n<step&&page*step+n<lines.Count;n++){
                int x=54+n%2*436,top=y+n/2*44;
                string s=lines[page*step+n];
                Fill(x,top,416,41,new Color(.118f,.106f,.103f));
                Text(x+10,top,397,41,s,s.Length>38?15:18,ivory);
            }
            if(pages>1){
                if(Btn(54,432,78,54,"<",amber,page>0))page--;
                Text(136,432,123,54,(page+1)+" / "+pages,18,ivory,TextAnchor.MiddleCenter);
                if(Btn(262,432,78,54,">",amber,page+1<pages))page++;
            }
        }
        void Battle(){
            if(action==2){
                Text(54,78,850,54,summary,20,jade);
                Rows(140,5);
                Text(54,365,858,53,note==""?stock[slot]+" "+names[slot]+" replays left":note,18,note==""?amber:red);
                if(Btn(642,432,263,54,"Done",jade))Close();
                return;
            }
            string head=names[slot]+(mode==3||mode==2?"    /    Grade "+level:mode==1?"    /    "+(level==1?"NG":"NG+"+(level-1)):"");
            Text(54,86,850,44,head+"     /     "+stock[slot]+" replays available",21,amber);
            if(note!=""){
                Text(54,144,850,53,note,21,red);Rows(201,5);
                if(Btn(642,432,263,54,"Back",amber))Close();
                return;
            }
            string rate=mode==2 && level>=21?"100%":"85%";
            string loot=mode==1?"Gold, XP, Amber and shards only. No equipment drops.\nPlay the stage in person or use Auto Play for full loot.":
                rate+" of enemy materials. 25% break chance per boss. Full gear and chest rolls.\nNo first clears, grade progress or perfect clears.";
            if(mode==3 && id==176080 && FieldNotes.ShardWeights(level)!=null)
                loot="One skill shard per win     "+FieldNotes.ShardOdds(level)+
                    "\n25% break chance. No first clears, grade progress or perfect clears.";
            Text(54,139,855,51,loot,18,muted);
            int[] choices={1,5,10,limit};
            for(int i=0;i<4;i++)if(Btn(54+147*i,208,136,61,i==3?"Max  "+limit:choices[i].ToString(),count==choices[i]?jade:amber,choices[i]<=limit))count=choices[i];
            if(Btn(670,208,65,61,"-",amber,count>1))count--;
            Text(735,208,103,61,count.ToString(),26,ivory,TextAnchor.MiddleCenter);
            if(Btn(838,208,66,61,"+",amber,count<limit))count++;
            int bill=(count-(ticket>0?1:0))*price;
            string fee=(ticket>0?"Paid summon"+(bill>0?"  +  ":""):"")+(bill>0?bill+" "+(mode==3?"Bones":Item(item)):"");
            Text(54,291,851,50,"Spend    "+count+(count==1?" replay":" replays")+(fee==""?"":"   +   "+fee),22,ivory);
            Text(54,344,850,61,"Remaining    "+(stock[slot]-count)+"     /     Only completed runs consume entries. No automatic gem purchases.",17,muted);
            if(Btn(54,431,213,58,"Back",amber))Close();
            if(Btn(426,431,478,58,"Echo Replay    x "+count,jade,limit>0))Send(2);
        }
        // Use the empty margin opposite Echo. The native item grid only shows
        // pickups and cannot express a guaranteed roll with several ranks.
        void BountyReward(){
            float width=Screen.width*540f/Screen.height;
            float margin=(width-705)/2;
            if(margin<111)return; // Narrow layouts show the odds in the quote.
            float w=Mathf.Min(214,margin-13), x=width-(margin+w)/2;
            int[] odds=FieldNotes.ShardWeights(level);
            int rows=0;
            if(odds!=null)foreach(int chance in odds)if(chance>0)rows++;
            float h=rows>0?87+rows*30:118;
            float y=260-h/2;
            Fill(x,y,w,h,line);Fill(x+2,y+2,w-4,h-4,ink);Fill(x,y,w,3,amber);
            Text(x+4,y+7,w-8,35,"Skill shard",w<139?16:21,amber,TextAnchor.MiddleCenter);
            if(odds==null){
                Text(x+5,y+39,w-10,68,"Guaranteed\nfrom grade 5",w<139?14:17,ivory,TextAnchor.MiddleCenter);
                return;
            }
            Text(x+4,y+39,w-8,27,"1 per win",w<139?15:18,jade,TextAnchor.MiddleCenter);
            Fill(x+10,y+71,w-20,1,line);
            float top=y+75;
            for(int i=0;i<odds.Length;i++){
                if(odds[i]==0)continue;
                string rank=FieldNotes.ShardRanks[i];
                bool rare=rank=="OW";
                Text(x+10,top,w-20,30,rare&&w>=170?"Otherworldly":rank,w<139?15:18,rare?amber:ivory);
                Text(x+10,top,w-20,30,odds[i]+"%",w<139?15:18,rare?amber:ivory,TextAnchor.MiddleRight);
                top+=30;
            }
        }
        Rect Trigger(){
            float width=Screen.width*540f/Screen.height;
            float space=(width-705)/2;
            if(space<111)return new Rect((width-164)/2,490,164,48);
            float w=Mathf.Min(166,space-15);
            return new Rect(Mathf.Max(6,(space-w)/2),232,w,64);
        }
        void OnGUI(){
            if(!open&&(!Visible()||Gauntlet.Active()||BonusForge.Blocked()||Journey.Showing))return;
            if(label==null){
                label=new GUIStyle(GUI.skin.label);label.wordWrap=true;label.richText=false;
                button=new GUIStyle();
            }
            var old=GUI.matrix;var color=GUI.color;int depth=GUI.depth;GUI.depth=-5550;
            float s=Screen.height/540f;
            try{
                GUI.matrix=Matrix4x4.TRS(Vector3.zero,Quaternion.identity,new Vector3(s,s,1f));
                if(!open){
                    if(mode==3 && id==176080)BountyReward();
                    Rect r=Trigger();
                    if(Btn(r.x,r.y,r.width,r.height,r.width<133?"Echo\nReplay":"Echo Replay",jade))Begin();
                    return;
                }
                Fill(0,0,Screen.width/s,540,new Color(.01f,.01f,.01f,.89f));
                GUI.matrix=Matrix4x4.TRS(new Vector3((Screen.width-960f*s)*.5f,0,0),Quaternion.identity,new Vector3(s,s,1f));
                Fill(24,14,912,512,line);Fill(26,16,908,508,ink);Fill(24,14,912,3,amber);
                Text(54,29,718,45,mode==0?title:"Echo Replay    /    "+title,24,amber);
                if(!busy&&Btn(835,28,69,45,"X",muted)){Close();return;}
                if(busy)Text(54,200,850,96,progress,23,jade,TextAnchor.MiddleCenter);
                else if(error!=""){
                    Text(54,178,851,111,error,21,red,TextAnchor.MiddleCenter);
                    if(unknown&&Btn(641,432,265,54,"Retry",jade)){
                        unknown=false;busy=true;error="";progress="Checking receipt...";StartCoroutine(Submit());
                    }
                    if(Btn(54,432,230,54,"Close",amber))Close();
                }else if(mode==0)Relic();else Battle();
            }finally{GUI.matrix=old;GUI.color=color;GUI.depth=depth;}
        }
    }
}
