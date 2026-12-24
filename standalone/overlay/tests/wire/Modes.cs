// Compiled against the Android 2.5.1 assemblies. No server fixture or database
// access: every serial, pickup, rank and balance comes from a typed response.
using System;
using System.Collections.Generic;
using System.Collections.Specialized;
using System.Linq;
using System.Net;
using System.Text;
using BMNet;

partial class Modes {
    static readonly HashSet<int> kinds = new HashSet<int>();
    static readonly bool[] objectives = {true, true, true, false, false};
    static int packets;
    const string endpoint = "http://127.0.0.1:8080/patch/";
    readonly WebClient client = new WebClient {Proxy=null};
    readonly string name;
    readonly long sn;
    string cookie;

    static void Check(bool ok, string detail) {
        if (!ok) throw new Exception(detail);
    }
    T Send<T>(object body, int expected=0) {
        var method = typeof(PurePacket).GetMethod("Create").MakeGenericMethod(body.GetType());
        var request = (PurePacket)method.Invoke(null, new object[] {body});
        if (cookie != null) client.Headers["Cookie"] = cookie;
        var data = client.UploadValues(endpoint, new NameValueCollection {{"payload", request.Serialize()}});
        var header = client.ResponseHeaders["Set-Cookie"];
        if (header != null) cookie = header.Split(';')[0];
        var reply = PurePacket.Deserialize(Encoding.UTF8.GetString(data));
        Check(reply.pid == request.pid + 1 && reply.pid == Convert.ToInt32(Enum.Parse(typeof(PACKET_ID), typeof(T).Name)),
              "response ID for " + typeof(T).Name);
        // Res_GetWorldboss doesn't derive from ResponseBase. Decode the common
        // error field separately, then let JsonFx populate the actual reply.
        int error = reply.GetPacket<ResponseBase>().error_code;
        Check(error == expected, typeof(T).Name + " expected " + expected + ", got " + error);
        packets++;
        kinds.Add(request.pid);
        return reply.GetPacket<T>();
    }

    Modes(string name, bool resume) {
        this.name = name;
        string device = "wire-test-" + name;
        var version = Send<Res_CheckVersion>(new Req_CheckVersion {device_uid=device, version_string="2.5.1", os_type_I0_A1=1});
        Check(version.udid == device, "device identity");
        var login = Send<Res_Login>(new Req_Login {android_uid=device, device_type=2});
        if (!resume) {
            Check(login.character_sn == 0, "new account");
            var fresh = Send<Res_CharacterCreate>(new Req_CharacterCreate {character_name=name, weapon_item_type=3, device_type=2});
            sn = fresh.character_data.character_sn;
        } else sn = login.character_sn;
        var profile = Send<Res_GetMyCharacterData>(new Req_GetMyCharacterData {device_type=2});
        Check(sn > 0 && profile.character_data.character_sn == sn && profile.character_data.character_name == name, "session");
        if (!resume) Check(profile.attend_count == 1 && profile.lete_count == 1 &&
                           profile.character_data.character_gold == 1500 && profile.character_data.character_mileage == 15, "first login");
    }

