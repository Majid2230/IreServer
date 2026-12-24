// Compile this host test with CampaignDamage.cs and Mono.Cecil.dll.
// These stand-ins are intentionally outside the expansion source directory.
using System;
using System.Linq;
using Mono.Cecil;

namespace UnityEngine
{
    static class Mathf
    {
        public static float Floor(float x) { return (float)Math.Floor(x); }
        public static int FloorToInt(float x) { return (int)Math.Floor(x); }
        public static float Clamp(float x, float low, float high) { return Math.Min(high, Math.Max(x, low)); }
    }
}

namespace Ire
{
    public class MoveController { public int TeamType; }
    class MonsterController : MoveController { public int Level = 1; public int MonsterIndex = 10405; public HP HP = new HP(); public bool Hidden;
        public MoveController BackAttackTo, BackAttackBy, PartAttackBy;
        public Animation CharacterAnimation = new Animation();
    }
    class Animation { public bool Hidden; public bool IsUntouchable() { return Hidden; } }
    static class BossArt { public static bool PhaseGuard(MonsterController foe) { return foe.Hidden; } }
    class BossController : MonsterController {}
    class ActorController : MonsterController {}
    class ComradeController : MonsterController {}
    public class Ability { public float AttackPower, ElementPower; }
    class PlayerController : MoveController
    {
        public HP HP = new HP();
        public bool Remote, IsBackAttacking, IsPartAttacking;
        public int Weapon_Type = 1;
        public Ability Ability = new Ability();
        public bool IsNetPlayer() { return Remote; }
    }
    class HP { public bool IsAlive = true, IsInvincible; }
    public enum AffectType { Damage, Push }
    public class Affect_Damage
    {
        public MoveController Creator = new MonsterController();
        public AffectType Type = AffectType.Damage;
        public bool IsDot, Guard, Evaded, Combo;
        public bool IsSuperCombo() { return Combo; }
        public string Name = "Sword_Vertical_Cut_01";
        public AffectType GetAffectType() { return Type; }
        public bool IsEvaded() { return Evaded; }
        public bool IsGuarded() { return Guard; }
    }
    class Poison : Affect_Damage {}
    class Quest { public int Index = 20043, QuestLevel = 1, RecommendLevel = 20; }
    class GameMgr
    {
        public enum GameProcess { Play, Pause }
        public static Quest game_data;
        public PlayerController LocalPlayer;
        public GameProcess CurProcess = GameProcess.Play;
        public bool IsSuspend;
    }
    class NormalQuestMgr : GameMgr {}
    class DungeonMgr : GameMgr {}
    class DespairMgr : GameMgr {}
    class WorldBossMgr : GameMgr {}
    class TimeCrackMgr : GameMgr {}
    class BloodMemoryMgr : GameMgr {}
    class StoryQuestMgr : GameMgr {}
    static class Gauntlet
    {
        internal static bool Active;
        public static bool Fighting() { return Active; }
    }
    static class Attire
    {
        public static GameMgr CurrentGame;
    }

    class TestCampaignDamage
    {
        static PlayerController hero;
        static Affect_Damage hit;
        static void Reset()
        {
            Gauntlet.Active = false;
            hit = new Affect_Damage();
            hero = new PlayerController {TeamType = 1};
            Attire.CurrentGame = new NormalQuestMgr { LocalPlayer = hero };
            GameMgr.game_data = new Quest();
        }
        static void Assert(bool ok, string reason) { if (!ok) throw new Exception(reason); }
        static void Near(float actual, float expected, string reason)
        {
            Assert(Math.Abs(actual - expected) < .001f, reason + " got " + actual + " expected " + expected);
        }
        static void Excluded(string reason, MoveController target)
        {
            Near(CampaignDamage.Scale(4.8f, hit, target, 96f, 4.8f), 4f, reason);
            Near(CampaignDamage.Scale(.4f, hit, target, 8f, .4f), 0f, reason);
            Near(CampaignDamage.Finish(.95f, hit, target), .95f, reason);
            Near(CampaignDamage.Finish(0, hit, target), 0f, reason);
            Reset();
        }

