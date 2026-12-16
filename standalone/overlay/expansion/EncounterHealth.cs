using BMNet;

namespace Ire
{
    public static class EncounterHealth
    {
        // Runs once at the end of MonsterController.SetAbility. The native reset
        // has already initialized stability decay from the unmodified MaxHP.
        // Re-read the catalog on every spawn, including pooled or revived actors.
        public static void Spawn(MonsterController actor)
        {
            var quest = GameMgr.game_data;
            if (quest == null || actor == null || actor.HP == null || actor.MonsterIndex <= 0 ||
                (actor.GetType() != typeof(MonsterController) && actor.GetType() != typeof(BossController))) return;
            var game = Attire.CurrentGame;
            int percent;
            if ((game is NormalQuestMgr || game is StoryQuestMgr) &&
                quest.Index >= 20001 && quest.Index <= 20063 &&
                quest.QuestLevel >= 1 && quest.QuestLevel <= 6 && !Gauntlet.Fighting())
                percent = 160;
            else if (game is TimeCrackMgr || (game is GuildRaidMgr && quest.Index == 175508))
            {
                // The two Mot bodies use a guild arena but retain the Rift packet.
                // The packet also names the King's shadow, Morgan's guards and the
                // second half of the Throne. Ignore unrelated summoned minions.
                var room = GameMgr.response as Res_CreateCrack;
                if (room == null || room.crack_index != quest.Index || room.boss_data == null) return;
                bool listed = false;
                foreach (var entry in room.boss_data)
                    if (entry != null && entry.spawner_type == SpawnerType.Boss && entry.index == actor.MonsterIndex)
                    {
                        listed = true;
                        break;
                    }
                if (!listed) return;

                // The three early hunts have high card IDs. Always use the tab
                // difficulty from the card, independent of the borrowed scene.
                int depth = EditionMap.RiftDepth(quest.Index);
                if (depth < 1) return;
                percent = depth == 1 ? 150 : depth == 2 ? 130 : 120;
            }
            else return;

            var row = SystemDataMgr.Instance.MonsterMgr.Find(actor.MonsterIndex);
            // EndingMgr removes the scripted Drako after his warp action.
            if (row == null || row.MaxHP <= 0 || row.MaxHP >= 99999999) return;
            actor.HP.health = actor.HP.maxHealth = (row.MaxHP * (long)percent + 50) / 100;
        }
    }
}
