using System.Collections.Generic;
using BMNet;

namespace Ire {
    public static class ForgePreview {
        static readonly int[] Orbs = {98205,98207,98206,98208};

        // Build a per-selection list. Never change the recipe shared by
        // other weapons, including other copies with different polish.
        public static SDataRecipe.Material[] Needed(SDataRecipe.Material[] source, InventoryData item) {
            var data=SystemDataMgr.Instance.ItemMgr.Find(item.item_index,false);
            var caps=data.Lookup;
            var result=new List<SDataRecipe.Material>();
            foreach(var m in source){
                int n=m.Index, other=0;
                if(n==98200){
                    if(item.bonusattack>=caps.BonusAttackPower)continue;
                }else if(n>=98201&&n<=98204){
                    if(item.bonuselement>=caps.BonusElementPower)continue;
                    int b=PowerMap.Secondary(data.Index);
                    if(b>=0)other=98201+b;
                }else if(n>=98205&&n<=98208){
                    if(item.bonusabnormal>=caps.BonusAbnormalPower)continue;
                    int t=PowerMap.SecondStatus(data.Index);
                    if(t>=0)other=Orbs[t];
                }
                // Use a sufficient alternate stack before suggesting a
                // gem purchase. The dialog and its request share this list.
                if(other!=0){
                    var primary=Player.Instance.InvenMgr.GetOwnItemByIndex(n);
                    var alternate=Player.Instance.InvenMgr.GetOwnItemByIndex(other);
                    if((primary==null || primary.item_count<m.Value || primary.is_lock) &&
                       alternate!=null && !alternate.is_lock && alternate.item_count>=m.Value)n=other;
                }
                result.Add(new SDataRecipe.Material{Index=n,Value=m.Value});
            }
            return result.ToArray();
        }

        // RefreshList calls SetMaterialData for all three controls. A
        // missing item means an unused slot. Missing inventory, on the
        // other hand, must still show the required material with zero owned.
        public static bool ShowIngredient(dfControl control, SDataItem item) {
            if (control == null) return false;
            bool used = item != null;
            control.IsVisible = used;
            return used;
        }

        public static int BridgeGold(SDataDespair floor) {
            int n=floor.QuestIndex-270000;
            return floor.RewardGold * (n>=1 && n<=50 && (n%5==0 || n==38)?2:1);
        }
    }
}
