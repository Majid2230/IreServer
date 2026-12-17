using System;
using System.Collections.Generic;
using BMNet;

namespace Ire
{
    // A boss can drop the same fragment the player carved. The vanilla
    // recorder immediately combines their counts and mutates the first
    // object, so an ID alone cannot tell which pickup reached the player.
    public static class DungeonLoot
    {
        static WeakReference owner;
        static readonly HashSet<ItemData> collected = new HashSet<ItemData>();

        public static void Record(QuestRecorder recorder, ItemData[] drops)
        {
            if (!(GameMgr.response is Res_CreateDungeon) || drops == null) return;
            if (owner == null || !Object.ReferenceEquals(owner.Target, recorder)) {
                owner = new WeakReference(recorder);
                collected.Clear();
            }
            // BossSpawner passes the original ItemData references to DropItem.
            foreach (var drop in drops)
                if (drop != null && drop.item_index > 0) collected.Add(drop);
        }

        public static void Clear(QuestRecorder recorder)
        {
            if (owner != null && Object.ReferenceEquals(owner.Target, recorder)) {
                collected.Clear();
                owner = null;
            }
        }

        public static List<ItemData> Receipt(QuestRecorder recorder)
        {
            var report = recorder.DropItems;
            var run = GameMgr.response as Res_CreateDungeon;
            if (run == null || run.dungeonData == null || owner == null ||
                !Object.ReferenceEquals(owner.Target, recorder)) return report;
            foreach (var room in run.dungeonData) {
                if (room == null || room.boss_data == null ||
                    (room.dungeon_index != 215003 && room.dungeon_index != 215013 &&
                     room.dungeon_index != 215023)) continue;
                foreach (var boss in room.boss_data) {
                    if (boss == null || boss.drop_items == null) continue;
                    foreach (var roll in boss.drop_items) {
                        if (roll == null || roll.item_index <= 0 || collected.Contains(roll)) continue;
                        // No matching break means the server can already
                        // recover the full missing amount from its saved roll.
                        if (!Carved(boss.parts1_item, roll) && !Carved(boss.parts2_item, roll) &&
                            !Carved(boss.parts3_item, roll)) continue;
                        for (int n = 0; n < report.Count; n++) {
                            var old = report[n];
                            if (old.item_index != roll.item_index) continue;
                            // Copy on write. A retry must not mutate the
                            // recorder or the paid response a second time.
                            report[n] = new ItemData { item_index = old.item_index, item_type = old.item_type,
                                inven_sn = old.inven_sn, item_count = old.item_count + roll.item_count };
                            break;
                        }
                    }
                }
            }
            return report;
        }

        static bool Carved(ItemData part, ItemData roll)
        {
            return part != null && part.item_index == roll.item_index && collected.Contains(part);
        }
    }
}
