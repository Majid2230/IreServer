"""Rift IV–VI loot, unlocks and interrupted attempts on the encrypted solo API."""
from collections import Counter
import csv
from importlib.util import find_spec
import os
import unittest
from unittest.mock import patch

from expansion import gear, rifts, world
from replay import ROOT
from test_server import EncryptedBMNet


# Independent cutoffs. Each interval includes its first and last possible roll.
BANDS = {
    4: ((0, 19, "Legendary"), (20, 999, None)),
    5: ((0, 9, "Mythical"), (10, 999, None)),
    6: ((0, 14, "Mythical"), (15, 16, "Chaos"), (17, 999, None)),
}
GATES = {4: "20063:5", 5: "20035:6", 6: "20063:6"}
# Independent expectations, in the same order as the encounter cards.
TOP = {
    4: ("The Two Shallows", "Sounding Hammer", "Breakwater", "Squall Tachi", "Drowned Bell"),
    5: ("Door of the Kiln", "The Ninth Thunder", "Crucible", "Cinder Bride", "Furnace Jaw"),
    6: ("Last Horizon", "The Broken Hours", "Hollow Crown", "Spindle of Dusk", "Dawn and Ruin"),
}
TOP_SUITS = {4: (2, 4), 5: (2, 3), 6: (2,)}
MAIN_COUNT = {4:(16,0,20,24,4), 5:(16,0,20,24,24), 6:(6,4,10,12,14)}


