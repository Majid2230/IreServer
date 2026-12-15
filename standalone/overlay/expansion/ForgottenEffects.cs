using System;
using System.Collections.Generic;
using UnityEngine;

namespace Ire
{
    public static class ForgottenEffects
    {
        const int LanternFang = 0;
        const int HollowHammer = 2;
        const int SoundersRing = 3;
        const int HarborGuard = 4;
        const int AwakenedHarborGuard = 10;
        const float HammerWindow = 3f;
        const float HammerStagger = 1.30f;
        const float RingDamage = 1.08f;

        // A direct attack resolves synchronously inside ActionBase.ApplyAffect.
        // Remember whether each action actually connected before it is destroyed.
        static readonly Dictionary<ActionBase, bool> hammerAttempts = new Dictionary<ActionBase, bool>();
        static ActionBase applyingAction;
        static GameMgr hammerGame;
        static PlayerController hammerHero;
        static MonsterController hammerTarget;
        static int hammerWeapon, hammerTargetIndex, hammerHits;
        static float hammerTime;

        static HitResult resolving;

        struct HitResult
        {
            public Affect_Damage Hit;
            public HP Target;
            public float Damage;
            public bool Applied;
        }

        static GameMgr LocalGame(PlayerController hero)
        {
            if (hero == null || hero.HP == null || !hero.HP.IsAlive || hero.IsNetPlayer())
                return null;
            var game = Attire.CurrentGame;
            return game == null || game.IsSuspend || game is PrologueMgr || game is NetMatchMgr ||
                game.LocalPlayer != hero ? null : game;
        }

        static int Equipped(EquipSlot slot)
        {
            var player = Player.Instance;
            if (player == null || player.InvenMgr == null)
                return 0;
            var item = player.InvenMgr.GetEquippedItem(slot);
            return item == null ? 0 : item.item_index;
        }

        internal static bool IsLine(int id, int line)
        {
            int first = 3200000 + line * 100;
            return id >= first && id < first + 100;
        }

        static bool WeaponLine(int id, int line, string abyssFamily)
        {
            if (IsLine(id, line))
                return true;
            if (id <= 0 || SystemDataMgr.Instance == null)
                return false;
            var item = SystemDataMgr.Instance.ItemMgr.Find(id, false);
            return item != null && item.Group == abyssFamily;
        }

        static void ResetChain()
        {
            hammerHits = 0;
            hammerTarget = null;
            hammerTargetIndex = 0;
        }

        public static void StartAction(ActionBase action, MoveController creator, SDataAction data)
        {
            FinishAction(action);
            if (data == null || data.Target != Target.ToEnemy || String.IsNullOrEmpty(data.AffectName))
                return;
            var hero = creator as PlayerController;
            var game = LocalGame(hero);
            if (game == null)
                return;
            int weapon = Equipped(EquipSlot.Weapons);
            if (hammerGame != game || hammerHero != hero || hammerWeapon != weapon)
            {
                hammerAttempts.Clear();
                ResetChain();
                hammerGame = game;
                hammerHero = hero;
                hammerWeapon = weapon;
            }
            if (!WeaponLine(weapon, HollowHammer, "Abyss4_5"))
                return;
            var affect = creator.GetAffect(data.AffectName);
            if (affect != null && affect.Type == AffectType.Damage && affect.NumDot <= 1)
                hammerAttempts[action] = false;
        }

        public static void FinishAction(ActionBase action)
        {
            bool landed;
            if (hammerAttempts.Count == 0 || !hammerAttempts.TryGetValue(action, out landed))
                return;
            hammerAttempts.Remove(action);
            if (!landed)
                ResetChain();
        }

        public static void ApplyAction(MoveController target, Affect affect, ActionBase action)
        {
            var previous = applyingAction;
            applyingAction = hammerAttempts.Count != 0 && hammerAttempts.ContainsKey(action) ? action : null;
            try
            {
                target.AddAffect(affect);
            }
            finally
            {
                applyingAction = previous;
            }
        }

