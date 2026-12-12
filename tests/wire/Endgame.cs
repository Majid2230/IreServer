// Continue one of the four complete campaigns without seeding a save.
using System;
using System.Collections.Generic;
using System.Linq;
using BMNet;

partial class Modes {
    int SoloLevel() {
        var member = Send<Res_GuildMemberList>(new Req_GuildMemberList()).member.Single();
        Check(member.character_sn == sn && member.grade == 0, "sole guild member");
        return member.character_lev;
    }

    int CurrentMemory() {
        var task = Send<Res_Worldzone>(new Req_Worldzone()).bloodmemory;
        Check(task.status == 1 && task.bm_index >= 177000 && task.bm_index <= 177009 &&
              task.remain_sec > 0, "advertised Blood Memory event");
        return task.bm_index;
    }

    void ClimbDespair() {
        // After the full campaign this hero is level 41, initially Gold.
        // Earn the level 50 Blood Memory unlock by completing normal runs.
        var initial = Send<Res_GetDespairList>(new Req_GetDespairList());
        Check(initial.league_type == 3 && initial.floor_status == 0, "initial Despair league");
        Send<Res_CreateDespair>(new Req_CreateDespair {despair_index=270002, despair_lev=3}, 1018);
        long xp = campaignExp[5] + retryExp;
        int gold = campaignGold[5] + retryGold;
        int[] totals = {150, 400, 700};
        for (int league=3; league<=5; league++) {
            for (int floor=1; floor<=50; floor++) {
                int index = 270000+floor;
                var request = new Req_CreateDespair {despair_index=index, despair_lev=league};
                var stage = Send<Res_CreateDespair>(request);
                int fairy = 300001 + 10000*(league-1) + (floor-1)/10;
                Check(stage.monster_data.Any(a=>a.index == fairy), "Despair fairy " + index);
                if (floor % 10 == 9) {
                    Check(stage.comrade_data.Any(a=>a.spawner_type == SpawnerType.Corrupt &&
                          a.comrade_data.character_name.StartsWith("NPC ")), "solo corrupt " + index);
                }
                var finish = new Req_SuccessDespair {despair_index=index, despair_level=league, clear_rank=1};
                var clear = Send<Res_SuccessDespair>(finish);
                Check(clear.total_remain_items.Count == (floor % 5 == 0 ? 1 : 0),
                      "Despair milestone count " + index);
                if (league == 5 && floor == 45) {
                    var drop = clear.total_remain_items.Single();
                    Check(drop.item_index == 98860 && drop.get_item_count == 2, "Ultimate 45 package");
                }
                xp += clear.reward_exp;
                gold += clear.reward_gold;
                Check(clear.remain_exp == xp && clear.remain_gold == gold, "Despair earnings " + index);
                if (floor == 50) {
                    Send<Res_SuccessDespair>(finish, 9997);
                    Send<Res_CreateDespair>(request, 1018);
                }
            }
            var next = Send<Res_GetDespairList>(new Req_GetDespairList());
            Check(next.league_type == Math.Min(5, league+1) && next.floor_status == (league == 5 ? 50 : 0) &&
                  next.soul_point == totals[league-3] && next.my_rank == 1, "Despair promotion " + league);
        }
        Check(xp == 1536387 && gold == 2442541 && SoloLevel() == 63, "level earned from Despair");
        Console.WriteLine("Despair Gold through Ultimate OK, 150 floors, level 41 to 63");
    }

    void LateDungeon(int index, int grade, int monster, int exp, int gold, int gems) {
        var request = new Req_CreateDungeon {dungeon_index=index, dungeon_lev=grade, buy_type=TradeType.Gem};
        var start = Send<Res_CreateDungeon>(request);
        var scene = start.dungeonData.Single();
        var boss = scene.boss_data.Single();
        Check(scene.dungeon_index == index && start.remain_gem == gems && boss.index == monster &&
              boss.spawner_type == SpawnerType.Boss && boss.parts1_item.item_index > 0, "dungeon " + grade);
        Check(Send<Res_CreateDungeon>(request).remain_gem == gems, "duplicate dungeon charge");
        var finish = new Req_SuccessDungeon {
            dungeon_index=index, dungeon_level=grade, quest=objectives, isdamage=true, items_drop={boss.parts1_item}
        };
        var receipt = Send<Res_SuccessDungeon>(finish);
        var item = receipt.get_items_drop.Single();
        Check(receipt.reward_exp == exp && receipt.reward_gold == gold && receipt.clear_rank == 2 &&
              item.item_index == boss.parts1_item.item_index && item.get_item_count == 1, "dungeon receipt");
        Send<Res_SuccessDungeon>(finish, 9997);
    }