class RiftLoot(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with (ROOT / "DB_Data/SystemData_Item.csv").open(encoding="utf-8-sig", newline="") as f:
            cls.items = {int(r["Index"]): r for r in csv.DictReader(f)}

    def setUp(self):
        super().setUp()
        if gear.mats(4)[0] not in self.items:
            self.skipTest("Generate the expansion catalogs before running Rift tests")
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_CAMPAIGN_GRACE_SECONDS="0"))
        self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()
        self.db.set_currency("guest-A", gold=2_000_000)
        with self.db.packet():
            self.player()["inven_index"] = 1050

    def player(self):
        return self.db.get_player("guest-A")

    def unlock(self, depth):
        with self.db.packet():
            self.player()["quests"]["cleared_map"][GATES[depth]] = True

    def reconnect(self):
        self.db.data = {"players": {}}
        self.db._load()
        self.c, _ = self.login("guest-A")

    def quantities(self):
        counts = Counter()
        for slot in self.inventory(self.c).values():
            counts[slot["item_index"]] += slot["item_count"]
        return counts

    def summon(self, depth, profile):
        index = 175000 + (depth - 1) * 100 + profile
        token = 3100000 + index - 175300
        self.db.add_item("guest-A", token, 1)
        result = self.send(self.c, 82005, crack_index=index, is_gem=False)
        item = result["item_data"]
        self.assertEqual((item["item_index"], item["item_count"]), (token, 0))
        self.assertEqual(self.quantities()[token], 0)
        return dict(crack_index=index, crack_level=1)

    def boundaries(self, depth):
        self.unlock(depth)
        clears = 0
        for p in range(5):
            # Force one direct gear pickup and one matching material from the
            # real quest list, keeping the bonus draw independent.
            main = gear.main_gear(depth, p)
            material = gear.mats(depth)[p % 2]
            target = main[0] if main else 98952
            def prioritize(entries):
                entries.sort(key=lambda i: i not in (material, target))

            runs = 0
            for lo, hi, tier in BANDS[depth]:
                for roll in (lo, hi):
                    with self.subTest(depth=depth, profile=p, roll=roll), \
                            patch.object(rifts, "randrange", return_value=roll) as draw:
                        req = self.summon(depth, p)
                        before = self.quantities()
                        with patch("QuestsHandlers.quests_handler.random.shuffle",side_effect=prioritize), \
                                patch("random.randrange",side_effect=[0,99,99]* (2 if (depth,p)==(6,2) else 1)), \
                                patch("QuestsHandlers.quests_bosscrack_handler._boss_pickup_count", return_value=3), \
                                patch("random.choice",side_effect=lambda pool:pool[0]):
                            start = self.send(self.c, 82009, **req)
                        drops = [slot for slot in start["boss_data"][0]["drop_items"] if slot["item_index"] in (target,material)]
                        self.assertCountEqual([i["item_index"] for i in drops], [target, material])
                        self.reconnect()
                        self.assertEqual(self.send(self.c, 82009, **req)["boss_data"], start["boss_data"])
                        draw.assert_not_called()
                        win = self.send(self.c, 82015, items_drop=drops)
                        self.assertEqual(win["crack_index"], req["crack_index"])
                        expected = Counter([material, target])
                        if (depth,p)==(6,2):
                            expected = Counter(drop["item_index"] for actor in start["boss_data"]
                                               for drop in actor["drop_items"])
                        paid = Counter()
                        for drop in win["get_items_drop"]:
                            paid[drop["item_index"]] += drop["item_count"]
                        self.assertEqual(paid,expected)
                        *bonus, shards = win["get_quest_Items"]
                        expected[96200] = {4:14,5:17,6:25}[depth]
                        self.assertEqual((shards["item_index"],shards["item_count"]),(96200,expected[96200]))
                        if tier:
                            reward, = bonus
                            index = reward["item_index"]
                            self.assertIn(index, gear.bonus_gear(depth, p, tier))
                            self.assertEqual(reward["item_count"], 1)
                            self.assertEqual(self.items[index]["Rarity"], tier)
                            suit = p == 3 if (depth,tier)==(6,"Mythical") else p in TOP_SUITS[depth]
                            kind = "Armor" if suit else "Weapon"
                            self.assertEqual(self.items[index]["Category"], kind)
                            expected[index] += 1
                        elif (depth,p,roll)==(6,4,17):
                            reward,=bonus
                            self.assertIn(reward["item_index"],gear.SUN_CHAOS)
                            expected[reward["item_index"]]+=1
                        else:
                            self.assertEqual(bonus, [])
                        changed = win["total_remain_items"]
                        granted = Counter()
                        for slot in changed:
                            granted[slot["item_index"]] += slot["get_item_count"]
                        self.assertEqual(granted,expected)
                        self.assert_rejected(self.c, 82015, 9997, items_drop=drops)
                        self.reconnect()
                        self.assert_rejected(self.c, 82015, 9997, items_drop=drops)
                        self.assert_rejected(self.c, 82009, 957, **req)
                        self.assertEqual(self.quantities(), before + expected)
                        runs += 1
                        clears += 1
                        self.assertEqual(self.player()["exp_depths"], {str(depth): clears})
                        self.assertEqual(self.player()["exp_cards"][str(req["crack_index"])], runs)
                        draw.assert_called_once_with(1000)

    def test_boss_ownership_and_signature_pickup(self):
        from QuestsHandlers.quests_bosscrack_handler import timespace_quests
        from QuestsHandlers.quests_handler import _drop_items_for_row
        owners = {}
        for card,(depth,profile) in rifts.CARDS.items():
            direct = gear.main_gear(depth,profile)
            signature = gear.signature_ids(depth,profile)
            self.assertEqual(bool(signature),bool(MAIN_COUNT[depth][profile]))
            self.assertTrue(signature.issubset(direct))
            prizes = direct + [v for t in gear.BONUS_TIERS[depth] for v in gear.bonus_gear(depth,profile,t)]
            for item in prizes:
                self.assertEqual(owners.setdefault(item//40,card),card)
            from QuestsHandlers import quests_handler as qh
            from QuestsHandlers.quests_bosscrack_handler import _rift_pickups
            offers=timespace_quests.get(card,1)["drop_items"]
            for roll in (0,99):
                with patch("random.randrange",side_effect=[roll,99,99]):
                    picks=[v['item_index'] for v in _rift_pickups(qh,depth,profile,offers)]
                self.assertEqual(len(set(picks)),3)
                self.assertTrue(set(picks).issubset(offers))
                wanted=Counter(self.items[j]["Category"] for j in direct)
                actual=Counter(self.items[j]["Category"] for j in picks)
                self.assertEqual(actual["Armor"],int(bool(wanted["Armor"])))
                self.assertEqual(actual["Weapon"],int(roll==0 and bool(wanted["Weapon"])))

    def test_weapon_rates_and_common_tiers(self):
        from expansion import returns
        for d,lead in rifts.ALL_CARDS.values():
            for member in returns.members(d,lead):
                ids=set(gear.main_gear(d,member))
                reached=set()
                for grade in (19,20):
                    weapons=armor=0
                    for toss in range(100):
                        for pool in gear.common_slots(d,member,toss,grade,grade):
                            reached.update(pool)
                            types={self.items[i]["Category"] for i in pool}
                            self.assertEqual(len(types),1)
                            weapons+=int("Weapon" in types)
                            armor+=int("Armor" in types)
                            allowed={4:"OtherWorldly",5:"Hero",6:"Legendary"}[d]
                            if grade<20 and d<6 and (d,member) not in ((4,10),(5,11)):
                                allowed={4:"Hero",5:"Legendary"}[d]
                            self.assertEqual({self.items[j]["Rarity"] for j in pool},{allowed})
                    self.assertEqual(weapons,{4:30,5:22,6:15}[d] if any(self.items[i]["Category"]=="Weapon" for i in ids) else 0)
                    self.assertEqual(armor,100 if any(self.items[i]["Category"]=="Armor" for i in ids) else 0)
                self.assertEqual(reached,ids)

    def test_throne_pair_preserves_paid_attempt_and_loot(self):
        from QuestsHandlers import encounters
        from expansion import rift_forge
        self.unlock(6)
        req = self.summon(6, 2)
        self.assertEqual(req["crack_index"], 175502)
        with patch("QuestsHandlers.quests_bosscrack_handler._boss_pickup_count", return_value=3):
            initial = self.send(self.c, 82009, **req)
        crown, veil = initial["boss_data"]
        self.assertEqual([crown["index"], veil["index"]], [181012, 181018])
        self.assertEqual(crown["uid"], "fd612554-5934-40d3-af2b-124fdb0d9cc9")
        self.assertNotEqual(crown["uid"], veil["uid"])
        self.assertEqual([len(a["drop_items"]) for a in (crown, veil)], [3,3])
        part = rift_forge.BREAKS[175502]
        for a in (crown,veil):
            self.assertEqual(a["spawner_type"], 2)
            self.assertEqual([a[f"parts{n}_item"]["item_index"] for n in (1,2,3)], [part]*3)
        # Reconstruct a suspended attempt from the single-actor client.
        with self.db.packet():
            active = self.player()["cracks"]["active"]
            serial = active["sn"]
            timer = self.player()["battle"]["expires"]
            old = active["start"]["boss_data"]
            old.pop()
            # The historical one-actor build generated just three drops.
            old[0]["drop_items"][-1] = dict(old[0]["parts1_item"],item_index=3090060)
            old[0]["drop_items"][-2] = dict(old[0]["parts1_item"],item_index=98952,item_type=312)
            active["loot"] = encounters.loot_budget(old)
            from copy import deepcopy
            legacy = deepcopy(initial["boss_data"])
            legacy[0]["drop_items"] = deepcopy(old[0]["drop_items"][:2])
            legacy[1]["drop_items"] = deepcopy(old[0]["drop_items"][2:])
        for attempt in range(2):
            self.reconnect()
            self.assertEqual(self.send(self.c, 82009, **req)["boss_data"], legacy)
            self.assertEqual(self.player()["cracks"]["active"]["sn"], serial)
            self.assertEqual(self.player()["battle"]["expires"], timer)
        # The two new carving sources share a single clear reward.
        with patch.object(rifts, "randrange", return_value=16) as draw:
            collected = dict(veil["parts1_item"], item_count=6)
            win = self.send(self.c, 82015, items_drop=[collected])
            draw.assert_called_once_with(1000)
            self.assertCountEqual(win["get_items_drop"], [collected]+legacy[0]["drop_items"]+legacy[1]["drop_items"])
            self.assertEqual(len(win["get_quest_Items"]), 2)
            self.assertEqual(win["get_quest_Items"][-1]["item_count"],25)
        self.assertEqual(self.player()["exp_cards"]["175502"],1)
        self.assert_rejected(self.c, 82015, 9997, items_drop=[])

    def test_depth_iv(self):
        self.boundaries(4)

    def test_depth_v(self):
        self.boundaries(5)

    def test_depth_vi(self):
        self.boundaries(6)

    def test_bonus_probabilities(self):
        for depth, bands in BANDS.items():
            self.assertEqual([rifts.bonus_tier(depth, n) for n in range(1000)],
                             [tier for lo, hi, tier in bands for _ in range(lo, hi+1)])

    def test_signature_names_and_complete_sets(self):
        for card, (depth, profile) in rifts.CARDS.items():
            direct = gear.main_gear(depth,profile)
            self.assertEqual(len(direct), MAIN_COUNT[depth][profile])
            self.assertTrue(all(self.items[i]["Rarity"] in {4:("OtherWorldly","Hero"),5:("Hero","Legendary"),6:("Legendary",)}[depth]
                                for i in direct))
            pool = gear.bonus_gear(depth,profile,gear.BONUS_TIERS[depth][-1])
            title = TOP[depth][profile]
            suit = profile in TOP_SUITS[depth]
            self.assertEqual(rifts.signature(depth,profile),title+(" Set" if suit else ""))
            self.assertCountEqual([self.items[i]["Name"] for i in pool],
                                  [title+" "+part for part in gear.SLOTS] if suit else [title])
            if depth == 6:
                myth = gear.bonus_gear(depth,profile,"Mythical")
                self.assertEqual(len(myth),(2,1,1,5,2)[profile])
                direct.extend(myth)
            families = {}
            for j in direct + pool:
                item = self.items[j]
                if item["Category"] == "Armor":
                    key = (item["Name"].rsplit(" ",1)[0],item["Rarity"],item["Grade"])
                    families.setdefault(key, set()).add(item["Type"])
            for slots in families.values():
                self.assertEqual(len(slots),5)
        self.assertEqual({self.items[j]["Name"] for j in gear.main_gear(4,0)},
                         {"The Two Shallows","Saltwind","Pearl Knuckles","Floodtide"})

    def test_every_clear_piece_is_delivered_only_on_the_reward_packet(self):
        """CrackSuccess.SetData uses get_quest_Items for ClearBonus and
        total_remain_items for InvenMgr.AddItems. Check both, then re-login.
        """
        from QuestsHandlers.quests_bosscrack_handler import timespace_quests
        awarded = Counter()
        for card, (depth, profile) in rifts.CARDS.items():
            self.unlock(depth)
            pickups = timespace_quests.get(card, 1)["drop_items"]
            self.assertEqual(len(pickups), 8+MAIN_COUNT[depth][profile])
            from expansion.rift_forge import BREAKS
            self.assertEqual(pickups[-1], BREAKS[card])
            for roll, _, tier in BANDS[depth]:
                if not tier:
                    continue
                pool = gear.bonus_gear(depth, profile, tier)
                self.assertTrue(set(pool).isdisjoint(pickups))
                for chosen in pool:
                    with self.subTest(card=card, item=chosen):
                        req = self.summon(depth, profile)
                        start = self.send(self.c, 82009, **req)
                        for boss in start["boss_data"]:
                            parts = [boss[f"parts{k}_item"] for k in range(1,4)]
                            for item in [*boss["drop_items"], *parts]:
                                self.assertIn(item["item_index"], pickups)
                        # Knowing an ID from the preview never makes it a pickup.
                        self.assert_rejected(self.c, 82015, 306,
                                             items_drop=[dict(item_index=chosen, item_count=1)])
                        with patch.object(rifts, "randrange", return_value=roll), \
                                patch.object(rifts, "choice", return_value=chosen) as draw:
                            res = self.send(self.c, 82015, items_drop=[])
                        draw.assert_called_once_with(pool)
                        floor = Counter()
                        for item in res["get_items_drop"]:
                            floor[item["item_index"]] += item["item_count"]
                        expected = Counter(drop["item_index"] for actor in start["boss_data"]
                                           for drop in actor["drop_items"]) if card==175502 else Counter()
                        self.assertEqual(floor,expected)
                        bonus, shards = res["get_quest_Items"]
                        self.assertEqual((shards["item_index"],shards["item_count"]),(96200,{4:14,5:17,6:25}[depth]))
                        slot, = [i for i in res["total_remain_items"] if i["item_index"]==chosen]
                        self.assertEqual((bonus["item_index"], bonus["item_count"]), (chosen, 1))
                        self.assertEqual((slot["item_index"], slot["get_item_count"]), (chosen, 1))
                        self.assertEqual(bonus["item_type"], slot["item_type"])
                        self.assertGreater(slot["inven_sn"], 0)
                        self.assertEqual(self.items[chosen]["Rarity"], tier)
                        awarded[chosen] += 1
        self.reconnect()
        self.assertEqual(len(awarded), 46)
        self.assertEqual(Counter(self.items[i]["Rarity"] for i in awarded),
                         {"Legendary":13, "Mythical":24, "Chaos":9})
        inventory = self.quantities()
        self.assertTrue(all(awarded[i] == inventory[i] >= 1 for i in awarded))

    def test_kerr_myth_only_and_sun_rates(self):
        self.assertEqual(rifts.ALL_CARDS[175313],(5,13))
        self.assertEqual(set(gear.preview(5,13,[gear.SEAL])),{gear.SEAL,*gear.KERR_MYTH})
        self.assertEqual(set(gear.APPRAISALS[gear.SEAL_BOX]),set(gear.KERR_MYTH))
        for j in gear.KERR_MYTH:
            self.assertEqual(self.items[j]["Category"],"Accessory")
            self.assertEqual(self.items[j]["Rarity"],"Mythical")
            self.assertEqual(self.items[j]["DropQuestIndex"],"175313_0")
        for j in gear.KERR_FINE+gear.KERR_JEWELS:
            self.assertEqual(self.items[j]["DropQuestIndex"],"0_0")
        for card in rifts.ALL_CARDS:
            count=0
            for n in range(1000):
                with patch.object(rifts,"randrange",return_value=n):
                    loot=rifts.clear({},card)
                    count+=sum(j in gear.SUN_CHAOS for j in loot)
                    if card==175313:
                        self.assertEqual(len(loot),int(n<30))
                        self.assertTrue(set(loot).issubset(gear.KERR_MYTH))
            self.assertEqual(count,8*int(card==175504))
        with patch.object(rifts,"randrange",return_value=15):
            prize,accessory=rifts.clear({"exp_cards":{"175504":24}},175504)
            self.assertIn(prize,gear.bonus_gear(6,4,"Chaos"))
            self.assertIn(accessory,gear.SUN_CHAOS)

    def test_sun_exclusive_including_old_caches_and_relic_milestones(self):
        import json
        from WorldUtilities.item_handler_boxes import pools
        chaos = {j for j,row in self.items.items()
                 if row["Category"] == "Accessory" and row["Rarity"] == "Chaos"}
        self.assertEqual(chaos,{3090260,3090261,3090262,3090263,3090264,3090500,3090540})
        self.assertEqual(chaos,set(gear.SUN_CHAOS))
        for j in chaos:
            self.assertEqual(self.items[j]["DropQuestIndex"],"175504_0")
        for boxset in pools(str(ROOT/"DB_Data/SystemData_Item.csv")):
            for weights in boxset.values():
                for _,pool in weights:
                    self.assertTrue(chaos.isdisjoint(pool))
        recipes=json.loads((ROOT/"DB_Data/SystemData_Recipe.json").read_bytes())
        self.assertTrue(chaos.isdisjoint(r["ResultIndex"] for r in recipes))
        for card,(d,p) in rifts.ALL_CARDS.items():
            if card == 175504:
                continue
            self.assertTrue(chaos.isdisjoint(gear.preview(d,p,gear.main_gear(d,p))))
            with patch.object(rifts,"randrange",return_value=15):
                self.assertTrue(chaos.isdisjoint(rifts.clear({"exp_cards":{str(card):24}},card)))
        self.assertEqual(Counter(rifts.draw(5,13,r) for r in range(1000)),
                         {None:970,"Mythical":30})
        self.unlock(6)
        found=set()
        for n in range(1,8):
            with self.db.packet():
                self.player().setdefault("exp_cards",{})["175504"]=25*n-1
            self.send(self.c,82009,**self.summon(6,4))
            with patch.object(rifts,"randrange",return_value=(17 if n==1 else 99)):
                win=self.send(self.c,82015,items_drop=[])
            slot,=[x for x in win["total_remain_items"] if x["item_index"]!=96200]
            self.assertEqual(sum(x["get_item_count"] for x in win["total_remain_items"] if x["item_index"]==96200),25)
            j=slot["item_index"]
            self.assertIn(j,chaos-found)
            self.assertEqual(len(slot["items_socket"]),8)
            self.assertEqual(len(slot["items_skill"]),4)
            self.reconnect()
            self.assert_rejected(self.c,82015,9997,items_drop=[])
            self.assertEqual(self.inventory(self.c)[slot["inven_sn"]]["items_skill"],slot["items_skill"])
            found.add(j)
        self.assertEqual(found,chaos)
        for slot in list(self.inventory(self.c).values()):
            if slot["item_index"] in chaos:
                reward, = self.send(self.c,82321,items=[slot])["items_get"]
                cloak = self.items[slot["item_index"]]["Type"]=="Cape"
                self.assertEqual((reward["item_index"], reward["get_item_count"]),
                                 (3090061,12) if cloak else (3090060,6))

    @unittest.skipUnless(find_spec("UnityPy"), "Requires UnityPy for the client bundle check")
    def test_client_gallery_matches_the_actual_pickup_and_clear_pools(self):
        import UnityPy
        from QuestsHandlers.quests_bosscrack_handler import timespace_quests
        base = ROOT / "patch/Android/251"
        directory = base / (base / "0/bundle_version.txt").read_text().strip()
        bundle = UnityPy.load(str(directory / "defaultdata.10birds"))
        objects = {obj.peek_name(): obj for obj in bundle.objects if obj.type.name == "MonoBehaviour"}
        items = {r["Index"]:r for r in objects["SystemData_Item"].read_typetree()["data"]}
        quests = {r["Index"]:r for r in objects["SystemData_Quest"].read_typetree()["data"]
                  if r["QuestLevel"] == 1}
        for card, quest in quests.items():
            seen = set(quest["DropItems"]).intersection(gear.SUN_CHAOS)
            self.assertEqual(seen, set(gear.SUN_CHAOS) if card==175504 else set(), card)
        for j in gear.SUN_CHAOS:
            self.assertEqual(items[j]["DropQuestIndex"],["175504_0"])
        weapons = {4:("Dual","Hammer"), 5:("Lance","Hammer"), 6:("Blade","Hammer")}
        for card, (depth, profile) in rifts.CARDS.items():
            shown = quests[card]["DropItems"]
            picks = timespace_quests.get(card, 1)["drop_items"]
            tiers = list(reversed(gear.BONUS_TIERS[depth]))
            clears = [j for rarity in tiers for j in gear.bonus_gear(depth, profile, rarity)]
            self.assertCountEqual(shown, picks + [96200] + clears + (list(gear.SUN_CHAOS) if card==175504 else []))
            self.assertEqual(len(shown), len(set(shown)))
            self.assertEqual([items[j]["Rarity"] for j in shown[:len(tiers)]], tiers)
            for j in shown:
                # CrackSection exits its loop at the first failed ItemMgr.Find.
                self.assertTrue(items[j]["IconName"])
                self.assertEqual(items[j]["Localize"], self.items[j]["Localize"])
                self.assertEqual(items[j]["Rarity"], self.items[j]["Rarity"])
            top = self.items[shown[0]]
            title = TOP[depth][profile]
            self.assertEqual(top["Name"], title+(" Helm" if profile in TOP_SUITS[depth] else ""))
            self.assertTrue(set(clears).isdisjoint(picks))

    def test_world_statues_cover_every_shard_on_normal_and_bonus_days(self):
        from QuestsHandlers.quests_handler import quests, worldboss
        for d in (4, 5, 6):
            wanted = {rifts.offering(d, p) for p in range(5)}
            breaks = [set(), set(), set()]
            for band in range(5):
                grade = (d-4)*5 + band + 1
                covered = set()
                for slot, index in enumerate((176050, 176060, 176070)):
                    main, timed = world.statue_loot(slot, grade)
                    self.assertEqual(quests.get_exact(index,grade)["drop_items"], main)
                    self.assertEqual(worldboss.by_grade[index,grade]["bonus_drop_items"], timed)
                    self.assertEqual(main[:2], list(gear.mats(d)))
                    self.assertEqual(main[:5], timed[:5])
                    extra = (1,1,6)[slot] if grade>=11 else 0
                    self.assertEqual(len(set(main)), 6 + extra)
                    self.assertEqual(main[6:],timed[6:])
                    self.assertEqual(main[6:],gear.world_gear(slot,grade))
                    self.assertEqual(len(set(timed)), 6 + extra)
                    self.assertTrue(set(timed[2:6]) <= wanted)
                    breaks[slot].add(main[2])
                    covered.update(main[2:5])
                self.assertEqual(covered, wanted)
            self.assertEqual(breaks, [wanted]*3)

    def test_unlock_only_on_success_and_persistent_after_restart(self):
        for depth in (4, 5, 6):
            with self.subTest(depth=depth):
                self.assert_rejected(self.c, 82005, 403, crack_index=rifts.index(depth, 0), is_gem=False)
                self.unlock(depth)
                requests = {}
                for mat in gear.mats(depth):
                    _, box, count = gear.EXCHANGES[mat]
                    slot = self.db.add_item("guest-A", mat, count)
                    fields = dict(compose_main=dict(slot, item_count=1),
                                  compose_material=[dict(slot, item_count=count-1)])
                    requests[mat] = fields
                    self.assert_rejected(self.c, 82325, 309, **fields)

                req = self.summon(depth, 0)
                self.send(self.c, 82009, **req)
                self.send(self.c, 82013)
                self.reconnect()
                self.assert_rejected(self.c, 82015, 9997)
                self.send(self.c, 82009, **req)
                with patch.object(rifts, "randrange", return_value=99) as draw:
                    self.assert_rejected(self.c, 82015, 306, items_drop=[dict(item_index=1, item_count=1)])
                    for fields in requests.values():
                        self.assert_rejected(self.c, 82325, 309, **fields)
                    draw.assert_not_called()
                    self.send(self.c, 82015)
                    draw.assert_called_once_with(1000)
                self.reconnect()
                for mat, fields in requests.items():
                    _, box, _ = gear.EXCHANGES[mat]
                    crafted = self.send(self.c, 82325, **fields)
                    self.assertEqual(crafted["compose_result"]["item_index"], box)
                    self.reconnect()
                    counts = self.quantities()
                    self.assertEqual(counts[mat], 0)
                    self.assertEqual(counts[box], 1)
                self.assertEqual(self.player()["exp_depths"], {str(i): 1 for i in range(4, depth+1)})
