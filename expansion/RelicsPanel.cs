using System;
using System.Collections.Generic;
using BMNet;
using UnityEngine;

namespace Ire
{
    public static partial class Relics
    {
        static readonly string[] names={"Weapon","Helm","Chest","Legs","Hands","Boots","Cape"};
        static readonly string[] pages={"Traits","Compare","Evolve","Appearance","Awaken"};
        static int slot,page,offset;
        static long chosen,confirm;
        static int confirmSource,confirmIndex;
        static InventoryData confirmItem;
        static List<InventoryData> cache;
        static int cacheSlot=-1;
        static float refreshed;
        static long cachedProfile;
        static bool details;
        static float expires;
        static GUIStyle label,button;
        static readonly Color gold=new Color(1,.81f,.48f),mint=new Color(.53f,.94f,.86f),
            mist=new Color(.73f,.80f,.87f),ink=new Color(.07f,.1f,.13f,.97f);
        static string Name(SDataItem data){return data==null?"Empty":Util.LocalizedNameString(data.Localize);}
        static string Title(InventoryData item){
            return item==null?"Empty":Name(Data(item))+"  G"+Data(item).Grade+" +"+item.transcendence_level;
        }
        static string Trait(SDataItem data){
            string text=Gift(data);
            if(text.Length>0)return text;
            Invoke(Line(data),new Strike(),out text);
            return text;
        }
        public static void Describe(ItemInformation panel,SDataItem data){
            if(panel==null||panel.description_label==null||data==null)return;
            string trait=Attire.Description(data.Index);
            if(trait!=null){panel.description_label.Text=trait;return;}
            string text=Trait(data);
            if(Family(data)>0)text="Set   2 pieces: -2% taken   /   5: -5% taken, +2% dealt";
            if(text.Length>0 && Gift(data)=="")panel.description_label.Text=text+"\n"+panel.description_label.Text;
            else if(data.Group=="Abyss4_0"||data.Group=="Abyss4_5")
                panel.description_label.Text=text+"\n"+panel.description_label.Text;
        }
        static void Fill(float x,float y,float w,float h,Color c){
            var old=GUI.color;GUI.color=c;
            GUI.DrawTexture(new Rect(x,y,w,h),Texture2D.whiteTexture);
            GUI.color=old;
        }
        static void Text(float x,float y,float w,string text,Color color,int size=17,float height=28){
            label.fontSize=size;label.normal.textColor=color;
            GUI.Label(new Rect(x,y,w,height),text,label);
        }
        static bool Button(float x,float y,float w,float h,string text,bool active=false,int size=17){
            var old=GUI.backgroundColor;
            GUI.backgroundColor=active?new Color(.25f,.75f,.69f):new Color(.38f,.48f,.56f);
            button.fontSize=size;
            bool result=GUI.Button(new Rect(x,y,w,h),text,button);
            GUI.backgroundColor=old;
            return result;
        }
        static List<InventoryData> ListItems(){
            long profile=WebController.Instance.character_sn;
            if(cache!=null&&cacheSlot==slot&&cachedProfile==profile&&Time.realtimeSinceStartup-refreshed<.5f)
                return cache;
            if(cachedProfile!=profile){offset=0;chosen=confirm=0;}
            refreshed=Time.realtimeSinceStartup;
            cacheSlot=slot;cachedProfile=profile;
            var items=slot==0?Inventory.GetOwnItemsByCategory((ItemCategory)0):
                       Inventory.GetOwnItemsByType((ItemType)(99+slot));
            var active=Inventory.GetEquippedItem(slots[slot]);
            if(active!=null){
                for(int k=items.Count-1;k>=0;k--)if(items[k].inven_sn==active.inven_sn)items.RemoveAt(k);
                items.Insert(0,active);
            }
            if(slots[slot]==EquipSlot.Cape)
                items.RemoveAll(delegate(InventoryData item){return item.item_index==RemoveCloak;});
            return cache=items;
        }
        static InventoryData Pick(){
            var list=ListItems();
            if(list.Count==0){chosen=confirm=0;offset=0;Text(12,75,250,"No pieces owned",mist);return null;}
            var active=Inventory.GetEquippedItem(slots[slot]);
            int index=list.FindIndex(delegate(InventoryData item){return item.inven_sn==chosen;});
            if(index<0){index=0;confirm=0;}
            var selected=list[index];
            // A refreshed inventory may reuse a serial for an upgraded item.
            if(confirm!=0&&(selected!=confirmItem||selected.item_index!=confirmIndex))confirm=0;
            chosen=selected.inven_sn;
            offset=(index/5)*5;
            for(int k=offset;k<Math.Min(list.Count,offset+5);k++){
                var item=list[k];var data=Data(item);
                string title=Name(data);
                if(title.Length>28)title=title.Substring(0,27)+"…";
                string detail=(active==item?"Worn   ":"")+data.Rarity+"   G"+data.Grade+" +"+item.transcendence_level;
                if(Button(2,54+(k-offset)*60,274,57,title+"\n"+detail,item==selected,15)){
                    selected=item;chosen=item.inven_sn;confirm=0;
                }
            }
            int end=((list.Count-1)/5)*5;
            if(Button(2,360,74,48,"<"))offset=offset==0?end:offset-5;
            if(Button(201,360,75,48,">"))offset=offset==end?0:offset+5;
            // Navigation must never confirm an evolution for a hidden row.
            if(offset!=index/5*5){
                selected=list[offset];chosen=selected.inven_sn;confirm=0;
            }
            Text(102,370,96,(offset/5+1)+" / "+(end/5+1),mist);
            return selected;
        }
        public static void Draw(Rect area){
            if(WebController.Instance==null||Inventory==null)return;
            if(label==null){
                label=new GUIStyle(GUI.skin.label);label.alignment=TextAnchor.MiddleLeft;
                label.wordWrap=true;label.clipping=TextClipping.Clip;
                button=new GUIStyle(GUI.skin.button);button.wordWrap=false;button.clipping=TextClipping.Clip;
            }
            GUI.BeginGroup(area);
            try{
                Fill(0,0,900,416,ink);
                for(int i=0;i<slots.Length;i++)if(Button(i*129,2,125,45,names[i],slot==i)){
                    slot=i;chosen=confirm=0;offset=0;details=false;
                }
                var item=Pick();
                if(item==null)return;
                int origin=Origin(item.item_index);
                int tabs=origin>=0?5:4, width=606/tabs;
                if(page>=tabs){page=0;confirm=0;}
                for(int i=0;i<tabs;i++)if(Button(292+i*width,54,width-4,43,pages[i],page==i,tabs==5?15:17)){
                    page=i;confirm=0;details=false;
                }
                var data=Data(item);
                bool inspect=page==1&&slot!=6;
                if(inspect&&Button(755,99,133,37,details?"Stats":"Details",details,16))details=!details;
                Text(300,104,inspect?451:590,Title(item)+"    /    "+data.Rarity,gold,inspect?16:19);
                Fill(300,137,585,1,new Color(.4f,.47f,.50f));
                if(page==0)Traits(item,data);
                if(inspect){
                    if(details)UpgradeDetails(item,data);
                    else Compare(item,data);
                }
                if(page==1&&slot==6)Cape(item,data);
                if(page==2)Temper(item,data);
                if(page==3)Appearance(item,data);
                if(page==4)Awaken(item,data,origin);
            }finally{GUI.EndGroup();}
        }
        static void Traits(InventoryData item,SDataItem data){
            var current=new Equipment();
            string power=Trait(data);
            int suit=Family(data);
            string attire=Attire.Description(data.Index);
            if(attire!=null){
                string count=Attire.Worn(data.Index,Inventory.GetEquippedItems());
                Text(300,146,585,count??"Independent item",mint,18);
                Text(300,178,580,attire,mist,17,66);
                Text(300,247,585,count==null?"This item does not count toward a suit.":
                    "Ordinary 2 and 5 piece wards still count all rarities.",mist,16);
            }else if(suit!=0){
                Text(300,148,590,"Set match     "+current.Pieces(suit)+" / 5 currently worn",mint,19);
                Text(300,186,590,"2 pieces    -2% incoming hits per matching set",mist);
                Text(300,217,590,"5 pieces    -5% incoming and +2% outgoing in total",mist);
                Text(300,248,590,"Different grades and rarities of this set count together.",mist);
            }else if(slot!=0){
                Text(300,147,590,power!=""?power:slot==6?"Capes have their own shard slots.":"This piece is worn independently.",mint,18,44);
                Text(300,198,590,"It does not count toward a five-piece armor set.",mist);
                Text(300,230,590,"Appearance changes never affect set membership.",mist);
            }else{
                Text(300,147,590,power==""?"No unique weapon trait":power,mint,18,44);
                if(Gift(data)!=""){
                    if(Origin(data.Index)==1||data.Group=="Abyss4_5")
                        Text(300,198,590,"A miss, a new target or a gap over 3 seconds resets the chain.",mist,16);
                    if(Origin(data.Index)>=0)Text(300,230,590,"At S+ MAX, open Awaken to view the Depth IV trade.",gold,16);
                }else{
                    Text(300,198,590,"A chain resets after 2 seconds or a target change.",mist);
                    Text(300,230,590,"Only direct, unguarded hits against monsters count.",mist);
                }
            }
            Fill(300,287,585,1,new Color(.4f,.47f,.50f));
            Text(300,297,590,"Worn gear    /    "+Inventory.PresetCount+" of 16 presets unlocked in Barracks",gold);
            Text(300,332,590,"Ward   "+(Ward(current.pairs,current.full,current.armor)/100f).ToString("0.##")+"%     •     Attack   +"+(current.blade+(current.full?2:0))+"% before weapon trait",mint);
            Text(300,368,590,attire==null?"Hit bonuses include stagger and status buildup.":
                "Skill limits apply. Conditional bonuses are separate.",mist);
        }
        static int Cap(SDataItem d){
            switch(d.TranscendenceIndex){
            case 1:return 40;case 3:return 50;case 4:return 55;
            case 5:return 60;case 6:return 65;case 7:return 70;default:return 0;
            }
        }
        static SDataItem Next(SDataItem data){
            if(data.UpgradeIndex!=0)return Data(data.UpgradeIndex);
            if(data.ComposeIndex==0||slot==6)return null;
            var recipe=SystemDataMgr.Instance.RecipeMgr.Find(data.ComposeIndex);
            return Data(recipe!=null?recipe.ResultIndex:RecipeResult(data.Index));
        }
        static string Channel(SDataItem data,float pool,bool effect,bool second){
            int id=data.Index;
            bool dual=PowerMap.Active(id);
            int kind=dual?PowerView.Kind(id,effect,second):second?-1:
                effect?(int)data.Ability.AbnormalType:(int)data.Ability.ElementType;
            if(kind<0 || kind>=4 || pool==0)return "-";
            if(dual && PowerView.Kind(id,effect,true)>=0)pool=PowerView.Share(pool,effect,second);
            string key=effect?((AbnormalType)kind).ToString():((ElementType)kind).ToString();
            string name=Util.LocalizedNameString(key).Trim();
            return name+" "+pool.ToString("0");
        }
        static void Stats(int column,InventoryData item,SDataItem data,int plus,bool perfect){
            if(data==null||data.Ability==null)return;
            if(perfect)item=new InventoryData{item_index=data.Index,transcendence_level=plus,
                bonusattack=data.Lookup.BonusAttackPower,bonuselement=data.Lookup.BonusElementPower,
                bonusabnormal=data.Lookup.BonusAbnormalPower};
            Ability a=AbilityCalculator.GetItemAbility(item);
            try{
                int x=444+112*column;
                if(slot==0){
                    string[] weapon={a.AttackPower.ToString("0"),
                        Channel(data,a.ElementPower,false,false),Channel(data,a.ElementPower,false,true),
                        Channel(data,a.AbnormalPower,true,false),Channel(data,a.AbnormalPower,true,true),
                        a.Force.ToString(),(a.CriticalRate*.01f).ToString("0.##")+"%"};
                    for(int j=0;j<weapon.Length;j++)Text(x,197+21*j,108,weapon[j],column==1?mint:mist,14,21);
                    Text(x,344,108,"+"+plus+" / "+Cap(data),gold,15,21);
                    return;
                }
                float[] values={a.DefensePower,a.Stability,a.FireResist,a.WindResist,a.ElectronicResist,a.DarknessResist};
                for(int j=0;j<values.Length;j++)Text(x,197+25*j,108,values[j].ToString("0.##"),column==1?mint:mist,16,25);
                Text(x,197+25*values.Length,108,"+"+plus+" / "+Cap(data),gold,15,25);
            }finally{AbilityCalculator.RefundAbilityVariable(a);}
        }
        static void Cape(InventoryData item,SDataItem data){
            var eq=Inventory.GetEquippedItem(slots[slot]);
            Text(300,156,575,"Worn    "+Title(eq),mint);
            Text(300,204,575,"Picked    "+Title(item),gold);
            if(eq!=null)Text(300,249,575,"Shard slots    "+eq.items_socket.Count+" / "+Data(eq).LimitShardSlot+
                "  worn      •      "+item.items_socket.Count+" / "+data.LimitShardSlot+"  picked",mist);
            Text(300,301,575,"Capes use skills and shards instead of grade and plus levels.",mist);
        }
        static void UpgradeDetails(InventoryData item,SDataItem data){
            var next=Next(data);var best=next??data;
            string step=next==null?"No further grade":
                (data.UpgradeIndex==0?"Compose":"Hone   /   "+Math.Max(0,data.UpgradeExp-item.item_exp)+" XP left")+
                "    →    G"+best.Grade+" "+Name(best);
            Text(300,143,585,step,mint,17,42);
            Text(300,190,585,"Shard slots    "+item.items_socket.Count+" / "+data.LimitShardSlot+
                " now      •      "+best.MinShardSlot+" minimum, "+best.LimitShardSlot+" limit at G"+best.Grade,mist,16);
            Text(300,222,585,"Skill slots    "+item.items_skill.Count+" now      •      "+best.MinSkillCount+
                " to "+best.MaxSkillCount+" base at G"+best.Grade,mist,16);
            if(slot==0){
                Text(300,255,585,"Polish     /     rolled now     →     G"+best.Grade+" limit",gold);
                Text(300,290,585,"Physical     "+item.bonusattack+"    →    "+best.Lookup.BonusAttackPower,mist);
                bool dual=PowerMap.Active(best.Index);
                string elements=dual?PowerView.Names(best.Index,false):best.Ability.ElementType.ToString();
                string effects=dual?PowerView.Names(best.Index,true):best.Ability.AbnormalType.ToString();
                Text(300,325,585,"Element total    "+elements+"     "+item.bonuselement+"    →    "+best.Lookup.BonusElementPower,mist);
                Text(300,360,585,"Effect total      "+effects+"     "+item.bonusabnormal+"    →    "+best.Lookup.BonusAbnormalPower,mist);
            }else{
                Text(300,269,585,"Same slot    /    "+data.Type+"    •    Evolution rank "+Rank(item)+" of 3",gold);
                Text(300,312,585,"Honing and composition keep the main item's evolution.",mist,17,48);
            }
        }
        static void Compare(InventoryData item,SDataItem data){
            var eq=Inventory.GetEquippedItem(slots[slot]);var next=Next(data);
            var best=next??data;
            int level=Math.Min(item.transcendence_level,Cap(best));
            Text(300,142,590,"Worn    "+Title(eq),mist,15);
            Text(300,170,142,"Item stats",gold,16);
            string[] headings={"Worn","Picked",next==null?"Best roll":"Next*","At cap*"};
            for(int i=0;i<4;i++)Text(444+112*i,170,108,headings[i],gold,16);
            string[] fields=slot==0?new[]{"Physical","Element 1","Element 2","Effect 1","Effect 2","Stagger","Critical","Level / limit"}:
                new[]{"Defence","Stability","Fire","Wind","Lightning","Dark","Level / limit"};
            int pitch=slot==0?21:25;
            for(int j=0;j<fields.Length;j++)Text(300,197+pitch*j,140,fields[j],mist,16,pitch);
            if(eq!=null)Stats(0,eq,Data(eq),eq.transcendence_level,false);
            Stats(1,item,data,item.transcendence_level,false);
            Stats(2,item,best,level,true);Stats(3,item,best,Cap(best),true);
            Text(300,371,590,(next==null?"Current grade":"G"+next.Grade+"   "+Name(next))+
                "   •   *Max rolls at +"+level+" and +"+Cap(best)+", before skills",mint,15,42);
        }
        // DropQuestIndex is the same route shown by the in-game codex.
        // Co-op rooms and retired IDs already point to their active host.
        // When there are two live sources, use the better stocked one.
        static int Source(SDataItem data){
            int source=0,owned=-1;
            if(data.Index<3000000||data.DropQuestIndex==null)return 0;
            foreach(string route in data.DropQuestIndex){
                int card;
                if(string.IsNullOrEmpty(route)||!int.TryParse(route.Split('_')[0],out card))continue;
                if(!(card>=175300&&card<=175508||card==176050||card==176060||card==176070))continue;
                int stock=Journey.Parts(card);
                if(stock>owned){source=card;owned=stock;}
            }
            return source;
        }
        static void Temper(InventoryData item,SDataItem data){
            if(slot==6){Text(300,165,580,"Evolve a weapon or one of the five armor pieces.",mist);return;}
            int source=Source(data);
            int rank=Rank(item),cost=(rank+1)*2,parts=Journey.Parts(source);
            Text(300,155,580,"Boss parts    "+parts+" owned       /       Evolution    "+rank+" of 3",mint,20);
            Text(300,198,580,slot==0?"Each rank grants +1% outgoing hit power.":"Each rank reduces incoming hit power by 0.25%.",mist);
            Text(300,232,580,source==0?"Materials   /   Any broken boss parts":"Materials   /   "+Util.LocalizedNameString(source.ToString()),mist);
            Text(300,266,580,"Bound to this copy on this device. Selling it loses the ranks.",mist);
            if(rank>=3){Text(300,328,580,"Fully evolved",gold,20);return;}
            if(parts<cost){Text(300,328,580,"Need "+(cost-parts)+" more parts for rank "+(rank+1),gold,19);return;}
            bool ready=confirmItem==item&&confirmIndex==item.item_index&&confirmSource==source&&confirm==item.inven_sn&&Time.realtimeSinceStartup<expires;
            if(Button(300,323,570,60,(ready?"Confirm   /   ":"Evolve   /   ")+"Spend "+cost+" parts for rank "+(rank+1),true,19)){
                if(!ready){confirmItem=item;confirmIndex=item.item_index;confirmSource=source;confirm=item.inven_sn;expires=Time.realtimeSinceStartup+4;return;}
                confirm=0;
                if(Inventory.FindEquipmentItem(item.inven_sn)==item&&Rank(item)==rank&&Journey.Spend(source,cost)){
                    PlayerPrefs.SetInt(RankKey(item),rank+1);PlayerPrefs.Save();worn=null;
                }
            }
        }
        static void Appearance(InventoryData item,SDataItem data){
            var look=Look(data);
            Text(300,154,580,"Style   /   "+data.Type,mint,20);
            Text(300,196,580,look==null?"Equipped appearance":"Using   "+Name(Data(look)),gold,18);
            Text(300,235,580,"Applies to this type in camp and battle. Stats stay equipped.",mist);
            Text(300,268,580,"Keep the source item. Losing it restores the original look.",mist);
            bool changed=false;
            if(Button(300,322,276,60,"Wear this look",true,19)&&data.Prefab!=""&&Inventory.FindEquipmentItem(item.inven_sn)==item){
                PlayerPrefs.SetString(LookKey(data.Type),item.inven_sn.ToString());changed=true;
            }
            if(Button(586,322,286,60,"Restore "+data.Type,false,18)){
                PlayerPrefs.DeleteKey(LookKey(data.Type));changed=true;
            }
            if(changed){
                PlayerPrefs.Save();
                var camp=CampMgr.Instance;
                if(camp!=null&&camp.spawner!=null&&camp.spawner.IsSpawned){camp.Despawn();camp.Spawn();}
            }
        }
    }
}