        public static void Resolve(MoveController target, Affect_Damage hit,
            ref float damage, ref float stability)
        {
            var hero = hit.Creator as PlayerController;
            var foe = target as MonsterController;
            bool outgoing = hero != null && foe != null;
            if (!outgoing)
                hero = target as PlayerController;
            if ((!outgoing && !(hit.Creator is MonsterController)) || hit.IsDot || hit.IsEvaded() ||
                LocalGame(hero) == null || target.HP == null || !target.HP.IsAlive)
            {
                target.OnDamage(hit);
                return;
            }

            Attire.Resolve(hero,foe,hit,ref damage);
            if(outgoing)DespairSlot.Strike(target,hit,ref damage);
            int weapon = Equipped(EquipSlot.Weapons);
            bool leech = outgoing && !hit.IsGuarded() && WeaponLine(weapon, LanternFang, "Abyss4_0");
            bool hammer = outgoing && applyingAction != null && WeaponLine(weapon, HollowHammer, "Abyss4_5");
            bool guard = !outgoing && (IsLine(weapon, HarborGuard) || IsLine(weapon, AwakenedHarborGuard)) &&
                PerfectGuard(hit.IsGuarded(), hit.GetGuardLevel(), damage);

            if (outgoing && !hit.IsGuarded() && damage > 0f && IsLine(Equipped(EquipSlot.Ring), SoundersRing))
            {
                var art = foe.GetComponent<BossArt>();
                if ((foe.Status != null && foe.Status.IsGroggy) || (art != null && art.ForgottenStaggered))
                    damage *= RingDamage;
            }
            if (!leech && !hammer && !guard)
            {
                target.OnDamage(hit);
                return;
            }

            var action = applyingAction;
            float now = Time.time;
            bool same = hammerTarget == foe && hammerTargetIndex == (foe == null ? 0 : foe.MonsterIndex);
            int next = hammer && !hit.IsGuarded() && damage > 0f
                ? NextHammerHit(hammerHits, same, now - hammerTime) : 0;
            if (next == 3)
                stability *= HammerStagger;

            var result = new HitResult { Hit = hit, Target = target.HP };
            var previous = resolving;
            resolving = result;
            try
            {
                target.OnDamage(hit);
            }
            finally
            {
                // RecordDamage updates the active value. Take its final snapshot
                // before restoring any outer hit, including on nested callbacks.
                result = resolving;
                resolving = previous;
            }

            if (hammer)
            {
                if (next > 0 && result.Damage > 0f)
                {
                    if (hammerAttempts.ContainsKey(action))
                        hammerAttempts[action] = true;
                    hammerHits = next == 3 ? 0 : next;
                    hammerTarget = foe;
                    hammerTargetIndex = foe.MonsterIndex;
                    hammerTime = now;
                }
                else
                    ResetChain();
            }
            if (leech && hero.HP.IsAlive)
            {
                float heal = Leech(result.Damage, hero.HP.maxHealth, hero.HP.health);
                if (heal > 0f)
                    hero.HP.AddHP(heal);
            }
            if (guard && result.Applied && hero.HP.IsAlive && hero.Stamina != null)
            {
                var stamina = hero.Stamina;
                stamina.stamina = GuardStamina(stamina.stamina, stamina.maxStamina);
            }
        }

        // Called at the native HP subtraction, before extra life or death
        // callbacks. Overkill is limited to the life present before this hit.
        public static void RecordDamage(HP hp, Affect_Damage hit, bool suspended, float before)
        {
            DespairSlot.Applied(hp,hit,suspended,before);
            if (resolving.Hit == null || resolving.Hit != hit || resolving.Target != hp || suspended || before <= 0f)
                return;
            resolving.Applied = true;
            resolving.Damage = Math.Max(0f, before - Math.Max(0f, hp.health));
        }

        internal static int NextHammerHit(int hits, bool sameTarget, float gap)
        {
            return sameTarget && gap >= 0f && gap <= HammerWindow ? hits + 1 : 1;
        }

        internal static float Leech(float damage, float maximum, float health)
        {
            return Math.Max(0f, Math.Min(Math.Min(damage * .02f, maximum * .01f), maximum - health));
        }

        internal static bool PerfectGuard(bool guarded, int level, float damage)
        {
            return guarded && level <= 0 && damage == 0f;
        }

        internal static float GuardStamina(float current, float maximum)
        {
            return Math.Min(maximum, current + maximum * .10f);
        }
    }

    public sealed partial class BossArt
    {
        internal bool ForgottenStaggered { get { return driven && broken.Active; } }
    }
}