    void ThreeSceneDungeon() {
        var cards = Send<Res_GetDungeonList>(new Req_GetDungeonList()).dungeon_list;
        foreach (int index in new[]{215000,215010,215020})
            Check(cards.Single(d=>d.dungeon_index == index).dungeon_try_count == 1, "Expansion card " + index);
        int grade = (SoloLevel()-1)/6+1;
        var start = Send<Res_CreateDungeon>(new Req_CreateDungeon {
            dungeon_index=215000, dungeon_lev=grade, buy_type=TradeType.Gem
        });
        var rooms = start.dungeonData;
        Check(grade == 11 && start.remain_gem == 30 &&
              rooms.Select(r=>r.dungeon_index).SequenceEqual(new[]{215001,215002,215003}) &&
              rooms.Select(r=>r.monster_data.Count).SequenceEqual(new[]{22,25,3}) &&
              rooms[1].item_data.Count == 2 && rooms[2].boss_data.Single().index == 19561, "Expansion scenes");
        // DungeonMgr.NextDungeon reports achievements at both transitions.
        var pickup = rooms[0].monster_data.First().drop_items.First();
        for (int i=1; i<rooms.Count; i++) Send<Res_UpdateAchieve>(new Req_UpdateAchieve());
        var finish = new Req_SuccessDungeon {dungeon_index=215000, dungeon_level=grade, quest=objectives,
                                             add_reward_exp=34, add_reward_gold=100, add_reward_bone=100,
                                             items_drop={pickup}};
        var receipt = Send<Res_SuccessDungeon>(finish);
        Check(receipt.reward_exp == 5040 && receipt.reward_gold == 5760 &&
              receipt.get_exp == 514 && receipt.get_gold == 1728 && receipt.get_bone == 0 &&
              receipt.get_items_drop.Single().item_index == pickup.item_index, "one Expansion payout");
        Send<Res_SuccessDungeon>(finish, 9997);
    }

    void CompleteMemory() {
        int index = CurrentMemory();
        var start = Send<Res_CreateBloodmemory>(new Req_CreateBloodmemory {bm_index=index});
        Check(start.bm_index == index && start.boss_data.Count > 0 &&
              start.boss_data.All(b=>b.spawner_type == SpawnerType.Boss && b.index > 0), "Blood Memory actors");
        var clear = new Req_SuccessBloodmemory {play_time_sec=31.5f, quest=objectives};
        var result = Send<Res_SuccessBloodmemory>(clear);
        Check(result.quest_index == index && result.rank == 1 && result.get_gold == 300000 &&
              result.total_remain_items.Count == 0, "Blood Memory first clear");
        Send<Res_SuccessBloodmemory>(clear, 9997);
        var retry = Send<Res_CreateBloodmemory>(new Req_CreateBloodmemory {bm_index=index});
        Check(retry.remain_bone == start.remain_bone - 5, "Blood Memory second entry");
        clear.play_time_sec = 29.25f;
        var faster = Send<Res_SuccessBloodmemory>(clear);
        Check(faster.get_gold == 0 && faster.remain_gold == result.remain_gold, "Blood Memory duplicate gold");
        Console.WriteLine("Blood Memory {0} OK, two timed clears", index);
    }

