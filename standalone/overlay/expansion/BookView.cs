using System.Collections.Generic;
using BMNet;
namespace Ire
{
    public static class BookView
    {
        // Only read-only Codex callers use these shared lists. The native
        // grade browser sorts and clears its own independent group copy.
        static SDataItemMgr itemSource;
        static InventoryMgr inventorySource;
        static int ownerFrame = -1;
        static readonly Dictionary<string,List<SDataItem>> groups = new Dictionary<string,List<SDataItem>>();
        static readonly Dictionary<string,List<InventoryData>> ownedItems = new Dictionary<string,List<InventoryData>>();
        static readonly List<SDataItem> none = new List<SDataItem>();
        static readonly List<InventoryData> missing = new List<InventoryData>();

        public static void Invalidate(){
            groups.Clear();
            ownedItems.Clear();
            inventorySource = null;
            itemSource = null;
            ownerFrame = -1;
        }

        public static List<SDataItem> Candidates(SDataItemMgr source, string key){
            if(source == null || string.IsNullOrEmpty(key))return none;
            if(itemSource != source){
                Invalidate();
                foreach(var t in source.dataList.Values){
                    if(t == null || string.IsNullOrEmpty(t.Group) || (int)t.Category > 2)continue;
                    List<SDataItem> list;
                    if(!groups.TryGetValue(t.Group,out list))groups.Add(t.Group,list=new List<SDataItem>());
                    list.Add(t);
                }
                itemSource=source;
            }
            List<SDataItem> result;
            return groups.TryGetValue(key,out result) ? result : none;
        }

        // The grade arrows sort and clear this list. Keep it independent
        // from Candidates, including the selected piece from an old save.
        public static List<SDataItem> Browse(SDataItemMgr source, string key, SDataItem selected){
            var result=new List<SDataItem>();
            foreach(var row in Candidates(source,key)){
                if(!EditionMap.RetiredExample(row.Index) || (selected!=null && selected.Index==row.Index))
                    result.Add(row);
            }
            return result;
        }

        public static List<InventoryData> Owned(InventoryMgr bag, string[] keys){
            if(bag == null || keys == null || keys.Length == 0)return missing;
            if(keys.Length!=1)return bag.GetOwnItemsByGroup(keys);
            return Credit(bag, SystemDataMgr.Instance.ItemMgr, UnityEngine.Time.frameCount, keys[0]);
        }

        // Every character starts with this cape. The read-only marker lets
        // the original alarm, sorting and claim button agree after a sale.
        // It is never inserted into InventoryMgr or sent over the wire.
        static readonly List<InventoryData> starter = new List<InventoryData>{
            new InventoryData{item_index=25000,item_count=1}
        };
        public static List<InventoryData> Credit(InventoryMgr bag, SDataItemMgr catalog, int frame, string key){
            var owned=Snapshot(bag,catalog,frame,key);
            if(owned.Count==0 && key=="Classic_25000" && bag!=null && catalog!=null){
                var cloak=catalog.Find(25000,true);
                if(cloak!=null && cloak.Group==key)return starter;
            }
            return owned;
        }

        public static List<InventoryData> Snapshot(InventoryMgr bag, SDataItemMgr catalog, int frame, string key){
            if(catalog==null || bag==null || string.IsNullOrEmpty(key))return missing;
            if(inventorySource!=bag || frame!=ownerFrame || itemSource!=catalog){
                if(itemSource!=catalog)Candidates(catalog,key);
                foreach(var existing in ownedItems.Values)existing.Clear();
                for(int k=0;k<3;k++){
                    var list=bag.GetOwnItemsByCategory((ItemCategory)k,true);
                    if(list==null)continue;
                    foreach(var entry in list){
                        if(entry==null || entry.item_count<=0)continue;
                        var row=catalog.Find(entry.item_index,true);
                        if(row==null || string.IsNullOrEmpty(row.Group))continue;
                        List<InventoryData> current;
                        if(!ownedItems.TryGetValue(row.Group,out current))ownedItems.Add(row.Group,current=new List<InventoryData>());
                        current.Add(entry);
                    }
                }
                inventorySource=bag;
                ownerFrame=frame;
            }
            List<InventoryData> result;
            return ownedItems.TryGetValue(key,out result) ? result : missing;
        }