        static void RoundOnly(string reason)
        {
            Near(CampaignDamage.Scale(4.8f, hit, hero, 96f, 4.8f), 4f, reason);
            Near(CampaignDamage.Scale(.4f, hit, hero, 8f, .4f), .4f, reason);
            Near(CampaignDamage.Finish(.95f, hit, hero), 1f, reason);
            Near(CampaignDamage.Scale(.4f, hit, hero, 0, 0), 0f, reason);
            Near(CampaignDamage.Finish(0, hit, hero), 0f, reason);
            Reset();
        }

        static void MiniBoss(int map, int id, bool late)
        {
            GameMgr.game_data.Index = map;
            hit.Creator = new BossController {MonsterIndex = id};
            float cap = late ? 30 : 20;
            Near(CampaignDamage.Scale(5, hit, hero, 100, 5), cap, "bounded boss");
            Near(CampaignDamage.Scale(2, hit, hero, 100, 2), .4f * cap, "hard maximum");
            Near(CampaignDamage.Scale(7.5f, hit, hero, 100, 5), 1.5f * cap, "critical");
            Near(CampaignDamage.Scale(70.8f, hit, hero, 100, 70.8f), 70f, "low defense");
            GameMgr.game_data.QuestLevel = 2;
            RoundOnly("NG+ leader");
            GameMgr.game_data.Index = map;
            hit.Creator = new BossController {MonsterIndex = 19000};
            RoundOnly("wrong leader");
            hit.Creator = new BossController {MonsterIndex = id};
            RoundOnly("wrong stage");
            GameMgr.game_data.Index = map;
            hit.Creator = new BossController {MonsterIndex = id};
            hit.Guard = true; Excluded("guarded boss", hero);
        }

