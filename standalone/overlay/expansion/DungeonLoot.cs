using System;
using System.Collections.Generic;
using BMNet;

namespace Ire
{
    // A boss can share an ID with a carve or an earlier room's Amber. The
    // recorder immediately combines their counts and mutates the first
    // object, so an ID alone cannot tell which pickup reached the player.
    public static class DungeonLoot
    {
        static WeakReference owner;
        static readonly HashSet<ItemData> collected = new HashSet<ItemData>();

        public static void Record(QuestRecorder recorder, ItemData[] drops)
        {
            if (drops == null || (!(GameMgr.response is Res_CreateDungeon) &&
                !(GameMgr.response is Res_CreateQuest) && !(GameMgr.response is Res_CreateCrack))) return;
            if (owner == null || !Object.ReferenceEquals(owner.Target, recorder)) {
                owner = new WeakReference(recorder);
                collected.Clear();
            }
            // Both spawner types pass their original ItemData references to DropItem.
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

        // If a guard and boss both roll the same weapon, the base recorder
        // merges their IDs. Only add one when the guard was picked up and
        // victory interrupted the matching boss pickup. Leave a missed
        // guard on the ground and let the server cover fully absent IDs.
        public static List<ItemData> CampaignReceipt(QuestRecorder recorder)
        {
            var report = recorder.DropItems;
            var run = GameMgr.response as Res_CreateQuest;
            if (run == null || run.monster_data == null || owner == null ||
                !Object.ReferenceEquals(owner.Target, recorder)) return report;
            for (int n = 0; n < report.Count; ++n) {
                var pickup = report[n];
                if (pickup.item_type < 0 || pickup.item_type > 6 || pickup.item_count != 1) continue;
                bool ordinary = false, missingBoss = false;
                foreach (var actor in run.monster_data) {
                    if (actor == null || actor.drop_items == null) continue;
                    foreach (var drop in actor.drop_items) {
                        if (drop == null || drop.item_index != pickup.item_index) continue;
                        var data = SystemDataMgr.Instance.MonsterMgr.Find(actor.index);
                        if (data == null || String.IsNullOrEmpty(data.Resource)) continue;
                        if (data.Resource.StartsWith("Normal/") && collected.Contains(drop))
                            ordinary = true;
                        if ((data.Resource.StartsWith("Boss/") || data.Resource.StartsWith("LesserBoss/") ||
                             data.Resource.StartsWith("EliteBoss/") || data.Resource.StartsWith("GuildRaid/"))
                            && !collected.Contains(drop)) missingBoss = true;
                    }
                }
                if (ordinary && missingBoss)
                    report[n] = new ItemData { item_index=pickup.item_index, item_type=pickup.item_type,
                        inven_sn=pickup.inven_sn, item_count=2 };
            }
            return report;
        }

        // Two death drops and a carved part can all have the same ID.
        // The service restores the minimum from the saved roll. If a carve
        // is already recorded, only this client knows which objects arrived.
        public static List<ItemData> RiftReceipt(QuestRecorder recorder)
        {
            var report = recorder.DropItems;
            var run = GameMgr.response as Res_CreateCrack;
            if (run == null || run.boss_data == null || run.boss_data.Count < 2 ||
                owner == null || !Object.ReferenceEquals(owner.Target, recorder)) return report;
            RestoreOverlaps(run.boss_data, report);
            return report;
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
                RestoreOverlaps(room.boss_data, report);
            }
            return report;
        }

        static void RestoreOverlaps(IEnumerable<SpawnBossData> actors, List<ItemData> report)
        {
            foreach (var boss in actors) {
                if (boss == null || boss.drop_items == null) continue;
                foreach (var roll in boss.drop_items) {
                    if (roll == null || roll.item_index <= 0 || collected.Contains(roll)) continue;
                    // The server recovers a fully absent ID. If a mob
                    // or carve already put that ID in the recorder, add
                    // only the missed boss object to the outgoing copy.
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
    }
}
