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
        CampMgr camp;
        GameMgr game;
        Popup results;
        bool open,finished,waiting;
        int tab,page,drop;
        string message="";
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
        public static void Camp(CampMgr camp){Attach(camp).camp=camp;DespairSlot.Read(current);}
        public static void Show(){
            if(current==null||current.camp==null)return;
            current.open=true;current.tab=0;
            current.Refresh();
        }
        void Close(){
            Relics.Dismiss();
            open=false;
            guard=Time.realtimeSinceStartup+.18f;
        }
        void OnDisable(){Relics.Dismiss();open=false;waiting=false;}
        void Update(){
            if(current!=this)return;
            if(open&&game!=null&&(results==null||!results.gameObject.activeInHierarchy))Close();
            if(open&&Input.GetKeyUp(KeyCode.Escape))Close();
        }
        void Refresh(){
            if(waiting)return;
            waiting=true;message="";
            StartCoroutine(Request());
        }
        IEnumerator Request(){
            // Read-only journal. Preserve the original five-field wire response.
            string packet="{\"pid\":91542,\"packet\":{\"profile\":\""+LocalServices.Profile()+
                "\",\"character\":"+WebController.Instance.character_sn+",\"tap\":0}}";
            using(var w=new WWW(LocalServices.Region,System.Text.Encoding.UTF8.GetBytes(packet))){
                float end=Time.realtimeSinceStartup+10;
                while(!w.isDone&&Time.realtimeSinceStartup<end)yield return null;
                try{
                    if(!w.isDone||!String.IsNullOrEmpty(w.error))throw new Exception();
                    string[] state=w.text.Split('|');
                    if(state.Length!=5||state[0]!="41")throw new Exception();
                    var nextWins=new Dictionary<int,int>();
                    var nextBadges=new Dictionary<int,int>();
                    foreach(string entry in state[3].Split(',')){
                        string[] fields=entry.Split(':');if(fields.Length!=3)continue;
                        int id=int.Parse(fields[0]);
                        nextWins[id]=int.Parse(fields[1]);nextBadges[id]=int.Parse(fields[2]);
                    }
                    wins.Clear();badges.Clear();
                    foreach(var entry in nextWins)wins.Add(entry.Key,entry.Value);
                    foreach(var entry in nextBadges)badges.Add(entry.Key,entry.Value);
                }catch(Exception){message="Could not sync. Check the local server and retry.";}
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
        // The entry hook counts only explicitly suppressed hits. Landed
        // damage is measured at the native HP store, not from a nominal value.
        public static void Strike(MoveController target,Affect_Damage hit,bool suspended){
            var x=current;
            if(!suspended||x==null||x.game==null||x.finished||
               target==null||hit==null||target.HP==null||!target.HP.IsAlive||
               target!=x.game.LocalPlayer||x.game.IsSuspend)return;
            float amount=hit.GetPhysicalDamage();
            if(!(amount>0)||float.IsInfinity(amount))return;
            x.Seen();
            x.absorbed+=amount;
        }
        public static void Applied(MoveController target,Affect_Damage hit,bool suspended,float before){
            var x=current;
            if(suspended||x==null||x.game==null||x.finished||
               target==null||hit==null||target.HP==null||!(before>0))return;
            var hero=x.game.LocalPlayer;
            if(hero==null)return;
            float amount=before-Math.Max(0f,target.HP.health);
            if(!(amount>0)||float.IsInfinity(amount))return;
            if(target==hero){
                x.Seen();
                x.taken+=amount;x.received++;
            }else if(hit.Creator==hero&&target is MonsterController){
                x.Seen();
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