    void CompleteHunt() {
        var list = Send<Res_GetSalvationList>(new Req_GetSalvationList());
        int rank = list.my_rank.rank;
        int price = rank <= 0 || rank > 100 ? 1 : rank > 50 ? 3 : rank > 10 ? 4 : 5;
        Check(list.league_type == 4 && rank == 1 && list.salvation_data.Count == 3, "Salvation league");
        var target = list.salvation_data.First(t=>!t.isplay);
        var req = new Req_CreateSalvation {
            target_character_sn=target.character_sn, quest_index=29709, quest_level=1, use_bone=price-1
        };
        Send<Res_CreateSalvation>(req, 9999);
        req.use_bone = price;
        var start = Send<Res_CreateSalvation>(req);
        Check(start.remain_bone == 469 && start.corrupt_data.comrade_data.character_sn == target.character_sn &&
              target.character_name.StartsWith("NPC "), "Salvation price and target");
        var finish = new Req_SuccessSalvation {quest=objectives};
        var won = Send<Res_SuccessSalvation>(finish);
        Check(won.character_name == target.character_name && won.get_fame == target.win_point &&
              won.my_rank == 1 && won.salvation_data.Count == 3, "Salvation result");
        Send<Res_SuccessSalvation>(finish, 9997);
        Send<Res_CreateSalvation>(req, 653);
    }

    void CompleteRift() {
        // The final rift requires the 20063 difficulty 5 completion.
        var open = new Req_CrackOpen {crack_index=175210, is_gem=true};
        var offer = Send<Res_CrackOpen>(open);
        var card = offer.cracks_data.Single();
        Check(card.crack_index == 175210 && card.master_character_name == name &&
              card.status_type == CrackStatusType.InTheRift && offer.remain_gem == 80, "rift ownership");
        Send<Res_CrackOpen>(open, 952);
        var start = Send<Res_CreateCrack>(new Req_CreateCrack {crack_index=175210, crack_level=1});
        var boss = start.boss_data.Single();
        Check(start.comrade_data.Count == 0 && boss.index == 179136 &&
              boss.uid == "fd612554-5934-40d3-af2b-124fdb0d9cc9", "final rift scene");
        var pickup = boss.drop_items.First();
        var req = new Req_SuccessCrack {quest=objectives, items_drop={pickup}};
        var clear = Send<Res_SuccessCrack>(req);
        Check(clear.reward_exp == 10350 && clear.reward_gold == 21420 && clear.clear_rank == 2 &&
              clear.remain_exp == 1567614 && clear.remain_gold == 2781965 &&
              clear.total_remain_items.Single().item_index == pickup.item_index, "final rift reward");
        Send<Res_SuccessCrack>(req, 9997);
    }

