using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using BMNet;

namespace Ire
{
    public sealed partial class Journey : MonoBehaviour
    {
        static Journey current;
        static float guard;
        UpdateGUI title;
        CampMgr camp;
        GameMgr game;
        Popup results;
        bool syncing,open,finished,waiting,known,loan,checkedTitle;
        int tab,page,slots,drop;
        long revision;
        string shop="",message="";
        readonly Dictionary<int,int> wins=new Dictionary<int,int>(),badges=new Dictionary<int,int>();
        static string Key(string name){return "ire.vigil."+WebController.Instance.character_sn+"."+name;}
        static string PartKey(int id){return Key("part."+id);}
        static int[] cards;
        static int[] Cards(){
            if(cards==null){
                var ids=new List<int>();
                foreach(var row in FieldNotes.Rows){
                    int id=int.Parse(row[0]);
                    if(!ids.Contains(id))ids.Add(id);
                }
                cards=ids.ToArray();
            }
            return cards;
        }
        public static int Parts(int id){
            if(id>0)return PlayerPrefs.GetInt(PartKey(id),0);
            int total=0;
            foreach(int card in Cards())total+=Parts(card);
            return total;
        }
        public static bool Spend(int id,int cost){
            if(cost<=0||cost>Parts(id))return false;
            foreach(int card in Cards()){
                if(id!=0&&card!=id)continue;
                int n=Parts(card),take=Math.Min(n,cost);
                if(take>0)PlayerPrefs.SetInt(PartKey(card),n-take);
                cost-=take;
                if(cost==0)break;
            }
            PlayerPrefs.Save();
            return cost==0;
        }
        public static bool Blocked(){
            return (current!=null&&current.open)||Time.realtimeSinceStartup<guard||
                Crossroads.Active()||Gauntlet.Active()||BridgeUI.Active()||BonusForge.Blocked();
        }
        static Journey Attach(Component owner){
            var ui=owner.GetComponent<Journey>();
            if(ui==null)ui=owner.gameObject.AddComponent<Journey>();
            current=ui;
            return ui;
        }
        public static void Title(UpdateGUI gui){Attach(gui).title=gui;}
        public static void Camp(CampMgr camp){Attach(camp).camp=camp;DespairSlot.Read(current);}
        public static void Show(){
            if(current==null||current.camp==null)return;
            current.open=true;current.tab=0;
            current.Refresh(0);
        }
        void Close(){
            Relics.Dismiss();
            open=false;
            guard=Time.realtimeSinceStartup+.18f;
        }
        void OnDisable(){Relics.Dismiss();open=false;waiting=false;checkedTitle=false;}
        bool Ready(){
            return title!=null&&title.tabContinue!=null&&title.tabContinue.IsVisible&&
                WebController.Instance!=null&&WebController.Instance.character_sn==10000;
        }
        void Update(){
            if(current!=this)return;
            if(title!=null&&!checkedTitle&&Ready()){checkedTitle=true;Refresh(0);}
            if(open&&game!=null&&(results==null||!results.gameObject.activeInHierarchy))Close();
            if(open&&Input.GetKeyUp(KeyCode.Escape)&&!((waiting||syncing)&&title!=null))Close();
        }
        void Refresh(int tap){
            if(waiting)return;
            waiting=true;message="";
            StartCoroutine(Request(tap));
        }
        IEnumerator Request(int tap){
            // Older servers ignore the extra key and return five fields.
            string packet="{\"pid\":91542,\"packet\":{\"profile\":\""+LocalServices.Profile()+
                "\",\"character\":"+WebController.Instance.character_sn+",\"tap\":"+tap+
                ",\"revision\":"+revision+"}}";
            bool changed=false;
            using(var w=new WWW(LocalServices.Region,System.Text.Encoding.UTF8.GetBytes(packet))){
                float end=Time.realtimeSinceStartup+10;
                while(!w.isDone&&Time.realtimeSinceStartup<end)yield return null;
                try{
                    if(!w.isDone||!String.IsNullOrEmpty(w.error))throw new Exception();
                    string[] state=w.text.Split('|');
                    if(state[0]=="BUSY")message="Finish the active battle before changing supplies.";
                    else{
                        bool stale=tap!=0&&state.Length==6&&state[0]=="STALE";
                        if((state.Length!=5&&state.Length!=6)||(!stale&&state[0]!="41"))throw new Exception();
                        revision=state.Length==6?long.Parse(state[5]):0;
                        if(revision<0)throw new Exception();
                        slots=int.Parse(state[4]);
                        loan=state[1]=="1";shop=state[2];
                        wins.Clear();badges.Clear();
                        foreach(string entry in state[3].Split(',')){
                            string[] fields=entry.Split(':');if(fields.Length!=3)continue;
                            int id=int.Parse(fields[0]);
                            wins[id]=int.Parse(fields[1]);badges[id]=int.Parse(fields[2]);
                        }
                        known=true;changed=tap!=0;
                        if(stale)message="Outdated request ignored. Showing current settings.";
                    }
                }catch(Exception){known=false;message="Could not sync. Check the local server and retry.";}
            }
            if(changed||tap==0&&known&&title!=null&&open){
                syncing=true;bool loaded=false;
                WebController.Instance.GetMyCharacterData(delegate(object first){
                    WebController.Instance.GetInventory(delegate(object last){loaded=true;if(this!=null)syncing=false;});
                });
                float end=Time.realtimeSinceStartup+15;
                while(!loaded&&Time.realtimeSinceStartup<end)yield return null;
                if(!loaded){known=false;message="Inventory sync delayed. Retry before entering camp.";}
            }
            waiting=false;
        }