    static ItemData Item(InventoryData slot) {
        return new ItemData {inven_sn=slot.inven_sn, item_type=slot.item_type, item_index=slot.item_index, item_count=slot.item_count};
    }
    Res_GetInventoryData Inventory() {
        return Send<Res_GetInventoryData>(new Req_GetInventoryData());
    }
    void Mail() {
        var posts = Send<Res_PostList>(new Req_PostList()).post_list;
        Check(posts.Count == 2, "starter mail");
        var letter = posts.Single(p=>p.attach_item_index == 56350);
        Check(letter.attach_type == 4 && letter.attach_item_count == 1, "mail attachment");
        var claim = new Req_PostAttachReceive {post_sn=letter.post_sn};
        var gift = Send<Res_PostAttachReceive>(claim);
        var slot = gift.item_list.Single();
        Check(slot.item_index == 56350 && slot.get_item_count == 1 && gift.post_list.Count == 1 &&
              gift.remain_gem == 550 && gift.remain_gold == 2000 && gift.remain_mileage == 15, "mail contents");
        var repeat = Send<Res_PostAttachReceive>(claim);
        Check(repeat.remain_gold == gift.remain_gold && repeat.item_list.Count == 0, "duplicate mail claim");
        var equipped = Send<Res_ItemChange>(new Req_ItemChange {inven_sn=slot.inven_sn, item_index=slot.item_index});
        Check(equipped.inven_sn == slot.inven_sn && Inventory().inven_data.Single(i=>i.item_index == 56350).item_state == 1,
              "equip attachment");
        Send<Res_ItemLock>(new Req_ItemLock {inven_sn=slot.inven_sn, islock=true});
        var upgrade = Send<Res_SetInventorySlot>(new Req_SetInventorySlot {buy_type=TradeType.Gold, inven_index=1});
        Check(upgrade.inven_index == 2 && upgrade.remain_gold == gift.remain_gold - 50, "inventory expansion");
    }
    void Befriend(Modes other) {
        var found = Send<Res_FriendSearch>(new Req_FriendSearch {character_name=other.name}).search_data;
        Check(found.character_sn == other.sn, "friend search");
        Send<Res_FriendRequest>(new Req_FriendRequest {character_sn_res=found.character_sn});
        var received = other.Send<Res_FriendRequestList>(new Req_FriendRequestList()).request_data.Single();
        Check(received.character_sn == sn, "incoming friend");
        var accepted = other.Send<Res_FriendAccept>(new Req_FriendAccept {request_sn=received.request_sn, is_accept=true});
        Check(accepted.friends_data.Single().character_sn == sn && accepted.friends_current_count == 1, "accept");
        var friend = Send<Res_FriendList>(new Req_FriendList()).friends_data.Single();
        Check(friend.character_sn == other.sn && friend.last_login_date.Year >= 2020 && friend.summon_date.Year == 1970, "friend dates");
        var actor = Send<Res_GetOtherCharacterData>(new Req_GetOtherCharacterData {character_sn=friend.character_sn}).character_data;
        Check(actor.character_name == other.name && actor.wear_item.Count == 7, "other profile");
    }
    void Campaign(long companion, bool summon) {
        var first = Send<Res_CreateQuest>(new Req_CreateQuest {quest_index=20000, quest_level=1});
        Check(first.monster_data.Count == 11, "tutorial spawns");
        var prologue = Send<Res_SuccessQuest>(new Req_SuccessQuest {quest=objectives});
        Check(prologue.is_new_clear, "tutorial clear");
        var goal = prologue.achieve_update_datas.Single(g=>g.index == 121000 && g.completed);
        var award = Send<Res_GetAchieveReward>(new Req_GetAchieveReward {achieve_data=new AchievementUpdateData {
            index=goal.index, grade=goal.grade, count=goal.current_complete_count}});
        Check(award.achieve_data.grade == 2, "achievement advance");
        var start = Send<Res_CreateQuest>(new Req_CreateQuest {quest_index=20001, quest_level=1});
        Check(start.monster_data.Count == 27 && start.item_data.Count == 3 &&
              start.item_data.All(i=>i.spawner_type == SpawnerType.Item && i.drop_items.Count > 0), "first battle");
        var helper = start.comrade_data.Single(row=>row.spawner_type == SpawnerType.Companion);
        Check(helper.comrade_data.character_sn == companion && helper.uid == "711fbd36-826f-4316-96d9-ac4e5e145775", "companion");
        var pickup = start.monster_data.SelectMany(m=>m.drop_items).FirstOrDefault(i=>i.item_index == 30000)
                     ?? start.item_data.First().drop_items.First();
        var finish = new Req_SuccessQuest {quest=objectives, isdamage=true, items_drop={pickup}};
        if (summon) {
            var payment = Send<Res_UseConsumable>(new Req_UseConsumable {use_type=307, trade_type=2});
            Check(payment.remain_count == 495, "summon charge");
            finish.summonedCompanions.Add(companion);
        }
        var result = Send<Res_SuccessQuest>(finish);
        Check(result.clear_rank == 2 && result.reward_gold == 41 && result.reward_exp == 5 &&
              result.tutorial_index == 187005 && result.get_items_drop.Single().item_index == pickup.item_index &&
              result.total_remain_items.Single().inven_sn > 0 && result.achieve_update_datas.Count > 0, "quest reward");
        Send<Res_SuccessQuest>(finish, 9997);
        if (summon) {
            var reset = Send<Res_FriendSummonReset>(new Req_FriendSummonReset());
            Check(reset.remain_gem == award.remain_gem - 30 && reset.friends_data.Single().summon_date.Year == 1970, "summon reset");
        }
    }
    void Clear(int index, int tutorial) {
        Send<Res_CreateQuest>(new Req_CreateQuest {quest_index=index, quest_level=1});
        var end = Send<Res_SuccessQuest>(new Req_SuccessQuest {quest=objectives});
        Check(end.quest_index == index && end.tutorial_index == tutorial, "guide for " + index);
    }
    void Workshop() {
        var weapon = Inventory().inven_data.Single(i=>i.item_index == 45000);
        var stone = Send<Res_TutorialStart>(new Req_TutorialStart()).item_list.Single();
        Check(stone.item_index == 97002 && stone.item_count == 3, "upgrade stone");
        var upgrade = Send<Res_ItemUpgrade>(new Req_ItemUpgrade {
            inven_sn=weapon.inven_sn, item_index=weapon.item_index, ugr_stone={Item(stone)}});
        Check(upgrade.upgrade_item.item_index == 45004 && upgrade.upgrade_item.inven_sn == weapon.inven_sn, "reinforce");
        Clear(20002, 187030);
        Clear(20003, 187060);
        var spare = Send<Res_TutorialStart>(new Req_TutorialStart()).item_list.Single();
        Check(spare.item_index == 45000 && spare.inven_sn != weapon.inven_sn, "spare");
        var salvage = Send<Res_DisAssembleItem>(new Req_DisAssembleItem {items={Item(spare)}});
        Check(salvage.items_get.First().item_index == 97002, "salvage");
        Clear(20004, 187090);
        var kit = Send<Res_TutorialStart>(new Req_TutorialStart()).item_list.ToDictionary(i=>i.item_index);
        var composition = Send<Res_ComposeItem>(new Req_ComposeItem {
            compose_main=Item(upgrade.upgrade_item), compose_sub={Item(kit[45004])}});
        Check(composition.compose_result.item_index == 45005 && composition.compose_result.inven_sn == weapon.inven_sn,
              "compose");
    }
    void Guild(Modes other) {
        Send<Res_GuildCreate>(new Req_GuildCreate {guild_name="Juniper", guild_info="Camp", emblem=1});
        var guild = Send<Res_GuildInfo>(new Req_GuildInfo());
        Check(guild.master_name == name && guild.introduce == "Camp", "guild creation");
        other.Send<Res_GuildJoin>(new Req_GuildJoin {guild_sn=guild.guild_sn});
        var request = Send<Res_GuildJoinList>(new Req_GuildJoinList()).character_list.Single();
        Check(request.character_sn == other.sn && request.reg_date.Year >= 2020, "guild application");
        Send<Res_GuildPermission>(new Req_GuildPermission {target_character_sn=request.character_sn, proc_type=0});
        var members = other.Send<Res_GuildMemberList>(new Req_GuildMemberList()).member;
        Check(members.Count == 2 && members.Single(m=>m.grade == 0).character_sn == sn &&
              members.All(m=>m.last_update_time.Year >= 2020), "guild roster");
        Send<Res_GuildAttend>(new Req_GuildAttend());
        Send<Res_GuildAttend>(new Req_GuildAttend(), 1114);
        Check(Send<Res_GuildRaidInfo>(new Req_GuildRaidInfo()).raid_type == 0, "raid status");
    }
    void WorldBoss(int expectedExp, int expectedGold) {
        var query = new Req_GetWorldboss {boss_index=176000};
        Check(Send<Res_GetWorldboss>(query).boss_grade == 1, "world boss grade");
        long fame = Send<Res_GuildInfo>(new Req_GuildInfo()).fame;
        for (int i = 1; i <= 3; ++i) {
            var start = Send<Res_CreateWorldboss>(new Req_CreateWorldboss {boss_index=query.boss_index, boss_grade=1});
            var boss = start.boss_data.First();
            Check(boss.index == 179500 && boss.spawner_type == SpawnerType.Boss && boss.parts1_item.item_index > 0, "world boss");
            var drop = boss.drop_items.First();
            var end = Send<Res_SuccessWorldboss>(new Req_SuccessWorldboss {quest=objectives, isdamage=true, items_drop={drop}});
            Check(end.reward_exp == expectedExp && end.reward_gold == expectedGold,
                  "world boss XP and gold " + i + ": " + end.reward_exp + "/" + end.reward_gold);
            Check(end.clear_rank == 2 && end.is_new_clear == (i == 1) && end.ClearCount == i % 3 &&
                  end.get_items_drop.Single().item_index == drop.item_index && end.total_remain_items.Single().get_item_count == 1,
                  "world boss clear " + i);
        }
        Check(Send<Res_GetWorldboss>(query).boss_grade == 2, "world boss promotion");
        Check(Send<Res_GuildInfo>(new Req_GuildInfo()).fame == fame + 9, "guild fame");
        var mail = Send<Res_PostList>(new Req_PostList()).post_list.Single(p=>p.post_type == 150);
        Check(mail.day_count == 16 && mail.attach_item_count == 200 && mail.quest_index == query.boss_index, "boss reward mail");
    }
    void Dungeon() {
        var dungeons = Send<Res_GetDungeonList>(new Req_GetDungeonList()).dungeon_list;
        Check(dungeons.Count == 9 && dungeons.Single(x=>x.dungeon_index == 215001).dungeon_try_count == 1, "dungeon list");
        var start = Send<Res_CreateDungeon>(new Req_CreateDungeon {dungeon_index=215001, dungeon_lev=1, buy_type=TradeType.Gem});
        var stage = start.dungeonData.Single();
        Check(stage.dungeon_index == 215001 && stage.monster_data.Count == 22, "dungeon stage");
        var item = stage.monster_data.SelectMany(m=>m.drop_items).First();
        var end = Send<Res_SuccessDungeon>(new Req_SuccessDungeon {
            dungeon_index=215001, dungeon_level=1, quest=objectives, isdamage=true, items_drop={item}});
        Check(end.clear_rank == 2 && end.reward_gold == 660 && end.reward_exp == 250 &&
              end.get_items_drop.Single().item_index == item.item_index, "dungeon rewards");
    }
    void Raid(Modes other) {
        // Exercise all three dungeon bosses at their highest supplied difficulty.
        // The earned XP also meets the level 30 guild contribution requirement.
        foreach (int index in new[] {215003, 215013, 215023}) {
            var run = Send<Res_CreateDungeon>(new Req_CreateDungeon {dungeon_index=index, dungeon_lev=20, buy_type=TradeType.Gem});
            var boss = run.dungeonData.Single().boss_data.Single();
            Check(boss.uid.Length == 36 && boss.index > 0 && boss.spawner_type == SpawnerType.Boss, "dungeon boss");
            var rewards = Send<Res_SuccessDungeon>(new Req_SuccessDungeon {
                dungeon_index=index, dungeon_level=20, quest=objectives, items_drop={boss.parts1_item}});
            Check(rewards.reward_exp == 15747 && rewards.get_items_drop.Single().item_index == boss.parts1_item.item_index,
                  "dungeon boss part");
        }
        Send<Res_GuildCoinGive>(new Req_GuildCoinGive {trade_type=0, give_coin=1});
        var summon = Send<Res_GuildRaidBossSpwan>(new Req_GuildRaidBossSpwan {boss_index=750000, boss_level=1});
        Check(summon.remain_guild_coin == 0, "raid summon");
        var raid = Send<Res_GuildRaidBossCreate>(new Req_GuildRaidBossCreate {boss_index=750000, boss_level=1, friends={other.sn}});
        Check(raid.comrade_data.Single().comrade_data.character_sn == other.sn && raid.boss_data.Count == 2, "raid team");
        var drops = raid.boss_data.SelectMany(b=>b.drop_items).ToList();
        Check(drops.Count >= 1 && drops.Count <= 3 && drops.All(i=>i.item_index >= 97370 && i.item_index <= 97372), "raid pickups");
        var receipt = Send<Res_GuildRaidBossFinish>(new Req_GuildRaidBossFinish {
            attack_damage=50000, items_drop={drops.First()},
            helper=new List<GuildBossDamageData> {new GuildBossDamageData {character_sn=other.sn, attack_damage=3000}}});
        Check(receipt.total_damage == 50000 && receipt.total_remain_items.Single().item_index == drops.First().item_index, "raid damage");
        var status = other.Send<Res_GuildRaidInfo>(new Req_GuildRaidInfo());
        Check(status.help_point == 3000 && status.minus_boss_hp == 50000, "shared raid progress");
        other.Send<Res_GuildRaidBossCreate>(new Req_GuildRaidBossCreate {boss_index=750000, boss_level=2});
        other.Send<Res_GuildRaidBossFinish>(new Req_GuildRaidBossFinish {attack_damage=50000});
        Check(Send<Res_GuildRaidInfo>(new Req_GuildRaidInfo()).raid_type == 2, "raid victory");
        foreach (Modes member in new[] {this, other}) {
            var request = new Req_GuildRaidReward {boss_index=750000, boss_level=1};
            var prize = member.Send<Res_GuildRaidReward>(request).reward_item;
            Check(prize.item_index == 160040 && prize.get_item_count > 0, "raid prize");
            member.Send<Res_GuildRaidReward>(request, 1056);
            member.Send<Res_GuildRaidBossEnd>(new Req_GuildRaidBossEnd {boss_index=750000, boss_level=1});
        }
    }
    void Arena() {
        var initial = Send<Res_ArenaData>(new Req_ArenaData());
        var request = new Req_ArenaEnd {match_type=MatchType.FriendshipMatch1, is_win=true};
        var win = Send<Res_ArenaEnd>(request);
        Check(initial.remain_coin == 50 && win.get_item.get_item_count == 5, "arena receipt");
        Send<Res_ArenaEnd>(request, 9999);
    }
    void Challenges(Modes other) {
        var state = Send<Res_GetDespairList>(new Req_GetDespairList());
        Check(state.floor_status == 0 && state.league_type == 1, "Despair entry");
        var stage = Send<Res_CreateDespair>(new Req_CreateDespair {despair_index=270001, despair_lev=1});
        Check(stage.monster_data.Any(x=>x.index == 300001), "Despair fairy");
        var floor = Send<Res_SuccessDespair>(new Req_SuccessDespair {despair_index=270001, despair_level=1, clear_rank=2});
        Check(floor.reward_exp == 108 && floor.reward_gold == 181, "Despair rewards");
        var rank = Send<Res_DespairRankList>(new Req_DespairRankList {league_type=1}).rank_list.First();
        Check(rank.last_floor == 1 && rank.character_sn == sn && rank.rank_no == 1, "Despair rank");

        var blood = Send<Res_CreateBloodmemory>(new Req_CreateBloodmemory {bm_index=177002});
        Check(blood.boss_data.First().index == 183017, "Blood Memory boss");
        var clear = Send<Res_SuccessBloodmemory>(new Req_SuccessBloodmemory {play_time_sec=28.5f, quest=objectives});
        Check(clear.rank == 1 && clear.get_gold == 300000, "Blood Memory clear");
        var record = other.Send<Res_BloodmemoryRankList>(new Req_BloodmemoryRankList {bm_index=177002}).ranks.Single();
        Check(record.character_sn == sn && record.clear_time == 28.5f && record.date_new_record.Year >= 2020, "timed rank");

        var target = Send<Res_GetSalvationList>(new Req_GetSalvationList()).salvation_data.Single();
        Check(!target.isplay && target.character_sn == other.sn, "Salvation opponents");
        var encounter = Send<Res_CreateSalvation>(new Req_CreateSalvation {
            target_character_sn=target.character_sn, quest_index=29700, quest_level=1, use_bone=5});
        Check(encounter.corrupt_data.comrade_data.character_sn == other.sn, "Salvation target");
        var victory = Send<Res_SuccessSalvation>(new Req_SuccessSalvation {quest=objectives});
        Check(victory.character_name == other.name && victory.salvation_data.Single().iswin && victory.my_rank == 1,
              "Salvation record");
    }
    void Plunder(Modes other) {
        var found = Send<Res_GetPlunderTarget>(new Req_GetPlunderTarget {expedition_index=185010});
        var defender = found.target_list.Single();
        Check(defender.character_sn == other.sn && defender.total_product == 8000, "mine");
        var mine = Send<Res_PlunderCreate>(new Req_PlunderCreate {expedition_index=185010, target_character_sn=defender.character_sn});
        var symbol = mine.object_data.Single();
        Check(symbol.index == 19900 && symbol.spawner_type == SpawnerType.Object &&
              mine.comrade_data.Single().comrade_data.character_sn == other.sn, "mine defender");
        var plunder = Send<Res_PlunderSuccess>(new Req_PlunderSuccess {quest=objectives});
        Check(plunder.isplunder && plunder.get_count == defender.total_product, "mine payout");
        other.Send<Res_PlunderCreate>(new Req_PlunderCreate {expedition_index=185010, target_character_sn=sn, is_retake=true});
        var retake = other.Send<Res_PlunderSuccess>(new Req_PlunderSuccess {quest=objectives});
        Check(!retake.isplunder && retake.get_count == 4000, "retake");
        var collected = Send<Res_PlunderAttackerEnd>(new Req_PlunderAttackerEnd {expedition_index=185010});
        Check(collected.get_count + retake.get_count == plunder.get_count, "shared payout");
        var eco = Send<Res_ExpeditionEnd>(new Req_ExpeditionEnd {index=185040});
        Check(eco.get_buff.type == 101 && eco.get_buff.remain_sec > 7100, "Echo duration");
        var extension = Send<Res_EcoBuffBuy>(new Req_EcoBuffBuy());
        Check(extension.eco_expedition == 1 && extension.character_buff.remain_sec > 14300, "Echo extension");
    }
    void Invite(Modes other) {
        var offered = Send<Res_CrackOpen>(new Req_CrackOpen {crack_index=175000, is_gem=true}).cracks_data.Single();
        var visible = other.Send<Res_CrackList>(new Req_CrackList()).cracks_data.Single();
        Check(visible.crack_sn == offered.crack_sn && visible.master_character_name == name &&
              visible.status_type == CrackStatusType.Share, "shared rift");
        var joined = other.Send<Res_CrackJoin>(new Req_CrackJoin {crack_index=visible.crack_index});
        Check(joined.cracks_data.Single().crack_sn == offered.crack_sn, "join rift");
    }
    void Rift(Modes other, bool resume) {
        if (resume) {
            var friend = Send<Res_FriendList>(new Req_FriendList()).friends_data.Single();
            Check(friend.character_sn == other.sn && friend.summon_date > friend.last_login_date, "saved summon cooldown");
        }
        var start = Send<Res_CreateCrack>(new Req_CreateCrack {crack_index=175000, crack_level=1, friends={other.sn}});
        var boss = start.boss_data.First();
        Check(start.comrade_data.Single().comrade_data.character_sn == other.sn && boss.index == 179000, "rift team");
        if (!resume) return;
        var item = boss.drop_items.First();
        var request = new Req_SuccessCrack {quest=objectives, items_drop={item}};
        var end = Send<Res_SuccessCrack>(request);
        Check(end.reward_exp == 665 && end.reward_gold == 780 && end.clear_rank == 2 &&
              end.total_remain_items.Single(i=>i.item_index==item.item_index).get_item_count == 1 &&
              end.total_remain_items.Single(i=>i.item_index==96200).get_item_count == 3 &&
              end.get_quest_Items.Single(i=>i.item_index==96200).item_count == 3, "rift reward");
        Send<Res_SuccessCrack>(request, 9997);
        Check(Send<Res_CrackList>(new Req_CrackList()).cracks_data.Count == 0, "completed rift");
    }
    void Resume(Modes other) {
        var inventory = Inventory();
        Check(inventory.inven_index == 2 && inventory.inven_data.Any(i=>i.item_index == 45005 && i.item_state == 1) &&
              inventory.inven_data.Any(i=>i.item_index == 56350 && i.item_state == 1 && i.is_lock), "saved gear");
        Check(Send<Res_GetWorldboss>(new Req_GetWorldboss {boss_index=176000}).boss_grade == 2, "saved world boss");
        Check(other.Send<Res_GuildInfo>(new Req_GuildInfo()).master_name == name, "saved guild");
        Rift(other, true);
        other.Rift(this, true);
        var mail = Send<Res_PostList>(new Req_PostList()).post_list.Single(p=>p.post_type == 13);
        Check(mail.quest_index == 175000 && mail.target_character_name == other.name, "rift referral");
        var claim = new Req_PostAttachReceive {post_sn=mail.post_sn};
        Check(Send<Res_PostAttachReceive>(claim).item_list.Single().item_index == 96200, "referral item");
        Check(Send<Res_PostAttachReceive>(claim).item_list.Count == 0, "duplicate referral");
    }