        static float Factor(int level, float defense)
        {
            float ratio = defense * (1.15f - .001f * level) /
                ((125f - .25f * level) * level + defense + 400 - level);
            return 1 - UnityEngine.Mathf.Clamp(ratio, .1f, .95f);
        }
        static void Example(string label, int level, float attack, float element, float resist,
                            float oldHP, float newHP)
        {
            // Level 20 base armor, untempered five-piece Ward and no other bonuses.
            float mitigated = attack * Factor(level, 7009f) + element * Factor(level, resist);
            float old = (float)Math.Floor(mitigated) * .95f;
            float first = CampaignDamage.Scale(mitigated, hit, hero, attack + element, mitigated);
            float final = CampaignDamage.Finish(first * .95f, hit, hero);
            Near(old, oldHP, label + " original");
            Near(final, newHP, label + " updated");
            Console.WriteLine(label + " HP loss " + old + " -> " + final);
        }
        static string[] Calls(ModuleDefinition mod, string type, string method)
        {
            return mod.GetType("Ire." + type).Methods.Single(m => m.Name == method)
                      .Body.Instructions.Select(i => i.Operand as MethodReference)
                      .Where(m => m != null).Select(m => m.DeclaringType.Name + "." + m.Name).ToArray();
        }
        static void CheckAssembly()
        {
            var mod = ModuleDefinition.ReadModule("/out/Assembly-CSharp.dll");
            var calc = Calls(mod, "Affect_Damage", "CalculateDamage");
            Assert(calc.Count(x => x == "CampaignDamage.Scale") == 1, "Damage floor hook");
            var apply = Calls(mod, "PlayerController", "OnDamage");
            int n = Array.IndexOf(apply, "Affect_Damage.FinalizeCampaignHit");
            Assert(n >= 0 && apply[n + 1] == "HP.OnDamage", "Late hook order");
            Assert(Calls(mod, "Affect_Damage", "FinalizeCampaignHit").SequenceEqual(new[]{"CampaignDamage.Finish","RiftPressure.Incoming"}),
                   "Late hook target");
            Assert(!Calls(mod, "Affect_Damage", "GetPhysicalDamage").Any(), "Getter must stay pure");
            foreach (var view in new[] {"MonsterGauge","BossGauge","ComradeGauge","PlunderGauge",
                      "QuestHUD","BloodMemoryHUD","CrackHUD","DeathmatchHUD","DespairHUD","DungeonHUD",
                      "GuildRaidHUD","PlunderHUD","PrologueHUD","SalvationHUD","WorldBossHUD"})
            {
                var calls = Calls(mod, view, view.EndsWith("Gauge") ? "UpdateGauge" : "UpdateHP");
                int get = Array.IndexOf(calls, "Affect_Damage.GetPhysicalDamage");
                Assert(get >= 0 && calls[get + 1] == "CampaignDamage.Display" &&
                       calls.Count(x => x == "CampaignDamage.Display") == 1, view + " damage label");
            }
        }
        static void NormalStrikes()
        {
            Reset();
            var foe = new MonsterController { MonsterIndex = 10000 };
            hit.Creator = hero;
            var quest = GameMgr.game_data;
            quest.Index = 20001;
            quest.RecommendLevel = 1;
            hero.Ability.AttackPower = 142f;
            Near(CampaignDamage.Scale(89.46f, hit, foe, 99.4f, 89.46f), 89, "starter sword");
            hero.Ability.AttackPower = 3494;
            float open = 3494 * .7f * .9f;
            float strike = CampaignDamage.Scale(open, hit, foe, open / .9f, open);
            Near(strike, 2201, "S+ opener retains full damage");
            Console.WriteLine("Mortal Sword S+ opening strike " + strike);
            hero.Ability.AttackPower = 1100;
            hero.Ability.ElementPower = 2394;
            Near(CampaignDamage.Scale(open, hit, foe, open / .9f, open), strike, "split element");
            Near(CampaignDamage.Scale(open*1.3f, hit, foe, open / .9f, open),
                 (float)Math.Floor(open*1.3f), "critical ratio");
            Near(CampaignDamage.Scale(1.5f, hit, foe, 1.7f, 1.5f), 1, "resisted contact");
            foreach (string special in new [] {"Sword_Skill_01", "Sword_BackAttack_03", "Sword_EvadeAttack",
                     "Dual_1-3_Finish", "Tachi_ParryAttack", "OneHand_RageAttack_01_1", "RightFinishUppercut", ""})
            {
                hit.Name = special;
                Near(CampaignDamage.Scale(open, hit, foe, open, open), (int)open, special);
            }
            hit.Name = "Sword_Vertical_Cut_01";
            hit.Combo = true;
            Near(CampaignDamage.Scale(open, hit, foe, open, open), (int)open, "super combo");
            hit.Combo = false;
            hero.IsBackAttacking = true;
            Near(CampaignDamage.Scale(open, hit, foe, open, open), (int)open, "finisher");
            hero.IsBackAttacking = false; hero.IsPartAttacking = true;
            Near(CampaignDamage.Scale(open, hit, foe, open, open), (int)open, "part hit");
            hero.IsPartAttacking = false;
            hero.Ability.ElementPower = 0;
            for (int cycle=1;cycle<=6;++cycle)
            for (int kind=0;kind<7;++kind)
            {
                quest.QuestLevel = cycle;
                quest.RecommendLevel = foe.Level = cycle == 1 ? 15 : 20 * cycle;
                hero.Weapon_Type = kind;
                for(int power=40;power<=70000;power+=11)
                {
                    hero.Ability.AttackPower = power;
                    float powerHit = power * .63f;
                    Near(CampaignDamage.Scale(powerHit, hit, foe, power, powerHit),
                         (float)Math.Floor(powerHit), "unmodified power in every cycle");
                }
            }
            quest.QuestLevel = 1;
            Attire.CurrentGame = new TimeCrackMgr {LocalPlayer=hero};
            Near(CampaignDamage.Scale(open, hit, foe, open, open), (int)open, "Rift excluded");
            Reset();
        }

