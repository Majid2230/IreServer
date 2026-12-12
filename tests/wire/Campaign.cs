// Exercise the Android packet types and JsonFx through Modes.Send<T>.
// Combat outcomes are scripted. All state is observed via client requests.
using System;
using System.Collections.Generic;
using System.Linq;
using BMNet;

partial class Modes {
    // Cumulative base totals from SystemData_Quest.csv, including the
    // prologue. No optional pickups or skill bonuses enter these runs.
    static readonly int[] campaignGold = {1500, 9416, 27997, 53856, 83729, 119131};
    static readonly long[] campaignExp = {0, 5649, 17702, 34289, 56942, 142380};
    // At level 41, replaying recommended level 2 (20005/1) reaches the
    // 80% reduction cap. Floor each of the catalog amounts 55 and 8.
    const int retryGold = 11, retryExp = 1;
    static readonly int[] starterItems = {30000, 35000, 40000, 45000};

    Modes(int weapon, string heroName, bool resume) {
        name = heroName;
        string device = "campaign-" + name;
        var version = Send<Res_CheckVersion>(new Req_CheckVersion {
            device_uid=device, version_string="2.5.1", os_type_I0_A1=1
        });
        Check(version.udid == device, "device identity");
        var login = Send<Res_Login>(new Req_Login {android_uid=device, device_type=2});
        if (!resume) {
            Check(login.character_sn == 0, "unexpected existing hero");
            var created = Send<Res_CharacterCreate>(new Req_CharacterCreate {
                character_name=name, weapon_item_type=(byte)weapon, device_type=2
            });
            Check(created.quest_index == 20000, "missing prologue");
            sn = created.character_data.character_sn;
        } else {
            sn = login.character_sn;
        }
        Check(sn > 0, "missing hero " + name);
        // CreateCharacterGUI loads inventory before requesting the prologue.
        var gear = Inventory().inven_data.Where(i=>i.item_state == 1).ToList();
        var held = gear.Single(i=>i.item_type >= 0 && i.item_type <= 6);
        Check(held.item_type == weapon && held.item_index == starterItems[weapon], name + " starter");
        for (int part=100; part<=104; part++)
            Check(gear.Count(i=>i.item_type == part) == 1, name + " equipment " + part);
    }

    void CheckProfile(int gold, long xp, int bones = 500) {
        var hero = Send<Res_GetMyCharacterData>(new Req_GetMyCharacterData {device_type=2}).character_data;
        Check(hero.character_sn == sn && hero.character_name == name, "hero identity");
        Check(hero.character_gold == gold && hero.character_exp == xp && hero.character_bone == bones,
              name + " unexpected balances " + hero.character_gold + "/" + hero.character_exp + "/" + hero.character_bone);
    }

    void History(int difficulty) {
        // WebController.80410 uses the maximum returned level per index
        // for CLEARQUEST. Verify every individual clear_Rank as well.
        var entries = Send<Res_GetMyQuestList>(new Req_GetMyQuestList()).quest_info;
        if (difficulty == 0) {
            Check(entries.Count == 0, "new hero has clears");
            return;
        }
        var stages = entries.ToDictionary(q=>q.quest_index);
        Check(stages.Count == 64, "missing or extra campaign stage");
        int total = 0;
        for (int index=20000; index<=20063; index++) {
            var ranks = stages[index].clear_rank_info.ToDictionary(r=>(int)r.quest_level);
            int highest = index == 20000 ? 1 : difficulty;
            Check(ranks.Count == highest && ranks.Keys.Max() == highest, "wrong unlock " + index);
            for (int level=1; level<=highest; level++) {
                int expected = index == 20001 && level == 1 ? 1 : 2;
                Check(ranks[level].clear_Rank == expected, name + " best rank " + index + "/" + level);
                total++;
            }
        }
        Check(total == 1 + 63*difficulty, "campaign history count");
    }

    static Req_CreateQuest Stage(int index, int level) {
        // WebController.CreateQuest sets quest_type to zero even for 20000.
        return new Req_CreateQuest {quest_index=index, quest_level=(byte)level, quest_type=0};
    }