    void StoryBoons() {
        // This path uses only real start/result packets. Never prefill a save to
        // unlock a mode. Cover the actual response shapes consumed by the two
        // different friend tabs and advance through the final statue.
        var offers = new HashSet<int> {20006, 20010, 20021, 20030, 20036};
        var joined = new HashSet<long>();
        for (int stage=20002; stage<=20060; stage++) {
            var entry = Send<Res_CreateQuest>(new Req_CreateQuest {quest_index=stage, quest_level=1});
            Check(entry.monster_data.Count > 0, "missing stage " + stage);
            if (stage == 20007) {
                var boon = entry.comrade_data.Single(a=>a.spawner_type == SpawnerType.Companion);
                Check(boon.comrade_data.character_name == "NPC Morgan" &&
                      boon.uid == "64d0a7ad-0f3b-4b8c-bf3d-709beaaf5af9", "Boon in Act 2");
            }
            var victory = Send<Res_SuccessQuest>(new Req_SuccessQuest {quest=objectives});
            Check(victory.quest_index == stage && victory.is_new_clear, "progress " + stage);
            if (!offers.Contains(stage)) continue;
            var camp = Send<Res_Campzone>(new Req_Campzone());
            Check(camp.is_new_friend_request, "missing Boon notification");
            var pending = Send<Res_FriendRequestList>(new Req_FriendRequestList()).request_data.Single();
            Check(joined.Add(pending.character_sn), "duplicate invitation");
            var accept = Send<Res_FriendAccept>(new Req_FriendAccept {request_sn=pending.request_sn, is_accept=true});
            Check(accept.friends_data.Count == 0, "answered Boon should leave requests tab");
            var friends = Send<Res_FriendList>(new Req_FriendList()).friends_data;
            Check(accept.friends_current_count == friends.Count &&
                  joined.IsSubsetOf(friends.Select(x=>x.character_sn)), "accepted Boons");
            if (stage == 20006) {
                var resumed = Send<Res_Campzone>(new Req_Campzone());
                Check(camp.tutorial_index == 187170 && resumed.tutorial_index == 187172 &&
                      !resumed.is_new_friend_request, "Boon tutorial progress");
            }
        }
        var map = Send<Res_Worldzone>(new Req_Worldzone());
        Check(map.expedition.Count == 5 && map.boss.Count == 5, "unlocked world map");
    }

