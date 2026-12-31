using System.Collections.Generic;
using BMNet;

namespace Ire {
    public static class SalvagePreview {
        static bool Memory(int index) { return index >= 97750 && index <= 97756; }

        // ComposeConfirm uses one target for both the main unit and the 99
        // ingredients. Only its preview gets a pooled count. InventoryMgr
        // still owns the real serials and receives a balance for each debit.
        public static InventoryData Pool(InventoryData selected, List<InventoryData> bag) {
            if (selected == null || !Memory(selected.item_index) || selected.is_lock || selected.item_state != 0)
                return selected;
            int count = 0;
            InventoryData owned = null;
            foreach (var item in bag) {
                if (item == null || item.item_index != selected.item_index || item.is_lock ||
                    item.item_state != 0 || item.item_count <= 0) continue;
                if (item.inven_sn == selected.inven_sn) owned = item;
                count = System.Math.Min(999, count + item.item_count);
            }
            if (owned == null || owned.item_count == count) return owned ?? selected;
            return new InventoryData { inven_sn=owned.inven_sn, item_index=owned.item_index,
                item_type=owned.item_type, item_count=count };
        }

        public static InventoryData ComposeTarget(InventoryData selected) {
            if (selected == null || !Memory(selected.item_index)) return selected;
            return Pool(selected, Player.Instance.InvenMgr.GetOwnItemsByCategory(ItemCategory.Expendable));
        }

        public static int InventoryCount(InventoryMgr bag, int index) {
            if (!Memory(index)) return bag.GetOwnItemCount(index);
            int total = 0;
            foreach (var item in bag.GetOwnItemsByCategory(ItemCategory.Expendable))
                if (item.item_index == index && !item.is_lock && item.item_state == 0)
                    total += item.item_count;
            return total;
        }

        public static void LockedStack(InventoryItemInformation panel, InventoryData slot) {
            if (slot == null || !slot.is_lock || !(Memory(slot.item_index) || Memory(slot.item_index-10))) return;
            // Harvest normally hides the unlock action, even for a saved lock.
            panel.lock_button.IsVisible = true;
            panel.item_count.Text = slot.item_count + " locked";
            panel.upgrade_button.IsEnabled = false;
            panel.appraise_button.IsVisible = false;
        }

        public static bool RelicError(int error) {
            if (error != 10405 && error != 10406) return false;
            var camp = CampMgr.Instance;
            if (camp != null) {
                camp.EnableClose(true);
                camp.AddToast(error == 10405 ? "Win one Rift V fight to unlock Relic V." :
                    "Win one Rift VI fight to unlock Relics VI and VII.");
            }
            return true;
        }

        internal static void Gain(Dictionary<int,int> totals, int id, int count) {
            int held;
            totals.TryGetValue(id, out held);
            totals[id] = checked(held + count);
        }

        // Called once per selected item, before the native reward panel is drawn.
        public static void Add(Dictionary<int,int> totals, SDataItem item) {
            Gain(totals, item.DisassembleRewardIndex, item.DisassembleRewardAmount);
            SalvageTable.Add(totals, item);
        }

        // Reward icons bind a catalog item. Only the input list binds inventory wrappers.
        public static bool ViewReward(object data) {
            var item = data as SDataItem;
            if (item == null) return false;
            CampMgr.Instance.ItemInformation<SDataItem>(item);
            return true;
        }
    }
}
