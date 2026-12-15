using UnityEngine;

namespace Ire
{
    public static class CampaignDamage
    {
        enum Rule { Native, Round, Guard, Leader, LateLeader }

        // Eight first-run encounters reuse early mini-bosses. Their strongest
        // noncritical moves deal under 1% of level-matched base HP in base gear.
        // Match both fields so their first appearances and NG+ keep native power.
        static Rule Leader(int map, int id)
        {
            switch (map)
            {
                case 20016: case 20018: if (id == 15100) return Rule.Leader; break; // Ash
                case 20023: if (id == 15000) return Rule.Leader; break;             // Deadman
                case 20024: case 20028: if (id == 15500) return Rule.Leader; break; // Meadow Man
                case 20026: if (id == 15300) return Rule.Leader; break;             // Soldier
                case 20049: if (id == 15200) return Rule.LateLeader; break;         // Hellhound
                case 20053: if (id == 15400 || id == 15500) return Rule.LateLeader; break;
            }
            return Rule.Round;
        }

        static Rule Contact(Affect_Damage hit, MoveController target)
        {
            var hero = target as PlayerController;
            if (hero == null || hit == null || hit.GetType() != typeof(Affect_Damage) ||
                hit.GetAffectType() != AffectType.Damage || hit.IsDot ||
                hit.IsGuarded() || hit.IsEvaded()) return Rule.Native;
            // NPCs, companions and net players also inherit MonsterController.
            var foe = hit.Creator as MonsterController;
            if (foe == null || foe.MonsterIndex <= 0 || foe.TeamType == hero.TeamType ||
                (foe.GetType() != typeof(MonsterController) && foe.GetType() != typeof(BossController)))
                return Rule.Native;
            var quest = GameMgr.game_data;
            var game = Attire.CurrentGame;
            if (quest == null || game == null || game.CurProcess != GameMgr.GameProcess.Play ||
                game.IsSuspend || game.LocalPlayer != hero || hero.IsNetPlayer() ||
                hero.HP == null || !hero.HP.IsAlive || hero.HP.IsInvincible)
                return Rule.Native;

            if (!(game is NormalQuestMgr))
                return game is DungeonMgr || game is DespairMgr || game is WorldBossMgr ||
                    game is TimeCrackMgr || game is BloodMemoryMgr ? Rule.Round : Rule.Native;
            if (quest.Index < 20001 || quest.Index > 20062 || quest.QuestLevel < 1 ||
                quest.QuestLevel > 6 || Gauntlet.Fighting()) return Rule.Native;
            if (quest.QuestLevel != 1) return Rule.Round;
            return foe is BossController ? Leader(quest.Index, foe.MonsterIndex) : Rule.Guard;
        }

        // Some low-attack Dual contacts in a later cycle are positive after
        // mitigation but below one. Round only these contacts up before the
        // normal equipment and mode modifiers. Respect intentional non-hits.
        static bool PositivePlayerHit(Affect_Damage hit, MoveController target)
        {
            if (hit == null || hit.GetType() != typeof(Affect_Damage) ||
                hit.GetAffectType() != AffectType.Damage || hit.IsDot || hit.IsGuarded() || hit.IsEvaded()) return false;
            var hero = hit.Creator as PlayerController;
            var foe = target as MonsterController;
            if (hero == null || hero.IsNetPlayer() || foe == null || foe.TeamType == hero.TeamType ||
                foe.MonsterIndex <= 0 || (foe.GetType() != typeof(MonsterController) &&
                foe.GetType() != typeof(BossController)) || foe.HP == null || !foe.HP.IsAlive ||
                foe.HP.IsInvincible || BossArt.PhaseGuard(foe) || foe.BackAttackTo != null ||
                (foe.BackAttackBy != null && foe.BackAttackBy != hero) ||
                (foe is BossController && foe.PartAttackBy != null) ||
                foe.CharacterAnimation == null || foe.CharacterAnimation.IsUntouchable()) return false;
            var game = Attire.CurrentGame;
            var quest = GameMgr.game_data;
            if (game == null || quest == null || game.IsSuspend || game.LocalPlayer != hero ||
                game.CurProcess != GameMgr.GameProcess.Play || hero.HP == null || !hero.HP.IsAlive)
                return false;
            if (game is NormalQuestMgr)
                return quest.Index >= 20001 && quest.Index <= 20062 && quest.QuestLevel >= 1 &&
                    quest.QuestLevel <= 6 && !Gauntlet.Fighting();
            return game is DungeonMgr || game is DespairMgr || game is WorldBossMgr ||
                   game is TimeCrackMgr || game is BloodMemoryMgr;
        }

        // Native CalculateDamage has already applied crit, range and status.
        // Scale the mitigation ratio only. No flat damage or player HP scaling.
        public static float Scale(float amount, Affect_Damage hit, MoveController target,
                                  float raw, float mitigated)
        {
            if (!(amount > 0f && raw > 0f && mitigated > 0f)) return Mathf.Floor(amount);
            if (amount < 1f && PositivePlayerHit(hit, target)) return 1f;
            Rule rule = Contact(hit, target);
            switch (rule)
            {
                case Rule.Guard:
                    return amount * Mathf.Clamp(.20f * raw / mitigated, 1.15f, 4f);
                case Rule.Leader:
                case Rule.LateLeader:
                    // Keep native rounding when defense already passes this much.
                    bool late = rule == Rule.LateLeader;
                    float factor = Mathf.Clamp((late ? .30f : .20f) * raw / mitigated, 1f, late ? 6f : 4f);
                    if (factor > 1f) return amount * factor;
                    goto case Rule.Round;
                case Rule.Round:
                    // Preserve a positive fraction until after equipment modifiers.
                    return amount < 1f ? amount : Mathf.Floor(amount);
                default: return Mathf.Floor(amount);
            }
        }

        // Called once at PlayerController.OnDamage, after both equipment hooks.
        // Never turn a miss, full block or zero-power effect into chip damage.
        public static float Finish(float amount, Affect_Damage hit, MoveController target)
        {
            return amount > 0f && amount < 1f && Contact(hit, target) != Rule.Native ? 1f : amount;
        }

        public static string Display(float amount)
        {
            return amount > 0f && amount < 1f ? "<1" : Mathf.FloorToInt(amount).ToString();
        }
    }
}
