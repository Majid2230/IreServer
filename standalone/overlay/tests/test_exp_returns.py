"""Encrypted solo packets for the 13 return encounters and their world shards."""
from collections import Counter
import csv
import os
import unittest
from unittest.mock import patch

from expansion import gear, returns, rifts
from QuestsHandlers.scene_index import levels
from replay import ROOT
from test_server import EncryptedBMNet


GATES = {4: "20063:5", 5: "20035:6", 6: "20063:6"}
MODELS = {
    4: {5:179006,6:179016,7:179026,10:179122,11:179600,12:179650},
    5: {5:179036,6:179046,7:179056,11:179122,12:19551,13:19650},
    6: {5:179066,6:179076,7:179086,8:179905},
}
CARDS = {(175313 if (d,p)==(5,13) else 175000 + (d-1)*100 + p): (d, p, m)
         for d, models in MODELS.items() for p, m in models.items() if (d,p) not in ((4,6),(4,7),(5,6))}


# From the two native Android rooms. Reversing either pair would put the
# victory pickups on the wrong actor, even if both models still loaded.
BINDINGS = {
    175405: {
        "ea1ceb31-e1d1-45b7-a59c-2b8cff20ca04": 179037,
        "b5822c90-0bde-41fe-a7fd-3d3d37b1f8f8": 179036,
    },
    175508: {
        "b1b7980f-f738-4733-a474-c6e18b901a67": 179902,
        "ea5852a0-b088-4238-aff2-dbb59e28f787": 179905,
    },
}