    void DefeatMot() {
        var spawn = new Req_GuildRaidBossSpwan {boss_index=750000, boss_level=1};
        Send<Res_GuildRaidBossSpwan>(spawn, 1109);
        var pledged = Send<Res_GuildCoinGive>(new Req_GuildCoinGive {trade_type=0, give_coin=1});
        Check(pledged.remain_gold == 2780965 && Send<Res_GuildInfo>(new Req_GuildInfo()).coin == 1,
              "one guild coin for 1000 gold");
        // The campaign now keeps the first Expansion key. Reserve space for
        // raid drops and the reward before committing the guild coin.
        var capacity = Send<Res_SetInventorySlot>(new Req_SetInventorySlot {
            buy_type=TradeType.Gold, inven_index=1
        });
        Check(capacity.inven_index == 2 && capacity.remain_gold == pledged.remain_gold-50,
              "space for Mot and the three-scene dungeon");
        Check(Send<Res_GuildRaidBossSpwan>(spawn).remain_guild_coin == 0, "Mot summon");
        var claim = new Req_GuildRaidReward {boss_index=750000, boss_level=1};
        Send<Res_GuildRaidReward>(claim, 1056);
        for (int attempt=1; attempt<=2; attempt++) {
            var roster = Send<Res_GuildRaidMemberList>(new Req_GuildRaidMemberList()).mem_list;
            Check(roster.Count == 2 && roster.All(m=>m.character_name.StartsWith("NPC ") &&
                  !m.islogin && m.spwan_count == attempt-1), "Mot optional allies and summon counts");
            // The picker auto-selects two, and Cancel can remove either or both.
            var chosen = roster.OrderByDescending(m=>m.character_level).Take(attempt==1 ? 2 : 0)
                               .Select(m=>m.character_sn).ToList();
            var start = new Req_GuildRaidBossCreate {boss_index=750000, boss_level=1, friends=chosen};
            var run = Send<Res_GuildRaidBossCreate>(start);
            Check(run.comrade_data.All(c=>c.spawner_type == SpawnerType.Companion) &&
                  run.comrade_data.Select(c=>c.comrade_data.character_sn).SequenceEqual(chosen), "Mot selected allies");
            Check(run.boss_data.Select(b=>b.index).SequenceEqual(new[]{179900,179903}),
                  "Mot mounted and dismounted phases");
            var result = new Req_GuildRaidBossFinish {
                attack_damage=50000,
                helper=chosen.Select(id=>new GuildBossDamageData {character_sn=id, attack_damage=10000}).ToList(),
                items_drop={run.boss_data.Last().parts3_item}
            };
            var receipt = Send<Res_GuildRaidBossFinish>(result);
            Check(receipt.total_damage == attempt*50000 && receipt.total_remain_items.Single().item_index == 97372,
                  "Mot damage and loot");
            Send<Res_GuildRaidBossFinish>(result, 1057);
        }
        var owner = Send<Res_GuildRaidMemberContribution>(new Req_GuildRaidMemberContribution()).mem_list.Single();
        Check(owner.character_sn == sn && owner.attack_point == 100000 && owner.help_point == 0,
              "only the solo owner receives raid contribution");
        Send<Res_GuildRaidBossEnd>(new Req_GuildRaidBossEnd {boss_index=750000, boss_level=1}, 1058);
        var reward = Send<Res_GuildRaidReward>(claim).reward_item;
        Check(reward.item_index == 160040 && reward.get_item_count == 5, "Mot prize");
        Send<Res_GuildRaidReward>(claim, 1056);
        Console.WriteLine("Solo Mot raid OK, two attempts and one prize");
    }

    void VerifyEndgame() {
        History(5);
        var hero = Send<Res_GetMyCharacterData>(new Req_GetMyCharacterData {device_type=2}).character_data;
        Check(hero.character_sn == sn && hero.character_name == name && hero.character_exp == 1567614 &&
              hero.character_gold == 2780915 && hero.character_bone == 469 && hero.character_gem == 80 &&
              SoloLevel() == 64, "saved endgame balances");
        var world = Send<Res_GetWorldboss>(new Req_GetWorldboss {boss_index=176000});
        Check(world.boss_grade == 2 && world.boss_top_grade == 2 && world.clear_count == 0, "saved world boss");
        var board = Send<Res_DespairRankList>(new Req_DespairRankList {league_type=5}).rank_list.Single();
        Check(board.last_floor == 50 && board.soul_point == 700 && board.character_sn == sn && board.rank_no == 1,
              "saved Despair progress");
        var dungeons = Send<Res_GetDungeonList>(new Req_GetDungeonList()).dungeon_list;
        foreach (int index in new[]{215023,215013}) {
            var row = dungeons.Single(d=>d.dungeon_index == index);
            Check(row.dungeon_try_count == 2 && row.dungeon_remain_time > 0, "saved dungeon " + index);
        }
        int indexNow = CurrentMemory();
        var memory = Send<Res_Bloodmemory>(new Req_Bloodmemory {bm_index=indexNow}).myrank;
        Check(memory.rank_no == 1 && memory.try_count == 2 && memory.try_count_new_record == 2 &&
              memory.clear_time == 29.25f && memory.character_sn == sn, "saved Blood Memory record");
        var hunt = Send<Res_SalvationRankList>(new Req_SalvationRankList {league_type=4}).rank_list.Single();
        Check(hunt.character_sn == sn && hunt.win_count == 1 && hunt.total_point == 1, "saved Salvation");
        Check(Send<Res_CrackList>(new Req_CrackList()).cracks_data.Count == 0, "completed rift");
        Check(!Send<Res_PostList>(new Req_PostList()).post_list.Any(m=>m.post_type == 13 || m.post_type == 8),
              "no self-referral or early Blood Memory award");
        var raid = Send<Res_GuildRaidInfo>(new Req_GuildRaidInfo());
        Check(raid.raid_type == 2 && raid.play_count == 2 && raid.getrewad && raid.my_rank == 1 &&
              raid.attack_point == 100000 && raid.help_point == 0, "saved raid result");
        var inventory = Inventory().inven_data;
        Check(inventory.Where(i=>i.item_index == 160040).Sum(i=>i.item_count) == 5 &&
              inventory.Where(i=>i.item_index == 97372).Sum(i=>i.item_count) == 2, "saved raid loot");
        Send<Res_GuildRaidReward>(new Req_GuildRaidReward {boss_index=750000, boss_level=1}, 1056);
    }

