using System;
using UnityEngine;

namespace Ire
{
    // Reuse the journal's full-screen input guard, back button and safe area.
    public sealed partial class Journey
    {
        static readonly string[] seasons = {
            "Halloween", "Chuseok", "Christmas", "New Year", "Lunar New Year", "Anniversary"
        };
        static readonly string[] bonuses = {
            "Spend 2,000 gems to receive 600 gems in your Inbox.",
            "World Boss entry costs half the usual Bones, rounded up.",
            "Each World Boss win adds a Rift offering. Its tier depends on the boss.",
            "Earn 20% extra XP in campaign battles.",
            "Earn 20% extra XP from World Bosses.",
            "Earn 20% extra XP in Rifts.",
            "Earn 20% extra XP in Lost Corridor dungeons.",
            "Earn 20% extra gold in campaign battles.",
            "Earn 20% extra gold from World Bosses.",
            "Earn 20% extra gold in Rifts.",
            "Earn 20% extra gold in Lost Corridor dungeons.",
            "Save 20% on eligible Money shop purchases paid in game currency.",
            "Save 20% on eligible Forge shop purchases.",
            "Save 50% on eligible Mileage shop purchases."
        };
        static readonly string[] seals = {
            "Icon_Event_Halloween_01", "Icon_Event_Chuseok_01", "Icon_Material_Offering_Santa",
            "Icon_Unknown_Item_05", "Icon_Material_Amber_01", "Icon_Gem"
        };
        static readonly string[] klausNames = {"Deep","Deeper","Deepest"};
        static readonly Color coal=Ink(0x141316), slab=Ink(0x262124), rim=Ink(0x755c41),
            copper=Ink(0xc79055), ash=Ink(0xc9bfb3), wine=Ink(0x452322);
        readonly int[] eventOrder = new int[6];
        readonly Texture[] sealArt = new Texture[6];
        readonly Rect[] sealRegion = new Rect[6];
        int selectedEvent, shownDay=-1, shownTheme=-1, shownOther=-1;

        public static void OpenEvents(){
            CampMgr c=CampMgr.Instance;
            if(c==null || c.IsTutorial || PopupMgr.curPopup!=null || Blocked())return;
            Journey book=Attach(c);
            book.camp=c;
            book.shownTheme=-1;
            book.tab=4;
            book.open=true;
            book.FindSeals();
            Festival.Refresh(c);
        }

        // Reuse already loaded native item art. A missing atlas never blocks a page.
        void FindSeals(){
            var loaded=Resources.FindObjectsOfTypeAll(typeof(dfAtlas));
            foreach(var obj in loaded){
                var atlas=obj as dfAtlas;
                if(atlas==null || atlas.Material==null)continue;
                for(int i=0;i<seals.Length;i++){
                    if(sealArt[i]!=null)continue;
                    var sprite=atlas[seals[i]];
                    if(sprite==null || sprite.region.width<=0)continue;
                    sealArt[i]=atlas.Material.mainTexture;
                    sealRegion[i]=sprite.region;
                }
            }
        }

        void Arrange(Festival.Details f){
            if(shownTheme==f.ire_theme && shownOther==f.ire_other && shownDay==f.ire_day)return;
            shownTheme=selectedEvent=f.ire_theme;
            shownOther=f.ire_other;
            shownDay=f.ire_day;
            int index=0;
            eventOrder[index++]=shownTheme;
            if(shownOther>=0 && shownOther<6 && shownOther!=shownTheme)eventOrder[index++]=shownOther;
            for(int i=0;i<6;i++)if(i!=shownTheme&&i!=shownOther)eventOrder[index++]=i;
        }