        static void Main()
        {
            CheckAssembly();
            NormalStrikes();
            Reset();
            hit.Creator = new BossController(); RoundOnly("boss");
            hit.Creator = new BossController {TeamType = 1}; Excluded("friendly boss", hero);
            hit.Creator = new MonsterController {TeamType = 1}; Excluded("friendly", hero);
            hit.Creator = new MonsterController {MonsterIndex = 0}; Excluded("despawned", hero);
            Attire.CurrentGame = new StoryQuestMgr {LocalPlayer = hero}; Excluded("story", hero);
            foreach (var mode in new GameMgr[] {new TimeCrackMgr(), new WorldBossMgr(),
                        new DungeonMgr(), new DespairMgr(), new BloodMemoryMgr()})
            {
                mode.LocalPlayer = hero;
                Attire.CurrentGame = mode;
                RoundOnly("PvE rounding");
                mode.LocalPlayer = hero;
                Attire.CurrentGame = mode;
                hit.Creator = new BossController { MonsterIndex = 15400 };
                GameMgr.game_data.Index = 20053;
                RoundOnly("PvE boss rounding");
            }
            MiniBoss(20016,15100,false); MiniBoss(20018,15100,false);
            MiniBoss(20023,15000,false); MiniBoss(20024,15500,false);
            MiniBoss(20026,15300,false); MiniBoss(20028,15500,false);
            MiniBoss(20049,15200,true); MiniBoss(20053,15400,true); MiniBoss(20053,15500,true);
            hit.Creator = new ActorController(); Excluded("NPC", hero);
            hit.Creator = new ComradeController(); Excluded("companion", hero);
            hit.Creator = hero;
            GameMgr.game_data.Index = 20060;
            GameMgr.game_data.QuestLevel = 5;
            var ash = new MonsterController {MonsterIndex = 10133};
            float budget = 47f * .17f;
            float value = budget * Factor(50, 25354);
            Near(value, .87722f, "Dual evade contact before rounding");
            Near(CampaignDamage.Scale(value, hit, ash, budget, value), 1, "Dual evade against Ash");
            float contact = 47f * .23f * Factor(41, 25354);
            Near(contact, .817443f, "Dual normal contact before rounding");
            Near(CampaignDamage.Scale(contact, hit, ash, 47f * .23f, contact), 1, "Dual normal attack against Ash");
            ash.CharacterAnimation.Hidden = true;
            Near(CampaignDamage.Scale(value, hit, ash, budget, value), 0, "untouchable enemy");
            ash.CharacterAnimation.Hidden = false;
            ash.BackAttackTo = hero;
            Near(CampaignDamage.Scale(value, hit, ash, budget, value), 0, "performing finisher");
            ash.BackAttackTo = null; ash.BackAttackBy = new PlayerController();
            Near(CampaignDamage.Scale(value, hit, ash, budget, value), 0, "other finisher");
            ash.BackAttackBy = hero;
            Near(CampaignDamage.Scale(value, hit, ash, budget, value), 1, "own finisher");
            ash.BackAttackBy = null;
            Near(CampaignDamage.Scale(value, hit, new BossController{PartAttackBy=hero}, budget, value), 0, "carve");
            Near(CampaignDamage.Scale(22.7f, hit, ash, 24, 22.7f), 22, "ordinary outgoing");
            Near(CampaignDamage.Scale(0, hit, ash, budget, value), 0, "parry");
            Near(CampaignDamage.Scale(value, hit, ash, 0, 0), 0, "zero power");
            Near(CampaignDamage.Finish(.7f, hit, ash), .7f, "incoming finish never boosts player");
            hit.Guard = true;
            Near(CampaignDamage.Scale(value, hit, ash, budget, value), 0, "enemy guard");
            hit.Guard = false; hit.Evaded = true;
            Near(CampaignDamage.Scale(value, hit, ash, budget, value), 0, "enemy evasion");
            hit.Evaded = false; hit.IsDot = true;
            Near(CampaignDamage.Scale(value, hit, ash, budget, value), 0, "periodic");
            hit.IsDot = false; ash.HP.IsInvincible = true;
            Near(CampaignDamage.Scale(value, hit, ash, budget, value), 0, "invincible target");
            ash.HP.IsInvincible = false; ash.Hidden = true;
            Near(CampaignDamage.Scale(value, hit, ash, budget, value), 0, "phase transition");
            ash.Hidden = false; ash.TeamType = 1;
            Excluded("friendly outgoing", ash);
            hit.Creator = hero; Excluded("NPC", new ActorController());
            hit.Creator = hero; Attire.CurrentGame.IsSuspend = true; Excluded("suspended outgoing", new MonsterController());
            hit.Creator = new PlayerController(); Excluded("other player", new MonsterController());
            hit.Creator = null; Excluded("hazard", hero);
            hit.Guard = true; Excluded("blocked", hero);
            hit.Evaded = true; Excluded("evaded", hero);
            hit.IsDot = true; Excluded("multiple ticks", hero);
            hit.Type = AffectType.Push; Excluded("push", hero);
            hit = new Poison(); Excluded("status", hero);
            hero.HP.IsInvincible = true; Excluded("invincible", hero);
            hero.HP.IsAlive = false; Excluded("dead", hero);
            hero.Remote = true; Excluded("remote", hero);
            Excluded("wrong target", new PlayerController());
            Attire.CurrentGame.IsSuspend = true; Excluded("suspended", hero);
            Attire.CurrentGame.CurProcess = GameMgr.GameProcess.Pause; Excluded("paused", hero);
            Attire.CurrentGame = new GameMgr { LocalPlayer = hero }; Excluded("other mode", hero);
            Gauntlet.Active = true; Excluded("gauntlet on normal host map", hero);
            GameMgr.game_data = null; Excluded("no quest", hero);
            foreach (int index in new[] { 20000, 20063, 175300, 270000 })
            {
                GameMgr.game_data.Index = index;
                Excluded("outside normal campaign", hero);
            }
            for (int cycle = 2; cycle <= 6; ++cycle)
            {
                GameMgr.game_data.QuestLevel = cycle;
                RoundOnly("later cycle");
            }
            Near(CampaignDamage.Scale(0, hit, hero, 0, 0), 0, "zero power");
            Near(CampaignDamage.Scale(0, hit, hero, 100, 25), 0, "parry");
            Near(CampaignDamage.Finish(0, hit, hero), 0, "zero final");
            Near(CampaignDamage.Finish(.95f * .88f, hit, hero), 1, "late modifiers");
            Near(CampaignDamage.Scale(10, hit, hero, 50, 10), 11.5f, "moderate armor");
            Near(CampaignDamage.Scale(5, hit, hero, 100, 5), 20, "maximum reduction");
            Near(CampaignDamage.Scale(6.5f, hit, hero, 100, 5), 26, "critical preserved");
            Near(CampaignDamage.Scale(2.5f, hit, hero, 100, 5), 10, "distance preserved");
            Assert(CampaignDamage.Display(.95f) == "<1" && CampaignDamage.Display(0) == "0" &&
                   CampaignDamage.Display(2.5f) == "2", "HUD");
            // Original monster 10000 light swipe and opening slash, then 5-4 actors.
            Example("Deadman light", 1, 43 * .075f, 9 * .225f, 1388, 0, 1);
            Example("Deadman slash", 1, 43 * .25f, 9 * .75f, 1388, .95f, 3.325f);
            Example("5-4 lion", 19, 198 * .175f, 0, 0, 5.7f, 6.837855f);
            hit.Creator = new BossController();
            Example("5-4 Nir", 13, 550 * .35f, 236 * 1.05f, 4533, 69.35f, 69.35f);
            // 1-1 Deadman with a Grade 30 untempered BaseSet on the hero.
            GameMgr.game_data.Index = 20001;
            hit.Creator = new BossController {MonsterIndex = 15000};
            float swipe = 99 * .075f * Factor(3, 10329) + 12 * .225f * Factor(3, 2053);
            Near(swipe, .818859f, "pre-floor swipe");
            float kept = CampaignDamage.Scale(swipe, hit, hero, 10.125f, swipe);
            Near(CampaignDamage.Finish(.95f * kept, hit, hero), 1f, "strong armor");
            GameMgr.game_data.Index = 20053;
            hit.Creator = new BossController {MonsterIndex = 15400};
            float raw = 229 * .35f;
            float claw = raw * Factor(6, 8394);
            Near(CampaignDamage.Scale(claw, hit, hero, raw, claw) * .95f, 22.84275f, "6-3 Nir");
            Console.WriteLine("Campaign hit mechanics and managed hooks passed");
        }
    }
}