        public static bool ValidRow(controlCollectListScroll scroll, int index, dfControl row){
            if(index<0 || scroll==null || row==null || !scroll.isActiveAndEnabled)return false;
            var pages=scroll.GetCollectLists();
            return pages!=null && index<pages.Count && pages[index]!=null;
        }

        // Keep the base localized depth string. The older lookup stops at III.
        public static string Depth(string original, int index)
        {
            if(index == 175313) return "V"; // Kerr keeps the paid card ID.
            if(index >= 175300 && index < 175313) return "IV";
            if(index >= 175400 && index < 175413) return "V";
            if(index >= 175500 && index < 175509) return "VI";
            return original;
        }

        public static int Premium(string rarity){
            switch(rarity){
                case "OtherWorldly":return 10;
                case "Hero":return 20;
                case "Legendary":return 30;
                case "Mythical":case "Chaos":return 40;
                default:return 0;
            }
        }
        // A missing piece still has a real minimum rarity. Use that item in
        // the preview, keeping the native cross and disabled claim button.
        public static SDataItem Preview(System.Collections.Generic.List<SDataItem> candidates,int grade){
            SDataItem first=null;
            foreach(var row in candidates){
                // Preserve credit for owned legacy variants. Only hide them
                // when illustrating a piece the player is still missing.
                if(row.Grade<grade || EditionMap.RetiredExample(row.Index))continue;
                if(first==null || Premium(row.Rarity)<Premium(first.Rarity) ||
                   (Premium(row.Rarity)==Premium(first.Rarity) && row.Grade<first.Grade))first=row;
            }
            return first;
        }

        // Compare the best qualifying example for each required group.
        // The lowest of those rarities determines the premium.
        public static void Variants(comCollectList list, SDataCollection page)
        {
            if(list==null || page==null || page.CollectItemGroup==null || page.CollectItemGroup.Length==0)return;
            // The two D and two A milestones used to have identical labels.
            if((int)page.Category!=2 && (page.InfoGrade==5 || page.InfoGrade==20))
                list.labelTitle.Text=list.labelTitle.Text.Replace("(D)","(D MAX)").Replace("(A)","(A MAX)");
            int premium=40;
            for(int n=0;n<page.CollectItemGroup.Length;n++){
                var group=page.CollectItemGroup[n];
                SDataItem best=null;
                foreach(var owned in Credit(Player.Instance.InvenMgr,SystemDataMgr.Instance.ItemMgr,UnityEngine.Time.frameCount,group)){
                    if(owned.item_count<=0)continue;
                    var item=SystemDataMgr.Instance.ItemMgr.Find(owned.item_index,false);
                    if(item==null || item.Grade<page.InfoGrade)continue;
                    if(best==null || Premium(item.Rarity)>Premium(best.Rarity) ||
                        (Premium(item.Rarity)==Premium(best.Rarity) && item.Grade>best.Grade))best=item;
                }
                if(best==null)best=Preview(Candidates(SystemDataMgr.Instance.ItemMgr,group),page.InfoGrade);
                if(best==null){premium=0;continue;}
                premium=System.Math.Min(premium,Premium(best.Rarity));
                if(n>=list.itemLists.Count)continue;
                var slot=list.itemLists[n];
                if(slot==null || slot.bindingButton==null || slot.spriteItem==null || slot.buttonItem==null)continue;
                if(System.Object.ReferenceEquals(slot.bindingButton.data,best))continue;
                slot.bindingButton.data=best;
                slot.spriteItem.SpriteName=best.IconName;
                slot.buttonItem.BackgroundSprite=Util.GetItemRarityFrame(best.Rarity);
            }
            if(!list.bComplete)list.labelRewardValue.Text=(page.GemAmount+premium).ToString();
        }
    }
}