        void SeasonButton(int id,int y){
            bool active=id==shownTheme||id==shownOther;
            bool selected=selectedEvent==id;
            Rect area=new Rect(32,y,233,60);
            bool hover=area.Contains(Event.current.mousePosition);
            Box(32,y,233,60,selected?copper:active?rim:Ink(0x413537));
            Box(34,y+2,229,56,selected?wine:hover?Ink(0x352d2c):slab);
            if(active)Box(32,y,5,60,teal);
            if(sealArt[id]!=null){
                GUI.DrawTextureWithTexCoords(new Rect(44,y+10,40,40),sealArt[id],sealRegion[id]);
            }
            int x=sealArt[id]!=null?89:46;
            Text(x,y+1,262-x,active?34:58,seasons[id],id==4?19:21,selected?gold:active?paper:ash);
            if(active)Text(x,y+30,164,25,"ACTIVE",15,teal);
            if(GUI.Button(area,"",touch))selectedEvent=id;
        }
        static string Wins(int n){return n+(n==1?" win":" wins");}
        void Meter(int y,int value,int target){
            Box(307,y,598,10,Ink(0x493a37));
            float fraction=Mathf.Clamp01((float)value/target);
            if(fraction>0)Box(307,y,598*fraction,10,value>=target?teal:gold);
            if(target<=10)for(int i=1;i<target;i++)Box(306+i*598f/target,y,2,10,coal);
        }
        void RewardLine(int y,string label,string amount,Color tone){
            Text(304,y,393,36,label,21,paper);
            var anchor=face.alignment;
            face.fontSize=20;face.normal.textColor=tone;face.alignment=TextAnchor.MiddleRight;
            GUI.Label(new Rect(686,y,222,36),amount,face);
            face.alignment=anchor;
        }
        void Letter(int y,string item,int target,int n,bool active){
            RewardLine(y,item,!active?"At "+Wins(target):n>=target?"Sent to Inbox":
                Math.Min(n,target)+" / "+Wins(target),active&&n>=target?teal:gold);
            if(active)Meter(y+39,n,target);
        }
        void Christmas(Festival.Details f,bool active){
            int n=f.ire_wins, remaining=5-n%5;
            string next=active&&f.ire_klaus>=97600&&f.ire_klaus<=97602?
                klausNames[f.ire_klaus-97600]+" Klaus offering":"Klaus offering";
            RewardLine(145,active?"Next   "+next:next,active?Wins(remaining)+" left":"Every 5 wins",gold);
            if(active)Meter(183,n%5,5);
            Text(304,198,605,54,active?
                (n/5)+(n/5==1?" offering earned. ":" offerings earned. ")+"One goes to Inventory every 5 wins.":
                "Every fifth win adds an offering to Inventory. The tier rotates through your unlocked depths.",19,ash);
            Letter(261,"30 Memory II",10,n,active);
            Text(304,319,605,50,"Sent to your Inbox once at 10 wins. Use Composite on 100 Memory II for an Otherworldly relic.",18,ash);
            Text(304,373,605,66,active&&f.ire_klaus_unlocked==0?
                "Keep your offering. Clear campaign 7-6 on NG to summon Deep Klaus.":
                "Use the offering to summon Klaus in its Rift. Clear 7-6 on NG, NG+2 and NG+4 to unlock tiers I, II and III.",18,teal);
        }
        void Harvest(Festival.Details f,bool active,bool pumpkin){
            int held=pumpkin?f.ire_pumpkins:f.ire_pouches;
            string token=pumpkin?"Hallow Pumpkins":"Fortune Pouches";
            RewardLine(145,"10 "+token,"Per win",gold);
            if(active){
                Meter(183,held,100);
                Text(304,198,605,44,held+" held   /   "+(held>=100?
                    (held/100==1?"1 box ready":held/100+" boxes ready"):
                    Wins((109-held)/10)+" to the next box"),19,teal);
            }
            Text(304,243,605,64,"Select a stack in Inventory and use Composite on 100 tokens. Appraise the reward box.",19,paper);
            Text(304,308,605,59,"10% chance of S+ Rift or Expansion gear. Otherwise get a Rift Shard, Amber or a Feronia material.",18,ash);
            if(pumpkin)Letter(377,"Deathly Cloak",10,f.ire_wins,active);
            else Text(304,371,605,68,"Repeat as often as you like. Your unused pouches carry over after the event.",18,teal);
        }
        void Gift(Festival.Details f,bool active,int id){
            Letter(149,id==3?"300,000 gold and a New Year S+ Box":
                id==4?"100 Amber (B) and Feronia parts":"1,250 gems",5,f.ire_wins,active);
            string detail=id==3?"Appraise the box in Inventory for a Normal S+ weapon or armour piece.":
                id==4?"You also get 15 Feronia's Splinters and 15 Feronia's Shreds. Collect all three stacks in your Inbox.":
                "Open your Inbox to collect the gems once you have five victories.";
            Text(304,218,605,94,detail,21,paper);
            Box(306,328,597,1,rim);
            Text(304,342,605,91,active&&f.ire_wins>=5?
                "Complete. This gift went to your Inbox. Extra wins do not send another gift today.":
                "Win 5 fights during this event. The gift goes to your Inbox automatically, once per event.",20,teal);
        }
        void DailyBonus(Festival.Details f){
            int b=f.event_type;
            if(b<0||b>=bonuses.Length)return;
            Text(35,472,149,67,"Daily bonus",22,gold);
            if(b==0){
                string status=f.ire_spent>=2000?"600 gems sent to Inbox":
                    f.ire_spent+" / 2,000 spent";
                Text(185,471,490,70,"Spend 2,000 gems for 600 gems back. Check your Inbox.",19,paper);
                Text(667,470,264,68,status,18,teal,true);
            }else Text(182,470,745,71,bonuses[b],20,paper);
        }
        void EventBook(){
            Box(-1500,-1500,3960,3570,new Color(.01f,.01f,.014f,.86f));
            Box(12,9,936,552,rim);Box(14,11,932,548,coal);
            Box(15,12,930,3,copper);
            Text(34,16,238,34,"Events",27,gold);
            if(Button(815,23,110,51,"Close",false,20)){Close();return;}
            var f=Festival.Current;
            int left=Festival.Remaining;
            if(f.ire_theme<0 || f.ire_theme>=6 || f.event_status!=1 || left<=0){
                Text(110,195,740,97,"Checking today's events...",23,paper,true);
                if(Button(363,320,234,53,"Refresh"))Festival.Refresh(camp);
                return;
            }
            Arrange(f);
            string time=Festival.TimeLeft(left);
            Text(34,49,237,30,"Time left   "+time,19,teal);
            Text(273,17,537,29,"Win Rifts, World Bosses or new Bridge floors.",21,paper,true);
            Text(261,47,550,30,shownOther>=0?
                "Both events count these wins, including Echo Replay.":
                "Echo Replay counts for Rifts and World Bosses.",18,ash,true);
            Box(32,84,895,1,rim);
            for(int k=0;k<6;k++)SeasonButton(eventOrder[k],94+61*k);
            Box(280,95,647,353,slab);
            Box(280,95,647,3,rim);
            bool active=selectedEvent==shownTheme||selectedEvent==shownOther;
            Text(304,101,335,43,seasons[selectedEvent],26,gold);
            Text(639,101,269,43,active?Wins(f.ire_wins)+" this event":"Preview",20,active?teal:ash,true);
            if(selectedEvent==2)Christmas(f,active);
            else if(selectedEvent<2)Harvest(f,active,selectedEvent==0);
            else Gift(f,active,selectedEvent);
            Box(32,459,895,1,rim);
            DailyBonus(f);
        }
    }
}
