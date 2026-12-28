using System.Collections.Generic;

namespace Ire {
    public static class SalvagePreview {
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