    void Solo(bool resume) {
        var allies = Send<Res_FriendList>(new Req_FriendList()).friends_data;
        Check(allies.Count == (resume ? 5 : 2) && allies.All(a=>a.character_name.StartsWith("NPC ")), "NPC helpers");
        foreach (var ally in allies) {
            var full = Send<Res_GetOtherCharacterData>(new Req_GetOtherCharacterData {character_sn=ally.character_sn}).character_data;
            Check(full.character_name == ally.character_name && full.wear_item.Count >= 6, "NPC equipment");
        }
        Check(Send<Res_FriendRequestList>(new Req_FriendRequestList()).request_data.Count == 0, "no invitations");
        Check(Send<Res_ArenaData>(new Req_ArenaData()).remain_coin == 0, "arena inactive");
        Send<Res_ArenaEnd>(new Req_ArenaEnd {match_type=MatchType.FriendshipMatch1, is_win=true}, 9999);
        if (!resume) {
            Campaign(allies[0].character_sn, false);
            StoryBoons();
            allies = Send<Res_FriendList>(new Req_FriendList()).friends_data;
            // The Android app returns to the title on USER_SESSION_END.
            var request = new Req_GuildCreate {guild_name="Juniper", guild_info="Camp", emblem=1};
            Send<Res_GuildCreate>(request, 100);
            Send<Res_GuildCreate>(request, 100);
            var refreshed = new Modes(name, true);
            var hero = refreshed.Send<Res_GetMyCharacterData>(new Req_GetMyCharacterData {device_type=2}).character_data;
            Check(hero.character_gem == 300 && hero.guild_name == "Juniper" && hero.guild_emblem == 1,
                  "private guild and 200-gem cost after refresh");
            cookie = refreshed.cookie;
            var options = Send<Res_GetSalvationList>(new Req_GetSalvationList()).salvation_data;
            Check(options.Count == 3 && options.All(x=>x.character_name.StartsWith("NPC ")), "solo opponents");
            var target = options[0];
            var encounter = Send<Res_CreateSalvation>(new Req_CreateSalvation {
                target_character_sn=target.character_sn, quest_index=29700, quest_level=1, use_bone=5});
            Check(encounter.corrupt_data.comrade_data.character_sn == target.character_sn, "offline encounter");
            var victory = Send<Res_SuccessSalvation>(new Req_SuccessSalvation {quest=objectives});
            Check(victory.character_name == target.character_name && victory.my_rank == 1, "saved victory");
            var found = Send<Res_GetPlunderTarget>(new Req_GetPlunderTarget {expedition_index=185010});
            Check(found.target_list.Count == 5, "five Plunder targets");
            var defender = found.target_list[0];
            var mine = Send<Res_PlunderCreate>(new Req_PlunderCreate {expedition_index=185010,
                target_character_sn=defender.character_sn, friends={allies[0].character_sn, allies[1].character_sn}});
            Check(mine.comrade_data.Count == 3 && mine.comrade_data[0].comrade_data.character_sn == defender.character_sn,
                  "NPC defender with two helpers");
            var payout = Send<Res_PlunderSuccess>(new Req_PlunderSuccess {quest=objectives});
            Check(payout.isplunder && payout.get_count == defender.total_product, "NPC mine payout");
        } else {
            Check(allies.Count(a=>a.summon_date.Year > 1970) == 2, "saved NPC cooldowns");
            var reset = Send<Res_FriendSummonReset>(new Req_FriendSummonReset());
            Check(reset.friends_data.All(a=>a.summon_date.Year == 1970), "reset NPC cooldowns");
            Send<Res_CrackOpen>(new Req_CrackOpen {crack_index=175000, is_gem=true});
            var rift = Send<Res_CreateCrack>(new Req_CreateCrack {crack_index=175000, crack_level=1, friends={allies[0].character_sn}});
            Check(rift.comrade_data.Single().comrade_data.character_sn == allies[0].character_sn, "solo rift helper");
            var clear = Send<Res_SuccessCrack>(new Req_SuccessCrack {quest=objectives});
            Check(clear.reward_exp == 665 && clear.reward_gold == 780 &&
                  clear.total_remain_items.Single(i=>i.item_index==96200).get_item_count == 3, "solo rift rewards");
        }
        Check(Send<Res_GuildMemberList>(new Req_GuildMemberList()).member.Single().character_sn == sn, "private guild");
        if (resume) {
            Send<Res_GuildDelete>(new Req_GuildDelete(), 100);
            Send<Res_GuildDelete>(new Req_GuildDelete(), 1130);
            var refreshed = new Modes(name, true);
            var hero = refreshed.Send<Res_GetMyCharacterData>(new Req_GetMyCharacterData {device_type=2}).character_data;
            Check(hero.character_sn == sn && hero.guild_sn == 0 && hero.guild_name == "" && hero.guild_emblem == 0,
                  "private guild disbanded after refresh");
        }
    }

    static void Main(string[] args) {
        bool resume = args[0].EndsWith("resume");
        if (args[0].StartsWith("solo-")) {
            new Modes("Cedar", resume).Solo(resume);
            Console.WriteLine("BMNet 2.5.1 {0} OK, {1} encrypted exchanges, {2} request types", args[0], packets, kinds.Count);
            return;
        }
        var a = new Modes("Cedar", resume);
        var b = new Modes("Aspen", resume);
        if (resume) a.Resume(b);
        else {
            a.Mail();
            a.Befriend(b);
            a.Campaign(b.sn, true);
            b.Campaign(a.sn, false);
            a.Workshop();
            a.Guild(b);
            a.WorldBoss(151, 301);
            a.Dungeon();
            a.Challenges(b);
            a.Plunder(b);
            a.Arena();
            a.Raid(b);
            a.Invite(b);
            // Only the server save persists between the two processes.
            a.Rift(b, false);
            b.Rift(a, false);
        }
        Console.WriteLine("BMNet 2.5.1 {0} OK, {1} encrypted exchanges, {2} request types", args[0], packets, kinds.Count);
    }
}