    void PlayAll() {
        CheckProfile(1500, 0);
        History(0);
        Send<Res_CreateQuest>(Stage(29000, 1), 401); // episodes stay in camp
        Send<Res_CreateQuest>(Stage(20002, 1), 403);
        Send<Res_CreateQuest>(Stage(20000, 2), 401);
        int gold = campaignGold[0], packages = 0;
        long xp = 0;
        var counts = new Dictionary<int,int>();
        foreach (var slot in Inventory().inven_data)
            counts[slot.item_index] = slot.item_count;

        for (int level=1; level<=5; level++) {
            for (int index=(level == 1 ? 20000 : 20001); index<=20063; index++) {
                string step = name + " " + index + "/" + level;
                if (index == 20063 && level < 5)
                    Send<Res_CreateQuest>(Stage(20001, level+1), 403);
                var stage = Send<Res_CreateQuest>(Stage(index, level));
                var mobs = stage.monster_data;
                Check(stage.is_first_try && mobs.Count > 0 &&
                      mobs.Select(m=>m.uid).Distinct().Count() == mobs.Count &&
                      mobs.All(m=>m.index > 0 && !String.IsNullOrEmpty(m.uid) && (int)m.spawner_type == 1),
                      "monster bindings " + step);
                if (index == 20000) {
                    Check(mobs.Count == 11 &&
                          mobs.Single(m=>m.uid == "84552f42-04e5-47c9-b715-ab6eebb8df92").index == 179110 &&
                          mobs.Single(m=>m.uid == "7b067634-378b-4cb2-b07b-ba7c79ba474b").index == 19680,
                          "scripted prologue " + step);
                }
                bool clean = index == 20001 && level == 1;
                var receipt = Send<Res_SuccessQuest>(new Req_SuccessQuest {
                    quest=objectives, isdamage=!clean, recovery_use_count=0
                });
                Check(receipt.is_new_clear && receipt.quest_index == index && receipt.quest_level == level &&
                      receipt.clear_rank == (clean ? 1 : 2), "first clear " + step);
                if (clean) {
                    var rank = receipt.achieve_update_datas.Single(a=>a.index == 123500);
                    Check(rank.completed && rank.current_complete_count == 1, "S+ challenge " + step);
                }
                xp += receipt.reward_exp;
                gold += receipt.reward_gold;
                Check(receipt.remain_exp == xp && receipt.remain_gold == gold && receipt.remain_bone == 500,
                      "running totals " + step);
                if (receipt.get_first_clear_item.Count > 0) packages++;
                var grants = receipt.get_first_clear_item.Concat(receipt.get_quest_Items).ToList();
                Check(receipt.get_quest_Items.Where(i=>i.item_index == 97400).Sum(i=>i.item_count)
                      == (index == 20051 && level == 1 ? 1 : 0), "Expansion tutorial key " + step);
                Check(grants.Sum(i=>i.item_count) == receipt.total_remain_items.Sum(i=>i.get_item_count),
                      "reward quantities " + step);
                foreach (var item in grants) {
                    int old;
                    counts.TryGetValue(item.item_index, out old);
                    counts[item.item_index] = old + item.item_count;
                }
            }
            Check(gold == campaignGold[level] && xp == campaignExp[level] && packages == 7*level,
                  name + " catalog totals for difficulty " + level);
            History(level);
            CheckProfile(gold, xp);
            var inventory = Inventory().inven_data.GroupBy(i=>i.item_index)
                .ToDictionary(g=>g.Key, g=>g.Sum(i=>i.item_count));
            Check(counts.Count == inventory.Count && counts.All(kv=>inventory[kv.Key] == kv.Value),
                  name + " saved stage rewards");
            Console.WriteLine("{0} difficulty {1}, {2} clears, {3} packages", name, level, 1+63*level, packages);
        }
    }

    void Revisit() {
        History(5);
        CheckProfile(campaignGold[5], campaignExp[5]);
        Send<Res_SuccessQuest>(new Req_SuccessQuest {quest=objectives}, 9997);
        // Earlier difficulties remain playable. A failure must leave the
        // earned rank and the first-clear package unchanged.
        var previous = Stage(20005, 1);
        Check(!Send<Res_CreateQuest>(previous).is_first_try, "lost previous attempt");
        Send<Res_FailQuest>(new Req_FailQuest());
        Send<Res_SuccessQuest>(new Req_SuccessQuest {quest=objectives}, 9997);
        History(5);
        CheckProfile(campaignGold[5], campaignExp[5]);
        var start = Send<Res_CreateQuest>(previous);
        Check(!start.is_first_try && start.monster_data.Count > 0, "return to stage 20005");
        // Stop here with a real outstanding attempt. The next request comes
        // from a fresh Mono process after the server itself has restarted.
    }

    void FinishPriorAttempt() {
        History(5);
        CheckProfile(campaignGold[5], campaignExp[5]);
        // The APK does not include the stage index in this packet.
        var receipt = Send<Res_SuccessQuest>(new Req_SuccessQuest {quest=new bool[5], isdamage=true});
        Check(receipt.quest_index == 20005 && receipt.quest_level == 1 && !receipt.is_new_clear &&
              receipt.clear_rank == 5 && receipt.tutorial_index == 0 &&
              receipt.get_first_clear_item.Count == 0 && receipt.total_remain_items.Count == 0 &&
              receipt.reward_gold == retryGold && receipt.reward_exp == retryExp &&
              receipt.remain_gold == campaignGold[5] + retryGold &&
              receipt.remain_exp == campaignExp[5] + retryExp, "level-adjusted repeat receipt");
        Send<Res_SuccessQuest>(new Req_SuccessQuest {quest=objectives}, 9997);
        History(5);
        CheckProfile(campaignGold[5] + retryGold, campaignExp[5] + retryExp);
    }

    public static void RunCampaign(string phase) {
        Check((int)PACKET_ID.Req_CreateQuest == 80407 && (int)PACKET_ID.Req_SuccessQuest == 80403 &&
              (int)PACKET_ID.Req_FailQuest == 80405 && (int)PACKET_ID.Req_GetMyQuestList == 80409,
              "unexpected Android quest packet mapping");
        string[] names = {"Gauntlet", "Blade", "Lance", "Dual"};
        var heroes = new HashSet<long>();
        for (int weapon=0; weapon<names.Length; weapon++) {
            var player = new Modes(weapon, names[weapon], phase != "fresh");
            Check(heroes.Add(player.sn), "duplicate character serial");
            switch (phase) {
                case "fresh": player.PlayAll(); break;
                case "resume": player.Revisit(); break;
                case "finish": player.FinishPriorAttempt(); break;
                default: throw new ArgumentException("Invalid campaign phase " + phase);
            }
        }
        Console.WriteLine("BMNet 2.5.1 campaign {0} OK, 4 heroes x 316 stages, {1} encrypted exchanges", phase, packets);
    }
}

class Campaign {
    static void Main(string[] args) {
        var phase = args.Single();
        if (phase == "endgame" || phase == "endgame-resume")
            Modes.RunEndgame(phase == "endgame-resume");
        else
            Modes.RunCampaign(phase);
    }
}
