// Exercise the production spawn rule and generated card map with stand-ins,
// then inspect the actual patched Unity assembly for the integration point.
using System;
using System.Collections.Generic;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;
using BMNet;

namespace BMNet
{
    public enum SpawnerType { Boss = 2, Companion = 4 }
    public class SpawnBossData { public int index; public SpawnerType spawner_type = SpawnerType.Boss; }
    public class Res_CreateCrack
    {
        public int crack_index;
        public List<SpawnBossData> boss_data = new List<SpawnBossData>();
    }
}
namespace Ire
{
    public class HP { public float maxHealth, health; }
    public class MonsterController { public int MonsterIndex; public HP HP = new HP(); }
    class BossController : MonsterController {}
    class ComradeController : MonsterController {}
    class SealStoneController : MonsterController {}
    class ActorController : MonsterController {}
    class Quest { public int Index, QuestLevel = 1; }
    class GameMgr { public static Quest game_data; public static object response; }
    class NormalQuestMgr : GameMgr {}
    class StoryQuestMgr : GameMgr {}
    class EndingMgr : StoryQuestMgr {}
    class PrologueMgr : StoryQuestMgr {}
    class TimeCrackMgr : GameMgr {}
    class GuildRaidMgr : GameMgr {}
    class WorldBossMgr : GameMgr {}
    class DespairMgr : GameMgr {}
    class DungeonMgr : GameMgr {}
    static class Attire { public static GameMgr CurrentGame; }
    static class Gauntlet { public static bool Active; public static bool Fighting() { return Active; } }
    class Row { public int MaxHP; }
    class SystemDataMgr
    {
        public static SystemDataMgr Instance = new SystemDataMgr();
        public SystemDataMgr MonsterMgr { get { return this; } }
        public Dictionary<int,Row> data = new Dictionary<int,Row>();
        public Row Find(int id) { Row r; data.TryGetValue(id,out r); return r; }
    }
    class TestEncounterHealth
    {
        static void Check(bool ok, string message) { if (!ok) throw new Exception(message); }
        static void Assembly()
        {
            var game = ModuleDefinition.ReadModule("/out/Assembly-CSharp.dll");
            var setup = game.GetType("Ire.MonsterController").Methods.Single(m=>m.Name=="SetAbility");
            var calls = setup.Body.Instructions.Where(i=>i.Operand is MethodReference).ToArray();
            var scale = calls.Single(i=>((MethodReference)i.Operand).DeclaringType.Name=="EncounterHealth");
            Check(((MethodReference)scale.Operand).Name=="Spawn" && scale.Next.OpCode==OpCodes.Ret &&
                scale.Previous.OpCode==OpCodes.Ldarg_0 && calls.Last()==scale, "Spawn must end SetAbility");
            foreach(var prefix in new[]{"Ire.HP::Reset(", "Ire.Status::set_MaxDecStabilityPerSec("})
                Check(calls.Any(i=>i.Operand.ToString().Contains(prefix)), prefix);
        }

        static Res_CreateCrack Room(GameMgr game, int id, int cycle, params int[] actors)
        {
            Attire.CurrentGame = game;
            GameMgr.game_data = new Quest { Index=id, QuestLevel=cycle };
            var response = new Res_CreateCrack {crack_index=id};
            foreach(int actor in actors) response.boss_data.Add(new SpawnBossData{index=actor});
            GameMgr.response = actors.Length > 0 ? response : null;
            return response;
        }
        static void Expect(MonsterController actor, int id, int start, int expected)
        {
            var row = new Row {MaxHP=start};
            SystemDataMgr.Instance.data[id]=row;
            actor.MonsterIndex=id;
            actor.HP.maxHealth=actor.HP.health=start;
            for(int i=0;i<2;i++)
            {
                EncounterHealth.Spawn(actor);
                Check(actor.HP.maxHealth==expected && actor.HP.health==expected && row.MaxHP==start,
                    "Encounter "+GameMgr.game_data.Index+" actor "+id+" got "+actor.HP.health+" expected "+expected);
            }
        }

        public static void Main()
        {
            Assembly();
            var mob = new MonsterController();
            var boss = new BossController();
            for (int cycle=1;cycle<=6;cycle++)
            {
                for (int stage=20001;stage<=20062;stage++)
                {
                    Room(new NormalQuestMgr(),stage,cycle);
                    Expect(mob,10000,152,243);
                    Expect(boss,15000,2000,3200);
                }
                Room(new EndingMgr(),20063,cycle);
                Expect(boss,19650,20400,32640);
                Expect(boss,179114,99999999,99999999);
            }
            Room(new PrologueMgr(),20000,1);
            Expect(boss,19680,4000,4000);
            Room(new NormalQuestMgr(),20001,1);
            foreach(var other in new MonsterController[] {new ComradeController(), new ActorController(), new SealStoneController()})
                Expect(other,10000,152,152);
            Gauntlet.Active=true; Expect(mob,10000,152,152); Gauntlet.Active=false;
            foreach(var game in new GameMgr[]{new DespairMgr(),new WorldBossMgr(),new DungeonMgr(),new GuildRaidMgr()})
            {
                Room(game,20001,1); Expect(boss,15000,2000,2000);
                Room(game,175000,1,179000); Expect(boss,179000,19611,19611);
            }
            int[] totals = new int[7];
            for (int card=175000;card<176000;card++)
            {
                int depth = EditionMap.RiftDepth(card);
                if (depth==0) continue;
                totals[depth]++;
                Room(card==175508 ? (GameMgr)new GuildRaidMgr() : new TimeCrackMgr(),card,1,179000,183592);
                int expected=depth==1 ? 1500 : depth==2 ? 1300 : 1200;
                Expect(boss,179000,1000,expected);
                Expect(mob,183592,1000,expected);
                Expect(mob,9999,1000,1000);
            }
            Check(totals.SequenceEqual(new[]{0,9,7,6,9,10,9}) && EditionMap.RiftDepth(175600)==1 &&
                EditionMap.RiftDepth(175313)==5, "Incorrect Rift card depths");
            Room(new TimeCrackMgr(),175000,1,179000); Expect(boss,179000,19611,29417);
            Room(new TimeCrackMgr(),175100,1,179003); Expect(boss,179003,56448,73382);
            Room(new TimeCrackMgr(),175206,1,179066); Expect(boss,179066,605220,726264);
            Room(new TimeCrackMgr(),175412,1,183532,183592,183593);
            Expect(boss,183532,1840800,2208960);
            Expect(mob,183592,920400,1104480);
            Expect(mob,183593,920400,1104480);
            var mot = Room(new GuildRaidMgr(),175508,1,183590,183548);
            Expect(boss,183590,1489268,1787122);
            Expect(boss,183548,2731696,3278035);
            mot.boss_data[0].spawner_type=SpawnerType.Companion;
            Expect(boss,183590,1489268,1489268);
            mot.crack_index=175507; Expect(boss,183548,2731696,2731696);
            Room(new GuildRaidMgr(),750000,1,183548); Expect(boss,183548,2731696,2731696);
            Console.WriteLine("Encounter HP checked across 378 campaign stages and 50 Rift cards, plus resets and exclusions.");
        }
    }
}
