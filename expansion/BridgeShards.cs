using System;
using UnityEngine;
using BMNet;

namespace Ire
{
    public sealed partial class BridgeUI
    {
        bool shards;
        int focus=1,pending=-1;
        static readonly string[] leagues={"","Bronze","Silver","Gold","Platinum","Supreme","Abyssal","Infernal","Eclipse"};
        static string LeagueName(int id){return id>=1&&id<leagues.Length?leagues[id]:"Bridge";}
        public static object Tab(object id){return (int)id>5?(object)5:id;}
        public static int QueryRank(int tab){return tab==5&&league>=6?league:tab;}
        public static Texture2D Portrait(Texture2D fallback,SDataDespair floor){
            if(floor==null||floor.QuestLevel<6||floor.Boss==0)return fallback;
            Texture2D card=BossPortrait.Portrait(floor.Boss) as Texture2D;
            return card!=null?card:fallback;
        }
        public static int PaidReward(int id,object data){
            var result=data as Res_SuccessDespair;
            if(GameMgr.game_data!=null&&GameMgr.game_data.QuestLevel>=6&&result!=null&&
               (result.total_remain_items==null||result.total_remain_items.Count==0))return 0;
            return id;
        }
        public static void ListReady(DespairUIMgr ui){
            if(league<6||current==null||current.board!=ui)return;
            if(ui.arBindLeagueTab!=null&&ui.arBindLeagueTab.Length>4&&ui.arBindLeagueTab[4]!=null){
                var tab=ui.arBindLeagueTab[4].GetComponent<dfButton>();
                if(tab!=null)tab.Text=LeagueName(league);
            }
            if(ui.spriteLeague!=null)ui.spriteLeague.SpriteName="League_Ultimate";
            if(ui.btInitialize!=null&&(current.cleared>0||current.locked>=0))ui.btInitialize.IsEnabled=current.locked<0;
        }
        public static void ScrollPreview(GetEXPConfirm dialog,bool capped){
            if(dialog!=null&&dialog.progress!=null&&dialog.exp!=null&&
               capped){
                dialog.exp.Text="MAX";dialog.progress.Value=1;
            }
        }
        string NextReward(){
            if(league<6)return next;
            if(cleared>=50)return league<8?LeagueName(league+1)+" at Lv. "+(91+10*(league-5)):"Complete";
            int index=cleared/5;
            if(DespairSlot.Ready&&(DespairSlot.Packages&(1<<index))!=0)return "Floor "+(index*5+5)+" claimed";
            return "Reward  "+(index*5+5);
        }
        void RequestShard(int action){
            if(DespairSlot.Busy)return;
            if(!DespairSlot.Ready){DespairSlot.Read(this);return;}
            if(action<9&&pending!=action){pending=action;return;}
            pending=-1;DespairSlot.Request(this,action);
        }
        void ShardMenu(){
            Bar(20,18,920,504,dark);
            Bar(20,18,920,3,ink[2]);
            Text(48,30,244,38,"DESPAIR SHARDS",23,gold);
            Text(302,30,333,38,"Equipped    /    "+DespairSlot.Names[DespairSlot.Selected],20,ink[2]);
            Text(643,30,262,38,DespairSlot.Balance+"  fragments",22,ivory);
            Text(50,69,860,30,"Clear Supreme 50 at level 91 to enter Abyssal. Infernal opens at 101 and Eclipse at 111.",16,mist);
            int earned=0;
            for(int i=0;i<6;i++){
                bool got=(DespairSlot.Milestones&(1<<i))!=0;
                int count=i==5?5:i+2;
                if(got)earned+=count;
                int x=44+146*i;
                Bar(x,104,141,38,got?new Color32(32,72,70,255):new Color32(44,39,52,255));
                Text(x,104,141,38,(i==5?"50 seals":"F"+(10*i+10))+"   "+(got?"Done":"+"+count),17,got?ink[2]:ivory);
            }
            Text(45,145,870,31,"This week    "+earned+" / 25      •      Shared across all three leagues      •      Resets Monday UTC",17,mist);
            for(int n=1;n<=8;n++){
                int x=45+(n-1)%4*219,y=183+(n-1)/4*54;
                bool owned=DespairSlot.Owns(n);
                if(Tap(x,y,210,46,DespairSlot.Names[n]+(n==DespairSlot.Selected?"  •":""),
                    n==focus?gold:owned?ink[2]:mist)){focus=n;pending=-1;DespairSlot.Note="";}
            }
            Text(45,292,870,49,DespairSlot.Effects[focus],20,ivory);
            bool have=DespairSlot.Owns(focus),active=DespairSlot.Selected==focus;
            string note=DespairSlot.Busy?"Checking fragments...":DespairSlot.Note;
            if(pending>=0)note="Spend "+(pending==0?100:200)+" fragments? Tap Confirm again to spend.";
            if(note=="")note="One active shard. Random unlocks always give a shard you do not own.";
            Text(45,343,870,40,note,18,ink[2]);
            if(!DespairSlot.Ready){
                if(Tap(320,395,320,52,"Refresh",gold))DespairSlot.Read(this);
            }else{
                int action=active?9:have?focus+9:focus;
                if(Tap(46,395,415,52,active?"Unequip":have?"Equip "+DespairSlot.Names[focus]:
                       pending==focus?"Confirm   /   200":"Unlock "+DespairSlot.Names[focus]+"   /   200",gold))RequestShard(action);
                if(DespairSlot.Owned!=255&&Tap(485,395,427,52,pending==0?"Confirm   /   100":"Random new shard   /   100",ivory))RequestShard(0);
            }
            if(Tap(326,462,308,42,pending>=0?"Cancel":"Back to routes",mist)){
                if(pending>=0)pending=-1;else shards=false;
            }
        }
    }
}