    public static void RunEndgame(bool resume) {
        var player = new Modes(3, "Dual", true);
        if (!resume) {
            player.CheckProfile(campaignGold[5] + retryGold, campaignExp[5] + retryExp);
            // Keep the timed rank and its restart check in a single daily event.
            int left = player.Send<Res_Worldzone>(new Req_Worldzone()).bloodmemory.remain_sec;
            if (left < 90) System.Threading.Thread.Sleep(1000*(left+1));
            // The local weekly 200-gem grant funds the guild, preserving the
            // original 500 gems for two dungeon entries and the final rift.
            var pack = player.Send<Res_PremiumShopBuyItem>(new Req_PremiumShopBuyItem {index=127500, device_type=2});
            Check(pack.remain_gem == 700, "weekly local gem grant");
            var guild = new Req_GuildCreate {guild_name="Sunthorn", guild_info="Camp", emblem=1};
            Check(player.Send<Res_GuildCreate>(guild).remain_gem == 500, "200-gem guild creation");
            player.Send<Res_GuildCreate>(guild, 1106);
            Check(player.SoloLevel() == 41, "campaign level");
            player.Send<Res_CreateBloodmemory>(new Req_CreateBloodmemory {bm_index=player.CurrentMemory()}, 9996);
            player.ClimbDespair();
            // Prowler recommends level 10. At 63 its 151 XP and 301 gold
            // are reduced to 20% before rounding down, on all three clears.
            player.WorldBoss(30, 60);
            player.CheckProfile(2442721, 1536477, 479);
            player.Send<Res_SuccessWorldboss>(new Req_SuccessWorldboss {quest=objectives}, 9997);
            // Util.GetDungeonGrade selects 11 at level 63. Grade 20 is a
            // separate catalog-only packet check beyond the UI's level cap.
            int grade = (player.SoloLevel()-1)/6+1;
            player.LateDungeon(215023, grade, 220060, 5040, 5760, 450);
            player.LateDungeon(215013, 20, 220019, 15747, 12064, 400);
            player.CompleteMemory();
            player.CompleteHunt();
            player.CompleteRift();
            player.DefeatMot();
        }
        player.VerifyEndgame();
        if (resume) {
            player.Send<Res_GuildRaidBossEnd>(new Req_GuildRaidBossEnd {boss_index=750000, boss_level=1});
            Check(player.Send<Res_GuildRaidInfo>(new Req_GuildRaidInfo()).raid_type == 0, "closed raid");
            // WorldBossHUD advertises +20% for Carve and +20% for two
            // lethal attacks. The game sends their absolute counts.
            player.Send<Res_CreateWorldboss>(new Req_CreateWorldboss {boss_index=176000, boss_grade=2});
            var won = player.Send<Res_SuccessWorldboss>(new Req_SuccessWorldboss {
                // WebController.SuccessWorldboss puts XP skill points in this field.
                add_reward_item=34,
                achieve_update_datas={
                    new AchievementUpdateData {index=124006, grade=1, count=1},
                    new AchievementUpdateData {index=124007, grade=1, count=2}
                }
            });
            Check(won.reward_exp == 59 && won.get_exp == 29 && won.remain_exp == 1567702 &&
                  !won.achieve_update_datas.Any(r=>r.index==124006 || r.index==124007),
                  "per-attempt objective payout");
            player.ThreeSceneDungeon();
        }
        Console.WriteLine("BMNet 2.5.1 solo endgame {0} OK, {1} encrypted exchanges", resume ? "restart" : "play", packets);
    }
}