        readonly HashSet<long> broken=new HashSet<long>();
        int hits,crits,carves,received;
        double total,dots,taken,absorbed,peak;
        int Index(){
            int card=GameMgr.game_data==null?0:GameMgr.game_data.Index;
            if(card>=176000&&card<176090)card=card/10*10;
            return card;
        }
        bool seen;
        void Seen(){
            if(seen)return;
            seen=true;
            if(Array.IndexOf(Cards(),Index())>=0)PlayerPrefs.SetInt(Key("seen."+Index()),1);
        }
        public static void StartRun(GameMgr gm){
            DespairSlot.Begin(gm);
            var ui=Attach(gm);
            ui.game=gm;ui.results=null;ui.finished=ui.seen=ui.open=false;
            ui.broken.Clear();
            ui.total=ui.dots=ui.taken=ui.absorbed=ui.peak=0;
            ui.hits=ui.crits=ui.carves=ui.received=0;
        }
        public static void Strike(MoveController target,Affect_Damage hit,bool suspended){
            var x=current;
            if(x==null||x.game==null||x.finished||target==null||hit==null||target.HP==null||!target.HP.IsAlive)return;
            var hero=x.game.LocalPlayer;if(hero==null)return;
            float amount=hit.GetPhysicalDamage();
            if(!(amount>0))return;
            if(target==hero){
                x.Seen();
                if(suspended)x.absorbed+=amount;
                else{x.taken+=Math.Min(target.HP.health,amount);x.received++;}
            }else if(!suspended&&hit.Creator==hero&&target is MonsterController){
                x.Seen();
                amount=Math.Min(target.HP.health,amount);
                x.total+=amount;
                if(hit.IsDot)x.dots+=amount;
                else{x.hits++;if(hit.IsCritical())x.crits++;x.peak=Math.Max(x.peak,amount);}
            }
        }
        public static void Carve(QuestRecorder recorder){
            if(current!=null&&current.game!=null&&current.game.Recorder==recorder&&!current.finished)current.carves++;
        }
        public static void BreakPart(int monsterIndex,int part){
            if(current!=null&&current.game!=null&&!current.finished)
                current.broken.Add(((long)monsterIndex<<32)+(uint)part);
        }
        public static void Win(Popup p){if(current!=null)current.Finish(p,true);}
        public static void Lose(Popup p){if(current!=null)current.Finish(p,false);}
        void Finish(Popup popup,bool win){
            if(game==null||finished||WebController.Instance==null)return;
            finished=true;results=popup;
            Seen();
            int card=Index(),extra=broken.Count+carves;
            bool eligible=Array.IndexOf(Cards(),card)>=0;
            int credit=eligible&&win?1+extra:0;
            if(credit!=0){
                PlayerPrefs.SetInt(PartKey(card),Parts(card)+credit);
                string key=Key("clear."+card);
                PlayerPrefs.SetInt(key,PlayerPrefs.GetInt(key,0)+1);
            }
            var recorder=game.Recorder;
            int secs=(int)game.PlayTime;
            var status=win?"Victory":"Defeat";
            string name=card.ToString();
            foreach(var row in FieldNotes.Rows)if(row[0]==name){name=row[2];break;}
            if(name==card.ToString()){
                if(Gauntlet.Fighting())name=Gauntlet.RouteName();
                else{
                    string original=Util.LocalizedNameString(card.ToString());
                    name=String.IsNullOrEmpty(original)?"Battle "+card:original.Replace("{0}","").Trim();
                }
            }
            string[] entries={status+"    /    "+name+"    /    "+(secs/60)+":"+(secs%60).ToString("00"),
                total.ToString("N0"),(total/Math.Max(1,secs)).ToString("N0"),peak.ToString("N0"),
                hits+"   /   "+crits,dots.ToString("N0"),taken.ToString("N0"),absorbed.ToString("N0"),
                received.ToString(),recorder==null?"-":recorder.UsePortionCount+"   /   "+recorder.ReviveCount,
                extra+"   /   +"+credit};
            PlayerPrefs.SetString(Key("last"),String.Join("|",entries));
            PlayerPrefs.Save();
        }
    }
}