class ReturnEncounters(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        def rows(table):
            with (ROOT / f"DB_Data/SystemData_{table}.csv").open(encoding="utf-8-sig", newline="") as f:
                return {int(r["Index"]): r for r in csv.DictReader(f)}
        cls.cracks = rows("Crack")
        if 175508 not in cls.cracks:
            raise unittest.SkipTest("Generate the return encounter catalogs first")
        cls.quests = rows("Quest")
        cls.monsters = rows("Monster")
        cls.items = rows("Item")
        cls.rooms = levels()
        super().setUpClass()

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_CAMPAIGN_GRACE_SECONDS="0"))
        self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()
        self.db.set_currency("guest-A", gold=2_000_000, bone=50000)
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

    def test_gates_and_order(self):
        self.assertEqual(rifts.RETURNS, {i: (d, p) for i, (d, p, _) in CARDS.items()})
        self.assertTrue(set(rifts.RETIRED).isdisjoint(self.cracks))
        self.assertEqual([len([c for c,(depth,_) in rifts.ALL_CARDS.items() if depth==d]) for d in (4,5,6)], [9,10,9])
        self.assertEqual([c for c in self.cracks if self.cracks[c]["Difficulty"]=="5"][-3:],[175405,175313,175412])
        order = [i for i in self.cracks if i in rifts.ALL_CARDS and i >= 175500]
        self.assertEqual(order[-5:], [175505, 175506, 175507, 175504, 175508])
        for card, (d, p, _) in CARDS.items():
            with self.subTest(card=card):
                row = self.cracks[card]
                self.assertEqual(f'{row["QuestIndex"]}:{row["QuestLevel"]}', GATES[d])
                self.assertEqual(int(row["Difficulty"]),d)
                self.assertEqual(int(row["OfferingIndex"]), 3100000 + card - 175300)
                self.db.add_item("guest-A", int(row["OfferingIndex"]), 1)
                self.assert_rejected(self.c, 82005, 403, crack_index=card, is_gem=False)
                self.assertEqual(self.quantities()[rifts.offering(d, p)], 1)

    def test_final_encounter(self):
        self.assertEqual(rifts.scene_id(175508), 750000)
        quest = self.quests[175508]
        self.assertEqual(quest["QuestType"], "TimeSpaceCrack")
        self.assertEqual(quest["Scene"], "GuildRaid_Sasin_01")
        rider, god = (self.monsters[i] for i in (returns.RIDER, returns.actor(6, 8)))
        sun = self.monsters[int(self.quests[175504]["Monsters"].split(",")[0])]
        self.assertGreater(int(rider["MaxHP"]) + int(god["MaxHP"]), int(sun["MaxHP"]))
        arsenal = {"Sword", "Gauntlet", "Lance", "Dual", "Crown", "Cuirass", "Cuisses", "Gloves", "Boots"}
        for tier in ("Mythical", "Chaos"):
            pieces = [self.items[i] for i in gear.bonus_gear(6, 8, tier)]
            self.assertCountEqual([r["Name"] for r in pieces], ["Deathly " + s for s in arsenal])
            self.assertEqual({r["Rarity"] for r in pieces}, {tier})
            self.assertEqual(Counter(r["Category"] for r in pieces), {"Weapon": 4, "Armor": 5})

    def attempt(self, card, roll, tier):
        d, p, native = CARDS[card]
        token = 3100000 + card - 175300
        self.db.add_item("guest-A", token, 1)
        payment = self.send(self.c, 82005, crack_index=card, is_gem=False)["item_data"]
        self.assertEqual((payment["item_index"], payment["item_count"]), (token, 0))
        before = self.quantities()
        req = dict(crack_index=card, crack_level=1)
        with patch("random.randrange",return_value=0):
            entries = self.send(self.c, 82009, **req)["boss_data"]
        self.reconnect()
        self.assertEqual(self.send(self.c, 82009, **req)["boss_data"], entries)
        points = [s for s in self.rooms[str(rifts.scene_id(card))] if s["type"] == "Boss"]
        extras=[uid for uid,_,_ in returns.SPAWNS.get(card,())]
        self.assertCountEqual([b["uid"] for b in entries], [s["guid"] for s in points]+extras)
        if card in BINDINGS:
            self.assertEqual({b["uid"]: self.monsters[b["index"]]["Resource"] for b in entries if b["uid"] not in extras},
                             {uid: self.monsters[i]["Resource"] for uid, i in BINDINGS[card].items()})
        actors = {b["index"]: b for b in entries}
        primary = actors[returns.actor(d, p)]
        self.assertEqual(self.monsters[primary["index"]]["Resource"], self.monsters[native]["Resource"])
        secondary = {175405: (returns.SON, 179037), 175508: (returns.RIDER, 179902)}.get(card)
        self.assertEqual(len(entries), 1+len(extras)+int(bool(secondary)))
        if card==175412:
            self.assertEqual(len(extras),2)
            for uid,who,native in returns.GUARDS:
                self.assertEqual(actors[who]["uid"],uid)
                self.assertEqual(self.monsters[who]["Resource"],self.monsters[native]["Resource"])
                self.assertEqual(len(actors[who]["drop_items"]),3)
                self.assertEqual(2*int(self.monsters[who]["MaxHP"]),int(self.monsters[primary["index"]]["MaxHP"]))
                self.assertEqual(self.monsters[who]["Level"],self.monsters[primary["index"]]["Level"])
        for member,material in {175305:((6,97303),(7,97306)),175405:((6,97312),)}.get(card,()):
            who=returns.actor(d,member)
            extra=actors[who]
            self.assertEqual(self.monsters[who]["Resource"],self.monsters[MODELS[d][member]]["Resource"])
            self.assertEqual([extra[f"parts{k}_item"]["item_index"] for k in range(1,4)], [material]*3)
            self.assertIn(extra["drop_items"][0]["item_index"],gear.main_gear(d,member))
            self.assertLess(int(self.monsters[who]["MaxHP"]),int(self.monsters[primary["index"]]["MaxHP"]))
            self.assertTrue(all(i["item_index"] not in gear.main_gear(d,member) for i in primary["drop_items"]))
        if secondary:
            ident, model = secondary
            self.assertEqual(self.monsters[ident]["Resource"], self.monsters[model]["Resource"])
            self.assertEqual(len(actors[ident]["drop_items"]),3)
            self.assertFalse(any(actors[ident][f"parts{k}_item"]["item_index"] for k in (1, 2, 3)))
        self.assertTrue(all(primary[f"parts{k}_item"]["item_index"] for k in (1, 2, 3)))
        drops = primary["drop_items"]
        if gear.main_gear(d, p):
            self.assertIn(drops[0]["item_index"], gear.main_gear(d, p))
        drops = [i for b in entries for i in b["drop_items"]]
        self.assertEqual(len(drops), 3*len(entries))
        if card == returns.KERR:
            self.assertEqual([i["item_index"] for i in drops], [gear.SEAL] * 3)
            # QuestRecorder merges identical seals into a single pickup.
            drops = [dict(drops[0], item_count=3)]
        pool = [j for member in returns.members(d,p) for j in gear.bonus_gear(d,member,tier)]
        self.assert_rejected(self.c, 82015, 306, items_drop=[dict(item_index=pool[0], item_count=1)])
        with patch.object(rifts, "randrange", return_value=roll) as draw:
            win = self.send(self.c, 82015, items_drop=drops)
            draw.assert_called_once_with(1000)
        self.assertEqual(win["crack_index"], card)
        self.assertEqual(win["get_items_drop"], drops)
        bonus, shards = win["get_quest_Items"]
        self.assertEqual((shards["item_index"],shards["item_count"]),(96200,{4:14,5:17,6:25}[d]))
        self.assertIn(bonus["item_index"], pool)
        self.assertEqual(self.items[bonus["item_index"]]["Rarity"], tier)
        self.assertEqual(bonus["item_count"], 1)
        expected = Counter()
        actual = Counter()
        for i in drops + [bonus,shards]:
            expected[i["item_index"]] += i["item_count"]
        for i in win["total_remain_items"]:
            actual[i["item_index"]] += i["get_item_count"]
        self.assertEqual(actual, expected)
        self.reconnect()
        self.assert_rejected(self.c, 82015, 9997, items_drop=drops)
        self.assert_rejected(self.c, 82009, 957, **req)
        self.assertEqual(self.quantities(), before + expected)

    def test_all_return_packets(self):
        for d in GATES:
            self.unlock(d)
        for card, (d, _, _) in CARDS.items():
            with self.subTest(card=card):
                self.attempt(card, 15 if d == 6 else 0, {4: "Legendary", 5: "Mythical", 6: "Chaos"}[d])
                if card==175412:
                    self.attempt(card,10,"Chaos")
                if d == 6:
                    self.attempt(card, 0, "Mythical")

    def test_combined_cards_split_rare_chance_by_family(self):
        from expansion import rift_forge
        for card, crew, tier, rate in ((175305,(5,6,7),"Legendary",20), (175405,(5,6),"Mythical",10)):
            depth, leader = rifts.RETURNS[card]
            self.assertEqual(sum(rifts.draw(depth,leader,n)==tier for n in range(1000)),rate)
            gallery = set(gear.preview(depth,leader,[]))
            for member in crew:
                items = gear.bonus_gear(depth,member,tier)
                self.assertTrue(set(items).issubset(gallery))
                with patch.object(rifts,"randrange",return_value=0), patch.object(rifts,"choice",side_effect=[member,items[-1]]) as choose:
                    self.assertEqual(rifts.clear({},card),[items[-1]])
                self.assertEqual([call.args[0] for call in choose.call_args_list],[crew,items])
                if depth == 5:
                    self.assertEqual(rate/len(crew),5)  # per thousand per family
                self.assertEqual(rift_forge.part_for(card,items[0]),
                                 {175305:(97300,97303,97306),175405:(97309,97312)}[card][member-5])

    def test_world_shard_rotation(self):
        self.unlock(4)
        self.send(self.c, 82704, boss_index=176050, boss_grade=1)
        self.send(self.c, 82708)
        self.assert_rejected(self.c, 82710, 9997)
        expected = Counter()
        for n, statue in enumerate((176050, 176060, 176070)):
            self.rotate(statue, expected, n)
        self.assertEqual(len(expected), len(CARDS))
        inventory = self.quantities()
        self.assertEqual({k: inventory[k] for k in expected}, expected)

    def rotate(self, statue, expected, n):
        for grade in range(1, 16):
            d = 4 + (grade - 1) // 5
            band = [3100000 + i - 175300 for i, (depth, _, _) in CARDS.items() if depth == d]
            for turn in range(3):
                self.send(self.c, 82704, boss_index=statue, boss_grade=grade)
                win = self.send(self.c, 82710, items_drop=[])
                token = band[(15*n + (grade-1) % 5 * 3 + turn) % len(band)]
                expected[token] += 1
                reward, = win["get_quest_Items"]
                self.assertEqual((reward["item_index"], reward["item_count"]), (token, 1))
                self.assert_rejected(self.c, 82710, 9997)
            self.reconnect()
